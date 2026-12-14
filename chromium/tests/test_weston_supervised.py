# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Production helper and patched frontend methods; real children, fake Weston."""
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'chromium'))
import weston_supervised as supervised
from test_mpp_video_encoder_rates import method

ENV=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
FLAGS=['-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie']

def patched_fixture(root):
    # Reconstruct only the before-hunks. The ARM64 builder separately binds and
    # replays the patch against the entire sealed upstream source tree.
    files={};name=None;position=0;lines=None
    for line in (ROOT/supervised.INPUTS[4]).read_text().splitlines(True):
        if line.startswith('--- a/'):
            name=line[len('--- a/'):].strip();lines=files.setdefault(name,[]);position=0
        elif line.startswith('+++ '):continue
        elif line.startswith('@@'):
            start=int(re.match(r'@@ -(\d+)',line)[1])-1
            while len(lines)<start:lines.append('/* unused fixture line */\n')
            position=start
        elif name and line[:1] in (' ','-'):
            assert position==len(lines)
            lines.append(line[1:]);position+=1
    for name,text in files.items():
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(''.join(text))
    subprocess.run(['git','apply','--check','--whitespace=error-all',str(ROOT/supervised.INPUTS[4])],cwd=root,check=True)
    subprocess.run(['git','apply','--whitespace=error-all',str(ROOT/supervised.INPUTS[4])],cwd=root,check=True)
    return (root/'compositor/main.c').read_text()

class WestonSupervisedTest(unittest.TestCase):
    def test_actual_assembly_installs_only_the_bound_frontend(self):
        source=ROOT/'chromium/assemble_runtime.py'
        tree=ast.parse(source.read_text())
        install=[node for node in tree.body if isinstance(node,ast.If) and
            isinstance(node.test,ast.Name) and node.test.id=='weston_supervised_stage']
        self.assertEqual(len(install),1)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);stage=root/'candidate';runtime=root/'runtime'
            for name in supervised.PAYLOAD:
                path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(name)
            (runtime/'lib').mkdir(parents=True)
            for name in ('weston','lib/libexec_weston.so.0','lib/libweston-10.so.0'):
                (runtime/name).write_text('baseline')
            scope=dict(weston_supervised_stage=stage,temporary=runtime,shutil=shutil)
            exec(compile(ast.Module(body=install,type_ignores=[]),str(source),'exec'),scope)
            for name in supervised.PAYLOAD:self.assertEqual((runtime/name).read_bytes(),(stage/name).read_bytes())
            self.assertEqual((runtime/'lib/libweston-10.so.0').read_text(),'baseline')
            self.assertEqual({str(p.relative_to(runtime)) for p in runtime.rglob('*') if p.is_file()},
                supervised.PAYLOAD|{'lib/libweston-10.so.0'})

    def test_calibration_without_shell(self):
        with tempfile.TemporaryDirectory(prefix='pen-calibration-') as directory:
            root=Path(directory);binary=root/'fixture';helper=root/"helper with spaces '$()"
            subprocess.run(['cc','-std=c11',*FLAGS,str(Path(__file__).with_name('calibration_helper_test.c')),
                '-o',str(binary)],check=True,timeout=60)
            shutil.copy2(binary,helper)
            subprocess.run([str(binary),str(helper),str(root/'arguments'),str(root/'SHELL_MUST_NOT_RUN')],
                env=ENV,check=True,timeout=30)

    def test_actual_frontend_entrypoints(self):
        with tempfile.TemporaryDirectory(prefix='pen-weston-calls-') as directory:
            root=Path(directory);source=patched_fixture(root)
            client=method(source,'WL_EXPORT struct wl_client *\nweston_client_launch(')
            autolaunch=method(source,'static int\nexecute_autolaunch(')
            fixture='''#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#define WL_EXPORT
struct wl_client {int unused;};
struct weston_compositor {int unused;};
struct weston_process {int pid;};
typedef void (*weston_process_cleanup_func_t)(void);
struct wet_compositor {int autolaunch_pid;bool autolaunch_watch;};
struct weston_config {const char* path;};
struct weston_config_section {const char* path;};
static void weston_log(const char* text){(void)text;}
static struct weston_config_section* weston_config_get_section(struct weston_config* config,
    const char* section,void* a,void* b){(void)section;(void)a;(void)b;return (struct weston_config_section*)config;}
static void weston_config_section_get_string(struct weston_config_section* section,const char* key,
    char** output,const char* fallback){(void)key;*output=strdup(section->path?section->path:fallback);}
static void weston_config_section_get_bool(struct weston_config_section* s,const char* key,bool* out,bool fallback)
    {(void)s;(void)key;*out=fallback;}
'''+client+'\n'+autolaunch+'''
int main(void){
  struct wet_compositor compositor={.autolaunch_pid=123};
  struct weston_config config={.path=""};
  assert(execute_autolaunch(&compositor,&config)==0 && compositor.autolaunch_pid==-1);
  config.path="/bin/false";
  assert(execute_autolaunch(&compositor,&config)==-1 && errno==ENOTSUP && compositor.autolaunch_pid==-1);
  struct weston_process process={.pid=987};
  assert(!weston_client_launch(NULL,&process,"/bin/false",NULL));
  assert(errno==ENOTSUP && process.pid==987);
  return 0;
}
'''
            file=root/'fixture.c';file.write_text(fixture);binary=root/'fixture'
            subprocess.run(['cc','-std=c11',*FLAGS,str(file),'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],env=ENV,check=True,timeout=15)

    def test_runtime_payload_and_source_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in supervised.PAYLOAD:
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(name)
            record=dict(kind=supervised.KIND,sources=supervised.sources(),files=supervised.inventory(root))
            (root/supervised.RECEIPT).write_text(json.dumps(record))
            with patch.object(supervised,'validate_binaries'):
                self.assertEqual(supervised.verify(root),record)
                supervised.verify_runtime(root,dict(weston_supervised=record))
                (root/'weston').write_text('modified')
                with self.assertRaises(ValueError):supervised.verify(root)
                with self.assertRaises(ValueError):supervised.verify_runtime(root,dict(weston_supervised=record))
        self.assertIsNone(supervised.verify_runtime(Path('/nonexistent'),{}))
        for record in ({'helper_inputs':{'chromium/weston_supervised.py':'x'}},
                {'weston_supervised':{'kind':'unknown'}},
                {'weston_supervised':dict(kind=supervised.KIND,sources=supervised.sources(),files={'../outside':'x'})}):
            with self.assertRaises(ValueError):supervised.verify_runtime(Path('/nonexistent'),record)

if __name__=='__main__':unittest.main()

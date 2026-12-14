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
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))
from generated_code_cache_policy import VERSION,MARKER,verify_manifest,verify_runtime,verify_launch,verify_archive_marker


def manifest():
    return dict(generated_code_cache_trial=VERSION,engine='pen_browser',
                distribution_variant='gpu-private',platform=dict(available='cooperative'),
                launcher_inputs=dict(generated_code_cache_trial=VERSION),
                memory_policy=dict(accepted=False,compiler_profile='4-2'))


class CachePolicyTests(unittest.TestCase):
    def test_optimized_python_still_rejects_an_ordinary_launch(self):
        code='from generated_code_cache_policy import verify_launch;import json;verify_launch(json.loads('+repr(json.dumps(manifest()))+'),diagnostics=False,capture=False,touch=True,timeout=0,data_tag="")'
        done=subprocess.run([sys.executable,'-O','-c',code],cwd=PROJECT/'chromium',capture_output=True,text=True)
        self.assertNotEqual(done.returncode,0)
        self.assertIn('Code-cache trial requires bounded diagnostics',done.stderr)

    def test_bounded_isolated_admission(self):
        args=dict(diagnostics=True,capture=True,touch=True,timeout=120,data_tag='lab-cache-a')
        self.assertEqual(verify_launch(manifest(),**args),VERSION)
        for key,value in (('diagnostics',False),('capture',False),('touch',False),
                ('timeout',0),('timeout',True),('timeout',901),('data_tag',''),
                ('data_tag','lab-../escape'),('timing',True),('experiment','driver-default')):
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                verify_launch(manifest(),**dict(args,**{key:value}))
        for key,value in (('generated_code_cache_trial','unknown'),('tile_raster_trial','cpu-tiles-v1'),
                          ('launcher_inputs',dict(generated_code_cache_trial=None)),
                          ('memory_policy',dict(accepted=True,compiler_profile='2-1'))):
            with self.subTest(key=key),self.assertRaises(ValueError):verify_manifest(dict(manifest(),**{key:value}))
        self.assertIsNone(verify_manifest({}))

    def test_marker_must_match_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/MARKER
            self.assertIsNone(verify_runtime(root,{}))
            with self.assertRaises(ValueError):verify_runtime(root,manifest())
            path.write_text(VERSION+'\n');path.chmod(0o644)
            self.assertEqual(verify_runtime(root,manifest()),VERSION)
            with self.assertRaises(ValueError):verify_runtime(root,{})
            path.chmod(0o666)
            with self.assertRaises(ValueError):verify_runtime(root,manifest())
            path.unlink();path.symlink_to('/dev/null')
            with self.assertRaises(ValueError):verify_runtime(root,manifest())

    def test_archived_marker_is_not_a_forged_manifest_flag(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.zip'
            for enabled,payload in ((True,VERSION+'\n'),(True,'wrong\n'),(False,None)):
                with zipfile.ZipFile(path,'w') as z:
                    if payload is not None:
                        info=zipfile.ZipInfo('assets/browser-runtime/'+MARKER);info.external_attr=(0o100644<<16)
                        z.writestr(info,payload)
                with zipfile.ZipFile(path) as z:
                    if enabled and payload!=VERSION+'\n':
                        with self.assertRaises(ValueError):verify_archive_marker(z,manifest())
                    else:self.assertEqual(verify_archive_marker(z,manifest() if enabled else {}),VERSION if enabled else None)

    def test_actual_browser_settings_body_and_shared_native_admission(self):
        source=(PROJECT/'chromium/embedder/pen_browser_client.cc').read_text()
        start=source.index('content::GeneratedCodeCacheSettings BrowserClient::GetGeneratedCodeCacheSettings(')
        brace=source.index('{',start);end=brace+1;depth=1
        while depth:
            depth+=(source[end]=='{')-(source[end]=='}');end+=1
        body=source[start:end]
        harness=r'''
#include <cassert>
#include <string>
#include <cstdint>
#include "chromium/shared/pen-code-cache-policy.h"
namespace base {
struct FilePath {std::string value;FilePath(std::string x=""):value(x){}
 bool IsAbsolute()const{return !value.empty()&&value[0]=='/';}};
struct CommandLine {std::string mode;
 static CommandLine* ForCurrentProcess(){static CommandLine c;return &c;}
 std::string GetSwitchValueASCII(const char*)const{return mode;}};
}
namespace content {
struct BrowserContext {base::FilePath path;bool guest=false;
 bool IsOffTheRecord()const{return guest;}base::FilePath GetPath()const{return path;}};
struct GeneratedCodeCacheSettings {bool on;int size;base::FilePath root;
 GeneratedCodeCacheSettings(bool a,int b,base::FilePath c):on(a),size(b),root(c){}};
}
namespace pen {struct BrowserClient {
 content::GeneratedCodeCacheSettings GetGeneratedCodeCacheSettings(content::BrowserContext*);};
BODY
}
int main(){
 using namespace pen;const char* work="/userdisk/app/data/browser/chromium-lab-cache-a";
 assert(std::string(kGeneratedCodeCacheProfile)==POLICY_VERSION);
 assert(GeneratedCodeCacheLaunchAllowed(true,true,true,true,120,work,false));
 assert(!GeneratedCodeCacheLaunchAllowed(true,false,true,true,120,work,false));
 assert(!GeneratedCodeCacheLaunchAllowed(true,true,true,true,0,work,false));
 assert(!GeneratedCodeCacheLaunchAllowed(true,true,true,true,901,work,false));
 assert(!GeneratedCodeCacheLaunchAllowed(true,true,true,true,120,"/userdisk/normal",false));
 assert(!GeneratedCodeCacheLaunchAllowed(true,true,true,true,120,work,true));
 assert(GeneratedCodeCacheCommandAllowed(false,"",false,false,"renderer"));
 assert(GeneratedCodeCacheCommandAllowed(true,"profile-v1",true,true,""));
 assert(!GeneratedCodeCacheCommandAllowed(true,"profile-v1",false,true,""));
 assert(!GeneratedCodeCacheCommandAllowed(true,"profile-v1",true,true,"renderer"));
 assert(!GeneratedCodeCacheCommandAllowed(true,"",true,true,""));
 BrowserClient client;content::BrowserContext p1{{"/userdisk/profiles/p1"}},p2{{"/userdisk/profiles/p2"}};
 auto* cmd=base::CommandLine::ForCurrentProcess();
 assert(!client.GetGeneratedCodeCacheSettings(&p1).on);
 cmd->mode="profile-v1";
 auto a=client.GetGeneratedCodeCacheSettings(&p1),b=client.GetGeneratedCodeCacheSettings(&p2);
 assert(a.on&&b.on&&a.size==0&&b.size==0&&a.root.value==p1.path.value&&b.root.value==p2.path.value);
 assert(a.root.value!=b.root.value);
 p1.guest=true;assert(!client.GetGeneratedCodeCacheSettings(&p1).on);
 assert(!client.GetGeneratedCodeCacheSettings(nullptr).on);
 p2.path=base::FilePath("relative");assert(!client.GetGeneratedCodeCacheSettings(&p2).on);
}
'''.replace('BODY',body).replace('POLICY_VERSION',json.dumps(VERSION))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);cpp=path/'test.cc';cpp.write_text(harness);binary=path/'test'
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT),str(cpp),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()

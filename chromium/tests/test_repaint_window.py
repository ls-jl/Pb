# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import json
from pathlib import Path
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import hashlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from repaint_policy import command_window,platform_window,verify_repaint_manifest,verify_repaint_launch
from miniapp_rotation_trial import verify_repaint_archive


class RepaintWindowTests(unittest.TestCase):
    def manifest(self,value):
        return dict(engine='pen_browser',distribution_variant='gpu-private',repaint_window_trial_ms=value,
            platform=dict(available='cooperative',build=dict(repaint_window_trial_ms=value,
                compile_command=['clang','-DPEN_REPAINT_WINDOW_TRIAL='+str(value)])))

    def test_actual_header_default_and_gpu_only_variants_under_sanitizers(self):
        project=Path(__file__).resolve().parents[2]
        source='''#include <assert.h>
#include "pen-repaint-window.h"
int main(void) {
 assert(pen_repaint_window(9,false)==9);
#ifdef PEN_REPAINT_WINDOW_TRIAL
 assert(pen_repaint_window(9,true)==PEN_REPAINT_WINDOW_TRIAL);
 assert(pen_repaint_trial_authorized("1","15"));
 assert(pen_repaint_trial_authorized("1","3600"));
 const char *bad[]={0,"","0","14","3601","99999","-1","1x","600;exit"};
 for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);++i)assert(!pen_repaint_trial_authorized("1",bad[i]));
 assert(!pen_repaint_trial_authorized(0,"600"));
 assert(!pen_repaint_trial_authorized("0","600"));
#else
 assert(pen_repaint_window(9,true)==9);
 assert(pen_repaint_trial_authorized(0,0));
#endif
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            binary=Path(temporary)/'test'
            command=['cc','-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(project/'chromium/platform'),'-x','c','-','-o',str(binary)]
            for value in (None,7,11,13):
                subprocess.run(command+([] if value is None else ['-DPEN_REPAINT_WINDOW_TRIAL='+str(value)]),input=source,text=True,check=True)
                subprocess.run([str(binary)],check=True,timeout=5,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1'))
            for value in (0,6,12):
                result=subprocess.run(command+['-DPEN_REPAINT_WINDOW_TRIAL='+str(value)],input=source,text=True,capture_output=True)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('Only the isolated 7/11/13',result.stderr)
        backend=(project/'chromium/platform/pen-backend.c').read_text()
        self.assertIn('c->repaint_msec=pen_repaint_window(c->repaint_msec,b->use_gl);',backend)
        self.assertLess(backend.index('if(!pen_repaint_trial_authorized('),backend.index('b->kms.fd = open(device,'))

    def test_compiler_declaration_and_launch_cannot_hide_the_experiment(self):
        self.assertIsNone(command_window(['clang','-DPEN_REPAINT_WINDOW_TRIAL_EXTRA=11']))
        self.assertIsNone(verify_repaint_manifest({}))
        for value in (7,11,13):
            manifest=self.manifest(value)
            self.assertEqual(verify_repaint_launch(manifest,'auto',True,600),value)
            for key,bad in (('engine','content_shell'),('distribution_variant','cpu-clean'),('wayland_frame_clock','trial'),('wayland_sync_file',True),('repaint_window_trial_ms',True)):
                with self.subTest(key=key),self.assertRaises(AssertionError):verify_repaint_manifest(dict(manifest,**{key:bad}))
            for gpu,diag,lease,override in (('off',True,600,''),('auto',False,600,''),('auto',True,0,''),('auto',True,True,''),('auto',True,600,'off')):
                with self.assertRaises(AssertionError):verify_repaint_launch(manifest,gpu,diag,lease,override)
            missing=copy.deepcopy(manifest);del missing['platform']['build']['repaint_window_trial_ms']
            with self.assertRaises(AssertionError):verify_repaint_manifest(missing)
        for command in (['clang','-DPEN_REPAINT_WINDOW_TRIAL'],['clang','-DPEN_REPAINT_WINDOW_TRIAL=12'],
                ['clang','-D','PEN_REPAINT_WINDOW_TRIAL=11'],['clang','-DPEN_REPAINT_WINDOW_TRIAL=7','-DPEN_REPAINT_WINDOW_TRIAL=11']):
            with self.assertRaises(AssertionError):command_window(command)
        with self.assertRaises(AssertionError):platform_window({'repaint_window_trial_ms':11,'compile_command':[]})

    def test_packaging_refuses_unbounded_trial_before_native_build_or_staging(self):
        source=Path(__file__).resolve().parents[1]/'build_miniapp.py'
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'session-policy').write_text('lifetime-v1\n')
            for value in (7,11,13):
                manifest=self.manifest(value);manifest.update(session_policy='lifetime-v1',gpu_kernel_policy='existing-device-only')
                (root/'runtime-manifest.json').write_text(json.dumps(manifest))
                for extra in ([],['--diagnostics','--diagnostic-timeout-seconds','0'],['--diagnostics','--gpu-mode','off']):
                    with patch.object(sys,'argv',[str(source),'--runtime',str(root),'--jsapi',str(root/'absent'),
                            '--without-log-upload',*extra]),patch.object(subprocess,'run') as run:
                        with self.assertRaisesRegex(AssertionError,'bounded GPU diagnostics'):runpy.run_path(str(source),run_name='__main__')
                        run.assert_not_called()

    def test_declared_actor_trial_is_bound_to_archive_and_rejects_missing_or_changed_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            for value in (11,13):
                archive=Path(temporary)/'test.amr';raw=json.dumps(self.manifest(value)).encode()
                with zipfile.ZipFile(archive,'w') as package:package.writestr('assets/browser-runtime/runtime-manifest.json',raw)
                receipt=dict(repaint_window_trial_ms=value,runtime_manifest_sha256=hashlib.sha256(raw).hexdigest())
                self.assertEqual(verify_repaint_archive(archive,receipt),value)
                for update in (dict(repaint_window_trial_ms=True),dict(repaint_window_trial_ms=7),dict(runtime_manifest_sha256='0'*64)):
                    with self.assertRaises(AssertionError):verify_repaint_archive(archive,dict(receipt,**update))

    def test_real_build_entry_rejects_unknown_trial_before_creating_output(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temporary:
            output=Path(temporary)/'output'
            result=subprocess.run(['bash',str(project/'scripts/build_chromium_platform.sh')],capture_output=True,text=True,
                env=dict(os.environ,CHROMIUM_REPAINT_WINDOW_TRIAL='12',CHROMIUM_PLATFORM_OUTPUT=str(output)),timeout=5)
            self.assertEqual(result.returncode,2);self.assertFalse(output.exists())


if __name__=='__main__':unittest.main()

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
from pathlib import Path
import subprocess,sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kms_completion_policy import DEFINE,command_enabled,platform_enabled,verify_manifest,verify_launch

class Policy(unittest.TestCase):
    def test_backend_authorization(self):
        root=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='pb-kms-auth-') as tmp:
            src=Path(tmp)/'auth.c';binary=Path(tmp)/'auth'
            src.write_text('#include <assert.h>\n#include "pen-repaint-window.h"\nint main(void){'
                'assert(!pen_repaint_trial_authorized(0,"900"));'
                'assert(!pen_repaint_trial_authorized("1","0"));'
                'assert(!pen_repaint_trial_authorized("1","0900x"));'
                'assert(pen_repaint_trial_authorized("1","900"));'
                'assert(pen_repaint_window(9,true)==9);}\n')
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',
                '-DPEN_KMS_FLIP_COMPLETION_TRIAL=1','-I'+str(root/'chromium/platform'),
                str(src),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True)
    def candidate(self):
        return dict(engine='pen_browser',distribution_variant='gpu-private',
            platform=dict(available='cooperative',build=dict(
                kms_flip_completion_trial=True,compile_command=['clang-18',DEFINE])))
    def test_diagnostic_only(self):
        m=self.candidate()
        self.assertTrue(verify_manifest(m))
        self.assertTrue(verify_launch(m,True,900,'required'))
        for d,t,s in ((False,900,'required'),(True,0,'required'),(True,900,''),(True,900,'off')):
            with self.assertRaises(AssertionError):verify_launch(m,d,t,s)
        self.assertFalse(verify_launch({},False,None,''))
    def test_compiler_binding(self):
        for flags in ([DEFINE,DEFINE],['-DPEN_KMS_FLIP_COMPLETION_TRIAL=0'],
                      ['-D','PEN_KMS_FLIP_COMPLETION_TRIAL=1'],
                      [DEFINE,'-UPEN_KMS_FLIP_COMPLETION_TRIAL']):
            with self.assertRaises(AssertionError):command_enabled(flags)
        for build in (dict(kms_flip_completion_trial=True,compile_command=[]),
                      dict(kms_flip_completion_trial=False,compile_command=[DEFINE]),
                      dict(kms_flip_completion_trial=1,compile_command=[DEFINE])):
            with self.assertRaises(AssertionError):platform_enabled(build)
    def test_mixed_experiments(self):
        for key in ('wayland_sync_file','wayland_frame_clock','repaint_window_trial_ms','rga_output'):
            m=self.candidate();m[key]=True
            with self.assertRaises(AssertionError):verify_manifest(m)
        for key,value in (('engine','content_shell'),('distribution_variant','cpu-clean')):
            m=self.candidate();m[key]=value
            with self.assertRaises(AssertionError):verify_manifest(m)

unittest.main()

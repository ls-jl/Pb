from pathlib import Path
import copy,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kms_completion_policy import DEFINE,command_enabled,platform_enabled,verify_manifest,verify_launch

class Policy(unittest.TestCase):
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

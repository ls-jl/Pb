# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""The actual hardware collector refuses ambiguous capture-frame invocations."""
from pathlib import Path
import ast
import subprocess
import sys
import tempfile
import unittest
from miniapp_rotation_trial import raw_point,capture_restored_page


class CaptureFrameAdmissionTests(unittest.TestCase):
    def test_restored_capture_navigation_requires_exact_owned_url_and_viewport(self):
        for width,height,toolbar in ((960,266,44),(266,960,80)):
            page=dict(url='http://127.0.0.1:49153/capture-frame.html',width=width,height=height-toolbar)
            self.assertTrue(capture_restored_page(page,width,height,toolbar))
            for changed in (dict(width=width+1),dict(height=height)):
                with self.assertRaises(AssertionError):capture_restored_page(dict(page,**changed),width,height,toolbar)
            for url in ('http://localhost:49153/capture-frame.html','http://127.0.0.1:49153/capture-frame.html?other=1',
                        'https://example.invalid/capture-frame.html','http://127.0.0.1:49153/rotation-seat.html'):
                self.assertFalse(capture_restored_page(dict(page,url=url),width,height,toolbar))
        self.assertFalse(capture_restored_page(None,960,266,44))

    def test_rotation_trial_does_not_mix_gpu_other_skus_or_workloads(self):
        entry=Path(__file__).with_name('miniapp_rotation_trial.py')
        for extra in (['--device-profile','y07'],['--gpu-actions'],['--media-actions'],
                ['--media-native-only'],['--chrome-actions'],['--session-actions'],['--performance-actions']):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary)
                done=subprocess.run([sys.executable,str(entry),'--serial','never-use-a-device',
                    '--archive',str(root/'absent.amr'),'--output',str(root/'new'),
                    '--fixture-directory',str(root/'absent-fixtures'),'--capture-frame-actions',*extra],
                    text=True,capture_output=True,timeout=10)
                self.assertNotEqual(done.returncode,0)
                self.assertIn('Capture rotation requires its isolated measured CPU/X7 matrix',done.stderr)
                self.assertEqual(list(root.iterdir()),[])

    def test_real_panel_control_dispatch_does_not_apply_a_second_rotation(self):
        path=Path(__file__).with_name('native_capture_frame_checks.py')
        tree=ast.parse(path.read_text())
        bodies=[next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name==name)
            for name in ('tap','control')]
        wrapper=ast.parse('def construct(panel, inject, read):\n return control\n').body[0]
        wrapper.body[0:0]=bodies
        scope={'raw_point':raw_point}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[wrapper],type_ignores=[])),str(path),'exec'),scope)
        points=[]
        page={'controls':{'audio':dict(x=8,y=10,width=117,height=40)},
            'frame':dict(x=12,y=64),'child':{'controls':{'video':dict(x=129,y=10,width=105,height=40)}}}
        action=scope['construct']({'toolbar':80,'tap':lambda x,y:points.append((x,y))},
            lambda value:self.fail('Panel path must not raw-map twice'),lambda:page)
        action('audio');action('video',True)
        self.assertEqual(points,[(66.5,110),(193.5,174)])

    def test_frame_trial_needs_measured_system_av_and_no_encoding(self):
        entry=Path(__file__).with_name('miniapp_session_trial.py')
        for extra in ([],['--capture-av-actions'],
            ['--capture-av-actions','--capture-source','system','--capture-device-profile','y07'],
            ['--capture-av-actions','--capture-source','system','--capture-encode-actions']):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary)
                done=subprocess.run([sys.executable,str(entry),'--serial','never-use-a-device',
                    '--archive',str(root/'absent.amr'),'--output',str(root/'new'),
                    '--touch-actions','--rounds','1','--require-orderly-stop',
                    '--media-fixture-directory',str(root/'absent-fixtures'),
                    '--capture-frame-actions',*extra],text=True,capture_output=True,timeout=10)
                self.assertNotEqual(done.returncode,0)
                self.assertIn('AssertionError',done.stderr)
                if extra:self.assertIn('Frame capture requires the isolated measured system AV path',done.stderr)
                self.assertEqual(list(root.iterdir()),[])


if __name__=='__main__':unittest.main()

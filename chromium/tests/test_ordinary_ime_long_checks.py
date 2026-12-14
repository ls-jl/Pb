# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Exercise the actual metadata/admission/terminal checks, not simulated acceptance."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import ordinary_package_trial
from ordinary_ime_long_checks import decode_long_title,validate_long_edit
from test_ordinary_package_trial import write_preflight_archive
from launch_archive_fixture import snapshot_project
import package_launch


def state():
    return dict(v=1,s='a'*32,n=1,units=5000,initial=True,appended=False,inputs=0,trusted=True,
        selection=[5000,5000],maxlength=8192,view=[960,222],rect=[350,70,220,64])


class LongImeTests(unittest.TestCase):
    def test_y07_metadata_uses_its_measured_content_viewport(self):
        value=dict(state(),view=[568,1130],rect=[32,160,220,64])
        title='PENLONG1:'+json.dumps(value)
        self.assertEqual(decode_long_title(title,'a'*32,0,(568,1130)),value)
        for view in ((960,222),(568,1210),(568,1130.5)):
            with self.subTest(view=view),self.assertRaises(AssertionError):
                decode_long_title(title,'a'*32,0,view)
        with self.assertRaises(AssertionError):
            decode_long_title('PENLONG1:'+json.dumps(dict(value,rect=[350,70,220,64])),'a'*32,0,(568,1130))

    def test_known_gpu_ownership_reaches_host_preflight_without_device_mutation(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
            root=Path(directory);archive=write_preflight_archive(root,gpu=True)
            argv=['trial','--serial','MEB0400008900794','--archive',str(archive),'--output',str(root/'output'),
                '--gpu-actions','--retained-gpu-ownership',str(root/'ownership.json'),
                '--fixture-directory','unused','--ime-long-text-actions']
            with patch.object(sys,'argv',argv), \
                    patch('ordinary_package_trial.require_image_module',side_effect=RuntimeError('host preflight boundary')), \
                    patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(RuntimeError,'host preflight boundary'):
                    ordinary_package_trial.main()
                device.assert_not_called()
            self.assertFalse((root/'output').exists())

    def test_metadata_is_bounded_owned_and_typed(self):
        value=state();encode=lambda v:'PENLONG1:'+json.dumps(v)
        self.assertEqual(decode_long_title(encode(value),'a'*32,1),value)
        self.assertIsNone(decode_long_title('not ready','a'*32,0))
        for key,bad in [('s','foreign'),('v',True),('n',0),('units',True),('units',8193),('initial',1),
                ('view',[266,880]),('selection',[5001,5001]),('maxlength',4096),('rect',[350,70,900,64])]:
            with self.subTest(key=key),self.assertRaises(AssertionError):decode_long_title(encode(dict(value,**{key:bad})),'a'*32,0)
        with self.assertRaises(AssertionError):decode_long_title(encode(value),'a'*32,2)
        with self.assertRaises(AssertionError):decode_long_title('PENLONG1:'+' '*2048,'a'*32,0)

    def test_real_validation_rejects_both_silent_truncation_and_blocked_input(self):
        before=state();after=dict(before,n=2,units=5001,initial=False,appended=True,inputs=1,selection=[5001,5001])
        validate_long_edit(before,before,'unchanged-confirm')
        validate_long_edit(before,after,'append-confirm')
        validate_long_edit(after,after,'cancel')
        clipped=dict(before,units=4096,initial=False,selection=[4096,4096],inputs=1)
        with self.assertRaisesRegex(AssertionError,'truncated or changed'):validate_long_edit(before,clipped,'unchanged-confirm')
        for invalid in (before,clipped,dict(after,trusted=False)):
            with self.subTest(invalid=invalid),self.assertRaises(AssertionError):validate_long_edit(before,invalid,'append-confirm')
        with self.assertRaisesRegex(AssertionError,'cancellation'):validate_long_edit(after,before,'cancel')

    def test_unsafe_workload_combinations_refuse_before_archive_or_device_access(self):
        for serial,extra in [('phone',[]),('MEB0400008900794',['--gpu-actions']),
                ('MEB0400008900794',['--capture-actions']),('MEB0400008900794',['--browser-mode','rotate90'])]:
            argv=['trial','--serial',serial,'--archive','absent','--output','unused',
                '--fixture-directory','unused','--ime-long-text-actions',*extra]
            with self.subTest(serial=serial,extra=extra),patch.object(sys,'argv',argv),\
                    patch('ordinary_package_trial.verify_ordinary_launch_archive') as archive,\
                    patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Long-field IME requires'):ordinary_package_trial.main()
                archive.assert_not_called();device.assert_not_called()


if __name__=='__main__':unittest.main()

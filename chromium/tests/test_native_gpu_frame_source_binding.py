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
"""Exercise real main admission before any archive/device IO."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import miniapp_rotation_trial as trial


class FrameSourceBindingTests(unittest.TestCase):
    def arguments(self):
        return ['trial', '--serial', 'MEA2300009007113', '--device-profile', 'y02',
            '--native-stock-gpu', '--gpu-actions', '--gpu-frame-integrity-actions',
            '--archive', '/not-an-archive', '--output', '/not-an-output',
            '--fixture-directory', str(Path(__file__).parent / 'fixtures')]

    def test_source_change_during_first_import_rejected_before_archive_or_device(self):
        with patch.dict(sys.modules), patch.object(sys, 'argv', self.arguments()), \
                patch.object(trial, 'frame_observer_inputs', create=True,
                    side_effect=[{'version': 'before'}, {'version': 'after'}]) as pin, \
                patch.object(trial.subprocess, 'run') as run, \
                patch.object(trial.subprocess, 'check_output') as output:
            sys.modules.pop('native_gpu_frame_trial', None)
            sys.modules.pop('native_gpu_frame_integrity', None)
            with self.assertRaisesRegex(AssertionError, 'Frame observer changed during import'):
                trial.main()
            self.assertEqual(pin.call_count, 2)
            run.assert_not_called(); output.assert_not_called()

    def test_cached_frame_helper_is_not_relabelled_as_current_source(self):
        cached = SimpleNamespace(scope=Mock(side_effect=AssertionError('stale scope executed')))
        with patch.dict(sys.modules, {'native_gpu_frame_trial': cached}), \
                patch.object(sys, 'argv', self.arguments()), \
                patch.object(trial, 'frame_observer_inputs', create=True, return_value={'pin': 'current'}), \
                patch.object(trial.subprocess, 'run') as run, \
                patch.object(trial.subprocess, 'check_output') as output:
            with self.assertRaisesRegex(AssertionError, 'Frame observer must be imported after source pinning'):
                trial.main()
            cached.scope.assert_not_called()
            run.assert_not_called(); output.assert_not_called()


if __name__ == '__main__':
    unittest.main()

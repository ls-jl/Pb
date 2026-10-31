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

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
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from native_process_sample import device_fd_present, stat_identity
from remote_shell import checked_shell


def local_shell(command):
    return checked_shell(command, lambda wrapped: subprocess.check_output(
        ['sh', '-c', wrapped], text=True, stderr=subprocess.STDOUT, timeout=5))


class DeviceFDTests(unittest.TestCase):
    def setUp(self):
        self.pid = os.getpid()
        self.birth = stat_identity(Path(f'/proc/{self.pid}/stat').read_text())['birth']

    def test_real_open_closed_and_absent_targets(self):
        with tempfile.TemporaryDirectory(prefix='pen fd-') as temporary:
            target = Path(temporary) / "node 'with quotes'"
            with target.open('wb'):
                self.assertTrue(device_fd_present(local_shell, self.pid, self.birth, str(target)))
                self.assertFalse(device_fd_present(local_shell, self.pid, self.birth, str(target)+'-absent'))
            self.assertFalse(device_fd_present(local_shell, self.pid, self.birth, str(target)))

    def test_unreadable_existing_links_are_not_treated_as_closed(self):
        def denied(command):
            if command.startswith('test -r '):
                command = 'readlink() { return 1; }; ' + command
            return local_shell(command)
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            device_fd_present(denied, self.pid, self.birth, '/dev/null')
        self.assertEqual(failure.exception.returncode, 72)

    def test_identity_and_transport_errors_fail_closed(self):
        with self.assertRaisesRegex(AssertionError, 'owner changed'):
            device_fd_present(local_shell, self.pid, str(int(self.birth)+1), '/dev/null')
        changed_identity = False
        def changed(command):
            nonlocal changed_identity
            if command.startswith('test -r '):
                changed_identity = True
                return 'PEN_DEVICE_FD=1'
            raw = local_shell(command)
            if changed_identity:
                end = raw.rfind(')') + 2
                fields = raw[end:].split()
                fields[19] = str(int(fields[19])+1)
                return raw[:end] + ' '.join(fields)
            return raw
        with self.assertRaisesRegex(AssertionError, 'owner changed'):
            device_fd_present(changed, self.pid, self.birth, '/dev/null')
        def failed(command):
            raise subprocess.CalledProcessError(1, ['redacted'])
        with self.assertRaises(subprocess.CalledProcessError):
            device_fd_present(failed, self.pid, self.birth, '/dev/null')

    def test_malformed_reply_and_unsafe_pid_are_refused(self):
        def malformed(command):
            return 'anything' if command.startswith('test -r ') else local_shell(command)
        with self.assertRaisesRegex(AssertionError, 'Malformed FD'):
            device_fd_present(malformed, self.pid, self.birth, '/dev/null')
        with self.assertRaises(AssertionError):
            device_fd_present(local_shell, '1;exit 0', self.birth, '/dev/null')


if __name__ == '__main__':
    unittest.main()

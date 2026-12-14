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
"""Exercise the real bounded log reader against real rename/truncate operations."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from app_log_window import AppLogWindow, LogChanged


def shell(command):
    return subprocess.check_output(['sh', '-c', command], text=True).replace('\n', '\r\n')


class AppLogTests(unittest.TestCase):
    def test_append_is_nonconsuming_private_and_handles_split_utf8(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'app.log';path.write_bytes(b'private-prefix\xe4')
            window = AppLogWindow(shell, str(path))
            with path.open('ab') as stream:stream.write(b'\xb8\xad\nkeyboard panel id=request\n')
            first = window.read()
            self.assertTrue(first.endswith('\nkeyboard panel id=request\n'))
            self.assertEqual(window.read(), first)
            self.assertNotIn('private-prefix', json.dumps(window.record))
            self.assertEqual(window.record['reads'], 2)
            self.assertEqual(window.record['maximum_rotation_depth'], 0)

    def test_two_rename_rotations_keep_the_entire_ordered_window(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'app.log';path.write_text('prefix\n')
            window = AppLogWindow(shell, str(path))
            with path.open('a') as stream:stream.write('old-tail\n')
            path.rename(str(path)+'.0');path.write_text('middle\n')
            Path(str(path)+'.0').rename(str(path)+'.1')
            path.rename(str(path)+'.0');path.write_text('new\n')
            self.assertEqual(window.read(), 'old-tail\nmiddle\nnew\n')
            self.assertEqual(window.read(), 'old-tail\nmiddle\nnew\n')
            self.assertEqual(window.record['maximum_rotation_depth'], 2)

    def test_truncation_prefix_change_and_lost_inode_never_reset_to_zero(self):
        for fault in ('short', 'rewritten', 'lost', 'gap'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as root:
                path = Path(root)/'app.log';path.write_bytes(b'x'*512)
                window = AppLogWindow(shell, str(path))
                with path.open('rb') as keep_original_inode:
                    if fault=='short':path.write_text('new')
                    elif fault=='rewritten':path.write_bytes(b'y'*600)
                    elif fault=='lost':path.unlink();path.write_text('new')
                    else:path.rename(str(path)+'.1');path.write_text('new')
                    with self.assertRaises(LogChanged):window.read()
                    self.assertGreaterEqual(keep_original_inode.fileno(),0)
                self.assertEqual(window.offset,512);self.assertEqual(window.record['reads'],0)

    def test_rotation_during_read_retries_identity_not_missing_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'app.log';path.write_text('prefix\n')
            window=AppLogWindow(shell,str(path))
            with path.open('a') as stream:stream.write('before\n')
            rotated=[]
            def racing(command):
                if command.startswith('tail ') and not rotated:
                    path.rename(str(path)+'.0');path.write_text('after\n');rotated.append(True)
                return shell(command)
            window.shell=racing
            self.assertEqual(window.read(),'before\nafter\n')
            self.assertEqual(window.record['maximum_rotation_depth'],1)
            self.assertEqual(window.record['reads'],1)

    def test_cursor_capture_rotation_is_before_the_trigger_and_can_retry(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'app.log';path.write_text('original-prefix\n');rotated=[]
            def racing(command):
                if command.startswith('tail ') and not rotated:
                    path.rename(str(path)+'.0');path.write_text('fresh-prefix\n');rotated.append(True)
                return shell(command)
            window=AppLogWindow(racing,str(path))
            with path.open('a') as stream:stream.write('request-evidence\n')
            self.assertEqual(window.read(),'request-evidence\n')
            self.assertEqual(window.record['maximum_rotation_depth'],0)

    def test_capacity_and_symlinks_are_refused_before_reading_unknown_data(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'app.log';path.write_text('prefix\n');window=AppLogWindow(shell,str(path))
            with path.open('a') as stream:stream.write('x'*100)
            with patch('app_log_window.MAX_BYTES',64),self.assertRaisesRegex(AssertionError,'capacity'):
                window.read()
            Path(str(path)+'.0').symlink_to(path)
            with self.assertRaisesRegex(AssertionError,'Unsafe app-log entry'):window.read()
            self.assertEqual(window.record['reads'],0)


if __name__=='__main__':unittest.main()

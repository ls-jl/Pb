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
"""ABI checker and sysroot boundaries without downloading an SDK."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_firmware_abi import Interface, compare
from glibc231_sdk import relocate


class AbiTest(unittest.TestCase):
    def test_required_version_uses_named_provider_but_symbol_can_come_from_libc(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ('libpthread.so.0', 'libc.so.6', 'consumer'):
                (root/name).touch()
            old = 'GLIBC_2.17'
            paths = [('consumer', root/'consumer')]
            objects = {
                'consumer': Interface(('libpthread.so.0', 'libc.so.6'),
                    (('libpthread.so.0', old),), (('libpthread.so.0', old, 'wait'),)),
                'libpthread.so.0': Interface(versions=frozenset({old})),
                'libc.so.6': Interface(versions=frozenset({old}), exports=frozenset({('wait', old)})),
            }
            with patch('check_firmware_abi.interface', side_effect=lambda p: objects[p.name]):
                self.assertEqual({}, compare(paths, [root]))
                objects['libpthread.so.0'] = Interface()
                self.assertEqual({'consumer': ['libpthread.so.0: missing version GLIBC_2.17']},
                                 compare(paths, [root]))
                objects['libpthread.so.0'] = Interface(versions=frozenset({old}))
                objects['libc.so.6'] = Interface()
                self.assertEqual({'consumer': ['libpthread.so.0:wait@GLIBC_2.17']}, compare(paths, [root]))

    def test_symlink_relocation_only_for_owned_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root/'lib').mkdir()
            (root/'usr/lib').mkdir(parents=True)
            (root/'lib/libdl.so.2').touch()
            link = root/'usr/lib/libdl.so'
            link.symlink_to('/lib/libdl.so.2')
            with self.assertRaises(FileNotFoundError):
                relocate(root)
            self.assertEqual(str(link.readlink()), '/lib/libdl.so.2')
            (root/'.chromium-glibc231-sdk').write_text('arm64-debian-bullseye\n')
            relocate(root)
            self.assertEqual(link.resolve(), root/'lib/libdl.so.2')
            self.assertFalse(link.readlink().is_absolute())
            relocate(root)


if __name__ == '__main__':
    unittest.main()

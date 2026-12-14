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
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import audit_sdk_host_abi as abi


class HostAbi(unittest.TestCase):
    def report(self):
        return dict(units={'sdk/'+name:dict(dynamic_exports=['provided','unprovided'],
                                   initializers=['.init_array']) for name in abi.CANDIDATES})

    def test_intersections_are_not_clearance(self):
        with patch.object(abi, 'inspect', return_value=('a'*64, {'provided'}, {'unprovided'})):
            result = abi.audit(self.report(), [Path('host.so')])
        self.assertFalse(result['deletion_approved'])
        self.assertFalse(result['cxx_layout_verified'])
        for row in result['firmware'][0]['candidates']:
            self.assertEqual(row['host_provides'], ['provided'])
            self.assertEqual(row['host_requests'], ['unprovided'])
            self.assertFalse(row['safe_to_remove'])

    def test_incomplete_candidate_or_firmware_is_rejected(self):
        row = self.report()
        del row['units']['sdk/'+abi.CANDIDATES[0]]
        with self.assertRaises(ValueError):
            abi.audit(row, [Path('host.so')])
        with self.assertRaises(ValueError):
            abi.audit(self.report(), [])

    def test_non_elf_is_not_abi_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'host.so'
            path.write_bytes(b'not an ELF')
            with self.assertRaises(Exception):
                abi.inspect(path)


if __name__ == '__main__':
    unittest.main()

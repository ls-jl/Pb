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
"""Confirm the narrowed disposition, not exclusive ownership."""
import hashlib,json
from pathlib import Path
import unittest
from capsule_origin import approved
from license_headers import native_review, native_header_change, historical

ROOT=Path(__file__).resolve().parents[1]


class Disposition(unittest.TestCase):
    def test_exact_reviewed_scope_and_preserved_headers(self):
        old=json.loads((ROOT/'docs/licensing/contributor-rights.json').read_bytes())
        new=json.loads((ROOT/'docs/licensing/contributor-disposition-20261214.json').read_bytes())
        self.assertFalse(new['ownership_confirmed'])
        self.assertFalse(new['exclusive_rights_claimed'])
        expected={r['path']:r['sha256'] for r in old['priority']}
        actual={r['path']:r['reviewed_sha256'] for r in new['files']}
        self.assertEqual(len(new['files']),12)
        self.assertEqual(actual,expected)
        corrected=approved(ROOT)
        for r in new['files']:
            data=historical(r['path'],(ROOT/r['path']).read_bytes())
            if r['path'] in native_review():
                self.assertEqual(native_review()[r['path']]['before'], r['reviewed_sha256'])
                self.assertEqual(native_header_change(r['path'],data)[0],data)
                continue
            if r['path'] in corrected:
                self.assertEqual(hashlib.sha256(data).hexdigest(),corrected[r['path']])
                continue
            self.assertEqual(hashlib.sha256(data).hexdigest(),r['reviewed_sha256'])
            self.assertIn(b'BSD-style license', data[:300])
            self.assertEqual(r['decision'],'retain-existing-bsd')
            self.assertFalse(r['whole_file_alternative_grant'])


if __name__=='__main__':unittest.main()

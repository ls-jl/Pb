# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Confirm the narrowed disposition, not exclusive ownership."""
import hashlib,json
from pathlib import Path
import unittest
from capsule_origin import approved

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
            data=(ROOT/r['path']).read_bytes()
            if r['path'] in corrected:
                self.assertEqual(hashlib.sha256(data).hexdigest(),corrected[r['path']])
                continue
            self.assertEqual(hashlib.sha256(data).hexdigest(),r['reviewed_sha256'])
            self.assertIn(b'BSD-style license', data[:300])
            self.assertEqual(r['decision'],'retain-existing-bsd')
            self.assertFalse(r['whole_file_alternative_grant'])


if __name__=='__main__':unittest.main()

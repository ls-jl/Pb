# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Exercise actual rights evidence checks, without granting rights."""
import copy
import unittest
from unittest.mock import patch
import audit_contributor_rights as audit


class RightsTests(unittest.TestCase):
    def setUp(self):
        self.record = audit.load_register()

    def test_actual_evidence_not_authorization(self):
        result = audit.check(self.record)
        self.assertEqual(result['bsd_files_checked'], 221)
        self.assertEqual(result['frozen_priority_entries'], 12)
        self.assertEqual(result['current_capsule_reviewed'], 2)
        self.assertEqual(result['priority_unconfirmed'], 10)
        self.assertFalse(result['rights_confirmed'])
        self.assertFalse(result['authorization_granted'])

    def test_cannot_promote_to_grant(self):
        for key, value in [('mode', 'approved'), ('authorizations', ['signed']),
                           ('boundary', dict(audit.BOUNDARY, automatic_authorization=True))]:
            with self.subTest(key=key):
                row = copy.deepcopy(self.record)
                row[key] = value
                with self.assertRaises(ValueError):
                    audit.check(row)

    def test_cannot_change_file_or_claim_confirmation(self):
        for field, value in [('status','approved'), ('sha256','0'*64), ('authorized_uses',['redistribution'])]:
            with self.subTest(field=field):
                row = copy.deepcopy(self.record)
                row['priority'][0][field] = value
                with self.assertRaises(ValueError):
                    audit.check(row)

    def test_unsafe_evidence_paths(self):
        for path in ('../LICENSE','/etc/passwd'):
            with self.assertRaises(ValueError):
                audit.read_bytes(path)

    def test_require_confirmed_is_not_success(self):
        with patch.object(audit, 'check', return_value={}):
            self.assertEqual(audit.main(['--require-confirmed','--json']), 2)


if __name__ == '__main__':
    unittest.main()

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
        self.assertEqual(result['current_native_reviewed'], 96)
        self.assertEqual(result['current_mixed_reviewed'], 70)
        self.assertEqual(result['priority_unconfirmed'], 0)
        self.assertEqual(result['working_tree_drift'], [])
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

    def test_draft_is_not_a_grant(self):
        name='chromium/embedder/pen_window.cc'
        draft=audit.draft_schedule([name])
        self.assertFalse(draft['authorization_granted'])
        self.assertIn('Window::RotateOrientation',draft['files'][name]['review_locations'])
        self.assertEqual(draft['files'][name]['authorized_uses'],[])
        for paths in ([],[name,name],['chromium/'],['licenses/mali/source.json'],
                      ['chromium/embedder/pen_badging.cc'],['tools/diagnostics/drm_fb_dump.c']):
            with self.assertRaises(ValueError):
                audit.draft_schedule(paths)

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

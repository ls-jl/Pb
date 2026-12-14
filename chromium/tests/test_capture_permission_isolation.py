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
"""Reject stale/cross-document permission evidence in the real capture actor."""
import copy
import unittest
from native_capture_frame_checks import validate_permission_snapshot,initial_permission_events


def page(parent='granted',child='prompt'):
    owner=lambda microphone,camera:dict(permissions=dict(microphone=microphone,camera=camera),
        permissionEvents=[],permissionError='')
    return dict(**owner(parent,'prompt'),child=owner('prompt',child))


class CapturePermissionIsolation(unittest.TestCase):
    def test_cold_foreground_prompt_events_are_not_autogrants(self):
        owner={'events':[dict(name='microphone',state='prompt'),dict(name='camera',state='prompt')]}
        self.assertEqual(initial_permission_events(owner),owner['events'])
        for state in ('granted','pending','unknown'):
            with self.subTest(state=state),self.assertRaises(AssertionError):
                initial_permission_events({'events':owner['events']+[dict(name='camera',state=state)]})

    def test_independent_masks_and_revocation(self):
        for parent in ('prompt','granted'):
            for child in ('prompt','granted'):
                result=validate_permission_snapshot(page(parent,child),parent,child)
                self.assertEqual(result['parent']['permissions'],dict(microphone=parent,camera='prompt'))
                self.assertEqual(result['child']['permissions'],dict(microphone='prompt',camera=child))

    def test_old_or_shared_grant_cannot_pass(self):
        for owner,permission in (('parent','microphone'),('parent','camera'),('child','camera'),('child','microphone')):
            for wrong in ('pending','denied','granted',True,None):
                value=page();target=value if owner=='parent' else value['child']
                if wrong==target['permissions'][permission]:continue
                target['permissions'][permission]=wrong
                with self.subTest(owner=owner,permission=permission,wrong=wrong),self.assertRaises(AssertionError):
                    validate_permission_snapshot(value,'granted','prompt')
        with self.assertRaises(AssertionError):validate_permission_snapshot(page('denied'),'denied','prompt')

    def test_missing_failed_or_unbounded_observer_is_not_a_pass(self):
        for owner in ('parent','child'):
            for fault in ('missing','error','no-events','long-events','bad-event'):
                value=page();target=value if owner=='parent' else value['child']
                if fault=='missing':del target['permissionError']
                if fault=='error':target['permissionError']='NotSupportedError'
                if fault=='no-events':del target['permissionEvents']
                if fault=='long-events':target['permissionEvents']=[dict(name='camera',state='prompt')]*17
                if fault=='bad-event':target['permissionEvents']=[dict(name='camera',state='prompt',foreign=True)]
                with self.subTest(owner=owner,fault=fault),self.assertRaises(AssertionError):
                    validate_permission_snapshot(value,'granted','prompt')
        with self.assertRaises(AssertionError):validate_permission_snapshot(dict(page(),child=None),'granted','prompt')

    def test_retained_events_are_copied(self):
        value=page();value['permissionEvents']=[dict(name='microphone',state='granted')]
        before=copy.deepcopy(value)
        result=validate_permission_snapshot(value,'granted','prompt')
        self.assertEqual(value,before)
        result['parent']['events'][0]['state']='denied'
        result['parent']['events'].clear();result['parent']['permissions']['microphone']='denied'
        self.assertEqual(value,before)


if __name__=='__main__':unittest.main()

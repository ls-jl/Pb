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
import base64
import unittest
from unittest.mock import patch
from native_driver_search import SEARCH,selected_environment,observe

SESSION='a'*32
RUNTIME='/userdisk/pen-fixture/runtime'


def encoded(extra=()):
    values=[*(f'{key}={value}' for key,value in SEARCH.items()),'CHROMIUM_SESSION_ID='+SESSION,*extra]
    return base64.b64encode(('\0'.join(values)+'\0').encode()).decode()


class DriverSearchTests(unittest.TestCase):
    def test_allowlisted_projection_never_returns_unrelated_secrets(self):
        self.assertEqual(selected_environment(encoded(['TOKEN=not-for-log','TEXT=line1\nline2']),SESSION),SEARCH)

    def test_missing_duplicate_selector_and_foreign_session_fail(self):
        for data,session in ((encoded(['GBM_BACKEND=foreign']),SESSION),
                (encoded(['GBM_DRIVERS_PATH=/foreign']),SESSION),
                (encoded(['__EGL_VENDOR_LIBRARY_FILENAMES=/foreign.json']),SESSION),
                (encoded(), 'b'*32),('',SESSION),('%%%=',SESSION)):
            with self.subTest(data=data),self.assertRaises((AssertionError,ValueError)):
                selected_environment(data,session)

    def test_empty_value_is_preserved_and_truncation_rejected(self):
        self.assertEqual(selected_environment(encoded(),SESSION)['__EGL_VENDOR_LIBRARY_FILENAMES'],'')
        padded=base64.b64decode(encoded()).replace(b'\0',b'\0\0\0')+b'\0'*64
        self.assertEqual(selected_environment(base64.b64encode(padded).decode(),SESSION),SEARCH)
        with self.assertRaisesRegex(AssertionError,'Malformed'):
            selected_environment(encoded(['not-an-environment-entry']),SESSION)
        with self.assertRaisesRegex(AssertionError,'Incomplete'):
            selected_environment(base64.b64encode(b'key=value').decode(),SESSION)

    def fixture(self,foreign=False,changed=False,accelerated=False):
        roles={10:('browser','pen_browser'),11:('renderer','pen_browser'),12:('weston','weston')}
        if accelerated:roles[13]=('gpu','pen_browser')
        identities={}
        def shell(command):
            if command=='pidof pen_browser weston':return ' '.join(map(str,roles))
            pid=next((p for p in roles if '/proc/'+str(p)+'/' in command),None)
            self.assertIsNotNone(pid)
            role,exe=roles[pid]
            if command.startswith('readlink'):return RUNTIME+'/'+exe
            if command.startswith('base64'):
                self.assertIn(role,('browser','weston'),'Never interpret relocated child environ as getenv')
                return encoded()
            if command.startswith('tr '):return RUNTIME+'/'+exe+(' --type='+('gpu-process' if role=='gpu' else role) if role not in ('browser','weston') else '')
            identities[pid]=identities.get(pid,0)+1
            parent=10 if role not in ('browser','weston') else 1
            return str(pid)+' (owned) S '+str(parent)+' '+('0 '*17)+('42' if changed and identities[pid]>1 else '41')
        def mappings(*args):
            pid=int(args[2]);role=roles[pid][0]
            return ([RUNTIME+'/lib/libgbm.so.1']+
                ([RUNTIME+'/gpu/mali/lib/libmali.so.1'] if accelerated and role in ('gpu','weston') else [])+
                (['/usr/lib/dri/swrast_dri.so'] if foreign else []),dict(complete=True))
        return shell,mappings

    def test_real_observer_requires_complete_roles_and_rejects_external_mapping(self):
        for accelerated in (False,True):
            shell,mappings=self.fixture(accelerated=accelerated)
            with patch('native_driver_search.snapshot_paths',side_effect=mappings):
                result=observe(shell,RUNTIME,SESSION,accelerated,'/userdisk/pen-fixture/proc-maps')
            self.assertEqual(len(result['processes']),4 if accelerated else 3)
            self.assertFalse(result['raw_environment_retained'])
            for row in result['processes']:
                child=row['role'] not in ('browser','weston')
                self.assertEqual(row['search'] is None,child)
                if child:self.assertEqual(row['browser_ancestry'][-1]['pid'],10)
            shell,mappings=self.fixture(foreign=True,accelerated=accelerated)
            with patch('native_driver_search.snapshot_paths',side_effect=mappings),self.assertRaisesRegex(AssertionError,'External graphics'):
                observe(shell,RUNTIME,SESSION,accelerated,'/userdisk/pen-fixture/proc-maps')

    def test_identity_change_and_native_reader_failure_are_not_absence_proof(self):
        shell,mappings=self.fixture(changed=True)
        with patch('native_driver_search.snapshot_paths',side_effect=mappings),self.assertRaisesRegex(AssertionError,'Process changed'):
            observe(shell,RUNTIME,SESSION,False,'/userdisk/pen-fixture/proc-maps')
        shell,_=self.fixture()
        with patch('native_driver_search.snapshot_paths',side_effect=RuntimeError('unreadable maps')),self.assertRaisesRegex(RuntimeError,'unreadable'):
            observe(shell,RUNTIME,SESSION,False,'/userdisk/pen-fixture/proc-maps')

    def test_mali_in_browser_or_missing_roles_are_rejected(self):
        shell,mappings=self.fixture(accelerated=True)
        def leaked(*args):
            paths,metadata=mappings(*args)
            return paths+[RUNTIME+'/gpu/mali/lib/libmali.so.1'],metadata
        with patch('native_driver_search.snapshot_paths',side_effect=leaked),self.assertRaisesRegex(AssertionError,'Mali escaped'):
            observe(shell,RUNTIME,SESSION,True,'/userdisk/pen-fixture/proc-maps')
        def missing(command):return '10' if command=='pidof pen_browser weston' else shell(command)
        with patch('native_driver_search.snapshot_paths',side_effect=mappings),self.assertRaisesRegex(AssertionError,'Incomplete live'):
            observe(missing,RUNTIME,SESSION,False,'/userdisk/pen-fixture/proc-maps')


if __name__=='__main__':unittest.main()

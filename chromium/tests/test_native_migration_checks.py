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
import sys
import types
import unittest
from unittest.mock import patch

from native_migration_checks import audit_restored_session, snapshot, run_restored_session_ui


class RestoredSessionChecksTest(unittest.TestCase):
    def setUp(self):
        hx = lambda text: text.encode().hex().upper()
        self.before = {
            'profiles': [('1','DEFAULT','1','1','1'),('2','OTHER','0','1','1')],
            'settings': [('1',hx('restore_tabs'),hx('1'))],
            'tabs': [('1','7','0',hx('https://example.org/old'),hx('old'),'1'),
                     ('1','8','1',hx('https://example.org/inactive'),hx('inactive'),'0'),
                     ('2','9','0',hx('https://example.org/other'),hx('other'),'1')],
            'navigation': [('1','7','0','0',hx('https://example.org/back')),
                           ('1','8','0','0',hx('https://example.org/inactive-back')),
                           ('2','9','0','0',hx('https://example.org/other-back'))],
            'history': [('1','1','URL','TITLE','1')], 'bookmarks': [('1','1','URL','TITLE','1')],
            'meta': [(hx('active_profile_id'),hx('1'))],
        }
        self.url = 'http://192.168.100.110:49153/data-seat.html'
        self.after = copy.deepcopy(self.before)
        self.after['tabs'][0] = ('1','7','0',hx(self.url),hx('local fixture'),'1')
        self.after['navigation'].insert(1,('1','7','0','1',hx('https://example.org/old')))
        self.after['history'].append(('2','1','LOCAL','TITLE','2'))

    def test_active_navigation_and_other_profile_preservation(self):
        result = audit_restored_session(self.before,self.after,self.url)
        self.assertEqual(result['tabs'],3)
        self.assertTrue(result['inactive_stacks_equal'])
        self.assertNotIn('URL',repr(result))
        self.assertNotIn(self.url,repr(result))

    def test_data_loss_is_rejected(self):
        mutations = [lambda state:state['history'].pop(0),
            lambda state:state['settings'].clear(),lambda state:state['tabs'].pop(),
            lambda state:state['navigation'].pop(),lambda state:state['navigation'].pop(0),
            lambda state:state['bookmarks'].clear()]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                state=copy.deepcopy(self.after);mutation(state)
                with self.assertRaises(AssertionError):audit_restored_session(self.before,state,self.url)

    def test_only_new_persistent_session_marker_is_allowed(self):
        key='session_profile_mode'.encode().hex().upper()
        state=copy.deepcopy(self.after);state['meta'].append((key,'persistent'.encode().hex().upper()))
        audit_restored_session(self.before,state,self.url)
        for value in ('guest','broken',''):
            state['meta'][-1]=(key,value.encode().hex().upper())
            with self.assertRaises(AssertionError):audit_restored_session(self.before,state,self.url)
        state['meta'][-1]=('unexpected'.encode().hex().upper(),'persistent'.encode().hex().upper())
        with self.assertRaises(AssertionError):audit_restored_session(self.before,state,self.url)

    def test_readonly_snapshot_and_remote_failure(self):
        commands=[]
        def shell(command):
            commands.append(command)
            return '1|HEX|1\nDB_STATUS:0\n'
        value=snapshot('/safe/path.sqlite3',shell)
        self.assertEqual(len(value),7)
        self.assertTrue(all('sqlite3 -readonly -batch' in command for command in commands))
        with self.assertRaises(AssertionError):snapshot('/safe/path.sqlite3',lambda _: 'DB_STATUS:1\n')

    def test_actual_collector_handles_flattened_child_titles(self):
        class Client:
            def __init__(self,*_):pass
            def call(self,*_):return {'result':{'value':True}}
            def close(self):pass
        module=types.SimpleNamespace(Client=Client,get_json=lambda _: [
            {'type':'page','url':self.url,'webSocketDebuggerUrl':'local-fixture'}])
        work='/test/work';actions=[]
        def shell(command):
            if '/input-enabled' in command:return '1'
            if 'pidof browser-supervisor' in command:return self.url
            if command=='pidof pen_browser':return '20 10'
            if '/proc/20/cmdline' in command:return '/runtime/pen_browser --type=renderer --other=1\n'
            if '/proc/10/cmdline' in command:return '/runtime/pen_browser\n'+self.url+'\n'
            if command.startswith('readlink /proc/'):return '/runtime/pen_browser'
            if '/chromium.log' in command:return 'Pen session loaded profile=1 tabs=2\nPen tabs positioned count=2 active=7\n'
            self.fail('Unexpected boundary: '+command)
        evidence={}
        with patch.dict(sys.modules,{'cdp_client':module}),patch('native_migration_checks.time.sleep'):
            run_restored_session_ui('http://local',0,self.url,shell,actions.append,work,self.before,evidence,actions.append)
        self.assertEqual([row['role'] for row in evidence['restored_session_ui'][0]['process_roles']],['renderer','browser'])
        self.assertEqual(len(actions),3)  # open, capture, close; never select user pages.


if __name__=='__main__':unittest.main()

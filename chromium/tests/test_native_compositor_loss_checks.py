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
import json
import unittest
from unittest.mock import patch
from native_compositor_loss_checks import compositor_target,run_compositor_loss


class LossTests(unittest.TestCase):
    def setUp(self):
        self.session='a'*32
        self.owner=dict(version='1',pid='42',pgid='42',starttime='99',runtime='/owned/runtime',workdir='/owned/work')
        self.scope=dict(scope='scoped',processes=[dict(pid=51,birth='101',role='weston')])
        self.status=dict(session=self.session,reason='crash',code=93)
        self.rows={'browser-session':self.session,'browser-ready':self.session,'gpu-profile':'gpu',
            'chromium.log':'Pen exit receipt: '+json.dumps(self.status),'weston.log':'GL renderer: Mali-G52'}
        self.calls=[]

    def shell(self,command):
        self.calls.append(command)
        if command.startswith('cat /owned/work/'):
            return self.rows[command.split('/owned/work/',1)[1].split()[0]]
        if command.startswith('test '):return 'PEN_COMPOSITOR_SIGNALLED'
        if command=='pidof pen_browser weston browser-supervisor pen-vis-copy || true':return ''
        self.fail(command)

    def run_loss(self):
        def wait(test,label,seconds):self.assertTrue(test(),label)
        with patch('native_compositor_loss_checks.time.sleep'):
            return run_compositor_loss(self.shell,wait,'/owned/work','/owned/runtime',
                self.session,self.owner,self.scope)

    def test_exact_child_and_ready_gate(self):
        result=self.run_loss()
        self.assertEqual(result['exit_status'],self.status)
        signal=next(c for c in self.calls if c.startswith('test '))
        self.assertIn('42:51:101',signal)
        self.assertIn('/proc/42/exe',signal)
        self.assertIn('/owned/runtime/weston',signal)
        self.assertTrue(signal.endswith('kill -TERM 51 && echo PEN_COMPOSITOR_SIGNALLED'))
        self.assertNotIn('kill -TERM -',signal)

    def test_unscoped_or_ambiguous_target_is_never_signalled(self):
        original=copy.deepcopy(self.scope)
        for value in ([],original['processes']*2,[dict(pid=1,birth='101',role='weston')],
                      [dict(pid=51,birth='bad',role='weston')]):
            self.scope=copy.deepcopy(original);self.scope['processes']=value;self.calls=[]
            with self.assertRaises(AssertionError):self.run_loss()
            self.assertFalse(self.calls)
        self.scope=original;self.owner['pgid']='43'
        with self.assertRaises(AssertionError):self.run_loss()
        self.assertFalse(self.calls)

    def test_unready_or_cpu_session_never_reaches_signal(self):
        for name,value in (('browser-ready',''),('browser-session','b'*32),('gpu-profile','cpu-fallback')):
            original=self.rows.copy();self.rows[name]=value;self.calls=[]
            with self.assertRaises(AssertionError):self.run_loss()
            self.assertFalse(any(c.startswith('test ') for c in self.calls))
            self.rows=original

    def test_wrong_terminal_retry_or_layer_failure_is_not_accepted(self):
        for name,value in (('chromium.log','Pen exit receipt: '+json.dumps(dict(self.status,reason='start_failed'))),
                ('chromium.log','retrying CPU once\n'+self.rows['chromium.log']),
                ('weston.log','BUG: finalizing a layer with views still on it.')):
            original=self.rows.copy();self.rows[name]=value
            with self.assertRaises(AssertionError):self.run_loss()
            self.rows=original


if __name__=='__main__':unittest.main()

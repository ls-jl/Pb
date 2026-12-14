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
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from native_ime_stale_checks import stale_plan, check_stale_responses


REQUEST = dict(id='22222222-2222-4222-8222-222222222222',session='a'*32)
OLD = dict(id='11111111-1111-4111-8111-111111111111',session='a'*32)


class StaleTests(unittest.TestCase):
    def test_plan_never_introduces_a_valid_new_edit_or_current_terminal(self):
        cases=stale_plan(REQUEST,OLD,7)
        self.assertEqual(len(cases),5)
        self.assertEqual(cases[0]['name'],OLD['id']+'.update')
        self.assertFalse(cases[0]['claimed'])
        for row in cases[1:4]:
            self.assertNotEqual(row['payload']['session'],REQUEST['session'])
            self.assertEqual(row['payload']['sequence'],1073741824)
        self.assertEqual(cases[-1]['payload']['sequence'],7)
        self.assertEqual(cases[-1]['name'],REQUEST['id']+'.update')
        self.assertEqual(cases[-1]['payload']['session'],REQUEST['session'])

    def test_invalid_or_foreign_ownership_is_refused(self):
        for request,old,sequence in [(REQUEST,REQUEST,7),(REQUEST,dict(OLD,session='b'*32),7),
                (dict(REQUEST,id='../current'),OLD,7),(REQUEST,OLD,0),(REQUEST,OLD,True),
                (REQUEST,OLD,1073741824)]:
            with self.assertRaises((AssertionError,ValueError)): stale_plan(request,old,sequence)

    def test_actual_collector_oracle_rejects_mutation_before_any_publish(self):
        baseline=dict(ime=dict(value='abc',inputs=2,selection=[3,3],trusted=True))
        changed=copy.deepcopy(baseline);changed['ime']['value']='canary'
        pages=Mock(side_effect=[baseline,changed]);adb=Mock()
        def shell(command):
            if command.startswith('cat ') and command.endswith('current.json'):return json.dumps(REQUEST)
            if command.endswith('/input-enabled'):return '0'
            self.fail('Unexpected mutation: '+command)
        line='Pen keyboard verified id='+REQUEST['id']+' sequence=7 terminal=0 units=3'
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(AssertionError,'changed focused input'):
                check_stale_responses(shell,adb,pages,lambda:line,Mock(),REQUEST,OLD,
                    '/owned/data/browser/chromium','/userdisk/pen-second-sku-fixture',Path(directory))
            self.assertFalse(list(Path(directory).iterdir()));adb.assert_not_called()


if __name__=='__main__': unittest.main()

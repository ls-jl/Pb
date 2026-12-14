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
import sys
import types
import unittest
from unittest.mock import patch
from native_storage_checks import storage_write

class StorageCollectorTest(unittest.TestCase):
    def test_final_round_is_read_only(self):
        value={'ready':True,'cookie':'writea','storage':'writea','db':'writea',
            'marker':'writea','url':'http://fixture/data-seat.html?marker=writea'}
        class Client:
            def __init__(self,*_):pass
            def close(self):pass
            def call(self,method,params):
                assert method=='Runtime.evaluate' and params['expression']=='window.dataProbe?.()'
                return {'result':{'value':value}}
        module=types.SimpleNamespace(Client=Client,get_json=lambda _: [
            {'type':'page','webSocketDebuggerUrl':'fixture'}])
        evidence={};actions=[]
        with patch.dict(sys.modules,{'cdp_client':module}):
            self.assertIsNone(storage_write('local',1,value['url'],actions.append,evidence,True))
        self.assertFalse(actions)
        self.assertTrue(evidence['storage_final_read_only'])
        self.assertEqual(len(evidence['storage_reentry']),1)

    def test_lost_data_fails_before_new_write(self):
        value={'ready':True,'cookie':None,'storage':None,'db':'writea'}
        class Client:
            def __init__(self,*_):pass
            def close(self):pass
            def call(self,*_):return {'result':{'value':value}}
        module=types.SimpleNamespace(Client=Client,get_json=lambda _: [
            {'type':'page','webSocketDebuggerUrl':'fixture'}])
        evidence={};actions=[]
        with patch.dict(sys.modules,{'cdp_client':module}),self.assertRaises(AssertionError):
            storage_write('local',1,'http://fixture',actions.append,evidence)
        self.assertFalse(actions)
        self.assertIsNone(evidence['storage_reentry'][0]['local_storage'])

if __name__=='__main__':unittest.main()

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

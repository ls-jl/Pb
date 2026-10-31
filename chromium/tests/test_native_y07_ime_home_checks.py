import copy
import json
import unittest
from native_y07_ime_home_checks import orderly_home_receipt


class HomeTests(unittest.TestCase):
    def test_current_native_orderly_storage_receipt(self):
        row=dict(reason='host_stop',code=143,shutdown='orderly',session='a'*32)
        def encoded(value):return 'Pen exit receipt: '+json.dumps(value)+'\n'
        saved='Pen shutdown: browser database barrier and storage callbacks completed\n'
        self.assertEqual(orderly_home_receipt(saved+encoded(row),'a'*32),row)
        for key,value in [('reason','diagnostic_timeout'),('code',124),('code','143'),
                ('shutdown','forced'),('session','b'*32)]:
            changed=copy.deepcopy(row);changed[key]=value
            with self.assertRaises(AssertionError):orderly_home_receipt(saved+encoded(changed),'a'*32)
        for raw in (encoded(row), encoded(row)+saved, saved+encoded(row)+encoded(row)):
            with self.assertRaises(AssertionError):orderly_home_receipt(raw,'a'*32)


if __name__=='__main__':unittest.main()

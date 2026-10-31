import copy
import unittest
from native_capture_denial_checks import validate_capture_denial


class CaptureDenialChecks(unittest.TestCase):
    def test_missing_api_insecure_page_or_absent_device_is_not_policy_acceptance(self):
        value={'secure':True,'requests':[dict(kind=kind,trusted=True,focused=True,activated=True,apiAvailable=True,
            outcome='denied',error='NotAllowedError',granted=False) for kind in ('microphone','camera','screen')]}
        validate_capture_denial(value)
        invalid=copy.deepcopy(value);invalid['secure']=False
        with self.assertRaises(AssertionError):validate_capture_denial(invalid)
        for key,wrong in (('trusted',False),('activated',False),('focused',False),('apiAvailable',False),
            ('outcome','timeout'),('granted',True),('error','NotFoundError'),('error','InvalidStateError'),('error','NotSupportedError')):
            invalid=copy.deepcopy(value);invalid['requests'][0][key]=wrong
            with self.subTest(key=key,wrong=wrong),self.assertRaises(AssertionError):validate_capture_denial(invalid)


if __name__=='__main__':unittest.main()

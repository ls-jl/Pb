import copy
import unittest
from native_ime_limit_checks import validate_limit_result,scene_gate_ready


class ImeLimitChecks(unittest.TestCase):
    def test_page_permission_or_old_clear_is_not_new_scene_authority(self):
        initial='Pen diagnostic touch gate: enabled reason=clear\n'
        blocked=initial+'Pen diagnostic touch gate: blocked reason=page-permission\n'
        self.assertFalse(scene_gate_ready(initial,1))
        self.assertFalse(scene_gate_ready(blocked,1))
        self.assertFalse(scene_gate_ready(blocked+'Pen upper-plane visibility: covered\n',1))
        self.assertTrue(scene_gate_ready(blocked+initial,1))
        self.assertFalse(scene_gate_ready(blocked+'Pen diagnostic touch gate: enabled reason=forced\n',1))

    def test_dom_truncation_without_native_confirmation_is_not_success(self):
        result={'terminal':['confirmed','native_value_verified'],'request':{'maxlength':4},
                'page':{'value':'abcq','trusted':True,'inputs':1}}
        validate_limit_result(result,4)
        for key,value in (('terminal',['failed','value_not_verified']),('request',{'maxlength':-1}),
                          ('page',{'value':'abcqq','trusted':True,'inputs':1})):
            invalid=copy.deepcopy(result);invalid[key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_limit_result(invalid,4)
        result['request']['maxlength']=8
        with self.assertRaises(AssertionError):validate_limit_result(result,8,True)
        result['terminal'][1]='native_limit_verified'
        validate_limit_result(result,8,True)


if __name__=='__main__':unittest.main()

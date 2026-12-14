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

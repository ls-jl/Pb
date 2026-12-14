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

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

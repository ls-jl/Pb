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
import unittest

import license_headers as h
from verify_legacy_review import verify


class LegacyHeaders(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(sum(verify().values()),1226)

    def test_mixed_scope_and_unchanged_body(self):
        for path, data in [('frame.vue', b'<template/>\n'), ('test.py', b'#!/usr/bin/python3\nprint(1)\n'),
                           ('JSBrowser.cpp', b'#include "jqutil.h"\n')]:
            group='pb-candidate-unreviewed'
            result,body=h.convert(path,data,group,contributions=True)
            self.assertEqual(body,h.sha(data))
            self.assertNotIn(b'SPDX-License-Identifier:',result)
            self.assertIn(b'Pb-specific modifications only',result)
            self.assertEqual(h.convert(path,result,group,contributions=True),(result,body))
            if data.startswith(b'#!'):
                self.assertTrue(result.startswith(data.splitlines()[0]))

    def test_no_broadening(self):
        row=h.reviewed()['jsapi/src/jsapi_browser/JSBrowser.cpp']
        self.assertTrue(row['contributions_only'])
        data=(h.ROOT/'jsapi/src/jsapi_browser/JSBrowser.cpp').read_bytes()
        with self.assertRaises(ValueError):
            h.check_file('jsapi/src/jsapi_browser/JSBrowser.cpp', dict(row,contributions_only=False),data)


if __name__=='__main__':
    unittest.main()

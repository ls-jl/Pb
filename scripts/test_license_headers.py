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
import ast
from pathlib import Path
import unittest
import license_headers as h


class HeaderTest(unittest.TestCase):
    def test_order_body_and_repeat(self):
        for name, lead, body in (
            ('a.py', '#!/usr/bin/env python3\n# coding: utf-8\n', 'print(1)\n'),
            ('a.sh', '#!/bin/sh\n', 'set -eu\n'),
            ('a.html','<!DOCTYPE html>\n','<html></html>\n'),
            ('a.vue','','<template><div/></template>\n'),
            ('a.md','---\ntitle: Test\n---\n','# Title\n'),
            ('a.less','','a { color: red; }\n'),
            ('a.c','','int x;\n'), ('a.js','',"'use strict';\n")):
            raw=(lead+body).encode()
            data,digest=h.convert(name,raw,'pb-candidate-unreviewed')
            self.assertEqual(h.convert(name,data,'pb-candidate-unreviewed'),(data,digest))
            self.assertTrue(data.startswith(lead.encode()) and data.endswith(body.encode()))
            self.assertEqual(digest,h.sha(raw))
            self.assertEqual(data.count(h.SPDX.encode()),1)
            if name.endswith('.py'):ast.parse(data)

    def test_reject_unknown_or_external(self):
        for name,code in [('a.json',b'{}'),('vendor/a.cc',b'int x;'),
                          ('a.py',b'# Copyright someone\n'),('x.cc',b'// SPDX-License-Identifier: MIT\n'),
                          ('x.h',b'\0')]:
            with self.assertRaises(ValueError):h.convert(name,code,'pb-tools-unreviewed')

    def test_unapproved_change(self):
        with self.assertRaises(ValueError):
            h.check_file('a.cc',dict(before='a',after='b'),b'int unknown;')

    def test_actual_review_rejects_duplicate_or_missing_grant(self):
        name='chromium/embedder/pen_capsule.h'
        raw=(h.ROOT/name).read_bytes()
        row=h.reviewed()[name]
        self.assertEqual(h.check_file(name,row,raw),raw)
        for bad in (raw+raw, raw.replace(h.SPDX.encode(),b'ordinary comment')):
            with self.assertRaises(ValueError):h.check_file(name,row,bad)


if __name__=='__main__':unittest.main()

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
import copy
from unittest.mock import patch
from pathlib import Path
import unittest
import license_headers as h


class HeaderTest(unittest.TestCase):
    def test_independent_license_never_expands_to_core(self):
        marker = b'# SPDX-License-Identifier: AGPL-3.0-only\n'
        self.assertTrue(h.agpl_only('tests/independent.py',b'#!/usr/bin/python3\n'+marker))
        self.assertTrue(h.agpl_only('docs/example.md',b'<!-- SPDX-License-Identifier: AGPL-3.0-only -->\n'))
        for name in ('scripts/build.py','docs/build.py','src/app.js','tests/../core.py'):
            self.assertFalse(h.agpl_only(name,marker))
        self.assertFalse(h.agpl_only('tests/both.py',marker+h.EXCEPTION.encode()))
        self.assertFalse(h.agpl_only('tests/both.py',marker+marker))

    def test_revision_population_and_frozen_records(self):
        additions = {'docs/licensing/contribution-register.json': 'provenance',
                     'docs/licensing/developer-policy-review.zh-CN.md': 'documentation'}
        git = h.git
        def staged(*args):
            if args[0] == 'diff':
                return ('\0'.join(additions)+'\0').encode()
            return git(*args)
        with patch.object(h,'git',side_effect=staged):
            index, ledger = h.revision_plan()
            self.assertEqual(set(ledger['files']),set(additions))
            for name, group in additions.items():
                self.assertEqual(index['excluded'][name],group)
                self.assertEqual(ledger['files'][name],dict(before=None,after=h.sha((h.ROOT/name).read_bytes())))
            additions['docs/licensing/project-scope.json'] = 'provenance'
            with self.assertRaisesRegex(ValueError,'Frozen'):
                h.revision_plan()

    def test_exact_revision(self):
        index, ledger = h.revision_plan()
        self.assertEqual(h.validate_revision(),ledger['files'])
        for name in ('CLA.md','CONTRIBUTING.md','TRADEMARKS.md'):
            data = (h.ROOT/name).read_bytes()
            self.assertEqual(h.historical(name,data),h.baseline(name))
            with self.assertRaises(ValueError):
                h.historical(name,data+b' ')
        for key in ('before','after','missing','extra'):
            altered = copy.deepcopy(ledger)
            if key == 'missing':
                del altered['files']['CLA.md']
            elif key == 'extra':
                altered['files']['unexpected.md'] = {}
            else:
                altered['files']['CLA.md'][key] = '0'*64
            with patch.object(h,'revision_plan',return_value=(index,altered)):
                with self.assertRaisesRegex(ValueError,'paths or bytes'):
                    h.validate_revision()

    def test_changed_notice_cannot_be_refreshed(self):
        for name in ('chromium/embedder/pen_announcements.cc','chromium/embedder/pen_diagnostics.cc'):
            data = (h.ROOT/name).read_bytes()
            with self.assertRaises(ValueError):
                h.live_body(name,h.original_index()['files'][name],data[1:])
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

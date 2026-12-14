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
import collections
import json
import unittest

import license_headers as h
from verify_legacy_review import verify


class LegacyHeaders(unittest.TestCase):
    def test_supplemental_scope(self):
        doc = h.supplemental_review()
        self.assertEqual(doc['expression'],h.DUAL)
        self.assertEqual(doc['exception'],h.EXCEPTION)
        self.assertEqual(doc['notice'],h.contribution_header('example.py').replace('# ','').strip())
        legacy = json.loads((h.ROOT/'docs/licensing/legacy-review.json').read_bytes())['files']
        bsd = json.loads((h.ROOT/'docs/licensing/chromium-attribution.json').read_bytes())['files']
        expected = {n:v['before'] for n,v in legacy.items() if v['decision']=='hold'}
        expected.update({n:v['sha256'] for n,v in bsd.items() if v['group']=='pb-bsd-review'})
        self.assertEqual(len(expected),420)
        self.assertEqual({n:v['before'] for n,v in doc['files'].items()},expected)
        self.assertEqual(collections.Counter(v['decision'] for v in doc['files'].values()),
                         dict(full=42,part=196,map=127,sidecar=1,preserve=54))
        inventory = json.loads((h.ROOT/'docs/licensing/copyright-scope.json').read_bytes())['files']
        for name,row in doc['files'].items():
            data = h.historical(name,(h.ROOT/name).read_bytes())
            decision = row['decision']
            scope = doc['scopes'][row['scope']]
            self.assertTrue(scope['zh'] and scope['en'])
            self.assertEqual(inventory[name]['project_decision'],decision)
            self.assertEqual(inventory[name]['project_scope'],row['scope'])
            self.assertEqual(inventory[name]['group']=='pb-original',decision=='full',name)
            if decision in ('preserve','map','sidecar'):
                self.assertEqual(h.sha(data),row['before'])
                self.assertNotIn(name,h.reviewed())
                if name in bsd:
                    self.assertEqual((decision,row['scope']),('map','bsd'))
                    self.assertEqual(h.sha(data.splitlines()[row['line']-1]),row['line_sha256'])
                continue
            if name==h.DRM_DUMP:
                self.assertEqual(len(data),4285)
                self.assertEqual(h.sha(data),row['before'])
                self.assertEqual('original',row['scope'])
                data=(h.ROOT/name).read_bytes()
                self.assertEqual(h.check_file(name,h.reviewed()[name],data),data)
            else:
                self.assertEqual(h.check_file(name,h.original_index()['files'][name],data),data)
            head = h.header(name) if decision=='full' else h.contribution_header(name)
            self.assertEqual(data.count(head.encode()),1)
            original = data.replace(head.encode(),b'',1)
            self.assertEqual(h.sha(original),row['before'],name)
            if decision=='part':
                self.assertNotIn('SPDX-License-Identifier:',head)
                self.assertIn(scope['zh'],head)
                self.assertIn(scope['en'],head)
            if name.endswith('.py'):
                self.assertEqual(ast.dump(ast.parse(original)),ast.dump(ast.parse(data)))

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

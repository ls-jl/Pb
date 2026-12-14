#!/usr/bin/env python3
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
"""Focused tests; no device, packaging, shared build or full test suite."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('audit_falcon_sdk', Path(__file__).with_name('audit_falcon_sdk.py'))
sdk = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sdk)


class FalconSdkTest(unittest.TestCase):
    def test_current_sdk_lock(self):
        lock = sdk.locked_sdk(sdk.ROOT)
        self.assertEqual(len(lock['files']), 78)
        self.assertEqual(sum(n.endswith('.cpp') for n in lock['files']), 15)

    def test_lock_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / sdk.SDK / 'include/a.h'
            source.parent.mkdir(parents=True)
            source.write_text('original')
            lock = root / sdk.LOCK
            lock.parent.mkdir(parents=True)
            lock.write_text(json.dumps({'files': {'include/a.h': {'sha256': sdk.digest(source)}}}))
            sdk.locked_sdk(root)
            source.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'bytes differ'):
                sdk.locked_sdk(root)
            source.write_text('original')
            extra = source.with_name('extra.h')
            extra.write_text('extra')
            with self.assertRaisesRegex(ValueError, 'inventory differs'):
                sdk.locked_sdk(root)
            extra.unlink()
            source.unlink()
            source.symlink_to(lock)
            with self.assertRaisesRegex(ValueError, 'bytes differ'):
                sdk.locked_sdk(root)
            source.unlink()
            with self.assertRaisesRegex(ValueError, 'inventory differs'):
                sdk.locked_sdk(root)

    def test_depfile_escaped_paths(self):
        self.assertEqual(sdk.dep_paths('a.o: /a/b.cpp ' + '\\\n'
                                      + ' /has\\ space/c.h /hash\\#name.h /money$$.h\n'),
                         ['/a/b.cpp', '/has space/c.h', '/hash#name.h', '/money$$.h'])
        with self.assertRaises(ValueError):
            sdk.dep_paths('not a make rule')

    def test_readelf_symbols(self):
        text = '''Symbol table '.symtab' contains 6 entries:
 Num: Value Size Type Bind Vis Ndx Name
 0: 0000 0 NOTYPE LOCAL DEFAULT UND
 1: 0000 8 FUNC GLOBAL DEFAULT 1 _Zexport
 2: 0000 0 NOTYPE GLOBAL DEFAULT UND JS_New
 3: 0000 0 NOTYPE WEAK DEFAULT UND optional
 4: 0000 8 OBJECT UNIQUE DEFAULT 5 singleton
 5: 0000 8 FUNC LOCAL DEFAULT 1 internal
'''
        found = sdk.symbols(text)
        self.assertEqual([s['name'] for s in found], ['_Zexport', 'JS_New', 'optional', 'singleton'])
        self.assertEqual([s['name'] for s in found if s['undefined']], ['JS_New', 'optional'])

    def test_transitive_all_provider_closure_and_cycles(self):
        a, b, unused = [sdk.SDK + n for n in ('a.cpp', 'b.cpp', 'unused.cpp')]
        units = {'jsapi/src/root.cpp': {'defined': [], 'undefined': ['A', 'firmware']},
                 a: {'defined': ['A'], 'undefined': ['B']},
                 b: {'defined': ['B'], 'undefined': ['A']},
                 unused: {'defined': ['Unused'], 'undefined': []}}
        edges, reached = sdk.dependency_graph(units)
        self.assertEqual(reached, {'jsapi/src/root.cpp', a, b})
        self.assertNotIn('firmware', edges['jsapi/src/root.cpp'])
        duplicate = sdk.SDK + 'weak.cpp'
        units[duplicate] = {'defined': ['B'], 'undefined': []}
        _, reached = sdk.dependency_graph(units)
        self.assertIn(duplicate, reached)

    def test_no_static_absence_becomes_deletion_approval(self):
        unit = {'dynamic_exports': [], 'initializers': []}
        name = sdk.SDK + 'unused.cpp'
        self.assertFalse(sdk.unit_decision(name, unit, set())['safe_to_exclude'])
        for field, value in [('dynamic_exports', ['ABI']), ('initializers', ['.init_array'])]:
            candidate = copy.deepcopy(unit)
            candidate[field] = value
            result = sdk.unit_decision(name, candidate, set())
            self.assertTrue(result['blockers'])
            self.assertFalse(result['safe_to_exclude'])

    def test_path_normalization(self):
        self.assertEqual(sdk.relative('../sdk/a.h', Path('/repo/build'), Path('/repo')), 'sdk/a.h')
        self.assertIsNone(sdk.relative('/outside/a.h', Path('/repo'), Path('/repo')))

    @unittest.skipUnless(os.environ.get('FALCON_SDK_AUDIT_REPORT'), 'optional real-build report')
    def test_real_build_report(self):
        report = json.loads(Path(os.environ['FALCON_SDK_AUDIT_REPORT']).read_text())
        lock = sdk.locked_sdk(sdk.ROOT)
        self.assertEqual(report['source_inputs'], sdk.snapshot(sdk.ROOT))
        self.assertEqual(report['source_lock_sha256'], sdk.digest(sdk.ROOT / sdk.LOCK))
        units = report['units']
        compiled = {n[len(sdk.SDK):] for n in units if n.startswith(sdk.SDK)}
        sources = {n for n in lock['files'] if n.startswith('src/') and n.endswith('.cpp')}
        self.assertEqual(compiled, sources)
        self.assertEqual(report['sdk_sources_not_compiled'], [])
        edges, reached = sdk.dependency_graph(units)
        self.assertEqual(report['sdk_object_reachable'],
                         sorted(n[len(sdk.SDK):] for n in reached if n.startswith(sdk.SDK)))
        observed = {dep for unit in units.values() for dep in unit['sdk_dependencies']}
        manifest = report['depfile_build_inputs']
        self.assertEqual(set(manifest['files']), observed)
        self.assertEqual(set(manifest['files']), compiled | set(report['all_sdk_headers']))
        self.assertEqual(manifest['source_lock_sha256'], report['source_lock_sha256'])
        for name, entry in manifest['files'].items():
            self.assertEqual(entry, lock['files'][name])
        self.assertEqual(report['sdk_headers_not_observed'], sorted(
            {n for n in lock['files'] if n.startswith('include/')} - set(report['all_sdk_headers'])))
        self.assertTrue(report['link_allows_unresolved'])
        self.assertIn('custom_init_jsapis', units['jsapi/src/jsapi_browser/JSBrowserModule.cpp']['dynamic_exports'])
        self.assertEqual(report['safe_build_exclusions'], [])
        for name, unit in units.items():
            self.assertEqual(unit['provider_edges'], edges[name])
            if name.startswith(sdk.SDK):
                self.assertEqual(unit['decision'], sdk.unit_decision(name, unit, reached))
                self.assertFalse(unit['decision']['safe_to_exclude'])
        for edge in report['browser_to_sdk_symbols'].values():
            for symbol, owners in edge.items():
                self.assertIn(symbol, report['interface_symbol_names'])
                self.assertTrue(any(owner.startswith(sdk.SDK) for owner in owners))


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Strict notice coverage/file binding; positive fixtures are not real engines."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine_license_audit import PROJECT, completed_gn, discovery_complete, notice_inputs, run, verify_working_source


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'LICENSE').write_text('Engine fixture license\n')
        (self.root / 'third_party').mkdir()
        (self.root / 'third_party/LICENSE').write_text('Third-party fixture license\n')
        self.metadata = [dict(Name='Engine fixture', URL='https://example.invalid/engine',
            License='BSD-3-Clause', dir='', **{'License File': ['LICENSE']}),
            dict(Name='Dependency fixture', URL='https://example.invalid/dependency',
            License='MIT', dir='third_party', **{'License File': [str(self.root / 'third_party/LICENSE')]})]

    def test_real_bytes_and_absolute_upstream_paths(self):
        components, files = notice_inputs(self.root, self.metadata)
        self.assertEqual(len(components), 2)
        self.assertEqual(set(files), {'LICENSE', 'third_party/LICENSE'})
        self.assertEqual(files['LICENSE']['bytes'], len((self.root / 'LICENSE').read_bytes()))
        old = files['LICENSE']['sha256']
        (self.root / 'LICENSE').write_text('Different notice\n')
        self.assertNotEqual(notice_inputs(self.root, self.metadata)[1]['LICENSE']['sha256'], old)

    def test_upstream_zero_exit_cannot_cover_errors(self):
        components, _ = notice_inputs(self.root, self.metadata)
        self.assertFalse(discovery_complete(True, 'missing metadata', components))
        self.assertFalse(discovery_complete(True, '', components))
        self.assertFalse(discovery_complete(False, '', []))
        self.assertTrue(discovery_complete(False, '', components))

    def test_no_truthy_status_conversion(self):
        for value in ('false', 0, 1, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                discovery_complete(value, '', self.metadata)

    def test_missing_empty_invalid_or_incomplete_metadata(self):
        for field, value in (('Name', ''), ('URL', None), ('License', 2), ('License File', []),
                              ('License File', ['missing'])):
            metadata = copy.deepcopy(self.metadata)
            metadata[1][field] = value
            with self.subTest(field=field, value=value), self.assertRaises((ValueError, FileNotFoundError)):
                notice_inputs(self.root, metadata)
        for content in (b'', b'\xff'):
            (self.root / 'third_party/LICENSE').write_bytes(content)
            with self.subTest(content=content), self.assertRaises(ValueError):
                notice_inputs(self.root, self.metadata)

    def test_missing_third_party_is_not_complete(self):
        for metadata in (None, [], self.metadata[:1]):
            with self.assertRaises(ValueError):
                notice_inputs(self.root, metadata)

    def test_escaping_link_or_relative_path(self):
        external = self.root.parent / (self.root.name + '-external')
        external.write_text('Not this source tree\n')
        self.addCleanup(external.unlink)
        (self.root / 'escape').symlink_to(external)
        for path in ('escape', '../' + external.name, str(external)):
            metadata = copy.deepcopy(self.metadata)
            metadata[1]['License File'] = [path]
            with self.subTest(path=path), self.assertRaises(ValueError):
                notice_inputs(self.root, metadata)

    def controller(self, bad):
        source = self.root
        for name, data in (('tools/licenses/licenses.py', 'upstream tool fixture'),
                ('out/dictpen-arm64/args.gn', 'fixture=true'), ('third_party/README.chromium', 'fixture')):
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
        root = source / 'build-root'
        (root / 'logs').mkdir(parents=True)
        (root / 'logs/gn.json').write_text(json.dumps(dict(state='completed', exit_code=0,
            command=['/bin/true', 'gen', 'out/dictpen-arm64'])))
        def discover(args):
            self.assertEqual(args.gn_target, '//pen_browser')
            self.assertTrue(args.enable_warnings and args.shipped_only)
            self.assertEqual(module._GnBinary(), ['/bin/true'])
            module.FindThirdPartyDeps()
            if bad: print('Error: missing dependency metadata')
            return self.metadata, bad
        generated = []
        module = SimpleNamespace(FindThirdPartyDeps=lambda: ['third_party'],
            _GnBinary=lambda: ['must-not-use-fallback-gn'], _DiscoverMetadatas=discover,
            METADATA_FILE_NAMES={'README.chromium'}, GenerateLicenseFilePlainText=lambda *_: generated.append(True) or 'fixture notice')
        expected = json.loads((PROJECT / 'chromium/sources.json').read_text())['chromium']['revision']
        output = source / 'published'
        with patch('engine_license_audit.load_upstream', return_value=module), \
             patch('engine_license_audit.verify_working_source', return_value='source-verification-fixture'), \
             patch('engine_build.validate_engine_build', return_value={'kind': 'non-executable-engine-fixture'}), \
             patch('engine_license_audit.subprocess.check_output', return_value=expected + '\n'):
            result = run(source, root, output)
        self.assertEqual(generated, [] if bad else [True])
        self.assertEqual(output.exists(), not bad)
        return result, output

    def test_controller_does_not_publish_partial_upstream_success(self):
        report, _ = self.controller(True)
        self.assertFalse(report['discovery_complete'])
        self.assertEqual(report['outputs'], {})
        self.assertIn('missing dependency', report['diagnostics'])

    def test_controller_binds_generated_notices_and_actual_build_gn(self):
        report, output = self.controller(False)
        self.assertTrue(report['discovery_complete'])
        self.assertFalse(report['public_release_accepted'])
        self.assertEqual((output / 'original-notices/LICENSE').read_bytes(), (self.root / 'LICENSE').read_bytes())
        self.assertEqual(report['gn_tool']['path'], '/bin/true')

    def test_unfinished_gn_stage_refused(self):
        (self.root / 'logs').mkdir()
        for stage in (dict(state='running', exit_code=None, command=['/bin/true', 'gen', 'out/dictpen-arm64']),
                dict(state='completed', exit_code=0, command=['/bin/true', 'desc', 'out/dictpen-arm64'])):
            (self.root / 'logs/gn.json').write_text(json.dumps(stage))
            with self.assertRaises(ValueError): completed_gn(self.root)

    def test_changed_source_report_refused_after_real_verification_boundary(self):
        (self.root / 'logs').mkdir()
        report = self.root / 'logs/source-inputs.json'
        report.write_text('built source fixture')
        def changed(*args, **kwargs):
            report.write_text('different unbuilt source fixture')
            return SimpleNamespace(stdout='verification result')
        with patch('engine_license_audit.subprocess.run', side_effect=changed), self.assertRaises(ValueError):
            verify_working_source(self.root, self.root)


if __name__ == '__main__':
    unittest.main()

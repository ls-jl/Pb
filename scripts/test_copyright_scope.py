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
"""Read-only checks: python3 -B scripts/test_copyright_scope.py"""
from collections import Counter
import hashlib
import json
import subprocess
import tomllib
import unittest
from unittest.mock import Mock, patch

if __package__:
    from . import generate_copyright_scope as scope
else:
    import generate_copyright_scope as scope


DUAL_HEADER = ('// SPDX-License-Identifier: ' + scope.DUAL + '\n').encode()


class CopyrightScopeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = scope.inventory()
        cls.files = cls.report['files']

    def test_exact_tracked_set_and_counts(self):
        names = subprocess.check_output(
            ['git', '--no-optional-locks', 'ls-files', '-z'], cwd=scope.ROOT).split(b'\0')
        tracked = {name.decode() for name in names if name and not name.startswith(b'extensions/')}
        self.assertEqual(set(self.files), tracked)
        self.assertIn('chromium/tests/fixtures/extensions/mv3-runtime/background.js', self.files)
        self.assertEqual(self.report['total'], len(tracked))
        self.assertEqual(self.report['counts'], Counter(item['group'] for item in self.files.values()))
        for item in self.files.values():
            self.assertTrue(self.report['groups'][item['group']]['evidence'])
        self.assertEqual(set(self.report['process_isolation']['paths']), scope.ISOLATION)
        self.assertTrue(scope.ISOLATION <= tracked)
        self.assertEqual(self.files['chromium/platform/isolation/role-launch.h']['group'], 'pb-original')
        self.assertIn('chromium/tests/renderer_uid_trial.py', scope.ISOLATION)

    def test_read_only_index_and_conflicts(self):
        with patch.object(subprocess, 'check_output', return_value=b'100644 abc 0\todd name\nx.py\0') as git:
            self.assertEqual(scope.index_paths(), ['odd name\nx.py'])
            self.assertIn('--no-optional-locks', git.call_args.args[0])
            git.return_value = b'100644 abc 2\tunmerged.py\0'
            with self.assertRaises(ValueError):
                scope.index_paths()
            git.return_value = b'120000 abc 0\tlinked.py\0'
            with self.assertRaises(ValueError):
                scope.index_paths()

    def test_exceptions_beat_project_defaults(self):
        for path, group in {
            'chromium/platform/browser-touch-gesture.c': 'pb-relocated',
            'chromium/embedder/pen_extensions_content.cc': 'chromium-bsd-retained',
            'chromium/embedder/pen_cookie_key.h': 'pb-bsd-review',
            'chromium/patches/0240-pen-alsa-single-output.patch': 'chromium-mixed-review',
            'chromium/patches/0460-preserve-pen-touch-clock.patch': 'chromium-mixed-review',
            'chromium/kernel-compat/Makefile': 'kernel-gpl',
            'chromium/kernel-experiments/dma-heap/legacy419/pen_dma_heap_uapi.h': 'kernel-uapi',
            'chromium/tests/fixtures/mali_counter_boundary.h': 'kernel-gpl',
            'chromium/mpp-driver-patches/idle-helper/Kbuild': 'kernel-gpl',
            'chromium/mpp-driver-patches/0001-isolate-encoder-service-and-device-matching.patch': 'mpp-patches',
            'chromium/shared/pen-device-tree.h': 'pb-penchat-owner',
            'chromium/embedder/pen_local_keyboard_layout.h': 'penchat-mixed-review',
            'chromium/input-method/pen_pinyin_engine.cc': 'penchat-attribution-review',
            'src/utils/update-install.js': 'pb-penchat-owner',
            'jsapi/src/jsapi_browser/BrowserUpdateBridge.cpp': 'pb-penchat-owner',
            'chromium/input-method/pen_pinyin_decoder.cc': 'pb-original',
            'chromium/input-method/pen_pinyin_decoder.h': 'pb-original',
            'chromium/input-method/resources/dictionary.data': 'pinyin-resource',
            'jsapi/iot-miniapp-sdk/include/JQuickEnv.h': 'sdk-alibaba-notice',
            'jsapi/iot-miniapp-sdk/include/utils/atomic.h': 'sdk-apache',
            'jsapi/iot-miniapp-sdk/include/utils/atomic-arm64.h': 'sdk-bsd2',
            'jsapi/iot-miniapp-sdk/include/jqutil_v2/JQSignal.h': 'sdk-signal-review',
            'jsapi/iot-miniapp-sdk/src/jqutil_v2/JQRefCpp.cpp': 'sdk-jqutil-no-notice',
            'jsapi/iot-miniapp-sdk/include/looper/Message.h': 'sdk-apache-review',
            'jsapi/iot-miniapp-sdk/include/utils/Functional.h': 'sdk-bsd-review',
            'jsapi/iot-miniapp-sdk/include/quickjs/quickjs.h': 'sdk-quickjs',
            'jsapi/iot-miniapp-sdk/src/jqutil_v2/jqbson.cpp': 'sdk-json11',
            'chromium/tests/fixtures/project-history-baselines.json': 'historical-evidence',
            'chromium/source-delivery/releases/1.1.3.json': 'historical-evidence',
            'chromium/shared/source-origins.json': 'historical-evidence',
            'icon.png': 'artwork',
            'assets/certs/ca-certificates.crt': 'mozilla-ca',
            'assets/licenses/chromium-icon/LICENSE': 'historical-evidence',
            'chromium/third_party/librga/core/3rdparty/libdrm/include/drm/drm.h': 'drm-headers',
        }.items():
            with self.subTest(path=path):
                self.assertEqual(self.files[path]['group'], group)

    def test_penchat_owner_scope_is_limited_to_the_eight_reviewed_adaptations(self):
        grants = scope.owner_grants()
        self.assertEqual(len(grants), 8)
        for path, sha in grants.items():
            self.assertEqual(self.files[path], dict(group='pb-penchat-owner', sha256=sha))
            data = scope.local_file(path).read_bytes()
            self.assertEqual(scope.classify(path, data+b'// additional code'), 'unreviewed')
            self.assertNotEqual(scope.classify('src/new.js', data), 'pb-penchat-owner')
        self.assertFalse(any(n.startswith(scope.IME + 'vendor/') for n in self.files))
        self.assertNotIn(scope.IME + 'provenance/penchat.patch', self.files)
        self.assertEqual(scope.classify('assets/certs/ca-certificates.crt', b'other'), 'unreviewed')

    def test_sdk_evidence_is_exact_and_does_not_spread_to_other_code(self):
        record = scope.sdk_review()
        paths = record['files']
        self.assertEqual(len(paths), 78)
        self.assertEqual(record['archive']['sha256'],
                         '6c765f1db0801b10b8d85224a70bec8c923a1720f79210c0cc5edf8ec9115e47')
        self.assertEqual(set(paths), {n.removeprefix(scope.SDK) for n in self.files if n.startswith(scope.SDK)})
        for name, row in paths.items():
            path = scope.SDK + name
            data = scope.local_file(path).read_bytes()
            self.assertEqual(row, self.files[path])
            self.assertEqual(scope.classify(path, data+b'// changed'), 'sdk-unknown')
            self.assertEqual(scope.classify(scope.SDK+'copied.h', data), 'sdk-unknown')
            group = self.report['groups'][row['group']]
            if row['group'] in ('sdk-bsd2', 'sdk-apache'):
                self.assertIn(b'The Android Open Source Project', data)
                self.assertNotIn(b'Alibaba', data)
                self.assertEqual(group['expression'], 'BSD-2-Clause' if row['group'] == 'sdk-bsd2' else 'Apache-2.0')
            elif row['group'] == 'sdk-quickjs':
                self.assertEqual(row['sha256'], '34f40021c79fe0ec3834137c46686fc772679adcf88195f5de68aa1949382cae')
                self.assertEqual(group['expression'], 'MIT')
            else:
                self.assertNotIn('expression', group)
            if row['group'] in ('sdk-quickjs', 'sdk-json11'):
                notice = 'licenses/' + row['group'].removeprefix('sdk-') + '/LICENSE'
                self.assertIn(scope.local_file(notice).read_bytes().strip(), data)
                if row['group'] == 'sdk-json11':
                    self.assertEqual(group['upstream_expression'], 'MIT')
        # Remove only the three Falcon declaration lines in memory for comparison.
        lines = scope.local_file(scope.SDK+'include/quickjs/quickjs.h').read_bytes().splitlines(keepends=True)
        self.assertIn(b'JS_EvalObject', lines[777])
        self.assertEqual(hashlib.sha256(b''.join(lines[:776]+lines[779:])).hexdigest(),
                         'f27203de2133cdb46c6203c522246fdda5d61146f55c45676ebf332dcdc7d3ca')
        with self.assertRaisesRegex(ValueError, 'snapshot'):
            scope.verify_sdk_archive(scope.local_file('LICENSE'))

    def test_bsd_history_only_matches_reviewed_bytes(self):
        survey = json.loads(scope.local_file(scope.BSD_SURVEY).read_bytes())
        self.assertEqual(survey['total'], 221)
        self.assertEqual(survey['decisions']['owner-review'], 12)
        for name, row in self.files.items():
            if row['group'] not in scope.BSD_GROUPS:
                continue
            self.assertEqual(row['bsd_notice'], 'chromium/embedder/LICENSE')
            old = survey['files'].get(name)
            decision = (old['decision'] if old and old['sha256'] == row['sha256']
                        else 'not-reviewed-at-this-hash')
            self.assertEqual(row['bsd_survey'], decision, name)
            self.assertNotIn('expression', self.report['groups'][row['group']])

    def test_reuse_is_exact_and_non_overriding(self):
        annotations = tomllib.loads(scope.reuse_toml(self.report))['annotations']
        paths = []
        for annotation in annotations:
            self.assertEqual(annotation['precedence'], 'closest')
            self.assertEqual(annotation['SPDX-License-Identifier'], scope.DUAL)
            self.assertEqual(annotation['SPDX-FileCopyrightText'], scope.HOLDER)
            paths.extend(annotation['path'])
        self.assertCountEqual(paths, [p for p, info in self.files.items()
                                      if info['group'] in ('pb-original', 'pb-relocated')])
        for path in paths:
            self.assertNotRegex(path, r'[*?\[\]\\]')
            if path not in scope.RELOCATED:
                data = (scope.ROOT / path).read_bytes()
                self.assertIn(('SPDX-License-Identifier: ' + scope.DUAL).encode(), data[:512], path)
        for lead in self.report['attribution_review']['leads']:
            self.assertTrue(lead['introduced'] and lead['evidence'])
            self.assertTrue(set(lead['paths']).isdisjoint(paths))
        with self.assertRaises(ValueError):
            scope.reuse_toml({**self.report, 'files': {'src/*.js': {'group': 'pb-original'}}})

    def test_unfamiliar_inputs_and_conflicting_headers(self):
        for path in ('new/project.cc', 'src/vendor/copy.js', 'chromium/third_party/new/a.c',
                     'chromium/driver-overlays/new.c', 'src/unknown.bin'):
            self.assertEqual(scope.classify(path, DUAL_HEADER), 'unreviewed', path)
        self.assertEqual(scope.classify('scripts/example.py', b'fixture = """\n' + DUAL_HEADER + b'"""'),
                         'pb-tools-unreviewed')
        for marker in (b'// Copyright 2026 The Chromium Authors', b'// Copyright Other',
                       b'// SPDX-License-Identifier: MIT', b'// BSD-style license'):
            self.assertEqual(scope.classify('src/sample.js', DUAL_HEADER + marker), 'unreviewed')
        self.assertEqual(scope.classify('jsapi/iot-miniapp-sdk/new.h', DUAL_HEADER), 'sdk-unknown')
        self.assertEqual(scope.classify('chromium/patches/new.patch', DUAL_HEADER), 'chromium-mixed-review')

    def test_new_licensing_inputs(self):
        for path, group in {
            'COPYRIGHT': 'project-notices',
            'LICENSING.zh-CN.md': 'project-notices',
            'LICENSES/AGPL-3.0-only.txt': 'project-notices',
            scope.MALI_PERMISSION: 'project-notices',
            'LICENSES/LicenseRef-Pb-Alternative.txt': 'project-notices',
            'licenses/falcon-sdk/README.md': 'vendor-notices',
            'licenses/quickjs/LICENSE': 'vendor-notices',
            'licenses/json11/LICENSE': 'vendor-notices',
            'docs/licensing/third-party-components.json': 'provenance',
            'docs/licensing/historical-releases.json': 'historical-evidence',
            'src/data/pb-legal.js': 'project-notices',
            'chromium/pb_legal.py': 'pb-original',
            'chromium/scripts/build_source_companion.py': 'pb-original',
            'scripts/generate_falcon_legal.py': 'pb-original',
            'scripts/test_falcon_legal.mjs': 'pb-original',
        }.items():
            self.assertEqual(scope.classify(path, scope.local_file(path).read_bytes()), group, path)
            if group == 'pb-original':
                self.assertEqual(scope.classify(path, DUAL_HEADER), 'unreviewed', path)

    def test_stale_paths_include_additions_removals_and_edits(self):
        previous = {'files': {'removed': {}, 'edited': {'sha256': 'old'}, 'stable': {}}}
        current = {'files': {'new': {}, 'edited': {'sha256': 'new'}, 'stable': {}}}
        with patch.object(scope, 'local_file') as file:
            file.return_value.read_bytes.return_value = json.dumps(previous).encode()
            self.assertEqual(scope.changed_paths(current), ['edited', 'new', 'removed'])
            file.return_value.read_bytes.return_value = b'not JSON'
            self.assertEqual(scope.changed_paths(current), [])

    def test_generated_paths_are_covered_without_digest_cycles(self):
        # Simulate both outputs becoming tracked without touching this checkout's index.
        with patch.object(scope, 'index_paths', return_value=sorted(set(self.files) | set(scope.OUTPUTS))):
            outputs = scope.render(scope.inventory())
            self.assertEqual(outputs, scope.render(scope.inventory()))
        files = json.loads(outputs[scope.INVENTORY])['files']
        self.assertEqual({p for p, item in files.items() if item['sha256'] is None}, set(scope.OUTPUTS))
        digest = hashlib.sha256((scope.ROOT / 'LICENSE').read_bytes()).hexdigest()
        self.assertEqual(files['LICENSE']['sha256'], digest)
        for changed in scope.OUTPUTS:
            fake = {p: Mock() for p in scope.OUTPUTS}
            for path, file in fake.items():
                file.read_bytes.return_value = outputs[path] + (b' ' if path == changed else b'')
            with patch.object(scope, 'local_file', side_effect=fake.get):
                self.assertEqual(scope.refresh(outputs), [changed])
            for file in fake.values():
                file.write_bytes.assert_not_called()

    def test_checked_in_outputs_are_current(self):
        self.assertFalse(scope.refresh(scope.render(self.report)), self.report['regenerate'])


if __name__ == '__main__':
    unittest.main()

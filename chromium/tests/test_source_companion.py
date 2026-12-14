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
"""Actual companion writers with bounded local inputs; never access a device."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_source_companion as companion
from build_source_companion import delivery, PROJECT


class Companion(unittest.TestCase):
    def test_compact_source_is_exact_and_deterministic(self):
        with tempfile.TemporaryDirectory() as work:
            a, b = (Path(work)/n for n in ('a.zst', 'b.zst'))
            inputs = {'src/ui.js': (0o644, b'ui'), 'build.sh': (0o755, b'build')}
            companion.write_tar(a, inputs)
            companion.write_tar(b, dict(reversed(list(inputs.items()))))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with self.assertRaisesRegex(ValueError, 'Unexpected module control'):
                delivery.verify_source_tar(a, {'build.sh': delivery.digest(b'build')}, exact=True)
            with self.assertRaisesRegex(ValueError, 'input mismatch'):
                delivery.verify_source_tar(a, {'build.sh': delivery.digest(b'changed')}, exact=False)

    def test_only_source_inputs(self):
        for path, body in [('../bad', b''), ('extensions/addon.js', b''),
                           ('assets/browser-log-upload.json', b'{}'), ('.env', b''),
                           ('binary', b'\x7fELF'), ('src/secret', b'-----BEGIN PRIVATE KEY-----')]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                companion.validate_member(path, body)

    def test_real_component_references_and_historical_scope(self):
        names = PROJECT/'docs/licensing'
        for group in json.loads((names/'third-party-components.json').read_text())['components']:
            for name in group['evidence']:
                self.assertTrue(companion.read(PROJECT, name))
        history = json.loads((names/'historical-releases.json').read_text())
        rows = history['inspected_archives']
        self.assertEqual(len(rows), len({r['amr_sha256'] for r in rows}))
        self.assertGreater(len({r['embedded_notice_sha256'] for r in rows if r['version'] == '1.2.1'}), 1)
        for item in history['index_only']:
            self.assertEqual(item['amr_sha256'], delivery.load_index(PROJECT/item['source_index'])['amr_sha256'])

    def test_spdx_artifact_component_and_file_checksums(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'test.amr'
            with zipfile.ZipFile(path, 'w') as output:
                output.writestr('src/a', b'abc')
                output.writestr('file', b'hello')
            digest = delivery.digest(path.read_bytes())
            with zipfile.ZipFile(path) as archive:
                result = companion.sbom(archive, dict(amr_sha256=digest, version='1.2.1'),
                    dict(components=[dict(name='A', directory='A', license='MIT', files=['LICENSE'])]),
                    '2026-12-13T00:00:00Z')
            self.assertEqual(result['packages'][0]['licenseDeclared'], 'NOASSERTION')
            self.assertIn('LicenseRef-Pb-Alternative', result['packages'][1]['licenseDeclared'])
            self.assertEqual(len(result['relationships']), 4)
            self.assertEqual(result['files'][0]['checksums'][0]['checksumValue'], hashlib.sha1(b'hello').hexdigest())
            target = Path(work)/'sbom.spdx.json'
            companion.write_json(target, result)
            delivery.verify_sbom(target, digest)
            with self.assertRaisesRegex(ValueError, 'AMR SHA256'):
                delivery.verify_sbom(target, '1'*64)


if __name__ == '__main__':
    unittest.main()

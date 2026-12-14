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
"""Offline production CLI path, with no native payload, credentials or AMR."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from audit_frontend import LOCK, ROOT, periodic, registry, verify_bundle


class Frontend(unittest.TestCase):
    scratch = None

    @classmethod
    def setUpClass(cls):
        if cls.scratch is None:
            raise unittest.SkipTest('Run scripts/test_frontend.py with --scratch')
        cls.pins = json.loads(LOCK.read_bytes())
        registry(cls.pins, None)
        cls.images = periodic(cls.pins)
        cls.stage = cls.copy()
        cls.build(cls.stage)
        cls.report = json.loads((cls.stage / 'frontend-bundle.json').read_bytes())

    @classmethod
    def copy(cls):
        temporary = tempfile.TemporaryDirectory(prefix='falcon-', dir=cls.scratch)
        cls.addClassCleanup(temporary.cleanup)
        stage = Path(temporary.name)
        shutil.copytree(ROOT / 'src', stage / 'src')
        shutil.copy2(ROOT / 'icon.png', stage / 'icon.png')
        package = json.loads((ROOT / 'package.json').read_bytes())
        package.pop('scripts')
        (stage / 'package.json').write_text(json.dumps(package, indent=2) + '\n')
        (stage / 'node_modules').symlink_to(ROOT / 'node_modules', target_is_directory=True)
        return stage

    @staticmethod
    def build(stage, error=None):
        preload = json.dumps(str(ROOT / 'scripts/audit_frontend.cjs'), ensure_ascii=False)
        result = subprocess.run([ROOT / 'node_modules/.bin/aiot-cli', '--silent', 'build'],
            cwd=stage, capture_output=True, text=True, timeout=45,
            env={'PATH': os.environ['PATH'], 'HOME': str(stage), 'TMPDIR': str(stage),
                 'NODE_OPTIONS': '--require=' + preload})
        if error:
            if result.returncode == 0 or error not in result.stderr or (stage / 'frontend-bundle.json').exists():
                raise AssertionError(result.stderr)
        elif result.returncode != 0:
            raise AssertionError(result.stderr)

    def test_real_graph(self):
        verify_bundle(self.stage, self.pins, self.images)
        self.assertEqual(self.report['firmware'], ['$am', 'global', 'pm'])
        self.assertEqual(self.report['nativeBridge'], ['browser'])
        self.assertEqual(self.report['helpers']['app.js'], {'appLoader': 1})
        # The terms component adds a second frame renderer (also in AMR 6154353a).
        self.assertEqual({name: item.get('renderPrologues', 0)
                          for name, item in self.report['helpers'].items()},
                         {'app.js': 0, 'browser.js': 1, 'frame.js': 2, 'index.js': 2})
        self.assertEqual(len(self.report['chunks']), 9)
        self.assertEqual(sum(name.startswith('browser-entry-') for name in self.report['chunks']), 1)
        self.assertIn('$am', self.report['chunks']['frame.js']['dynamicImports'])
        self.assertNotIn(str(self.stage), json.dumps(self.report))
        self.assertFalse(list(self.stage.glob('*.amr')))

    def test_notices_and_outputs(self):
        archive = self.stage / 'fixture.zip'
        files = {name: (self.stage / '.falcon_' / name).read_bytes()
                 for name in self.report['images'] | self.report['chunks']}
        notice = 'assets/pb-legal/texts/' + self.pins['notice_sha256'] + '.txt'
        files[notice] = (ROOT / 'licenses/frontend/NOTICE.txt').read_bytes()
        for change in (None, 'app.js', 'extra.js', next(iter(self.report['images'])), notice):
            with self.subTest(change=change), zipfile.ZipFile(archive, 'w') as out:
                for name, raw in files.items():
                    if change == name == notice:
                        continue
                    out.writestr(name, raw if name != change else b'changed')
                if change == 'extra.js':
                    out.writestr(change, b'new')
            if change is None:
                verify_bundle(self.stage, self.pins, self.images, archive)
            else:
                with self.assertRaises((KeyError, ValueError)):
                    verify_bundle(self.stage, self.pins, self.images, archive)

    def test_unreviewed_modules(self):
        for specifier, error in [('unreviewed-firmware', 'unreviewed resolved external'),
                                 ('../node_modules/falcon-ui/package.json', 'unreviewed module')]:
            stage = self.copy()
            with (stage / 'src/app.js').open('a') as stream:
                stream.write(f"\nimport injected from '{specifier}'\nconsole.log(injected)\n")
            self.build(stage, error)

    def test_source_drift(self):
        wrong=json.loads(LOCK.read_bytes())
        wrong['npm']['vue-template-es2015-compiler']['buble_gitlink']='f'*40
        with self.assertRaisesRegex(ValueError,'missing frontend origin'):
            registry(wrong,None)
        with self.assertRaises(ValueError):
            registry(dict(self.pins, notice_sha256='0' * 64), None)
        with self.assertRaises(ValueError):
            periodic(dict(self.pins, periodic_sha256={'src/assets/periodic/provenance.json': '0' * 64}))

    def test_misclassified_helper(self):
        path = self.stage / 'frontend-bundle.json'
        raw = path.read_bytes()
        self.addCleanup(path.write_bytes, raw)
        edited = json.loads(raw)
        del edited['helpers']['frame.js']
        path.write_text(json.dumps(edited))
        with self.assertRaisesRegex(ValueError, 'frame.js'):
            verify_bundle(self.stage, self.pins, self.images)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scratch', type=Path, required=True)
    args = parser.parse_args()
    if not args.scratch.is_absolute() or not args.scratch.is_dir():
        parser.error('Supply an existing absolute scratch directory')
    Frontend.scratch = args.scratch.resolve()
    unittest.main(argv=[__file__], verbosity=2)

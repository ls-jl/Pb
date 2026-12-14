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
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import linked_notices as ln
import pb_legal


class LinkedNotices(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'original-notices').mkdir()
        (self.root/'COPYING').write_bytes(b'Copyright example\n')
        self.report = dict(source_revision='abc', components=[dict(name='GN', license='BSD', files=['gn'])],
                           license_files={'gn': dict(sha256=ln.sha(b'GN'))}, producer_inputs={})
        review = dict(chromium='abc', groups={'obj/demo':'known'},
                      inputs=[dict(path='COPYING', group='demo', sha256=ln.sha(b'Copyright example\n'))],
                      notices={'demo':dict(name='Demo', license='MIT', url='https://example.org')},
                      gn_files=ln.identity({'gn':ln.sha(b'GN')}), gn_components=ln.identity(self.report['components']))
        review['notices']['demo']['sha256'] = ln.sha(ln.notice_texts(self.root, review)['demo'])
        path = self.root/'review.json'
        path.write_text(json.dumps(review))
        patch = mock.patch.object(ln, 'REVIEW', path)
        patch.start()
        self.addCleanup(patch.stop)

    def build(self, digest='known'):
        with mock.patch.object(ln, 'linked_graph', return_value={'obj/demo': digest}):
            ln.supplement(self.root, self.root, self.report)

    def test_link_change_or_modified_original(self):
        with self.assertRaisesRegex(ValueError, 'changed link inputs'):
            self.build('new')
        (self.root/'COPYING').write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'Changed notice source'):
            self.build()

    def test_archive_members_and_sources(self):
        with mock.patch('subprocess.check_output', return_value=''):
            ln.check_archive('ar', Path('/out'), 'empty.a', [])
            with self.assertRaisesRegex(ValueError, 'membership'):
                ln.check_archive('ar', Path('/out'), 'lib.a', ['a.o'])
        with mock.patch('subprocess.check_output', return_value='/out/a.o\n/out/b.o\n'):
            ln.check_archive('ar', Path('/out'), 'lib.a', ['a.o','b.o'])
            with self.assertRaisesRegex(ValueError, 'membership'):
                ln.check_archive('ar', Path('/out'), 'lib.a', ['a.o'])
        rows = {'obj/test/a.o': dict(rule='cc', source='a.c')}
        before = ln.graph_ids(rows)
        rows['obj/test/a.o']['source'] = 'new.c'
        self.assertNotEqual(before, ln.graph_ids(rows))

    def test_missing_row_or_file(self):
        self.build()
        ln.verify_review(self.report)
        entry = self.report['components'].pop()
        with self.assertRaises(ValueError):
            ln.verify_review(self.report)
        self.report['components'].append(entry)
        del self.report['license_files']['pb-linked/demo.txt']
        with self.assertRaises(ValueError):
            ln.verify_review(self.report)

    def test_internal_catalog_and_replaced_text(self):
        self.build()
        file = 'original-notices/pb-linked/demo.txt'
        data = (self.root/file).read_bytes()
        paths = {pb_legal.ENGINE+'notice-manifest.json': json.dumps(self.report).encode(),
                 pb_legal.ENGINE+'original-notices/gn':b'GN', pb_legal.ENGINE+file:data}
        assets = pb_legal.legal_assets(ln.ROOT, paths, paths.__getitem__)
        index = json.loads(assets[pb_legal.PREFIX+'index.json'])
        row, = [e for e in index['entries'] if e['name'].startswith('Demo')]
        self.assertEqual(row['section'], 'third-party')
        self.assertEqual(assets[pb_legal.PREFIX+'texts/'+row['sha256']+'.txt'], data)
        paths[pb_legal.ENGINE+file] = b'wrong'
        with self.assertRaisesRegex(ValueError, 'Changed linked'):
            pb_legal.legal_assets(ln.ROOT, paths, paths.__getitem__)


if __name__ == '__main__':
    unittest.main()

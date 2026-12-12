# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Local relinking evidence gates, without requiring private build artifacts."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'chromium/scripts'), str(ROOT/'scripts')]
import collect_engine_relink as capture
import relink_ffmpeg as replay
import verify_license_supplement as audit


class LinkedSourceTests(unittest.TestCase):
    def test_gn_link_inputs_exclude_order_only_and_implicit(self):
        graph = 'build ./pen_browser: link obj/f.a obj/g=+h.o | script || phony\n'
        self.assertEqual(capture.inputs(graph, './pen_browser', 'link'), ['obj/f.a', 'obj/g=+h.o'])
        for changed in (graph*2, graph.replace('obj/f.a', 'obj/../f.a'),
                        graph.replace('obj/f.a', 'obj/f.so'), graph.replace('obj/f.a', '/f.a')):
            with self.assertRaises(ValueError):
                capture.inputs(changed, './pen_browser', 'link')

    def test_relocated_response_selects_exactly_one_ffmpeg_archive(self):
        source = Path('/build/fixture/source')
        line = str(source).lstrip('/') + '/' + replay.BUILD.removeprefix('source/') + '/' + replay.LIBRARY
        self.assertEqual(capture.relocate(line, source), replay.BUILD+'/'+replay.LIBRARY+'\n')
        for text in ('other', line+'\n'+line, '../outside\n'+line):
            with self.assertRaises(ValueError):
                capture.relocate(text, source)

    def test_modified_mode_preserves_object_and_compiler_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root/'tools'
            tools.mkdir()
            llvm = {}
            for name in ('clang', 'llvm-ar', 'ld.lld', 'llvm-strip'):
                (tools/name).write_bytes(b'tool')
                llvm[name] = replay.digest(tools/name)
            ff = root/replay.FF/'foo.c'
            ff.parent.mkdir(parents=True)
            outside = root/'base.o'
            for path in (ff, outside):
                path.write_bytes(b'original')
            record = dict(format='pb-ffmpeg-relink-v1', llvm=llvm,
                          files={str(p.relative_to(root)): replay.digest(p) for p in (ff, outside)})
            replay.validate(root, record, tools, False)
            ff.write_bytes(b'modified')
            with self.assertRaisesRegex(ValueError, 'Kit input changed'):
                replay.validate(root, record, tools, False)
            replay.validate(root, record, tools, True)
            outside.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Kit input changed'):
                replay.validate(root, record, tools, True)
            (tools/'clang').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Different LLVM'):
                replay.validate(root, record, tools, True)

    def test_supplement_and_manifest_are_independently_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            part = root/'component'
            sums = root/'SHA256SUMS'
            part.write_bytes(b'original')
            sums.write_text(audit.sha(part)+'  component\n')
            evidence = dict(supplement_sha256sums=audit.sha(sums), files=1)
            self.assertEqual(audit.inventory(root, evidence), {'component': audit.sha(part)})
            part.write_bytes(b'replaced')
            with self.assertRaisesRegex(ValueError, 'changed supplement'):
                audit.inventory(root, evidence)
            sums.write_text(audit.sha(part)+'  component\n')
            with self.assertRaisesRegex(ValueError, 'checksum file'):
                audit.inventory(root, evidence)

    def test_all_reports_reference_one_build_and_not_distribution_approval(self):
        doc = json.loads(audit.RECORD.read_bytes())
        tests = doc['tests']
        mali = json.loads((audit.RECORD.parent/'mali-combination.json').read_bytes())
        self.assertEqual(doc['amr_sha256'], mali['artifact']['sha256'])
        self.assertEqual(doc['revision'], mali['artifact']['revision'])
        for version in ('original', 'modified'):
            self.assertEqual(tests[version]['amr_sha256'], doc['amr_sha256'])
            self.assertEqual(tests[version]['objects'], 283)
        self.assertEqual(tests['original']['pen_browser_sha256'], doc['ffmpeg']['pen_browser_sha256'])
        self.assertNotEqual(tests['modified']['pen_browser_sha256'], doc['ffmpeg']['pen_browser_sha256'])
        self.assertFalse(doc['limits']['public_release_approved'])
        self.assertFalse(doc['limits']['whole_product_source_verified'])


if __name__ == '__main__':
    unittest.main()

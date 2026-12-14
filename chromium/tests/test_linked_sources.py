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
"""Local relinking evidence gates, without requiring private build artifacts."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'chromium/scripts'), str(ROOT/'scripts')]
import collect_engine_relink as capture
import collect_lgpl_objects as objects
import relink_ffmpeg as replay
import relink_lgpl as native
import verify_license_supplement as audit
import restore_relink_inputs as external


class LinkedSourceTests(unittest.TestCase):
    def test_only_pinned_local_toolchain_files_can_be_restored(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            kit, src = base/'kit', base/'src'
            kit.mkdir()
            key = external.PREFIXES[0]+'usr/include/example.h'
            origin = src/key.removeprefix('source/')
            origin.parent.mkdir(parents=True)
            origin.write_bytes(b'original')
            index = kit/'objects.json'
            def run(name):
                index.write_text(json.dumps({'files': {name: audit.sha(origin)}}))
                return external.restore(kit, src, index.name, audit.sha(index))
            for invalid in ('../outside', 'source/out/browser.o', '/outside'):
                with self.assertRaises(ValueError):
                    run(invalid)
            self.assertEqual(run(key), 1)
            self.assertEqual(run(key), 0)
            self.assertFalse(origin.samefile(kit/key))
            origin.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed kit file'):
                run(key)
            (kit/key).unlink()
            (kit/key).symlink_to(origin)
            with self.assertRaisesRegex(ValueError, 'Unsafe kit path'):
                run(key)

    def test_exporter_replays_only_bound_changes_in_a_private_index(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ff = root/'upstream'
            ff.mkdir()
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=ff)
            git('init', '-q')
            (ff/'crc.S').write_text('original\n')
            git('add', 'crc.S')
            git('-c','user.name=test','-c','user.email=test@example.invalid','commit','-qm','base')
            series = root/'dependency-patches/ffmpeg'
            series.mkdir(parents=True)
            (series/'series').write_text('fix.patch\n')
            (ff/'crc.S').write_text('corrected\n')
            (series/'fix.patch').write_bytes(git('diff'))
            entry = dict(revision=git('rev-parse','HEAD').decode().strip(),
                         patches=[dict(file='fix.patch',sha256=replay.digest(series/'fix.patch'))])
            with patch.object(capture, '__file__', str(root/'scripts/export.py')):
                before = git('ls-files','--stage','-z')
                self.assertEqual(capture.reviewed_files(ff, None), before.decode())
                fixed = capture.reviewed_files(ff, entry)
                self.assertIn(git('hash-object','crc.S').decode().strip(), fixed)
                self.assertEqual(git('ls-files','--stage','-z'), before)
                (series/'fix.patch').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'patch inputs'):
                    capture.reviewed_files(ff, entry)

    def test_component_deps_log_uses_last_record_and_requires_every_member(self):
        def node(name, slot):
            raw = name.encode().ljust(8, b'\0')
            return struct.pack('<I8sI', 12, raw, slot ^ 0xffffffff)

        def dependencies(slot):
            return struct.pack('<IIQI', 0x80000010, 0, 10, slot)

        log = b'# ninjadeps\n\x04\0\0\0' + node('x.o', 0) + node('a.h', 1) + node('b.h', 2)
        log += dependencies(1) + dependencies(2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'.ninja_deps'
            path.write_bytes(log)
            self.assertEqual(objects.dependencies(path, {'x.o'}), {'b.h'})
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                objects.dependencies(path, {'x.o', 'y.o'})
            for bad in (log[1:], log[:-1], log+dependencies(3), log+node('x', 99)):
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    objects.dependencies(path, {'x.o'})

    def test_native_replacement_binds_kit_amr_and_object_hashes(self):
        target = 'obj/third_party/blink/test.o'
        files = {replay.BUILD+'/'+target: 'object'}
        expected = dict(amr_sha256='amr', native=dict(objects=1, kit_manifest='kit'))
        extra = dict(schema='pb-native-replacement-v1', amr_sha256='amr',
                     kit_manifest_sha256='kit', objects={target:'object'},
                     compile={target: [], objects.MODULE: []})
        audit.check_native(expected, files, 'kit', extra)
        for change in (dict(amr_sha256='old'), dict(kit_manifest_sha256='old'),
                       dict(objects={target:'old'}), dict(compile={target:[]})):
            with self.assertRaises(ValueError):
                audit.check_native(expected, files, 'kit', dict(extra, **change))

    def test_new_kit_must_include_v8_math(self):
        key = 'obj/v8/libm/branred.o'
        files = {replay.BUILD+'/'+key: 'glibc'}
        expected = dict(amr_sha256='amr', native=dict(schema='pb-native-replacement-v2',
                        objects=1, kit_manifest='kit'))
        extra = dict(schema='pb-native-replacement-v2', amr_sha256='amr',
                     kit_manifest_sha256='kit', objects={key:'glibc'},
                     compile={key: [], objects.MODULE: []})
        audit.check_native(expected, files, 'kit', extra)
        with self.assertRaisesRegex(ValueError, 'Missing V8'):
            audit.check_native(expected, {}, 'kit', extra)
        with self.assertRaises(ValueError):
            audit.check_native(expected, files, 'kit', dict(extra, schema='pb-native-replacement-v1'))

    def test_native_changes_and_non_component_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            kit, overlay, tools = [path/x for x in ('base', 'overlay', 'tools')]
            tools.mkdir()
            for tool in ('clang', 'ld.lld', 'llvm-ar', 'llvm-strip'):
                (tools/tool).write_bytes(b'tool')
            obj = 'obj/third_party/blink/a.o'
            blob = replay.BUILD+'/'+obj
            source = 'source/third_party/blink/a.cc'
            header = 'source/base/a.h'

            def create(root, files):
                for name in files:
                    (root/name).parent.mkdir(parents=True, exist_ok=True)
                    (root/name).write_bytes(b'stock')
                return {name: replay.digest(root/name) for name in files}

            base = dict(format='pb-ffmpeg-relink-v1', files=create(kit, [blob]), amr_sha256='amr',
                        llvm={p.name: replay.digest(p) for p in tools.iterdir()})
            (kit/'relink.json').write_text(json.dumps(base))
            extra = dict(schema='pb-native-replacement-v1', amr_sha256='amr', module=native.MODULE,
                         kit_manifest_sha256=replay.digest(kit/'relink.json'),
                         files=create(overlay, [source, header]), objects={obj:base['files'][blob]},
                         compile={obj:[], native.MODULE:[]})
            (overlay/'objects.json').write_text(json.dumps(extra))
            (overlay/source).write_bytes(b'edited')
            with self.assertRaisesRegex(ValueError, 'Input changed'):
                native.stage(path/'stock', kit, overlay, False, tools)
            self.assertEqual(native.stage(path/'first', kit, overlay, True, tools)[2], [source])
            (overlay/header).write_bytes(b'edited')
            with self.assertRaisesRegex(ValueError, 'Input changed'):
                native.stage(path/'other', kit, overlay, True, tools)
            (overlay/header).unlink()
            (overlay/header).symlink_to(overlay/source)
            with self.assertRaisesRegex(ValueError, 'regular'):
                native.stage(path/'linked', kit, overlay, True, tools)
            with self.assertRaises(ValueError):
                native.member(kit, '../tools/clang')

    def test_same_version_requires_distinct_records_and_replays(self):
        records = {p: audit.select_record(k) for k, (p, _) in audit.RECORDS.items()}
        old, new = records[audit.RECORD], records[audit.CURRENT]
        latest = records[audit.RECORD.with_name('linked-source-3e75a927.json')]
        current = json.loads((audit.CURRENT.parent/'mali-combination-3e75a927.json').read_bytes())
        self.assertEqual(latest['amr_sha256'], current['artifact']['sha256'])
        self.assertEqual(latest['revision'], current['artifact']['revision'])
        self.assertEqual(latest['source_index_sha256'], current['companion_sha256']['source-index.json'])
        self.assertEqual(len({r['amr_sha256'] for r in (old, new, latest)}), 3)
        self.assertTrue(all(latest['tests']['mpp_original']['matches'].values()))
        for key in ('ffmpeg_marker', 'blink_marker', 'mpp_marker'):
            self.assertFalse(latest['tests'][key]['original'])
            self.assertTrue(latest['tests'][key]['modified'])
        self.assertEqual(new['version'], old['version'])
        for field in ('amr_sha256', 'source_index_sha256', 'kit', 'linked_manifest', 'debian_manifest'):
            self.assertNotEqual(old[field], new[field])
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            audit.select_record('f'*64)
        mali = json.loads((audit.CURRENT.parent/'mali-combination-3c1a49d7.json').read_bytes())
        self.assertEqual(new['amr_sha256'], mali['artifact']['sha256'])
        self.assertEqual(new['source_index_sha256'], mali['companion_sha256']['source-index.json'])
        tests = new['tests']
        for name in ('original', 'modified', 'upstream_crc_trial', 'native_original', 'native_modified'):
            match = name.endswith('original')
            self.assertEqual(tests[name]['amr_sha256'], new['amr_sha256'])
            self.assertEqual(tests[name]['matches_original'], match)
            self.assertEqual(tests[name]['pen_browser_sha256'] == new['ffmpeg']['pen_browser_sha256'], match)
        self.assertTrue(all(tests['mpp_original']['matches'].values()))
        self.assertEqual({k for k,v in tests['mpp_modified']['matches'].items() if not v},
                         {'lib/librockchip_mpp.so.1'})
        self.assertFalse(new['limits']['all_native_objects_rebuilt'])
        self.assertFalse(new['limits']['license_discrepancies_resolved'])
        self.assertFalse(new['limits']['public_release_approved'])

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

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
import sys
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import map_link_inputs as audit
import compare_clean_engine as clean


class LinkInputs(unittest.TestCase):
    def test_fresh_compilation_required_even_when_engine_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            status = {}
            for name in ('ninja','gn'):
                path = d/(name+'.json')
                path.write_text(json.dumps(dict(cwd='src',state='completed',exit_code=0)))
                status[name] = audit.digest(path)
            (d/'source-inputs.json').write_text('{"revision":"upstream"}')
            (d/'engine-build.json').write_text(json.dumps(dict(engine='pen_browser', source='src',
                stage_status=status, primary_relinked=True, previous_receipt_sha256=None,
                started_ns=100, completed_ns=300)))
            (d/'obj.o').write_text('obj')
            (d/'pen_browser').write_text('engine')
            index = dict(amr='pin', chromium='upstream', kit_sha256='kit', unresolved={},
                         rows={'obj.o':dict(rule='cc',sha256=audit.digest(d/'obj.o'))})
            binding = dict(amr_sha256='pin',native=dict(kit_manifest='kit'),
                           ffmpeg=dict(unstripped_sha256=audit.digest(d/'pen_browser')))
            for stamp, field in [(None,'missing'),(50,'stale'),(200,None)]:
                lines = '# ninja log v6\n0\t1\t250\tpen_browser\tcmd\n'
                if stamp:
                    lines += f'0\t1\t{stamp}\tobj.o\tcmd\n'
                (d/'.ninja_log').write_text(lines)
                report = clean.compare(index,binding,d,d)
                self.assertEqual(report['passed'], field is None)
                if field:
                    self.assertEqual(report[field], ['obj.o'])
            index['rows']['obj.o']['generated'] = 'gen/obj.cc'
            self.assertIn('gen/obj.cc', clean.compare(index,binding,d,d)['missing'])
            (d/'gen').mkdir()
            (d/'gen/obj.cc').write_text('generated')
            report = clean.compare(index,binding,d,d)
            self.assertTrue(report['passed'])
            self.assertEqual(report['generated_sources']['gen/obj.cc'], audit.digest(d/'gen/obj.cc'))
            (d/'obj.o').write_text('modified')
            self.assertIn('obj.o',clean.compare(index,binding,d,d)['changed'])

    def test_gn_implicit_inputs_not_archive_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'toolchain.ninja').write_bytes(
                b'# invalid utf8 ignored: \xc3\n'
                b'build obj/empty.a: alink | ../../tools/ar\n'
                b'build obj/a.a: alink obj/a.o | ../../tools/ar\n'
                b'build obj/a.o: cxx gen/a.cc | phony/p\n'
                b'build gen/a.cc gen/a.h: gen_rule | ../../generator.py ../../a.idl || phony/p\n')
            got = audit.edges(root, {'obj/empty.a', 'obj/a.a', 'obj/a.o'})
            self.assertEqual(got['obj/empty.a'][1], [])
            self.assertEqual(got['obj/a.a'][1], ['obj/a.o'])
            self.assertEqual(got['obj/a.o'][1], ['gen/a.cc'])
            self.assertEqual(got['gen/a.cc'][1], ['../../generator.py','../../a.idl'])

    def test_archive_trace_distinguishes_unused_and_direct(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'pen_browser').write_bytes(b'test')
            manifest = dict(pen_browser_sha256=audit.digest(root/'pen_browser'), commands=[])
            archive = audit.BUILD+'obj/lib.a'
            (root/'archives.tsv').write_text('members\textracted\tarchive\n2\t1\t'+archive+'\n')
            trace = root/'link-trace.txt'
            trace.write_text(archive+'(a.o)\n'+audit.BUILD+'direct.o\n')
            rows = {'obj/lib.a': {'members':['obj/a.o','obj/b.o']},'direct.o':{}}
            self.assertEqual(audit.trace_inputs(rows,root,manifest), {})
            self.assertEqual(rows['obj/lib.a']['extracted_members'], ['obj/a.o'])
            self.assertTrue(rows['direct.o']['direct'])
            for content in ('', archive+'(c.o)\n', (archive+'(a.o)\n')*2,
                            archive+'(a.o)\nunknown(member.o)\n'):
                trace.write_text(content)
                with self.assertRaises(ValueError):
                    audit.trace_inputs(rows,root,manifest)
            (root/'pen_browser').write_bytes(b'other')
            with self.assertRaisesRegex(ValueError,'original executable'):
                audit.trace_inputs(rows,root,manifest)


if __name__ == '__main__':
    unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise production provenance checks using a real tiny host ELF, not Chromium."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine_build import digest,record,validate_engine_build
import ffmpeg_policy


class EngineBuildTests(unittest.TestCase):
    def fixture(self,root):
        self.started=time.time_ns();self.root=root/'build';self.source=root/'source'
        self.logs=self.root/'logs';self.output=self.source/'out/dictpen-arm64'
        self.logs.mkdir(parents=True);self.output.mkdir(parents=True)
        (self.logs/'ffmpeg-inputs.json').write_bytes(ffmpeg_policy.expected_report(Path(__file__).resolve().parents[2]))
        self.inputs=self.logs/'source-inputs.json';self.inputs.write_text('{"revision":"fixture","patches":[]}\n')
        (self.root/'embedder-inputs.json').write_text('{"fixture.cc":"fixture-source"}\n')
        (self.logs/'pen-browser-deps.json').write_text('{"test_dependencies":false}\n')
        (self.output/'args.gn').write_text('fixture=true\n');(self.output/'build.ninja').write_text('# fixture graph\n')
        self.write_status('gn')
        program=root/'main.c';program.write_text('int main(void) { return 0; }\n')
        subprocess.run(['cc',str(program),'-o',str(self.output/'pen_browser')],check=True,capture_output=True)
        (self.output/'pen_state').write_bytes((self.output/'pen_browser').read_bytes())
        (self.output/'pen-update-verify').write_bytes((self.output/'pen_browser').read_bytes())
        self.write_status('ninja')

    def write_status(self,name,**changes):
        path=self.logs/(name+'.json')
        path.write_text(json.dumps(dict(state='completed',exit_code=0,
            cwd=str(self.source),command=['ninja','pen_browser','pen_state','pen-update-verify'],**changes)))
        # Own the fixture timeline; filesystem mtime can lag the realtime clock.
        timestamp=max(self.started+1,time.time_ns())
        os.utime(path,ns=(timestamp,timestamp))

    def seal(self):return record(self.root,self.source,'pen_browser',digest(self.inputs),self.started)

    def test_actual_record_and_validation_bind_hashes_not_only_existence(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory))
            with self.assertRaisesRegex(AssertionError,'Missing completed engine build provenance'):
                validate_engine_build(self.root,self.source,'pen_browser')
            receipt=self.seal();self.assertTrue(receipt['primary_relinked'])
            self.assertEqual(validate_engine_build(self.root,self.source,'pen_browser'),receipt)
            self.assertEqual((self.logs/'engine-build.json').stat().st_mode&0o777,0o600)
            self.assertTrue((self.output/'pen_browser').read_bytes().startswith(b'\x7fELF'))
            self.assertEqual(receipt['outputs']['pen_browser'],digest(self.output/'pen_browser'))

    def test_changed_source_config_graph_stage_or_output_cannot_validate(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory));self.seal()
            (self.logs/'ffmpeg-inputs.json').write_bytes(b'{}')
            with self.assertRaisesRegex(AssertionError,'FFmpeg'):
                validate_engine_build(self.root,self.source,'pen_browser')
        for file in ('source-inputs.json','args.gn','build.ninja','ninja.json','pen_browser','pen_state','pen-update-verify','embedder-inputs.json','pen-browser-deps.json'):
            with self.subTest(file=file),tempfile.TemporaryDirectory() as directory:
                self.fixture(Path(directory));self.seal()
                path=(self.root if file=='embedder-inputs.json' else self.logs if file in ('source-inputs.json','ninja.json','pen-browser-deps.json') else self.output)/file
                original=path.read_bytes()
                path.write_bytes(original+b'\n' if file!='ninja.json' else original.replace(b'"exit_code": 0',b'"exit_code": 1'))
                with self.assertRaises(AssertionError):validate_engine_build(self.root,self.source,'pen_browser')

    def test_old_or_incomplete_stage_records_and_source_changes_do_not_seal(self):
        for failure in ('old-stage','incomplete','wrong-target','changed-source'):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as directory:
                self.fixture(Path(directory));expected=digest(self.inputs)
                if failure=='old-stage':os.utime(self.logs/'ninja.json',ns=(self.started-1,self.started-1))
                elif failure=='incomplete':
                    row=json.loads((self.logs/'ninja.json').read_text());row['state']='running';(self.logs/'ninja.json').write_text(json.dumps(row))
                elif failure=='wrong-target':
                    row=json.loads((self.logs/'ninja.json').read_text());row['command']=['ninja','content_shell'];(self.logs/'ninja.json').write_text(json.dumps(row))
                else:self.inputs.write_text('{"revision":"another"}\n')
                with self.assertRaises(AssertionError):record(self.root,self.source,'pen_browser',expected,self.started)
                self.assertFalse((self.logs/'engine-build.json').exists())

    def test_verified_noop_is_allowed_but_an_unproven_old_binary_is_not(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory));self.seal();self.started=time.time_ns()
            self.write_status('gn');self.write_status('ninja')
            receipt=self.seal();self.assertFalse(receipt['primary_relinked']);self.assertIsNotNone(receipt['previous_receipt_sha256'])
            before=(self.logs/'engine-build.json').read_bytes()
            self.inputs.write_text('{"revision":"unbuilt-source"}\n')
            with self.assertRaisesRegex(AssertionError,'Unproven no-op engine output'):self.seal()
            self.assertEqual((self.logs/'engine-build.json').read_bytes(),before)
            (self.logs/'engine-build.json').unlink()
            with self.assertRaisesRegex(AssertionError,'Unproven no-op engine output'):self.seal()

    def test_fixture_receipts_do_not_depend_on_immediate_filesystem_timestamp_updates(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory));self.seal();self.started=time.time_ns()
            original=Path.write_text
            def lagging_write(path,*args,**kwargs):
                result=original(path,*args,**kwargs)
                os.utime(path,ns=(self.started-1,self.started-1))
                return result
            with patch.object(Path,'write_text',new=lagging_write):
                self.write_status('gn');self.write_status('ninja')
            self.assertFalse(self.seal()['primary_relinked'])
            os.utime(self.logs/'gn.json',ns=(self.started-1,self.started-1))
            with self.assertRaisesRegex(AssertionError,'Stage receipts predate'):
                self.seal()

    def test_other_source_tree_and_linked_output_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fixture(Path(directory));self.seal()
            row=json.loads((self.logs/'ninja.json').read_text());row['cwd']=str(self.source/'foreign')
            (self.logs/'ninja.json').write_text(json.dumps(row))
            with self.assertRaises(AssertionError):validate_engine_build(self.root,self.source,'pen_browser')
            self.write_status('ninja')
            engine=self.output/'pen_browser';engine.rename(self.output/'foreign');engine.symlink_to('foreign')
            with self.assertRaises(AssertionError):validate_engine_build(self.root,self.source,'pen_browser')

if __name__=='__main__':unittest.main()

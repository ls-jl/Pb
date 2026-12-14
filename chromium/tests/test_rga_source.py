# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Source delivery and real C++ header discovery; no fake RGA hardware result."""
import copy
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
import rga_source
from rga_source import (SPEC, MAX_FILE_BYTES, archive_source, candidate_fingerprint, digest,
                        source_files, verify_candidate, verify_source, verify_source_archive)
spec = importlib.util.spec_from_file_location('rga_builder', PROJECT / 'scripts/build_chromium_rga.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class RgaSource(unittest.TestCase):
    def test_vendored_source_and_real_public_headers(self):
        source = PROJECT / 'chromium/third_party/librga'
        files = verify_source(source)
        self.assertEqual(len(files), 52)
        self.assertIn('im2d_api/im2d.h', files)
        for compiler, language, standard in (('cc', 'c', 'c11'), ('c++', 'c++', 'c++14')):
            executable = shutil.which(compiler)
            self.assertIsNotNone(executable, 'Missing host header-check compiler: ' + compiler)
            result = subprocess.run([executable, '-std=' + standard, '-fsyntax-only', '-x', language,
                                     '-I' + str(source / 'im2d_api'), '-I' + str(source / 'include'), '-'],
                                    input='#include <stddef.h>\n#include <im2d.h>\n',
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def fixture(self, root):
        (root / 'core').mkdir()
        (root / 'COPYING').write_text('verbatim fixture license\n')
        (root / 'core/api.cc').write_text('int source(void) {return 1;}\n')
        spec = dict(source_root_files=['COPYING'], source_directories=['core'],
                    notices={'COPYING': digest(root / 'COPYING')})
        files = source_files(root, spec)
        lock = dict(kind='locked_rga_linux_inputs_v1', spec_sha256=digest(SPEC), files=files)
        return spec, lock

    def test_notice_and_source_mutation_addition_and_links(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            spec, lock = self.fixture(root)
            self.assertEqual(verify_source(root, spec, lock), lock['files'])
            (root / 'core/new.cc').write_text('int other;')
            with self.assertRaisesRegex(ValueError, 'locked'):
                verify_source(root, spec, lock)
            (root / 'core/new.cc').unlink()
            (root / 'COPYING').write_text('changed license')
            with self.assertRaisesRegex(ValueError, 'notices'):
                verify_source(root, spec, lock)
            (root / 'COPYING').write_text('verbatim fixture license\n')
            (root / 'core/outside.h').symlink_to('/etc/passwd')
            with self.assertRaisesRegex(ValueError, 'Linked'):
                source_files(root, spec)
            (root / 'core/outside.h').unlink()
            os.mkfifo(root / 'core/special')
            with self.assertRaisesRegex(ValueError, 'special'):
                source_files(root, spec)

    def test_source_bundle_is_deterministic_and_never_extracts_links(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name); source = root / 'source'; source.mkdir()
            spec, lock = self.fixture(source)
            for target in ('one.tgz', 'two.tgz'):
                archive_source(source, lock['files'], root / target)
                verify_source_archive(root / target, lock['files'])
            self.assertEqual(digest(root / 'one.tgz'), digest(root / 'two.tgz'))
            for path in ('../escape', '/absolute', 'bad\\path'):
                with self.assertRaises(ValueError):
                    archive_source(source, {path: '0' * 64}, root / 'bad.tgz')
                (root / 'bad.tgz').unlink(missing_ok=True)
            with tarfile.open(root / 'linked.tgz', 'w:gz') as archive:
                member = tarfile.TarInfo('librga/COPYING')
                member.type = tarfile.SYMTYPE; member.linkname = '/etc/passwd'
                archive.addfile(member)
            with self.assertRaises(ValueError):
                verify_source_archive(root / 'linked.tgz', {'COPYING': lock['files']['COPYING']})

    def test_archive_rejects_duplicate_headers_metadata_oversize_and_special_files(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);payload=b'fixture notice\n'
            files={'COPYING':hashlib.sha256(payload).hexdigest()}
            for fault in ('duplicate','mode','owner','time','oversize','unlisted'):
                with self.subTest(fault=fault):
                    path=root/(fault+'.tgz')
                    with tarfile.open(path,'w:gz') as archive:
                        entry=tarfile.TarInfo('librga/unlisted' if fault=='unlisted' else 'librga/COPYING')
                        entry.size=MAX_FILE_BYTES+1 if fault=='oversize' else len(payload)
                        entry.mode=0o666 if fault=='mode' else 0o644
                        entry.uid=1 if fault=='owner' else 0
                        entry.mtime=1 if fault=='time' else 0
                        archive.addfile(entry,None if fault=='oversize' else io.BytesIO(payload))
                        if fault=='duplicate':archive.addfile(entry,io.BytesIO(payload))
                    with self.assertRaises(ValueError):verify_source_archive(path,files)
            fifo=root/'source-pipe';os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError,'special'):verify_source_archive(fifo,files)
            link=root/'source-link';link.symlink_to(root/'mode.tgz')
            with self.assertRaisesRegex(ValueError,'special'):verify_source_archive(link,files)

    def test_source_archive_rejects_linked_ancestors_and_noncanonical_paths(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);outside=root/'outside';outside.mkdir();(outside/'file').write_text('private fixture')
            source=root/'source';source.mkdir();(source/'parent').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'Linked'):
                archive_source(source,{'parent/file':digest(outside/'file')},root/'linked.tgz')
            for key in ('','.','./COPYING','a//b','a/../b','a\x00b'):
                with self.subTest(key=key),self.assertRaises(ValueError):
                    archive_source(source,{key:'0'*64},root/'invalid.tgz')

    def test_decompression_budget_and_trailing_payload_are_enforced(self):
        stream=io.BytesIO(b'x'*8192)
        with patch.object(rga_source,'MAX_TAR_BYTES',4096):
            reader=rga_source.LimitedTarReader(stream)
            with self.assertRaisesRegex(ValueError,'tar stream'):reader.read(1000000)
            self.assertEqual(stream.tell(),4097)
            with self.assertRaisesRegex(ValueError,'tar stream'):reader.read(1)
            self.assertEqual(stream.tell(),4097)
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);source=root/'source';source.mkdir();spec,lock=self.fixture(source)
            canonical=root/'canonical.tgz';archive_source(source,lock['files'],canonical)
            with gzip.open(canonical,'rb') as stream:raw=stream.read()
            hidden=root/'hidden.tgz';hidden.write_bytes(gzip.compress(raw+b'unlisted payload',mtime=0))
            with self.assertRaisesRegex(ValueError,'Trailing'):verify_source_archive(hidden,lock['files'])
            metadata=root/'large-pax.tgz'
            with tarfile.open(metadata,'w:gz') as archive:
                header=tarfile.TarInfo('pax');header.type=tarfile.XHDTYPE;header.size=8192
                archive.addfile(header,io.BytesIO(b'\0'*8192))
            with patch.object(rga_source,'MAX_TAR_BYTES',4096),self.assertRaisesRegex(ValueError,'tar stream'):
                verify_source_archive(metadata,lock['files'])

    def test_real_relative_cpp_translation_unit_and_changed_header(self):
        with tempfile.TemporaryDirectory(prefix='rga inputs ') as name:
            root = Path(name)
            (root / 'api.h').write_text('#define SOURCE_VALUE 3\n')
            (root / 'api.cpp').write_text('#include "api.h"\nint api() {return SOURCE_VALUE;}\n')
            compiler = Path(shutil.which('clang++-18')).resolve()
            commands = [dict(directory=name, file='api.cpp',
                arguments=[str(compiler), '--driver-mode=g++', '-std=c++14', '-o', 'unused.o', '-c', 'api.cpp'])]
            first = builder.dependency_inputs(commands, compiler)
            self.assertEqual(first[str(root / 'api.h')], digest(root / 'api.h'))
            self.assertFalse((root / 'unused.o').exists())
            (root / 'api.h').write_text('#define SOURCE_VALUE 4\n')
            self.assertNotEqual(first, builder.dependency_inputs(commands, compiler))
            bad = copy.deepcopy(commands); bad[0]['arguments'][0] = '/bin/false'
            with self.assertRaisesRegex(ValueError, 'compiler'):
                builder.dependency_inputs(bad, compiler)

    def test_key_binds_sdk_source_and_configuration(self):
        values = {'/owned/work/source/a': 'a' * 64, '/sdk/header': 'b' * 64,
                  '/owned/work/cross.ini': 'c' * 64}
        config, source = {'optimization': 2}, {'a': 'a' * 64}
        key = candidate_fingerprint(values, '/owned/work', config, source)
        moved = {name.replace('/owned/work', '/another/work'): value for name, value in values.items()}
        self.assertEqual(key, candidate_fingerprint(moved, '/another/work', config, source))
        self.assertEqual(candidate_fingerprint(values, '/owned/work', {'flags': ['-I/owned/work/source']}, source),
            candidate_fingerprint(moved, '/another/work', {'flags': ['-I/another/work/source']}, source))
        for inputs, flags, files in (({**values, '/sdk/header': 'd' * 64}, config, source),
                                    (values, {'optimization': 3}, source), (values, config, {'a': 'f' * 64})):
            self.assertNotEqual(key, candidate_fingerprint(inputs, '/owned/work', flags, files))

    def test_optimized_interpreters_reject_missing_source_and_changed_notices(self):
        script = '''
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from rga_source import verify_source,verify_source_archive
root=Path(sys.argv[2]);data=json.loads((root/'authority.json').read_text())
try:
    if sys.argv[3]=='archive': verify_source_archive(root/'empty.tgz',data['lock']['files'])
    else: verify_source(root/'source',data['spec'],data['lock'])
except (ValueError,AssertionError):
    sys.exit(0)
print('UNSAFE_ACCEPT',sys.argv[3],flush=True)
sys.exit(91)
'''
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);source=root/'source';source.mkdir()
            spec,lock=self.fixture(source)
            (root/'authority.json').write_text(json.dumps(dict(spec=spec,lock=lock)))
            with tarfile.open(root/'empty.tgz','w:gz'):pass
            (source/'COPYING').write_text('changed license must not be accepted\n')
            for flags in ([],['-O'],['-OO']):
                for mode in ('archive','source'):
                    with self.subTest(flags=flags,mode=mode):
                        result=subprocess.run([sys.executable,*flags,'-B','-c',script,
                            str(PROJECT/'chromium'),name,mode],capture_output=True,text=True,timeout=10)
                        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_candidate_binds_payload_and_rejects_special_inputs(self):
        # This fixture proves inventory/metadata handling only. The fake library
        # is deliberately not ELF; real compilation/ABI is a separate build gate.
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);source=root/'source';source.mkdir();spec,lock=self.fixture(source)
            spec_file=root/'spec.json';spec_file.write_text(json.dumps(spec))
            lock['spec_sha256']=digest(spec_file)
            lock_file=root/'lock.json';lock_file.write_text(json.dumps(lock))
            workspace=root/'rga-work-fixture';(workspace/'objects').mkdir(parents=True)
            (workspace/'objects/compile_commands.json').write_text('[]\n')
            (workspace/'build.log').write_text('fixture only, not a compiler receipt\n')
            recipe=root/'recipe';recipe.write_text('fixture build input\n')
            inputs={str(recipe):digest(recipe)};configuration={}
            fingerprint=candidate_fingerprint(inputs,workspace,configuration,lock['files'])
            candidate=root/('rga-source-'+fingerprint[:16])/'candidate'
            for child in ('lib','licenses/rga','share/sources'):(candidate/child).mkdir(parents=True,exist_ok=True)
            (candidate/'lib/librga.so.2').write_text('not an ELF: fixture only\n')
            (candidate/'licenses/rga/COPYING').write_bytes((source/'COPYING').read_bytes())
            archive=candidate/'share/sources/librga-source.tar.gz'
            archive_source(source,lock['files'],archive)
            for p in candidate.rglob('*'):p.chmod(0o755 if p.is_dir() else 0o644)
            candidate.chmod(0o700)
            files={p.relative_to(candidate).as_posix():digest(p) for p in candidate.rglob('*') if p.is_file()}
            data=dict(kind='rga_source_candidate_v1',source_spec_sha256=digest(spec_file),source_lock_sha256=digest(lock_file),
                workspace=str(workspace),compile_commands_sha256=digest(workspace/'objects/compile_commands.json'),
                build_log_sha256=digest(workspace/'build.log'),inputs=inputs,configuration=configuration,
                input_fingerprint=fingerprint,files=files,source=spec,jobs=6,link_jobs=1)
            manifest=candidate/'rga-manifest.json';manifest.write_text(json.dumps(data));manifest.chmod(0o644)
            with patch.object(rga_source,'SPEC',spec_file),patch.object(rga_source,'LOCK',lock_file):
                self.assertEqual(verify_candidate(candidate),data)
                for key,value in (('source',{'declared_license':'wrong'}),('jobs',72),('link_jobs',True)):
                    changed=copy.deepcopy(data);changed[key]=value;manifest.write_text(json.dumps(changed))
                    with self.assertRaises(ValueError):verify_candidate(candidate)
                manifest.write_text(json.dumps(data))
                extra=candidate/'extra';extra.symlink_to(source,target_is_directory=True)
                with self.assertRaisesRegex(ValueError,'Unsafe'):verify_candidate(candidate)
                extra.unlink()
                before=recipe.read_bytes();recipe.unlink();os.mkfifo(recipe)
                with self.assertRaisesRegex(ValueError,'special'):verify_candidate(candidate)
                recipe.unlink();recipe.write_bytes(before)
                manifest.write_text(json.dumps(data)[:-1]+',"kind":"rga_source_candidate_v1"}')
                with self.assertRaisesRegex(ValueError,'Duplicate'):verify_candidate(candidate)
                manifest.write_text(json.dumps(data))
                (candidate/'lib/librga.so.2').write_text('changed library')
                with self.assertRaisesRegex(ValueError,'output'):verify_candidate(candidate)
                (candidate/'lib/librga.so.2').write_text('not an ELF: fixture only\n')
                with tarfile.open(archive,'w:gz'):pass
                changed=copy.deepcopy(data);changed['files']['share/sources/librga-source.tar.gz']=digest(archive)
                manifest.write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError,'inventory'):verify_candidate(candidate)


if __name__ == '__main__':
    unittest.main()

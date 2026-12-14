# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the unmodified package preparer with real Chromium ZIP/CRX3 libraries.

No runtime activation, network, Ninja, upstream writes or device operations.
Existing pinned host archives are required. These tests do not certify browser
extension activation, Profile persistence or device rendering.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import shlex
import stat
import subprocess
import tempfile
import unittest
import warnings
import zipfile

from check_application_chromium_syntax import flags

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
OUTPUT = SOURCE / 'out/dictpen-arm64'
HOST = OUTPUT / 'clang_x64'


class ExtensionPackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        cls.scratch = tempfile.TemporaryDirectory(prefix='pb-extension-package-')
        cls.addClassCleanup(cls.scratch.cleanup)
        scratch = Path(cls.scratch.name)
        include = scratch / 'pen_browser'
        include.mkdir()
        (include / 'pen_extension_package.h').symlink_to(ROOT / 'chromium/embedder/pen_extension_package.h')
        (include / 'pen_extension_catalog.h').symlink_to(ROOT / 'chromium/embedder/pen_extension_catalog.h')
        for name in ('pen_session_restore.h', 'pen_browser_store.h', 'pen_preferences.h'):
            (include / name).symlink_to(ROOT / 'chromium/embedder' / name)
        compiler = SOURCE / 'third_party/llvm-build/Release+Asserts/bin/clang++'
        values = flags(HOST / 'obj/base/base.ninja')
        arguments = [arg for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps')
                     for arg in shlex.split(values.get(key, '')) if not arg.startswith('-fcrash-diagnostics-dir=')]
        arguments = ['-I' + str(scratch), *arguments]
        arguments += ['-I' + str(OUTPUT / 'gen'),
                      '-I' + str(SOURCE / 'third_party/protobuf/src'),
                      '-fcrash-diagnostics-dir=' + str(scratch),
                      '-fmodule-name=' + values['cc_module_name'] + '_Private',
                      '-Wno-global-constructors', '-Wno-exit-time-destructors']
        sources = [ROOT / 'chromium/tests/extension_package_probe.cc',
                   ROOT / 'chromium/embedder/pen_extension_package.cc']
        sources.append(ROOT / 'chromium/embedder/pen_extension_catalog.cc')
        sources.append(ROOT / 'chromium/embedder/pen_preferences.cc')
        sources += [SOURCE / name for name in (
            'components/crx_file/crx_verifier.cc', 'components/crx_file/crx_creator.cc',
            'components/crx_file/id_util.cc', 'third_party/zlib/google/zip_reader.cc',
            'third_party/zlib/google/zip_internal.cc', 'base/simdutf_shim.cc',
            'third_party/simdutf/simdutf.cpp')]
        sources.append(OUTPUT / 'gen/components/crx_file/crx3.pb.cc')
        sanitizer = os.environ.get('PB_EXTENSION_PACKAGE_SANITIZERS', '')
        if sanitizer not in ('', 'undefined', 'address,undefined'):
            raise ValueError('Unsupported package-test sanitizer configuration')
        sanitizers = ['-fsanitize=' + sanitizer, '-fno-sanitize-trap=all'] if sanitizer else []
        objects = []
        for index, source in enumerate(sources):
            obj = scratch / f'{index}.o'
            # libbase's stricter numeric warnings are not enabled by these
            # upstream dependency targets. Keep our preparer at full warnings.
            upstream = ['-Wno-sign-conversion', '-Wno-shorten-64-to-32',
                            '-Wno-implicit-int-conversion'] if index >= 4 else []
            if source.name == 'pen_preferences.cc':
                upstream += ['-DPEN_CHROMIUM_SQLITE']
            if source.name == 'simdutf.cpp':
                upstream += ['-Wno-unused-const-variable', '-Wno-unused-function',
                             '-Wno-array-bounds', '-Wno-extra-semi', '-DSIMDUTF_IMPLEMENTATION_ICELAKE=0']
            subprocess.run([str(compiler), *arguments, *sanitizers, *upstream, '-c', str(source), '-o', str(obj)],
                           cwd=OUTPUT, check=True, timeout=90)
            objects.append(str(obj))
        cflags = [arg for key in ('defines', 'include_dirs', 'cflags')
                  for arg in shlex.split(values.get(key, '')) if not arg.startswith('-fcrash-diagnostics-dir=')]
        for name in ('ioapi', 'unzip'):
            obj = scratch / f'{name}.o'
            subprocess.run([str(compiler.parent / 'clang'), *cflags, *sanitizers,
                            '-Wno-sign-conversion', '-Wno-shorten-64-to-32',
                            '-Wno-implicit-int-conversion', '-Wno-sign-compare', '-DUSE_FILE32API', '-c',
                            str(SOURCE / f'third_party/zlib/contrib/minizip/{name}.c'), '-o', str(obj)],
                           cwd=OUTPUT, check=True, timeout=90)
            objects.append(str(obj))
        obj = scratch / 'utf8_range.o'
        subprocess.run([str(compiler.parent / 'clang'), *cflags, *sanitizers, '-Wno-sign-conversion',
                        '-Wno-shorten-64-to-32', '-Wno-implicit-int-conversion', '-Wno-sign-compare',
                        '-c', str(SOURCE / 'third_party/protobuf/third_party/utf8_range/utf8_range.c'),
                        '-o', str(obj)], cwd=OUTPUT, check=True, timeout=90)
        objects.append(str(obj))
        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in HOST.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([str(compiler.parent / 'llvm-ar'), 't', str(path)], text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            archives.append(str(path))
        directories = [HOST / 'obj/third_party' / name for name in ('boringssl/boringssl_asm', 'perfetto', 'abseil-cpp')]
        directories += [HOST / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd', 'zlib_data_chunk_simd')]
        members = sorted(str(path) for directory in directories for path in directory.rglob('*.o'))
        dependencies = scratch / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members], check=True, timeout=90)
        archives.append(str(dependencies))
        cls.binary = scratch / 'package'
        subprocess.run([str(compiler), *sanitizers, '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=12', *objects, '-Wl,--start-group', *archives,
                        '-Wl,--end-group', '-ldl', '-lrt', '-lm', '-latomic', '-lglib-2.0', '-o', str(cls.binary)],
                       cwd=OUTPUT, check=True, timeout=90)
        print('Package preparation SHA256:', hashlib.sha256(sources[1].read_bytes()).hexdigest())

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=self.scratch.name)
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.profile = self.root / 'profile'
        self.profile.mkdir()

    def invoke(self, path, mode='accept', target=None):
        result = subprocess.run([str(self.binary), str(path), str(target or self.profile), mode],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        stage = self.profile / 'ExtensionStaging'
        self.assertFalse(stage.exists() and any(stage.iterdir()), 'Package cleanup must complete')

    def test_real_extension_navigation_urls(self):
        valid = 'chrome-extension://' + 'a'*32 + '/app.html?route=home'
        for url in (valid, 'chrome-extension://'+'p'*32+'/options.html#view'):
            self.invoke(url, 'navigation-accept')
            self.invoke(url, 'navigation-user')
        # SCHEME_WITH_HOST canonicalization discards userinfo/port before the
        # production GURL policy sees it. Verify the safe loaded URL, not raw text.
        for url in ('chrome-extension://user:password@'+'a'*32+'/app.html',
                    'chrome-extension://'+'a'*32+':123/app.html'):
            self.invoke(url, 'navigation-normalized')
            self.invoke(url, 'navigation-user')
        for url in ('chrome-extension://short/app.html', 'chrome-extension://'+'q'*32+'/app.html',
                    'chrome-extension:///app.html', 'https://'+'a'*32+'/app.html', 'chrome://settings/'):
            with self.subTest(url=url):
                self.invoke(url, 'navigation-reject')

    def archive(self, entries=None):
        path = self.root / 'addon.zip'
        with warnings.catch_warnings(), zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
            warnings.simplefilter('ignore', UserWarning)
            for name, data in entries or [('manifest.json', '{"manifest_version":3}'), ('nested/code.js', '/* fixture */')]:
                archive.writestr(name, data)
        return path

    def test_real_zip_and_tampered_prepared_package(self):
        path = self.archive()
        self.invoke(path)
        self.invoke(path, 'tamper')

    def test_production_source_parser(self):
        entry = dict(id='a'*32, name='Reader', summary='A test', version='1.2.0.4',
                     icon='extensions/a/icon.png', detail='extensions/a/detail.json')
        index = dict(schema_version=1, name='Test source', extensions=[entry])
        detail = dict(schema_version=1, id='a'*32, version='1.2.0.4', description='Plain text\nOnly text',
                      screenshots=[dict(path='extensions/a/screen.webp', description='Screen')],
                      package=dict(path='extensions/a/package.zip', format='zip', size=100, sha256='0'*64))
        def check(catalog=index, data=detail, root='https://example.test/source/', accept=True):
            file=self.root/'catalog.json'
            file.write_text(json.dumps(dict(index=json.dumps(catalog), detail=json.dumps(data))))
            result=subprocess.run([str(self.binary), root, str(file), 'catalog-accept' if accept else 'catalog-reject'],
                                  capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        check();check(root='http://127.0.0.1:8080/source/')
        for root in ('file:///source/', 'https://a:b@example.test/source/', 'https://example.test/source/?x=1',
                     'https://example.test/source/../outside/', 'https://example.test/source/%2e%2e/'):
            check(root=root,accept=False)
        for path in ('../a', '/a', 'https://example.test/source/a', 'a/%2e%2e/b', 'a//b', 'a\\b', 'a?b'):
            check(catalog={**index,'extensions':[{**entry,'icon':path}]},accept=False)
        for value in ('0','0.0.0','1.2.3.4.5','65536','01','v1','1.2-beta'):
            check(catalog={**index,'extensions':[{**entry,'version':value}]},accept=False)
        check(catalog={**index,'extensions':[entry,entry]},accept=False)
        check(data={**detail,'id':'b'*32},accept=False)
        check(data={**detail,'version':'1.2'},accept=False)
        check(data={**detail,'package':{**detail['package'],'size':67108865}},accept=False)
        check(data={**detail,'screenshots':detail['screenshots']*7},accept=False)
        check(data={**detail,'description':'<script>not executed</script>'})

    def test_real_crx3_signature_and_changed_archive(self):
        path = self.archive()
        signed = self.root / 'addon.crx'
        self.invoke(path, 'sign', signed)
        self.invoke(signed, 'signed')
        data = bytearray(signed.read_bytes())
        data[-15] ^= 1
        signed.write_bytes(data)
        self.invoke(signed, 'reject')

    def test_zip_traversal_duplicates_links_missing_manifest(self):
        for name in ('../outside', '/outside', 'nested/../../outside', 'bad\\name'):
            self.invoke(self.archive([('manifest.json', '{}'), (name, 'bad')]), 'reject')
        self.invoke(self.archive([('manifest.json', '{}'), ('manifest.json', '{}')]), 'reject')
        link = zipfile.ZipInfo('link')
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.invoke(self.archive([('manifest.json', '{}'), (link, '/etc/passwd')]), 'reject')
        self.invoke(self.archive([('nested/manifest.json', '{}')]), 'reject')
        self.assertFalse((self.root / 'outside').exists())

    def test_count_and_expanded_byte_limits(self):
        entries = [('manifest.json', '{}')] + [(f'f{i}', '') for i in range(4096)]
        self.invoke(self.archive(entries), 'reject')
        self.invoke(self.archive([('manifest.json', '{}'), ('large', b'a' * (64*1024*1024))]), 'reject')

    def test_directory_copy_symlink_hardlink_and_profile_boundary(self):
        folder = self.root / 'folder'
        folder.mkdir()
        (folder / 'manifest.json').write_text('{}')
        self.invoke(folder)
        (folder / 'link').symlink_to('/etc/passwd')
        self.invoke(folder, 'reject')
        (folder / 'link').unlink()
        os.link(folder / 'manifest.json', folder / 'link')
        self.invoke(folder, 'reject')
        self.invoke(self.root, 'reject')
        self.invoke(self.profile, 'reject')

    def test_retired_versions_removed_only_after_startup_keep_snapshot(self):
        managed = self.profile / 'ManagedExtensions' / ('a' * 32)
        kept = managed / '12345678-1234-4234-8234-123456789abc' / 'content'
        retired = managed / '22345678-1234-4234-8234-123456789abc' / 'content'
        unknown = managed / 'not-owned'
        staged = self.profile / 'ExtensionStaging/scoped_dir-orphan/content'
        for path in (kept, retired, unknown, staged):
            path.mkdir(parents=True)
            (path / 'manifest.json').write_text('{}')
        self.invoke(kept, 'cleanup')
        self.assertTrue((kept / 'manifest.json').is_file())
        self.assertTrue((unknown / 'manifest.json').is_file())
        self.assertFalse(retired.parent.exists())

    def test_staging_alias_cannot_redirect_writes(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (self.profile / 'ExtensionStaging').symlink_to(outside)
        self.invoke(self.archive(), 'reject')
        self.assertFalse(any(outside.iterdir()))


if __name__ == '__main__':
    unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Source-independent gates for the real coherent-kernel controller."""
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location('coherent_build', SCRIPTS / 'build_g17_kernel_candidate.py')
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)


class KernelBuildTests(unittest.TestCase):
    def config(self):
        return ('CONFIG_LOCALVERSION="-pen-managed"\nCONFIG_MALI_BIFROST=m\n'
            'CONFIG_OF=y\nCONFIG_REGULATOR=y\nCONFIG_PM_OPP=y\n'
            'CONFIG_MALI_BIFROST_DEVFREQ=y\nCONFIG_MODULES=y\n')

    def test_managed_module_cannot_lose_prerequisites_or_claim_stock_release(self):
        self.assertEqual(BUILD.verify_config(self.config())['CONFIG_MALI_BIFROST'], 'm')
        for key in ('CONFIG_LOCALVERSION', 'CONFIG_MALI_BIFROST', 'CONFIG_OF',
                    'CONFIG_REGULATOR', 'CONFIG_PM_OPP', 'CONFIG_MALI_BIFROST_DEVFREQ', 'CONFIG_MODULES'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                BUILD.verify_config('\n'.join(line for line in self.config().splitlines() if not line.startswith(key + '=')))
        with self.assertRaises(ValueError): BUILD.verify_config(self.config() + 'CONFIG_LOCALVERSION_AUTO=y\n')
        with self.assertRaises(ValueError): BUILD.verify_config(self.config().replace('-pen-managed', ''))

    def symbols(self):
        names = sorted(BUILD.REQUIRED | {'module_layout'})
        exports = '\n'.join('0x00000000 ' + name + ' vmlinux EXPORT_SYMBOL_GPL' for name in names)
        imports = '\n'.join(str(i) + ': 0 0 NOTYPE GLOBAL DEFAULT UND ' + name for i, name in enumerate(names))
        return exports, imports

    def test_actual_imports_require_owned_kernel_exports_and_no_legacy_api(self):
        exports, imports = self.symbols()
        self.assertEqual(set(BUILD.verify_symbols(exports, imports)), BUILD.REQUIRED | {'module_layout'})
        for bad_exports, bad_imports in (
            (exports.replace(' vmlinux ', ' foreign_module '), imports),
            (exports.replace('EXPORT_SYMBOL_GPL', 'EXPORT_SYMBOL'), imports),
            (exports + '\n' + exports.splitlines()[0], imports),
            (exports, imports + '\n99: 0 0 NOTYPE GLOBAL DEFAULT UND missing'),
            (exports, imports + '\n99: 0 0 NOTYPE GLOBAL DEFAULT UND dev_pm_opp_put_regulators'),
            ('bad line', imports), (exports, '')):
            with self.subTest(exports=bad_exports, imports=bad_imports), self.assertRaises((ValueError, RuntimeError)):
                BUILD.verify_symbols(bad_exports, bad_imports)

    def test_archive_preserves_source_modes_and_refuses_existing_or_escaping_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / 'source.tar'
            with tarfile.open(archive, 'w') as stream:
                item = tarfile.TarInfo('scripts/config'); item.mode = 0o755; item.size = 4
                stream.addfile(item, io.BytesIO(b'test'))
            destination = root / 'new'
            BUILD.extract_source(archive, destination)
            self.assertEqual((destination / 'scripts/config').read_bytes(), b'test')
            self.assertTrue((destination / 'scripts/config').stat().st_mode & 0o111)
            with self.assertRaises(ValueError): BUILD.extract_source(archive, destination)
            link = root / 'link'; link.symlink_to(root / 'absent')
            with self.assertRaises(ValueError): BUILD.extract_source(archive, link)
            with tarfile.open(archive, 'w') as stream:
                item = tarfile.TarInfo('../escape'); item.size = 4
                stream.addfile(item, io.BytesIO(b'test'))
            with self.assertRaises(tarfile.FilterError): BUILD.extract_source(archive, root / 'unsafe')
            self.assertFalse((root / 'escape').exists())

    def test_archive_cannot_link_outside_the_new_source(self):
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); archive = root / 'source.tar'
                with tarfile.open(archive, 'w') as stream:
                    item = tarfile.TarInfo('link'); item.type = kind; item.linkname = '../outside'
                    stream.addfile(item)
                with self.assertRaises(tarfile.FilterError): BUILD.extract_source(archive, root / 'source')
                self.assertFalse((root / 'outside').exists())

    def command(self, root, extra):
        return subprocess.run([sys.executable, str(SCRIPTS / 'build_g17_kernel_candidate.py'),
            '--source-root', str(root / 'source'), '--config', str(root / 'absent-config'),
            '--gcc-root', str(root / 'absent-gcc'), '--gcc-archive', str(root / 'absent-archive'),
            '--build-root', str(root / 'output'), *extra], text=True, capture_output=True, timeout=10)

    def test_unsafe_output_and_jobs_fail_before_creating_any_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); (root / 'source').mkdir()
            for extra, expected in ((['--jobs', '0'], '--jobs must be'),
                (['--build-root', str(root / 'source/subdir')], 'outside the source tree')):
                with self.subTest(extra=extra):
                    done = self.command(root, extra)
                    self.assertNotEqual(done.returncode, 0)
                    self.assertIn(expected, done.stderr)
                    self.assertEqual(list((root / 'source').iterdir()), [])
                    self.assertFalse((root / 'output').exists())

    def test_unpinned_git_input_rejects_before_compiler_or_archive_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); source = root / 'source'; source.mkdir()
            (source / 'keep').write_text('unchanged\n')
            subprocess.run(['git', 'init', '-q', str(source)], check=True)
            subprocess.run(['git', '-C', str(source), 'add', 'keep'], check=True)
            subprocess.run(['git', '-C', str(source), '-c', 'user.name=Fixture', '-c',
                'user.email=fixture@example.invalid', 'commit', '-q', '-m', 'fixture'], check=True)
            done = self.command(root, [])
            self.assertNotEqual(done.returncode, 0)
            self.assertIn('exact clean non-Android reference', done.stderr)
            self.assertFalse((root / 'output').exists())
            self.assertEqual((source / 'keep').read_text(), 'unchanged\n')
            self.assertEqual(subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain'], text=True), '')


if __name__ == '__main__':
    unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real shallow Git closure and delivery gates; no synthetic kernel acceptance."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import package_g17_source_bundle as bundle


class SourceBundleTests(unittest.TestCase):
    def git(self, root, *command):
        return subprocess.check_output(['git', '-C', str(root), *command], text=True).strip()

    def test_actual_git_snapshot_is_independent_one_commit_and_clonable_offline(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); source = root / 'original'; reference = root / 'reference.git'
            subprocess.run(['git', 'init', '-q', str(source)], check=True)
            for text in ('first', 'second'):
                (source / 'source.c').write_text(text + '\n')
                subprocess.run(['git', '-C', str(source), 'add', 'source.c'], check=True)
                subprocess.run(['git', '-C', str(source), '-c', 'user.name=Fixture',
                    '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', text], check=True)
            (source / '.git/hooks/keep').write_text('must remain unchanged\n')
            self.git(source, 'remote', 'add', 'origin', 'https://fixture:secret@example.invalid/not-fetched')
            revision = self.git(source, 'rev-parse', 'HEAD')
            expected = subprocess.check_output(['git', '-C', str(source), 'archive', '--format=tar', revision])
            with (root / 'log').open('w') as log: bundle.snapshot(source, reference, revision, log)
            self.assertEqual(self.git(reference, 'rev-list', '--count', 'HEAD'), '1')
            self.assertEqual(self.git(source, 'rev-list', '--count', 'HEAD'), '2')
            self.assertEqual((source / '.git/hooks/keep').read_text(), 'must remain unchanged\n')
            self.assertNotIn('remote.', self.git(reference, 'config', '--list'))
            self.assertFalse((reference / 'FETCH_HEAD').exists()); self.assertFalse((reference / 'hooks').exists())
            clone = root / 'restored'
            subprocess.run(['git', 'clone', '--no-local', '--no-hardlinks', '--depth=1', '--no-tags',
                reference.as_uri(), str(clone)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual(self.git(clone, 'rev-parse', 'HEAD'), revision)
            self.assertEqual(self.git(clone, 'status', '--porcelain', '--untracked-files=all'), '')
            self.assertEqual(subprocess.check_output(['git', '-C', str(clone), 'archive', '--format=tar', revision]), expected)
            with (root / 'log').open('a') as log, self.assertRaises(ValueError):
                bundle.snapshot(source, reference, revision, log)

    def test_git_environment_does_not_inherit_object_roots_config_or_preload(self):
        with patch.dict(os.environ, {'GIT_DIR': '/foreign', 'GIT_CONFIG_COUNT': '1',
                'GIT_CONFIG_KEY_0': 'include.path', 'LD_PRELOAD': '/not-used', 'LD_LIBRARY_PATH': '/foreign'}):
            env = bundle.git_environment()
        self.assertNotIn('GIT_DIR', env); self.assertNotIn('GIT_CONFIG_COUNT', env)
        self.assertNotIn('GIT_CONFIG_KEY_0', env); self.assertNotIn('LD_PRELOAD', env)
        self.assertNotIn('LD_LIBRARY_PATH', env); self.assertEqual(env['GIT_CONFIG_GLOBAL'], '/dev/null')

    def payload(self, root):
        payload = root / 'payload'; payload.mkdir()
        (payload / 'source.c').write_text('source\n')
        files = {name: row for name, row in bundle.tree_inventory(payload).items() if row['kind'] == 'file'}
        manifest = dict(version=1, files=files, public_release_accepted=False)
        (payload / 'manifest.json').write_text(json.dumps(manifest))
        manifest['manifest_sha256'] = bundle.policy.sha(payload / 'manifest.json')
        return payload, manifest

    def test_real_archive_transport_is_repeatable_and_bound_to_content_modes_and_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); payload, manifest = self.payload(root)
            for name in ('one.gz', 'two.gz'):
                bundle.write_archive(payload, root / name, 123)
                bundle.verify_archive(root / name, manifest)
            self.assertEqual((root / 'one.gz').read_bytes(), (root / 'two.gz').read_bytes())
            self.assertEqual((root / 'one.gz').stat().st_mode & 0o777, 0o600)
            wrong = copy.deepcopy(manifest); wrong['files']['source.c']['mode'] ^= 0o111
            with self.assertRaises(ValueError): bundle.verify_archive(root / 'one.gz', wrong)
            wrong = copy.deepcopy(manifest); wrong['manifest_sha256'] = '0' * 64
            with self.assertRaises(ValueError): bundle.verify_archive(root / 'one.gz', wrong)
            with self.assertRaises(FileExistsError): bundle.write_archive(payload, root / 'one.gz', 123)
            (payload / 'outside').symlink_to(root / 'absent')
            with self.assertRaises(ValueError): bundle.write_archive(payload, root / 'links.gz', 123)

    def test_archive_rejects_extra_missing_duplicate_traversal_and_link_entries(self):
        for case in ('extra', 'missing', 'duplicate', 'escape', 'absolute', 'link'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary); payload, manifest = self.payload(root); archive = root / 'bad.gz'
                with tarfile.open(archive, 'w:gz') as stream:
                    stream.add(payload / 'manifest.json', arcname='manifest.json')
                    if case != 'missing': stream.add(payload / 'source.c', arcname='source.c')
                    if case != 'missing':
                        item = tarfile.TarInfo(dict(extra='extra.c', duplicate='source.c', escape='../escape',
                            absolute='/absolute', link='link')[case])
                        if case == 'link': item.type = tarfile.SYMTYPE; item.linkname = '/outside'
                        else: item.size = 1
                        stream.addfile(item, None if case == 'link' else io.BytesIO(b'x'))
                with self.assertRaises(ValueError): bundle.verify_archive(archive, manifest)

    def test_source_inventory_preserves_links_modes_and_does_not_follow_external_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); source = root / 'source'; source.mkdir()
            (root / 'outside').write_text('outside\n')
            (source / 'script').write_text('source\n'); (source / 'script').chmod(0o755)
            (source / 'link').symlink_to('../outside')
            inventory = bundle.tree_inventory(source)
            self.assertEqual(inventory['link'], dict(kind='symlink', target='../outside'))
            self.assertEqual(inventory['script']['mode'], 0o755)
            self.assertEqual(inventory['script']['sha256'], hashlib.sha256(b'source\n').hexdigest())
            os.mkfifo(source / 'special')
            with self.assertRaises(ValueError): bundle.tree_inventory(source)

    def build_fixture(self, root):
        config = ('CONFIG_LOCALVERSION="-pen-managed"\nCONFIG_MALI_BIFROST=m\nCONFIG_OF=y\n'
            'CONFIG_REGULATOR=y\nCONFIG_PM_OPP=y\nCONFIG_MALI_BIFROST_DEVFREQ=y\nCONFIG_MODULES=y\n')
        artifacts = {}
        for name in ('.config', 'vmlinux', 'System.map', 'Module.symvers', 'modules.order',
                'arch/arm64/boot/Image', str(bundle.policy.BIFROST / 'bifrost_kbase.ko')):
            path = root / 'kernel-out' / name; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(config if name == '.config' else 'unit fixture; not a kernel binary\n')
            artifacts['kernel-out/' + name] = dict(sha256=bundle.policy.sha(path), bytes=path.stat().st_size)
        (root / 'build.log').write_text('fixture\n'); command = root / 'kernel-out/.object.cmd'; command.write_text('fixture\n')
        return dict(kind='private-coherent-managed-kernel', outcome='linked-coherent-candidate',
            source_unchanged=True, build_inputs_unchanged=True, installed=False, hardware_accepted=False,
            stock_kernel_abi_accepted=False, public_release_accepted=False, release='5.10.160-pen-managed',
            inputs=dict(revision=bundle.policy.REVISION), output=str(root), artifacts=artifacts,
            kbuild_commands={'kernel-out/.object.cmd': bundle.policy.sha(command)}, log_sha256=bundle.policy.sha(root / 'build.log'))

    def test_actual_build_gate_refuses_changed_artifacts_receipt_claims_or_command_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); receipt = self.build_fixture(root)
            bundle.verify_build(receipt, root)
            for key, value in (('installed', True), ('source_unchanged', 1), ('hardware_accepted', True),
                    ('stock_kernel_abi_accepted', True), ('public_release_accepted', True),
                    ('outcome', 'failed'), ('release', '5.10.160'), ('kbuild_commands', {})):
                bad = copy.deepcopy(receipt); bad[key] = value
                with self.subTest(key=key), self.assertRaises(ValueError): bundle.verify_build(bad, root)
            bad = copy.deepcopy(receipt); bad['artifacts']['kernel-out/vmlinux']['bytes'] += 1
            with self.assertRaises(ValueError): bundle.verify_build(bad, root)
            bad = copy.deepcopy(receipt); bad['kbuild_commands'] = {'../outside': '0' * 64}
            with self.assertRaises(ValueError): bundle.verify_build(bad, root)
            (root / 'kernel-out/vmlinux').write_text('changed\n')
            with self.assertRaises(ValueError): bundle.verify_build(receipt, root)

    def test_bundle_cannot_preserve_setuid_or_setgid_modes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); payload, manifest = self.payload(root)
            (payload / 'source.c').chmod(0o4755)
            with self.assertRaises(ValueError): bundle.write_archive(payload, root / 'bad.gz', 123)
            with self.assertRaises(ValueError): bundle.normalize_payload_modes(payload)

    def test_normalized_payload_survives_actual_safe_data_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); payload, manifest = self.payload(root)
            (payload / 'source.c').chmod(0o664)
            (payload / 'executable').write_text('script\n'); (payload / 'executable').chmod(0o775)
            (payload / 'readonly').write_text('objects\n'); (payload / 'readonly').chmod(0o444)
            bundle.normalize_payload_modes(payload)
            files = {name: row for name, row in bundle.tree_inventory(payload).items()
                if row['kind'] == 'file' and name != 'manifest.json'}
            self.assertEqual(files['source.c']['mode'], 0o644)
            self.assertEqual(files['readonly']['mode'], 0o644)
            self.assertEqual(files['executable']['mode'], 0o755)
            manifest['files'] = files
            (payload / 'manifest.json').write_text(json.dumps(manifest))
            manifest['manifest_sha256'] = bundle.policy.sha(payload / 'manifest.json')
            archive = root / 'normalized.gz'; bundle.write_archive(payload, archive, 123)
            bundle.verify_archive(archive, manifest)
            restored = root / 'restored'; restored.mkdir()
            with tarfile.open(archive) as stream: stream.extractall(restored, filter='data')
            self.assertEqual(bundle.tree_inventory(restored), bundle.tree_inventory(payload))

    def test_unsafe_output_refuses_before_any_reference_or_build_access(self):
        entry = Path(bundle.__file__)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); source = root / 'source'; source.mkdir()
            existing = root / 'existing'; existing.mkdir(); (existing / 'keep').write_text('keep\n')
            for output, reason in ((existing, 'Output must be new'), (source / 'new', 'outside source')):
                done = subprocess.run([sys.executable, str(entry), '--source-root', str(source),
                    '--config', str(root / 'absent'), '--build-output', str(root / 'absent-build'),
                    '--output', str(output)], text=True, capture_output=True, timeout=10)
                self.assertNotEqual(done.returncode, 0); self.assertIn(reason, done.stderr)
            self.assertEqual((existing / 'keep').read_text(), 'keep\n'); self.assertEqual(list(source.iterdir()), [])


if __name__ == '__main__': unittest.main()

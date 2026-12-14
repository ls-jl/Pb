# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real cache filesystem/transactions; engine/toolchain evidence is a boundary."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runtime_cache as cache


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='pen-content-cache-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        program = self.root / 'main.c'
        program.write_text('int main(void) { return 0; }\n')
        self.elf = self.root / 'fixture-elf'
        subprocess.run(['cc', str(program), '-o', str(self.elf)], check=True, capture_output=True)
        self.verifications = []

    def stage(self, number, notice=True, parent=None):
        binary_sha = cache.digest(self.elf)
        path = (parent or self.root) / ('pen-m150-' + binary_sha[:12] + '-' + str(number) + '.staging')
        path.mkdir(mode=0o700)
        shutil.copy2(self.elf, path / 'pen_browser')
        (path / 'pen_browser').chmod(0o755)
        record = dict(kind='completed_engine_build_v1', engine='pen_browser', source='/pinned/source',
            started_ns=number, completed_ns=number + 1, primary_relinked=number == 1,
            previous_receipt_sha256=str(number), inputs={'source': 'fixture-pinned-inputs'},
            stage_status={'gn': 'gn-event-' + str(number), 'ninja': 'ninja-event-' + str(number)},
            outputs={'pen_browser': binary_sha}, producer_inputs={'builder': 'fixture-builder'})
        manifest = dict(engine='pen_browser', unstripped_content_sha256=binary_sha,
            distribution_variant='gpu-private', assembly_stage=str(path), engine_build=record,
            build=dict(state='completed', exit_code=0, command=['ninja', 'pen_browser'], cwd='/pinned/source',
                elapsed_seconds=number, free_bytes=number, pid=number),
            helper_toolchain={'commands': [['cc', '-L' + str(path / 'lib'), '-o', str(path / 'pen_browser')]]},
            launcher_inputs={'engine_build': hashlib.sha256((json.dumps(record, indent=2) + '\n').encode()).hexdigest(),
                'engine_notices': None}, engine_notices=None, source={'revision': 'fixture-source'})
        if notice:
            (path / cache.NOTICE).parent.mkdir(parents=True)
            value = dict(engine_build=record, gn_tool=dict(path='/pinned/gn', sha256='fixture-gn',
                stage_sha256=record['stage_status']['gn']), components=['unchanged notice owner'],
                outputs={'original.txt': 'fixture license bytes'})
            body = json.dumps(value).encode()
            (path / cache.NOTICE).write_bytes(body)
            summary = dict(manifest_sha256=hashlib.sha256(body).hexdigest(), components=1)
            manifest['engine_notices'] = summary
            manifest['launcher_inputs']['engine_notices'] = copy.deepcopy(summary)
        manifest['files'] = [dict(path=p.relative_to(path).as_posix(), sha256=cache.digest(p), bytes=p.stat().st_size)
            for p in sorted(path.rglob('*')) if p.is_file()]
        (path / 'runtime-manifest.json').write_text(json.dumps(manifest, indent=2))
        manifest['content_identity'] = cache.content_identity(path, manifest)
        (path / 'runtime-manifest.json').write_text(json.dumps(manifest, indent=2))
        return path, manifest

    def verify(self, path):
        self.verifications.append(path)
        manifest = json.loads((path / 'runtime-manifest.json').read_text())
        self.assertTrue((path / 'pen_browser').read_bytes().startswith(b'\x7fELF'))
        cache.verify_identity(path, manifest)

    def test_distinct_build_events_reuse_original_bytes_and_provenance(self):
        first, a = self.stage(1)
        target, event, reused = cache.publish(self.root, first, self.verify, reserve=0)
        self.assertFalse(reused)
        original = cache.snapshot(target)
        original_bytes = (target / 'runtime-manifest.json').read_bytes()
        second, b = self.stage(2)
        self.assertNotEqual(a['engine_build'], b['engine_build'])
        self.assertEqual(a['content_identity'], b['content_identity'])
        again, receipt, reused = cache.publish(self.root, second, self.verify, reserve=0)
        self.assertTrue(reused)
        self.assertEqual(target, again)
        self.assertEqual(cache.snapshot(target), original)
        self.assertEqual((target / 'runtime-manifest.json').read_bytes(), original_bytes)
        self.assertFalse(second.exists())
        evidence = json.loads(receipt.read_text())
        self.assertEqual(json.loads(evidence['current_manifest_text'])['engine_build'], b['engine_build'])
        self.assertEqual(evidence['retained_manifest_sha256'], cache.digest(target / 'runtime-manifest.json'))
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        self.assertTrue(event.is_file())
        self.assertEqual(len(list((self.root / 'runtimes').iterdir())), 1)
        self.assertEqual(self.verifications, [first, second, target])

    def test_changed_source_compiler_flags_driver_or_modes_do_not_alias(self):
        first, original = self.stage(1)
        for name in ('source', 'compiler', 'driver', 'mode', 'unknown-field'):
            second, changed = self.stage(2)
            if name == 'source': changed['source']['revision'] = 'different'
            elif name == 'compiler': changed['helper_toolchain']['commands'][0].insert(1, '-ffast-math')
            elif name == 'driver': changed['driver_policy'] = 'different'
            elif name == 'mode': (second / 'pen_browser').chmod(0o700)
            else: changed['engine_build']['future_semantic_input'] = 'different'
            if name == 'unknown-field':
                changed['launcher_inputs']['engine_build'] = hashlib.sha256((json.dumps(changed['engine_build'], indent=2) + '\n').encode()).hexdigest()
                # Full notice validation would already reject this stale bundle.
                with self.assertRaises(ValueError):cache.content_identity(second, changed)
            else:
                self.assertNotEqual(cache.content_identity(first, original), cache.content_identity(second, changed))
            shutil.rmtree(second)

    def test_changed_notice_evidence_or_binding_is_never_ignored(self):
        first, a = self.stage(1)
        second, b = self.stage(2)
        path = second / cache.NOTICE
        value = json.loads(path.read_text())
        value['components'] = ['new owner/license']
        path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):cache.content_identity(second, b)
        sha = cache.digest(path)
        b['engine_notices']['manifest_sha256'] = sha
        b['launcher_inputs']['engine_notices']['manifest_sha256'] = sha
        next(item for item in b['files'] if item['path'] == cache.NOTICE).update(sha256=sha, bytes=path.stat().st_size)
        self.assertNotEqual(cache.content_identity(first, a), cache.content_identity(second, b))
        value['gn_tool']['stage_sha256'] = 'unbound'
        path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):cache.content_identity(second, b)

    def test_corrupt_cached_payload_preserves_both_trees(self):
        first, _ = self.stage(1)
        target, _, _ = cache.publish(self.root, first, self.verify, reserve=0)
        (target / 'pen_browser').write_bytes(b'corrupt')
        second, _ = self.stage(2)
        with self.assertRaises((AssertionError, ValueError)):
            cache.publish(self.root, second, self.verify, reserve=0)
        self.assertTrue(second.is_dir())
        self.assertEqual((target / 'pen_browser').read_bytes(), b'corrupt')

    def test_verifier_error_and_mutation_do_not_publish_or_reuse(self):
        for mutate in (False, True):
            first, _ = self.stage(1)
            def fail(path):
                if mutate:(path / 'unlisted').write_bytes(b'not immutable')
                else:raise RuntimeError('injected ABI/notice failure')
            with self.assertRaises((RuntimeError, ValueError)):
                cache.publish(self.root, first, fail, reserve=0)
            self.assertTrue(first.is_dir())
            self.assertFalse((self.root / 'runtimes').exists())
            shutil.rmtree(first)

    def test_failed_event_keeps_cached_bytes_and_fresh_evidence(self):
        first, _ = self.stage(1)
        target, _, _ = cache.publish(self.root, first, self.verify, reserve=0)
        before = cache.snapshot(target)
        second, _ = self.stage(2)
        with patch.object(cache, 'write_event', side_effect=OSError('event disk full')):
            with self.assertRaises(OSError):cache.publish(self.root, second, self.verify, reserve=0)
        self.assertTrue(second.exists())
        self.assertEqual(cache.snapshot(target), before)

    def test_unknown_marker_links_shared_files_and_extra_reports_fail(self):
        for case in ('schema', 'link', 'hardlink', 'fifo', 'report'):
            stage, manifest = self.stage(1, notice=False)
            if case == 'schema': manifest['content_identity']['schema'] = 'unknown'
            elif case == 'link': (stage / 'redirect').symlink_to(self.root)
            elif case == 'hardlink': os.link(stage / 'pen_browser', stage / 'alias')
            elif case == 'fifo': os.mkfifo(stage / 'fifo')
            else:(stage / 'elf-verification.json').write_text('{}')
            with self.subTest(case=case), self.assertRaises(ValueError):cache.verify_identity(stage, manifest)
            shutil.rmtree(stage)

    def test_wrong_stage_binding_cannot_retire_a_canonical_directory(self):
        stage, manifest = self.stage(1)
        target, _, _ = cache.publish(self.root, stage, self.verify, reserve=0)
        before = cache.snapshot(target)
        with self.assertRaises(ValueError):cache.publish(self.root, target, self.verify, reserve=0)
        self.assertEqual(cache.snapshot(target), before)

    def test_atomic_publication_never_replaces_even_an_empty_target(self):
        source, target = self.root / 'source', self.root / 'target'
        source.mkdir();target.mkdir()
        with self.assertRaises(FileExistsError):cache.rename_new(source, target)
        self.assertTrue(source.is_dir())
        self.assertTrue(target.is_dir())

    def test_even_equivalent_metadata_changes_break_the_original_seal(self):
        first, _ = self.stage(1)
        target, _, _ = cache.publish(self.root, first, self.verify, reserve=0)
        path = target / 'runtime-manifest.json'
        # Whitespace is content-equivalent, but not the original sealed bytes.
        path.write_bytes(path.read_bytes() + b'\n')
        second, _ = self.stage(2)
        with self.assertRaises(FileNotFoundError):cache.publish(self.root, second, self.verify, reserve=0)
        self.assertTrue(second.is_dir())
        self.assertTrue(path.read_bytes().endswith(b'\n'))

    def test_missing_or_linked_seal_is_not_implicitly_recreated_for_a_cache_hit(self):
        for linked in (False, True):
            stage, _ = self.stage(1)
            target, _, _ = cache.publish(self.root, stage, self.verify, reserve=0)
            seal = self.root / 'runtime-seals' / (cache.digest(target / 'runtime-manifest.json') + '.json')
            seal.unlink()
            if linked:seal.symlink_to(self.elf)
            second, _ = self.stage(2)
            with self.assertRaises((FileNotFoundError, ValueError)):
                cache.publish(self.root, second, self.verify, reserve=0)
            self.assertTrue(second.exists())
            shutil.rmtree(second);shutil.rmtree(target)
            if linked:seal.unlink()

    def cross_stage(self, number=1):
        if not Path('/dev/shm').is_dir():self.skipTest('A second scratch filesystem is unavailable')
        temporary = tempfile.TemporaryDirectory(prefix='pen-cache-copy-', dir='/dev/shm')
        self.addCleanup(temporary.cleanup)
        parent = Path(temporary.name)
        if parent.stat().st_dev == self.root.stat().st_dev:self.skipTest('A distinct scratch filesystem is unavailable')
        return self.stage(number, parent=parent)

    def test_real_cross_filesystem_copy_has_independent_files(self):
        stage, _ = self.cross_stage()
        original = (stage / 'pen_browser').stat()
        target, _, reused = cache.publish(self.root, stage, self.verify, reserve=0)
        self.assertFalse(reused)
        self.assertFalse(stage.exists())
        current = (target / 'pen_browser').stat()
        self.assertNotEqual((original.st_dev, original.st_ino), (current.st_dev, current.st_ino))
        self.assertEqual(current.st_nlink, 1)

    def test_low_space_refuses_copy_without_deleting_staging(self):
        stage, _ = self.cross_stage()
        with patch.object(cache.shutil, 'disk_usage', return_value=shutil._ntuple_diskusage(1, 1, 0)):
            with self.assertRaisesRegex(ValueError, 'reserve'):
                cache.publish(self.root, stage, self.verify, reserve=1)
        self.assertTrue(stage.exists())
        self.assertFalse((self.root / 'runtimes').exists())

    def test_partial_publication_copy_failure_preserves_source(self):
        stage, _ = self.cross_stage()
        def fail(source, target):
            target.mkdir();(target / 'partial').write_bytes(b'partial')
            raise OSError('injected copy failure')
        with patch.object(cache.shutil, 'copytree', side_effect=fail):
            with self.assertRaises(OSError):cache.publish(self.root, stage, self.verify, reserve=0)
        self.assertTrue(stage.exists())
        self.assertEqual(list((self.root / 'runtimes').iterdir()), [])

    def test_failed_first_event_can_recover_a_sealed_published_runtime(self):
        first, _ = self.cross_stage()
        with patch.object(cache, 'write_event', side_effect=OSError('injected event failure')):
            with self.assertRaises(OSError):cache.publish(self.root, first, self.verify, reserve=0)
        targets = list((self.root / 'runtimes').iterdir())
        self.assertEqual(len(targets), 1)
        before = cache.snapshot(targets[0])
        second, _ = self.stage(2)
        target, event, reused = cache.publish(self.root, second, self.verify, reserve=0)
        self.assertTrue(reused)
        self.assertTrue(event.is_file())
        self.assertEqual(cache.snapshot(target), before)

    def test_linked_root_is_rejected_before_traversal(self):
        stage, _ = self.stage(1)
        redirect = self.root / 'redirect'
        redirect.symlink_to(stage, target_is_directory=True)
        with patch.object(Path, 'rglob', side_effect=AssertionError('must not traverse')):
            with self.assertRaises(ValueError):cache.snapshot(redirect)

    def test_relative_assembly_scratch_fails_before_build_access(self):
        absent = self.root / 'not-a-build-root'
        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'assemble_runtime.py'),
            '--private', '--staging-root', 'relative'], capture_output=True, text=True,
            env={**os.environ, 'CHROMIUM_PEN_ROOT': str(absent)})
        self.assertEqual(result.returncode, 2)
        self.assertIn('staging root must be absolute', result.stderr)
        self.assertFalse(absent.exists())


if __name__ == '__main__':
    unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise directory admission with the real archive checker, not an engine."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
sys.path.insert(0, str(PROJECT / 'scripts'))
from engine_notice_bundle import inspect_bundle, NOTICE_DIRECTORY, verify_runtime_notices
from runtime_policy import verify_distribution
from test_public_archive_policy import runtime_fixture


class BundleTests(unittest.TestCase):
    def fixture(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        payload, manifest = runtime_fixture()
        manifest.update(distribution_variant='gpu-private', runtime_features={
            'packaged_mali': True, 'experimental_mpp_plugin': True}, gpu_kernel_policy='existing-device-only')
        manifest.pop('mali_redistribution')
        (root / 'runtime-capabilities').write_text('gpu-private\n')
        bundle = root / NOTICE_DIRECTORY
        prefix = NOTICE_DIRECTORY.as_posix() + '/'
        for name, data in payload.items():
            if name.startswith(prefix):
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        pak = root / 'pen_browser.pak'; pak.write_bytes(b'not-a-GRIT-pack fixture')
        path = bundle / 'notice-manifest.json'
        record = json.loads(path.read_text())
        record['metadata_profile'] = dict(kind='pen-engine-license-profile-v1',
            source_revision=manifest['source']['revision'], profile_sha256='c' * 64)
        record['resource_scope'] = dict(kind='pen-shipped-resource-scope-v1', complete=True,
            shipping_paks={'pen_browser.pak': hashlib.sha256(pak.read_bytes()).hexdigest()})
        path.write_text(json.dumps(record))
        resources = {'pen_browser.pak': pak}
        return root, bundle, manifest, resources

    def test_admitted_bundle_is_bound_to_runtime_and_real_distribution_gate(self):
        root, bundle, manifest, resources = self.fixture()
        summary = inspect_bundle(bundle, manifest, resources)
        self.assertEqual(summary['components'], 2)
        manifest['engine_notices'] = summary
        self.assertEqual(verify_runtime_notices(root, manifest), summary)
        self.assertEqual(verify_distribution(root, manifest), 'gpu-private')

    def test_legacy_absence_and_unbound_or_falsely_missing_bundle(self):
        root, bundle, manifest, resources = self.fixture()
        with self.assertRaisesRegex(ValueError, 'Unbound'): verify_runtime_notices(root, manifest)
        claimed = inspect_bundle(bundle, manifest, resources)
        held = root / 'held-notices'; bundle.rename(held)
        self.assertIsNone(verify_runtime_notices(root, manifest))
        with self.assertRaisesRegex(ValueError, 'missing'):
            verify_runtime_notices(root, dict(manifest, engine_notices=claimed))

    def test_changed_notice_missing_file_or_added_file_fails(self):
        for change in ('changed', 'missing', 'extra', 'claim'):
            root, bundle, manifest, resources = self.fixture()
            manifest['engine_notices'] = inspect_bundle(bundle, manifest, resources)
            notice = bundle / 'original-notices/LICENSE'
            if change == 'changed': notice.write_bytes(b'changed notice')
            elif change == 'missing': notice.unlink()
            elif change == 'extra': (bundle / 'unlisted').write_bytes(b'not a notice')
            else: manifest['engine_notices'] = dict(manifest['engine_notices'], components=999)
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_distribution(root, manifest)

    def test_source_engine_or_resource_changes_require_new_bundle(self):
        for change in ('source', 'engine', 'pak', 'extra-pak'):
            root, bundle, manifest, resources = self.fixture()
            manifest['engine_notices'] = inspect_bundle(bundle, manifest, resources)
            if change == 'source': manifest['source'] = dict(revision='b' * 40)
            elif change == 'engine':
                manifest['engine_build'] = copy.deepcopy(manifest['engine_build'])
                manifest['engine_build']['outputs']['pen_browser'] = 'd' * 64
            elif change == 'pak': resources['pen_browser.pak'].write_bytes(b'changed resources')
            else: (root / 'extra.pak').write_bytes(b'unreviewed pack')
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_runtime_notices(root, manifest)

    def test_links_and_special_inputs_are_never_copied(self):
        for change in ('bundle', 'notice', 'directory', 'resource', 'fifo'):
            root, bundle, manifest, resources = self.fixture()
            if change == 'bundle':
                held = root / 'held'; bundle.rename(held); bundle.symlink_to(held, target_is_directory=True)
            elif change == 'notice':
                path = bundle / 'original-notices/LICENSE'
                held = root / 'held'; path.rename(held); path.symlink_to(held)
            elif change == 'directory':
                (bundle / 'linked').symlink_to(root, target_is_directory=True)
            elif change == 'fifo': os.mkfifo(bundle / 'fifo')
            else:
                path = resources['pen_browser.pak']; held = root / 'held'; path.rename(held); path.symlink_to(held)
            with self.subTest(change=change), self.assertRaises(ValueError):
                inspect_bundle(bundle, manifest, resources)

    def test_runtime_notice_ancestor_cannot_redirect_the_bound_directory(self):
        root, bundle, manifest, resources = self.fixture()
        manifest['engine_notices'] = inspect_bundle(bundle, manifest, resources)
        (root / 'share').rename(root / 'held-share')
        (root / 'share').symlink_to(root / 'held-share', target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'ancestor'): verify_runtime_notices(root, manifest)


if __name__ == '__main__': unittest.main()

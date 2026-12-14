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
"""Use the real receipt and loader policy with small disposable candidates."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_paths import isolated_path, verify_loader_path, verify_provenance
from media_inputs import (KIND, PROJECT, RECEIPT, SOURCE_SHA256, digest, files_for,
                          source_hashes, verify_runtime_media, verify_stage)


RETIRED = '/srv/' + 'wpe-build'


class MediaStageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.stage = Path(temporary.name) / 'new-media'
        files = {}
        for name in files_for(False):
            target = self.stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(name.encode())
            files[name] = digest(target)
        self.receipt = dict(kind=KIND, inputs=dict(archive_sha256=SOURCE_SHA256,
            sources=source_hashes(PROJECT), legacy=False, revisions={}), files=files)
        self.write(self.receipt)

    def write(self, receipt):
        (self.stage / RECEIPT).write_text(json.dumps(receipt))

    def test_verified_stage_can_only_supply_exact_receipt_bytes(self):
        self.assertEqual(verify_stage(self.stage, legacy=False), self.receipt)
        manifest = dict(distribution_variant='gpu-private', mpp_backend='direct', media_inputs=self.receipt,
                        files=[dict(path=name, sha256=value) for name, value in self.receipt['files'].items()])
        verify_runtime_media(manifest)
        manifest['files'][0]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'not bound'):
            verify_runtime_media(manifest)
        (self.stage / files_for(False)[0]).write_text('changed')
        with self.assertRaisesRegex(ValueError, 'differs'):
            verify_stage(self.stage, legacy=False)

    def test_old_receipt_wrong_profile_stale_source_and_link_cannot_be_reused(self):
        for changed, legacy in (({'sysroot': RETIRED + '/sdk'}, False), (self.receipt, True)):
            self.write(changed)
            with self.assertRaises(ValueError):
                verify_stage(self.stage, legacy=legacy)
        changed = copy.deepcopy(self.receipt)
        changed['inputs']['sources']['prepare_media.py'] = '0' * 64
        self.write(changed)
        with self.assertRaisesRegex(ValueError, 'Stale'):
            verify_stage(self.stage, legacy=False)
        self.write(self.receipt)
        target = self.stage / files_for(False)[0]
        other = self.stage / files_for(False)[1]
        target.unlink()
        target.symlink_to(other)
        with self.assertRaisesRegex(ValueError, 'Linked'):
            verify_stage(self.stage, legacy=False)

    def test_loader_policy_checks_actual_tag_values(self):
        verify_loader_path('lib.so', 'DT_RUNPATH', '$ORIGIN:$ORIGIN/lib')
        verify_loader_path('lib.so', 'DT_NEEDED', 'libc.so.6')
        verify_loader_path('pen_browser', 'PT_INTERP', '/lib/ld-linux-aarch64.so.1')
        for name, tag, value in (
            ('lib.so', 'DT_RUNPATH', RETIRED + '/lib'),
            ('lib.so', 'DT_RPATH', '/srv/Pb-build/tmp/lib'),
            ('fake-weston', 'DT_RUNPATH', '/usr/lib/aarch64-linux-gnu/weston'),
            ('weston', 'DT_RUNPATH', '/usr/lib/aarch64-linux-gnu/weston'),
            ('lib.so', 'DT_RUNPATH', '$ORIGIN:'),
            ('lib.so', 'DT_RUNPATH', '$ORIGIN/..'),
            ('lib.so', 'DT_NEEDED', '/usr/lib/libc.so.6'),
            ('pen_browser', 'PT_INTERP', '/tmp/ld-linux-aarch64.so.1'),
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify_loader_path(name, tag, value)

    def test_nonexistent_old_roots_aliases_and_nested_provenance_are_blocked(self):
        alias = self.stage.parent / 'linked-sdk'
        alias.symlink_to(RETIRED + '/sdk')
        with self.assertRaisesRegex(ValueError, 'resolves'):
            isolated_path(alias / 'not-created')
        with self.assertRaisesRegex(ValueError, 'provenance'):
            verify_provenance({'media': {'tools': ['clang --sysroot=' + RETIRED + '/sdk']}})


if __name__ == '__main__':
    unittest.main()

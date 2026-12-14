# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise real text-export checks; no mocked kernel build is called accepted."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import export_g17_source_companion as export

COMPANION = None
if __name__ == '__main__':
    options = argparse.ArgumentParser(add_help=False)
    options.add_argument('--companion', type=Path)
    parsed, remaining = options.parse_known_args()
    COMPANION = parsed.companion
    sys.argv = [sys.argv[0], *remaining]


class CompanionTests(unittest.TestCase):
    def test_public_identity_requires_both_exact_objects_and_signature_status(self):
        data = dict(sha=export.policy.REVISION, tree={'sha': export.TREE},
                    html_url=export.REPOSITORY + '/commit/' + export.policy.REVISION,
                    verification={'verified': False})
        self.assertFalse(export.public_identity(data)['signature_verified'])
        for change in ({'sha': '0'*40}, {'tree': {'sha': '0'*40}},
                       {'html_url': 'https://example.test/other'}, {'verification': {}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                export.public_identity(dict(data, **change))

    def test_binary_credentials_and_private_keys_are_not_source_exports(self):
        export.check_text(b'/* SPDX-License-Identifier: GPL-2.0-only */\n')
        for data in (b'\x7fELFfake', b'MZfake', b'text\0binary',
                     b'gho_' + b'A'*40, b'github_pat_' + b'A'*40,
                     b'-----BEGIN ' + b'PRIVATE KEY-----',
                     b'-----BEGIN OPENSSH ' + b'PRIVATE KEY-----', b'\xff', b'x'*(2*1024**2+1)):
            with self.subTest(data=data[:50]), self.assertRaises((ValueError, UnicodeError)):
                export.check_text(data)

    def test_inventory_reads_actual_hashes_modes_and_refuses_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root/'script.py'; script.write_text('print("source")\n'); script.chmod(0o755)
            before = export.payload_files(root)
            self.assertTrue(before['script.py']['executable'])
            (root/'.git').mkdir(); (root/'.git'/'ignored').write_bytes(b'\0git metadata')
            self.assertEqual(export.payload_files(root), before)
            script.write_text('print("changed")\n')
            self.assertNotEqual(export.payload_files(root), before)
            (root/'alias').symlink_to(script)
            with self.assertRaisesRegex(ValueError, 'Link/special'):
                export.payload_files(root)

    def test_existing_notice_is_retained_and_new_header_has_exact_grant(self):
        path = 'drivers/opp/core.c'
        prefix = b'// SPDX-License-Identifier: GPL-2.0-only\n' + b'/* notice */\n'*8
        row = export.reviewed_notice(path, prefix + b'old', prefix + b'new')
        self.assertEqual(row['redistribution_basis'], 'GPL-2.0-only')
        self.assertFalse(row['new_file'])
        with self.assertRaisesRegex(ValueError, 'notice changed'):
            export.reviewed_notice(path, prefix, prefix.replace(b'notice', b'removed'))
        new = export.reviewed_notice('include/linux/pm_opp_safe.h', None,
                                    b'/* SPDX-License-Identifier: GPL-2.0-only */\ncode')
        self.assertTrue(new['new_file'])
        with self.assertRaisesRegex(ValueError, 'new source notice'):
            export.reviewed_notice('include/linux/pm_opp_safe.h', None, b'no grant\n')

    def test_ambiguous_devfreq_does_not_gain_a_new_exception(self):
        path = 'drivers/gpu/arm/bifrost/backend/gpu/mali_kbase_devfreq.c'
        prefix = (b'// SPDX-License-Identifier: GPL-2.0 WITH Linux-syscall-note\n'
                  b'// SPDX-License-Identifier: GPL-2.0\n' + b'/* retained */\n'*21)
        row = export.reviewed_notice(path, prefix, prefix + b'new code')
        self.assertEqual(len(row['spdx_lines']), 2)
        self.assertEqual(row['redistribution_basis'], 'GPL-2.0; no exception asserted')

    def test_missing_payload_cannot_become_binary_release_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'SOURCE-MANIFEST.json').write_text(json.dumps({'kernel_binary_release_accepted': True}))
            with self.assertRaisesRegex(ValueError, 'missing'):
                export.verify(root)


@unittest.skipUnless(COMPANION, 'Actual generated source companion is an explicit input')
class GeneratedCompanionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'companion'
        shutil.copytree(COMPANION, self.root, ignore=shutil.ignore_patterns('.git', '__pycache__'))

    def test_actual_standalone_payload_verifies_without_the_browser_checkout(self):
        result = subprocess.run([sys.executable, '-B',
            str(self.root / 'chromium/scripts/export_g17_source_companion.py'),
            'verify', '--directory', str(self.root)], cwd=self.root,
            text=True, capture_output=True, check=True, timeout=30)
        self.assertTrue(json.loads(result.stdout)['verified'])
        self.assertFalse(json.loads(result.stdout)['binary_release_accepted'])

    def test_actual_file_mutation_is_rejected(self):
        victim = self.root / 'config/original.config'
        victim.write_bytes(victim.read_bytes() + b'\n# changed\n')
        with self.assertRaisesRegex(ValueError, 'payload hash/mode mismatch'):
            export.verify(self.root)

    def test_source_only_scope_cannot_promote_a_kernel_binary(self):
        path = self.root / 'SOURCE-MANIFEST.json'
        data = json.loads(path.read_text())
        data['kernel_binary_release_accepted'] = True
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'not binary approval'):
            export.verify(self.root)


if __name__ == '__main__':
    unittest.main()

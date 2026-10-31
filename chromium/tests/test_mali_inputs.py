import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mali_inputs import collect_mali_inputs, verify_mali_inputs, PROJECT
from runtime_policy import verify_distribution


class CpuLicenseInputsTests(unittest.TestCase):
    def test_cpu_cannot_claim_packaged_driver_authorization(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            verify_mali_inputs(root, None, False)
            for forged in ({}, {'grant': 'conditional-redistribution'}, True):
                with self.subTest(forged=forged), self.assertRaises(ValueError):
                    verify_mali_inputs(root, forged, False)

    def test_new_manifest_cannot_drop_its_bound_review(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = {'helper_inputs': {'chromium/mali_inputs.py': 'source-bound'}}
            with self.assertRaisesRegex(AssertionError, 'Missing bound Mali'):
                verify_distribution(Path(directory), manifest)


@unittest.skipUnless((PROJECT / 'assets/wpe-runtime/gpu/mali/lib/libmali.so.1').exists(),
                     'Licensed optional Mali fixture is not staged')
class MaliLicenseInputsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        original = PROJECT / 'assets/wpe-runtime'
        libraries = self.root / 'gpu/mali/lib'
        libraries.mkdir(parents=True)
        for path in (original / 'gpu/mali/lib').iterdir():
            (libraries / path.name).symlink_to(path)
        shutil.copytree(original / 'share/licenses/mali', self.root / 'share/licenses/mali')

    def test_production_distribution_verifier_recomputes_report(self):
        record = collect_mali_inputs(self.root)
        manifest = {'mali_redistribution': record,
                    'helper_inputs': {'chromium/mali_inputs.py': 'source-bound'}}
        self.assertEqual(verify_distribution(self.root, manifest), 'gpu-private')
        self.assertFalse(record['kernel_modules_covered'])
        self.assertFalse(record['whole_runtime_release_accepted'])
        for key, value in (('grant', 'unconditional'), ('kernel_modules_covered', True),
                           ('whole_runtime_release_accepted', True), ('source', {}),
                           ('files', {})):
            changed = copy.deepcopy(record)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_distribution(self.root, {'mali_redistribution': changed})

    def test_changed_binary_notices_and_provenance_fail_actual_reverification(self):
        record = collect_mali_inputs(self.root)
        for name in ('gpu/mali/lib/libmali.so.1',
                     'share/licenses/mali/END_USER_LICENCE_AGREEMENT.txt',
                     'share/licenses/mali/upstream-copyright',
                     'share/licenses/mali/source.json',
                     'share/licenses/mali/WRAPPERS-LICENSE.txt'):
            path = self.root / name
            link = path.readlink() if path.is_symlink() else None
            saved = None if link else path.read_bytes()
            try:
                path.unlink()
                path.write_text('changed input')
                with self.subTest(name=name), self.assertRaises(subprocess.CalledProcessError):
                    verify_mali_inputs(self.root, record, True)
            finally:
                path.unlink()
                if link:
                    path.symlink_to(link)
                else:
                    path.write_bytes(saved)
        verify_mali_inputs(self.root, record, True)

    def test_cli_rejects_unknown_mode_and_emits_portable_json(self):
        script = PROJECT / 'scripts/verify_mali_runtime.mjs'
        command = ['node', str(script), str(self.root)]
        result = subprocess.run(command + ['--json'], text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), collect_mali_inputs(self.root))
        self.assertNotIn(str(self.root), result.stdout)
        invalid = subprocess.run(command + ['--release-approved'], capture_output=True)
        self.assertNotEqual(invalid.returncode, 0)


if __name__ == '__main__':
    unittest.main()

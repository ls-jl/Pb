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
"""Exercise the dev default through real helper, manifest and cache entry points."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import mali_inputs
from gpu_helper_fixture import AVAILABLE,create_helper_fixture

PROJECT=Path(__file__).resolve().parents[2]


class DefaultPinTests(unittest.TestCase):
    def test_dev_default_is_g29_and_retired_g13_keeps_its_original_attribution(self):
        root=PROJECT/'licenses/mali'
        pin=json.loads((root/'source.json').read_bytes())
        self.assertEqual(pin['profile'],mali_inputs.PROFILE)
        self.assertEqual(pin['path'],'lib/aarch64-linux-gnu/libmali-bifrost-g52-g29p1-gles.so')
        self.assertEqual(pin['sha256'],'02d42b4a49007d8b99865653105783034df9adbd502ccef035038a0c3756c027')
        for name,sha in pin['notices'].items():
            self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),sha)
        self.assertEqual((root/'upstream-copyright').read_bytes(),
            (root/'candidates/g29p1-gles/upstream-copyright').read_bytes())
        old=json.loads((root/'retired/g13p0/source.json').read_bytes())
        self.assertIn('g13p0',old['path'])
        self.assertEqual(hashlib.sha256((root/'retired/g13p0/upstream-copyright').read_bytes()).hexdigest(),
            old['notices']['upstream-copyright'])
        header=(PROJECT/'chromium/runtime/pen-mali-profile.h').read_text()
        self.assertIn('"'+mali_inputs.PROFILE+'\\n"',header)


@unittest.skipUnless(AVAILABLE,'Needs Clang/LLD18 and the independent ARM64 SDK')
class DevelopmentStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='pen-g29-development-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root=Path(cls.temporary.name)
        cls.stage,cls.project,_=create_helper_fixture(cls.root)

    def manifest(self):
        with patch.object(mali_inputs,'PROJECT',self.project):
            report=mali_inputs.collect_mali_inputs(self.stage)
        return dict(distribution_variant='gpu-private',mali_driver_profile=mali_inputs.PROFILE,
            mali_redistribution=report,gpu_stage_inputs=report,
            launcher_inputs=dict(mali_driver_profile=mali_inputs.PROFILE,gpu_stage_inputs=report),
            files=[dict(path=name,sha256=sha,bytes=(self.stage/name).stat().st_size)
                for name,sha in report['files'].items()])

    def test_current_package_binds_g29_profile_payload_and_real_compiler_dependencies(self):
        manifest=self.manifest()
        record=mali_inputs.verify_current_helper_manifest(manifest,project=self.project)
        self.assertEqual(record,manifest['gpu_stage_inputs']['helper_build'])
        self.assertFalse(manifest['mali_redistribution']['whole_runtime_release_accepted'])
        for mutate in (
            lambda m:m.update(mali_driver_profile='g13p0'),
            lambda m:m['launcher_inputs'].pop('mali_driver_profile'),
            lambda m:m['mali_redistribution']['source'].update(sha256='0'*64),
            lambda m:m.update(files=[r for r in m['files']if r['path']!=mali_inputs.PROFILE_MARKER])):
            bad=copy.deepcopy(manifest);mutate(bad)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):
                mali_inputs.verify_current_helper_manifest(bad,project=self.project)

    def test_real_verifier_rejects_a_g13_or_missing_development_marker(self):
        path=self.stage/mali_inputs.PROFILE_MARKER;raw=path.read_bytes()
        try:
            for value in ('g13p0\n','unknown\n',None):
                if path.exists():path.unlink()
                if value is not None:path.write_text(value)
                with self.subTest(value=value),patch.object(mali_inputs,'PROJECT',self.project), \
                        self.assertRaises(subprocess.CalledProcessError):
                    mali_inputs.collect_mali_inputs(self.stage)
        finally:path.write_bytes(raw)

    def test_fetch_uses_content_addressed_g29_cache_without_replacing_old_cache(self):
        with tempfile.TemporaryDirectory(prefix='pen-mali-download-')as directory:
            cache=Path(directory);legacy=cache/'libmali.so.1';legacy.write_bytes(b'old cache retained')
            pin=json.loads((self.project/'licenses/mali/source.json').read_bytes())
            target=cache/pin['sha256']/'libmali.so.1';target.parent.mkdir()
            target.write_bytes((self.stage/'gpu/mali/lib/libmali.so.1').read_bytes())
            command=['node',str(self.project/'scripts/fetch_mali_driver.mjs'),str(cache)]
            done=subprocess.run(command,capture_output=True,text=True,check=True,timeout=10)
            self.assertEqual(done.stdout.strip(),str(target))
            self.assertEqual(legacy.read_bytes(),b'old cache retained')
            target.write_bytes(b'corrupt g29 cache')
            done=subprocess.run(command,capture_output=True,text=True,timeout=10)
            self.assertNotEqual(done.returncode,0)
            self.assertIn('checksum mismatch',done.stderr)
            self.assertEqual(legacy.read_bytes(),b'old cache retained')


if __name__=='__main__':unittest.main()

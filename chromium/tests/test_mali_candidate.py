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
"""Vendor identity rejects before compiler/device work; no blobs in fixtures."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

PROJECT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('mali_candidate',PROJECT/'chromium/scripts/build_mali_candidate.py')
candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)

class CandidateTests(unittest.TestCase):
    def test_bytes_git_identity_notice_and_no_normal_promotion(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);licenses=root/'licenses/mali';(licenses/'candidates/g29p1-gles').mkdir(parents=True)
            raw=b'host-only-not-a-driver';driver=root/'driver';driver.write_bytes(raw)
            notice=licenses/'notice';notice.write_bytes(b'unchanged notice\r\n')
            pin=dict(profile='g29p1-gles-experimental',hardware_accepted=False,normal_package_allowed=False,
                bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob_sha1=hashlib.sha1(
                    b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),
                notices={'notice':hashlib.sha256(notice.read_bytes()).hexdigest()})
            path=root/candidate.PIN;path.write_text(json.dumps(pin))
            self.assertEqual(candidate.vendor(driver,root)['pin'],pin)
            for key,value in [('normal_package_allowed',True),('hardware_accepted',True),
                              ('sha256','0'*64),('git_blob_sha1','0'*40)]:
                path.write_text(json.dumps(dict(pin,**{key:value})))
                with self.subTest(key=key),self.assertRaises(AssertionError):candidate.vendor(driver,root)
            path.write_text(json.dumps(pin));notice.write_bytes(b'changed notice\n')
            with self.assertRaisesRegex(AssertionError,'notice'):candidate.vendor(driver,root)

    def test_bad_driver_cannot_create_a_stage_or_start_compilers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);driver=root/'bad';driver.write_bytes(b'invalid');output=root/'stage'
            with patch.object(candidate.subprocess,'run') as run:
                with self.assertRaises(AssertionError):candidate.build(driver,output,'clang-18','ld.lld-18')
                run.assert_not_called()
            self.assertFalse(output.exists())

if __name__=='__main__':unittest.main()

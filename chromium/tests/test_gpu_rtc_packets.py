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
"""AUD parsing for the finite independent H264 sender, not a production parser."""
import unittest
from generate_gpu_rtc_packets import access_units


class AccessUnitTests(unittest.TestCase):
    def test_mixed_start_codes_headers_and_multiple_slices(self):
        headers=b'\0\0\0\1\x67sps\0\0\1\x68pps'
        first=b'\0\0\1\x09aud\0\0\0\1\x65idr\0\0\1\x65slice'
        second=b'\0\0\0\1\x09aud\0\0\1\x41delta'
        self.assertEqual(access_units(headers+first+second),[(headers+first,True),(second,False)])

    def test_missing_boundaries_or_coded_picture_fail(self):
        for payload in (b'',b'prefix\0\0\1\x09aud',b'\0\0\1',b'\0\0\1\x65idr',
                b'\0\0\1\x09aud',b'\0\0\1\x09aud\0\0\1\x09aud\0\0\1\x65idr',
                b'\0\0\1\x09aud\0\0\1\x00invalid'):
            with self.subTest(payload=payload),self.assertRaises(AssertionError):access_units(payload)


if __name__=='__main__':unittest.main()

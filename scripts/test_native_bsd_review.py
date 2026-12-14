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
import collections
import json
import unittest
import license_headers as h


class NativeReview(unittest.TestCase):
    def test_exact_review(self):
        root=h.ROOT
        review=json.loads((root/'docs/licensing/native-bsd-review.json').read_bytes())
        survey=json.loads((root/'docs/licensing/chromium-attribution.json').read_bytes())
        self.assertEqual(review['baseline'],'646dd8460cd7d3fa0bf09d1fd8d20978fd74755f')
        self.assertEqual(collections.Counter(row['basis'] for row in review['files'].values()),
                         dict(feed=7,download=4,canvas=2,endpoint=2,catalog=2,startup=2))
        for path,row in review['files'].items():
            historical=survey['files'][path]
            self.assertEqual(historical['header'],'H3')
            self.assertEqual(historical['group'],'chromium-bsd-review')
            self.assertFalse(historical['snapshot'])
            self.assertIsNone(historical['longest_match'])
            self.assertEqual(historical['introduced'],row['introduced'])
            self.assertEqual(historical['sha256'],row['before'])
            self.assertTrue((root/review['evidence'][row['basis']]).is_file())
            original=(survey['headers']['H3']+'\n').encode()
            actual=(root/path).read_bytes()
            current=h.header(path).encode()
            self.assertTrue(actual.startswith(current))
            old=original+actual[len(current):]
            self.assertEqual(h.sha(old),historical['sha256'],path)
            self.assertEqual(h.native_header_change(path,old)[0],actual)
            self.assertEqual(h.native_header_change(path,actual)[0],actual)
            with self.assertRaises(ValueError):
                h.native_header_change(path,actual+b'// new code\n')

    def test_other_bsd_files_unchanged(self):
        survey=json.loads((h.ROOT/'docs/licensing/chromium-attribution.json').read_bytes())
        import capsule_origin
        retained=set(survey['files'])-set(h.native_review())-capsule_origin.PATHS
        self.assertEqual(len(retained),200)
        for path in retained:
            self.assertEqual(h.sha((h.ROOT/path).read_bytes()),survey['files'][path]['sha256'],path)


if __name__=='__main__':unittest.main()

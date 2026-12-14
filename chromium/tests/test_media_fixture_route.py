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
"""Actual diagnostic routing; no browser or hardware acceptance."""
import unittest
from miniapp_rotation_trial import loopback_media_files,validate_hevc_media_package


class MediaFixtureRoute(unittest.TestCase):
    def test_actual_hevc_preflight_requires_the_requested_renderer_package(self):
        for accelerated in (False,True):
            receipt=dict(mpp_backend='direct',mpp_hevc=True,mpp_cpu_output=True,mpp_cpu_cacheable=True,
                distribution_variant='gpu-private' if accelerated else 'cpu-clean',
                test_url='http://127.0.0.1:49153/rotation-seat.html'+('?gpu=1' if accelerated else ''))
            validate_hevc_media_package(receipt,accelerated)
            changes=[{'mpp_backend':'legacy'},{'mpp_hevc':False},
                           {'distribution_variant':'cpu-clean' if accelerated else 'gpu-private'},
                           {'test_url':receipt['test_url']+('&extra=1' if accelerated else '?extra=1')}]
            if not accelerated:changes.extend(({'mpp_cpu_output':False},{'mpp_cpu_cacheable':False}))
            else:validate_hevc_media_package({**receipt,'mpp_cpu_output':False,'mpp_cpu_cacheable':False},True)
            for change in changes:
                with self.subTest(accelerated=accelerated,change=change),self.assertRaises(AssertionError):
                    validate_hevc_media_package({**receipt,**change},accelerated)
    def test_media_and_adaptive_representations_use_exact_owned_bundles(self):
        url='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
        self.assertEqual(loopback_media_files(url,media=True),
            ('rotation-seat.html','rotation-webgl.js','media-seat.html','test-720p30.mp4'))
        self.assertEqual(loopback_media_files(url,hevc=True),
            ('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4'))
        self.assertIsNone(loopback_media_files(url))
        self.assertIsNone(loopback_media_files('http://192.0.2.1:49153/rotation-seat.html',media=True))

    def test_unknown_loopback_routes_are_not_misreported_as_working_host_servers(self):
        for url in ('http://127.0.0.1:49154/rotation-seat.html','http://localhost:49153/rotation-seat.html',
                    'https://127.0.0.1:49153/rotation-seat.html','http://[::1]:49153/rotation-seat.html'):
            with self.assertRaises(AssertionError):loopback_media_files(url,media=True)
        with self.assertRaises(AssertionError):
            loopback_media_files('http://127.0.0.1:49153/rotation-seat.html',media=True,remote=True)


if __name__=='__main__':unittest.main()

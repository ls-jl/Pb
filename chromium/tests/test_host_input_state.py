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
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from host_scene_checks import WIRE, decode_host_scene


class HostInputStateTests(unittest.TestCase):
    def test_device_receipt_decoder_rejects_foreign_or_malformed_wire(self):
        session = 'a' * 32
        payload = WIRE.pack(0x50485331, 1, 1000000, session.encode(), 1, 568, 1210, 1, 1,
                            194, 12, 180, 8, *([0] * 16))
        self.assertEqual(decode_host_scene(payload, session)['reserved'][0]['y'], 12)
        for value, owner in ((payload[:-1], session), (payload, 'b'*32), (bytes(152), session)):
            with self.assertRaises((AssertionError, UnicodeDecodeError)):
                decode_host_scene(value, owner)

    def test_production_scene_wire_geometry_and_private_reader(self):
        project = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'scene-test'
            subprocess.run(['c++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(project / 'jsapi/src/jsapi_browser'),
                str(project / 'jsapi/tests/browser-host-scene-test.cpp'), '-o', str(binary)],
                check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_observer_lifetime_and_freshness(self):
        project = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'observer-test'
            subprocess.run(['c++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-pthread',
                '-I' + str(project / 'jsapi/src/jsapi_browser'),
                str(project / 'jsapi/tests/browser-host-input-state-test.cpp'), '-o', str(binary)],
                check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))

    def test_scene_delivery_without_the_next_js_heartbeat(self):
        project = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'delivery-test'
            subprocess.run(['c++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-pthread',
                '-I' + str(project / 'jsapi/src/jsapi_browser'),
                str(project / 'jsapi/tests/browser-host-scene-delivery-test.cpp'), '-o', str(binary)],
                check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()

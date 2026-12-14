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
"""Exercise the real preflight without starting GPU, Weston or MiniApp."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'runtime/cooperative-output.sh'


class PreflightTests(unittest.TestCase):
    def run_preflight(self, changes=None):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'modules').mkdir()
            (Path(root) / 'modules/pen-backend.so').touch()
            env = dict(os.environ, ROOT=root, ENGINE='pen_browser',
                CHROMIUM_PLATFORM_BRINGUP='1', CHROMIUM_PAUSE_MINIAPP='0',
                CHROMIUM_PANEL_WIDTH='960', CHROMIUM_PANEL_HEIGHT='266',
                CHROMIUM_PANEL_ROTATION='270', CHROMIUM_SCANOUT_X='110',
                CHROMIUM_SCANOUT_Y='0', CHROMIUM_DRM_DEVICE='/dev/dri/card0')
            env.update(changes or {})
            return subprocess.run(['sh', '-c', '. "$1"; validate_cooperative_output || exit $?; '
                'printf "%s,%s,%s,%s,%s" "$CHROMIUM_SCANOUT_WIDTH" "$CHROMIUM_SCANOUT_HEIGHT" '
                '"$OUTPUT_TRANSFORM" "$CHROMIUM_CONTENT_X" "$CHROMIUM_CONTENT_Y"', 'preflight', str(SCRIPT)],
                env=env, capture_output=True, text=True)

    def test_four_rotations_have_no_stretch_or_surface_offset(self):
        for angle in (0, 90, 180, 270):
            result = self.run_preflight({'CHROMIUM_PANEL_ROTATION': str(angle)})
            self.assertEqual(result.returncode, 0, result.stderr)
            size = '266,960' if angle in (90, 270) else '960,266'
            inverse = (360 - angle) % 360
            transform = 'normal' if inverse == 0 else f'rotate-{inverse}'
            self.assertEqual(result.stdout, f'{size},{transform},0,0')

    def test_missing_or_unsafe_geometry_fails_closed(self):
        for changes in ({'CHROMIUM_PANEL_WIDTH': ''}, {'CHROMIUM_PANEL_HEIGHT': '0'},
                        {'CHROMIUM_PANEL_ROTATION': '45'}, {'CHROMIUM_SCANOUT_X': ''},
                        {'CHROMIUM_SCANOUT_Y': '-1'}, {'CHROMIUM_SCANOUT_X': '999999999999999999'},
                        {'CHROMIUM_DRM_DEVICE': '/dev/dri/card0/../renderD128'}):
            self.assertNotEqual(self.run_preflight(changes).returncode, 0)

    def test_no_pause_or_silent_platform_promotion(self):
        for changes in ({'CHROMIUM_PAUSE_MINIAPP': '1'}, {'ENGINE': 'content_shell'},
                        {'CHROMIUM_PLATFORM_BRINGUP': '0'}):
            self.assertNotEqual(self.run_preflight(changes).returncode, 0)


if __name__ == '__main__':
    unittest.main()

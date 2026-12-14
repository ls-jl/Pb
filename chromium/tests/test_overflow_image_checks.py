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
"""Host integration-image checks; use the pinned chromium/requirements.txt venv."""
import unittest
from PIL import Image
from native_overflow_checks import logical_menu
from miniapp_rotation_trial import scanout_point


class OverflowImageTests(unittest.TestCase):
    def test_real_pillow_readback_uses_the_same_four_direction_mapping(self):
        cases=((180,120,44,(72,56,168,118)),(120,180,80,(12,92,108,142)),
               (180,120,0,(72,12,168,118)),(120,180,0,(12,12,108,142)))
        for width,height,toolbar,bounds in cases:
            for angle in (0,90,180,270):
                with self.subTest(width=width,height=height,toolbar=toolbar,angle=angle):
                    logical=Image.new('RGB',(width,height))
                    logical.putdata([(x%256,y%256,(x*y)%256) for y in range(height) for x in range(width)])
                    scanout=Image.new('RGB',(height,width) if angle in (90,270) else (width,height))
                    for y in range(height):
                        for x in range(width):scanout.putpixel(scanout_point(x,y,width,height,angle),logical.getpixel((x,y)))
                    self.assertEqual(logical_menu(scanout,width,height,toolbar,angle).tobytes(),logical.crop(bounds).tobytes())

    def test_invalid_portrait_toolbar_remains_rejected(self):
        with self.assertRaises(AssertionError):logical_menu(Image.new('RGB',(66,120)),66,120,44,0)


if __name__=='__main__':unittest.main()

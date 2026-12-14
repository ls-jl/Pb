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
import unittest
from native_profile_geometry import ProfileGeometry
from native_settings_controls import SettingsControls


class NativeSettingsControlsTest(unittest.TestCase):
    def test_y07_uses_portrait_buttons_and_never_scrolls_fitting_settings(self):
        calls=[];g=ProfileGeometry(568,1210,180,(0,568,0,1210))
        controls=SettingsControls(calls.append,g)
        controls.choose('appearance',5,1)
        points=[g.button(4),g.menu(5),g.row(0,6),g.row(5,7),g.row(1,5)]
        self.assertEqual(calls,['tap '+' '.join(map(str,g.raw(*p))) for p in points])
        calls.clear();controls.row('web',4,toggle=True)
        self.assertEqual(calls,['tap '+' '.join(map(str,g.raw(535,368)))])

    def test_short_landscape_scrolls_only_to_hidden_rows(self):
        calls=[];g=ProfileGeometry();controls=SettingsControls(calls.append,g)
        controls.choose('appearance',6,2)
        self.assertEqual(len([c for c in calls if c.startswith('drag ')]),2)
        self.assertEqual(calls[-2],'tap '+' '.join(map(str,g.raw(*g.row(6,7,True)))))
        self.assertEqual(calls[-1],'tap '+' '.join(map(str,g.raw(*g.row(2,3)))))
        calls.clear();controls.open('language')
        self.assertEqual(calls[-3:-1],['drag '+' '.join(map(str,g.bottom_drag(6)))+' 12 350']*2)
        self.assertEqual(calls[-1],'tap '+' '.join(map(str,g.raw(*g.row(4,6,True)))))

    def test_unknown_panel_does_not_emit_an_unchecked_row_click(self):
        calls=[];controls=SettingsControls(calls.append)
        with self.assertRaises(KeyError):controls.row('unreviewed',0)
        self.assertEqual(calls,[])
        with self.assertRaises(KeyError):controls.open('unreviewed')
        with self.assertRaises(AssertionError):controls.row('appearance',7)
        with self.assertRaises(AssertionError):controls.choose('appearance',5,5)
        self.assertEqual(calls,[])


if __name__=='__main__':unittest.main()

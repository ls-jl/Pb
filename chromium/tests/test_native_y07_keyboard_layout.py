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
import hashlib
import unittest
from types import SimpleNamespace
from native_y07_keyboard_layout import keyboard_layout_matches, literal_q_candidate_matches, LITERAL_Q_REGION


class Pixels:
    size = (568, 1210)
    mode = 'RGB'

    def __init__(self, changes=None): self.changes = changes or {}
    def crop(self, box):
        # Exercise the production helper's region selection without requiring
        # Pillow for the host-only fixture. Real PNGs are checked on the device.
        selected = sorted((x, y, color) for (x, y), color in self.changes.items()
            if box[0] <= x < box[2] and box[1] <= y < box[3])
        return SimpleNamespace(tobytes=lambda: repr(selected).encode())


class LayoutTests(unittest.TestCase):
    def test_literal_candidate_is_separate_from_suggestions_and_key_layout(self):
        reference=Pixels({(27,696):'q'})
        digest=hashlib.sha256(reference.crop(LITERAL_Q_REGION).tobytes()).hexdigest()
        self.assertTrue(literal_q_candidate_matches(reference,digest))
        self.assertTrue(literal_q_candidate_matches(Pixels({(27,696):'q',(120,696):'quiet'}),digest))
        self.assertFalse(literal_q_candidate_matches(Pixels({(27,696):'quiet'}),digest))
        self.assertFalse(literal_q_candidate_matches(Pixels(),digest))
        wrong=Pixels();wrong.size=(1210,568)
        with self.assertRaises(AssertionError):literal_q_candidate_matches(wrong,digest)

    def test_display_edge_and_candidate_bar_are_not_layout_evidence(self):
        self.assertTrue(keyboard_layout_matches(Pixels(), Pixels()))
        self.assertTrue(keyboard_layout_matches(Pixels({(0,1200):'rounded-alpha',(20,690):'candidate'}),Pixels()))

    def test_every_actual_key_and_the_language_control_stay_exact(self):
        for point in ((27,778),(530,962),(280,1050),(67,1150)):
            self.assertFalse(keyboard_layout_matches(Pixels({point:'different-layout'}),Pixels()))

    def test_unverified_dimensions_or_mode_are_refused(self):
        for attribute, value in (('size',(1210,568)),('mode','RGBA')):
            image=Pixels();setattr(image,attribute,value)
            with self.assertRaises(AssertionError):keyboard_layout_matches(image,Pixels())


if __name__=='__main__': unittest.main()

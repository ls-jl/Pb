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
from native_library_checks import verify_return


class LibraryTests(unittest.TestCase):
    def test_async_rebuild_must_keep_actual_scrolled_parent(self):
        good='Pen panel return panel=12 requested=260 actual=260\nPen list panel=12 page=0 scroll=260 rows=9\n'
        self.assertEqual(verify_return(good,12)['after_async_rebuild'],260)
        for wrong in (good.replace('scroll=260','scroll=0'),good.replace('actual=260','actual=0'),
                      good.replace('requested=260','requested=0'),good.replace('panel=12','panel=13')):
            with self.assertRaises(AssertionError):verify_return(wrong,12)


if __name__=='__main__':unittest.main()

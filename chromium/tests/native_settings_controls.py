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
"""Physical settings navigation through the shared, measured Views geometry."""
from native_profile_geometry import ProfileGeometry
import math


class SettingsControls:
    rows={'settings':6,'appearance':7,'web':5,'startup':4,'language':2}

    def __init__(self,inject,geometry=None):
        self.inject=inject
        self.geometry=geometry or ProfileGeometry()

    def tap(self,x,y):
        self.inject('tap '+' '.join(map(str,self.geometry.raw(x,y))))

    def close(self):
        self.tap(*self.geometry.button(4))

    def scroll_bottom(self,count):
        drag=self.geometry.bottom_drag(count)
        if drag:
            travel=self.geometry.height-self.geometry.toolbar-82
            assert travel>0
            for _ in range(math.ceil(self.geometry.max_scroll(count)/travel)):
                self.inject('drag '+' '.join(map(str,drag))+' 12 350')

    def row(self,panel,index,toggle=False):
        count=self.rows[panel]
        assert 0<=index<count
        bottom=self.geometry.toolbar+64+index*56>=self.geometry.height-8
        if bottom:
            self.scroll_bottom(count)
        x,y=self.geometry.row(index,count,bottom)
        self.tap(self.geometry.width-33 if toggle else x,y)

    def open(self,panel):
        index=None if panel=='settings' else {'appearance':0,'web':1,'startup':2,'language':4}[panel]
        self.tap(*self.geometry.button(4))
        self.tap(*self.geometry.menu(5))
        if index is not None:self.row('settings',index)

    def choose(self,panel,index,choice):
        # All existing choices fit the portrait panel; short landscape panels
        # must scroll before targeting the lower alternatives.
        counts={('appearance',0):2,('appearance',5):5,('appearance',6):3,
                ('web',0):2}
        count=counts[(panel,index)]
        assert 0<=choice<count
        self.open(panel)
        self.row(panel,index)
        bottom=self.geometry.toolbar+64+choice*56>=self.geometry.height-8
        if bottom:
            self.scroll_bottom(count)
        self.tap(*self.geometry.row(choice,count,bottom))

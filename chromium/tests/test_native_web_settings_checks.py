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
import copy
import unittest
from native_web_settings_checks import validate_observations


class WebSettingsEvidenceTest(unittest.TestCase):
    def fixture(self):
        return {'javascript_off':{'ready':'complete','executed':None,'probe':False},
                'javascript_on':{'ready':'complete','executed':'yes','probe':True},
                'autoplay_gesture':'NotAllowedError','autoplay_allowed':'allowed',
                'initial_tabs':1,'blocked_tabs':1,'allowed_tabs':2,'popup_target':'popup-target',
                'trusted_popup':True,'trusted_tabs':3,
                'fullscreen_before':{'fullscreen':True,'height':265.5},
                'fullscreen_after':{'fullscreen':False,'height':221.4,'trusted':True},'fullscreen_tabs':4,
                'deferred_before_commit':4,'deferred_tabs':5,'deferred_after_close':4,
                'deferred_popup':{'trusted':True,'round_trip':True,'name':'pen-deferred-player-edited'},
                'browser_before':{'pid':42,'birth':'100'},'browser_after':{'pid':42,'birth':'100'},'live_webcontents':1}

    def test_observed_behavior(self):
        validate_observations(self.fixture())

    def test_y07_requires_real_portrait_fullscreen_and_restored_content_height(self):
        evidence=self.fixture()
        with self.assertRaises(AssertionError):validate_observations(evidence,1210,80)
        evidence['fullscreen_before']['height']=1210
        evidence['fullscreen_after']['height']=1130
        validate_observations(evidence,1210,80)
        with self.assertRaises(AssertionError):validate_observations(evidence)

    def test_saved_choice_alone_cannot_pass(self):
        for key,value in (('javascript_off',{'ready':'complete','executed':'yes','probe':True}),
                          ('autoplay_gesture','allowed'),('autoplay_allowed','NotSupportedError'),
                          ('blocked_tabs',2),('allowed_tabs',1),('popup_target','popup-source'),('initial_tabs',0),
                          ('trusted_popup',False),('trusted_tabs',2),
                          ('fullscreen_after',{'fullscreen':False,'height':265.5,'trusted':True}),
                          ('deferred_before_commit',5),('deferred_tabs',4),('deferred_after_close',5),
                          ('deferred_popup',{'trusted':True,'round_trip':False,'name':'pen-deferred-player-edited'}),
                          ('browser_after',{'pid':42,'birth':'101'}),('live_webcontents',2)):
            with self.subTest(key=key):
                evidence=copy.deepcopy(self.fixture());evidence[key]=value
                with self.assertRaises(AssertionError):validate_observations(evidence)


if __name__=='__main__':unittest.main()

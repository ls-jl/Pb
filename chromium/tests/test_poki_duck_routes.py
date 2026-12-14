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

from poki_physical_guidance import PhysicalAdvanceCalibration,decision
from test_poki_lateral_calibration import runner
from test_poki_physical_guidance import scene,box


def duck_barrier(name='unnamed',x=0,near=5,height=2):
    value=box(name,height,x,near)
    value['rules']=dict(collisionObstacle=False,collisionDuckable=True)
    return value


class DuckRoutes(unittest.TestCase):
    def test_actual_boolean_overrides_case_sensitive_prefab_guessing(self):
        for name in ('city_longOverUnder_roadworks','not_an_under_name'):
            value=scene(duck_barrier(name),box(x=1.25),box(x=-1.25))
            self.assertEqual(decision(value)[0],'down')
        value=scene(duck_barrier('city_under_roadworks'),box(x=1.25),box(x=-1.25))
        value['collisions'][0]['rules']['collisionDuckable']=False
        self.assertIsNone(decision(value))

    def test_duck_response_needs_actual_new_frame_and_matching_position(self):
        c=PhysicalAdvanceCalibration('owner','down');c.begin('owner','down',runner(),10)
        self.assertIsNone(c.observe('owner',runner(0,104.8,duck=True),10))
        event=c.observe('owner',runner(0,104.8,duck=True),12)
        self.assertEqual(event['response'],'down');self.assertAlmostEqual(event['advance'],4.8)
        self.assertAlmostEqual(c.required_advance(12,.25),5.05)
        for fault in ('owner','lane','jump','cancel'):
            c=PhysicalAdvanceCalibration('owner','down');c.begin('owner','down',runner(),10)
            end=runner(0,104.8,duck=True);owner='owner'
            if fault=='owner':owner='other'
            if fault=='lane':end['p']['x']=1.25
            if fault=='jump':end['jump']=True
            if fault=='cancel':c.begin('owner','left',runner(),11)
            self.assertIsNone(c.observe(owner,end,12));self.assertIsNone(c.required_advance(12,.25))

    def test_measured_lateral_and_duck_runway_prepares_the_only_passable_lane(self):
        # Chain01's outer roadwork walls and the actual duckable middle gate.
        value=scene(box(height=2,x=1.25,near=40),box(height=2,x=-1.25,near=40),
                    duck_barrier('city_under_roadworks',near=39.93))
        value['runner']['p']['x']=1.25
        kwargs=dict(required_lateral_advance=10.2592,required_down_advance=7.45)
        self.assertEqual(decision(value,**kwargs)[:2],('right','prepare_duck_lane:vehicle'))
        self.assertIsNone(decision(value,required_lateral_advance=10.2592))
        value['runner']['p'].update(x=0,z=31)
        self.assertEqual(decision(value,**kwargs)[0],'down')

    def test_short_unknown_moving_or_blocked_corridor_is_not_advertised(self):
        original=scene(box(height=2,x=1.25,near=40),box(height=2,x=-1.25,near=40),
                       duck_barrier(near=39.93))
        original['runner']['p']['x']=1.25
        for fault in ('late','unknown','moving','blocked','air'):
            value=copy.deepcopy(original);barrier=value['collisions'][2]
            if fault=='late':barrier['p']['z']=15
            if fault=='unknown':barrier['rules']['collisionDuckable']=None
            if fault=='moving':barrier['velocityZ']=-100
            if fault=='blocked':value['collisions'].append(box(x=0,near=8))
            if fault=='air':value['runner']['p']['y']=1.9
            action=decision(value,required_lateral_advance=10.2592,required_down_advance=7.45)
            self.assertTrue(action is None or not action[1].startswith('prepare_duck_lane:'))


if __name__=='__main__':unittest.main()

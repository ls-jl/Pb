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
"""Normalized route geometry; full recorded scenes are replayed separately."""
import copy
import unittest

from poki_physical_guidance import decision


def box(name,x,near,length,height):
    return dict(name=name,type='box',p=dict(x=x,y=0,z=near+length/2),half=dict(x=.563,y=height/2,z=length/2),
        offset=dict(x=0,y=height/2,z=0),velocityZ=0,scripts=['obstacleCollider'],
        rules=dict(collisionObstacle=True,collisionDuckable=False))


def approach():
    # Relative volume/surface geometry of the observed low-car/ramp route.
    # Generic names and normalized origin exclude device/session/log data.
    ramp=dict(name='measured-slope',type='mesh',p=dict(x=0,y=0,z=25.024),velocityZ=0,
        scripts=['obstacleCollider'],surfaceBounds=dict(entry=True,exit=True,entryError=.09375,exitError=.09375),
        surface=[None]+[dict(z=z,y=y,ny=ny,nz=nz) for z,y,ny,nz in (
            (24.837,-.05,.877,-.480),(25.024,.053,.877,-.480),
            (26.524,.853,.899,-.437),(28.024,1.582,.899,-.437),
            (29.524,1.900,1,0),(29.899,1.900,1,0))]+[None])
    return dict(runner=dict(p=dict(x=0,y=0,z=0),speed=12,move=2,jump=False,duck=False,changing=False),
        tutorial=dict(hint=False),collisions=[
            box('low-car',0,11.934,2,.941),box('left-car',-1.25,5.92,2,.941),ramp,
            box('connected-roof-1',0,29.674,8,1.9),box('connected-roof-2',0,37.664,8,1.9),
            box('later-front-1',0,50.794,8,1.9),box('later-front-2',0,58.704,8,1.9),
            box('right-flat-front',1.25,29.174,8,1.9)])


class RampApproachTests(unittest.TestCase):
    def test_longer_verified_route_holds_lane_instead_of_taking_shorter_clearance(self):
        value=approach();original=copy.deepcopy(value)
        self.assertIsNone(decision(value))
        self.assertEqual(value,original)

    def test_modeled_closer_step_keeps_the_existing_jump_trigger(self):
        value=approach();value['runner']['p']['z']=4.2
        self.assertEqual(decision(value)[:2],('up','ramp_approach_jump:low-car'))
        value['runner']['p']['z']=3
        self.assertIsNone(decision(value))

    def test_unknown_entry_exit_motion_or_extra_obstacle_cannot_advertise_the_route(self):
        for mutate in (
            lambda s:s['collisions'][2]['surfaceBounds'].update(entry=False),
            lambda s:s['collisions'][2]['surfaceBounds'].update(exit=False),
            lambda s:s['collisions'][2].update(velocityZ=None),
            lambda s:s['collisions'][0].update(velocityZ=-7),
            lambda s:s['collisions'][0].pop('rules'),
            lambda s:s['collisions'].append(box('intervening-front',0,20,2,2)),
            lambda s:s['collisions'][3]['p'].update(z=36),
        ):
            value=approach();mutate(value)
            self.assertEqual(decision(value)[0],'left')

    def test_flat_mesh_and_a_longer_clear_alternative_keep_original_choice(self):
        value=approach()
        for point in value['collisions'][2]['surface']:
            if point:point.update(y=1.9,ny=1,nz=0)
        self.assertEqual(decision(value)[0],'left')
        value=approach();value['collisions'].pop()
        self.assertEqual(decision(value)[0],'left')

    def test_optional_host_evidence_does_not_change_the_scene_or_the_selected_action(self):
        value=approach();value['frame']=100;original=copy.deepcopy(value);notes=[]
        self.assertIsNone(decision(value,on_route=notes.append))
        self.assertEqual(len(notes),1);self.assertEqual(notes[0]['action'],'hold')
        self.assertEqual(notes[0]['frame'],100);self.assertGreater(notes[0]['supported_far'],notes[0]['alternate_far']+3)
        self.assertEqual(value,original)
        value['runner']['p']['z']=4.2
        action=decision(value,on_route=lambda note:note.update(car_near=999))
        self.assertAlmostEqual(action[2],11.934-4.2)
        with self.assertRaises(ValueError):decision(value,on_route=1)


if __name__=='__main__':unittest.main()

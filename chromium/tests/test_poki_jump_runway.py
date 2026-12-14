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

from poki_physical_guidance import decision
from test_poki_ramp_approach import box


def scene():
    return dict(frame=10,tutorial=dict(hint=False),
        runner=dict(move=2,p=dict(x=0,y=0,z=0),speed=12,jump=False,duck=False,changing=False,jump_time=.4,
            abilityState=dict(groundContactAge=0,coyoteDefault=.06)),
        collisions=[box('current-low-car',0,13.0692,2,.941),
            box('later-current-front',0,30.3192,.62,.9),box('next-current-car',0,45.2592,2,.941),
            box('alternative-low-car',1.25,23.9792,2,.941),box('alternative-high-front',1.25,28.956,8,1.9),
            box('other-lane-blocked',-1.25,4,8,1.9)])


class JumpRunwayTests(unittest.TestCase):
    def test_explicit_longer_static_runway_keeps_lane_with_default_unchanged(self):
        value=scene();before=copy.deepcopy(value)
        self.assertEqual(decision(value)[0],'left')
        self.assertIsNone(decision(value,prefer_jump_runway=True))
        self.assertEqual(value,before)
        self.assertEqual(decision(value)[0],'left')

    def test_existing_jump_trigger_and_optional_proposal_evidence_are_retained(self):
        value=scene();value['runner']['p']['z']=5.5;notes=[]
        action=decision(value,prefer_jump_runway=True,on_route=notes.append)
        self.assertEqual(action[:2],('up','longer_jump_runway:current-low-car'))
        self.assertEqual(notes[0]['kind'],'jump_runway');self.assertEqual(notes[0]['action'],'up')
        self.assertGreater(notes[0]['runway'],notes[0]['alternate']+3)
        value=scene();notes=[]
        self.assertIsNone(decision(value,prefer_jump_runway=True,on_route=notes.append))
        self.assertEqual(notes[0]['action'],'hold')

    def test_unknown_grounding_motion_or_following_front_keeps_original_decision(self):
        for mutate in (
            lambda s:s['runner'].pop('abilityState'),
            lambda s:s['runner']['abilityState'].update(groundContactAge=False),
            lambda s:s['runner']['abilityState'].update(groundContactAge=.08),
            lambda s:s['runner'].update(jump_time=None),
            lambda s:s['collisions'][0].update(velocityZ=None),
            lambda s:s['collisions'][1].update(velocityZ=-1),
            lambda s:s['collisions'][0]['rules'].update(collisionDuckable=True),
            lambda s:s['collisions'][1]['p'].update(z=24.31),
        ):
            value=scene();mutate(value)
            self.assertEqual(decision(value,prefer_jump_runway=True),decision(value))
        value=scene();value['collisions']=[c for c in value['collisions']if c['p']['x']!=0 or c['name']=='current-low-car']
        self.assertEqual(decision(value,prefer_jump_runway=True),decision(value))

    def test_a_genuinely_longer_alternative_does_not_get_replaced_by_a_jump(self):
        value=scene();value['collisions']=[c for c in value['collisions']if c['p']['x']!=1.25]
        self.assertEqual(decision(value,prefer_jump_runway=True),decision(value))
        for invalid in (None,1,'true'):
            with self.assertRaises(ValueError):decision(value,prefer_jump_runway=invalid)


if __name__=='__main__':unittest.main()

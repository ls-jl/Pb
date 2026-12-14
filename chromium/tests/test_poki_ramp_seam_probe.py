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
from poki_ramp_seam_probe import SeamPassageObservation,plan_seam_experiment
from test_poki_ramp_approach import box


def scene():
    slope=dict(name='measured-slope',type='mesh',p=dict(x=0,y=0,z=15.1875),velocityZ=0,
        scripts=['obstacleCollider'],surfaceBounds=dict(entry=True,exit=True,entryError=.09375,exitError=.09375),
        surface=[None]+[dict(z=z,y=y,ny=ny,nz=nz)for z,y,ny,nz in (
            (15,-.05,.877,-.480),(15.1875,.053,.877,-.480),
            (16.6875,.853,.899,-.437),(18.1875,1.582,.899,-.437),
            (19.6875,1.9,1,0),(20.0625,1.9,1,0))]+[None])
    return dict(frame=10,observedTime=1000,hidden=False,focused=True,ui=[],tutorial=dict(active=False,hint=False),
        runner=dict(p=dict(x=-1.25,y=0,z=0),move=2,speed=12,distance=0,
            jump=False,duck=False,changing=False,capsule_radius=.25,abilityState=dict(groundContactAge=0)),
        collisions=[slope,box('small-seam-roof',0,20.2175,8,1.9),
            box('later-flat-front',-1.25,41,8,1.9)])


def observed(value,frame,ms,x,y,z):
    result=copy.deepcopy(value);result.update(frame=frame,observedTime=ms)
    result['runner']['p'].update(x=x,y=y,z=z);result['runner']['distance']=z
    return result


def native():return dict(guarded_swipe_status=0,clock='CLOCK_MONOTONIC',window_ns=[100,200])


class RampSeamProbeTests(unittest.TestCase):
    def test_explicit_probe_does_not_relax_normal_guidance_or_claim_continuity(self):
        value=scene();original=copy.deepcopy(value)
        before=decision(value,required_lateral_advance=11)
        plan=plan_seam_experiment(value,11)
        self.assertEqual(plan['direction'],'left');self.assertGreater(plan['gap_min'],0)
        self.assertAlmostEqual(plan['gap_max'],.155)
        self.assertEqual(value,original)
        self.assertEqual(decision(value,required_lateral_advance=11),before)
        self.assertIsNone(before)
        plan['ramp']['surface'].clear();self.assertEqual(value,original)

    def test_unknown_large_overlapping_moving_and_blocked_routes_are_not_probed(self):
        for change in (
            lambda s:s['collisions'][0]['surfaceBounds'].update(entry=False),
            lambda s:s['collisions'][0]['surfaceBounds'].update(exit=False),
            lambda s:s['collisions'][0].update(velocityZ=None),
            lambda s:s['collisions'][1].update(velocityZ=.2),
            lambda s:s['collisions'][1]['p'].update(z=24.4),
            lambda s:s['collisions'][1]['p'].update(z=24),
            lambda s:s['collisions'].append(box('prefix-front',0,10,2,2)),
            lambda s:s['collisions'].append(box('slope-front',0,18,1,2)),
            lambda s:s['collisions'].append(dict(type='mesh',name='ramp',p=dict(x=0,z=8))),
            lambda s:s['runner'].update(capsule_radius=None),
            lambda s:s.update(focused=False),
            lambda s:s['tutorial'].update(active=True),
        ):
            value=scene();change(value)
            self.assertIsNone(plan_seam_experiment(value,11))
        self.assertIsNone(plan_seam_experiment(scene(),None))
        self.assertIsNone(plan_seam_experiment(scene(),14.8))
        self.assertIsNone(plan_seam_experiment(scene(),1))

    def test_still_overlapping_arch_is_not_erased_from_the_approach(self):
        value=scene();tail=box('passed-arch',0,-8,8.9,4);value['collisions'].append(tail)
        self.assertIsNone(plan_seam_experiment(value,11))
        tail['p']['z']-=2
        self.assertIsNotNone(plan_seam_experiment(value,11))

    def test_support_requires_observed_climb_and_two_distinct_new_roof_frames(self):
        value=scene();plan=plan_seam_experiment(value,11);probe=SeamPassageObservation('owner',plan,native())
        self.assertEqual(probe.observe('owner',observed(value,11,1200,0,1.5,18))['status'],'pending')
        first=observed(value,12,1400,0,1.9,21)
        self.assertEqual(probe.observe('owner',first)['roof_samples'],1)
        self.assertEqual(probe.observe('owner',first)['roof_samples'],1)
        terminal=observed(value,13,1600,0,1.9,23);result=probe.observe('owner',terminal)
        self.assertEqual(result['status'],'sampled_supported_passage')
        self.assertFalse(result['physics_generalization_accepted']);self.assertFalse(result['performance_accepted'])
        self.assertEqual(result['terminal_observation'],terminal)
        terminal['runner']['p']['z']=900;result['terminal_observation']['runner']['p']['z']=800
        self.assertEqual(probe.result()['terminal_observation']['runner']['p']['z'],23)

    def test_flat_roof_alone_or_unknown_grounding_is_not_a_supported_crossing(self):
        value=scene();plan=plan_seam_experiment(value,11)
        probe=SeamPassageObservation('owner',plan,native())
        for f,z in ((11,21),(12,23)):
            self.assertEqual(probe.observe('owner',observed(value,f,1000+200*f,0,1.9,z))['roof_samples'],0)
        probe=SeamPassageObservation('owner',plan,native())
        probe.observe('owner',observed(value,11,1200,0,1.5,18))
        for frame,invalid in ((12,None),(13,False)):
            later=observed(value,frame,1400,0,1.9,21);later['runner']['abilityState']['groundContactAge']=invalid
            self.assertEqual(probe.observe('owner',later)['roof_samples'],0)

    def test_repeated_frames_are_bounded_without_manufacturing_roof_evidence(self):
        value=scene();plan=plan_seam_experiment(value,11);probe=SeamPassageObservation('owner',plan,native())
        for _ in range(60):self.assertEqual(probe.observe('owner',value)['status'],'pending')
        result=probe.observe('owner',value)
        self.assertEqual(result['status'],'rejected');self.assertEqual(result['reason'],'bounded_probe_expired')

    def test_owner_clock_geometry_vertical_input_and_expiry_reject_the_probe(self):
        value=scene();plan=plan_seam_experiment(value,11)
        for kind in ('owner','frame','time','origin','geometry','jump','phase','expired','missing_ui'):
            probe=SeamPassageObservation('owner',plan,native());later=observed(value,11,1200,0,1.5,18);owner='owner'
            if kind=='owner':owner='other'
            if kind=='frame':later['frame']=9
            if kind=='time':later['observedTime']=999
            if kind=='origin':later['runner']['distance']+=1
            if kind=='geometry':later['collisions'][1]['p']['z']+=1
            if kind=='jump':later['runner']['jump']=True
            if kind=='phase':later['runner']['move']=10
            if kind=='expired':later['observedTime']=11001
            if kind=='missing_ui':later.pop('ui')
            self.assertEqual(probe.observe(owner,later)['status'],'rejected',kind)
        for change in (dict(guarded_swipe_status=1),dict(guarded_swipe_status=False),dict(clock='wall'),dict(window_ns=[200,100])):
            with self.assertRaises(ValueError):SeamPassageObservation('owner',plan,dict(native(),**change))


if __name__=='__main__':unittest.main()

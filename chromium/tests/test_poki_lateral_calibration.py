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

from poki_physical_guidance import PhysicalAdvanceCalibration, decision
from test_poki_physical_guidance import scene, box, ramp


def runner(x=0,distance=100,speed=12,**values):
    r=dict(p=dict(x=x,y=0,z=distance),distance=distance,speed=speed,
        move=2,jump=False,duck=False,changing=False)
    r.update(values);return r


class CalibrationTests(unittest.TestCase):
    def test_only_new_frame_completed_ground_move_can_calibrate(self):
        c=PhysicalAdvanceCalibration('owner');c.begin('owner','left',runner(),10)
        self.assertIsNone(c.required_advance(12,.25))
        self.assertIsNone(c.observe('owner',runner(1.25,100),10))
        self.assertIsNone(c.observe('owner',runner(.6,103,changing=True),11))
        event=c.observe('owner',runner(1.25,105.948),12)
        self.assertAlmostEqual(event['advance'],5.948)
        self.assertAlmostEqual(c.required_advance(12,.25),6.198)
        self.assertAlmostEqual(c.required_advance(14,.25),7.18933333333333)
        self.assertIsNone(c.observe('owner',runner(1.25,106),13))
        self.assertEqual(c.count,1)

    def test_failure_reverse_new_owner_and_missing_radius_never_make_a_shortcut(self):
        for fault in ('vertical','jump','duck','phase','owner','frame','distance'):
            c=PhysicalAdvanceCalibration('owner');c.begin('owner','left',runner(),10)
            end=runner(1.25,106);owner='owner';frame=12
            if fault=='vertical':c.begin('owner','up',runner(),11)
            if fault in ('jump','duck'):end[fault]=True
            if fault=='phase':end['move']=3
            if fault=='owner':owner='new'
            if fault=='frame':frame=9
            if fault=='distance':end['distance']=99
            with self.subTest(fault=fault):
                self.assertIsNone(c.observe(owner,end,frame))
                self.assertIsNone(c.required_advance(12,.25))
        c=PhysicalAdvanceCalibration('owner');c.begin('owner','left',runner(),10)
        c.observe('owner',runner(1.25,106),12)
        for radius in (None,0,-1,True,float('nan')):
            self.assertIsNone(c.required_advance(12,radius))
        c.observe('owner',runner(1.25,5),13)
        self.assertIsNone(c.required_advance(12,.25))

    def test_unacknowledged_contact_does_not_become_a_zero_cost_merge(self):
        c=PhysicalAdvanceCalibration('owner');c.begin('owner','left',runner(),10)
        c.observe('owner',runner(0,108),14)
        self.assertIsNone(c.required_advance(12,.25))
        c.begin('owner','right',runner(0,108),14)
        c.observe('owner',runner(-1.25,115),18)
        self.assertEqual(c.required_advance(12,.25),7.25)

    def test_unknown_and_too_late_adjacent_ramps_cannot_erase_a_flat_front(self):
        slope=ramp();slope['p']['x']=1.25;slope['surfaceBounds']['exitError']=.09375
        value=scene(box(),box(x=-1.25),slope,box(height=1.8,x=1.25,near=11.07))
        for advance in (None,0,-1,True,float('nan'),6.198):
            self.assertIsNone(decision(value,required_lateral_advance=advance))
        self.assertEqual(decision(value,required_lateral_advance=1)[0],'left')
        # Already aligned with a measured slope needs no lateral command.
        self.assertIsNone(decision(scene(ramp())))

    def test_measured_y02_243m_entry_is_rejected_before_the_late_jump(self):
        # Normalized public game geometry from the failed chain05 side entry.
        z=452.7876078348031;slope=ramp();slope['p'].update(x=1.25,z=455.4100036621094)
        slope['surfaceBounds'].update(entryError=.09375,exitError=.09375)
        points=[(455.22247314453125,-.049877285957336426,.8770962357521057,-.48031458258628845),
            (455.4100036621094,.05280125141143799,.8770962357521057,-.48031458258628845),
            (456.90997314453125,.8527998924255371,.8994171023368835,-.4370914697647095),
            (458.4100036621094,1.5817581415176392,.8994171023368835,-.4370914697647095),
            (459.9100036621094,1.8999277353286743,.9999999403953552,0),
            (460.2850341796875,1.8999277353286743,.9999999403953552,0)]
        slope['surface']=[None]+[dict(z=pz,y=y,ny=ny,nz=nz) for pz,y,ny,nz in points]+[None]
        a=box(height=1.9,x=1.25);a.update(p=dict(x=1.25,y=0,z=460.4100036621094),
            half=dict(x=.575,y=.95,z=4),offset=dict(x=0,y=.95,z=3.9))
        b=copy.deepcopy(a);b['p'].update(x=-1.25,z=464.4100036621094)
        obstacle=box(height=.806);obstacle.update(p=dict(x=0,y=0,z=465),
            half=dict(x=.406,y=.406,z=.5),offset=dict(x=0,y=.4,z=.4))
        value=scene(slope,a,b,obstacle);value['runner']['p']['z']=z
        self.assertEqual(decision(value,required_lateral_advance=1)[0],'left')
        self.assertIsNone(decision(value,required_lateral_advance=6.198))
        value['runner']['p']['z']+=4.8
        self.assertEqual(decision(value,required_lateral_advance=6.198)[0],'up')


if __name__=='__main__':unittest.main()

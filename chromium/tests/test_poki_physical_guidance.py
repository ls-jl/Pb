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
import copy

from poki_physical_guidance import decision, mesh_flat_roof, mesh_route, physical_action_ready, results_return_point, home_play_point, home_builder_point, first_construction_point


def scene(*collisions):
    return dict(runner=dict(p=dict(x=0,y=0,z=0), speed=12,
                changing=False,jump=False,duck=False),
                tutorial=dict(hint=False),collisions=list(collisions))


def box(name='vehicle', height=2, x=0, near=5):
    return dict(name=name,type='box',p=dict(x=x,y=0,z=near+2),
                offset=dict(x=0,y=height/2,z=0),
                half=dict(x=.55,y=height/2,z=2),velocityZ=0,scripts=['obstacleCollider'])


def ramp():
    return dict(name='arbitrary-name',type='mesh',p=dict(x=0,y=0,z=8),
                velocityZ=0,surfaceBounds=dict(entry=True,exit=True),
                scripts=['obstacleCollider'],surface=[None]+[
                    dict(z=2+i*1.5,y=i*.3,ny=.98,nz=-.2) for i in range(7)]+[None])


def flat_vehicle(near=2, far=11, height=1.8):
    value = ramp()
    value['surface'] = [None]+[dict(z=near+(far-near)*i/6,
        y=height, ny=1, nz=0) for i in range(7)]+[None]
    value['surfaceBounds'] = dict(entry=True, exit=True)
    return value


def results_scene():
    return dict(hidden=False, focused=True, viewport=[936, 280], size=[936, 280],
        canvas=dict(x=0, y=0, width=936, height=280), runner=dict(move=1),
        ui=[dict(name=name, active=value) for name, value in
            (('HomeUI', False), ('SaveMe', False), ('pnl_content (Game Over)', True))],
        buttons=[dict(name='Button', parents=['Return', 'Background'],
            enabled=True, active=True, useInput=True,
            corners=[[10, 4], [48, 4], [48, 34], [10, 34]])])


class GuidanceTests(unittest.TestCase):
    def test_unknown_motion_state_cannot_authorize_a_physical_action(self):
        for key in ('changing','jump','duck'):
            for value in (None,0,'false'):
                current=scene(box());current['runner'][key]=value
                self.assertIsNone(decision(current))
                current['tutorial']=dict(hint=True,direction=1)
                self.assertIsNone(decision(current))

    def test_first_virtual_construction_requires_exact_known_row_price_and_navigation(self):
        value = results_scene();value['ui'][0]['active'] = True;value['ui'][2]['active'] = False
        value['buttons'][0].update(name='ReturnButton', parents=['Builder_BottomBanner', 'UpgradePanel'])
        build = dict(name='btn_currency', parents=['pnl_currency', 'YardUpgradeUIs(horizontal group)'],
            lineage=['pnl_currency', 'YardUpgradeUIs(horizontal group)', 'YardElementUI_2.2'],
            numericLabels=['350'], enabled=True, active=True, useInput=True,
            corners=[[511, 9], [553, 9], [553, 32], [511, 32]])
        value['buttons'].append(build)
        self.assertEqual(first_construction_point(value), (532, 260))
        for key, bad in (('numericLabels', ['440']), ('numericLabels', ['$350']),
                         ('lineage', ['YardElementUI_2.1']), ('name', 'btn_ad'), ('useInput', False)):
            original=copy.deepcopy(build);build[key]=bad
            self.assertIsNone(first_construction_point(value))
            build.clear();build.update(original)
        value['buttons'].append(copy.deepcopy(build))
        self.assertIsNone(first_construction_point(value))

    def test_home_go_cannot_be_confused_with_results_go_or_builder(self):
        value = results_scene()
        self.assertIsNone(home_play_point(value))
        value['ui'][0]['active'] = True;value['ui'][2]['active'] = False
        button = value['buttons'][0]
        button.update(name='Go_Button', parents=['SafeBottom', 'Bottom_Panel'],
                      corners=[[451, 4], [533, 4], [533, 36], [451, 36]])
        self.assertEqual(home_play_point(value), (492, 260))
        self.assertIsNone(results_return_point(value))
        button['parents'] = ['GoButton', 'Background']
        self.assertIsNone(home_play_point(value))
        button['parents'] = ['SafeBottom', 'Bottom_Panel'];button['name'] = 'Builder_Button'
        self.assertIsNone(home_play_point(value))
        self.assertEqual(home_builder_point(value), (492, 260))
        button['name'] = 'Upgrade_Button'
        self.assertIsNone(home_builder_point(value))

    def test_only_verified_results_return_is_selected(self):
        value = results_scene()
        self.assertEqual(results_return_point(value), (29, 261))
        value['buttons'].append(dict(name='btn_doublerVideo', active=True))
        self.assertEqual(results_return_point(value), (29, 261))
        value['buttons'].append(copy.deepcopy(value['buttons'][0]))
        self.assertIsNone(results_return_point(value))

    def test_results_navigation_rejects_unknown_geometry_phase_and_input(self):
        for mutate in (
                lambda v:v.update(hidden=True), lambda v:v.update(focused=False),
                lambda v:v.update(viewport=[280, 936]),
                lambda v:v['runner'].update(move=10),
                lambda v:v['ui'][1].update(active=True),
                lambda v:v['buttons'][0].update(useInput=False),
                lambda v:v['buttons'][0].update(parents=['Shop', 'Background']),
                lambda v:v['buttons'][0]['corners'][0].__setitem__(0, float('nan')),
                lambda v:v['buttons'][0]['corners'][0].__setitem__(0, -1),
                lambda v:v['buttons'][0].update(corners=[[10, 10]]*4)):
            value = results_scene();mutate(value)
            self.assertIsNone(results_return_point(value))

    def test_mesh_ramp_is_walked_not_jumped(self):
        self.assertIsNotNone(mesh_route(ramp(),0))
        self.assertIsNone(decision(scene(ramp())))

    def test_flat_roof_with_ramp_name_is_not_a_ramp(self):
        value=ramp();value['name']='city_ramp_fireTruck'
        for point in value['surface']:
            if point:point.update(y=1.8,ny=1,nz=0)
        self.assertIsNone(mesh_route(value,0))
        self.assertIn(decision(scene(value))[0],('left','right'))

    def test_unproven_entry_cannot_classify_a_vehicle_as_walkable(self):
        for bounds in (None, {}, dict(entry=False), dict(entry=1), 'invalid'):
            value=ramp();value['surfaceBounds']=bounds
            with self.subTest(bounds=bounds):
                self.assertIsNone(mesh_route(value,0))
                self.assertIn(decision(scene(value))[0],('left','right'))

    def test_real_y02_slope_and_flat_front_use_geometry_not_prefab_name(self):
        slope=ramp();slope['name']='city_ramp5_fireTruckRamp02'
        slope['p']['z']=491.0299987792969
        slope['surfaceBounds'].update(entryError=.09375,exitError=.09375)
        slope['surface']=[None]+[dict(z=z,y=y,ny=ny,nz=nz) for z,y,ny,nz in (
            (490.8424987792969,-.049877285957336426,.8770962357521057,-.48031458258628845),
            (491.0299987792969,.05280125141143799,.8770962357521057,-.48031458258628845),
            (492.530029296875,.8527998924255371,.8994171023368835,-.4370914697647095),
            (494.030029296875,1.5817581415176392,.8994171023368835,-.4370914697647095),
            (495.5299987792969,1.8999277353286743,.9999999403953552,0),
            (495.905029296875,1.8999277353286743,.9999999403953552,0))]+[None]
        value=scene(slope);value['runner']['p']['z']=488
        self.assertIsNotNone(mesh_route(slope,0,488))
        self.assertIsNone(decision(value))
        flat=box(name=slope['name'],height=1.9,near=5)
        self.assertIn(decision(scene(flat))[0],('left','right'))
        flat_mesh=copy.deepcopy(slope)
        for point in flat_mesh['surface']:
            if point:point.update(y=1.9,ny=1,nz=0)
        self.assertIsNone(mesh_route(flat_mesh,0,488))
        self.assertIsNotNone(mesh_flat_roof(flat_mesh))

    def test_static_ramp_cannot_hide_an_independently_moving_flat_front(self):
        for velocity in (-7,7,.1,None,True,float('nan')):
            vehicle=box(near=10.5,height=1.8);vehicle['velocityZ']=velocity
            with self.subTest(velocity=velocity):
                self.assertIn(decision(scene(ramp(),vehicle))[0],('left','right'))
        vehicle['velocityZ']=0
        self.assertIsNone(decision(scene(ramp(),vehicle)))
        slope=ramp();slope['velocityZ']=None
        self.assertIn(decision(scene(slope,vehicle))[0],('left','right'))
        slope['velocityZ']=vehicle['velocityZ']=-7
        self.assertIsNone(decision(scene(slope,vehicle)))

    def test_ramp_roof_extension_requires_matched_motion_and_measured_exit(self):
        slope=ramp();slope['p']['x']=1.25
        slope['surfaceBounds']['exitError']=.09375
        roofs=[box(height=1.8,x=1.25,near=near) for near in (11.07,15.04,19.02)]
        # This geometric join fixture supplies an explicit merge capability;
        # hardware trials must obtain theirs from actual completed commands.
        def escape():return decision(scene(box(),box(x=-1.25),slope,*roofs),required_lateral_advance=1)
        self.assertEqual(escape()[0],'left')
        for velocity in (-7,None,True,float('inf')):
            roofs[0]['velocityZ']=velocity
            with self.subTest(velocity=velocity):self.assertIsNone(escape())
        roofs[0]['velocityZ']=0
        slope['surfaceBounds']['exit']=False
        self.assertIsNone(escape())

    def test_actual_surface_not_vehicle_name_determines_route(self):
        for name in ('city_ramp_fireTruck', 'flat_truck', 'unlabelled'):
            slope, flat = ramp(), flat_vehicle()
            slope['name'] = flat['name'] = name
            with self.subTest(name=name):
                self.assertIsNotNone(mesh_route(slope, 0))
                self.assertIsNone(mesh_flat_roof(slope))
                self.assertIsNone(decision(scene(slope)))
                self.assertIsNone(mesh_route(flat, 0))
                self.assertIsNotNone(mesh_flat_roof(flat))
                self.assertIn(decision(scene(flat))[0], ('left', 'right'))

    def test_flat_mesh_roof_is_support_only_after_reaching_its_height(self):
        current = flat_vehicle(near=-1.2, far=2.8, height=1.9)
        landing = flat_vehicle(near=8.05, far=12.05, height=1.9)
        value = scene(current, landing)
        value['runner'].update(speed=14, jump_time=.4)
        value['runner']['p']['y'] = 1.9
        self.assertEqual(decision(value)[:2],
                         ('up', 'supported_roof_gap:arbitrary-name'))
        value['runner']['p']['y'] = 0
        self.assertIn(decision(value)[0], ('left', 'right'))
        current['surfaceBounds']['exit'] = False
        value['runner']['p']['y'] = 1.9
        self.assertIsNone(decision(value))

    def test_incomplete_or_inconsistent_surface_does_not_become_a_ramp(self):
        value = ramp()
        value['surfaceBounds'] = dict(entry=False, exit=True)
        self.assertIsNone(mesh_route(value, 0))
        value = ramp()
        value['surface'].insert(1, dict(z=0, y=0, ny=1, nz=0))
        value['surface'].insert(2, None)
        self.assertIsNone(mesh_route(value, 0))
        value = ramp()
        for point in value['surface']:
            if point:
                point.update(ny=1, nz=0)
        value['surface'][1]['nz'] = -.2
        self.assertIsNone(mesh_route(value, 0))
        value = flat_vehicle()
        value['surface'][4] = None
        self.assertIsNone(mesh_flat_roof(value))

    def test_measured_ramp_profile_and_high_flat_vehicle(self):
        value=ramp()
        value['surface']=[None]*8+[
            dict(z=102.8,y=.0528,ny=.8771,nz=-.4803),
            dict(z=104.3,y=.8528,ny=.8994,nz=-.4371),
            dict(z=105.8,y=1.5818,ny=.8994,nz=-.4371),
            dict(z=107.3,y=1.8999,ny=1,nz=0)]+[None]*5
        self.assertAlmostEqual(mesh_route(value,0)['top'],1.8999)
        # The same heights with a vertical high entry cannot be a ramp.
        value['surface']=value['surface'][11:12]*3
        self.assertIsNone(mesh_route(value,0))

    def test_vertical_front_stays_hazard_until_ramp_reaches_its_height(self):
        vehicle=box(near=5,height=1.8)
        self.assertIn(decision(scene(ramp(),vehicle))[0],('left','right'))
        vehicle['p']['z']=12.5  # Front at 10.5; proven ramp height is 1.7.
        self.assertIsNone(decision(scene(ramp(),vehicle)))
        vehicle['p']['z']=13.1  # A real gap after the ramp must not be invented away.
        self.assertIn(decision(scene(ramp(),vehicle))[0],('left','right'))

    def test_ramp_to_contiguous_roofs_is_a_valid_adjacent_escape_route(self):
        slope = ramp();slope['p']['x'] = 1.25
        slope['surfaceBounds'] = dict(entry=True, exit=True, exitError=.09375)
        roofs = [box(height=1.8, x=1.25, near=near) for near in (11.07, 15.04, 19.02)]
        value = scene(box(near=5), box(x=-1.25, near=4), slope, *roofs)
        self.assertEqual(decision(value,required_lateral_advance=1)[0], 'left')
        for mutation in ('gap', 'high', 'low_entry_blocked'):
            with self.subTest(mutation=mutation):
                changed = [box(height=1.8, x=1.25, near=near) for near in (11.07, 15.04, 19.02)]
                if mutation == 'gap':changed[0]['p']['z'] += .3
                if mutation == 'high':changed[0] = box(height=2.4, x=1.25, near=11.07)
                if mutation == 'low_entry_blocked':changed.insert(0, box(height=1.8, x=1.25, near=5))
                blocked = scene(box(near=5), box(x=-1.25, near=4), slope, *changed)
                self.assertIsNone(decision(blocked,required_lateral_advance=1))

    def test_unmeasured_or_invalid_edge_error_cannot_bridge_a_roof_gap(self):
        slope = ramp();slope['p']['x'] = 1.25
        roofs = [box(height=1.8, x=1.25, near=near) for near in (11.07, 15.04, 19.02)]
        for error in (0, .2, float('nan'), True):
            slope['surfaceBounds'] = dict(entry=True, exit=True, exitError=error)
            self.assertIsNone(decision(scene(box(near=5), box(x=-1.25, near=4), slope, *roofs)))
        slope['surfaceBounds']['exitError'] = .09375
        value = scene(box(near=5), box(x=-1.25, near=4), slope, *roofs)
        value['runner']['p']['z'] = 6
        self.assertIsNone(decision(value))

    def test_discontinuous_reversed_downhill_and_unknown_surfaces_are_not_walkable(self):
        for mutation in ('gap','reverse','down','normal','unknown','nan'):
            value=ramp()
            if mutation=='gap':value['surface'][4]=None
            if mutation=='reverse':value['surface'].reverse()
            if mutation=='down':
                for point in value['surface']:
                    if point:point['y']=-point['y']
            if mutation=='normal':
                for point in value['surface']:
                    if point:point['nz']=.2
            if mutation=='unknown':value['surface']=None
            if mutation=='nan':value['surface'][2]['y']=float('nan')
            with self.subTest(mutation=mutation):
                self.assertIsNone(mesh_route(value,0))

    def test_vehicle_below_feet_does_not_cause_roof_jump(self):
        value=scene(box(height=1.8));value['runner']['p']['y']=1.8
        self.assertIsNone(decision(value))

    def test_ramp_remains_valid_while_climbing_but_not_from_unrelated_height(self):
        self.assertIsNotNone(mesh_route(ramp(),.9,6.5))
        self.assertIsNone(mesh_route(ramp(),.9,1))
        self.assertIsNone(mesh_route(ramp(),1.7,6.5))

    def test_jump_duck_and_camera_direction(self):
        sides=(box(x=1.25),box(x=-1.25))
        self.assertEqual(decision(scene(box(height=.8),*sides))[0],'up')
        self.assertEqual(decision(scene(box(name='city_under_roadworks'),*sides))[0],'down')
        self.assertEqual(decision(scene(box()))[0],'left')
        for field in ('duck','changing'):
            value=scene(box());value['runner'][field]=True
            self.assertIsNone(decision(value))
        for code,direction in ((1,'up'),(2,'right'),(4,'down'),(8,'left')):
            value=scene();value['tutorial']=dict(hint=True,direction=code)
            self.assertEqual(decision(value)[0],direction)

    def test_approaching_car_uses_closing_speed_not_only_runner_speed(self):
        vehicle = box(height=.94, near=12)
        sides=(box(x=1.25),box(x=-1.25))
        self.assertIsNone(decision(scene(vehicle,*sides)))
        vehicle['velocityZ'] = -10
        self.assertEqual(decision(scene(vehicle,*sides))[0], 'up')
        for speed in (None, True, float('nan'), float('inf'), -101):
            vehicle['velocityZ'] = speed
            self.assertIsNone(decision(scene(vehicle,*sides)))

    def test_clear_lane_precedes_an_avoidable_low_car_jump_or_duck(self):
        for obstacle in (box(height=.81,near=7.44),
                         box(name='city_under_roadworks',near=6)):
            self.assertEqual(decision(scene(obstacle))[0],'left')
            self.assertEqual(decision(scene(obstacle,box(x=1.25)))[0],'right')
        # A known near oncoming vehicle cannot become the preferred escape.
        approach=box(x=1.25,near=20);approach['velocityZ']=-10
        self.assertEqual(decision(scene(box(height=.81),box(x=-1.25),approach))[0],'up')

    def test_clear_lane_requires_the_existing_horizon_and_landing_checks(self):
        for distance in (2,10,14):
            value=scene(box(height=.81),box(x=1.25,near=distance),box(x=-1.25))
            self.assertEqual(decision(value)[0],'up')
        value=scene(box(height=.81),box(x=1.25,near=20),box(x=-1.25))
        self.assertEqual(decision(value)[0],'left')

    def test_adjacent_oncoming_car_is_not_a_clear_static_lane(self):
        vehicle = box(height=.94, near=20, x=1.25)
        self.assertEqual(decision(scene(box(), box(x=-1.25), vehicle))[0], 'left')
        vehicle['velocityZ'] = -10
        self.assertIsNone(decision(scene(box(), box(x=-1.25), vehicle)))

    def test_airborne_runner_can_steer_but_cannot_double_jump_into_an_oncoming_car(self):
        vehicle=box(height=.94,near=8);vehicle['velocityZ']=-10
        value=scene(vehicle);value['runner']['p']['y']=1.3;value['runner']['jump']=True
        self.assertEqual(decision(value)[0],'left')
        value['collisions'].extend((box(height=.8,near=5,x=1.25),box(height=.8,near=5,x=-1.25)))
        self.assertIsNone(decision(value))
        value['collisions']=[vehicle];vehicle['p']['z']=32
        self.assertIsNone(decision(value))

    def test_airborne_flat_mesh_and_invalid_running_speed_are_bounded(self):
        value=scene(flat_vehicle(near=5,far=10,height=1.8))
        value['runner']['p']['y']=1.8;value['runner']['jump']=True
        self.assertEqual(decision(value)[0],'left')
        for speed in (0, -1, True, None, float('nan'), float('inf')):
            value['runner']['speed']=speed
            self.assertIsNone(decision(value))

    def test_elevated_lane_change_checks_destination_at_landing_height(self):
        value=scene(box(height=1.9,near=-1),box(height=4,near=8),
                    box(height=.8,near=10,x=1.25),box(height=4,near=5,x=-1.25))
        value['runner']['p']['y']=1.9
        self.assertIsNone(decision(value))

    def test_confirmed_jump_can_be_followed_by_lateral_input_without_double_jump(self):
        runner=scene()['runner']
        self.assertFalse(physical_action_ready('left','up',.2,runner,0))
        runner['jump']=True;runner['p']['y']=.8
        self.assertTrue(physical_action_ready('left','up',.2,runner,0))
        self.assertFalse(physical_action_ready('up','up',.2,runner,0))
        self.assertFalse(physical_action_ready('left','up',.2,runner,1.25))
        runner['p']['x']=.6
        self.assertFalse(physical_action_ready('left','up',.2,runner,0))

    def test_different_axis_after_confirmed_lane_change_does_not_wait_for_repeat_guard(self):
        runner = scene()['runner']
        self.assertFalse(physical_action_ready('up', 'left', .2, runner, 0))
        runner['p']['x'] = 1.25
        self.assertTrue(physical_action_ready('up', 'left', .2, runner, 0))
        self.assertFalse(physical_action_ready('up', 'left', .2, runner))
        self.assertFalse(physical_action_ready('up', 'left', .2, runner, 1.25))
        self.assertTrue(physical_action_ready('right', 'left', .2, runner, 0))
        self.assertFalse(physical_action_ready('up', 'left', .1, runner, 0))
        for key in ('jump', 'duck', 'changing'):
            runner[key] = True
            self.assertFalse(physical_action_ready('up', 'left', .2, runner, 0))
            runner[key] = False
        runner['p']['x'] = -.77
        self.assertFalse(physical_action_ready('up', 'left', .2, runner, 0))
        self.assertTrue(physical_action_ready('up', 'left', .6, runner))
        self.assertFalse(physical_action_ready('up', 'left', float('nan'), runner))

    def test_acknowledged_second_lane_move_does_not_wait_for_the_fixed_repeat_delay(self):
        # The measured ground escape reached the centre lane before the next
        # vehicle. A completed move is an acknowledgement, not an input timer.
        runner=scene()['runner'];runner['p']['x']=0
        self.assertTrue(physical_action_ready('left','left',.2,runner,-1.25))
        self.assertTrue(physical_action_ready('right','left',.2,runner,-1.25))
        self.assertFalse(physical_action_ready('left','left',.1,runner,-1.25))
        self.assertFalse(physical_action_ready('left','left',.2,runner))
        self.assertFalse(physical_action_ready('left','left',.2,runner,0))
        for key in ('jump','duck','changing'):
            runner[key]=True
            self.assertFalse(physical_action_ready('left','left',.2,runner,-1.25))
            runner[key]=False
        runner['p']['x']=-.5
        self.assertFalse(physical_action_ready('left','left',.2,runner,-1.25))

    def test_acknowledged_lane_chains_never_request_an_outside_lane(self):
        runner=scene()['runner'];runner['p']['x']=1.25
        self.assertFalse(physical_action_ready('left','left',.2,runner,0))
        self.assertTrue(physical_action_ready('right','left',.2,runner,0))
        runner['p']['x']=-1.25
        self.assertFalse(physical_action_ready('right','right',.2,runner,0))
        self.assertTrue(physical_action_ready('left','right',.2,runner,0))

    def test_intermediate_lane_position_is_not_a_completed_change(self):
        value = scene(box(height=.8))
        value['runner']['p']['x'] = .6
        self.assertIsNone(decision(value))

    def test_only_blocked_adjacent_lane_is_not_selected(self):
        self.assertEqual(decision(scene(box(),box(x=1.25)))[0],'right')
        self.assertIsNone(decision(scene(box(),box(x=1.25),box(x=-1.25))))

    def test_roof_gap_is_jumped_while_supported_not_after_falling(self):
        current=box(height=1.9,near=-1.2)  # Roof ends 2.8m ahead.
        landing=box(height=1.9,near=8.05)
        value=scene(current,landing);value['runner'].update(speed=14,jump_time=.4)
        value['runner']['p']['y']=1.9
        action=decision(value)
        self.assertEqual(action[:2],('up','supported_roof_gap:vehicle'))
        value['runner']['p']['z']=4;value['runner']['p']['y']=1.55
        action=decision(value)
        self.assertTrue(action is None or action[0]!='up')

    def test_contiguous_roofs_and_unreachable_gaps_do_not_create_fake_jumps(self):
        current=box(height=1.9,near=-1)
        for near in (3,20):
            value=scene(current,box(height=1.9,near=near));value['runner']['p']['y']=1.9
            self.assertIsNone(decision(value))

    def test_roof_gap_jump_respects_an_overhead_collision(self):
        ceiling=box(height=.4,near=1);ceiling['p']['y']=2.5
        value=scene(box(height=1.9,near=-1.2),box(height=1.9,near=8.05),ceiling)
        value['runner']['p']['y']=1.9;value['runner']['speed']=14
        action=decision(value)
        self.assertTrue(action is None or not action[1].startswith('supported_roof_gap:'))


if __name__=='__main__':unittest.main()

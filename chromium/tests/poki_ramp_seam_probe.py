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
"""Opt-in physical route experiment; a plan is not proof of a walkable seam."""
import copy
import math

from poki_physical_guidance import mesh_route,same_motion


def number(value):
    return type(value)in (int,float) and math.isfinite(value)


def active_ground(scene):
    r=scene.get('runner',{})
    return scene.get('hidden')is False and scene.get('focused')is True and \
        scene.get('tutorial',{}).get('active')is False and \
        type(scene.get('ui'))is list and not any(row.get('active')is not False for row in scene['ui']) and \
        r.get('move')==2 and all(r.get(k)is False for k in ('jump','duck','changing')) and \
        type(r.get('p'))is dict and all(number(r['p'].get(k))for k in ('x','y','z')) and \
        number(r.get('speed')) and 0<r['speed']<=100 and number(r.get('distance'))


def box_volume(c):
    if c.get('type')!='box' or type(c.get('p'))is not dict or type(c.get('half'))is not dict:
        return None
    offset=c.get('offset')or dict(x=0,y=0,z=0)
    if type(offset)is not dict or not all(number(v)for v in (
            *c['p'].values(),*c['half'].values(),*offset.values())):
        return None
    if any(k not in o for o in (c['p'],c['half'],offset)for k in ('x','y','z')) or \
            any(c['half'][k]<=0 for k in ('x','y','z')):
        return None
    return dict(x=c['p']['x']+offset['x'],half=c['half']['x'],
        near=c['p']['z']+offset['z']-c['half']['z'],
        far=c['p']['z']+offset['z']+c['half']['z'],
        top=c['p']['y']+offset['y']+c['half']['y'])


def plan_seam_experiment(scene,required_lateral_advance):
    """Select only a clear ramp approach with a known, small positive roof gap.

    The gap remains unproven. Callers must explicitly opt in, prioritize existing
    guidance, verify physical-action readiness, and exclude the probe from FPS
    acceptance. Never feed this plan into normal protected_by_ramp() logic.
    """
    if not active_ground(scene) or not number(required_lateral_advance) or \
            not 0<required_lateral_advance<100 or type(scene.get('frame'))is not int or \
            scene['frame']<0 or not number(scene.get('observedTime')):
        return None
    r=scene['runner'];x,feet,z=(r['p'][k]for k in ('x','y','z'))
    radius=r.get('capsule_radius')
    if not -.1<=feet<=.2 or min(abs(x-lane)for lane in (-1.25,0,1.25))>.12 or \
            not number(radius) or not 0<radius<=.5:
        return None
    colliders=scene.get('collisions')
    if type(colliders)is not list or len(colliders)>40:return None
    for c in colliders:
        if c.get('type')!='mesh' or type(c.get('p'))is not dict or \
                not number(c['p'].get('x')) or not .8<abs(c['p']['x']-x)<1.7:
            continue
        route=mesh_route(c,feet,z)
        if not route or not route['exit_known'] or not number(c.get('velocityZ')) or abs(c['velocityZ'])>.05:
            continue
        entry=route['near']-z;lane=c['p']['x']
        if min(abs(lane-v)for v in (-1.25,0,1.25))>.12 or \
                not required_lateral_advance+.5<entry<=required_lateral_advance+r['speed']*.65:
            continue
        roofs=[];blocked=False
        for other in colliders:
            if other is c:continue
            volume=box_volume(other)
            if volume:
                if abs(volume['x']-lane)>=volume['half']+radius:continue
                if volume['far']>=z-radius and volume['near']<route['far'] and volume['top']>feet+.15:
                    blocked=True;break
                if volume['near']>=route['far'] and volume['far']-volume['near']>=1 and \
                        abs(volume['top']-route['top'])<=.05 and same_motion(c,other):
                    roofs.append((volume,other))
            elif other.get('type')=='mesh':
                p=other.get('p',{})
                # Unknown mesh volume cannot be cleared by its prefab name.
                if not all(number(p.get(k))for k in ('x','z')) or \
                        abs(p['x']-lane)<.85 and p['z']+12>=z-radius and p['z']-12<=route['far']:
                    blocked=True;break
            else:
                blocked=True;break
        if blocked:continue
        for roof,other in sorted(roofs,key=lambda v:v[0]['near']):
            gap=roof['near']-route['far']
            if not gap>route['exit_error'] or gap>.2 or abs(other['velocityZ'])>.05:
                continue
            return dict(version=1,scope='unproven_seam_physical_probe_not_FPS',
                frame=scene['frame'],observed_ms=scene['observedTime'],origin=r['distance']-z,
                direction='left'if lane>x else 'right',lane=lane,radius=radius,
                entry=route['near'],exit=route['far'],roof_near=roof['near'],roof_far=roof['far'],
                roof_top=roof['top'],gap_min=gap-route['exit_error'],gap_max=gap,
                ramp=copy.deepcopy(c),roof=copy.deepcopy(other))
    return None


class SeamPassageObservation:
    """Bounded observed milestones, not a new physics engine or a release gate."""
    def __init__(self,owner,plan,native):
        if type(owner)is not str or not 1<=len(owner)<=512 or type(plan)is not dict or \
                type(plan.get('version'))is not int or plan['version']!=1 or \
                plan.get('scope')!='unproven_seam_physical_probe_not_FPS' or \
                type(plan.get('frame'))is not int or plan['frame']<0 or \
                not all(number(plan.get(k))for k in ('observed_ms','origin','lane','radius','entry','exit',
                    'roof_near','roof_far','roof_top')) or plan['observed_ms']<0 or \
                type(plan.get('ramp'))is not dict or type(plan.get('roof'))is not dict or \
                type(native)is not dict or type(native.get('guarded_swipe_status'))is not int or \
                native['guarded_swipe_status']!=0 or native.get('clock')!='CLOCK_MONOTONIC' or \
                type(native.get('window_ns'))is not list or len(native['window_ns'])!=2 or \
                not all(type(t)is int for t in native['window_ns']) or not 0<native['window_ns'][0]<native['window_ns'][1]:
            raise ValueError('Unbound seam experiment')
        self.owner=owner;self.plan=copy.deepcopy(plan);self.native=copy.deepcopy(native)
        self.status='pending';self.reason='';self.count=0;self.roof_samples=0;self.climbing=False
        self.last_frame=plan['frame'];self.last_time=plan['observed_ms'];self.last_roof_frame=None
        self.terminal_observation=None

    def reject(self,reason):
        self.status='rejected';self.reason=reason

    def observe(self,owner,scene):
        if self.status!='pending':return self.result()
        p=self.plan;r=scene.get('runner',{});frame=scene.get('frame');now=scene.get('observedTime')
        self.count+=1
        if owner!=self.owner:self.reject('owner_changed')
        elif type(frame)is not int or frame<self.last_frame or not number(now) or now<self.last_time:
            self.reject('clock_or_frame_changed')
        elif self.count>60 or now-p['observed_ms']>10000:self.reject('bounded_probe_expired')
        elif scene.get('hidden')is not False or scene.get('focused')is not True or \
                scene.get('tutorial',{}).get('active')is not False or r.get('move')!=2 or \
                type(scene.get('ui'))is not list or \
                any(row.get('active')is not False for row in scene.get('ui',[])):
            self.reject('phase_changed')
        elif type(r.get('p'))is not dict or not all(number(r['p'].get(k))for k in ('x','y','z')) or \
                not number(r.get('distance')) or abs(r['distance']-r['p']['z']-p['origin'])>.1:
            self.reject('geometry_origin_changed')
        elif r.get('jump')is not False or r.get('duck')is not False:self.reject('vertical_action')
        elif not any(c==p['ramp']for c in scene.get('collisions',[])) or \
                not any(c==p['roof']for c in scene.get('collisions',[])):
            self.reject('route_geometry_changed')
        else:
            point=r['p'];on_lane=abs(point['x']-p['lane'])<=.12 and r.get('changing')is False
            if on_lane and p['entry']<=point['z']<=p['exit'] and point['y']>.5:
                self.climbing=True
            if self.climbing and on_lane and p['roof_near']+p['radius']<=point['z']<=p['roof_far']-p['radius'] and \
                    abs(point['y']-p['roof_top'])<=.12 and \
                    number(r.get('abilityState',{}).get('groundContactAge')) and r['abilityState']['groundContactAge']==0 and \
                    frame!=self.last_roof_frame:
                self.roof_samples+=1;self.last_roof_frame=frame
                if self.roof_samples>=2:self.status='sampled_supported_passage'
            elif self.climbing and point['z']>p['roof_far']-p['radius']:
                self.reject('missed_roof_evidence')
        self.last_frame=frame;self.last_time=now
        if self.status=='sampled_supported_passage':
            # The caller can break before adding this sample to its history.
            # Keep the actual second roof witness, not just a success counter.
            self.terminal_observation=copy.deepcopy(scene)
        return self.result()

    def result(self):
        result=dict(status=self.status,reason=self.reason,observations=self.count,
            climbing_observed=self.climbing,roof_samples=self.roof_samples,
            physics_generalization_accepted=False,performance_accepted=False)
        if self.terminal_observation is not None:
            result['terminal_observation']=copy.deepcopy(self.terminal_observation)
        return result

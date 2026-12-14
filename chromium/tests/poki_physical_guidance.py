# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 设备验收步骤及结果统计，不含外部网页、脚本片段及输入数据。
# Only Pb device trial sequencing and metrics, excluding external pages, embedded snippets and input data.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Geometry-based physical test driver; never changes game state or input APIs."""
import math


def surface_height(points, z):
    for a, b in zip(points, points[1:]):
        if a['z'] <= z <= b['z']:
            return a['y']+(b['y']-a['y'])*(z-a['z'])/(b['z']-a['z'])
    return None


def mesh_surface(collider):
    """Keep every internal gap: even a single detached hit invalidates a route."""
    samples = collider.get('surface')
    if not isinstance(samples, list):
        return None
    groups = []
    for sample in samples:
        if sample is None:
            if groups and groups[-1]:
                groups.append([])
            continue
        if not isinstance(sample, dict) or not all(
                type(sample.get(k)) in (int, float) and math.isfinite(sample[k])
                for k in ('z', 'y', 'ny', 'nz')):
            return None
        if not groups:
            groups.append([])
        groups[-1].append(sample)
    groups = [group for group in groups if group]
    if len(groups) != 1:
        return None
    points = groups[0]
    if len(points) < 3 or any(b['z'] <= a['z'] for a, b in zip(points, points[1:])):
        return None
    if any(not .5 < p['ny'] <= 1.001 or abs(p['nz']) > 1.001 for p in points):
        return None
    return points


def mesh_route(collider, feet, runner_z=None):
    """Unknown or truncated entry geometry is never advertised as a ramp."""
    points = mesh_surface(collider)
    bounds = collider.get('surfaceBounds')
    if points is None or not isinstance(bounds, dict) or bounds.get('entry') is not True:
        return None
    exit_error = bounds.get('exitError', 0)
    if type(exit_error) not in (int, float) or not math.isfinite(exit_error) or not 0 <= exit_error <= .1:
        return None
    start, end = points[0], points[-1]
    # A high flat roof is not a ramp. Require a low entry, rising surface and
    # slope normals facing the approaching runner, not just a prefab name.
    if start['y'] - feet > .4:
        return None
    if start['y'] - feet < -.25:
        # Once climbing, compare the feet with the local slope, not its ground
        # entry; otherwise the same ramp becomes "unknown" halfway up.
        support = surface_height(points, runner_z) if runner_z is not None else None
        if support is None or abs(support-feet) > .4:
            return None
    if end['y'] - start['y'] < .5 or end['y'] - feet > 2.5:
        return None
    if not any(p['nz'] < -.05 and p['ny'] >= .55 for p in points):
        return None
    for a, b in zip(points, points[1:]):
        slope = (b['y'] - a['y']) / (b['z'] - a['z'])
        if not -.08 <= slope <= .8:
            return None
        if slope > .08 and not any(p['nz'] < -.05 for p in (a, b)):
            return None
    return dict(near=start['z'], far=end['z'], top=end['y'], points=points,
                exit_error=exit_error, exit_known=bounds.get('exit') is True)


def mesh_flat_roof(collider):
    points = mesh_surface(collider)
    if points is None:
        return None
    heights = [p['y'] for p in points]
    if max(heights)-min(heights) > .12 or any(
            p['ny'] < .9 or abs(p['nz']) > .15 for p in points):
        return None
    return dict(near=points[0]['z'], far=points[-1]['z'],
                top=max(heights), points=points)


def same_motion(first, second):
    """An overlap at one instant cannot prove a persistent drivable join."""
    velocities = (first.get('velocityZ'), second.get('velocityZ'))
    return all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= 100
               for v in velocities) and abs(velocities[0]-velocities[1]) <= .05


class PhysicalAdvanceCalibration:
    """Observed decision-to-ack travel, not an assumed game timer unit."""
    def __init__(self, owner, response='lateral'):
        if type(owner) is not str or not 1<=len(owner)<=512 or response not in ('lateral','down'):
            raise ValueError('Missing calibration owner')
        self.owner=owner
        self.response=response
        self.pending=None
        self.maximum_advance=self.maximum_ratio=None
        self.last_frame=None
        self.last_distance=None
        self.count=0

    @staticmethod
    def number(value):
        return type(value) in (int,float) and math.isfinite(value)

    def reset(self):
        self.pending=None
        self.maximum_advance=self.maximum_ratio=None
        self.last_frame=None
        self.last_distance=None
        self.count=0

    def ground(self, runner):
        return type(runner) is dict and type(runner.get('p')) is dict and runner.get('move')==2 and all(
            runner.get(k) is False for k in ('jump','duck','changing')) and all(
            self.number(v) for v in (runner.get('p',{}).get('x'),runner.get('distance'),runner.get('speed'))) and \
            runner['distance']>=0 and runner['speed']>0

    def begin(self, owner, direction, runner, frame):
        self.pending=None
        if owner!=self.owner or type(frame) is not int or frame<0 or \
                (self.last_frame is not None and frame<self.last_frame):
            self.reset();return
        self.last_frame=frame
        if direction not in (('left','right') if self.response=='lateral' else ('down',)) or not self.ground(runner):return
        x=runner['p']['x'];old=min((-1.25,0,1.25),key=lambda lane:abs(lane-x))
        target=old+(1.25 if direction=='left' else -1.25 if direction=='right' else 0)
        if abs(x-old)>.12 or target not in (-1.25,0,1.25):return
        self.pending=dict(frame=frame,distance=runner['distance'],from_x=old,to_x=target,speed_floor=runner['speed'])
        self.last_distance=runner['distance']

    def observe(self, owner, runner, frame):
        if owner!=self.owner or type(frame) is not int or frame<0 or \
                (self.last_frame is not None and frame<self.last_frame):
            self.reset();return None
        self.last_frame=frame
        if type(runner) is not dict:
            self.reset();return None
        if self.number(runner.get('distance')):
            if self.last_distance is not None and runner['distance']<self.last_distance:
                self.reset();return None
            self.last_distance=runner['distance']
        pending=self.pending
        if not pending:return None
        if runner.get('move')!=2 or runner.get('jump') is not False or \
                not self.number(runner.get('distance')) or not self.number(runner.get('speed')) or runner['speed']<=0:
            self.pending=None;return None
        if self.response=='lateral' and runner.get('duck') is not False:
            self.pending=None;return None
        if self.response=='down' and (type(runner.get('duck')) is not bool or runner.get('changing') is not False):
            self.pending=None;return None
        if runner['distance']<pending['distance']:
            self.reset();return None
        pending['speed_floor']=min(pending['speed_floor'],runner['speed'])
        acknowledged=(self.ground(runner) if self.response=='lateral' else runner.get('duck') is True and
            type(runner.get('p')) is dict and self.number(runner['p'].get('x')))
        if frame<=pending['frame'] or not acknowledged or abs(runner['p']['x']-pending['to_x'])>.12:
            return None
        advance=runner['distance']-pending['distance']
        if advance<=0:return None
        self.pending=None;self.count+=1
        self.maximum_advance=max(self.maximum_advance or 0,advance)
        self.maximum_ratio=max(self.maximum_ratio or 0,advance/pending['speed_floor'])
        return dict(pending,response=self.response,ack_frame=frame,advance=advance)

    def required_advance(self, speed, radius):
        if self.maximum_advance is None or not all(self.number(v) and v>0 for v in (speed,radius)):
            return None
        value=max(self.maximum_advance,self.maximum_ratio*speed)+radius
        return value if math.isfinite(value) else None


def decision(scene, *, required_lateral_advance=None, required_down_advance=None,on_route=None,prefer_jump_runway=False):
    if on_route is not None and not callable(on_route):
        raise ValueError('Invalid route evidence callback')
    if type(prefer_jump_runway)is not bool:
        raise ValueError('Invalid jump runway experiment')
    r = scene['runner']
    if any(type(r.get(key))is not bool for key in ('jump','duck','changing')):
        return None
    x, feet, z = (r['p'][axis] for axis in ('x', 'y', 'z'))
    speed = r['speed']
    def closing_speed(collider):
        velocity = collider.get('velocityZ')
        if type(velocity) in (int, float) and math.isfinite(velocity) and abs(velocity) <= 100:
            return max(speed, speed-velocity)
        return speed
    if scene.get('tutorial', {}).get('hint'):
        direction = {1: 'up', 2: 'right', 4: 'down', 8: 'left'}.get(
            scene['tutorial']['direction'])
        if direction:
            return direction, 'visible_tutorial_cue', 0
    if type(speed) not in (int,float) or not math.isfinite(speed) or speed<=0:
        return None
    airborne = r['jump']
    if r['changing'] or r.get('duck', False) or min(
            abs(x-lane) for lane in (-1.25, 0, 1.25)) > .12:
        return None
    hazards, ramps, boxes = [], [], []
    for c in scene['collisions']:
        if 'obstacleCollider' not in c['scripts']:
            continue
        if c['type'] == 'mesh':
            route = mesh_route(c, feet, z)
            if route:
                ramps.append(dict(x=c['p']['x'], name=c['name'], closing=closing_speed(c),
                                  velocityZ=c.get('velocityZ'), **route))
            else:
                roof = mesh_flat_roof(c)
                if roof:
                    near, far = roof['near']-z, roof['far']-z
                    # The ray only measures the roof, not the vehicle's full
                    # volume. Do not invent its bottom or a jumpable front.
                    if abs(roof['top']-feet) < .18:
                        boxes.append(dict(x=c['p']['x'], half=.65, near=near,
                            far=(math.inf if (c.get('surfaceBounds') or {}).get('exit') is False else far),
                            top=roof['top'], bottom=roof['top'], name=c['name'],
                            closing=closing_speed(c), velocityZ=c.get('velocityZ')))
                    if roof['top'] > feet+.15 and far >= -.2:
                        hazards.append(dict(x=c['p']['x'], half=.65, near=near,
                            far=far, name=c['name'], height=roof['top']-feet,
                            kind='flat_vehicle', closing=closing_speed(c), velocityZ=c.get('velocityZ')))
                    continue
                points = [p for p in c.get('surface') or [] if p]
                hazards.append(dict(x=c['p']['x'], half=.65,
                    near=(min(p['z'] for p in points) if points else c['p']['z']-12)-z,
                    far=(max(p['z'] for p in points) if points else c['p']['z']+12)-z,
                    name=c['name'], height=math.inf, kind='unknown_mesh', closing=closing_speed(c),
                    velocityZ=c.get('velocityZ')))
            continue
        if c['type'] != 'box':
            continue
        half, offset = c['half'], c.get('offset') or dict(x=0, y=0, z=0)
        near = c['p']['z'] + offset['z'] - half['z'] - z
        far = near + 2 * half['z']
        top = c['p']['y'] + offset['y'] + half['y']
        boxes.append(dict(x=c['p']['x']+offset['x'],half=half['x'],near=near,far=far,
                          top=top,bottom=top-2*half['y'],name=c['name'],
                          closing=closing_speed(c),velocityZ=c.get('velocityZ')))
        if far < -.2 or top <= feet + .15:
            continue
        hazards.append(dict(x=c['p']['x']+offset['x'], half=half['x'],
            near=near, far=far, name=c['name'], height=top-feet, kind='box', closing=closing_speed(c),
            obstacle=(c.get('rules') or {}).get('collisionObstacle'),
            duckable=(c.get('rules') or {}).get('collisionDuckable'),
            velocityZ=c.get('velocityZ')))

    # A ramp may join several same-height vehicle roofs. Treating every next
    # roof as a new ground-level wall rejects an otherwise continuous route.
    roof_extensions = []
    for ramp in ramps:
        if abs(ramp['x']-x) >= .55 and ramp['near'] < z:
            height = surface_height(ramp['points'], z)
            if height is None or abs(height-feet) > .25:
                continue
        edge = ramp['far']-z
        edge_error = ramp['exit_error']
        spans = []
        for b in sorted(boxes, key=lambda b:b['near']):
            if not ramp['exit_known'] or not same_motion(ramp,b):
                continue
            if abs(b['x']-ramp['x']) >= .55 or b['far'] <= edge or not math.isfinite(b['far']):
                continue
            if b['near'] > edge+edge_error+1e-4 or abs(b['top']-ramp['top']) > .2:
                continue
            height = (surface_height(ramp['points'], z+b['near'])
                      if z+b['near'] <= ramp['far'] else ramp['top'])
            if height is None or height < b['top']-.2:
                continue
            spans.append(dict(near=edge, far=b['far'], top=b['top']))
            edge = b['far']
            edge_error = 0
        roof_extensions.append((ramp, spans))

    def lateral_entry_ready(ramp):
        if abs(ramp['x']-x)<.55:return True
        velocity=ramp.get('velocityZ')
        return type(required_lateral_advance) in (int,float) and math.isfinite(required_lateral_advance) and \
            required_lateral_advance>0 and type(velocity) in (int,float) and math.isfinite(velocity) and \
            abs(velocity)<=100 and (ramp['near']-z)*speed/ramp['closing']>required_lateral_advance

    def protected_by_ramp(hazard, lane):
        front = z + max(0, hazard['near'])
        for ramp, spans in roof_extensions:
            if abs(ramp['x']-lane) >= .55 or not same_motion(ramp,hazard) or not lateral_entry_ready(ramp):
                continue
            height = surface_height(ramp['points'], front)
            if height is not None and height >= feet+hazard['height']-.2:
                return True
            if any(span['near'] <= front-z <= span['far'] and
                   span['top'] >= feet+hazard['height']-.2 for span in spans):
                return True
        return False

    def lane_hazards(lane):
        values=[h for h in hazards if h['far'] >= -.2 and
                       abs(h['x']-lane) < h['half']+.2 and
                       not protected_by_ramp(h, lane)]
        # A connected roof is not proof that a lateral command can reach the
        # low ramp entry before passing it. Keep late/uncalibrated entries.
        values.extend(dict(near=ramp['near']-z,far=ramp['far']-z,name=ramp['name'],
            height=math.inf,kind='unproven_lateral_entry',closing=ramp['closing'])
            for ramp in ramps if abs(ramp['x']-lane)<.55 and ramp['far']-z>=-.2 and
                not lateral_entry_ready(ramp))
        return sorted(values,key=lambda h:h['near'])

    def landing_hazards(lane):
        # A destination clear at the current airborne height may contain a
        # vehicle at the eventual landing height. Never erase that obstacle.
        values=[dict(b, height=b['top'], kind='box') for b in boxes if b['top']>.15]
        values.extend(dict(h, height=feet+h['height']) for h in hazards if h['kind']!='box')
        return sorted((h for h in values if h['far']>=-.2 and
                       abs(h['x']-lane)<h['half']+.2), key=lambda h:h['near'])

    platforms = sorted((b for b in boxes if abs(b['x']-x)<b['half'] and
                        abs(b['top']-feet)<.18),key=lambda b:b['near'])
    supported = [b for b in platforms if b['near']<=0<=b['far']]
    on_ramp = any(abs(ramp['x']-x)<.5 and
                  (height:=surface_height(ramp['points'],z)) is not None and
                  abs(height-feet)<.18 for ramp in ramps)
    can_jump = feet<=.2 or bool(supported) or on_ramp
    if supported and feet>.5 and not airborne:
        edge = max(b['far'] for b in supported)
        for b in platforms:
            if b['near']<=edge+.12:edge=max(edge,b['far'])
        landing = next((b for b in platforms if b['near']>edge+.12 and b['far']-b['near']>=1),None)
        half_flight = r.get('jump_time',.4)
        if landing and type(half_flight) in (int,float) and math.isfinite(half_flight) and .2<=half_flight<=.6:
            flight = 2*half_flight
            gap = landing['near']-edge
            ceiling = any(b['near']<landing['near']+1 and b['far']>0 and
                          abs(b['x']-x)<b['half']+.2 and feet+.2<b['bottom']<feet+2.5 for b in boxes)
            if not ceiling and .35<gap<speed*(flight-.25) and edge<=speed*.4+.3 and landing['near']<speed*(flight+.1):
                return 'up','supported_roof_gap:'+landing['name'],edge

    current = ([h for h in landing_hazards(x) if
                .1<h['near']<=max(6,h['closing']*.6)] if airborne else lane_hazards(x))
    merge_lead=(required_lateral_advance if type(required_lateral_advance) in (int,float) and
        math.isfinite(required_lateral_advance) and required_lateral_advance>0 else 0)
    down_lead=(required_down_advance if type(required_down_advance) in (int,float) and
        math.isfinite(required_down_advance) and required_down_advance>0 else 0)
    if not current:return None
    nearest = current[0]
    urgent=nearest['near']<=max(12,nearest['closing']*1.2,merge_lead+3,
        down_lead+3 if nearest.get('duckable') is True else 0)
    candidates,duck_lanes = [],[]
    for lane in (-1.25, 0, 1.25):
        if not .8 < abs(lane-x) < 1.7:
            continue
        supported_destination = any(abs(b['x']-lane)<b['half'] and
            abs(b['top']-feet)<.18 and b['near']<=0 and b['far']>=speed*.5 and
            type(b.get('velocityZ')) in (int,float) and abs(b['velocityZ'])<.05 for b in boxes)
        hs = landing_hazards(lane) if airborne or (feet>.5 and not supported_destination) else lane_hazards(lane)
        clearance = min((h['near']*speed/h['closing'] for h in hs), default=60)
        if clearance > max(14, speed*1.2, nearest['near']+3,merge_lead+3):
            candidates.append((clearance, lane))
        elif -.1<=feet<=.2 and not airborne and merge_lead and down_lead:
            duckable=[h for h in hs if h.get('duckable') is True]
            runway=merge_lead+down_lead+3
            if duckable and all(h['near']*speed/h['closing']>runway and
                    type(h.get('velocityZ')) in (int,float) and math.isfinite(h['velocityZ']) and
                    abs(h['velocityZ'])<=100 for h in duckable):
                remaining=min((h['near']*speed/h['closing'] for h in hs if h.get('duckable') is not True),default=60)
                if remaining>max(14,speed*1.2,nearest['near']+3,runway):duck_lanes.append((remaining,lane))
    # Opt-in test guidance: prefer the explicitly observed longer runway after
    # a short jump over moving into a lane whose next front is much closer.
    if prefer_jump_runway and candidates+duck_lanes and not airborne and can_jump and \
            r.get('move')==2 and -.1<=feet<=.2 and nearest['kind']=='box' and \
            nearest.get('obstacle')is True and nearest.get('duckable')is False and \
            .15<nearest['height']<1.3 and 0<nearest['near'] and 0<nearest['far']-nearest['near']<=2.5:
        ability=r.get('abilityState');half_flight=r.get('jump_time')
        following=[h for h in current if h is not nearest]
        static=lambda h:type(h.get('velocityZ'))in (int,float) and math.isfinite(h['velocityZ']) and h['velocityZ']==0
        grounded=type(ability)is dict and type(ability.get('groundContactAge'))in (int,float) and \
            ability['groundContactAge']==0 and type(ability.get('coyoteDefault'))in (int,float) and \
            math.isfinite(ability['coyoteDefault']) and ability['coyoteDefault']>0
        if grounded and static(nearest) and following and all(h['kind']=='box'and static(h)for h in following) and \
                type(half_flight)in (int,float) and math.isfinite(half_flight) and .2<=half_flight<=.6:
            runway=min(h['near']for h in following)
            alternate=max(clearance for clearance,_ in candidates+duck_lanes)
            if runway>max(14,speed*1.2,alternate+3,nearest['far']+speed*2*half_flight+3):
                action=('up','longer_jump_runway:'+nearest['name'],nearest['near']) if nearest['near']<=max(5,nearest['closing']*.65) else None
                if on_route is not None:
                    on_route(dict(kind='jump_runway',frame=scene.get('frame'),near=nearest['near'],
                        runway=runway,alternate=alternate,action='up'if action else 'hold'))
                return action
    # A short ground obstacle before a measured ramp is not a reason to leave
    # a longer supported route for a lane that soon ends in a flat wall. Keep
    # the existing jump trigger; do not infer ramps from names or unknown hits.
    if not airborne and -.1<=feet<=.2 and can_jump and nearest['kind']=='box' and \
            nearest.get('obstacle') is True and nearest.get('duckable') is False and \
            .15<nearest['height']<1.3 and 0<nearest['near'] and 0<nearest['far']-nearest['near']<=2.5:
        alternate=max((clearance for clearance,_ in candidates+duck_lanes),default=0)
        for ramp,spans in roof_extensions:
            if abs(ramp['x']-x)>=.5 or not ramp['exit_known'] or not spans:
                continue
            if not all(type(h.get('velocityZ')) in (int,float) and math.isfinite(h['velocityZ']) and
                       abs(h['velocityZ'])<=.05 for h in (ramp,nearest)):
                continue
            if ramp['near']-z<=nearest['far']+.25:
                continue
            supported_far=min(60,spans[-1]['far'])
            if supported_far<=max(14,speed*1.2,alternate+3) or any(
                    h is not nearest and h['near']<supported_far for h in current):
                continue
            action=('up','ramp_approach_jump:'+nearest['name'],nearest['near']) if \
                nearest['near']<=max(5,nearest['closing']*.65) else None
            if on_route is not None:
                on_route(dict(kind='ramp_approach',frame=scene.get('frame'),car_near=nearest['near'],
                    supported_far=supported_far,alternate_far=alternate,action='up' if action else 'hold'))
            return action
    if candidates:
        if not urgent:return None
        _, lane = max(candidates)
        return ('left' if lane > x else 'right', nearest['name'], nearest['near'])
    if duck_lanes:
        _,lane=max(duck_lanes)
        return ('left' if lane>x else 'right','prepare_duck_lane:'+nearest['name'],nearest['near'])
    if not urgent:return None
    # The observed low-car failures began with an avoidable jump while a
    # clear lane existed. Use timed vertical gestures only when neither
    # adjacent route is proven clear; tutorial cues remain authoritative.
    if nearest['kind'] == 'box' and not airborne:
        if nearest.get('duckable') is True or (nearest.get('duckable') is None and '_under_' in nearest['name']):
            return ('down', nearest['name'], nearest['near']) if nearest['near'] <= max(5, nearest['closing']*.65,down_lead+3) else None
        if nearest['height'] < 1.3 and can_jump:
            return ('up', nearest['name'], nearest['near']) if nearest['near'] <= max(5, nearest['closing']*.65) else None
    return None


def physical_action_ready(direction, previous_direction, elapsed, runner,
                          previous_runner_x=None):
    """Only acknowledged lane/jump state can shorten the physical repeat guard."""
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        return False
    valid = ('left', 'right', 'up', 'down')
    if direction not in valid or previous_direction not in (*valid, None):
        return False
    if elapsed >= .55:
        return True
    if previous_direction is None or elapsed < .12:
        return False
    if previous_direction=='up' and direction in ('left','right'):
        x=runner.get('p',{}).get('x')
        return runner.get('jump') is True and runner.get('duck') is False and runner.get('changing') is False and all(
            type(v) in (int,float) and math.isfinite(v) for v in (x,previous_runner_x)) and abs(x-previous_runner_x)<=.12 and min(
            abs(x-lane) for lane in (-1.25,0,1.25))<=.12
    if previous_direction not in ('left', 'right'):
        return False
    if type(previous_runner_x) not in (int, float) or not math.isfinite(previous_runner_x):
        return False
    old_lane = min((-1.25, 0, 1.25), key=lambda lane:abs(lane-previous_runner_x))
    destination = old_lane+(1.25 if previous_direction == 'left' else -1.25)
    if abs(previous_runner_x-old_lane) > .12 or destination not in (-1.25, 0, 1.25):
        return False
    x = runner.get('p', {}).get('x')
    completed = type(x) in (int, float) and math.isfinite(x) and abs(x-destination) <= .12 and all(
        runner.get(key) is False for key in ('jump', 'duck', 'changing'))
    if not completed:
        return False
    if direction in ('left', 'right'):
        return destination+(1.25 if direction=='left' else -1.25) in (-1.25,0,1.25)
    return True


def results_return_point(scene):
    """Only the observed Y02 results-page Return, never reward/shop/unknown UI."""
    return _menu_point(scene, {'HomeUI': False, 'SaveMe': False,
        'pnl_content (Game Over)': True}, 'Button', ['Return', 'Background'])


def home_play_point(scene):
    """The observed Home Go is distinct from the gated results-page Go."""
    return _menu_point(scene, {'HomeUI': True, 'SaveMe': False,
        'pnl_content (Game Over)': False}, 'Go_Button', ['SafeBottom', 'Bottom_Panel'])


def home_builder_point(scene):
    """Open the observed construction page, not an upgrade or purchase action."""
    return _menu_point(scene, {'HomeUI': True, 'SaveMe': False,
        'pnl_content (Game Over)': False}, 'Builder_Button', ['SafeBottom', 'Bottom_Panel'])


def construction_return_point(scene):
    return _menu_point(scene, {'HomeUI': True, 'SaveMe': False,
        'pnl_content (Game Over)': False}, 'ReturnButton', ['Builder_BottomBanner', 'UpgradePanel'])


def first_construction_point(scene):
    """Exactly the observed first 350-gold onboarding item in the test profile."""
    if construction_return_point(scene) is None:
        return None
    buttons = [b for b in scene.get('buttons', []) if
        b.get('numericLabels') == ['350'] and
        'YardElementUI_2.2' in b.get('lineage', [])]
    return _menu_point(dict(scene, buttons=buttons), {'HomeUI': True, 'SaveMe': False,
        'pnl_content (Game Over)': False}, 'btn_currency', ['pnl_currency', 'YardUpgradeUIs(horizontal group)'])


def _menu_point(scene, required, name, parents):
    if scene.get('hidden') is not False or scene.get('focused') is not True:
        return None
    if scene.get('viewport') != [936, 280] or scene.get('size') != [936, 280]:
        return None
    canvas = scene.get('canvas', {})
    if any(canvas.get(key) != value for key, value in
           (('x', 0), ('y', 0), ('width', 936), ('height', 280))):
        return None
    ui = scene.get('ui', [])
    if len(ui) != len(required) or any(
            sum(row.get('name') == name and row.get('active') is state for row in ui) != 1
            for name, state in required.items()):
        return None
    if scene.get('runner', {}).get('move') != 1:
        return None
    buttons = [b for b in scene.get('buttons', []) if b.get('name') == name
               and b.get('parents') == parents and all(
                   b.get(key) is True for key in ('enabled', 'active', 'useInput'))]
    if len(buttons) != 1:
        return None
    corners = buttons[0].get('corners')
    if type(corners) is not list or len(corners) != 4 or any(
            not isinstance(p, (list, tuple)) or len(p) != 2 or any(
                type(v) not in (int, float) or not math.isfinite(v) for v in p)
            for p in corners):
        return None
    xs, ys = zip(*corners)
    if not (0 <= min(xs) < max(xs) <= 936 and 0 <= min(ys) < max(ys) <= 280):
        return None
    if max(xs)-min(xs) < 8 or max(ys)-min(ys) < 8 or set(map(tuple, corners)) != {
            (x, y) for x in (min(xs), max(xs)) for y in (min(ys), max(ys))}:
        return None
    return round(sum(xs)/4), round(280-sum(ys)/4)

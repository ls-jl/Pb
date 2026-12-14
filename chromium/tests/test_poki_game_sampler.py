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
import json
import subprocess
import unittest

from poki_game_sampler import CREATE_SAMPLER,PokiGameSampler


class SamplerTests(unittest.TestCase):
    def test_one_closure_multiple_reads_and_one_release(self):
        class Client:
            def __init__(self):self.calls=[]
            def call(self, method, params):
                self.calls.append((method,params))
                if method=='Runtime.evaluate':return dict(result=dict(type='function',objectId='1.2.3'))
                if method=='Runtime.callFunctionOn':return dict(result=dict(value=dict(observerMs=.2)))
                return {}
        client=Client();probe=PokiGameSampler(client,'unique-context')
        for _ in range(20):self.assertEqual(probe.sample()['observerMs'],.2)
        probe.close();probe.close()
        self.assertEqual([name for name,_ in client.calls].count('Runtime.evaluate'),1)
        self.assertEqual([name for name,_ in client.calls].count('Runtime.releaseObjectGroup'),1)
        self.assertEqual(client.calls[0][1]['uniqueContextId'],'unique-context')
        with self.assertRaises(RuntimeError):probe.sample()

    def test_failed_creation_releases_its_group(self):
        class Client:
            def __init__(self):self.calls=[]
            def call(self,method,params):
                self.calls.append(method);return dict(result=dict(type='object',subtype='null'))
        client=Client()
        with self.assertRaises(RuntimeError):PokiGameSampler(client,'unique')
        self.assertEqual(client.calls,['Runtime.evaluate','Runtime.releaseObjectGroup'])

    def test_actual_javascript_reuses_references_and_rejects_replacement(self):
        program=r'''
const assert=require('node:assert/strict');let finds=0,rects=0,clock=1000;
globalThis.performance={now(){return clock}};
globalThis.document={hidden:false};globalThis.innerWidth=936;globalThis.innerHeight=280;
const entities={};const root={enabled:true,findByName(n){finds++;return entities[n]}};
const runner={enabled:true,parent:root,script:{}};
const r={entity:runner,_worldPosition:{x:0,y:0,z:0},_currentLane:0,_moveState:2,
 _runnerDistance:0,_jumpActive:false,_duckActiveTimer:0,_laneChangeActive:false,_currentRunSpeed:12};
runner.script.runnerCharacter=r;entities.RunnerCharacter=runner;
entities.RunnerTutorial={enabled:true,parent:root,script:{runnerTutorial:{_active:true}}};
entities.TutorialSwipeIndicator={enabled:true,parent:root,script:{tutorialSwipeIndicator:{_active:true,swipeDirection:8}}};
for(const name of ['HomeUI','SaveMe','pnl_content (Game Over)'])entities[name]={enabled:false,parent:root};
const canvas={getBoundingClientRect(){rects++;return {toJSON(){return {x:0,y:0,width:936,height:280}}}}};
const app={root,frame:1,graphicsDevice:{canvas,width:936,height:280},systems:{collision:{store:{}}}};
let current=app;globalThis.pc={Application:{getApplication(){return current}}};
const probe=eval(SOURCE),initial=finds;
for(let i=0;i<20;i++)assert.equal(probe().tutorial.direction,8);
assert.equal(finds,initial+20);assert(rects<=5);assert.equal(r._runnerDistance,0);
assert.deepEqual(probe().runner.abilityState,{groundContactAge:null,duckElapsed:null,inputBlock:null,
 coyoteDefault:null,coyoteLaneSwap:null,duckTimeout:null,laneProgress:null});
Object.assign(r,{_lastGroundContactTimer:.09,_timeSinceDuck:.5,_inputBlock:4,
 COYOTE_TIME_DEFAULT:.06,COYOTE_TIME_LANESWAP:.2,DUCK_TIMEOUT:.4});
assert.deepEqual(probe().runner.abilityState,{groundContactAge:.09,duckElapsed:.5,inputBlock:4,
 coyoteDefault:.06,coyoteLaneSwap:.2,duckTimeout:.4,laneProgress:null});
r.getCanDuck=()=>{throw Error('ability query invoked')};
r._timeSinceDuck=NaN;r._inputBlock=true;
Object.defineProperty(r,'_lastGroundContactTimer',{configurable:true,get(){throw Error('ability getter invoked')}});
assert.deepEqual(probe().runner.abilityState,{groundContactAge:null,duckElapsed:null,inputBlock:null,
 coyoteDefault:.06,coyoteLaneSwap:.2,duckTimeout:.4,laneProgress:null});
delete r._lastGroundContactTimer;
assert.equal(probe().runner.changing,null); // No query schema is not an idle lane.
const laneProto={getLaneChangeActive(){return this._currentLaneChangeProgress<1}};
const query=laneProto.getLaneChangeActive;
Object.setPrototypeOf(r,laneProto);r._currentLaneChangeProgress=.5;r._laneChangeActive=false;
const laneProbe=eval(SOURCE);
assert.equal(laneProbe().runner.changing,true);assert.equal(laneProbe().runner.abilityState.laneProgress,.5);
r._currentLaneChangeProgress=1;r._laneChangeActive=true;
assert.equal(laneProbe().runner.changing,false); // Ignore the misleading legacy flag.
Object.defineProperty(r,'_currentLaneChangeProgress',{configurable:true,get(){throw Error('query/data getter invoked')}});
assert.equal(laneProbe().runner.changing,null);
delete r._currentLaneChangeProgress;r._currentLaneChangeProgress=.5;
laneProto.getLaneChangeActive=function(){return false};assert.equal(laneProbe().runner.changing,null);
const unsupported=eval(SOURCE);assert.equal(unsupported().runner.changing,null);
laneProto.getLaneChangeActive=query;assert.equal(laneProbe().runner.changing,true);
Object.setPrototypeOf(r,Object.prototype);assert.equal(laneProbe().runner.changing,null);
delete r._currentLaneChangeProgress;r._laneChangeActive=false;
entities.RunnerTutorial.script.runnerTutorial._active=false;
assert.equal(probe().tutorial.source,'hint_transition');
entities.TutorialSwipeIndicator.script.tutorialSwipeIndicator._active=false;
assert.equal(probe().tutorial.active,false);
const tutorial=entities.RunnerTutorial;
delete entities.RunnerTutorial;
assert.deepEqual({...probe().tutorial},{active:false,source:'completed_same_context',present:false,attached:false,liveFlag:false,hint:false,direction:8});
// A fresh observer cannot invent the old observer's completion evidence.
const fresh=eval(SOURCE);assert.equal(fresh().tutorial.active,null);
entities.RunnerTutorial={enabled:true,parent:root,script:{runnerTutorial:{_active:true}}};
assert.equal(probe().tutorial.active,true);
delete entities.RunnerTutorial;assert.equal(probe().tutorial.active,null);
entities.RunnerTutorial=tutorial;assert.equal(probe().tutorial.active,false);
delete entities.RunnerTutorial;assert.equal(probe().tutorial.active,null);
entities.RunnerTutorial=tutorial;
// A detached or ill-typed live tutorial is unknown, not a completed episode.
tutorial.parent=null;assert.equal(probe().tutorial.active,null);tutorial.parent=root;
tutorial.script.runnerTutorial._active=undefined;assert.equal(probe().tutorial.active,null);
tutorial.script.runnerTutorial._active=false;
// Mesh samples must come from this collider, not an overlapping vehicle roof.
let rays=0;pc.Vec3=class {constructor(x,y,z){Object.assign(this,{x,y,z})}};
const mesh={name:'no-name-heuristic',enabled:true,parent:root,
 script:{obstacleCollider:{}},collision:{type:'mesh',model:{}},
 getPosition(){return {x:0,y:0,z:8}}};
const foreign={};app.systems.collision.store.mesh={entity:mesh};
app.systems.rigidbody={raycastAll(from,to){rays++;return [
 {entity:foreign,point:{x:0,y:9,z:from.z},normal:{y:1,z:0}},
 {entity:mesh,point:{x:0,y:(from.z+4)*.1,z:from.z},normal:{y:.98,z:-.2}}]}};
const sampled=probe();assert.equal(rays,17);assert.equal(sampled.collisions.length,1);
assert.equal(sampled.runner.capsule_radius,null);
runner.collision={type:'capsule',_radius:.25};
assert.equal(probe().runner.capsule_radius,.25);
Object.defineProperty(runner.collision,'_radius',{get(){throw Error('radius getter called')}});
assert.equal(probe().runner.capsule_radius,null);delete runner.collision;
assert.equal(sampled.observedTime,clock);
assert.deepEqual(sampled.collisions[0].rules,{collisionObstacle:null,collisionDuckable:null});
mesh.script.obstacleCollider.collisionObstacle=false;
mesh.script.obstacleCollider.collisionDuckable=true;
assert.deepEqual(probe().collisions[0].rules,{collisionObstacle:false,collisionDuckable:true});
mesh.script.obstacleCollider.collisionObstacle='true';
Object.defineProperty(mesh.script.obstacleCollider,'collisionDuckable',{get(){throw Error('getter called')}});
assert.deepEqual(probe().collisions[0].rules,{collisionObstacle:null,collisionDuckable:null});
assert.equal(sampled.collisions[0].surface.length,17);
assert(sampled.collisions[0].surface.every(p=>p.y<9));
assert.deepEqual(sampled.collisions[0].surfaceBounds,{entry:false,exit:false});
probe();assert.equal(rays,17);
assert.deepEqual(probe().collisions[0].surfaceBounds,{entry:false,exit:false});
r._worldPosition.x=1.25;assert.equal(probe().collisions[0].surface.length,17);
assert.equal(rays,17);r._worldPosition.x=0;
mesh.collision.model={};probe();assert.equal(rays,34);
// A new ramp in the adjacent lane must be queried before steering into it.
r._worldPosition.x=1.25;mesh.collision.model={};
app.systems.rigidbody.raycastAll=(from,to)=>{rays++;return from.z>=8&&from.z<=13.2?
 [{entity:mesh,point:{x:0,y:(from.z-8)*.3,z:from.z},normal:{y:.98,z:-.2}}]:[]};
const edge=probe().collisions[0].surface.filter(Boolean);
assert.deepEqual(probe().collisions[0].surfaceBounds,{entry:true,exit:true,entryError:.09375,exitError:.09375});
assert.equal(rays,59);assert(edge[0].z>=8&&edge[0].z<=8.1);
assert(edge.at(-1).z<=13.2&&edge.at(-1).z>=13.1);
probe();assert.equal(rays,59);
const position={x:0,y:0,z:20};
const car={name:'moving-car',enabled:true,parent:root,script:{obstacleCollider:{}},
 collision:{type:'box',halfExtents:{x:.5,y:.5,z:1}},getPosition(){return position}};
app.systems.collision.store.car={entity:car};
let carRow=()=>probe().collisions.find(c=>c.name==='moving-car');
assert.equal(carRow().velocityZ,null);
clock+=250;app.frame++;position.z=17.5;
assert.equal(carRow().velocityZ,-10);
clock+=100;assert.equal(carRow().velocityZ,-10);
clock+=150;app.frame++;position.z=15;
assert.equal(carRow().velocityZ,-10); // Same-frame reads cannot reset the time base.
clock+=2000;app.frame++;position.z=14;
assert.equal(carRow().velocityZ,null); // A sampling gap is not a valid speed.
delete app.systems.collision.store.car;
mesh.parent=null;assert.equal(probe().collisions.length,0);assert.equal(rays,59);
app.systems.collision.store={car:{entity:car}};
assert.equal(probe().collisions[0].name,'moving-car');
runner.script.runnerCharacter={...r};assert.equal(probe(),null);runner.script.runnerCharacter=r;
app.graphicsDevice.canvas={...canvas};assert.equal(probe(),null);app.graphicsDevice.canvas=canvas;
runner.parent=null;assert.equal(probe(),null);runner.parent=root;
current={...app};assert.equal(probe(),null);
'''.replace('SOURCE',json.dumps(CREATE_SAMPLER))
        subprocess.run(['node','-e',program],check=True,capture_output=True,text=True,timeout=10)


if __name__=='__main__':unittest.main()

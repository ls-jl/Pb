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
import json
import subprocess
import unittest

from poki_game_sampler import CREATE_SAMPLER,PokiGameSampler


class ObserverCostTests(unittest.TestCase):
    def stages(self):
        return dict(version=2,setup_ms=2,scan_ms=3,phase_ms=4,result_ms=1,tutorial_lookup_ms=1,rect_ms=0,
            lookup_strategy='native',lookup_complete=True,lookup_match=None,lookup_order=None,native_lookup_ms=1,
            iterative_lookup_ms=None,lookup_visited=None,lookup_stack_peak=None,
            visited=2,position_queries=2,mesh_cache_hits=0,ray_queries=0,rect_refreshed=False)

    def client(self):
        class Client:
            def __init__(self,stages):self.stages=stages;self.calls=[];self.ack=None
            def call(self,name,params):
                self.calls.append((name,params))
                if name=='Runtime.evaluate':return dict(result=dict(type='function',objectId='observer'))
                if name=='Runtime.releaseObjectGroup':return {}
                if 'setObserverDiagnostics' in params.get('functionDeclaration',''):
                    value=params['arguments'][0]['value'] if self.ack is None else self.ack
                    return dict(result=dict(value=value))
                if 'setTutorialLookup' in params.get('functionDeclaration',''):
                    return dict(result=dict(value=params['arguments'][0]['value']))
                return dict(result=dict(value=dict(observerMs=10,observerBreakdown=copy.deepcopy(self.stages))))
        return Client(self.stages())

    def test_explicit_acknowledged_enable_and_disable_are_session_local(self):
        client=self.client();sampler=PokiGameSampler(client,'original')
        self.assertFalse(sampler.diagnostics)
        sampler.set_diagnostics(True);self.assertTrue(sampler.diagnostics)
        self.assertEqual(sampler.sample()['observerBreakdown'],self.stages())
        sampler.set_diagnostics(False);self.assertFalse(sampler.diagnostics)
        client.ack=False
        with self.assertRaises(RuntimeError):sampler.set_diagnostics(True)
        self.assertFalse(sampler.diagnostics)
        for value in (None,1,'true'):
            with self.assertRaises(ValueError):sampler.set_diagnostics(value)
        sampler.close()
        with self.assertRaises(RuntimeError):sampler.set_diagnostics(True)

    def test_malformed_elapsed_times_or_counters_are_not_used(self):
        changes=[dict(phase_ms=float('nan')),dict(phase_ms=-1),dict(scan_ms=4),
                 dict(version=True),dict(ray_queries=26),dict(position_queries=3),
                 dict(rect_ms=1),dict(mesh_cache_hits=True),dict(tutorial_lookup_ms=3),
                 dict(iterative_lookup_ms='private'),dict(lookup_visited=1),dict(unexpected='private')]
        for change in changes:
            with self.subTest(change=change):
                client=self.client();client.stages.update(change)
                sampler=PokiGameSampler(client,'original');sampler.set_diagnostics(True)
                with self.assertRaises(RuntimeError):sampler.sample()
                sampler.close()

    def test_unrequested_instrumentation_cannot_masquerade_as_a_normal_sample(self):
        client=self.client();sampler=PokiGameSampler(client,'original')
        with self.assertRaisesRegex(RuntimeError,'Unexpected observer instrumentation'):sampler.sample()
        sampler.close()

    def test_lookup_experiments_require_diagnostics_and_a_verified_bounded_reply(self):
        client=self.client();sampler=PokiGameSampler(client,'original')
        with self.assertRaises(ValueError):sampler.set_tutorial_lookup('iterative')
        sampler.set_diagnostics(True);sampler.set_tutorial_lookup('verify')
        client.stages.update(lookup_strategy='verify',lookup_match=True,lookup_order='native-first',
            native_lookup_ms=.4,iterative_lookup_ms=.4,lookup_visited=10,lookup_stack_peak=3)
        sampler.sample()
        for change in (dict(lookup_match=False),dict(lookup_complete=False),dict(lookup_visited=65537),
                       dict(lookup_order=None),dict(iterative_lookup_ms=None)):
            previous=copy.deepcopy(client.stages);client.stages.update(change)
            with self.assertRaises(RuntimeError):sampler.sample()
            client.stages=previous
        sampler.set_diagnostics(False);self.assertEqual(sampler.lookup_strategy,'native');sampler.close()

    def test_actual_js_keeps_geometry_and_phase_identical_and_times_only_opt_in_reads(self):
        program=r'''
const assert=require('node:assert/strict');let clock=0,reads=0;
globalThis.performance={now(){reads++;return clock}};
globalThis.document={hidden:false,hasFocus(){return true}};globalThis.innerWidth=936;globalThis.innerHeight=280;
const entities={},root={enabled:true,findByName(name){if(name==='RunnerTutorial')clock+=3;return entities[name]}};
class Runner {getIsAliveAndActive(){throw Error('query invoked')}getIsDeathOrDying(){throw Error('query invoked')}}
const r=new Runner();Object.assign(r,{_moveState:2,_worldPosition:{x:0,y:0,z:0},_currentLane:0,_runnerDistance:10,
 _jumpActive:false,_duckActiveTimer:0,_laneChangeActive:false,_currentRunSpeed:12});
Object.defineProperty(r,'enabled',{get(){clock+=4;return true}});
const entity={enabled:true,parent:root,script:{enabled:true,runnerCharacter:r},collision:{type:'capsule',_radius:.25}};
r.entity=entity;entities.RunnerCharacter=entity;
const controller={};Object.defineProperty(controller,'enabled',{get(){clock+=2;return true}});
entities.GameController={enabled:true,parent:root,script:{enabled:true,gameController:controller}};
entities.RunnerTutorial={enabled:true,parent:root,script:{runnerTutorial:{_active:false}}};
for(const name of ['HomeUI','SaveMe','pnl_content (Game Over)'])entities[name]={enabled:false,parent:root};
const canvas={getBoundingClientRect(){clock+=2;return {toJSON(){return {x:0,y:0,width:936,height:280}}}}};
const box={name:'box',enabled:true,parent:root,script:{obstacleCollider:{collisionObstacle:true,collisionDuckable:false}},
 collision:{type:'box',halfExtents:{x:.5,y:.5,z:.5}},getPosition(){clock++;return {x:0,y:0,z:10}}};
const mesh={...box,name:'ramp',collision:{type:'mesh',model:{}},getPosition(){clock++;return {x:0,y:0,z:8}},
 getWorldTransform(){return {data:[1,0,0,0]}}};
const app={root,frame:1,timeScale:1,graphicsDevice:{canvas,width:936,height:280},systems:{
 collision:{store:{box:{entity:box},mesh:{entity:mesh},irrelevant:{}}},
 rigidbody:{raycastAll(from){clock+=.1;return [{entity:mesh,point:{y:1,z:from.z},normal:{y:1,z:0}}]}}}};
globalThis.pc={Application:{getApplication(){return app}},Vec3:class {constructor(x,y,z){Object.assign(this,{x,y,z})}}};
const constants={'MoveState.IDLE':1,'MoveState.DYING':10},enumeration={IDLE:1,DYING:10},token='b'.repeat(32);
const make=()=>{const observe=eval(SOURCE);assert.equal(observe.bindPhaseEnum(enumeration,constants,token),true);return observe};
const a=make();reads=0;const plain=a();assert.equal(reads,2);assert(!('observerBreakdown' in plain));
const b=make();assert.equal(b.setObserverDiagnostics(true),true);reads=0;const measured=b();assert.equal(reads,11);
const normalize=x=>{x={...x};delete x.observedTime;delete x.observerMs;delete x.observerBreakdown;return x};
assert.deepEqual(normalize(plain),normalize(measured));
const s=measured.observerBreakdown;assert.equal(s.version,2);assert(Math.abs(s.tutorial_lookup_ms-3)<1e-6);
assert(Math.abs(s.rect_ms-2)<1e-6);assert(Math.abs(s.phase_ms-6)<1e-6);assert.equal(s.visited,3);assert.equal(s.position_queries,2);
assert.equal(s.ray_queries,17);assert.equal(s.mesh_cache_hits,0);
assert(Math.abs(s.setup_ms+s.scan_ms+s.phase_ms+s.result_ms-measured.observerMs)<1e-6);
const warm=b().observerBreakdown;assert.equal(warm.mesh_cache_hits,1);assert.equal(warm.ray_queries,0);
assert.throws(()=>b.setObserverDiagnostics('true'));
assert.equal(b.setObserverDiagnostics(false),false);reads=0;assert(!('observerBreakdown' in b()));assert.equal(reads,2);
'''.replace('SOURCE',json.dumps(CREATE_SAMPLER))
        process=subprocess.run(['node','-e',program],capture_output=True,text=True,timeout=10)
        self.assertEqual(process.returncode,0,process.stderr)


if __name__=='__main__':unittest.main()

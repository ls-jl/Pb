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
from unittest.mock import patch

from native_performance_checks import GameExperimentWindow,summarize_game_updates
from poki_game_sampler import CREATE_SAMPLER,PokiGameSampler
from poki_phase_model import BoundPokiPhase
from poki_phase_probe import prove_predicates


SOURCES=dict(getIsAliveAndActive='function(){return this._moveState>MoveState.IDLE&&this._moveState<MoveState.DYING}',
             getIsDeathOrDying='function(){return this._moveState>=MoveState.DYING}')
CONSTANTS={'MoveState.IDLE':1,'MoveState.DYING':10}


class BoundPhaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.proof=prove_predicates(SOURCES,CONSTANTS)

    def model(self):return BoundPokiPhase('a'*32,'original','b'*32,self.proof)

    def scene(self,mode=2):
        return dict(hidden=False,focused=True,frame=10,runner=dict(move=mode),tutorial=dict(active=False),
            ui=[dict(name=name,active=False) for name in BoundPokiPhase.menus],
            phaseEvidence=dict(binding='b'*32,mode=mode,time_scale=1,queries_same=True,enum_same=True,
                script_enabled=True,component_enabled=True,controller_active=True))

    def test_only_observed_running_and_flight_are_admitted(self):
        model=self.model()
        for mode,label in ((2,'running'),(3,'flight')):
            self.assertEqual(model.classify(self.scene(mode)),dict(active=True,phase=label,reason=''))
        for mode in (0,1,4,9,10,11,64,None,True,2.0):
            with self.subTest(mode=mode):self.assertFalse(model.classify(self.scene(mode))['active'])

    def test_every_required_identity_and_frontend_condition_fails_closed(self):
        model=self.model()
        for key in ('queries_same','enum_same','script_enabled','component_enabled','controller_active'):
            for value in (None,False,1):
                scene=self.scene();scene['phaseEvidence'][key]=value
                self.assertFalse(model.classify(scene)['active'])
        for scale in (0,.5,True,None,float('nan')):
            scene=self.scene();scene['phaseEvidence']['time_scale']=scale
            self.assertFalse(model.classify(scene)['active'])
        scene=self.scene();scene['phaseEvidence']['binding']='c'*32
        self.assertEqual(model.classify(scene)['reason'],'phase_owner_changed')
        scene=self.scene();scene['phaseEvidence']['mode']=3
        self.assertFalse(model.classify(scene)['active'])
        for change in (dict(hidden=True),dict(focused=False),dict(tutorial=dict(active=None)),
                       dict(ui=[]),dict(ui=[None,None,None]),dict(phaseEvidence=None)):
            self.assertFalse(model.classify(dict(self.scene(),**change))['active'])
        for active in (None,True,0):
            scene=self.scene();scene['ui'][0]['active']=active
            self.assertFalse(model.classify(scene)['active'])

    def test_proof_and_owner_are_validated_and_copied(self):
        for change in (dict(status='proved_conditional'),dict(constants={'MoveState.IDLE':0}),
                       dict(overlap_modes=[3]),dict(fingerprints={}),dict(parser_sha256=None)):
            with self.assertRaises(ValueError):BoundPokiPhase('a'*32,'original','b'*32,dict(self.proof,**change))
        proof=copy.deepcopy(self.proof);model=BoundPokiPhase('a'*32,'original','b'*32,proof)
        proof['death_modes'].clear();self.assertFalse(model.classify(self.scene(10))['active'])
        metadata=model.metadata();metadata['proof']['death_modes'].clear()
        self.assertFalse(model.classify(self.scene(10))['active'])

    def test_a_real_continuous_minute_may_include_flight_but_never_resume_after_death(self):
        model=self.model();owner=dict(session='a'*32,browser_pid=20,browser_birth='30',renderer='Mali-G52',
            geometry=(936,280,270),engine_sha256='a'*64,driver_sha256='b'*64,context_generation=1,
            renderer_processes={'42':'900'},target_id='target',context_unique_id='original')
        for interrupted in (False,True):
            window=GameExperimentWindow(owner)
            for at in range(61):
                scene=self.scene(10 if interrupted and at==30 else 3 if 15<=at<25 else 2)
                running=model.classify(scene)['active']
                window.observe(dict(owner=owner,at=at,visible=True,phase='active',
                    game_context_alive=True,tutorial_active=False,running=running))
            self.assertEqual(window.result()['accepted'],not interrupted)

    def test_phase_mix_uses_only_latched_window_and_rejects_other_owners_or_menus(self):
        model=self.model();owner=dict(session='a'*32,browser_pid=20,browser_birth='30',renderer='Mali-G52',
            geometry=(936,280,270),engine_sha256='a'*64,driver_sha256='b'*64,context_generation=1,
            renderer_processes={'42':'900'},target_id='target',context_unique_id='original')
        window=GameExperimentWindow(owner);rows=[]
        for at in range(61):
            row=dict(self.scene(3 if 15<=at<25 else 2),at=at,frame=at*30,device_observed_ms=at*1000)
            rows.append(row);window.observe(dict(owner=owner,at=at,visible=True,phase='active',
                game_context_alive=True,tutorial_active=False,running=model.classify(row)['active']))
        rows.append(dict(self.scene(10),at=80,frame=99999))
        result=summarize_game_updates(rows,0,60,window,phase_model=model)
        self.assertEqual(result['updates_per_second'],30)
        mix=result['phase_mix'];self.assertEqual(sum(mix['bracketed_seconds'].values())+mix['transition_seconds'],60)
        self.assertEqual(mix['bracketed_seconds']['flight'],9);self.assertEqual(mix['transition_seconds'],2)
        with self.assertRaises(AssertionError):summarize_game_updates(rows,0,60,window)
        with self.assertRaises(AssertionError):
            summarize_game_updates(rows,0,60,window,phase_model=BoundPokiPhase('c'*32,'original','b'*32,self.proof))
        rows[20]['ui'][0]['active']=True
        with self.assertRaises(AssertionError):summarize_game_updates(rows,0,60,window,phase_model=model)

    def test_game_clock_never_falls_back_to_host_clock_or_certifies_a_short_device_span(self):
        model=self.model()
        for scene in ({},{'observedTime':None},{'device_observed_ms':-1},{'observedTime':True},
                      {'observedTime':1000,'device_observed_ms':2000}):
            with self.assertRaises(ValueError):model.observation_seconds(scene)
        self.assertEqual(model.observation_seconds({'observedTime':1500}),1.5)
        owner=dict(session='a'*32,browser_pid=20,browser_birth='30',renderer='Mali-G52',geometry=(936,280,270),
            engine_sha256='a'*64,driver_sha256='b'*64,context_generation=1,renderer_processes={'42':'900'},
            target_id='target',context_unique_id='original')
        for span,host_clock in ((59.9,True),(60.2,False)):
            window=GameExperimentWindow(owner);rows=[]
            for at in range(61):
                row=dict(self.scene(),at=at,frame=at*30,device_observed_ms=500000+at*span/60*1000)
                rows.append(row);clock=at if host_clock else model.observation_seconds(row)
                window.observe(dict(owner=owner,at=clock,visible=True,phase='active',
                    game_context_alive=True,tutorial_active=False,running=True))
            if host_clock:
                with self.assertRaises(AssertionError):summarize_game_updates(rows,0,60,window,phase_model=model)
            else:
                result=summarize_game_updates(rows,0,60,window,phase_model=model)
                self.assertAlmostEqual(result['seconds'],60.2);self.assertEqual(result['host_request_seconds'],60)
                self.assertEqual(result['clock'],'game_performance_now')

    def test_binding_checks_both_queries_and_failed_second_enum_never_sets_model(self):
        class Client:
            def __init__(self,fail=False):self.fail=fail;self.binds=0
            def call(self,name,params):
                if 'phaseMetadata' in params.get('functionDeclaration',''):
                    return dict(result=dict(value=dict(sources=dict(SOURCES))))
                self.binds+=1
                return dict(result=dict(value=not(self.fail and self.binds==2)))
        for fail in (False,True):
            sampler=object.__new__(PokiGameSampler)
            sampler.closed=False;sampler.phase_model=None;sampler.client=Client(fail)
            sampler.object_id='observer';sampler.unique_context='original';names=[]
            def scope(client,context,digest,*,query_name,on_enum):
                names.append(query_name);on_enum('enum',CONSTANTS);return dict(CONSTANTS)
            with patch('poki_phase_model.scoped_move_constants',side_effect=scope):
                if fail:
                    with self.assertRaises(RuntimeError):sampler.bind_phase('a'*32)
                    self.assertIsNone(sampler.phase_model)
                else:
                    model=sampler.bind_phase('a'*32)
                    self.assertIs(model,sampler.bind_phase('a'*32))
                    with self.assertRaises(RuntimeError):sampler.bind_phase('c'*32)
            self.assertEqual(names,['getIsAliveAndActive','getIsDeathOrDying'])

    def test_actual_observer_compares_enum_objects_and_latches_identity_revocation(self):
        program=r'''
const assert=require('node:assert/strict');
globalThis.document={hidden:false,hasFocus(){return true}};globalThis.innerWidth=936;globalThis.innerHeight=280;
const root={enabled:true,findByName(name){return entities[name]}};const entities={};
class Runner {
 getIsAliveAndActive(){throw Error('game query invoked')}
 getIsDeathOrDying(){throw Error('game query invoked')}
}
const r=new Runner();Object.assign(r,{enabled:true,_moveState:2,_worldPosition:{x:0,y:0,z:0},
 _currentLane:0,_runnerDistance:10,_jumpActive:false,_duckActiveTimer:0,_laneChangeActive:false,_currentRunSpeed:12});
const entity={enabled:true,parent:root,script:{enabled:true,runnerCharacter:r}};r.entity=entity;
entities.RunnerCharacter=entity;
entities.GameController={enabled:true,parent:root,script:{enabled:true,gameController:{enabled:true}}};
entities.RunnerTutorial={enabled:true,parent:root,script:{runnerTutorial:{_active:true}}};
for(const name of ['HomeUI','SaveMe','pnl_content (Game Over)'])entities[name]={enabled:false,parent:root};
const canvas={getBoundingClientRect(){return {toJSON(){return {x:0,y:0,width:936,height:280}}}}};
const app={root,timeScale:1,frame:1,graphicsDevice:{canvas,width:936,height:280},systems:{collision:{store:{}}}};
globalThis.pc={Application:{getApplication(){return app}}};
const enumeration={IDLE:1,DYING:10},constants={'MoveState.IDLE':1,'MoveState.DYING':10},token='b'.repeat(32);
const create=()=>eval(SOURCE);
let observe=create();assert.equal(observe().phaseEvidence,null);
assert.deepEqual(Object.keys(observe.phaseMetadata().sources).sort(),['getIsAliveAndActive','getIsDeathOrDying']);
assert.equal(observe.bindPhaseEnum(enumeration,constants,token),true);
assert.equal(observe.bindPhaseEnum({...enumeration},constants,token),false);
assert.equal(observe().phaseEvidence.queries_same,true);assert.equal(observe().phaseEvidence.enum_same,true);
enumeration.IDLE=2;assert.equal(observe().phaseEvidence.enum_same,false);
enumeration.IDLE=1;assert.equal(observe().phaseEvidence.enum_same,false);
observe=create();assert.equal(observe.bindPhaseEnum(enumeration,constants,token),true);
const old=Runner.prototype.getIsAliveAndActive;Runner.prototype.getIsAliveAndActive=function(){throw Error('replacement')};
assert.equal(observe().phaseEvidence.queries_same,false);Runner.prototype.getIsAliveAndActive=old;
assert.equal(observe().phaseEvidence.queries_same,false);assert.equal(observe.phaseMetadata(),null);
observe=create();assert.equal(observe.bindPhaseEnum(enumeration,constants,token),true);
Object.defineProperty(enumeration,'IDLE',{get(){throw Error('enum getter invoked')},configurable:true});
assert.equal(observe().phaseEvidence.enum_same,false);
'''.replace('SOURCE',json.dumps(CREATE_SAMPLER))
        subprocess.run(['node','-e',program],check=True,capture_output=True,text=True,timeout=10)


if __name__=='__main__':unittest.main()

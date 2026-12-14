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
import hashlib
import subprocess
import unittest
from unittest.mock import patch

from poki_phase_probe import READ_PHASE_QUERY,capture_phase_probe,prove_predicates,scoped_move_constants


class PhaseProbeTests(unittest.TestCase):
    def test_actual_parser_derives_modes_without_running_the_getters(self):
        value=prove_predicates(dict(
            getIsAliveAndActive='function(){return this._moveState===2||this._moveState===3}',
            getIsDeathOrDying='function(){return this._moveState>=10}'))
        self.assertEqual(value['status'],'proved_pure');self.assertEqual(value['active_modes'],[2,3])
        self.assertEqual(value['death_modes'],list(range(10,65)));self.assertEqual(value['overlap_modes'],[])
        self.assertNotIn('return',str(value))

    def test_local_alias_shorthand_and_named_pure_query_composition(self):
        value=prove_predicates(dict(
            getIsAliveAndActive='getIsAliveAndActive(){var mode=this._moveState;return mode>=2&&!this.getIsDeathOrDying()}',
            getIsDeathOrDying='getIsDeathOrDying(){return this._moveState>=10}'))
        self.assertEqual(value['active_modes'],list(range(2,10)))

    def test_enable_guards_are_explicit_conditional_models_not_assumed_true(self):
        value=prove_predicates(dict(
            getIsAliveAndActive='function(){return this.entity.enabled&&(this._moveState===2||this._moveState===3)}',
            getIsDeathOrDying='function(){return this._moveState>=10}'))
        self.assertEqual(value['status'],'proved_conditional');self.assertNotIn('active_modes',value)
        self.assertEqual(value['guard_paths'],['this.entity.enabled'])
        self.assertEqual(value['models'][0]['active_modes'],[])
        self.assertEqual(value['models'][1]['active_modes'],[2,3])

    def test_writes_calls_hidden_dead_branches_recursion_and_unresolved_names_are_rejected(self):
        bad=['function(){this._moveState=2;return true}',
             'function(){return this._moveState===99?fetch("SECRET"):true}',
             'function(){return this.getIsAliveAndActive()}',
             'function(){return externalConstant===this._moveState}',
             'function(){return this["_moveState"]===2}',
             'function(){return this._moveState}']
        for source in bad:
            with self.subTest(source=source):
                result=prove_predicates(dict(getIsAliveAndActive=source,
                    getIsDeathOrDying='function(){return false}'))
                self.assertEqual(result['status'],'unsupported');self.assertNotIn('SECRET',str(result))
                self.assertEqual(len(result['fingerprints']),2)

    def test_unknown_member_reports_structure_not_code_or_values(self):
        def probe(expression):
            return prove_predicates(dict(getIsAliveAndActive='function(){return '+expression+'}',
                getIsDeathOrDying='function(){return false}'))
        value=probe('this._moveState===RunnerCharacter.MOVE_RUNNING')
        self.assertEqual(value['status'],'unsupported')
        self.assertEqual(value['unsupported_member'],dict(root='RunnerCharacter',path=['MOVE_RUNNING']))
        for expression in ['this["SECRET"]', 'config.secretValue===2',
                           'config.authentication.token===2']:
            with self.subTest(expression=expression):
                value=probe(expression)
                self.assertIsNone(value['unsupported_member'])
                self.assertNotIn('SECRET',str(value))

    def test_enum_values_are_explicit_inputs_not_guessed_numeric_states(self):
        sources=dict(getIsAliveAndActive='function(){return this._moveState>MoveState.IDLE&&!this.getIsDeathOrDying()}',
            getIsDeathOrDying='function(){return this._moveState>=MoveState.DYING}')
        self.assertEqual(prove_predicates(sources)['status'],'unsupported')
        for idle,dying in [(1,10),(2,8)]:
            constants={'MoveState.IDLE':idle,'MoveState.DYING':dying}
            value=prove_predicates(sources,constants)
            self.assertEqual(value['active_modes'],list(range(idle+1,dying)))
            self.assertEqual(value['constants'],constants)
        for constants in [{'MoveState.IDLE':True},{'MoveState.IDLE':65},
                          {'config.IDLE':1},{'MoveState.IDLE':'1'},
                          {'MoveState.__proto__':1}]:
            with self.subTest(constants=constants):
                self.assertEqual(prove_predicates(sources,constants)['status'],'unsupported')

    def test_live_enum_snapshot_uses_data_descriptors_not_enum_getters(self):
        program=r'''
const assert=require('node:assert/strict');
class Runner {
 getIsAliveAndActive(){throw Error('query must not run')}
 getIsDeathOrDying(){throw Error('query must not run')}
}
const r=new Runner();r._moveState=2;r.enabled=true;r.entity={enabled:true,script:{enabled:true}};
const root={findByName(name){return name==='RunnerCharacter'?{script:{runnerCharacter:r}}:null}};
globalThis.pc={Application:{getApplication(){return {root,frame:12}}}};
globalThis.MoveState={IDLE:1,DYING:10};
Object.defineProperty(MoveState,'RUNNING',{get(){throw Error('enum getter invoked')}});
assert.deepEqual(eval(SOURCE).constants,{'MoveState.IDLE':1,'MoveState.DYING':10});
Object.defineProperty(globalThis,'MoveState',{get(){throw Error('global getter invoked')},configurable:true});
assert.deepEqual(eval(SOURCE).constants,{});
'''.replace('SOURCE',json.dumps(READ_PHASE_QUERY))
        subprocess.run(['node','-e',program],check=True,capture_output=True,text=True,timeout=10)

    def test_capture_discards_raw_bodies_and_binds_original_context(self):
        calls=[]
        class Client:
            def call(self,name,params):
                calls.append((name,params))
                return dict(result=dict(value=dict(sources=dict(
                    getIsAliveAndActive='function(){return this._moveState>1}',
                    getIsDeathOrDying='function(){return false}'),
                    constants={'MoveState.IDLE':1},mode=2,frame=10)))
        value=capture_phase_probe(Client(),'original-context')
        self.assertEqual(calls[0][1]['uniqueContextId'],'original-context')
        self.assertEqual(value['proof']['status'],'proved_pure')
        self.assertEqual(value['observation'],dict(mode=2,frame=10))
        self.assertNotIn('return',json.dumps(value));self.assertNotIn('sources',value)

    def test_scoped_enum_is_bound_to_query_hash_and_releases_handles(self):
        body='function(){return this._moveState>MoveState.IDLE}'
        digest=hashlib.sha256(body.encode()).hexdigest()
        class Client:
            def __init__(self,body=body,shadow=False,global_enum=False):
                self.calls=[];self.body=body;self.shadow=shadow;self.global_enum=global_enum
            def call(self,name,params):
                self.calls.append((name,params))
                if name=='Runtime.evaluate':return dict(result=dict(type='function',objectId='fn'))
                if name=='Runtime.callFunctionOn':
                    return dict(result=dict(value=self.body)) if 'Function.prototype' in params['functionDeclaration'] else \
                        dict(result=dict(type='object',objectId='enum'))
                if name=='Runtime.releaseObjectGroup':return {}
                objects={
                    'fn':dict(internalProperties=[dict(name='[[Scopes]]',value=dict(objectId='list'))]),
                    'list':dict(result=[dict(name='1',value=dict(objectId='global',description='Global')),
                                       dict(name='0',value=dict(objectId='closure',description='Closure (runner)'))]),
                    'closure':dict(result=[dict(name='MoveState',**(
                        dict(get=dict(objectId='accessor')) if self.shadow else
                        dict(value=dict(type='object',objectId='enum')))),
                        dict(name='irrelevant',value=dict(type='string',value='PRIVATE'))]),
                    'enum':dict(result=[dict(name='IDLE',value=dict(type='number',value=1)),
                        dict(name='DYING',value=dict(type='number',value=10)),
                        dict(name='BAD',get=dict(objectId='accessor'))])}
                if self.global_enum and params['objectId']=='closure':return dict(result=[])
                return objects[params['objectId']]
        for client,expected in [(Client(),{'MoveState.IDLE':1,'MoveState.DYING':10}),
                                (Client(body='function(){return false}'),{}),(Client(shadow=True),{}),
                                (Client(global_enum=True),{'MoveState.IDLE':1,'MoveState.DYING':10})]:
            with self.subTest(body=client.body,shadow=client.shadow):
                value=scoped_move_constants(client,'original',digest)
                self.assertEqual(value,expected);self.assertNotIn('PRIVATE',str(value))
                self.assertEqual(client.calls[-1][0],'Runtime.releaseObjectGroup')
                self.assertEqual(client.calls[0][1]['uniqueContextId'],'original')
                self.assertNotIn('global',[p.get('objectId') for _,p in client.calls])

    def test_scoped_enum_failure_still_releases_remote_group(self):
        calls=[]
        class Client:
            def call(self,name,params):
                calls.append(name)
                if name=='Runtime.evaluate':raise RuntimeError('context vanished')
                return {}
        with self.assertRaises(RuntimeError):scoped_move_constants(Client(),'original','0'*64)
        self.assertEqual(calls,['Runtime.evaluate','Runtime.releaseObjectGroup'])

    def test_capture_does_not_trust_a_shadowed_global_enum(self):
        class Client:
            def call(self,name,params):
                return dict(result=dict(value=dict(sources=dict(
                    getIsAliveAndActive='function(){return this._moveState>MoveState.IDLE}',
                    getIsDeathOrDying='function(){return this._moveState>=MoveState.DYING}'),
                    constants={'MoveState.IDLE':5,'MoveState.DYING':12},mode=2,frame=10)))
        for bindings in [{'MoveState.IDLE':1,'MoveState.DYING':10},{}]:
            with self.subTest(bindings=bindings),patch('poki_phase_probe.scoped_move_constants',return_value=bindings):
                value=capture_phase_probe(Client(),'original')
                if bindings:self.assertIn(2,value['proof']['active_modes'])
                else:self.assertEqual(value['proof']['status'],'unsupported')

    def test_enum_consumer_failure_releases_its_scope_handles(self):
        body='function(){return false}'
        calls=[]
        class Client:
            def call(self,name,params):
                calls.append((name,params))
                if name=='Runtime.evaluate':return dict(result=dict(type='function',objectId='fn'))
                if name=='Runtime.callFunctionOn':return dict(result=dict(value=body))
                if name=='Runtime.releaseObjectGroup':return {}
                return {
                    'fn':dict(internalProperties=[dict(name='[[Scopes]]',value=dict(objectId='list'))]),
                    'list':dict(result=[dict(name='0',value=dict(objectId='scope',description='Closure'))]),
                    'scope':dict(result=[dict(name='MoveState',value=dict(type='object',objectId='enum'))]),
                    'enum':dict(result=[dict(name='IDLE',value=dict(type='number',value=1))])
                }[params['objectId']]
        def reject(enum_id,constants):raise RuntimeError('observer replaced')
        with self.assertRaises(RuntimeError):
            scoped_move_constants(Client(),'original',hashlib.sha256(body.encode()).hexdigest(),
                query_name='getIsDeathOrDying',on_enum=reject)
        self.assertIn('getIsDeathOrDying',calls[0][1]['expression'])
        self.assertEqual(calls[-1][0],'Runtime.releaseObjectGroup')


if __name__=='__main__':unittest.main()

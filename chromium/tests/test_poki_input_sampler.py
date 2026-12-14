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

from poki_input_sampler import CREATE_INPUT_SAMPLER,PokiInputSampler


class InputSamplerTests(unittest.TestCase):
    def test_real_listener_records_final_position_without_intercepting_input(self):
        program=r'''
const assert=require('node:assert/strict'),listeners=new Map();let now=100;
globalThis.performance={now:()=>now};globalThis.document={hidden:false};
globalThis.window={addEventListener(type,fn,options){assert.deepEqual(options,{capture:true,passive:true});listeners.set(type,fn)},
 removeEventListener(type,fn,capture){assert.equal(listeners.get(type),fn);assert.equal(capture,true);listeners.delete(type)}};
const root={},runner={parent:root,script:{runnerCharacter:{_worldPosition:{x:0},_moveState:2}}};
root.findByName=()=>runner;const canvas={},app={root,frame:1,graphicsDevice:{canvas}};
globalThis.pc={Application:{getApplication:()=>app}};
const observer=eval(SOURCE);
function send(type,x,y,extra={}){const event={type,timeStamp:now-5,isTrusted:true,target:canvas,
 changedTouches:[{identifier:0,clientX:x,clientY:y}],...extra};Object.freeze(event);listeners.get(type)(event)}
send('touchstart',500,150);now+=30;send('touchmove',450,150);now+=30;send('touchend',400,150);
const result=observer.sample();assert.equal(result.active,0);assert.equal(result.invalid,0);
assert.deepEqual(result.rows.map(r=>r.type),['touchstart','touchend']);
assert.equal(result.rows[1].x,400);assert.equal(result.rows[1].lastMove.x,450);
assert.equal(result.rows[1].start.x,500);assert.equal(result.rows[1].moves,1);
assert(result.rows.every(r=>r.trusted&&r.targetCanvas&&r.received-r.timestamp===5));
assert.equal(observer.sample().rows.length,0);
send('touchstart',400,150);send('touchcancel',410,150);assert.equal(observer.sample().rows[1].type,'touchcancel');
send('touchend',410,150);send('touchstart',NaN,150);assert.equal(observer.sample().invalid,2);
for(let i=0;i<70;i++){send('touchstart',400,150);send('touchend',450,150)}
const bounded=observer.sample();assert.equal(bounded.rows.length,128);assert.equal(bounded.overflow,12);
document.hidden=true;send('touchstart',1,2);assert.equal(observer.sample(),null);document.hidden=false;
assert.equal(observer.sample().active,0);
const original=runner.script.runnerCharacter;runner.script.runnerCharacter={...original};
send('touchstart',1,2);assert.equal(observer.sample(),null);runner.script.runnerCharacter=original;
assert.equal(observer.sample().active,0);
observer.close();observer.close();assert.equal(listeners.size,0);assert.equal(observer.sample(),null);
'''.replace('SOURCE',json.dumps(CREATE_INPUT_SAMPLER))
        subprocess.run(['node','-e',program],capture_output=True,text=True,check=True,timeout=10)

    def test_close_removes_listeners_and_releases_group_once_even_on_error(self):
        class Client:
            def __init__(self):self.calls=[]
            def call(self,method,params):
                self.calls.append((method,params))
                if method=='Runtime.evaluate':return dict(result=dict(type='object',objectId='1.2'))
                if method=='Runtime.callFunctionOn':raise RuntimeError('context gone')
                return {}
        client=Client();observer=PokiInputSampler(client,'context')
        with self.assertRaises(RuntimeError):observer.close()
        observer.close()
        self.assertEqual([x[0] for x in client.calls],['Runtime.evaluate','Runtime.callFunctionOn','Runtime.releaseObjectGroup'])

    def test_failed_creation_releases_group_and_sampling_rejects_missing_target(self):
        class Client:
            def __init__(self,ready):self.ready=ready;self.calls=[]
            def call(self,method,params):
                self.calls.append((method,params))
                if method=='Runtime.evaluate':return dict(result=dict(type='object',**({'objectId':'1.2'} if self.ready else {})))
                return dict(result=dict(value=None))
        client=Client(False)
        with self.assertRaises(RuntimeError):PokiInputSampler(client,'context')
        self.assertEqual(client.calls[-1][0],'Runtime.releaseObjectGroup')
        client=Client(True);observer=PokiInputSampler(client,'context')
        with self.assertRaises(RuntimeError):observer.sample()
        observer.close()
        with self.assertRaises(RuntimeError):observer.sample()


if __name__=='__main__':unittest.main()

// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const script=readFileSync(new URL('./fixtures/capture-ordinary.html',import.meta.url),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1]
function fixture(token='a'.repeat(32)) {
  const button={getBoundingClientRect:()=>({x:12,y:20,width:240,height:48})},contexts=[],readers=[],outcomes=[],timers=new Map(),events={}
  let calls=0,closed=0,nextTimer=0
  class Reader {
    read(){return new Promise(resolve=>{this.waiting=resolve})}
    cancel(){this.cancelled=true;return Promise.resolve()}
    frame(timestamp){assert(this.waiting);const resolve=this.waiting;this.waiting=null
      resolve({done:false,value:{timestamp,displayWidth:640,displayHeight:480,close(){++closed}}})}
  }
  class Context {
    constructor(){this.state='running';this.destination={};contexts.push(this)}
    resume(){return Promise.resolve()}
    close(){this.state='closed';return Promise.resolve()}
    createMediaStreamSource(){return {connect(){}}}
    createScriptProcessor(){this.processor={connect(){},disconnect(){}};return this.processor}
  }
  const document={title:'',querySelector:()=>button}
  const sandbox={document,location:{search:'?session='+token},URLSearchParams,innerWidth:960,innerHeight:222,
    addEventListener(name,callback){events[name]=callback},
    navigator:{userActivation:{isActive:true},mediaDevices:{getUserMedia(){++calls;return outcomes.shift()()}}},
    AudioContext:Context,MediaStreamTrackProcessor:class {constructor(){const reader=new Reader();readers.push(reader);this.readable={getReader:()=>reader}}},
    setTimeout(fn){timers.set(++nextTimer,fn);return nextTimer},clearTimeout(id){timers.delete(id)}}
  vm.runInNewContext(script,sandbox)
  return {button,contexts,readers,outcomes,timers,document,
    resize(width,height){sandbox.innerWidth=width;sandbox.innerHeight=height;events.resize()},
    read:()=>JSON.parse(document.title.slice(8)),calls:()=>calls,closed:()=>closed}
}
function stream() {
  const audio={readyState:'live',stop(){this.readyState='ended'},end(){this.readyState='ended';this.onended?.()}},
    video={readyState:'live',getSettings:()=>({width:640,height:480}),stop(){this.readyState='ended'},end(){this.readyState='ended';this.onended?.()}}
  return {audio,video,getTracks:()=>[audio,video],getAudioTracks:()=>[audio],getVideoTracks:()=>[video]}
}
const flush=async()=>{for(let i=0;i<6;++i)await Promise.resolve()}
{
  const h=fixture();assert.equal(h.read().p,'ready')
  assert.deepEqual(h.read().view,[960,222]);assert.deepEqual(h.read().button,[12,20,240,48])
  h.resize(266,880);assert.deepEqual(h.read().view,[266,880]);assert.equal(h.read().p,'ready')
  await h.button.onclick({isTrusted:false});assert.equal(h.calls(),0)
  for(let i=0;i<2;++i)h.outcomes.push(()=>Promise.reject({name:'NotAllowedError'}))
  await h.button.onclick({isTrusted:true})
  assert.equal(h.read().p,'denied');assert.equal(h.read().r,true);assert.equal(h.calls(),2)
  const source=stream();h.outcomes.push(()=>Promise.resolve(source));await h.button.onclick({isTrusted:true})
  const processor=h.contexts[0].processor,reader=h.readers[0]
  processor.onaudioprocess({inputBuffer:{length:5120}})
  for(let i=1;i<=5;++i){reader.frame(i);await flush()}
  assert.equal(h.read().p,'live');assert.equal(h.read().f,5);assert.equal(h.closed(),5)
  source.audio.end();assert.equal(h.read().p,'live')
  source.video.end();assert.equal(h.read().p,'ended');assert.equal(h.contexts[0].state,'closed')
  const title=h.document.title;processor.onaudioprocess({inputBuffer:{length:999999}})
  reader.frame(6);await flush();assert.equal(h.document.title,title);assert.equal(h.closed(),6)
  assert.equal(h.timers.size,0)
}
{
  const h=fixture(),source=stream();let resolve
  h.outcomes.push(()=>new Promise(done=>{resolve=done}))
  const pending=h.button.onclick({isTrusted:true});await h.button.onclick({isTrusted:true});assert.equal(h.calls(),1)
  resolve(source);await pending
  h.readers[0].frame(5);await flush();h.readers[0].frame(5);await flush()
  assert.equal(h.read().p,'error');assert.equal(h.read().e,'InvalidVideoFrame');assert.equal(h.closed(),2)
  assert(source.getTracks().every(track=>track.readyState==='ended'))
}
{
  const h=fixture(),source=stream();h.outcomes.push(()=>Promise.resolve(source));await h.button.onclick({isTrusted:true})
  assert.equal(h.timers.size,1);[...h.timers.values()][0]()
  assert.equal(h.read().p,'error');assert.equal(h.read().e,'GuardTimeout')
  assert(source.getTracks().every(track=>track.readyState==='ended'))
}
assert.throws(()=>fixture('wrong'),/InvalidFixtureSession/)
console.log('Ordinary capture fixture: trusted input, denial/retry, live data, stale callbacks, close and bounded failure passed')

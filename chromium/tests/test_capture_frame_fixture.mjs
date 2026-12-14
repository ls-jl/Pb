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

const script=readFileSync(new URL('./fixtures/capture-frame.html',import.meta.url),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1]
const token='a'.repeat(32),parentOrigin='http://127.0.0.1:49153',childOrigin='http://localhost:49153'
function harness(child=false,ordinary=false,session=token) {
  const elements=Object.fromEntries(['audio','video','frame'].map(name=>[name,{getBoundingClientRect:()=>({toJSON:()=>({x:0,y:0,width:100,height:40})})}]))
  const frames=[],messages=[],events={},outcomes=[],timers=new Map(),contexts=[],readers=[],queries=[]
  const permissions={microphone:{state:'prompt'},camera:{state:'prompt'}}
  let nextTimer=0,calls=0,closed=0,tokens=0,clock=0
  class Context {
    constructor(){this.state='running';this.destination={};contexts.push(this)}
    resume(){return this.error?Promise.reject(Error(this.error)):Promise.resolve()}
    close(){this.state='closed';return Promise.resolve()}
    createMediaStreamSource(){return {connect(){}}}
    createScriptProcessor(){this.processor={connect(){},disconnect(){}};return this.processor}
  }
  const document={getElementById:name=>elements[name],body:{append(frame){frame.isConnected=true}},createElement(name){
    assert.equal(name,'iframe');const frame={contentWindow:{},getBoundingClientRect:()=>({toJSON:()=>({x:12,y:64,width:900,height:140})}),remove(){this.isConnected=false}}
    frames.push(frame);return frame
  }}
  const search=(child?'?child=1&token='+token:'?')+(ordinary?'&ordinary=1&session='+session:'')
  const sandbox={document,window:{},location:{origin:child?childOrigin:parentOrigin,search},URLSearchParams,Date:{now:()=>clock},
    isSecureContext:true,innerWidth:child?300:960,innerHeight:child?150:222,crypto:{randomUUID:()=>String(++tokens).padStart(32,'0')},
    parent:{postMessage(value,origin){assert.equal(origin,parentOrigin);messages.push(structuredClone(value))}},
    navigator:{permissions:{query:async({name})=>{assert(name in permissions);queries.push(name);return permissions[name]}},
      userActivation:{isActive:true},mediaDevices:{getUserMedia(){++calls;return outcomes.shift()()}}},
    AudioContext:Context,MediaStreamTrackProcessor:class {constructor(){const reader={
      read(){return new Promise(resolve=>{this.waiting=resolve})},cancel(){this.cancelled=true;return Promise.resolve()},
      frame(timestamp){const resolve=this.waiting;assert(resolve);this.waiting=null;resolve({done:false,value:{timestamp,displayWidth:960,displayHeight:720,close(){++closed}}})}}
      readers.push(reader);this.readable={getReader:()=>reader}}},
    addEventListener(name,callback){events[name]=callback},setTimeout(fn){timers.set(++nextTimer,fn);return nextTimer},
    clearTimeout(id){timers.delete(id)},setInterval(fn){timers.set(++nextTimer,fn);return nextTimer},clearInterval(id){timers.delete(id)}}
  vm.runInNewContext(script,sandbox)
  return {elements,frames,messages,events,outcomes,timers,contexts,readers,Context,queries,
    permission(name,state){permissions[name].state=state;permissions[name].onchange()},
    advance(ms){clock+=ms},title:()=>document.title,
    resize(width,height){sandbox.innerWidth=width;sandbox.innerHeight=height;events.resize?.()},
    read:()=>structuredClone(sandbox.window.captureFrameProbe()),calls:()=>calls,closed:()=>closed}
}
function stream(kind) {
  const track={kind,readyState:'live',getSettings:()=>({width:960,height:720}),stop(){this.readyState='ended'},end(){this.readyState='ended';this.onended?.()}}
  return {track,getTracks:()=>[track],getAudioTracks:()=>kind==='audio'?[track]:[],getVideoTracks:()=>kind==='video'?[track]:[]}
}
const flush=async()=>{for(let i=0;i<6;++i)await Promise.resolve()}
{
  const h=harness(true);await flush()
  assert.deepEqual(h.queries,['microphone','camera']);assert.equal(h.calls(),0)
  assert.deepEqual(h.read().permissions,{microphone:'prompt',camera:'prompt'})
  assert.deepEqual(h.read().permissionEvents,[])
  h.permission('camera','granted');h.permission('camera','prompt')
  assert.deepEqual(h.read().permissionEvents,[{name:'camera',state:'granted'},{name:'camera',state:'prompt'}])
  assert.equal(h.messages.at(-1).value.permissions.camera,'prompt')
  for(let i=0;i<30;++i)h.permission('microphone','denied')
  assert.equal(h.read().permissionEvents.length,16);assert.equal(h.calls(),0)
}
{
  const h=harness(true);assert.equal(h.read().ready,true);assert(h.elements.frame.hidden)
  assert.equal(h.messages.at(-1).value.viewport.width,300)
  h.resize(900,140);assert.equal(h.messages.at(-1).value.viewport.width,900)
  await h.elements.audio.onclick({isTrusted:false});assert.equal(h.calls(),0)
  h.outcomes.push(()=>Promise.reject({name:'NotAllowedError'}));await h.elements.audio.onclick({isTrusted:true})
  assert.equal(h.read().requests[0].outcome,'denied');assert.equal(h.timers.size,0)
  const source=stream('audio');h.outcomes.push(()=>Promise.resolve(source));await h.elements.audio.onclick({isTrusted:true})
  h.contexts[0].processor.onaudioprocess({inputBuffer:{length:5120}})
  assert.equal(h.read().audioFrames,5120);assert.equal(h.read().tracks.audio,'live')
  source.track.end();assert.equal(h.read().tracks.audio,'ended');assert.equal(h.timers.size,0)
  assert.equal(h.contexts[0].state,'closed')
}
{
  const h=harness(true),source=stream('video');let resolve
  h.outcomes.push(()=>new Promise(done=>{resolve=done}));const pending=h.elements.video.onclick({isTrusted:true})
  await h.elements.video.onclick({isTrusted:true});assert.equal(h.calls(),1);resolve(source);await pending
  for(let i=1;i<=5;++i){h.readers[0].frame(i);await flush()}
  assert.equal(h.read().videoFrames,5);assert.equal(h.closed(),5)
  h.readers[0].frame(5);await flush();assert.equal(h.read().error,'InvalidVideoFrame')
  assert.equal(source.track.readyState,'ended');assert.equal(h.timers.size,0)
}
{
  const h=harness(true),source=stream('audio')
  h.Context.prototype.resume=()=>Promise.reject(Error('AudioSetupFailed'))
  h.outcomes.push(()=>Promise.resolve(source));await h.elements.audio.onclick({isTrusted:true})
  assert.equal(h.read().error,'AudioSetupFailed');assert.equal(source.track.readyState,'ended');assert.equal(h.timers.size,0)
}
{
  const h=harness(true),source=stream('video');h.outcomes.push(()=>Promise.resolve(source));await h.elements.video.onclick({isTrusted:true})
  const guard=[...h.timers.values()][0];guard();assert.equal(h.read().autoStopped,1)
  assert.equal(h.read().error,'GuardTimeout');assert.equal(source.track.readyState,'ended')
}
{
  const h=harness(),first=h.frames[0],key=h.read().token
  assert.equal(h.elements.video.hidden,true)
  assert.equal(first.allow,'camera '+childOrigin+'; microphone '+childOrigin)
  const valid={source:first.contentWindow,origin:childOrigin,data:{kind:'capture-frame',token:key,value:{token:key,ready:true}}}
  for(const changed of [{origin:parentOrigin},{source:{}},{data:{...valid.data,token:'foreign'}}]){
    h.events.message({...valid,...changed});assert.equal(h.read().child,null)
  }
  h.events.message(valid);assert.equal(h.read().child.ready,true)
  h.elements.frame.onclick({isTrusted:false});assert.equal(h.read().frameAlive,true)
  h.elements.frame.onclick({isTrusted:true});assert.equal(h.read().frameAlive,false);assert.equal(h.read().child,null)
  h.elements.frame.onclick({isTrusted:true});assert.notEqual(h.read().token,key)
  h.events.message(valid);assert.equal(h.read().child,null)
}
{
  assert.throws(()=>harness(false,true,'not-a-session'),/InvalidOrdinarySession/)
  const h=harness(false,true),c=harness(true),first=h.frames[0],key=h.read().token
  assert(first.src.includes('&ordinary=1&session='+token))
  const read=()=>JSON.parse(h.title().slice(10))
  assert(h.title().startsWith('PENFRAME1:'));assert.equal(read().s,token)
  assert.deepEqual(read().parent.view,[960,222]);assert.equal(read().child,null)
  const message={source:first.contentWindow,origin:childOrigin,
    data:{kind:'capture-frame',token:key,value:{...c.read(),token:key}}}
  h.events.message(message);assert.equal(read().child.origin,childOrigin)
  const before=read().n
  message.data.value.audioFrames=5120;h.events.message(message)
  assert.equal(read().n,before,'Counters alone must not cause high-frequency title writes')
  h.advance(1000);h.events.message(message);assert.equal(read().child.a,5120)
  assert.equal(read().n,before+1);assert(h.title().length<4096)
  const stable=h.title();h.events.message({...message,origin:parentOrigin});assert.equal(h.title(),stable)
  h.elements.frame.onclick({isTrusted:true});assert.equal(read().alive,false)
  assert.equal(read().child,null);assert.equal(read().frame,null);assert.equal(read().token,'')
  h.elements.frame.onclick({isTrusted:true});assert.equal(read().alive,true)
  assert.notEqual(read().token,key);const fresh=h.title();h.events.message(message);assert.equal(h.title(),fresh)
  h.resize(266,880);assert.deepEqual(read().parent.view,[266,880])
}
console.log('Cross-frame capture fixture: origin/token isolation, real-state callbacks, failures, close and bounded timeout passed')

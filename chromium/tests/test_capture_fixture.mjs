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
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html=readFileSync(new URL('./fixtures/data-seat.html',import.meta.url),'utf8');
const source=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][1][1];
function fixture(grant=false){
  const button={},window={},calls=[];let stops=0;
  const request=async constraints=>{
    calls.push(constraints);
    if(grant)return {getTracks:()=>[{stop:()=>{++stops;}}]};
    throw Object.assign(new Error('fixture refusal'),{name:'NotAllowedError'});
  };
  vm.runInNewContext(source,{window,URLSearchParams,setTimeout,clearTimeout,isSecureContext:true,
    location:{search:'?capture=1'},document:{querySelector:()=>button,hasFocus:()=>true},
    navigator:{userActivation:{isActive:true},mediaDevices:{getUserMedia:request,getDisplayMedia:request}}});
  return {window,button,calls,stops:()=>stops};
}
const denied=fixture();
for(let i=0;i<3;++i)await denied.button.onclick({isTrusted:true});
assert.deepEqual(JSON.parse(JSON.stringify(denied.calls)),[{audio:true},{video:true},{video:true}]);
for(const row of denied.window.captureProbe().requests){
  assert.equal(row.outcome,'denied');assert.equal(row.error,'NotAllowedError');
  assert.equal(row.trusted,true);assert.equal(row.activated,true);
}
assert.equal(denied.stops(),0);
const granted=fixture(true);
await granted.button.onclick({isTrusted:true});
assert.equal(granted.window.captureProbe().requests[0].outcome,'granted');
assert.equal(granted.stops(),1,'An unexpected grant must immediately stop every track');
console.log('Capture fixture: independent activations, explicit outcomes and immediate unexpected-track stop passed');

const consentHtml=readFileSync(new URL('./fixtures/capture-consent.html',import.meta.url),'utf8');
const consentSource=[...consentHtml.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
async function consentFixture(grant=false,child=false){
  const controls=Object.fromEntries(['audio','video'].map((name,index)=>[name,{
    getBoundingClientRect:()=>({toJSON:()=>({x:20+230*index,y:16,width:210,height:40})})
  }]));
  const frame={isConnected:false,getBoundingClientRect:()=>({toJSON:()=>({x:20,y:72,width:500,height:130})}),
    remove(){this.isConnected=false;},contentWindow:{}};
  const window={},calls=[],events=[],messages=[];let stopped=0;
  const context={window,URLSearchParams,isSecureContext:true,
    location:{search:child?'?child=1':'',origin:child?'http://localhost:49153':'http://127.0.0.1:49153'},
    parent:{postMessage:(...message)=>messages.push(message)},
    addEventListener:(name,callback)=>events.push([name,callback]),
    document:{getElementById:id=>controls[id],createElement:()=>frame,body:{append:()=>{frame.isConnected=true;}}},
    navigator:{userActivation:{isActive:false},mediaDevices:{getUserMedia:async constraints=>{
      calls.push(constraints);
      if(grant)return {getTracks:()=>[{stop:()=>++stopped},{stop:()=>++stopped}]};
      throw Object.assign(new Error('probe refusal'),{name:'NotAllowedError'});
    }}}
  };
  vm.runInNewContext(consentSource,context);
  await new Promise(resolve=>setImmediate(resolve));
  return {window,controls,frame,calls,events,messages,context,stopped:()=>stopped,
    read:()=>JSON.parse(JSON.stringify(window.captureConsentProbe()))};
}
const consent=await consentFixture();
assert.equal(consent.read().ready,true);assert.equal(consent.calls.length,1);
consent.controls.audio.onclick({isTrusted:false});assert.equal(consent.calls.length,1);
consent.context.navigator.userActivation.isActive=true;
consent.controls.audio.onclick({isTrusted:true});await new Promise(resolve=>setImmediate(resolve));
assert.equal(consent.read().requests[1].trusted,true);
assert.equal(consent.read().requests[1].error,'NotAllowedError');
assert.equal(consent.frame.allow,'camera *; microphone *');
const listener=consent.events.find(([name])=>name==='message')[1];
listener({source:{},origin:'http://localhost:49153',data:{kind:'capture-consent-child',value:'spoof'}});
assert.equal(consent.read().child,null);
assert.equal(consent.window.removeCaptureConsentFrame(),true);
assert.equal(consent.window.removeCaptureConsentFrame(),false);
const unexpected=await consentFixture(true);
assert.equal(unexpected.read().requests[0].granted,true);assert.equal(unexpected.stopped(),2);
const child=await consentFixture(false,true);
assert.equal(child.calls.length,0);assert.equal(child.messages.length,1);
assert.equal(child.messages[0][1],'http://127.0.0.1:49153');
console.log('Consent fixture: no synthetic activation, isolated child channel and immediate unexpected-track stop passed');

const cameraHtml=readFileSync(new URL('./fixtures/capture-camera.html',import.meta.url),'utf8');
const cameraSource=[...cameraHtml.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
async function cameraFixture(grant=true,processorFailure=false){
  const window={},button={getBoundingClientRect:()=>({toJSON:()=>({x:24,y:20,width:240,height:48})})};
  const calls=[],timers=[];let stopped=0,closed=0,cancelled=0,pending=null,index=0;
  const track={kind:'video',readyState:'live',stop(){++stopped;this.readyState='ended';},
    getSettings:()=>({width:960,height:720,frameRate:30})};
  const reader={read:()=>++index<=3?Promise.resolve({value:{codedWidth:960,codedHeight:720,timestamp:index*33333,
    close:()=>++closed},done:false}):new Promise(resolve=>pending=resolve),
    cancel:async()=>{++cancelled;if(pending)pending({done:true});}};
  class Processor{constructor(){if(processorFailure)throw new Error('processor unavailable');this.readable={getReader:()=>reader};}}
  vm.runInNewContext(cameraSource,{window,document:{querySelector:()=>button},MediaStreamTrackProcessor:Processor,
    setTimeout:(callback,ms)=>{timers.push([callback,ms]);return timers.length;},clearTimeout:()=>{},
    navigator:{userActivation:{isActive:true},mediaDevices:{getUserMedia:async constraints=>{
      calls.push(constraints);if(!grant)throw Object.assign(new Error('denied'),{name:'NotAllowedError'});
      return {getTracks:()=>[track],getVideoTracks:()=>[track]};
    }}}});
  const read=()=>JSON.parse(JSON.stringify(window.captureCameraProbe()));
  button.onclick({isTrusted:false});assert.equal(calls.length,0);
  await button.onclick({isTrusted:true});await new Promise(resolve=>setImmediate(resolve));
  return {window,read,track,timers,closed:()=>closed,stopped:()=>stopped,cancelled:()=>cancelled};
}
const camera=await cameraFixture();
assert.equal(camera.read().requests[0].outcome,'live');assert.equal(camera.read().frames,3);
assert.equal(camera.closed(),3,'Every received VideoFrame must be closed, not retained');
camera.track.readyState='ended';camera.track.onended();
assert.equal(camera.cancelled(),1);assert.equal(camera.read().ended,1);assert.equal(camera.read().autoStopped,0);
const guarded=await cameraFixture();assert.equal(guarded.timers[0][1],10000);
guarded.timers[0][0]();assert.equal(guarded.stopped(),1);assert.equal(guarded.read().autoStopped,1);
const broken=await cameraFixture(true,true);assert.equal(broken.stopped(),1);assert.equal(broken.read().requests[0].outcome,'denied');
const refused=await cameraFixture(false);assert.equal(refused.read().frames,0);assert.equal(refused.read().requests[0].error,'NotAllowedError');
console.log('Camera fixture: trusted activation, frame close, bounded guard and failed-consumer track stop passed');

const avHtml=readFileSync(new URL('./fixtures/capture-av.html',import.meta.url),'utf8');
const avSource=[...avHtml.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
async function avFixture(grant=true,processorFailure=false,size=[960,720]){
  const window={},calls=[],timers=[],controls=Object.fromEntries(['start','audio','video'].map(name=>[name,{
    getBoundingClientRect:()=>({toJSON:()=>({x:24,y:20,width:210,height:48})})
  }]));
  let closed=0,cancelled=0,index=0,pending=null,processor=null;
  const tracks=['audio','video'].map(kind=>({kind,readyState:'live',stop(){this.readyState='ended';},
    getSettings:()=>kind==='audio'?{sampleRate:48000,channelCount:2}:{width:960,height:720,frameRate:30}}));
  const stream={getTracks:()=>tracks,getAudioTracks:()=>[tracks[0]],getVideoTracks:()=>[tracks[1]]};
  const reader={read:()=>++index<=3?Promise.resolve({value:{codedWidth:960,codedHeight:720,close:()=>++closed},done:false}):
    new Promise(resolve=>pending=resolve),cancel:async()=>{++cancelled;if(pending)pending({done:true});}};
  class Processor{constructor(){if(processorFailure)throw new Error('no processor');this.readable={getReader:()=>reader};}}
  class Audio{constructor(){this.state='running';this.destination={};}async resume(){}async close(){this.state='closed';}
    createMediaStreamSource(){return {connect(){}};}
    createScriptProcessor(){return processor={disconnect(){},connect(){},onaudioprocess:null};}}
  vm.runInNewContext(avSource,{window,document:{querySelector:name=>controls[name.slice(1)]},AudioContext:Audio,
    MediaStreamTrackProcessor:Processor,setTimeout:(callback,ms)=>{timers.push([callback,ms]);return timers.length;},
    clearTimeout:()=>{},navigator:{userActivation:{isActive:true},mediaDevices:{getUserMedia:async constraints=>{
      calls.push(constraints);if(!grant)throw Object.assign(new Error('denied'),{name:'NotAllowedError'});return stream;
    }}}});
  assert.equal(window.configureCaptureAV(1280,720),false,'Do not silently test an unmeasured camera format');
  assert.equal(window.configureCaptureAV(...size),true);
  controls.start.onclick({isTrusted:false});assert.equal(calls.length,0);
  await controls.start.onclick({isTrusted:true});await new Promise(resolve=>setImmediate(resolve));
  assert.equal(window.configureCaptureAV(...size),false,'Cannot change constraints after requesting capture');
  return {read:()=>JSON.parse(JSON.stringify(window.captureAVProbe())),controls,tracks,timers,calls,
    closed:()=>closed,cancelled:()=>cancelled,audio:()=>processor?.onaudioprocess?.({inputBuffer:{length:1024}})};
}
const av=await avFixture();assert.equal(av.read().requests[0].outcome,'live');assert.equal(av.closed(),3);
av.audio();assert.equal(av.read().audioFrames,1024);
av.controls.audio.onclick({isTrusted:true});assert.equal(av.tracks[0].readyState,'ended');
assert.equal(av.tracks[1].readyState,'live');assert.equal(av.cancelled(),0,'Mic stop must not cancel the video reader');
av.controls.video.onclick({isTrusted:true});assert.equal(av.cancelled(),1);
const videoFirst=await avFixture();videoFirst.controls.video.onclick({isTrusted:true});videoFirst.audio();
assert.equal(videoFirst.read().tracks.audio,'live');assert.equal(videoFirst.read().audioFrames,1024);
videoFirst.controls.audio.onclick({isTrusted:true});
const avGuard=await avFixture();assert.equal(avGuard.timers[0][1],12000);avGuard.timers[0][0]();
assert.deepEqual(avGuard.read().tracks,{audio:'ended',video:'ended'});assert.equal(avGuard.read().autoStopped,1);
const avBroken=await avFixture(true,true);assert.deepEqual(avBroken.read().tracks,{audio:'ended',video:'ended'});
assert.equal(avBroken.read().requests[0].outcome,'denied');
const avDenied=await avFixture(false);assert.equal(avDenied.read().requests[0].error,'NotAllowedError');
const y07AV=await avFixture(true,false,[3264,2448]);
assert.equal(y07AV.calls[0].video.width.exact,3264);assert.equal(y07AV.calls[0].video.height.exact,2448);
const orangeAV=await avFixture(true,false,[2592,1944]);
assert.equal(orangeAV.calls[0].video.width.exact,2592);assert.equal(orangeAV.calls[0].video.height.exact,1944);
y07AV.controls.audio.onclick({isTrusted:true});y07AV.controls.video.onclick({isTrusted:true});
console.log('AV fixture: no synthetic activation, independent stops, immediate VideoFrame close and bounded failure cleanup passed');

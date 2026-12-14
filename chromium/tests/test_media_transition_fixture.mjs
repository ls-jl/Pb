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

const html=readFileSync(new URL('./fixtures/media-seat.html',import.meta.url),'utf8');
const source=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
function fixture(search,bindings=()=>({})){
  const window={},button={remove(){}},callbacks=new Map(),listeners={},globalListeners={},timers=[];
  let serial=0,cancelled=0,loads=0;
  const video={currentTime:3,duration:30,paused:false,ended:false,seeking:false,videoWidth:1280,videoHeight:720,
    seekable:{length:1,start:()=>0,end:()=>30},
    requestVideoFrameCallback(callback){const id=++serial;callbacks.set(id,callback);return id;},
    cancelVideoFrameCallback(id){assert(callbacks.delete(id));cancelled++;},
    addEventListener(name,callback){listeners[name]=callback;},
    getVideoPlaybackQuality(){return {totalVideoFrames:1,droppedVideoFrames:0};},
    pause(){this.paused=true;},async play(){this.paused=false;},
    removeAttribute(name){assert.equal(name,'src');delete this.src;},load(){loads++;this.currentTime=0;}};
  vm.runInNewContext(source,{window,URLSearchParams,location:{search},
    document:{querySelector:name=>name==='video'?video:name==='button'?button:{getContext:()=>({fillRect(){}})}},
    setTimeout:(_callback,delay)=>{timers.push(delay);return timers.length;},clearTimeout(){},clearInterval(){},
    addEventListener(name,callback,options){globalListeners[name]={callback,options};},
    ...bindings({video,button})});
  return {window,video,button,callbacks,listeners,globalListeners,timers,cancelled:()=>cancelled,loads:()=>loads};
}
const ordinary=fixture('?mode=local');
assert.equal(ordinary.window.mediaResult().limitMs,40000);
const mixer=fixture('?mode=webrtc&audio=mix');
assert.equal(mixer.window.mediaResult().limitMs,90000);
assert.equal(mixer.window.mediaResult().audioMixerTrial,true);
assert.equal(ordinary.window.mediaResult().homeDiagnostic,false);
assert.equal(fixture('?mode=webrtc').window.mediaResult().limitMs,40000);
const home=fixture('?mode=webrtc&home=1');
assert.equal(home.window.mediaResult().limitMs,90000);
assert.equal(home.window.mediaResult().homeDiagnostic,true);
assert.equal(home.window.mediaResult().finished,false);
assert.equal(home.window.mediaResult().started,false);
for(const query of ['?mode=local&home=1','?mode=webrtc&home=0','?mode=webrtc&home=']){
  assert.throws(()=>fixture(query),/Explicit RTC Home fixture required/);
}
assert.equal(ordinary.window.mediaResult().inputAudit,false);
assert.equal(ordinary.globalListeners.touchstart,undefined);
const audit=fixture('?mode=webrtc&audio=mix&inputaudit=1');
assert.equal(audit.window.mediaResult().inputAudit,true);
for(const name of ['pointerdown','pointerup','pointermove','touchstart','touchmove','touchend','click']){
  const {callback,options}=audit.globalListeners[name];
  assert.equal(options.capture,true);assert.equal(options.passive,true);
  callback({isTrusted:false});
  assert.equal(audit.window.mediaResult().inputEvents,0);
}
audit.globalListeners.click.callback({isTrusted:true});
assert.equal(audit.window.mediaResult().inputEvents,1);
assert.throws(()=>fixture('?mode=local&audio=mix'),/RTC mixer workload/);
assert.throws(()=>ordinary.window.mediaFrameIntervals(),/Explicit/);
const timed=fixture('?mode=local&color=1');
for(let index=0;index<2200;index++){
  const [id,callback]=timed.callbacks.entries().next().value;
  timed.callbacks.delete(id);callback(index*1000/30);
}
assert.equal(timed.window.mediaFrameIntervals().intervals_ms.length,2048);
assert.equal(timed.window.mediaFrameIntervals().overflow,true);
assert.equal(ordinary.window.mediaTransition,undefined);
assert.throws(()=>fixture('?mode=webrtc&transitions=1'),/require local/);
const test=fixture('?mode=local&transitions=1');
await assert.rejects(test.window.mediaTransition('pause'),/Inactive/);
await test.button.onclick({isTrusted:true});
assert.equal(test.timers[0],90000);
await test.window.mediaTransition('pause');assert.equal(test.video.paused,true);
await test.window.mediaTransition('play');assert.equal(test.video.paused,false);
await test.window.mediaTransition('seek_end');assert.equal(test.video.currentTime,28.5);
test.listeners.seeked();test.listeners.ended();
await test.window.mediaTransition('replay');assert.equal(test.video.currentTime,0);
const stale=[...test.callbacks.values()][0];
await test.window.mediaTransition('reload');
assert.equal(test.loads(),1);assert.equal(test.cancelled(),1);assert.equal(test.callbacks.size,1);
stale();
assert.equal(test.window.mediaResult().frames,0,'Old source callback must not count or rearm');
assert.equal(test.callbacks.size,1);
const state=test.window.mediaResult();
assert.equal(state.sourceEpoch,1);assert.equal(state.seekedEvents,1);assert.equal(state.endedEvents,1);
await assert.rejects(test.window.mediaTransition('unknown'),/Unknown/);
assert.equal(ordinary.window.mediaResult().rtc,null);
const peers=[];
const stream=()=>({getVideoTracks:()=>[{}],getTracks:()=>[]});
class Peer{
  constructor(){this.connectionState='new';this.iceConnectionState='new';this.iceGatheringState='new';peers.push(this);}
  addTransceiver(){return {setCodecPreferences(codecs){assert.equal(codecs[0].mimeType,'video/H264');}};}
  addTrack(){}
  createDataChannel(){return {};}
  async createOffer(){return {type:'offer'};}
  async createAnswer(){return {type:'answer'};}
  async setLocalDescription(){this.iceGatheringState='gathering';}
  async setRemoteDescription(value){this.remoteDescription=value;}
  async addIceCandidate(){}
  close(){this.connectionState='closed';}
}
const rtc=fixture('?mode=webrtc',({video,button})=>({
  document:{querySelector:name=>name==='video'?video:name==='button'?button:
    {getContext:()=>({fillRect(){}}),captureStream:stream}},
  RTCPeerConnection:Peer,RTCRtpSender:{getCapabilities:()=>({codecs:[{mimeType:'video/H264'}]})},
  MediaStream:class{addTrack(){}},setInterval(){return 1;},
  AudioContext:class{
    state='running';destination={};
    async resume(){}
    createMediaStreamDestination(){return {stream:stream()};}
    createGain(){return {gain:{value:0},connect(node){return node;}};}
    createOscillator(){return {frequency:{value:0},connect(node){return node;},start(){}};}
    createAnalyser(){return {};}
  }}));
assert.equal(rtc.window.mediaResult().rtc.peers.length,0);
await rtc.button.onclick({isTrusted:true});
assert.equal(rtc.window.mediaResult().phase,'running');
assert.equal(rtc.window.mediaResult().rtc.peers[0].gathering,'gathering');
assert.equal(rtc.window.mediaResult().rtc.candidates[0],0);
peers[0].onicecandidate({candidate:{candidate:'private-ip-must-not-be-recorded'}});
peers[1].onicecandidate({candidate:null});
peers[1].iceGatheringState='complete';
for(let index=0;index<20;index++)peers[0].onicecandidateerror({errorCode:701,url:'private-server'});
const network=rtc.window.mediaResult().rtc;
assert.deepEqual([...network.candidates],[1,0]);
assert.deepEqual([...network.completed],[false,true]);
assert.equal(network.peers[1].gathering,'complete');
assert.equal(network.errors.length,8);
assert(!JSON.stringify(network).includes('private'));
network.candidates[0]=999;network.errors.push({code:0});
assert.equal(rtc.window.mediaResult().rtc.candidates[0],1);
assert.equal(rtc.window.mediaResult().rtc.errors.length,8);
console.log('Synthetic media transition fixture: explicit activation, bounded timer, seek/reload and single frame callback passed');

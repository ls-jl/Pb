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
const source=readFileSync(new URL('./fixtures/capture-encode.js',import.meta.url),'utf8');
async function fixture({supported=true,pending=false,rtc=false}={}){
  const calls=[],timers=[],window={},events={},recorders=[],peers=[];
  const tracks=['audio','video'].map(kind=>({kind,readyState:'live',stop(){this.readyState='ended';},
    getSettings:()=>kind==='audio'?{sampleRate:48000,channelCount:2}:{width:3264,height:2448,frameRate:30},
    async applyConstraints(value){calls.push(['constraints',value]);}}));
  const stream={getTracks:()=>tracks,getVideoTracks:()=>[tracks[1]],getAudioTracks:()=>[tracks[0]]};
  let accept;
  class Recorder{
    static isTypeSupported(){return supported;}
    constructor(stream,options){this.state='inactive';this.mimeType=options.mimeType;recorders.push(this);}
    start(time){this.state='recording';calls.push(['record',time]);}
    stop(){this.state='inactive';calls.push(['stop']);this.onstop?.();}
  }
  class Peer{
    constructor(){peers.push(this);this.connectionState='connected';}
    createDataChannel(){
      const channel={readyState:'connecting',send(data){calls.push(['send',data]);remote.onmessage?.({data});}};
      const remote={send(data){channel.onmessage?.({data});}};
      this.channel=channel;peers[1].ondatachannel({channel:remote});return channel;
    }
    addTransceiver(){return {setCodecPreferences(){}};}
    addTrack(){}
    async createOffer(){return {type:'offer'};}
    async createAnswer(){return {type:'answer'};}
    async setLocalDescription(value){this.localDescription=value;}
    async setRemoteDescription(value){this.remoteDescription=value;}
    async getStats(){return new Map();}
    close(){this.connectionState='closed';}
  }
  const start={onclick:()=>calls.push(['normal']),getBoundingClientRect:()=>({toJSON:()=>({x:0,y:0,width:40,height:40})})};
  vm.runInNewContext(source,{window,document:{querySelector:()=>start},
    navigator:{mediaDevices:{getUserMedia:async constraints=>{
      calls.push(['gum',constraints]);return pending?new Promise(resolve=>accept=resolve):stream;
    }}},MediaRecorder:Recorder,RTCRtpSender:{getCapabilities:()=>({codecs:rtc?[{mimeType:'video/H264'}]:[]})},
    RTCPeerConnection:Peer,
    addEventListener:(name,callback)=>events[name]=callback,
    setTimeout:(callback,ms)=>{timers.push([callback,ms]);return timers.length;},
    clearTimeout(){},setInterval(){if(!rtc)throw Error('No RTC mock');return 1;},clearInterval(){}});
  return {window,start,tracks,stream,calls,timers,recorders,events,peers,accept:()=>accept(stream),
    read:()=>JSON.parse(JSON.stringify(window.captureEncodingProbe()))};
}
const plain=await fixture();plain.start.onclick({isTrusted:true});assert.deepEqual(plain.calls,[['normal']]);
for(const [width,height] of [[960,720],[2592,1944],[3264,2448]]){
  const h=await fixture();
  assert.equal(h.window.configureCaptureEncoding('record','vp8',width,height),true,
    'Admit the independently queried native format without setting the camera format');
  await h.start.onclick({isTrusted:true});
  assert.equal(h.calls.find(call=>call[0]==='gum')[1].video.width.exact,width);
  assert.equal(h.calls.find(call=>call[0]==='gum')[1].video.height.exact,height);
  h.events.pagehide();assert(h.tracks.every(track=>track.readyState==='ended'));
}
for(const [mode,codec,width,height] of [['other','vp8',3264,2448],['record','h265',3264,2448],['record','vp8',1280,720]]){
  const value=await fixture();assert.equal(value.window.configureCaptureEncoding(mode,codec,width,height),false);
  assert.equal(value.calls.length,0);
}
const refused=await fixture({supported:false});
assert.equal(refused.window.configureCaptureEncoding('record','h264',3264,2448),true);
await refused.start.onclick({isTrusted:true});assert.equal(refused.read().phase,'unsupported');
assert.equal(refused.calls.length,0);assert.equal(refused.timers.length,0);
const late=await fixture({pending:true});late.window.configureCaptureEncoding('record','vp8',3264,2448);
const request=late.start.onclick({isTrusted:true});late.events.pagehide();late.accept();await request;
assert(late.tracks.every(track=>track.readyState==='ended'));assert.equal(late.recorders.length,0);
const active=await fixture();active.window.configureCaptureEncoding('record','vp8',3264,2448);
active.start.onclick({isTrusted:false});assert.equal(active.calls.length,0);
await active.start.onclick({isTrusted:true});assert.equal(active.read().phase,'live');
assert.equal(active.calls.filter(call=>call[0]==='gum').length,1);
assert.equal(active.calls.find(call=>call[0]==='constraints')[1].width.max,640);
assert.equal(active.calls.find(call=>call[0]==='constraints')[1].frameRate.max,10);
await active.start.onclick({isTrusted:true});assert.equal(active.calls.filter(call=>call[0]==='gum').length,1);
active.recorders[0].ondataavailable({data:{size:9*1024*1024}});
assert.equal(active.read().phase,'failed');assert(active.tracks.every(track=>track.readyState==='ended'));
assert.equal(active.calls.filter(call=>call[0]==='stop').length,1);
const ended=await fixture();ended.window.configureCaptureEncoding('record','vp8',3264,2448);
await ended.start.onclick({isTrusted:true});ended.recorders[0].onstop=()=>{};
ended.tracks[0].readyState='ended';ended.tracks[0].onended();
assert.equal(ended.calls.filter(call=>call[0]==='stop').length,0,'One ended track must not stop the remaining recorder input');
ended.tracks[1].readyState='ended';ended.tracks[1].onended();
assert.equal(ended.calls.filter(call=>call[0]==='stop').length,1);
assert.equal(ended.read().recorderStopReason,'native-source-ended');
const guarded=await fixture();guarded.window.configureCaptureEncoding('record','vp8',3264,2448);
await guarded.start.onclick({isTrusted:true});assert.equal(guarded.timers[0][1],20000);
guarded.timers[0][0]();assert.equal(guarded.read().guardFired,true);
assert(guarded.tracks.every(track=>track.readyState==='ended'));
for(const [mode,codec,seconds] of [['record','h264',60],['rtc','vp8',900],['rtc','h264',61],
    ['rtc','h264','60'],['rtc','h264',Infinity]]){
  const h=await fixture();assert.equal(h.window.configureCaptureEncoding(mode,codec,960,720,'explicit',seconds),false);
  assert.equal(h.calls.length,0);
}
for(const seconds of [60,900]){
  const h=await fixture({rtc:true});assert(h.window.configureCaptureEncoding('rtc','h264',3264,2448,'explicit',seconds));
  await h.start.onclick({isTrusted:true});assert.equal(h.read().phase,'live');
  assert.equal(h.timers[0][1],(seconds+30)*1000);assert.equal(h.window.pingCaptureChannel(),0);
  h.peers[0].channel.readyState='open';h.peers[0].channel.onopen();
  assert.equal(h.read().sent,8);assert.equal(h.read().received,8);assert.equal(h.read().echoed,8);
  assert.equal(h.window.pingCaptureChannel(),9);assert.equal(h.read().echoed,9);
  h.peers[0].channel.onmessage({data:'capture-1'});
  assert.equal(h.read().phase,'failed');assert(h.tracks.every(track=>track.readyState==='ended'));
  assert.equal(h.window.pingCaptureChannel(),0);
}
console.log('Capture encoding fixture: no fake source, physical activation, late-open cancellation, bounded chunks and emergency cleanup passed');

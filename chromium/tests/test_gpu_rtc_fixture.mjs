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
import fs from 'node:fs';
import vm from 'node:vm';

const source=fs.readFileSync(new URL('./fixtures/gpu-recovery-rtc.js',import.meta.url),'utf8');
function fixture(){
  const session='a'.repeat(32),window={},intervals=new Map(),peers=[];let clock=0,closed=0;
  const sourceNode={connect(){},disconnect(){}},processor={connect(){},disconnect(){}};
  const audio={state:'suspended',destination:{},resume(){this.state='running';return Promise.resolve();},
    close(){this.state='closed';++closed;return Promise.resolve();},
    createScriptProcessor:()=>processor,createMediaStreamSource:()=>sourceNode};
  const video={style:{},paused:true,videoWidth:640,load(){},pause(){this.paused=true;},
    play(){this.paused=false;return Promise.resolve();},requestVideoFrameCallback(){return 1;},cancelVideoFrameCallback(){}};
  class Stream{constructor(tracks=[]){this.tracks=tracks;}addTrack(track){this.tracks.push(track);}getTracks(){return this.tracks;}}
  class Peer{
    constructor(){this.connectionState='new';this.closed=0;peers.push(this);}
    async setRemoteDescription(value){this.remoteDescription=value;}
    async createAnswer(){return {type:'answer',sdp:'owned-answer'};}
    async setLocalDescription(value){this.localDescription=value;}
    async addIceCandidate(value){this.ice=value;}
    async getStats(){return new Map([['v',{mimeType:'video/H264'}],['a',{mimeType:'audio/opus'}],
      ['video',{type:'inbound-rtp',kind:'video',codecId:'v',framesDecoded:8,frameWidth:640,frameHeight:360}],
      ['audio',{type:'inbound-rtp',kind:'audio',codecId:'a',packetsReceived:100}]]);}
    close(){++this.closed;}
  }
  const context=vm.createContext({window,URLSearchParams,location:{search:'?rtc='+session},
    document:{createElement:name=>{assert.equal(name,'video');return video;},body:{append(){}}},
    RTCPeerConnection:Peer,MediaStream:Stream,AudioContext:function(){return audio;},
    MediaStreamTrackProcessor:class{constructor(){this.readable={getReader:()=>({read:()=>new Promise(()=>{}),cancel:()=>Promise.resolve()})};}},
    setInterval:fn=>{intervals.set(++clock,fn);return clock;},clearInterval:id=>intervals.delete(id)});
  vm.runInContext(source,context);
  return {window,session,peers,video,audio,processor,intervals,closed:()=>closed,
    read:()=>JSON.parse(JSON.stringify(window.gpuRtcProbe()))};
}
const live=fixture();
assert.equal(live.window.startGpuRtc({isTrusted:false}),false);assert.equal(live.peers.length,0);
assert.equal(live.window.startGpuRtc({isTrusted:true}),true);
assert.equal(live.window.startGpuRtc({isTrusted:true}),false);assert.equal(live.peers.length,1);
const peer=live.peers[0];
await assert.rejects(live.window.applyGpuRtcOffer('b'.repeat(32),'offer'),/Stale/);
assert.equal(live.read().offers,0);
const answer=await live.window.applyGpuRtcOffer(live.session,'offer');assert.equal(answer.type,'answer');
await assert.rejects(live.window.applyGpuRtcOffer(live.session,'again'),/Stale/);
await live.window.addGpuRtcIce(live.session,0,'candidate');assert.equal(peer.ice.candidate,'candidate');
let echoes=[];const channel={label:'pen-h264-'+live.session,send:value=>echoes.push(value)};
peer.ondatachannel({channel});for(let index=0;index<16;index++)channel.onmessage({data:live.session+':'+index});
assert.equal(live.read().received,16);assert.equal(echoes.length,16);assert.equal(live.read().error,'');
for(const value of ['failed','connecting','connected']){peer.connectionState=value;peer.onconnectionstatechange();}
assert.equal(live.read().error,'');assert.deepEqual(live.read().connectionHistory,['failed','connecting','connected']);
peer.ontrack({track:{kind:'video',id:'v',stop(){}}});
peer.ontrack({track:{kind:'audio',id:'a',stop(){}}});
assert.equal(live.read().heldAudioSource,true);assert.equal(live.read().tracks.length,2);
live.processor.onaudioprocess({inputBuffer:{length:32,getChannelData:()=>new Float32Array(32).fill(.1)}});
assert.equal(live.read().audioFrames,32);assert.ok(live.read().audioEnergy>0);
await live.intervals.values().next().value();assert.equal(live.read().video.codec,'video/H264');
assert.equal(live.read().audio.codec,'audio/opus');
assert.equal(await live.window.stopGpuRtc(),true);assert.equal(await live.window.stopGpuRtc(),true);
assert.equal(peer.closed,1);assert.equal(live.closed(),1);assert.equal(live.intervals.size,0);
assert.equal(live.read().heldAudioSource,false);assert.equal(live.read().stopped,true);
assert.equal(live.window.startGpuRtc({isTrusted:true}),false);
await assert.rejects(live.window.addGpuRtcIce(live.session,0,'late'),/Stale/);
const wrong=fixture();wrong.window.startGpuRtc({isTrusted:true});
wrong.peers[0].ondatachannel({channel:{label:'foreign'}});assert.equal(wrong.read().error,'Wrong data channel');
await wrong.window.stopGpuRtc();
console.log('Actual RTC fixture: one trusted peer, session-bound offer/ICE, sixteen ordered echoes, retained audio graph and idempotent close passed');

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

const source=readFileSync(new URL('./fixtures/hevc-seat.html',import.meta.url),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
function harness() {
  const window={},events={},peers=[],intervals=new Map(),audio=[];
  const button={getBoundingClientRect:()=>({toJSON:()=>({x:0,y:0,width:100,height:48})})};
  const video={play:async()=>{},pause(){},load(){},removeAttribute(){}};
  class Peer {
    constructor(){peers.push(this);this.connectionState='new';}
    async setRemoteDescription(value){this.remoteDescription=value;}
    async createAnswer(){return {type:'answer',sdp:'v=0\r\n'};}
    async setLocalDescription(value){this.localDescription=value;}
    async addIceCandidate(value){this.lastIce=value;}
    async getStats(){return new Map();}
    close(){this.closed=true;}
  }
  class Stream {constructor(tracks=[]){this.tracks=tracks;}addTrack(track){this.tracks.push(track);}}
  class Audio {
    constructor(){audio.push(this);this.state='running';}
    async resume(){this.state='running';}
    async suspend(){this.state='suspended';}
    createScriptProcessor(){return this.processor={connect(){},disconnect(){this.disconnected=true;}};}
    createMediaStreamSource(){
      this.sourceCount=(this.sourceCount||0)+1;
      return {connect(){},disconnect(){}};
    }
    async close(){this.state='closed';}
  }
  vm.runInNewContext(source,{window,document:{querySelector:name=>name==='#start'?button:video},
    RTCPeerConnection:Peer,MediaStream:Stream,AudioContext:Audio,
    setInterval:fn=>{const id=intervals.size+1;intervals.set(id,fn);return id;},
    clearInterval:id=>intervals.delete(id),addEventListener:(name,fn)=>{events[name]=fn;}});
  return {window,button,video,peers,events,intervals,audio};
}

{
  const h=harness(),id='a'.repeat(32);
  assert.equal(h.window.configureHEVC('rtc','invalid'),false);
  assert.equal(h.window.configureHEVC('rtc',id,'unknown'),false);
  assert.equal(h.window.configureHEVC('rtc',id),true);
  await h.button.onclick({isTrusted:false});assert.equal(h.peers.length,0);
  await h.button.onclick({isTrusted:true});assert.equal(h.peers.length,1);
  await h.button.onclick({isTrusted:true});assert.equal(h.peers.length,1);
  assert.equal(h.window.configureHEVC('local'),false);
  await assert.rejects(h.window.applyHEVCOffer('b'.repeat(32),'v=0'),/StaleRtcOffer/);
  assert.equal(await h.window.addHEVCHostIce('b'.repeat(32),0,'ice'),false);
  assert.equal((await h.window.applyHEVCOffer(id,'v=0')).type,'answer');
  assert.equal(await h.window.addHEVCHostIce(id,0,'ice'),true);
  assert.equal(h.peers[0].lastIce.candidate,'ice');
  const channel={label:'pen-hevc-'+id,sent:[],send(value){this.sent.push(value);}};
  h.peers[0].ondatachannel({channel});
  for(let i=0;i<8;++i)channel.onmessage({data:id+':'+i});
  assert.equal(h.window.hevcProbe().received,8);assert.equal(channel.sent.length,8);
  const audioTrack={kind:'audio',enabled:true,muted:false,readyState:'live'};
  h.peers[0].ontrack({track:audioTrack});
  assert.equal(h.video.srcObject.tracks[0],audioTrack);assert.equal(h.video.muted,false);
  h.audio[0].processor.onaudioprocess({inputBuffer:{length:1024,getChannelData:()=>Float32Array.from({length:1024},()=>.1)}});
  assert.equal(h.window.hevcProbe().decodedAudioFrames,1024);
  assert(h.window.hevcProbe().audioEnergy>0);
  const lateData=channel.onmessage,lateConnection=h.peers[0].onconnectionstatechange;
  h.events.pagehide();assert.equal(h.peers[0].closed,true);
  assert.equal(h.intervals.size,0);assert.equal(h.audio[0].state,'closed');
  lateData({data:'wrong'});h.peers[0].connectionState='failed';lateConnection();
  assert.equal(h.window.hevcProbe().error,'');assert.equal(h.window.hevcProbe().received,8);
  assert.equal(await h.window.addHEVCHostIce(id,0,'late'),false);
}
{
  const h=harness(),id='c'.repeat(32);
  h.window.configureHEVC('rtc',id,'web-audio');await h.button.onclick({isTrusted:true});
  h.peers[0].ontrack({track:{kind:'audio',readyState:'live'}});
  assert.equal(h.video.srcObject.tracks.length,0);assert.equal(h.video.muted,true);
  await assert.rejects(h.window.controlHEVCAudio('wrong','close'),/InvalidAudioControl/);
  await assert.rejects(h.window.controlHEVCAudio(id,'unknown'),/InvalidAudioControl/);
  assert.equal((await h.window.controlHEVCAudio(id,'retain')).held,true);
  assert.equal(h.audio[0].sourceCount,1,'Retain must keep the connected source, not create an unused second node');
  assert.equal((await h.window.controlHEVCAudio(id,'suspend')).context,'suspended');
  assert.equal((await h.window.controlHEVCAudio(id,'resume')).context,'running');
  assert.equal((await h.window.controlHEVCAudio(id,'close')).context,'closed');
  assert.equal(h.window.hevcProbe().heldSource,true);
  for(let i=0;i<64;++i)h.peers[0].onicecandidate({candidate:{toJSON:()=>({candidate:'ice'})}});
  h.peers[0].onicecandidate({candidate:{toJSON:()=>({candidate:'overflow'})}});
  assert.equal(h.window.hevcProbe().ice.length,64);assert.equal(h.window.hevcProbe().error,'IceCandidateBound');
  h.events.pagehide();
}
console.log('HEVC RTC fixture session, real-button, audio and cleanup checks passed (mock protocol only)');

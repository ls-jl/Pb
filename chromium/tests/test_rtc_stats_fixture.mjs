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

const source=fs.readFileSync(new URL('./fixtures/rtc-stats-iterator.js',import.meta.url),'utf8');
function create(kind,{cached=false}={}) {
  let clock=0,next=0;const timers=new Map(),peers=[],events={};
  const button={remove(){}};
  const context={window:{},document:{querySelector:()=>button},URLSearchParams,
    location:{search:'?kind='+kind},innerWidth:568,innerHeight:1130,performance:{now:()=>clock},addEventListener:(name,fn)=>events[name]=fn,
    setTimeout:(fn,delay)=>{const id=++next;timers.set(id,{fn,due:clock+delay});return id;},clearTimeout:id=>timers.delete(id)};
  class Peer {
    constructor(options){assert.equal(options.iceServers.length,0);peers.push(this);this.connectionState='new';this.calls=0;}
    createDataChannel(){
      const local={close(){},send(data){remote.onmessage({data});}};
      const remote={close(){},send(data){local.onmessage({data});}};
      this.local=local;this.remote=remote;return local;
    }
    async createOffer(){return {type:'offer'};}
    async createAnswer(){return {type:'answer'};}
    async setLocalDescription(value){this.localDescription=value;}
    async setRemoteDescription(value){
      this.remoteDescription=value;
      if(value.type==='answer') {
        for(const peer of peers)peer.connectionState='connected';
        peers[1].ondatachannel({channel:peers[0].remote});
        context.setTimeout(()=>peers[0].local.onopen(),0);
      }
    }
    async addIceCandidate(){throw Error('Fake never generates a candidate');}
    async getStats(){
      this.calls++;const timestamp=cached?1:this.calls*100;
      return new Map([['peer',{id:'peer',type:'peer-connection',timestamp}],
        ['channel',{id:'channel',type:'data-channel',timestamp}],['transport',{id:'transport',type:'transport',timestamp}]]);
    }
    close(){this.connectionState='closed';}
  }
  context.RTCPeerConnection=Peer;vm.runInNewContext(source,context);
  async function drive() {
    for(let i=0;i<5000;i++) {
      await new Promise(resolve=>setImmediate(resolve));
      const phase=context.window.statsIteratorProbe().phase;
      if(phase==='held'||phase==='failed')return;
      const [id,timer]=[...timers].sort((a,b)=>a[1].due-b[1].due)[0];
      timers.delete(id);clock=timer.due;timer.fn();
    }
    throw Error('Unbounded fixture');
  }
  return {button,peers,drive,events,context};
}
for(const kind of ['exhausted','partial']) {
  const run=create(kind),api=run.context.window;
  assert.throws(()=>api.verifyStatsIterators());
  run.button.onclick({isTrusted:true,target:run.button});await run.drive();
  const state=api.statsIteratorProbe();assert.equal(state.phase,'held',state.error);
  assert.equal(state.reports,800);assert.equal(state.held,800);assert.equal(state.mediaCaptureUsed,false);
  assert.deepEqual([...state.uniqueStamps],[400,400]);assert.equal(state.peersClosed,true);
  assert.equal(state.echoed,8);assert(run.peers.every(peer=>peer.connectionState==='closed'&&peer.calls===400));
  assert.equal(api.verifyStatsIterators(),true);assert.equal(api.verifyStatsIterators(),true);
  assert.equal(api.releaseStatsIterators(),true);assert.equal(api.statsIteratorProbe().held,0);
}
{
  const run=create('exhausted',{cached:true});run.button.onclick({isTrusted:true,target:run.button});await run.drive();
  const state=run.context.window.statsIteratorProbe();assert.equal(state.phase,'failed');
  assert.equal(state.error,'missing_or_cached_report');assert.equal(state.held,0);
  assert(run.peers.every(peer=>peer.connectionState==='closed'));
}
{
  const run=create('partial');run.button.onclick({isTrusted:false,target:run.button});
  assert.equal(run.context.window.statsIteratorProbe().error,'untrusted_start');assert.equal(run.peers.length,0);
}
{
  const run=create('partial');run.button.onclick({isTrusted:true,target:run.button});await run.drive();
  run.events.pagehide();assert.equal(run.context.window.statsIteratorProbe().held,0);
  assert.throws(()=>run.context.window.verifyStatsIterators());
}
assert.throws(()=>create('arbitrary'));
console.log('Actual stats fixture: exhausted/partial, fresh snapshots, lookup/order, one trusted start and closed/hidden cleanup passed; mocked RTC is not native memory proof');

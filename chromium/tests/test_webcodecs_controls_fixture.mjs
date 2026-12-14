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
import {readFileSync} from 'node:fs'
import vm from 'node:vm'

const script=readFileSync(new URL('./fixtures/webcodecs-controls.js',import.meta.url),'utf8')
function fixture(fault='') {
  const codecs=new Set(),frames=new Set(),timers=new Map(),configurations=[]
  let timerId=0
  class Frame {
    constructor(data,options) {
      Object.assign(this,options||data)
      if(options){this.displayWidth=options.codedWidth;this.displayHeight=options.codedHeight;this.luma=data[0]}
      this.format=options?'I420':'BGRX';frames.add(this)
    }
    allocationSize(){return 16+128*32}
    async copyTo(data){
      const value=fault==='pixels'?255:Math.round((this.luma-16)*255/219)
      for(let y=0;y<32;y++)for(let x=0;x<32;x++)data.set([value,value,value,255],16+y*128+x*4)
      return [{offset:16,stride:128}]
    }
    close(){assert(frames.delete(this),'Frame closed twice')}
  }
  class Codec {
    constructor(callbacks){this.callbacks=callbacks;this.state='unconfigured';this.pending=[];codecs.add(this)}
    configure(config){this.config={...config};this.state='configured'}
    async flush(){await Promise.all(this.pending);this.pending=[]}
    close(){assert(codecs.delete(this),'Codec closed twice');this.state='closed'}
  }
  class Encoder extends Codec {
    static async isConfigSupported(config){return {supported:fault!=='unsupported',config:{...config}}}
    configure(config){super.configure(config);configurations.push({...config})}
    encode(frame){
      const chunk={timestamp:frame.timestamp+(fault==='timestamp'?1:0),byteLength:fault==='bound'?9*1024**2:128,
        width:frame.displayWidth,height:frame.displayHeight,luma:frame.luma}
      // Deliberately deliver after close too: stale callback gating belongs to the fixture.
      this.pending.push(Promise.resolve().then(()=>this.callbacks.output(chunk)))
    }
  }
  class Decoder extends Codec {
    decode(chunk){
      this.pending.push(Promise.resolve().then(()=>this.callbacks.output(new Frame({timestamp:chunk.timestamp,
        displayWidth:chunk.width+(fault==='dimensions'?2:0),displayHeight:chunk.height,luma:chunk.luma}))))
    }
  }
  const context=vm.createContext({window:{},VideoFrame:Frame,VideoEncoder:Encoder,VideoDecoder:Decoder,
    setTimeout(fn,ms){const id=++timerId;timers.set(id,{fn,ms});return id},clearTimeout(id){timers.delete(id)},
    addEventListener(){}})
  vm.runInContext(script,context)
  return {probe:context.window.penWebCodecsControls,codecs,frames,timers,configurations}
}
async function until(probe,predicate){
  for(let i=0;i<2000;i++){const row=probe.snapshot();if(predicate(row))return row;await Promise.resolve()}
  throw Error('Fixture did not settle')
}
async function drive(f,mode){
  assert.equal(f.probe.start(mode),true);assert.equal(f.probe.start(mode),false)
  for(let step=0;step<4;step++){
    const row=await until(f.probe,value=>value.awaitingAdvance||value.finished)
    assert.equal(row.error,'');assert.equal(row.phases.at(-1).index,step)
    assert.equal(row.phases.at(-1).pixels.length,6)
    assert.equal(f.probe.advance(step+1),false);assert.equal(f.probe.advance(step),true)
  }
  const final=await until(f.probe,value=>value.finished)
  assert.equal(final.completed,true);assert.equal(final.phases.length,4)
  assert.equal(final.phases.reduce((n,p)=>n+p.encoded,0),24)
  assert.equal(final.phases.reduce((n,p)=>n+p.decoded,0),24)
  assert.equal(f.codecs.size,0);assert.equal(f.frames.size,0);assert.equal(f.timers.size,0)
}
const good=fixture();assert.equal(good.probe.start('invalid'),false)
await drive(good,'constant');await drive(good,'variable')
assert.deepEqual(good.configurations.map(c=>[c.width,c.height,c.bitrate,c.bitrateMode]),
  ['constant','variable'].flatMap(mode=>[[640,480,300000],[640,480,600000],[960,720,800000],[640,480,400000]].map(row=>[...row,mode])))
for(const fault of ['timestamp','dimensions','pixels','bound','unsupported']){
  const f=fixture(fault);assert.equal(f.probe.start('constant'),true)
  const result=await until(f.probe,value=>value.finished)
  assert.equal(result.completed,false);assert.notEqual(result.error,'')
  for(let i=0;i<20;i++)await Promise.resolve()
  assert.equal(f.codecs.size,0);assert.equal(f.frames.size,0);assert.equal(f.timers.size,0)
}
const stale=fixture();stale.probe.start('constant');stale.probe.abort();await drive(stale,'variable')
const held=fixture();held.probe.start('constant');await until(held.probe,value=>value.awaitingAdvance)
const timeout=[...held.timers.values()].find(value=>value.ms===8000);assert(timeout);timeout.fn()
await until(held.probe,value=>value.finished)
for(let i=0;i<20;i++)await Promise.resolve()
assert.equal(held.probe.snapshot().error,'ObservationTimeout')
assert.equal(held.codecs.size,0);assert.equal(held.frames.size,0);assert.equal(held.timers.size,0)
console.log('Actual WebCodecs control fixture: CBR/VBR, rate/resize, pixel/identity rejection, close, stale callbacks and timeout; mocked codecs, not hardware.')

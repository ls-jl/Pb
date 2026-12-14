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
const source=readFileSync(new URL('./fixtures/remote-rtc-seat.html',import.meta.url),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1]
function fixture(role='sender',producer='pen',captureSource=''){
  const button={remove(){},getBoundingClientRect:()=>({x:80,y:70,width:240,height:72})},context={fillRect(){},drawImage(){},getImageData(){return {data:[40,40,40,255]}}},
    video={videoWidth:0,videoHeight:0,currentTime:0,paused:true,requestVideoFrameCallback(){return 1},
      pause(){this.paused=true},cancelVideoFrameCallback(){},
      getVideoPlaybackQuality:()=>({totalVideoFrames:0,droppedVideoFrames:0})},canvas={getContext:()=>context}
  let calls=0,resolveCapture;const timers=[],delays=[]
  const scope={window:{},URLSearchParams,location:{search:'?role='+role+'&producer='+producer+'&session='+'a'.repeat(32)+captureSource},
    document:{querySelector:name=>({video,button,canvas})[name]},performance:{now:()=>0},addEventListener(){},
    isSecureContext:true,innerWidth:960,innerHeight:222,
    navigator:{mediaDevices:{getUserMedia(){calls++;return new Promise(resolve=>{resolveCapture=resolve})}}},
    crypto:{randomUUID:()=> '12345678-1234-1234-1234-123456789abc'},RTCPeerConnection:class{close(){}},
    setTimeout(fn,delay){timers.push(fn);delays.push(delay);return timers.length},clearTimeout(){},clearInterval(){},
    setInterval(){throw Error('No automatic sender start')}}
  vm.runInNewContext(source,scope)
  assert.equal(timers.length,0,'No sender may start implicitly in these fixtures')
  return {button,decode:scope.window.decodeRemoteOrdinal,allowed:scope.allowedMessage,state:scope.window.mediaResult,scope,delays,frame:(metadata,now=0)=>scope.frame(now,metadata),
    calls:()=>calls,resolveCapture:stream=>resolveCapture(stream)}
}
const test=fixture();assert.equal(test.state().started,false)
test.button.onclick({isTrusted:false});assert.equal(test.state().started,false)
for(const value of [0,1,42,65535]){
  const pixels=Array.from({length:16},(_,bit)=>{const y=value&(1<<bit)?200:40;return [y,y,y,255]})
  assert.equal(test.decode(pixels),value)
}
for(const pixel of [[100,100,100,255],[200,10,200,255],[40,40,40,0],[40,40,40]]){
  const pixels=Array.from({length:16},()=>[40,40,40,255]);pixels[7]=pixel
  assert.throws(()=>test.decode(pixels),/Invalid ordinal/)
}
assert.throws(()=>test.decode([]),/Incomplete ordinal/)
assert.throws(()=>fixture('sender','unknown'),/Unknown explicit producer/)
assert.equal(fixture('receiver').state().started,false)
assert.throws(()=>fixture('sender','host','&source=capture'),/Unknown explicit capture/)
assert.throws(()=>fixture('sender','pen','&source=unknown'),/Unknown explicit capture/)
assert.throws(()=>fixture('sender','pen','&gpu_loss=1'),/Unknown capture GPU-loss/)
assert.throws(()=>fixture('sender','pen','&source=capture&gpu_loss=0'),/Unknown capture GPU-loss/)
assert.throws(()=>fixture('sender','pen','&source=capture&soak=900'),/Unknown post-fault soak/)
assert.throws(()=>fixture('sender','pen','&source=capture&gpu_loss=1&soak=600'),/Unknown post-fault soak/)
for(const suffix of ['&encoder=software','&source=capture&encoder=native','&source=capture&encoder=software&gpu_loss=1'])
  assert.throws(()=>fixture('sender','pen',suffix),/Unknown software encoder trial/)
assert.equal(fixture('sender','pen','&source=capture&encoder=software').state().softwareEncoderTrial,true)
for(const [suffix,max] of [['&source=capture',7],['&source=capture&gpu_loss=1',8],['&source=capture&gpu_loss=1&soak=900',255]]){
  const h=fixture('sender','pen',suffix)
  assert(h.allowed('remote-'+max));assert(!h.allowed('remote-'+(max+1)))
  for(const value of ['remote-01','remote--1','remote-256',{},null])assert(!h.allowed(value))
}
{
  const h=fixture('sender','pen','&source=capture&gpu_loss=1&soak=900')
  h.button.onclick({isTrusted:true});assert.equal(h.delays[0],1800000)
  h.scope.window.stopRemoteMedia();h.resolveCapture({getTracks:()=>[]})
  for(let i=0;i<6;i++)await Promise.resolve()
}
{
  const h=fixture('sender','pen','&source=capture&gpu_loss=1')
  assert(h.state().gpuLossTrial)
  h.button.onclick({isTrusted:false});assert.equal(h.calls(),0)
  h.button.onclick({isTrusted:true});assert.equal(h.calls(),1)
  assert.equal(h.delays[0],90000)
  assert.equal(h.state().rtcIdentity.pairs,1)
  assert.equal(h.scope.window.pingRemoteCapture(),0)
  h.scope.window.stopRemoteMedia();let stopped=0
  h.resolveCapture({getTracks:()=>[{stop(){++stopped}},{stop(){++stopped}}]})
  for(let i=0;i<6;i++)await Promise.resolve()
  assert.equal(stopped,2)
}
{
  const h=fixture('sender','pen','&source=capture')
  assert.equal(h.state().captureSource,true);assert(h.scope.document.title.startsWith('PENSEND1:'))
  h.button.onclick({isTrusted:false});assert.equal(h.calls(),0)
  h.button.onclick({isTrusted:true});assert.equal(h.calls(),1)
  assert.equal(h.state().generatedFrames,0)
  h.scope.window.stopRemoteMedia();let stopped=0
  h.resolveCapture({getTracks:()=>[{stop(){++stopped}},{stop(){++stopped}}]})
  for(let i=0;i<6;i++)await Promise.resolve()
  assert.equal(stopped,2,'Late capture completion must release both physical tracks')
  assert.equal(h.state().finished,true)
}
{
  const h=fixture('sender','pen','&source=capture');h.scope.isSecureContext=false
  h.button.onclick({isTrusted:true});for(let i=0;i<6;i++)await Promise.resolve()
  assert.equal(h.calls(),0);assert(h.state().error.includes('trustworthy origin'))
}
{
  const h=fixture('receiver','pen','&source=capture')
  for(const [mediaTime,rtpTimestamp] of [[0,1000],[.099,9910],[.096,15910]])
    h.frame({mediaTime,rtpTimestamp,presentationTime:2000,expectedDisplayTime:2010,presentedFrames:rtpTimestamp})
  assert.equal(h.state().error,'','Live render-target time may change while RTP and presentation order advance')
  assert.equal(h.state().frameTimestamps.length,3)
  assert.equal(h.state().frameTimestamps[2].mediaTime,.096)
  assert.equal(h.state().frameTimestamps[2].rtpTimestamp,15910)
  assert.equal(h.state().frameMediaTime,.096)
  assert.equal(h.state().mediaTimeRegressions,1)
  assert.equal(h.state().advancingFrames,3)
}
{
  const h=fixture('receiver','pen','&source=capture')
  for(let i=0;i<100;i++)h.frame({mediaTime:i,rtpTimestamp:i*90000,presentationTime:i*66,presentedFrames:i+1})
  assert.equal(h.state().error,'')
  assert.equal(h.state().frameTimestamps.length,16)
  assert.equal(h.state().frameTimestamps[0].mediaTime,84)
  assert.equal(h.state().frameTimestamps[15].mediaTime,99)
  assert.equal(h.state().frameTimestamps[0].presentationTime,84*66)
  h.frame({mediaTime:NaN,rtpTimestamp:Infinity})
  assert(h.state().error.includes('Invalid capture presentation time'))
  assert.equal(h.state().frameTimestamps[15].mediaTime,null)
  assert.equal(h.state().frameTimestamps[15].rtpTimestamp,null)
}
for(const bad of [{rtpTimestamp:9},{rtpTimestamp:0x100000000},{rtpTimestamp:undefined},
    {presentedFrames:1},{presentedFrames:true},{presentationTime:9}]){
  const h=fixture('receiver','pen','&source=capture')
  h.frame({mediaTime:0,rtpTimestamp:10,presentationTime:10,presentedFrames:1})
  h.frame({mediaTime:.1,rtpTimestamp:20,presentationTime:20,presentedFrames:2,...bad})
  assert(h.state().error.includes('capture frame'),'RTP/actual presentation failure must not be excused')
}
{
  // Actual failing receiver callback sequence, without camera pixels or audio.
  const samples=[
    [3332.6,0,3321423093,3332.7,1],
    [3482.5,.169,3321425883,3485.9,2],
    [3599.2,.301,3321431913,3610.7,3],
    [3715.8,.4,3321440913,3719.8,4],
    [3732.5,.391,3321449913,3720.6,6],
  ]
  const h=fixture('receiver','pen','&source=capture')
  for(const [now,mediaTime,rtpTimestamp,presentationTime,presentedFrames] of samples)
    h.frame({mediaTime,rtpTimestamp,presentationTime,presentedFrames},now)
  assert.equal(h.state().error,'')
  assert.equal(h.state().advancingFrames,5)
  assert.equal(h.state().mediaTimeRegressions,1)
}
{
  const h=fixture('receiver','pen','&source=capture')
  h.frame({mediaTime:0,rtpTimestamp:0xfffff000,presentationTime:10,presentedFrames:1})
  h.frame({mediaTime:.1,rtpTimestamp:0x1000,presentationTime:20,presentedFrames:2})
  h.frame({mediaTime:.1,rtpTimestamp:0x1000,presentationTime:21,presentedFrames:3})
  assert.equal(h.state().error,'')
  assert.equal(h.state().advancingFrames,2,'A copied frame must not count as advancing RTP')
}
console.log('Independent RTC fixture: explicit trusted start, producer gating and actual ordinal decoder passed')

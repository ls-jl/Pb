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
const source=fs.readFileSync(new URL('./fixtures/gpu-recovery.html',import.meta.url),'utf8').split('<script>')[1].split('</script>')[0];
function fixture(media=false,height=1130){
  const events={},frames=new Map(),uniforms=[];let sequence=0,lost=false;
  const gl={createShader:()=>({}),shaderSource(){},compileShader(){},getShaderParameter:()=>true,
    createProgram:()=>({}),attachShader(){},linkProgram(){},getProgramParameter:()=>true,useProgram(){},viewport(){},
    createBuffer:()=>({}),bindBuffer(){},bufferData(){},getAttribLocation:()=>0,enableVertexAttribArray(){},vertexAttribPointer(){},
    getUniformLocation:()=>0,uniform4f:(...args)=>uniforms.push(args.slice(1)),drawArrays(){},getError:()=>0,NO_ERROR:0,
    getExtension:()=>({UNMASKED_RENDERER_WEBGL:1}),getParameter:()=>'Mali-G52',isContextLost:()=>lost};
  const canvas={getContext:()=>gl,addEventListener:(name,fn)=>{events[name]=fn;},
    getBoundingClientRect:()=>({x:20,y:Math.min(200,height-96),width:96,height:96})},button={};
  const videoFrames=new Map();let videoSequence=0,loads=0;
  const video={style:{},paused:true,videoWidth:640,videoHeight:360,currentTime:0,ended:false,
    addEventListener(){},requestVideoFrameCallback:fn=>{videoFrames.set(++videoSequence,fn);return videoSequence;},
    cancelVideoFrameCallback:id=>videoFrames.delete(id),getVideoPlaybackQuality:()=>({totalVideoFrames:videoSequence-1}),
    play(){this.paused=false;return Promise.resolve();},pause(){this.paused=true;},
    removeAttribute(name){assert.equal(name,'src');this.src='';},load(){++loads;}};
  const context=vm.createContext({window:{},crypto:{randomUUID:()=>'fixture-token'},innerWidth:568,innerHeight:height,URLSearchParams,
    location:{href:'owned',search:media?'?media=h264':''},document:{querySelector:name=>name==='canvas'?canvas:button,
      createElement:name=>{assert.equal(name,'video');return video;},body:{append(){}}},
    requestAnimationFrame:fn=>{frames.set(++sequence,fn);return sequence;},cancelAnimationFrame:id=>frames.delete(id),
    addEventListener:(name,fn)=>{events[name]=fn;},setTimeout(){}});
  vm.runInContext(source,context);
  return {read:()=>context.window.gpuRecovery(),events,frames,uniforms,button,setLost:value=>{lost=value;},
    media:()=>context.window.gpuMediaResult(),stopMedia:()=>context.window.stopGpuMedia(),video,videoFrames,loads:()=>loads};
}
const live=fixture(),before=live.read();
assert.deepEqual(JSON.parse(JSON.stringify(before.canvas)),{x:20,y:200,width:96,height:96});
for(const [height,y] of [[222,126],[236,140]]){
  const short=fixture(false,height),state=short.read();
  assert.equal(state.height,height);
  assert.deepEqual(JSON.parse(JSON.stringify(state.canvas)),{x:20,y,width:96,height:96});
  short.events.pagehide();assert.equal(short.frames.size,0);
}
assert.equal(before.frames,1);assert.equal(before.builds,1);assert.equal(live.frames.size,1);
live.setLost(true);let prevented=false;live.events.webglcontextlost({isTrusted:true,preventDefault(){prevented=true;}});
assert.ok(prevented);assert.equal(live.frames.size,0);assert.equal(live.read().lost,1);
live.setLost(false);live.events.webglcontextrestored({isTrusted:true});
assert.equal(live.read().restored,1);assert.equal(live.read().builds,2);assert.equal(live.frames.size,1);
assert.equal(live.read().token,before.token);assert.equal(live.read().error,'');
assert.deepEqual(live.uniforms,[[.2,.6,.9,1],[.9,.6,.2,1]]);
live.button.onclick({isTrusted:true});assert.equal(live.read().clicks,1);assert.ok(live.read().trusted);
live.events.pagehide();assert.equal(live.frames.size,0);
const forged=fixture();forged.events.webglcontextlost({isTrusted:false});
assert.equal(forged.read().error,'Untrusted context loss');assert.equal(forged.frames.size,0);
const media=fixture(true);media.button.onclick({isTrusted:false});
assert.equal(media.media().started,false);assert.equal(media.media().loads,0);
media.button.onclick({isTrusted:true});assert.equal(media.media().started,true);assert.equal(media.media().loads,1);
assert.equal(media.video.src,'/gpu-recovery-h264.mp4');assert.equal(media.video.muted,true);
media.button.onclick({isTrusted:true});assert.equal(media.media().loads,1);
for(const timestamp of [0,1,2]){
  const [id,callback]=media.videoFrames.entries().next().value;media.videoFrames.delete(id);callback(0,{mediaTime:timestamp});
}
assert.equal(media.media().frames,3);assert.equal(media.media().backwards,0);
assert.equal(media.stopMedia(),true);assert.equal(media.videoFrames.size,0);assert.equal(media.loads(),1);
media.events.pagehide();assert.equal(media.loads(),1);
console.log('GPU recovery fixture: actual resource rebuild, one RAF, trusted events, marker and page lifetime passed');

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

const html=readFileSync(new URL('./fixtures/native-webgl-performance.html',import.meta.url),'utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
function fixture(search='?duration=20000',available=true){
  let now=0,draws=0,reads=0,finishes=0,textureBytes=0;
  const queue=[],events=new Map(),uniforms=new Map();
  const gl={createShader:()=>({}),shaderSource(){},compileShader(){},getShaderParameter:()=>true,
    createProgram:()=>({}),attachShader(){},linkProgram(){},getProgramParameter:()=>true,useProgram(){},viewport(){},
    createBuffer:()=>({}),bindBuffer(){},bufferData(){},getAttribLocation:()=>0,enableVertexAttribArray(){},vertexAttribPointer(){},
    getUniformLocation:(_,name)=>name,createTexture:()=>({}),bindTexture(){},
    texImage2D(...args){textureBytes=args.at(-1).byteLength;},texParameteri(){},
    uniform1f(name,value){uniforms.set(name,value);},uniform2f(name,x,y){uniforms.set(name,[x,y]);},
    drawArrays(){++draws;},finish(){++finishes;},readPixels(...args){++reads;assert.equal(args[1],155);args.at(-1).set([230,153,51,255]);},getError:()=>0};
  const scene={addEventListener:(name,callback)=>events.set(name,callback),getContext:()=>available?gl:null};
  const hud={getContext:()=>({fillRect(){},fillText(){}})};
  const context={URLSearchParams,location:{search},innerWidth:960,innerHeight:222,devicePixelRatio:1,
    performance:{now:()=>now},requestAnimationFrame:callback=>queue.push(callback),
    document:{getElementById:name=>name==='scene'?scene:hud}};
  context.window=context;vm.runInNewContext(script,context);
  return {context,events,uniforms,queue,metrics:()=>({draws,reads,finishes,textureBytes}),step(time){
    now=time;const callback=queue.shift();assert.ok(callback);callback(time);
  }};
}
const trial=fixture();
assert.equal(trial.context.benchmarkProgress.phase,'ready');
assert.equal(trial.queue.length,0,'Never auto-start a native measured workload');
assert.equal(trial.metrics().textureBytes,16384);
assert.throws(()=>trial.context.verifyWebGLBenchmark(),/after measurement/);
assert.equal(trial.context.startBenchmark(),true);assert.equal(trial.context.startBenchmark(),false);
for(let tick=0;trial.queue.length&&tick<2000;tick++)trial.step(tick*1000/60);
assert.equal(trial.context.benchmarkProgress.phase,'finished');
const result=trial.context.benchmarkResult;
assert.ok(result.elapsedMs>=20000&&result.elapsedMs<21000);
assert.ok(result.updateFps>=29&&result.updateFps<=31);assert.equal(result.workload.drawCalls,64);
assert.ok(trial.metrics().draws>=result.frames*64);
assert.deepEqual([trial.metrics().finishes,trial.metrics().reads],[0,0],'No synchronous finish/readback during timing');
assert.equal(trial.queue.length,0,'Stop issuing frames at the deadline');
const check=trial.context.verifyWebGLBenchmark();
assert.deepEqual(Array.from(check.pixel),[230,153,51,255]);assert.equal(check.error,0);
assert.deepEqual([check.x,check.y],[288,66]);
assert.deepEqual([trial.metrics().finishes,trial.metrics().reads],[1,1]);
assert.equal(trial.uniforms.get('scale'),1);assert.equal(trial.uniforms.get('shade'),1);
assert.deepEqual(trial.uniforms.get('offset'),[0,0]);
const lost=fixture();lost.context.startBenchmark();
let prevented=false;lost.events.get('webglcontextlost')({preventDefault(){prevented=true;}});
lost.step(0);assert.equal(prevented,true);assert.equal(lost.context.benchmarkProgress.phase,'failed');
assert.equal(lost.queue.length,0);assert.equal(lost.context.benchmarkResult,undefined);
assert.equal(fixture('?duration=20000',false).context.benchmarkProgress.phase,'failed');
assert.throws(()=>fixture('?duration=1'),/bounded duration/);
console.log('Mixed WebGL fixture: manual start, fixed workload, bounded time, no active readback, loss and final pixel path passed');

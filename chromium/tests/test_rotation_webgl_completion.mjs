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
import readline from 'node:readline';
import vm from 'node:vm';
import {test} from 'node:test';

const source=fs.readFileSync(new URL('./fixtures/rotation-webgl.js',import.meta.url),'utf8');

function fixture(query='?gpu=1') {
  const state={draws:0,reads:0,errors:[],lost:false,stale:false,badBlue:false,errorOnDraw:false};
  const listeners={};let scheduled;
  const gl={
    VERTEX_SHADER:1,FRAGMENT_SHADER:2,COMPILE_STATUS:3,LINK_STATUS:4,
    ARRAY_BUFFER:5,STATIC_DRAW:6,FLOAT:7,TRIANGLES:8,RGBA:9,UNSIGNED_BYTE:10,
    RENDERER:11,NO_ERROR:0,
    getExtension:()=>null,getParameter:()=> 'ANGLE Mali-G52',
    createShader:()=>({}),shaderSource:(shader,text)=>{shader.source=text;},compileShader:()=>{},
    getShaderParameter:()=>true,getShaderInfoLog:()=>'',
    createProgram:()=>({uniforms:{}}),attachShader:()=>{},linkProgram:()=>{},
    getProgramParameter:()=>true,getProgramInfoLog:()=>'',bindAttribLocation:()=>{},
    useProgram:program=>{
      if(state.errorOnRestore&&program.locations?.green)state.errors.push(1282);
      state.program=program;
    },createBuffer:()=>({}),bindBuffer:()=>{},bufferData:()=>{},
    getAttribLocation:()=>0,enableVertexAttribArray:()=>{},vertexAttribPointer:()=>{},
    getUniformLocation:(program,name)=>{
      program.locations??={};program.locations[name]=true;return {program,name};
    },
    uniform1f:(location,value)=>{location.program.uniforms[location.name]=value;},
    uniform4f:(location,...color)=>{location.program.uniforms[location.name]=color;},
    drawArrays:()=>{
      ++state.draws;
      state.pixel=(state.program.uniforms.color||[1,state.program.uniforms.green,0,1]).map(x=>Math.round(x*255));
      if(state.errorOnDraw)state.errors.push(1282);
    },
    readPixels:(x,y,w,h,format,type,pixel)=>{
      ++state.reads;
      const blue=state.pixel?.join(',')==='0,0,255,255';
      pixel.set(state.stale||state.badBlue&&blue?[255,0,0,255]:state.pixel);
    },
    getError:()=>state.errors.shift()||0,isContextLost:()=>state.lost,
  };
  const canvas={style:{},getContext:()=>gl,addEventListener:(name,fn)=>{listeners[name]=fn;}};
  const context=vm.createContext({URLSearchParams,location:{search:query},
    document:{createElement:()=>canvas,body:{append:()=>{}}},performance:{now:()=>0},
    requestAnimationFrame:fn=>{scheduled=fn;return 1;},cancelAnimationFrame:()=>{scheduled=null;}});
  context.window=context;vm.runInContext(source,context);
  const frame=()=>{const next=scheduled;scheduled=null;next?.();};
  const evaluate=expression=>JSON.parse(JSON.stringify(vm.runInContext(expression,context)));
  return {state,context,listeners,frame,evaluate};
}

if(process.argv.includes('--cdp')) {
  const f=fixture();f.frame();
  for await (const line of readline.createInterface({input:process.stdin})) {
    try {
      const request=JSON.parse(line);
      if(request.fault) {
        if(request.fault==='loss') {f.state.lost=true;f.listeners.webglcontextlost({});}
        else if(request.fault==='restore') {f.state.lost=false;f.listeners.webglcontextrestored({});}
        else if(request.fault==='error')f.state.errors.push(1282);
        else if(request.fault==='frame')f.frame();
        else f.state[request.fault]=true;
        process.stdout.write('{}\n');continue;
      }
      assert.equal(request.method,'Runtime.evaluate');
      assert.equal(request.params.returnByValue,true);
      process.stdout.write(JSON.stringify({result:{value:f.evaluate(request.params.expression)}})+'\n');
    } catch(error) {
      process.stdout.write(JSON.stringify({exceptionDetails:{text:String(error)}})+'\n');
    }
  }
} else {
  test('missing challenge is a failure on the old production fixture',()=>{
    const f=fixture();f.frame();
    assert.equal(typeof f.context.rotationGPUChallenge,'function');
  });

  test('ordinary animation still has only its first-frame readback',()=>{
    const f=fixture();f.frame();const program=f.state.program;
    for(let i=0;i<20;++i)f.frame();
    assert.equal(f.state.reads,1);assert.equal(f.state.draws,21);
    assert.equal(f.context.rotationGPU.frames,21);assert.equal(f.state.program,program);
    assert.deepEqual(f.state.pixel,[255,0,0,255]);
    assert.equal(f.context.rotationGPU.verified,true);
    assert.equal(f.context.rotationGPU.error,'');
    assert.equal(fixture('').context.rotationGPU,undefined);
  });

  test('fresh tokens alternate real draws/readbacks, finish blue, and restore the program',()=>{
    const f=fixture();f.frame();const program=f.state.program;
    const first=f.evaluate('rotationGPUChallenge("'+'0'.repeat(32)+'")');
    assert.equal(first.nonce,'0'.repeat(32));assert.equal(first.sequence,1);
    assert.deepEqual(first.pixels,[[255,0,0,255],[0,255,0,255]]);
    assert.deepEqual(first.restored,[0,0,255,255]);assert.deepEqual(f.state.pixel,first.restored);
    assert.equal(f.state.program,program);assert.equal(f.state.reads,4);assert.equal(f.state.draws,4);
    const second=f.evaluate('rotationGPUChallenge("'+'1'.repeat(32)+'")');
    assert.equal(second.sequence,2);assert.deepEqual(second.pixels,[...first.pixels].reverse());
    assert.equal(f.context.rotationGPU.frames,1,'Challenge must not forge animation progress');
    f.frame();assert.deepEqual(f.state.pixel,[255,128,0,255]);assert.equal(f.state.reads,7);
  });

  test('unverified, malformed and reused requests fail',()=>{
    const f=fixture();
    assert.throws(()=>f.context.rotationGPUChallenge('0'.repeat(32)));
    f.frame();assert.throws(()=>f.context.rotationGPUChallenge('bad'));
    f.context.rotationGPUChallenge('0'.repeat(32));
    assert.throws(()=>f.context.rotationGPUChallenge('0'.repeat(32)));
  });

  test('stale/wrong readback and failed blue restoration cannot complete',()=>{
    for(const fault of ['stale','badBlue']) {
      const f=fixture();f.frame();const program=f.state.program;f.state[fault]=true;
      assert.throws(()=>f.context.rotationGPUChallenge('0'.repeat(32)));
      assert.equal(f.state.program,program);
      assert.notEqual(f.context.rotationGPU.error,'');
    }
  });

  test('context loss is sticky across restoration and polled loss also fails',()=>{
    for(const event of [false,true]) {
      const f=fixture();f.frame();f.state.lost=true;
      if(event) {f.listeners.webglcontextlost({});f.state.lost=false;f.listeners.webglcontextrestored({});}
      assert.throws(()=>f.context.rotationGPUChallenge('0'.repeat(32)));
      assert.equal(f.context.rotationGPU.contextLosses,event?1:0);
      assert.equal(f.context.rotationGPU.contextRestores,event?1:0);
    }
  });

  test('pending and draw-time GL errors are counted and rejected',()=>{
    for(const fault of ['pending','errorOnDraw','errorOnRestore']) {
      const f=fixture();f.frame();
      if(fault==='pending')f.state.errors.push(1282);else f.state[fault]=true;
      assert.throws(()=>f.context.rotationGPUChallenge('0'.repeat(32)));
      assert.ok(f.context.rotationGPU.webglErrors>0);
      if(fault==='errorOnRestore')assert.equal(f.state.reads,4,'Fail only after the three successful completion samples');
    }
  });
}

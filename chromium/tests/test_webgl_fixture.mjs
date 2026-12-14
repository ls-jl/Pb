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
const calls=[];
const gl={createShader:()=>({}),shaderSource(){},compileShader(){},getShaderParameter:()=>true,
  createProgram:()=>({}),attachShader(){},linkProgram(){},useProgram(){},getProgramParameter:()=>true,
  createBuffer:()=>({}),bindBuffer(){},bufferData(){},getAttribLocation:()=>0,
  enableVertexAttribArray(){},vertexAttribPointer(){},getUniformLocation:()=>0,uniform1f(){},
  drawArrays(){calls.push('draw');},finish(){calls.push('finish');},getError:()=>0,
  readPixels(x,y,w,h,format,type,pixel){calls.push('read');pixel.set([51,153,230,255]);}};
const context=vm.createContext({window:{},performance:{now:()=>1000}});
vm.runInContext(fs.readFileSync(new URL('./fixtures/webgl-scene.js',import.meta.url),'utf8'),context);
const draw=context.window.createPenScene({clientWidth:960,clientHeight:234,getContext:()=>gl});
assert.equal(draw.check().error,0);
assert.deepEqual(calls,['draw','finish','read']);
console.log('WebGL probe redraws after presentation before checking pixels');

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

const script=readFileSync(new URL('./fixtures/hevc-seat.html',import.meta.url),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const context=vm.createContext({window:{},document:{querySelector:()=>({})},addEventListener(){}});
vm.runInContext(script,context);
const colors=[72,136,200].map(x=>({x,y:72,rgb:[220,60,20],yuv:[100,90,200]}));

function frame(format,swap=false) {
  const packed=['BGRX','RGBX','BGRA','RGBA'].includes(format),stride=packed?1296:328;
  const layout=[{offset:16,stride}],data=new Uint8Array(600000);
  if(!packed){
    layout.push({offset:90000,stride:format==='NV12'?328:168});
    if(format==='I420')layout.push({offset:120000,stride:168});
  }
  for(let y=0;y<240;++y)for(let x=0;x<320;++x){
    const pixel=layout[0].offset+y*stride+x*(packed?4:1);
    for(let c=0;c<(packed?3:1);++c)data[pixel+c]=packed?56:64;
  }
  for(const sample of colors)for(let y=72;y<88;++y)for(let x=sample.x;x<sample.x+16;++x){
    if(packed){
      const bgr=format.startsWith('BG'),values=swap?[20,60,220]:sample.rgb;
      const p=layout[0].offset+y*stride+x*4;
      data.set(bgr?[values[2],values[1],values[0],255]:[...values,255],p);
    }else{
      data[layout[0].offset+y*stride+x]=100;
      const u=swap?200:90,v=swap?90:200;
      if(format==='NV12'){
        const p=layout[1].offset+(y>>1)*layout[1].stride+(x>>1)*2;data[p]=u;data[p+1]=v;
      }else{
        data[layout[1].offset+(y>>1)*layout[1].stride+(x>>1)]=u;
        data[layout[2].offset+(y>>1)*layout[2].stride+(x>>1)]=v;
      }
    }
  }
  return {format,displayWidth:320,displayHeight:240,timestamp:0,closed:false,
    allocationSize:()=>data.length,copyTo:async output=>{output.set(data);return layout;},close(){this.closed=true;}};
}
for(const format of ['BGRX','RGBX','BGRA','RGBA','NV12','I420']){
  const good=frame(format),result=await context.pixels(good,64,0,colors);
  assert.equal(good.closed,true);assert.equal(result.chroma.length,3);
  assert.equal(Math.max(...result.chroma.map(x=>x.error)),0);
  const bad=frame(format,true);await assert.rejects(context.pixels(bad,64,0,colors),/WrongDecodedChroma/);
  assert.equal(bad.closed,true);
}
const missing=frame('BGRX');await assert.rejects(context.pixels(missing,64,0,[]),/MissingColorOracle/);
assert.equal(missing.closed,true);
for(const stamp of [0,100000,200000,150000,250000])context.recordPresentation(stamp);
for(const stamp of [NaN,Infinity,-1,.5])context.recordPresentation(stamp);
let order=JSON.parse(vm.runInContext('JSON.stringify(state.presentation)',context));
assert.equal(order.samples,5);assert.equal(order.backwards,1);assert.equal(order.invalid,4);
assert.deepEqual(order.examples,[{before:200000,after:150000}]);
for(let stamp=11;stamp>=0;stamp--)context.recordPresentation(stamp);
order=JSON.parse(vm.runInContext('JSON.stringify(state.presentation)',context));
assert.equal(order.examples.length,8,'Order error examples must remain bounded');
console.log('Actual HEVC pixel fixture: padded RGB/BGR/NV12/I420, swaps and close-on-error passed; mock VideoFrame bytes, not hardware.');

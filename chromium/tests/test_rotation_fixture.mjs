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

const html=readFileSync(new URL('./fixtures/rotation-seat.html',import.meta.url),'utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
for(const enabled of [false,true]){
  const children=[];
  const context={URLSearchParams,location:{search:enabled?'?ime=1':''},innerWidth:266,innerHeight:880,
    addEventListener:()=>{},requestAnimationFrame:()=>{},document:{addEventListener:()=>{},querySelectorAll:()=>[],body:{append:node=>children.push(node)},
      createElement:tag=>({tag,listeners:new Map(),addEventListener(kind,callback){this.listeners.set(kind,callback);},
        getBoundingClientRect(){return {toJSON:()=>({x:43,y:500,width:180,height:32,right:223,bottom:532})};}})}};
  context.window=context;
  vm.runInNewContext(script,context);
  assert.equal(children.length,enabled?1:0,'Ordinary rotation fixture must not add a focused editor');
  if(!enabled){assert.equal(context.rotatedImeProbe,undefined);continue;}
  const field=children[0];
  assert.equal(field.id,'rotation-input');assert.equal(field.maxLength,4);
  assert.equal(field.autofocus,undefined);
  assert.equal(context.rotatedImeProbe().value,'abc');
  assert.equal(context.rotatedImeProbe().inputs,0);
  field.value='abcq';field.listeners.get('input')({isTrusted:true});
  let value=context.rotatedImeProbe();
  assert.equal(value.value,'abcq');assert.equal(value.inputs,1);assert.equal(value.trusted,true);
  assert.equal(value.width,266);assert.equal(value.height,880);
  field.listeners.get('input')({isTrusted:false});
  assert.equal(context.rotatedImeProbe().trusted,false);
}
console.log('Rotation fixture: explicit IME opt-in, no autofocus, native observation and trusted-event accounting passed');
{
  function frameContext(query,parent){
    const children=[],listeners=new Map(),raf=[];
    const context={URLSearchParams,location:{search:query},innerWidth:568,innerHeight:1130,
      addEventListener:(name,fn)=>listeners.set(name,fn),requestAnimationFrame:fn=>raf.push(fn),
      document:{addEventListener:(name,fn)=>listeners.set(name,fn),querySelectorAll:()=>[],
        body:{append:node=>children.push(node)},createElement:tag=>({tag,style:{},contentWindow:{},listeners:new Map(),
          selectionStart:3,selectionEnd:3,addEventListener(name,fn){this.listeners.set(name,fn);},
          getBoundingClientRect(){return {toJSON:()=>({x:194,y:625,width:180,height:32})};}})}};
    context.window=context;context.parent=parent||context;
    vm.runInNewContext(script,context);
    return {context,children,listeners,raf};
  }
  const main=frameContext('?ime=1&latin=1&iframe=1');
  const chinese=frameContext('?ime=1&empty=1&limit=32');
  assert.equal(chinese.children[0].value,'');assert.equal(chinese.children[0].maxLength,32);
  assert.equal(chinese.children[0].type,'text');
  const frame=main.children[1];
  const extended=frameContext('?ime=1&latin=1&iframe=1&limit=32');
  assert.equal(extended.children[1].src,'http://localhost:49153/rotation-seat.html?ime=1&latin=1&child=1&limit=32');
  const extendedChild=frameContext(new URL(extended.children[1].src).search,{postMessage:()=>{}});
  assert.equal(extendedChild.children[0].maxLength,32);
  assert.equal(frame.src,'http://localhost:49153/rotation-seat.html?ime=1&latin=1&child=1');
  assert.equal(frame.tag,'iframe');assert.equal(main.context.rotatedImeProbe(),null);
  assert.equal(main.context.rotatedImeParentProbe().value,'parent');
  const messages=[];
  const child=frameContext('?ime=1&latin=1&child=1',{
    postMessage:(data,origin)=>messages.push({data,origin})});
  child.raf[0]();
  assert.equal(messages[0].origin,'http://127.0.0.1:49153');
  assert.equal(child.children[0].type,'url');
  const deliver=(source=frame.contentWindow,origin='http://localhost:49153',data=messages.at(-1).data)=>
    main.listeners.get('message')({source,origin,data});
  deliver({},'http://localhost:49153');assert.equal(main.context.rotatedImeProbe(),null);
  deliver(frame.contentWindow,'http://foreign.invalid');assert.equal(main.context.rotatedImeProbe(),null);
  deliver(frame.contentWindow,'http://localhost:49153',{kind:'wrong'});assert.equal(main.context.rotatedImeProbe(),null);
  deliver();assert.equal(main.context.rotatedImeProbe().value,'abc');
  child.children[0].value='abcq';child.children[0].listeners.get('input')({isTrusted:true});deliver();
  assert.equal(main.context.rotatedImeProbe().value,'abcq');
  assert.equal(main.context.rotatedImeProbe().inputs,1);assert.equal(main.context.rotatedImeProbe().trusted,true);
  assert.equal(main.context.rotatedImeProbe().isolatedChild,true);
  assert.equal(main.context.rotatedImeParentProbe().value,'parent');
  assert.equal(main.context.rotatedImeParentProbe().inputs,0);
  child.children[0].selectionStart=child.children[0].selectionEnd=1;
  child.listeners.get('selectionchange')();deliver();
  assert.equal(main.context.rotatedImeProbe().selection[0],1);
}
console.log('Cross-site IME fixture: exact source/origin, child state and unchanged parent passed');
const bridge=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
function runBridge(context){
  context.document.querySelectorAll=()=>[];
  context.document.documentElement={style:{}};
  context.document.body.style={};
  context.addEventListener=()=>{};
  const realm=vm.createContext(context);
  vm.runInContext(script,realm);
  vm.runInContext(bridge,realm);
}
for(const enabled of [false,true]) {
  let paused=0,removed=0;const frames=[];
  const context={URL,URLSearchParams,location:{search:enabled?'?performance=1&duration=60000&heavy=1':'',href:'http://127.0.0.1:49153/rotation-seat.html'},
    stopRotationBenchmarkGpu:()=>paused++,document:{body:{appendChild:frame=>frames.push(frame)},createElement:()=>({style:{},remove:()=>removed++,
      contentWindow:{benchmarkProgress:{phase:'ready'},benchmarkResult:{fixture:true},benchmarkConfig:{kind:'dense'},startBenchmark:()=>true}})}};
  context.window=context;runBridge(context);
  if(!enabled){assert.equal(context.prepareRotatedBenchmark,undefined);continue;}
  assert.equal(context.prepareRotatedBenchmark(),true);assert.equal(context.prepareRotatedBenchmark(),false);
  const url=new URL(frames[0].src);
  assert.equal(url.pathname,'/compare-scroll.html');assert.equal(url.searchParams.get('duration'),'60000');
  assert.equal(url.searchParams.get('heavy'),'1');assert.equal(url.searchParams.get('manual'),'1');
  assert.equal(context.benchmarkProgress.phase,'ready');assert.equal(context.startBenchmark(),true);
  assert.equal(context.finishRotatedBenchmark(),true);assert.equal(context.finishRotatedBenchmark(),false);
  assert.equal(context.benchmarkProgress,undefined);assert.equal(paused,1);assert.equal(removed,1);
  assert.equal(context.prepareRotatedBenchmark(),true);
}
console.log('Rotation benchmark bridge: explicit iframe opt-in, same workload, cleanup and repeat passed');
{
  const frames=[];
  const context={URL,URLSearchParams,location:{search:'?performance=1&duration=20000&webgl=1',href:'http://127.0.0.1:49153/rotation-seat.html'},
    document:{body:{appendChild:frame=>frames.push(frame)},createElement:()=>({style:{},
      contentWindow:{verifyWebGLBenchmark:()=>({error:0})}})}};
  context.window=context;runBridge(context);
  assert.equal(context.prepareRotatedBenchmark(),true);
  assert.equal(new URL(frames[0].src).pathname,'/native-webgl-performance.html');
  assert.equal(new URL(frames[0].src).searchParams.get('duration'),'20000');
  assert.equal(context.verifyWebGLBenchmark().error,0);
}
{
  let stopped=0;
  const context={URLSearchParams,location:{search:'?touch_final=1'},
    document:{body:{}},stopRotationBenchmarkGpu:()=>stopped++};
  context.window=context;runBridge(context);
  assert.equal(stopped,1);
  assert.equal(context.document.body.style.touchAction,'none');
  assert.equal(context.document.documentElement.style.overflow,'hidden');
  assert.equal(context.rotationResult.motionEvents.length,0);
  assert.equal(context.prepareRotatedBenchmark,undefined);
}
console.log('Rotation bridge shares the actual page lexical state, including final-motion GPU shutdown');

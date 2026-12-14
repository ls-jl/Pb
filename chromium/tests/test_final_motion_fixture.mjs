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
import {test} from 'node:test';
import vm from 'node:vm';

const html=readFileSync(new URL('./fixtures/rotation-seat.html',import.meta.url),'utf8');
const source=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
function fixture(search){
  const listeners=new Map();
  const document={documentElement:{style:{}},body:{style:{}},querySelectorAll:()=>[]};
  const context={document,location:{search},URLSearchParams,performance:{now:()=>100},
    addEventListener:(name,listener,options)=>listeners.set(name,{listener,options})};
  context.window=context;vm.runInNewContext(source,context);
  return {result:context.rotationResult,document,listeners,
    send(type,x,y,id=7){
      let prevented=false;
      listeners.get(type).listener({changedTouches:[{clientX:x,clientY:y,identifier:id}],
        touches:type==='touchend'?[]:[{}],isTrusted:true,timeStamp:90,
        preventDefault(){prevented=true;}});
      return prevented;
    }};
}
test('final-motion fixture retains ordered trusted coordinates without scrolling',()=>{
  const run=fixture('?touch_final=1');
  assert.equal(run.document.body.style.touchAction,'none');
  assert.equal(run.document.documentElement.style.overflow,'hidden');
  assert.equal(run.listeners.get('touchmove').options.passive,false);
  run.send('touchstart',300,120);assert.equal(run.send('touchmove',500,120),true);
  run.send('touchend',500,120);
  const events=JSON.parse(JSON.stringify(run.result.motionEvents));
  assert.deepEqual(events.map(e=>[e.type,e.x,e.y]),
    [['touchstart',300,120],['touchmove',500,120],['touchend',500,120]]);
  assert.ok(events.every(e=>e.id===7&&e.trusted&&e.timestamp===90&&e.received===100));
  for(let i=0;i<100;++i)run.send('touchmove',i,120);
  assert.equal(run.result.motionEvents.length,64);
});
test('ordinary rotation fixture retains passive scrolling and no extra motion log',()=>{
  const run=fixture('');
  assert.equal(run.listeners.get('touchmove').options.passive,true);
  assert.equal(run.send('touchmove',300,120),false);
  assert.equal(run.result.motionEvents,undefined);
  assert.equal(run.document.body.style.touchAction,undefined);
});

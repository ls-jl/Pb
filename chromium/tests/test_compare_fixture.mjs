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

const html = fs.readFileSync(new URL('./fixtures/compare-scroll.html', import.meta.url), 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
for (const [rate, integer, native, manual] of [[30, true, false, false], [60, false, false, false], [60, false, true, false], [60, false, true, true]]) {
  let requests = 0;
  const timers = [];
  const element = {style: {}, appendChild() {}};
  const context = vm.createContext({
    URLSearchParams, location: {search: '?case=test' + (native ? '&native=1' : '') + (manual ? '&manual=1' : '')}, innerWidth: 960,
    innerHeight: 266, devicePixelRatio: 1, navigator: {userAgent: 'test'}, window: {},
    document: {querySelector: () => element, createElement: () => ({}),
      documentElement: {scrollHeight: 6400}},
    fetch: () => { requests++; return Promise.resolve(); }, requestAnimationFrame() {},
    setTimeout(fn, delay) { timers.push({fn, delay}); }, scrollTo() {},
  });
  vm.runInContext(script, context);
  if (manual) {
    assert.equal(context.window.benchmarkProgress.phase, 'ready');
    assert.equal(timers.length, 0);
    assert.equal(context.window.startBenchmark(), true);
    assert.equal(context.window.startBenchmark(), false);
    assert.equal(context.window.benchmarkProgress.phase, 'warmup');
  }
  assert.equal(timers.length, 1);
  assert.equal(timers[0].delay, 3000);
  for (let index = 0; index <= rate * 20; index++) {
    context.tick(integer ? Math.round(index * 1000 / rate) : index * 1000 / rate);
  }
  const result = context.window.benchmarkResult;
  assert.ok(result, 'benchmark must finish');
  assert.ok(result.updateFps >= 29.9 && result.updateFps <= 30.1,
    `${rate}Hz timestamp precision must not create synthetic dropped updates`);
  assert.ok(result.intervalP95 < 35);
  assert.equal(context.window.benchmarkProgress.phase, 'finished');
  assert.equal(requests, native ? 0 : 2);
}
assert.throws(() => vm.runInNewContext(script, {
  URLSearchParams, location: {search: '?manual=1'},
}), /requires native diagnostic mode/);
for (const query of ['?native=1&manual=1&duration=0','?native=1&manual=1&duration=60001','?native=1&heavy=1']) {
  assert.throws(()=>vm.runInNewContext(script,{URLSearchParams,location:{search:query}}),/duration|Dense workload/);
}
for(const physical of [false,true]) {
  const timers=[];const cards=[];let canvases=0,decoded=0;
  let scrollCommands=0;const listeners={};let now=20;
  const images=Array.from({length:480},()=>({decode:()=>{decoded++;return Promise.resolve();},
    getBoundingClientRect:()=>({x:8,y:40,width:250,height:86})}));
  const badges=Array.from({length:480},()=>({style:{}}));
  const grid={appendChild:card=>cards.push(card),querySelectorAll:kind=>kind==='img'?images:kind==='em'?badges:Array(2400)};
  const duration=physical?10000:60000;
  const context=vm.createContext({URLSearchParams,location:{search:`?native=1&manual=1&heavy=1&duration=${duration}`+(physical?'&physical=1':'')},
    window:{},innerWidth:266,innerHeight:880,devicePixelRatio:1,navigator:{userAgent:'fixture'},
    performance:{now:()=>now},scrollY:0,addEventListener:(type,handler)=>{listeners[type]=handler;},
    document:{querySelector:selector=>selector==='main'?grid:{style:{}},documentElement:{scrollHeight:96000},
      createElement:tag=>tag==='canvas'?{getContext:()=>({fillRect(){}}),toDataURL:()=>`data:fixture-${canvases++}`} : {}},
    requestAnimationFrame(){},setTimeout:fn=>timers.push(fn),scrollTo(){scrollCommands++;},fetch(){throw Error('Native fixture must not POST');}});
  vm.runInContext(script,context);
  assert.equal(context.window.startBenchmark(),false,'Decode must finish before a dense run starts');
  await new Promise(setImmediate);
  assert.equal(cards.length,480);assert.equal(decoded,480);assert.equal(canvases,96);
  assert.equal(context.window.benchmarkProgress.phase,'ready');
  assert.equal(context.window.startBenchmark(),true);assert.equal(context.window.startBenchmark(),false);
  context.tick(0);
  if(physical) {
    const contact={identifier:1,clientX:100,clientY:100};
    listeners.touchstart({isTrusted:false,timeStamp:1,changedTouches:[contact],touches:[contact]});
    assert.equal(context.window.trustedScrollProbe().starts,0);
    listeners.touchstart({isTrusted:true,timeStamp:10,changedTouches:[contact],touches:[contact]});
    context.scrollY=120;
    listeners.touchmove({isTrusted:true,timeStamp:12,changedTouches:[contact],touches:[contact]});
    listeners.scroll({isTrusted:true,timeStamp:15});
  }
  for(let index=1;index<=duration*60/1000;index++)context.tick(index*1000/60);
  assert.equal(context.window.benchmarkProgress.phase,'finished');
  assert.equal(context.window.benchmarkResult.workload.nodes,2400);
  assert.equal(context.window.benchmarkResult.workload.durationMs,duration);
  assert.equal(context.window.benchmarkResult.photoSamples.length,480);
  assert.ok(context.window.benchmarkResult.updateFps>=29.9);
  assert.equal(timers.length,1);
  if(physical) {
    now=10010;
    listeners.touchend({isTrusted:true,timeStamp:10005,changedTouches:[{identifier:1,clientX:100,clientY:100}],touches:[]});
    const probe=context.window.trustedScrollProbe();
    assert.equal(probe.active,0);assert.equal(probe.starts,1);assert.equal(probe.ends,1);
    assert.equal(probe.invalid,0);assert.equal(probe.maxY,120);
    assert.equal(probe.automaticScrollCalls,0);assert.equal(scrollCommands,0);
    assert.equal(probe.photoSamples.length,480);
  } else assert.ok(scrollCommands>0);
}
for(const query of ['?physical=1','?native=1&manual=1&physical=1&duration=10000',
  '?native=1&manual=1&heavy=1&physical=1&duration=20000'])
  assert.throws(()=>vm.runInNewContext(script,{URLSearchParams,location:{search:query}}),/Physical scroll/);
console.log('Comparison fixture: integer 30Hz and fractional 60Hz clocks match');

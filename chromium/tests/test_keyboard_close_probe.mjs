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
const decoderSource=fs.readFileSync(new URL('../../src/utils/keyboard-event.js',import.meta.url),'utf8');
const {normalizeKeyboardEvent}=await import('data:text/javascript;base64,'+Buffer.from(decoderSource).toString('base64'));

const source = fs.readFileSync(new URL('./miniapp-keyboard-close-probe.vue', import.meta.url), 'utf8')
  .match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '').replace('export default', 'globalThis.Probe =');
function fixture(mode,numeric=false,cursor=false,componentCursor=false) {
  const tasks = [];
  const calls = [];
  const logs = [];
  let listener;
  let opened;
  class Global {
    textEditFinished = {on:callback => {listener = callback;}, off:() => {listener = null;}};
    startTextEdit(config) { opened=JSON.parse(config);calls.push('open'); return 'a'.repeat(32); }
    closeTextEdit(uuid) { calls.push(['uuid', uuid]); }
    closeIMApp() { calls.push('app'); }
    currentAppId() { return '8001666679481944'; }
    getLastAppId() { return '8001237796221269'; }
  }
  const context = {globalModule:{Global},normalizeKeyboardEvent,config:{props:{probe_tag:'1792032696384111210',probe_close_mode:mode,probe_numeric_layout:numeric,probe_cursor_layout:cursor,probe_component_cursor:componentCursor}},
    console:{warn:line => logs.push(line)},
    setTimeout:(callback, delay) => {const task = {callback, delay, cancelled:false};tasks.push(task);return task;},
    clearTimeout:task => {task.cancelled = true;}};
  vm.runInNewContext(source, context);
  const component = {...context.Probe.data()};
  for (const [name, method] of Object.entries(context.Probe.methods)) component[name] = method.bind(component);
  context.Probe.mounted.call(component);
  return {component,calls,logs,opened:()=>opened,run:delay => tasks.filter(t => t.delay === delay && !t.cancelled && !t.ran).forEach(t => {t.ran=true;t.callback();}),
    terminal:(payload,uuid='a'.repeat(32)) => listener(uuid,payload), destroy:() => context.Probe.beforeDestroy.call(component)};
}
function componentField(test,codepoints=false,emitOnSet=false,deferred=false) {
  let text=test.component.cursorText;let position=0;
  const reads=[];
  const field={
    getValue:callback=>{if(deferred)reads.push(callback);else callback({value:text});},
    getCursorPosition:callback=>callback(JSON.stringify(codepoints?Array.from(text.slice(0,position)).length:position)),
    setCursorPosition:index=>{position=codepoints?Array.from(text).slice(0,index).join('').length:index;if(emitOnSet)test.component.onComponentInput();},
    focus:()=>{},
    appendText:value=>{text=text.slice(0,position)+value+text.slice(position);position+=value.length;test.component.onComponentInput();},
    popBack:()=>{text=text.slice(0,position-1)+text.slice(position);position--;test.component.onComponentInput();},
  };
  test.component.$refs={cursorTextarea:field};return reads;
}
for(const emitOnSet of [false,true]) {
  const test=fixture('observe',false,true,true);componentField(test,false,emitOnSet);
  test.component.open();test.component.onHide();
  test.terminal({editConfirmed:true,text:test.component.cursorText+'q',cursorIndex:6});
  test.run(0);
  assert.equal(test.logs.filter(line=>line.startsWith('IME_COMPONENT_CURSOR ')).length,0,'Do not operate textarea while the global keyboard owns foreground');
  test.component.onShow();test.run(0);
  for(let i=0;i<5;i++)test.run(50);
  const records=test.logs.filter(line=>line.startsWith('IME_COMPONENT_CURSOR ')).map(line=>JSON.parse(line.slice(line.indexOf('{'))));
  assert.deepEqual(records.map(row=>row.p),['step','step','step','step','step','done']);
  assert.deepEqual(records.slice(1,5).map(row=>row.c),[3,3,4,3]);
  assert.equal(records[1].events,emitOnSet?1:0,'Measure setter events without declaring them user keyboard input');
  for(const line of test.logs) {assert.ok(line.length<190);JSON.parse(line.slice(line.indexOf('{')));}
  test.destroy();assert.deepEqual(test.calls,['open']);
}
{
  const test=fixture('observe',false,true,true);componentField(test,true);
  test.component.open();test.terminal({editConfirmed:true,text:test.component.cursorText+'q',cursorIndex:6});
  test.run(0);for(let i=0;i<5;i++)test.run(50);
  const failed=test.logs.find(line=>line.startsWith('IME_COMPONENT_CURSOR ') && line.includes('"failed"'));
  assert.ok(failed && failed.includes('value_mismatch'),'Matching set/get numbers alone must not certify the index unit');
  test.destroy();
}
for(const replacement of ['destroy','new-owner']) {
  const test=fixture('observe',false,true,true);const reads=componentField(test,false,false,true);
  test.component.open();test.terminal({editConfirmed:true,text:test.component.cursorText+'q',cursorIndex:6});
  test.run(0);test.run(50);assert.equal(reads.length,1);
  if(replacement==='destroy')test.destroy();else test.component.uuid='new-owner';
  reads[0](test.component.cursorText);test.run(3000);
  assert.equal(test.logs.filter(line=>line.startsWith('IME_COMPONENT_CURSOR ')).length,0,'Destroyed or replaced owner callbacks cannot continue native operations');
  if(replacement!=='destroy')test.destroy();
}
{
  const test=fixture('observe',false,true);test.component.open();test.component.onHide();
  const text='A\ud83d\ude00\u4e2dZq';
  assert.equal(test.opened().text,text.slice(0,-1));
  assert.equal(test.opened().inputType,'EnUSPreferred');
  test.terminal({editConfirmed:true,text,cursorIndex:6},'foreign-uuid');
  assert.equal(test.logs.filter(line=>line.startsWith('IME_CURSOR_PROBE ')).length,0);
  test.terminal(JSON.stringify({editConfirmed:true,text,cursorIndex:6}));
  const line=test.logs.find(line=>line.startsWith('IME_CURSOR_PROBE '));
  const value=JSON.parse(line.slice(line.indexOf('{')));
  assert.deepEqual([value.c,value.type,value.ok,value.match,value.units,value.points],[6,'number',true,true,6,5]);
  assert.ok(!line.includes(text),'Diagnostic must not log entered text');
  test.terminal({editConfirmed:true,text,cursorIndex:6});
  test.terminal({editConfirmed:true,text,cursorIndex:6},'');
  assert.equal(test.logs.filter(line=>line.startsWith('IME_CURSOR_PROBE ')).length,1);
  for(const line of test.logs) {assert.ok(line.length<190);JSON.parse(line.slice(line.indexOf('{')));}
  test.destroy();assert.deepEqual(test.calls,['open']);
}
for(const payload of ['broken-json',{editConfirmed:true,text:'not-the-fixed-fixture',cursorIndex:'6'},
    {editConfirmed:true,text:'private-value',cursorIndex:-1}]) {
  const test=fixture('observe',false,true);test.component.open();test.terminal(payload);
  const line=test.logs.find(line=>line.startsWith('IME_CURSOR_PROBE '));
  const value=JSON.parse(line.slice(line.indexOf('{')));
  assert.equal(value.c,null);assert.equal(value.match,false);
  assert.ok(!line.includes('private-value') && !line.includes('not-the-fixed-fixture'));
  test.destroy();assert.deepEqual(test.calls,['open']);
}
{
  const test=fixture('observe',true);test.component.open();test.component.onHide();
  test.run(2000);test.run(3000);test.run(5000);
  assert.deepEqual(test.calls,['open'],'Layout observation must not retry known failed remote-close APIs');
  assert.equal(test.opened().inputType,'Number');assert.equal(test.opened().maxlength,11);
  assert.equal(test.opened().text,'1234567890');
  test.terminal();test.destroy();assert.deepEqual(test.calls,['open']);
  const interrupted=fixture('observe',true);interrupted.component.open();interrupted.destroy();
  assert.deepEqual(interrupted.calls,['open'],'Observation teardown cannot call a known failed close API');
}
for (const mode of ['uuid','quoted','app']) {
  const test = fixture(mode);
  test.component.open();test.component.onHide();
  test.run(2000);test.run(3000);test.run(5000);
  assert.equal(test.calls[1][1], mode === 'quoted' ? JSON.stringify('a'.repeat(32)) : 'a'.repeat(32));
  assert.equal(test.calls.includes('app'), mode === 'app');
  for (const line of test.logs) {assert.ok(line.length < 190);JSON.parse(line.slice(line.indexOf('{')));}
  test.destroy();
}
for (const change of ['terminal','replacement','visible','destroy']) {
  const test = fixture('app');test.component.open();test.component.onHide();
  if (change === 'terminal') test.terminal();
  if (change === 'replacement') test.component.uuid = 'new-owner';
  if (change === 'visible') test.component.onShow();
  if (change === 'destroy') test.destroy();
  test.run(2000);test.run(3000);
  assert.equal(test.calls.includes('app'),false,'Diagnostic app-close cannot run after ownership/lifecycle changes');
}
console.log('Isolated IME API probe: scoped call ordering, lifecycle cancellation and bounded logs passed');

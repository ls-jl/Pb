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

const html = readFileSync(new URL('./fixtures/ime-controls.html', import.meta.url), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const fields = [];
const shadows = [];
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.events = new Map(); this._text = ''; this.style = {}; this.contentWindow = {}; this.isConnected=true; }
  get textContent() { return this._text + this.children.map(child => typeof child === 'string' ? child : child.textContent).join(''); }
  set textContent(value) { this._text = value; this.children = []; }
  querySelector(tag) { return this.children.find(child => child.tag === tag); }
  append(...children) { this.children.push(...children); }
  replaceChildren() { this.children = []; }
  addEventListener(kind, callback) { this.events.set(kind, callback); }
  setSelectionRange(start, end) { this.selectionStart = start; this.selectionEnd = end; }
  get isContentEditable() { return this.contentEditable === 'true'; }
  attachShadow(options) { shadows.push(options.mode); return new Element('shadow'); }
  focus() { document.activeElement=this;this.events.get('focus')?.(); }
  remove() { this.isConnected=false; }
  getBoundingClientRect() { return {x:350,y:70,width:220,height:64,toJSON:()=>({x:350,y:70,width:220,height:64})}; }
}
const nodes = new Map(['holder', 'title', 'next'].map(name => [name, new Element('div')]));
const document = {body:new Element('body'),getElementById:name => nodes.get(name), createElement:tag => {
  const node = new Element(tag);
  if (['input', 'textarea', 'div'].includes(tag)) fields.push(node);
  return node;
}};
const window = {};
vm.runInNewContext(script, {window, document, innerWidth:960, innerHeight:222});
{
  const longWindow={};
  vm.runInNewContext(script,{window:longWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
    location:{search:'?long=1&ordinary=1&session='+'a'.repeat(32)}});
  const read=()=>JSON.parse(document.title.slice('PENLONG1:'.length));
  let value=read();assert.equal(value.units,5000);assert.equal(value.initial,true);assert.equal(value.maxlength,8192);
  assert.equal(document.body.className,'ordinary-long');
  assert.match(html,/body\.ordinary-long #holder \{ left:32px; top:160px;/);
  assert.equal(document.title.includes('BEGIN|'),false,'Long-field metadata must not log text');
  const field=fields.findLast(node=>node.events.has('focus'));
  field.focus();assert.deepEqual(read().selection,[5000,5000]);
  field.setSelectionRange(1,1);field.events.get('click')({isTrusted:false});assert.deepEqual(read().selection,[5000,5000]);
  field.events.get('click')({isTrusted:true});assert.deepEqual(read().selection,[5000,5000]);
  field.value+='q';field.setSelectionRange(5001,5001);field.events.get('input')({isTrusted:true});
  value=read();assert.equal(value.units,5001);assert.equal(value.appended,true);assert.equal(value.inputs,1);assert.equal(value.trusted,true);
  assert.deepEqual(value.rect,[350,70,220,64]);
  assert.throws(()=>vm.runInNewContext(script,{window:{},document,innerWidth:960,innerHeight:222,URLSearchParams,
    location:{search:'?long=1&ordinary=1&session=wrong'}}),/InvalidOrdinaryImeSession/);
  // Restore the original controls for the legacy cases below.
  vm.runInNewContext(script,{window,document,innerWidth:960,innerHeight:222});
}
const expected = [['password', 'alpha'], ['textarea', 'line one\nline two'],
  ['contenteditable', 'first second'], ['closed-shadow', 'shadow']];
for (const [kind, initial] of expected) {
  let probe = window.nativeImeProbe();
  assert.equal(probe.kind, kind);
  assert.equal(probe.value, initial);
  assert.equal(probe.inputs, 0);
  const field = fields.findLast(node => node.events.has('input'));
  field.events.get('focus')();
  if (kind === 'password') assert.equal(window.nativeImeProbe().selected, true);
  if (field.isContentEditable) {
    assert.equal(probe.richPreserved, true);
    field.append('q');
  } else field.value += 'q';
  field.events.get('input')({isTrusted:true});
  probe = window.nativeImeProbe();
  assert.equal(probe.value, initial+'q');
  assert.equal(probe.trusted, true);
  assert.equal(probe.inputs, 1);
  assert.equal(probe.richPreserved, true);
  field.events.get('input')({isTrusted:false});
  assert.equal(window.nativeImeProbe().trusted, false);
  nodes.get('next').events.get('click')({isTrusted:false});
  assert.equal(window.nativeImeProbe().kind, kind);
  nodes.get('next').events.get('click')({isTrusted:true});
}
assert.deepEqual(shadows, ['closed']);
assert.equal(window.nativeImeProbe().kind, 'closed-shadow');
const limitWindow={},timers=[];
const literalWindow={};
vm.runInNewContext(script,{window:literalWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
  location:{search:'?literal=1'}});
for(const [kind,text] of [['json-value','{"value":"keep literal"}'],
  ['json-array','[{"text":"keep array"}]'],['json-terminal','{"editConfirmed":false,"contents":"keep inner"}'],
  ['json-unicode','{"value":"\u4e2d\ud83d\ude00"}']]){
  const observed=literalWindow.nativeImeProbe();
  assert.equal(observed.kind,kind);assert.equal(observed.value,text);assert.equal(observed.inputs,0);
  nodes.get('next').events.get('click')({isTrusted:true});
}
vm.runInNewContext(script,{window:limitWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
  location:{search:'?limits=1'},setTimeout:callback=>timers.push(callback)});
assert.equal(limitWindow.nativeImeProbe().maxlength,4);
nodes.get('next').events.get('click')({isTrusted:true});
assert.equal(limitWindow.nativeImeProbe().maxlength,8);
fields.findLast(node=>node.events.has('focus')).events.get('focus')();
assert.equal(timers.length,1);timers[0]();
assert.equal(limitWindow.nativeImeProbe().maxlength,4);
fields.findLast(node=>node.events.has('focus')).events.get('focus')();
nodes.get('next').events.get('click')({isTrusted:true});
assert.equal(limitWindow.nativeImeProbe().maxlength,2);
timers[1]();
assert.equal(limitWindow.nativeImeProbe().maxlength,2,'Old focus timers cannot change the next field');
const parentWindow={},handlers=new Map();
vm.runInNewContext(script,{window:parentWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
  location:{search:'?limits=1&frame=1'},addEventListener:(kind,callback)=>handlers.set(kind,callback)});
const iframe=document.body.children.find(node=>node.tag==='iframe');
assert.ok(iframe.src.startsWith('http://localhost:49153/ime-controls.html?'));
assert.equal(parentWindow.nativeImeProbe(),null);
const message={source:iframe.contentWindow,origin:'http://localhost:49153',data:{kind:'ime-limit-fixture',state:{value:'abc',maxlength:4}}};
handlers.get('message')({...message,origin:'http://foreign.invalid'});
handlers.get('message')({...message,source:{}});
assert.equal(parentWindow.nativeImeProbe(),null,'Unrelated frames cannot provide fixture evidence');
handlers.get('message')(message);
assert.equal(parentWindow.nativeImeProbe().isolatedChild,true);
assert.equal(parentWindow.nativeImeProbe().maxlength,4);
const gpuWindow={},animation=[];
const oldCreate=document.createElement;
let clears=0;
document.createElement=tag=>{
  const node=oldCreate(tag);
  if(tag==='canvas')node.getContext=()=>({
    COLOR_BUFFER_BIT:1,NO_ERROR:0,getExtension:()=>({UNMASKED_RENDERER_WEBGL:7}),
    getParameter:()=> 'fixture renderer, not device evidence',
    clearColor:()=>{},clear:()=>++clears,getError:()=>0
  });
  return node;
};
vm.runInNewContext(script,{window:gpuWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
  location:{search:'?limits=1&gpu=1'},requestAnimationFrame:callback=>animation.push(callback)});
assert.equal(gpuWindow.gpuResult.verified,true);
assert.equal(gpuWindow.gpuResult.frames,1);
animation.shift()();
assert.equal(gpuWindow.gpuResult.frames,2);
assert.equal(clears,2);
assert.equal(gpuWindow.nativeImeProbe().kind,'text-limit');
document.createElement=oldCreate;
const focusWindow={},focusTimers=[];
vm.runInNewContext(script,{window:focusWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
  location:{search:'?focus=1'},setTimeout:callback=>focusTimers.push(callback)});
for(const [index,kind] of ['focus-replaced','focus-removed'].entries()){
  let value=focusWindow.nativeFocusProbe();
  assert.equal(value.kind,kind);assert.equal(value.value,'abc');assert.equal(value.other,'next');
  fields.findLast(node=>node.events.has('focus')).focus();
  assert.equal(focusWindow.nativeFocusProbe().focusedOther,false);
  focusTimers[index]();value=focusWindow.nativeFocusProbe();
  assert.equal(value.focusedOther,true);assert.equal(value.detached,index===1);
  assert.equal(value.inputs,0);assert.equal(value.otherInputs,0);
  if(index===0){
    nodes.get('next').events.get('click')({isTrusted:true});
    focusTimers[0]();
    assert.equal(focusWindow.nativeFocusProbe().focusedOther,false,'Old focus timer cannot act on the next case');
  }
}
const previewWindow={};
vm.runInNewContext(script,{window:previewWindow,document,innerWidth:960,innerHeight:222,URLSearchParams,
  location:{search:'?preview=1'}});
assert.equal(previewWindow.nativeImeProbe().kind,'preview-cancel');
assert.equal(previewWindow.nativeImeProbe().value,'abc');
fields.findLast(node=>node.events.has('focus')).focus();
assert.deepEqual(Array.from(previewWindow.nativeImeProbe().selection),[1,2]);
assert.equal(previewWindow.nativeImeProbe().inputs,0);
const crashWindow={},crashHandlers=[],storage=new Map();
const crashDocument={...document,body:new Element('body'),cookie:''};
vm.runInNewContext(script,{window:crashWindow,document:crashDocument,innerWidth:960,innerHeight:222,
  URLSearchParams,location:{search:'?crash=1'},
  localStorage:{getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,value)},
  addEventListener:(kind,handler)=>crashHandlers.push([kind,handler])});
const protect=crashDocument.body.children.find(node=>node.textContent==='Protect tab');
assert.ok(protect);assert.equal(crashWindow.rendererFailureProbe().armed,false);
assert.equal(crashWindow.rendererFailureProbe().storage,null,'Reload must not reseed recovery evidence');
protect.events.get('click')({isTrusted:false});assert.equal(crashHandlers.length,0);
protect.events.get('click')({isTrusted:true});protect.events.get('click')({isTrusted:true});
assert.equal(crashHandlers.length,1);assert.equal(crashHandlers[0][0],'beforeunload');
let prevented=false;const leave={preventDefault:()=>prevented=true};crashHandlers[0][1](leave);
assert.equal(prevented,true);assert.equal(leave.returnValue,'');
assert.equal(crashWindow.seedRendererFailureData(),true);
assert.equal(crashWindow.rendererFailureProbe().storage,'owned');
assert.equal(crashWindow.rendererFailureProbe().cookie,true);
const childWindow={},childHandlers=new Map(),childDocument={...document,body:new Element('body')};
vm.runInNewContext(script,{window:childWindow,document:childDocument,innerWidth:960,innerHeight:222,
  URLSearchParams,location:{search:'?childcrash=1'},performance:{timeOrigin:12345},
  addEventListener:(kind,handler)=>childHandlers.set(kind,handler)});
const childFrame=childDocument.body.children.find(node=>node.tag==='iframe');
const reloadChild=childDocument.body.children.find(node=>node.textContent==='Reload child');
assert.equal(childFrame.src,'http://localhost:49153/ime-controls.html?childcrash=1&child=1&epoch=0');
assert.equal(childWindow.nativeChildCrashProbe().parent.value,'alpha');
assert.equal(childWindow.nativeChildCrashProbe().parentTime,12345);
const childMessage={source:childFrame.contentWindow,origin:'http://localhost:49153',
  data:{kind:'ime-limit-fixture',epoch:'0',state:{value:'alpha',inputs:0}}};
childHandlers.get('message')({...childMessage,origin:'http://foreign.invalid'});
assert.equal(childWindow.nativeChildCrashProbe().child,null);
childHandlers.get('message')(childMessage);
assert.equal(childWindow.nativeChildCrashProbe().child.value,'alpha');
reloadChild.events.get('click')({isTrusted:false});
assert.equal(childWindow.nativeChildCrashProbe().epoch,0);
reloadChild.events.get('click')({isTrusted:true});
assert.equal(childWindow.nativeChildCrashProbe().epoch,1);
assert.equal(childWindow.nativeChildCrashProbe().child,null);
childHandlers.get('message')(childMessage);
assert.equal(childWindow.nativeChildCrashProbe().child,null,'Late child messages must not certify a new document');
childHandlers.get('message')({...childMessage,data:{...childMessage.data,epoch:'1'}});
assert.equal(childWindow.nativeChildCrashProbe().child.value,'alpha');
assert.ok(childFrame.src.endsWith('epoch=1'));
console.log('IME fixture: multiline/secret/rich/closed-shadow state, selection and trusted navigation passed');

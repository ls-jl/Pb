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

const source=readFileSync(new URL('./fixtures/capture-audio.html',import.meta.url),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const status={state:'prompt'},button={getBoundingClientRect:()=>({toJSON:()=>({x:24,y:20,width:240,height:48})})};
const window={};let queries=0,requests=0;
vm.runInNewContext(source,{window,document:{querySelector:()=>button},navigator:{
  permissions:{query:async descriptor=>{assert.equal(descriptor.name,'microphone');++queries;return status;}},
  userActivation:{isActive:false},mediaDevices:{getUserMedia:()=>{++requests;throw Error('Must use trusted control');}}
}});
await Promise.resolve();await Promise.resolve();
const read=()=>JSON.parse(JSON.stringify(window.captureAudioProbe()));
assert.equal(queries,1);assert.equal(requests,0);assert.equal(read().permission,'prompt');
assert.deepEqual(read().permissionEvents,[]);button.onclick({isTrusted:false});assert.equal(requests,0);
for(const next of ['granted','prompt','granted','denied','prompt']){status.state=next;status.onchange();}
assert.deepEqual(read().permissionEvents,['granted','prompt','granted','denied','prompt']);
assert.equal(read().permission,'prompt');assert.equal(read().permissionError,'');
for(let i=0;i<30;++i)status.onchange();
assert.equal(read().permissionEvents.length,16);
assert.equal(requests,0);
console.log('Native audio fixture observes bounded permission events without granting or polling');

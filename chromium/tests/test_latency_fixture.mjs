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

const html = readFileSync(new URL('./fixtures/touch-latency.html', import.meta.url), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const handlers = new Map();
const callbacks = [];
const nodes = new Map(['marker', 'status'].map(key => [key, {style:{}}]));
let clock = 20;
const window = {addEventListener:(name, handler) => handlers.set(name, handler)};
vm.runInNewContext(script, {window, document:{getElementById:name => nodes.get(name)},
  innerWidth:960, innerHeight:222,
  performance:{now:() => clock}, requestAnimationFrame:callback => callbacks.push(callback)});
const event = {isTrusted:true, pointerType:'touch', pointerId:1, timeStamp:12,
  clientX:120, clientY:90, getCoalescedEvents:() => [{timeStamp:11}]};
handlers.get('pointerdown')({...event, isTrusted:false});
handlers.get('pointerdown')({...event, pointerType:'mouse'});
assert.equal(window.touchTiming.rows.length, 0);
handlers.get('pointerdown')(event);
assert.equal(window.touchTiming.active, 1);
assert.equal(window.touchTiming.rows[0].raf, null);
clock = 30;
callbacks.shift()();
assert.equal(window.touchTiming.rows[0].raf, 30);
handlers.get('pointerup')(event);
assert.equal(window.touchTiming.active, 0);
assert.equal(window.touchTiming.rows[0].coalesced[0], 11);
while (window.touchTiming.rows.length < 1024) handlers.get('pointermove')(event);
handlers.get('pointermove')(event);
assert.equal(window.touchTiming.rows.length, 1024);
assert.equal(window.touchTiming.overflow, 1);
console.log('Native timing fixture: trusted touch only, bounded records and distinct RAF timing passed');

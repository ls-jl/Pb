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
import assert from 'node:assert/strict'
import fs from 'node:fs'

const source = fs.readFileSync(new URL('../src/utils/browser-foreground.js', import.meta.url), 'utf8')
const { parseHomeConfiguration, SystemHomeObserver } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
const session = 'a'.repeat(32)
const registry = { PackageList: [{ Category: 'HOME', SystemApp: true, id: '222' }] }
const configuration = (value = registry) => JSON.stringify({ appId: '111', registry: JSON.stringify(value) })
const tick = () => new Promise(resolve => setTimeout(resolve, 0))
assert.deepEqual(parseHomeConfiguration(configuration()), { appId: '111', homeId: '222' })
for (const value of [null, {}, { PackageList: [] }, { PackageList: registry.PackageList.concat(registry.PackageList) },
  { PackageList: [{ Category: 'HOME', SystemApp: true, id: '111' }] },
  { PackageList: [{ Category: 'HOME', SystemApp: false, id: '222' }] },
  { PackageList: [{ Category: 'HOME', SystemApp: true, id: 222 }] },
  { PackageList: [{ Category: 'HOME', SystemApp: true, id: '../222' }] },
  { PackageList: Array(257).fill({ Category: 'OTHER' }) }]) {
  assert.equal(parseHomeConfiguration(configuration(value)), null)
}
for (const value of ['', '{', 'null', '{}', '{"appId":"111","registry":"bad"}'])
  assert.equal(parseHomeConfiguration(value), null)

let top = '111', now = 0, reads = 0, queries = 0
const closes = []
const manager = { getTopApp: () => { queries++; return top }, closeApp: (...args) => closes.push(args) }
const observer = new SystemHomeObserver(() => { reads++; return configuration() }, async () => ({ default: manager }), () => now)
observer.start(session); await tick()
observer.start(session); assert.equal(reads, 1, 'configuration IO is once per session, not each poll')
assert.equal(observer.observe(session, true, false), false)
const beforeIdle=queries
for(let i=0;i<20;i++)assert.equal(observer.observe(session,true,false),false)
assert.equal(queries,beforeIdle,'ordinary foreground watches do not add native calls')
top = '333' // The external keyboard or another app is not automatically Home.
for (now of [1000, 5000, 10000]) assert.equal(observer.observe(session, false, true), false)
top = '222'; now = 11000
assert.equal(observer.observe(session, false, true), false)
top = '333'; now = 12000
assert.equal(observer.observe(session, false, true), false, 'transient Home is not authority')
top = '222'; now = 13000
assert.equal(observer.observe(session, false, true), false)
now = 13500; assert.equal(observer.observe(session, false, true), false)
now = 14000; assert.equal(observer.observe(session, false, true), true)
assert.equal(observer.observe(session, false, true), false, 'Home confirms at most once')
observer.stop()
assert.deepEqual(closes, [], 'the observer must never close any MiniApp')

observer.start(session); await tick(); now = 0; top = '111'
assert.equal(observer.observe(session,true,false),false)
top = '333'
const native = {status:'ready',session,id:'owned-request',ageMs:20,
  foreground:false,keyboard:false,controlCenter:false}
for (const change of [{status:'uncertain'},{session:'b'.repeat(32)},{ageMs:501},{ageMs:-1},
  {id:''},{foreground:true},{keyboard:true},{controlCenter:true}]) {
  now += 2000
  assert.equal(observer.observe(session,false,true,{...native,...change}),false)
  now += 2000
  assert.equal(observer.observe(session,false,true,{...native,...change}),false)
}
assert.equal(observer.observe(session,false,true,native),false)
now += 500; assert.equal(observer.observe(session,false,true,native),false)
top = '444'; now += 600
assert.equal(observer.observe(session,false,true,native),false,'generic departure preserves the slow-IME grace')
now+=14000
assert.equal(observer.observe(session,false,true,native),true,'continuous departure expires after fifteen seconds')
observer.stop()

observer.start(session); await tick(); now = 0; top = '111'
assert.equal(observer.observe(session,true,false),false)
top = '222'
assert.equal(observer.observe(session,false,true),false)
now=1000
assert.equal(observer.observe(session,false,true,native),true,'additional native evidence does not reset known Home confirmation')
observer.stop()

observer.start(session); await tick(); now = 0; top = '222'
assert.equal(observer.observe(session, false, true), false)
now = 5000; assert.equal(observer.observe(session, false, true), false, 'must first observe the own foreground window')
top = '111'; assert.equal(observer.observe(session, true, false), false)
top = '222'; assert.equal(observer.observe(session, false, true), false)
now = 4999; assert.equal(observer.observe(session, false, true), false, 'clock rollback resets the interval')
now = 5999; assert.equal(observer.observe('b'.repeat(32), false, true), false)
assert.equal(observer.observe(session, true, true), false, 'page return cancels Home candidacy')
now = 7000; assert.equal(observer.observe(session, false, true), false)
now = 9000; assert.equal(observer.observe(session, false, false), false, 'no active IME means normal hide owns shutdown')

let resolveOld
const late = new SystemHomeObserver(configuration, () => new Promise(resolve => { resolveOld = resolve }))
late.start(session); await tick(); late.stop(); resolveOld({ default: manager }); await tick()
assert.equal(late.manager, null, 'late imports cannot revive stopped observers')
late.start('b'.repeat(32)); await tick()
const resolvePrevious = resolveOld
late.start('c'.repeat(32)); await tick()
resolvePrevious({ default: manager }); await tick()
assert.equal(late.manager, null, 'old-session imports cannot attach to a new session')
resolveOld({ default: manager }); await tick()
assert.equal(late.manager, manager)
late.stop()

let loads = 0
const absent = new SystemHomeObserver(() => '{}', async () => { loads++; return manager })
absent.start(session); await tick(); assert.equal(loads, 0)
const nativeOnly = new SystemHomeObserver(() => '{}', async () => {throw Error('must not be needed')},()=>now)
nativeOnly.start(session);await tick();now=0
assert.equal(nativeOnly.observe(session,true,false,{...native,id:'host-scene',foreground:true}),false)
for(now of [1000,5000,10000])
  assert.equal(nativeOnly.observe(session,false,false,{...native,id:'host-scene',keyboard:true}),false,
    'a slow external input method is not departure after terminal reset')
now=11000;assert.equal(nativeOnly.observe(session,false,false,{...native,id:'host-scene'}),false)
now=21000;assert.equal(nativeOnly.observe(session,false,false,{...native,id:'host-scene'}),false,
  'ten-second input-method return gaps remain protected even with no visible keyboard')
now=26000;assert.equal(nativeOnly.observe(session,false,false,{...native,id:'host-scene'}),true,
  'session-level evidence survives removed keyboard files and an unavailable $am registry')
nativeOnly.stop()
const slowReturn = new SystemHomeObserver(() => '{}', async () => null,()=>now)
slowReturn.start(session);now=0
slowReturn.observe(session,true,false,{...native,foreground:true})
now=1000;assert.equal(slowReturn.observe(session,false,false,native),false)
now=11000;assert.equal(slowReturn.observe(session,false,false,native),false)
now=12000;assert.equal(slowReturn.observe(session,true,false,{...native,foreground:true}),false)
now=13000;assert.equal(slowReturn.observe(session,false,false,native),false)
now=27000;assert.equal(slowReturn.observe(session,false,false,native),false,'returning foreground resets the departure deadline')
now=28000;assert.equal(slowReturn.observe(session,false,false,native),true)
slowReturn.stop()
const rejected = new SystemHomeObserver(configuration, async () => { throw new Error('unsupported') })
rejected.start(session); await tick(); assert.equal(rejected.manager, null)
const broken = new SystemHomeObserver(configuration, async () => ({ getTopApp() { throw new Error('disabled') } }))
broken.start(session); await tick(); assert.equal(broken.observe(session, false, true), false)
assert.equal(broken.manager, null)
console.log('Production system Home observer: typed registry, IME exclusion, stable confirmation, optional module and generation passed')

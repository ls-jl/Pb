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
import { test } from 'node:test'

const source = fs.readFileSync(new URL('../src/utils/browser-foreground.js', import.meta.url), 'utf8')
const { SystemHomeObserver, parseHomeConfiguration } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
const first = 'a'.repeat(32), second = 'b'.repeat(32)
const configuration = (appId = '111', homeId = '222') => JSON.stringify({
  appId, registry: JSON.stringify({ PackageList: [{ Category: 'HOME', SystemApp: true, id: homeId }] }),
})
const tick = () => new Promise(resolve => setTimeout(resolve, 0))
const snapshot = observer => ({
  generation: observer.generation, session: observer.session, configuration: observer.configuration,
  manager: observer.manager, ownerSeen: observer.ownerSeen, since: observer.since,
  departureKind: observer.departureKind, confirmed: observer.confirmed,
})
const scene = { status: 'ready', session: first, id: 'host-scene', ageMs: 1,
  foreground: false, keyboard: false, controlCenter: false }

const imeConfiguration = () => configuration()
const officialOwner = (current = () => true) => ({ session: first,
  id: '04942fa3-83e6-43a5-8483-3d8e59d1a962', backend: 'global', uuid: 'native-ime-uuid', current })

test('Y02 split trusted input registry supplies IME identity without replacing original HOME', () => {
  const primary = { PackageList: [
    { Category: 'HOME', SystemApp: true, id: '8080222437664451' },
    { Category: 'SCANTRANS', SystemApp: true, id: '8080252464522508' },
  ] }
  const input = { Category: 'Youdao_IM', SystemApp: true, id: '8001666679481944' }
  const parse = (items, extra = {}) => parseHomeConfiguration(JSON.stringify({
    appId: '8001237796221269', registry: JSON.stringify(primary),
    inputRegistry: JSON.stringify({ PackageList: items }), ...extra,
  }))
  const home = { appId: '8001237796221269', homeId: '8080222437664451' }
  assert.deepEqual(parse([input]), { ...home, inputMethodId: input.id })
  assert.deepEqual(parse([{ ...input, Category: 'IM_PANEL_DICT' }]), { ...home, inputMethodId: input.id })
  assert.deepEqual(parse([input, { ...input, Category: 'IM_PANEL_DICT' }]), { ...home, inputMethodId: input.id })
  assert.deepEqual(parse([input, { Category: 'HOME', SystemApp: true, id: '999' }]),
    { ...home, inputMethodId: input.id }, 'optional input registry must not replace the original Home ID')
  for (const items of [[], [input, { ...input, id: '444' }], [{ ...input, SystemApp: false }],
    [{ ...input, id: 333 }], [{ ...input, id: '../333' }],
    [{ ...input, id: home.appId }], [{ ...input, id: home.homeId }],
    [input, { Category: 'OTHER', SystemApp: true, id: input.id }],
    [{ ...input, Category: 'SomeOtherIME' }], Array(257).fill(input)]) {
    assert.deepEqual(parse(items), home, 'untrusted or conflicting identity cannot become an IME mapping')
  }
  for (const inputRegistry of [undefined, '', '{', 'null', '{}', '[]', {}, null]) {
    assert.deepEqual(parse([], { inputRegistry }), home)
  }
  const withPrimary = { PackageList: [...primary.PackageList, { ...input, Category: 'IM_PANEL_DICT' }] }
  assert.deepEqual(parse([input], { registry: JSON.stringify(withPrimary) }), { ...home, inputMethodId: input.id })
  assert.deepEqual(parse([{ ...input, id: '444' }], { registry: JSON.stringify(withPrimary) }), home,
    'conflicting IDs across both trusted registries are not resolved by guessing')
})

test('only a current owned official request resets generic departure, independent of the external app ID', async () => {
  let now = 0, top = '333', owned = true
  const observer = new SystemHomeObserver(imeConfiguration, async () => ({ getTopApp: () => top }), () => now)
  observer.start(first); await tick(); observer.ownerSeen = true
  const proof = officialOwner(() => owned)
  for (now of [0, 15000, 30000, 60000]) {
    top = now === 30000 ? '444' : '333'
    assert.equal(observer.observe(first, false, true, scene, proof), false)
    assert.equal(observer.since, null)
  }
  owned = false
  assert.equal(observer.observe(first, false, true, scene, proof), false)
  now += 14999
  assert.equal(observer.observe(first, false, true, scene, proof), false)
  now += 1
  assert.equal(observer.observe(first, false, true, scene, proof), true,
    'an old top IME cannot retain a completed request')
  observer.stop()
})

for (const invalid of ['boolean-only', 'foreign-session', 'bad-id', 'empty-ime-uuid',
  'textarea', 'not-current', 'throws']) {
  test(`official retention rejects ${invalid} without weakening native departure`, async () => {
    let now = 0
    const proof = officialOwner()
    if (invalid === 'foreign-session') proof.session = second
    if (invalid === 'bad-id') proof.id = 'not-a-native-request'
    if (invalid === 'empty-ime-uuid') proof.uuid = ''
    if (invalid === 'textarea') proof.backend = 'textarea'
    if (invalid === 'not-current') proof.current = () => false
    if (invalid === 'throws') proof.current = () => { throw Error('detached owner') }
    const observer = new SystemHomeObserver(imeConfiguration,
      async () => ({ getTopApp: () => '333' }), () => now)
    observer.start(first); await tick(); observer.ownerSeen = true
    const supplied = invalid === 'boolean-only' ? null : proof
    assert.equal(observer.observe(first, false, true, scene, supplied), false)
    now = 15000
    assert.equal(observer.observe(first, false, true, scene, supplied), true)
    observer.stop()
  })
}

for (const keyboard of [false, true]) {
  test(`authoritative Home still wins over a current official request (host keyboard=${keyboard})`, async () => {
    let now = 0
    const observer = new SystemHomeObserver(imeConfiguration, async () => ({ getTopApp: () => '222' }), () => now)
    observer.start(first); await tick(); observer.ownerSeen = true
    const proof = officialOwner(() => assert.fail('Home must not consult IME retention'))
    assert.equal(observer.observe(first, false, true, { ...scene, keyboard }, proof), false)
    now = 1000
    assert.equal(observer.observe(first, false, true, { ...scene, keyboard }, proof), true)
    observer.stop()
  })
}

for (const replacement of ['stop', 'session']) {
  test(`IME ownership validation cannot mutate a reentrant ${replacement}`, async () => {
    let expected
    const observer = new SystemHomeObserver(imeConfiguration, async () => ({ getTopApp: () => '333' }), () => 10000)
    observer.start(first); await tick(); observer.ownerSeen = true
    const proof = officialOwner(() => {
      observer.stop()
      if (replacement === 'session') observer.start(second)
      expected = snapshot(observer)
      return true
    })
    assert.equal(observer.observe(first, false, true, scene, proof), false)
    assert.deepEqual(snapshot(observer), expected)
    observer.stop(); await tick()
  })
}

test('configuration return cannot overwrite a reentrant replacement session', async () => {
  let reads = 0, expected
  const manager = { getTopApp: () => '311' }
  const observer = new SystemHomeObserver(() => {
    if (++reads === 1) {
      observer.start(second)
      expected = snapshot(observer)
      return configuration()
    }
    return configuration('311', '322')
  }, async () => manager)
  observer.start(first)
  assert.deepEqual(snapshot(observer), expected)
  await tick()
  assert.equal(observer.manager, manager)
  assert.deepEqual(observer.configuration, { appId: '311', homeId: '322' })
  observer.stop()
})

for (const throws of [false, true]) {
  test(`stopped configuration read cannot start a module import (throws=${throws})`, async () => {
    let loads = 0, expected
    const observer = new SystemHomeObserver(() => {
      observer.stop()
      expected = snapshot(observer)
      if (throws) throw Error('old native read')
      return configuration()
    }, async () => { loads++; return { getTopApp: () => '111' } })
    observer.start(first)
    assert.deepEqual(snapshot(observer), expected)
    await tick()
    assert.equal(loads, 0)
  })
}

for (const branch of ['visible-owner', 'legacy-home', 'native-departure']) {
  for (const replacement of ['stop', 'restart-same', 'replace']) {
    test(`${branch} query return cannot mutate ${replacement} owner`, async () => {
      let expected
      const manager = { getTopApp() {
        if (replacement === 'stop') observer.stop()
        else {
          observer.stop()
          observer.start(replacement === 'replace' ? second : first)
        }
        expected = snapshot(observer)
        return branch === 'visible-owner' ? '111' : '222'
      } }
      const observer = new SystemHomeObserver(configuration, async () => manager, () => 5000)
      observer.start(first); await tick()
      if (branch !== 'visible-owner') observer.ownerSeen = true
      assert.equal(observer.observe(first, branch === 'visible-owner', true,
        branch === 'native-departure' ? scene : null), false)
      assert.deepEqual(snapshot(observer), expected)
      observer.stop()
      await tick()
      assert.equal(observer.manager, null)
    })
  }
}

for (const native of [false, true]) {
  test(`old failing query leaves a replacement manager and departure intact (native=${native})`, async () => {
    const replacementManager = { getTopApp: () => '222' }
    let expected
    const manager = { getTopApp() {
      observer.stop(); observer.start(second)
      // Model a nested native loop delivering the new import and foreground
      // observations before the old call throws back into its original stack.
      observer.manager = replacementManager
      observer.ownerSeen = true
      observer.since = 4000
      observer.departureKind = 'home'
      expected = snapshot(observer)
      throw Error('disabled old native object')
    } }
    const observer = new SystemHomeObserver(configuration, async () => replacementManager, () => 5000)
    observer.start(first); await tick(); observer.manager = manager
    observer.ownerSeen = true
    assert.equal(observer.observe(first, false, true, native ? scene : null), false)
    assert.deepEqual(snapshot(observer), expected)
    observer.stop(); await tick()
  })
}

test('current native failure still disables only its manager and preserves generic grace', async () => {
  let now = 0
  const observer = new SystemHomeObserver(configuration,
    async () => ({ getTopApp() { throw Error('disabled current object') } }), () => now)
  observer.start(first); await tick(); observer.ownerSeen = true
  assert.equal(observer.observe(first, false, true, scene), false)
  assert.equal(observer.manager, null)
  now = 14999; assert.equal(observer.observe(first, false, true, scene), false)
  now = 15000; assert.equal(observer.observe(first, false, true, scene), true)
  observer.stop()
})

test('stop before the import task prevents the native module load', async () => {
  let loads = 0
  const observer = new SystemHomeObserver(configuration, async () => { loads++; return null })
  observer.start(first); observer.stop(); await tick()
  assert.equal(loads, 0)
  assert.equal(observer.manager, null)
})

test('a late module is rejected before reading its native export properties', async () => {
  let resolve, getters = 0
  const observer = new SystemHomeObserver(configuration, () => new Promise(done => { resolve = done }))
  observer.start(first); await tick(); observer.stop()
  resolve({ get default() { getters++; return { getTopApp: () => '111' } } })
  await tick()
  assert.equal(getters, 0)
  assert.equal(observer.manager, null)
})

for (const property of ['default', 'getTopApp']) {
  test(`a module ${property} getter cannot revive a stopped observer`, async () => {
    const manager = { getTopApp: () => '111' }
    const module = { default: manager }
    const observer = new SystemHomeObserver(configuration, async () => module)
    Object.defineProperty(property === 'default' ? module : manager, property, { get() {
      observer.stop()
      return property === 'default' ? manager : () => '111'
    } })
    observer.start(first); await tick()
    assert.equal(observer.session, '')
    assert.equal(observer.manager, null)
  })
}

test('departure time observation cannot confirm a replacement session', async () => {
  let expected
  const observer = new SystemHomeObserver(configuration, async () => null, () => {
    observer.stop(); observer.start(second)
    expected = snapshot(observer)
    return 10000
  })
  observer.start(first); await tick()
  observer.ownerSeen = true
  assert.equal(observer.observe(first, false, true, scene), false)
  assert.deepEqual(snapshot(observer), expected)
  observer.stop(); await tick()
})

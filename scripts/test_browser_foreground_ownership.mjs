import assert from 'node:assert/strict'
import fs from 'node:fs'
import { test } from 'node:test'

const source = fs.readFileSync(new URL('../src/utils/browser-foreground.js', import.meta.url), 'utf8')
const { SystemHomeObserver } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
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

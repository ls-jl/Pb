const { test } = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const { webcrypto } = require('node:crypto')
const { readFileSync } = require('node:fs')
const path = require('node:path')
test('handoff is bounded, own-page scoped, tab scoped, expiring and reversible', async () => {
  const listeners = {}, rules = [], local = {}, memory = {}, id = 'aniokpehokacmabpdfnmkfadjbpoclbi'
  const context = vm.createContext({ console, URL, Uint8Array, Date, crypto: webcrypto,
    navigator: { userAgent: 'Chrome/150.0.7871.256' }, chrome: {
      runtime: { id, getURL: p => 'chrome-extension://' + id + '/' + p, onInstalled: { addListener() {} }, onStartup: { addListener() {} }, onMessage: { addListener(fn) { listeners.message = fn } } },
      storage: { local: { get: async () => local, set: async v => Object.assign(local, v) },
        session: { get: async () => memory, set: async v => Object.assign(memory, v), remove: async key => delete memory[key] } },
      declarativeNetRequest: { updateDynamicRules: async value => rules.push(value) }, tabs: { onRemoved: { addListener(fn) { listeners.removed = fn } } },
    } })
  context.importScripts = file => vm.runInContext(readFileSync(path.join(__dirname, '..', file), 'utf8'), context)
  vm.runInContext(readFileSync(path.join(__dirname, '../background.js'), 'utf8'), context)
  await vm.runInContext('ready', context)
  const sender = { id, url: 'https://www.douyin.com/?recommend=1', tab: { id: 1 }, frameId: 0 }
  const call = (message, from = sender) => new Promise(resolve => listeners.message(message, from, resolve))
  assert.equal(rules[0].addRules.length, 2)
  for (const from of [{ ...sender, id: 'evil' }, { ...sender, frameId: 1 }, { ...sender, url: 'https://evil.test/' }])
    assert.equal(listeners.message({ op: 'bootstrap' }, from, () => assert.fail()), false)
  const result = await call({ op: 'handoff', source: 'https://evil.test/', items: [{ id: '7356906132482428172', title: '公开视频', cookie: 'secret' }] })
  assert.equal(result.ok, true)
  const url = new URL(result.data.url), token = url.searchParams.get('queue'), app = { ...sender, url: url.href }
  const queue = await call({ op: 'queue', token }, app)
  assert.equal(queue.data.source, 'https://www.douyin.com/?recommend=1&from_nav=1')
  assert.ok(!JSON.stringify(queue).includes('secret'))
  assert.equal((await call({ op: 'queue', token }, { ...app, tab: { id: 2 } })).ok, false)
  const video = await call({ op: 'context' }, { ...sender, url: 'https://www.douyin.com/video/7356906132482428172' })
  assert.equal(video.data.token, token)
  assert.equal((await call({ op: 'fetch', url: 'https://evil.test/' })).ok, false)
  await call({ op: 'setEnabled', enabled: false })
  assert.equal(rules.at(-1).addRules.length, 0)
  assert.equal(vm.runInContext('queues.size', context), 0)
  assert.equal((await call({ op: 'handoff', items: queue.data.items })).ok, false)
  assert.equal(memory.queues, undefined)
})

// Production worker with explicit storage/network/extension transport doubles.
// These are lifecycle and boundary tests, not real-site or native API evidence.
const assert = require('node:assert/strict')
const { test } = require('node:test')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
test('worker scopes native document IDs, rejects fetch proxies and retires cancelled requests', async () => {
  const root = path.join(__dirname, '..'), listeners = {}, requested = [], rules = []
  const context = vm.createContext({ console, URL, AbortController, TextDecoder, Uint8Array, setTimeout, clearTimeout,
    navigator: { userAgent: 'Chrome/150.0.7871.256' },
    chrome: { runtime: { id: 'test-extension', onInstalled: { addListener() {} }, onStartup: { addListener() {} },
      onMessage: { addListener(fn) { listeners.message = fn } } },
      storage: { local: { get: async () => ({ enabled: true }), set: async () => {} } },
      declarativeNetRequest: { updateDynamicRules: async value => rules.push(value) },
      windows: { getCurrent: async () => ({ width: 568, height: 1210 }) },
      tabs: { onRemoved: { addListener(fn) { listeners.removed = fn } } } },
    fetch: async url => {
      assert.equal(url.origin, 'https://api.bilibili.com'); requested.push(url.href)
      return new Response(JSON.stringify({ code: -101, data: { isLogin: false } }), { headers: { 'content-type': 'application/json' } })
    },
  })
  context.importScripts = (...names) => names.forEach(name => vm.runInContext(fs.readFileSync(path.join(root, name), 'utf8'), context))
  vm.runInContext(fs.readFileSync(path.join(root, 'background.js'), 'utf8'), context)
  await vm.runInContext('ready', context)
  assert.equal(rules[0].addRules.length, 5)
  const documentRules = rules[0].addRules.filter(r => r.condition.resourceTypes.includes('main_frame')).map(r => new RegExp(r.condition.regexFilter))
  for (const url of ['https://www.bilibili.com/', 'https://m.bilibili.com/search?keyword=a',
    'https://www.bilibili.com/video/BV1FR1azREux/?p=2', 'https://search.bilibili.com/all?keyword=b']) assert.ok(documentRules.some(r => r.test(url)))
  for (const url of ['https://www.bilibili.com/bangumi/play/ep1', 'https://www.bilibili.com/video/av123',
    'https://space.bilibili.com/', 'https://search.bilibili.com/all-else', 'https://www.bilibili.com.evil.test/']) assert.ok(!documentRules.some(r => r.test(url)))
  const sender = { id: 'test-extension', tab: { id: 1 }, documentId: 'ABCDEFAB-1234-ABCD-1234-ABCDEF123456', url: 'https://www.bilibili.com/' }
  const call = message => new Promise(resolve => listeners.message(message, sender, resolve))
  const bootstrap = await call({ op: 'bootstrap' })
  assert.equal(bootstrap.data.bounds.width, 568)
  assert.equal(listeners.message({ op: 'bootstrap' }, { ...sender, url: 'https://evil.test/' }, () => assert.fail()), false)
  assert.equal(listeners.message({ op: 'bootstrap' }, { ...sender, id: 'someone-else' }, () => assert.fail()), false)
  const proxy = await call({ op: 'fetch', url: 'https://evil.test/', id: '2' })
  assert.equal(proxy.ok, false); assert.equal(requested.length, 0)
  const account = await call({ op: 'account', id: '3' })
  assert.equal(account.ok, true); assert.equal(account.data.loggedIn, false)
  await call({ op: 'cancel', id: '5' })
  const old = await call({ op: 'account', id: '4' })
  assert.equal(old.ok, false); assert.equal(requested.length, 1)
  assert.equal((await call({ op: 'account', id: '6' })).ok, true)
  listeners.removed(1)
  assert.equal(vm.runInContext('running.size + cancelledBefore.size', context), 0)
})

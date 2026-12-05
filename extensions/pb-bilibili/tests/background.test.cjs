// Production worker with explicit storage/network/extension transport doubles.
// These are lifecycle and boundary tests, not real-site or native API evidence.
const assert = require('node:assert/strict')
const { test } = require('node:test')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
test('worker scopes native document IDs, rejects fetch proxies and retires cancelled requests', async () => {
  const root = path.join(__dirname, '..'), listeners = {}, requested = [], rules = []
  const context = vm.createContext({ console, URL, URLSearchParams, AbortController, TextDecoder, Uint8Array, setTimeout, clearTimeout,
    navigator: { userAgent: 'Chrome/150.0.7871.256' },
    chrome: { runtime: { id: 'test-extension', getURL: file => 'chrome-extension://test-extension/' + file,
      onInstalled: { addListener() {} }, onStartup: { addListener() {} },
      onMessage: { addListener(fn) { listeners.message = fn } } },
      storage: { local: { get: async () => ({ enabled: true }), set: async () => {} } },
      declarativeNetRequest: { updateDynamicRules: async value => rules.push({ ...value, scope: 'dynamic' }),
        updateSessionRules: async value => rules.push({ ...value, scope: 'session' }) },
      windows: { getCurrent: async () => ({ width: 568, height: 1210 }) },
      tabs: { onRemoved: { addListener(fn) { listeners.removed = fn } } } },
    fetch: async (url, options) => {
      assert.equal(options.credentials, 'include')
      assert.ok(['https://api.bilibili.com', 'https://www.bilibili.com', 'https://search.bilibili.com'].includes(url.origin)); requested.push(url.href)
      if (url.origin !== 'https://api.bilibili.com') return new Response('<html><body>Server-rendered fixture</body></html>')
      return new Response(JSON.stringify({ code: -101, data: { isLogin: false } }), { headers: { 'content-type': 'application/json' } })
    },
  })
  context.importScripts = (...names) => names.forEach(name => vm.runInContext(fs.readFileSync(path.join(root, name), 'utf8'), context))
  vm.runInContext(fs.readFileSync(path.join(root, 'background.js'), 'utf8'), context)
  await vm.runInContext('ready', context)
  const installed = rules.flatMap(value => value.addRules)
  assert.equal(installed.length, 9)
  assert.ok(rules.find(value => value.scope === 'dynamic').addRules.every(rule => rule.action.type !== 'redirect'))
  const documentRules = installed.filter(r => r.condition.resourceTypes.includes('main_frame')).map(r => new RegExp(r.condition.regexFilter))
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
  const app = { ...sender, tab: undefined, frameId: 0, url: 'chrome-extension://test-extension/app.html?route=home' }
  const appCall = message => new Promise(resolve => listeners.message(message, app, resolve))
  assert.equal((await appCall({ op: 'bootstrap', id: '1' })).ok, true)
  assert.equal((await appCall({ op: 'account', id: '2' })).data.loggedIn, false)
  const markup = await appCall({ op: 'listingMarkup', kind: 'search', keyword: 'hello&world', page: 1, id: '3', url: 'https://evil.test/' })
  assert.equal(new URL(markup.data.source).origin, 'https://search.bilibili.com')
  assert.equal(new URL(markup.data.source).searchParams.get('keyword'), 'hello&world')
  assert.equal((await appCall({ op: 'listingMarkup', kind: 'other', id: '4' })).ok, false)
  for (const url of ['chrome-extension://another/app.html?route=home', 'chrome-extension://test-extension/tests/player-probe.html?route=home',
    'chrome-extension://test-extension/app.html?route=video', 'pb://test-extension/app.html?route=home']) {
    assert.equal(listeners.message({ op: 'bootstrap' }, { ...app, url }, () => assert.fail()), false)
  }
  assert.equal(listeners.message({ op: 'bootstrap' }, { ...app, frameId: 1 }, () => assert.fail()), false)
  const redirects = installed.filter(rule => rule.action.type === 'redirect')
  const core = require('../core.js')
  for (const url of ['https://www.bilibili.com/', 'https://www.bilibili.com/?pb_bili_view=me',
    'https://search.bilibili.com/all?keyword=%E4%B8%AD%E6%96%87%26test&order=pubdate', 'https://m.bilibili.com/search?keyword=test']) {
    const rule = redirects.find(rule => new RegExp(rule.condition.regexFilter).test(url))
    assert.ok(rule)
    const groups = new RegExp(rule.condition.regexFilter).exec(url)
    const target = rule.action.redirect.regexSubstitution.replace(/\\([0-9])/g, (_, n) => groups[Number(n)] || '')
    assert.equal(core.appSource(target, 'chrome-extension://test-extension/app.html'), core.canonical(url))
  }
  for (const url of ['https://www.bilibili.com/video/BV1FR1azREux/', 'https://www.bilibili.com/bangumi/play/ep1', 'https://search.bilibili.com/article'])
    assert.ok(!redirects.some(rule => new RegExp(rule.condition.regexFilter).test(url)))
  await appCall({ op: 'listingMarkup', kind: 'search', keyword: 'new', order: 'pubdate', page: 2, id: '8' })
  assert.equal(new URL(requested.at(-1)).pathname, '/video')
  assert.equal(new URL(requested.at(-1)).searchParams.get('page'), '2')
  context.fetch = async () => new Response(JSON.stringify({ code: 0, data: { v_voucher: 'private-fixture-token' } }))
  await assert.rejects(vm.runInContext('fetchData("/x/web-interface/wbi/search/type", {}, undefined)', context),
    error => error.message.includes('要求验证') && !error.message.includes('private-fixture-token'))
  context.fetch = async () => new Response(JSON.stringify({ code: 0, data: { result: [] } }))
  assert.equal((await vm.runInContext('fetchData("/x/web-interface/wbi/search/type", {}, undefined)', context)).result.length, 0)
  context.fetch = async () => new Response(JSON.stringify({ code: 0, data: {} }))
  await assert.rejects(vm.runInContext('fetchData("/x/web-interface/wbi/search/type", {}, undefined)', context), /列表数据暂不可用/)
})

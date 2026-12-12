// Production worker with explicit storage/network/extension transport doubles.
// These are lifecycle and boundary tests, not real-site or native API evidence.
const assert = require('node:assert/strict')
const { test } = require('node:test')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
test('worker scopes native document IDs, rejects fetch proxies and retires cancelled requests', async () => {
  const root = path.join(__dirname, '..'), listeners = {}, requested = [], rules = [], rulesets = []
  const context = vm.createContext({ console, URL, URLSearchParams, AbortController, TextDecoder, Uint8Array, setTimeout, clearTimeout,
    navigator: { userAgent: 'Chrome/150.0.7871.256' },
    chrome: { runtime: { id: 'test-extension', getURL: file => 'chrome-extension://test-extension/' + file,
      onInstalled: { addListener() {} }, onStartup: { addListener() {} },
      onMessage: { addListener(fn) { listeners.message = fn } } },
      storage: { local: { get: async () => ({ enabled: true }), set: async () => {} } },
      declarativeNetRequest: { updateDynamicRules: async value => rules.push({ ...value, scope: 'dynamic' }),
        updateSessionRules: async value => rules.push({ ...value, scope: 'session' }),
        updateEnabledRulesets: async value => rulesets.push(value) },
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
  const installed = rules.flatMap(value => value.addRules || [])
  assert.equal(installed.length, 12)
  assert.ok(installed.every(rule => rule.action.type !== 'redirect'), 'redirects belong to the static ruleset')
  // Earlier builds' session redirects and dynamic rules are retired.
  assert.equal(JSON.stringify(rules.find(value => value.scope === 'session').removeRuleIds), '[6,10,11,12]')
  assert.equal(JSON.stringify(rulesets), '[{"enableRulesetIds":["light_pages"]}]')
  const documentRules = installed.filter(r => r.condition.resourceTypes.includes('main_frame')).map(r => new RegExp(r.condition.regexFilter))
  for (const url of ['https://www.bilibili.com/', 'https://m.bilibili.com/search?keyword=a', 'https://www.bilibili.com/zh-Hans/video/BV1FR1azREux/',
    'https://www.bilibili.com/video/BV1FR1azREux/?p=2', 'https://search.bilibili.com/all?keyword=b', 'https://search.bilibili.com/zh-Hans/all?keyword=b',
    'https://space.bilibili.com/42', 'https://space.bilibili.com/zh-Hans/42/dynamic', 'https://space.bilibili.com/42/upload/video?x=1', 'https://m.bilibili.com/space/42',
    'https://live.bilibili.com/7', 'https://live.bilibili.com/h5/7?x=1', 'https://www.bilibili.com/opus/608843809283632851', 'https://m.bilibili.com/opus/1?a=b',
    'https://www.bilibili.com/bangumi/play/ss28747', 'https://www.bilibili.com/zh-Hans/bangumi/play/ep307247?from=x', 'https://m.bilibili.com/bangumi/play/ep1',
    'https://passport.bilibili.com/login', 'https://passport.bilibili.com/login?gourl=x', 'https://passport.bilibili.com/h5-app/passport/login',
    'https://account.bilibili.com/account/setting', 'https://account.bilibili.com/account/face/upload/']) assert.ok(documentRules.some(r => r.test(url)), url)
  for (const url of ['https://www.bilibili.com/bangumi/media/md1', 'https://www.bilibili.com/video/av123',
    'https://space.bilibili.com/', 'https://space.bilibili.com/42/favlist', 'https://space.bilibili.com/42x', 'https://live.bilibili.com/', 'https://live.bilibili.com/p/eden/area-tags', 'https://www.bilibili.com/opus/', 'https://www.bilibili.com/read/cv1', 'https://search.bilibili.com/all-else', 'https://www.bilibili.com.evil.test/',
    'https://passport.bilibili.com/account/security', 'https://passport.bilibili.com/loginx', 'https://account.bilibili.com/account/home',
    'https://account.bilibili.com/account/settingx', 'https://account.bilibili.com/account/face/mall']) assert.ok(!documentRules.some(r => r.test(url)), url)
  for (const url of ['https://www.bilibili.com/bangumi/play/ss', 'https://www.bilibili.com/bangumi/media/md1']) assert.ok(!documentRules.some(r => r.test(url)), url)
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
  // Static redirects carry the stable ID derived from the manifest key.
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json')))
  const stableId = [...require('node:crypto').createHash('sha256').update(Buffer.from(manifest.key, 'base64')).digest().subarray(0, 16)]
    .flatMap(x => [x >> 4, x & 15]).map(x => String.fromCharCode(97 + x)).join('')
  assert.deepEqual(manifest.declarative_net_request.rule_resources, [{ id: 'light_pages', enabled: true, path: 'rules.json' }])
  const core = require('../core.js')
  const staticRules = JSON.parse(fs.readFileSync(path.join(root, 'rules.json')))
  // Video pages go straight to the locale path the site would reload into.
  const video = staticRules.find(rule => rule.id === 13), videoPattern = new RegExp(video.condition.regexFilter)
  const videoTarget = url => { const m = videoPattern.exec(url); return m && video.action.redirect.regexSubstitution.replace(/\\([0-9])/g, (_, n) => m[Number(n)] || '') }
  assert.equal(videoTarget('https://www.bilibili.com/video/BV1FR1azREux/?p=2'), 'https://www.bilibili.com/zh-Hans/video/BV1FR1azREux/?p=2')
  assert.equal(videoTarget('https://m.bilibili.com/video/BV1FR1azREux'), 'https://www.bilibili.com/zh-Hans/video/BV1FR1azREux/')
  for (const url of ['https://www.bilibili.com/zh-Hans/video/BV1FR1azREux/', 'https://www.bilibili.com/video/av1/', 'https://www.bilibili.com/video/BV1FR1azREux/extra'])
    assert.equal(videoTarget(url), null)
  assert.equal(core.canonical(videoTarget('https://www.bilibili.com/video/BV1FR1azREux/?p=2&x=1')), 'https://www.bilibili.com/video/BV1FR1azREux/?p=2')
  const redirects = staticRules.filter(rule => rule.id !== 13)
  assert.ok(redirects.every(rule => rule.action.type === 'redirect' && rule.condition.resourceTypes.join() === 'main_frame' &&
    rule.action.redirect.regexSubstitution.startsWith('chrome-extension://' + stableId + '/app.html?route=')))
  for (const rule of redirects) rule.action.redirect.regexSubstitution = rule.action.redirect.regexSubstitution.replace(stableId, 'test-extension')
  for (const url of ['https://www.bilibili.com/', 'https://www.bilibili.com/zh-Hans', 'https://www.bilibili.com/zh-Hans/?pb_bili_view=settings',
    'https://search.bilibili.com/zh-Hans/all?keyword=a&order=click', 'https://search.bilibili.com/zh-Hans/video?keyword=b',
    'https://www.bilibili.com/?pb_bili_view=me',
    'https://search.bilibili.com/all?keyword=%E4%B8%AD%E6%96%87%26test&order=pubdate', 'https://m.bilibili.com/search?keyword=test',
    'https://search.bilibili.com/upuser?keyword=u', 'https://search.bilibili.com/zh-Hans/bangumi?keyword=b', 'https://search.bilibili.com/live?keyword=l',
    'https://search.bilibili.com/pgc?keyword=p', 'https://search.bilibili.com/article?keyword=c', 'https://search.bilibili.com/?keyword=root',
    'https://account.bilibili.com/account/home', 'https://account.bilibili.com/account/home/']) {
    const rule = redirects.find(rule => new RegExp(rule.condition.regexFilter).test(url))
    assert.ok(rule)
    const groups = new RegExp(rule.condition.regexFilter).exec(url)
    const target = rule.action.redirect.regexSubstitution.replace(/\\([0-9])/g, (_, n) => groups[Number(n)] || '')
    assert.equal(core.appSource(target, 'chrome-extension://test-extension/app.html'), core.canonical(url))
  }
  for (const url of ['https://www.bilibili.com/video/BV1FR1azREux/', 'https://www.bilibili.com/zh-Hans/video/BV1FR1azREux/',
    'https://www.bilibili.com/bangumi/media/md1', 'https://search.bilibili.com/photo', 'https://search.bilibili.com/articles', 'https://www.bilibili.com/vi', 'https://space.bilibili.com/',
    'https://account.bilibili.com/account/home?pb_bili_original=1', 'https://account.bilibili.com/account/setting', 'https://account.bilibili.com/account/face/upload', 'https://account.bilibili.com/account/homex'])
    assert.ok(!redirects.some(rule => new RegExp(rule.condition.regexFilter).test(url)))
  await appCall({ op: 'listingMarkup', kind: 'search', keyword: 'new', order: 'pubdate', page: 2, id: '8' })
  assert.equal(new URL(requested.at(-1)).pathname, '/zh-Hans/video')
  assert.equal(new URL(requested.at(-1)).searchParams.get('page'), '2')
  context.fetch = async () => new Response(JSON.stringify({ code: 0, data: { v_voucher: 'private-fixture-token' } }))
  await assert.rejects(vm.runInContext('fetchData("/x/web-interface/wbi/search/type", {}, undefined)', context),
    error => error.message.includes('要求验证') && !error.message.includes('private-fixture-token'))
  context.fetch = async () => new Response(JSON.stringify({ code: 0, data: { result: [] } }))
  assert.equal((await vm.runInContext('fetchData("/x/web-interface/wbi/search/type", {}, undefined)', context)).result.length, 0)
  context.fetch = async () => new Response(JSON.stringify({ code: 0, data: {} }))
  await assert.rejects(vm.runInContext('fetchData("/x/web-interface/wbi/search/type", {}, undefined)', context), /列表数据暂不可用/)
  // Related videos are normalized to cards; invalid ids never reach the network.
  let relatedURL = ''
  context.fetch = async url => { relatedURL = String(url); return new Response(JSON.stringify({ code: 0, data: [
    { bvid: 'BV1FR1azREux', title: 'A <b>title</b>', pic: 'https://i0.hdslb.com/a.jpg', owner: { name: 'up' }, stat: { view: 12345 }, duration: 263 },
    { bvid: 'not-a-bvid', title: 'dropped' }] })) }
  const relatedRows = await appCall({ op: 'related', bvid: 'BV1FR1azREux', id: '9' })
  assert.equal(new URL(relatedURL).pathname, '/x/web-interface/archive/related')
  assert.equal(relatedRows.data.length, 1); assert.equal(relatedRows.data[0].duration, '4:23')
  assert.equal(relatedRows.data[0].url, 'https://www.bilibili.com/video/BV1FR1azREux/')
  relatedURL = ''
  assert.equal((await appCall({ op: 'related', bvid: '../x', id: '10' })).ok, false); assert.equal(relatedURL, '')
  // Turning the add-on off disables the static redirects and drops headers.
  context.chrome.storage.local.get = async () => ({ enabled: false })
  rules.length = 0; rulesets.length = 0
  await vm.runInContext('reconfigure()', context)
  assert.equal(JSON.stringify(rulesets), '[{"disableRulesetIds":["light_pages"]}]')
  assert.equal(rules.flatMap(value => value.addRules || []).length, 0)
})

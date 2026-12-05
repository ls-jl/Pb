// Explicit transport doubles test the unmodified production bridge, not the site.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const { readFileSync } = require('node:fs')
const path = require('node:path')
class CustomEvent extends Event { constructor(type, opts = {}) { super(type); this.detail = opts.detail } }
class XHR extends EventTarget { open() { return 'opened' } send() { return 'sent' } }
const raw = { aweme_list: [{ aweme_id: '7356906132482428172', desc: '公开视频', author: { nickname: '作者', token: 'private' },
  video: { cover: { url_list: ['https://p3.douyinpic.com/one.jpg'] }, play_addr: { url_list: ['private-media-url'] }, width: 1080, height: 1920 },
  statistics: { digg_count: 12, comment_count: 3 }, authentication_token: 'secret-auth' }] }
const tick = () => new Promise(resolve => setTimeout(resolve, 30))
function setup(response = raw) {
  const document = new EventTarget(), window = new EventTarget(), history = { pushState() {}, replaceState() {} }
  const location = { href: 'https://www.douyin.com/?recommend=1', hostname: 'www.douyin.com', pathname: '/', search: '?recommend=1', origin: 'https://www.douyin.com' }
  const events = []; document.addEventListener('pb-douyin-data', e => events.push(JSON.parse(e.detail)))
  const promise = Promise.resolve(new Response(JSON.stringify(response), { headers: { 'content-type': 'application/json' } }))
  const original = () => promise; window.fetch = original
  const context = vm.createContext({ window, document, history, location, XMLHttpRequest: class extends XHR {},
    URL, CustomEvent, Uint8Array, TextDecoder, sessionStorage: { getItem: () => '1' }, navigator: {},
    addEventListener: (...args) => window.addEventListener(...args) })
  vm.runInContext(readFileSync(path.join(__dirname, '../bridge.js'), 'utf8'), context)
  return { document, window, history, location, events, promise, original, context }
}
test('returns the same fetch promise and projects only public metadata', async () => {
  const s = setup()
  assert.equal(s.window.fetch('https://www.douyin.com/aweme/v1/web/tab/feed/?private-signature=hidden'), s.promise)
  await tick()
  assert.equal(s.events.length, 1); assert.equal(s.events[0].items[0].id, raw.aweme_list[0].aweme_id)
  assert.equal(s.events[0].channel, 'feed')
  const bytes = JSON.stringify(s.events)
  for (const secret of ['secret-auth', 'private-media-url', 'private-signature', 'token']) assert.ok(!bytes.includes(secret))
  s.document.dispatchEvent(new CustomEvent('pb-douyin-release'))
  assert.equal(s.window.fetch, s.original)
})
test('ignores unrelated requests, oversized responses and retired pages', async () => {
  const other = setup(); other.window.fetch('https://evil.test/aweme/v1/web/tab/feed/'); await tick(); assert.equal(other.events.length, 0)
  other.document.dispatchEvent(new CustomEvent('pb-douyin-release'))
  const stale = setup(); stale.window.fetch('https://www.douyin.com/aweme/v1/web/tab/feed/')
  stale.location.search = '?recommend=2'; await tick(); assert.equal(stale.events.length, 0)
  stale.document.dispatchEvent(new CustomEvent('pb-douyin-release'))
  const huge = setup({ padding: 'x'.repeat(2 * 1024 * 1024), ...raw })
  huge.window.fetch('https://www.douyin.com/aweme/v1/web/tab/feed/'); await tick(); assert.equal(huge.events.length, 0)
  huge.document.dispatchEvent(new CustomEvent('pb-douyin-release'))
})
test('XHR remains intact and cancellation prevents late emission', async () => {
  const s = setup(), xhr = new s.context.XMLHttpRequest()
  assert.equal(xhr.open('GET', 'https://www.douyin.com/aweme/v1/web/aweme/detail/'), 'opened')
  xhr.responseType = 'json'; xhr.response = raw; xhr.status = 200
  assert.equal(xhr.send(), 'sent'); xhr.dispatchEvent(new Event('loadend'))
  assert.equal(s.events[0].channel, 'detail')
  s.window.fetch('https://www.douyin.com/aweme/v1/web/tab/feed/')
  s.document.dispatchEvent(new CustomEvent('pb-douyin-release')); await tick(); assert.equal(s.events.length, 1)
})
test('Back invalidates both cached rows and in-flight generations, including same-URL entries', async () => {
  const s = setup()
  s.window.fetch('https://www.douyin.com/aweme/v1/web/tab/feed/'); await tick()
  assert.equal(s.events.length, 1)
  s.location.search = '?recommend=other'; s.window.dispatchEvent(new Event('popstate'))
  s.document.dispatchEvent(new CustomEvent('pb-douyin-snapshot')); await tick()
  assert.equal(s.events.length, 1, 'Old rows must not be restamped with the new page')
  s.window.fetch('https://www.douyin.com/aweme/v1/web/tab/feed/')
  s.window.dispatchEvent(new Event('popstate')); await tick()
  assert.equal(s.events.length, 1, 'Traversal must invalidate a pending same-URL response')
  s.document.dispatchEvent(new CustomEvent('pb-douyin-release'))
})

const { test } = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const { readFileSync } = require('node:fs')
const path = require('node:path')
const links = require('../app-links.js')
class CustomEvent extends Event { constructor(type, options = {}) { super(type, options); this.detail = options.detail } }
test('blocks Douyin schemes and intents, converts only definite video IDs', () => {
  for (const url of ['snssdk1128://aweme/detail/7356906132482428172', 'douyin://aweme/detail/7356906132482428172',
    'intent://aweme/detail/7356906132482428172#Intent;scheme=snssdk1128;package=com.ss.android.ugc.aweme;end'])
    assert.equal(links.classify(url).web, 'https://www.douyin.com/video/7356906132482428172')
  assert.equal(links.classify('snssdk1128://user/profile/7356906132482428172').web, null)
  assert.equal(links.classify('https://www.douyin.com/downloadpage/pc').category, 'download')
  for (const url of ['https://www.douyin.com/video/7356906132482428172', 'https://www.douyin.com/search/test',
    'https://www.douyin.com/user/self', 'https://open.douyin.com/platform/oauth/connect/',
    'https://www.douyin.com.evil.test/downloadpage/app', 'intent://x#Intent;scheme=https;package=other;end', '', 'weixin://login'])
    assert.equal(links.classify(url), null, url)
})
test('native blocker keeps normal open arguments, blocks app calls and fully restores', () => {
  const window = new EventTarget(), document = new EventTarget(), navigation = new EventTarget(), calls = [], events = [], replacements = []
  const original = function (...args) { calls.push({ self: this === window, args }); return 'window-result' }; window.open = original; window.navigation = navigation
  document.addEventListener('pb-douyin-app-blocked', e => events.push(JSON.parse(e.detail)))
  const location = { hostname: 'www.douyin.com', href: 'https://www.douyin.com/', assign: url => replacements.push(url) }
  const context = vm.createContext({ window, document, location, URL, CustomEvent, PbDouyinLinks: links,
    addEventListener: (...a) => window.addEventListener(...a), removeEventListener: (...a) => window.removeEventListener(...a) })
  vm.runInContext(readFileSync(path.join(__dirname, '../app-blocker.js'), 'utf8'), context)
  assert.equal(window.open('https://www.douyin.com/user/self', '_blank', 'noopener'), 'window-result')
  assert.deepEqual(calls[0], { self: true, args: ['https://www.douyin.com/user/self', '_blank', 'noopener'] })
  assert.equal(window.open('snssdk1128://feed'), null); assert.equal(calls.length, 1)
  const event = new Event('navigate', { cancelable: true }); event.destination = { url: 'snssdk1128://aweme/detail/7356906132482428172?private-key=never-log' }
  navigation.dispatchEvent(event)
  assert.equal(event.defaultPrevented, true); assert.equal(replacements.at(-1), 'https://www.douyin.com/video/7356906132482428172')
  assert.ok(!JSON.stringify(events).includes('private-key'))
  const notCancelable = new Event('navigate'); notCancelable.destination = { url: 'snssdk1128://feed' }; navigation.dispatchEvent(notCancelable)
  assert.equal(events.length, 2, 'Do not pretend a non-cancellable navigation was blocked')
  document.dispatchEvent(new CustomEvent('pb-douyin-release')); assert.equal(window.open, original)
  const after = new Event('navigate', { cancelable: true }); after.destination = event.destination; navigation.dispatchEvent(after)
  assert.equal(after.defaultPrevented, false)
})

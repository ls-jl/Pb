const assert = require('node:assert/strict')
const { test } = require('node:test')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const core = require('../core.js')
const md5 = require('../vendor/md5.min.js')
test('canonical routes preserve video, part and keyword but reject unrelated sites', () => {
  assert.equal(core.canonical('https://m.bilibili.com/video/BV1FR1azREux?p=2&from=share'), 'https://www.bilibili.com/video/BV1FR1azREux/?p=2')
  assert.equal(new URL(core.canonical('https://m.bilibili.com/search?keyword=hello%20%E4%B8%96%E7%95%8C')).searchParams.get('keyword'), 'hello 世界')
  assert.equal(core.route('https://www.bilibili.com/#pb/me').kind, 'me')
  assert.equal(core.route('https://www.bilibili.com/?pb_bili_view=settings').kind, 'settings')
  assert.equal(core.canonical('https://m.bilibili.com/?pb_bili_view=me'), 'https://www.bilibili.com/?pb_bili_view=me')
  for (const url of ['http://www.bilibili.com/', 'https://www.bilibili.com.evil.test/', 'https://space.bilibili.com/1', 'https://www.bilibili.com/bangumi/play/ep1', 'file:///etc/passwd']) assert.equal(core.route(url), null)
})
test('desktop identity uses the current engine version', () => {
  assert.match(core.desktopUA('Mozilla/5.0 Android Dictpen Chrome/150.0.7871.256 Mobile Safari/537.36'), /Chrome\/150\.0\.0\.0 Safari/)
  assert.ok(!core.desktopUA('Chrome/157.1.2.3 Mobile').includes('Mobile'))
  assert.throws(() => core.desktopUA('unknown'))
})
test('local routes preserve source intent but never accept other extension documents or schemes', () => {
  const app = 'chrome-extension://abcdefghijklmnopabcdefghijklmnop/app.html'
  assert.equal(core.appSource(app, app), 'https://www.bilibili.com/')
  for (const url of ['https://www.bilibili.com/', 'https://www.bilibili.com/?pb_bili_view=settings',
    'https://search.bilibili.com/all?keyword=%E4%B8%AD%E6%96%87%26%23&order=click'])
    assert.equal(core.appSource(core.lightURL(url, app), app), core.canonical(url))
  assert.equal(core.lightURL('https://www.bilibili.com/video/BV1FR1azREux/?p=2', app), 'https://www.bilibili.com/video/BV1FR1azREux/?p=2')
  for (const value of ['pb://abcdefghijklmnopabcdefghijklmnop/app.html?route=home',
    app.replace('app.html', 'other.html') + '?route=home', app + '?route=video', 'https://evil.test/app.html?route=home']) assert.equal(core.appSource(value, app), null)
})
test('cards are bounded, deduplicated and never turn a title into HTML', () => {
  const cards = core.cards([{ bvid: 'BV1FR1azREux', title: '<em>世界</em> &amp; test', pic: '//i0.hdslb.com/a.jpg', author: 'A', duration: '04:17', play: 12345 },
    { bvid: 'BV1FR1azREux' }, { bvid: 'javascript:evil' }, { bvid: 'BV1FR1azREuy', goto: 'live' }])
  assert.equal(cards.length, 1); assert.equal(cards[0].title, '世界 & test'); assert.equal(cards[0].views, '1.2万')
  assert.equal(core.picture('https://i0.hdslb.com.evil.test/a.jpg'), '')
  assert.equal(core.picture('javascript:alert(1)'), '')
  assert.equal(core.picture('http://i0.hdslb.com/a.jpg'), 'https://i0.hdslb.com/a.jpg')
  assert.equal(core.duration(257), '4:17'); assert.equal(core.duration(3601), '1:00:01')
  const placeholders = core.cards([{ bvid: 'BV1FR1azREux', title: ' ' },
    { bvid: 'BV1FR1azREux', title: 'Real result' }, { bvid: 'BV1FR1azREuy' }])
  assert.equal(placeholders.length, 1)
  assert.equal(placeholders[0].duration, '')
  assert.equal(placeholders[0].title, 'Real result')
  assert.equal(core.cards([{ bvid: 'BV1FR1azREux', title: 'Invalid duration', duration: 'invalid' }])[0].duration, '')
})
test('WBI checksum uses deterministic sorted input and the bundled MD5 implementation', () => {
  assert.equal(md5('hello'), createHash('md5').update('hello').digest('hex'))
  const key = '0123456789abcdef'.repeat(4)
  const query = core.signedQuery({ keyword: "中文!()'", page: 1 }, key, md5, 1700000000)
  assert.equal(new URLSearchParams(query).get('keyword'), '中文')
  assert.equal(core.signedQuery({ page: 1, keyword: "中文!()'" }, key, md5, 1700000000), query)
  assert.throws(() => core.signedQuery({}, '', md5))
})
test('manifest has independent stable identity, bounded host access and no remote code', () => {
  const root = path.join(__dirname, '..'), manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json')))
  const id = [...createHash('sha256').update(Buffer.from(manifest.key, 'base64')).digest().subarray(0, 16)]
    .flatMap(x => [x >> 4, x & 15]).map(x => String.fromCharCode(97 + x)).join('')
  assert.notEqual(id, 'lnlpffbmncmjcgjlabomammahcejddhg')
  assert.equal(manifest.manifest_version, 3)
  assert.ok(!manifest.permissions.some(p => ['cookies', 'debugger', 'nativeMessaging', 'webRequestBlocking'].includes(p)))
  assert.ok(!manifest.host_permissions.some(p => p.includes('<all_urls>') || p.includes('://*/')))
  for (const script of manifest.content_scripts) for (const file of [...script.js, ...(script.css || [])]) assert.ok(fs.existsSync(path.join(root, file)))
  const main = manifest.content_scripts.filter(s => s.world === 'MAIN').flatMap(s => s.js)
  const isolated = manifest.content_scripts.filter(s => s.world === 'ISOLATED').flatMap(s => s.js)
  assert.ok(!main.some(file => isolated.includes(file)), 'Chrome can deduplicate a script URL between worlds')
})
test('locale-prefixed site paths keep the same routes as bare paths', () => {
  for (const [localized, bare] of [['https://www.bilibili.com/zh-Hans', 'https://www.bilibili.com/'],
    ['https://www.bilibili.com/zh-Hans/?pb_bili_view=me', 'https://www.bilibili.com/?pb_bili_view=me'],
    ['https://search.bilibili.com/zh-Hans/all?keyword=a&order=click', 'https://search.bilibili.com/all?keyword=a&order=click'],
    ['https://www.bilibili.com/en/video/BV1FR1azREux/?p=3', 'https://www.bilibili.com/video/BV1FR1azREux/?p=3']])
    assert.equal(core.canonical(localized), core.canonical(bare))
  for (const url of ['https://www.bilibili.com/vi', 'https://www.bilibili.com/zh-Hans/bangumi/play/ep1', 'https://www.bilibili.com/zh-Hansx'])
    assert.equal(core.route(url), null)
})
test('site dialogs: unsolicited login prompts close, user-initiated or unclosable ones are lifted', () => {
  assert.equal(core.dialogAction({ kind: 'login', userInitiated: false, closable: true }), 'close')
  assert.equal(core.dialogAction({ kind: 'login', userInitiated: true, closable: true }), 'lift')
  assert.equal(core.dialogAction({ kind: 'login', userInitiated: false, closable: false }), 'lift')
  assert.equal(core.dialogAction({ kind: 'modal', userInitiated: false, closable: true }), 'lift')
})
test('relative comment times', () => {
  const now = 1765400000
  assert.equal(core.ago(now - 30, now), '刚刚'); assert.equal(core.ago(now - 600, now), '10 分钟前')
  assert.equal(core.ago(now - 7200, now), '2 小时前'); assert.equal(core.ago(now - 3 * 86400, now), '3 天前')
  assert.equal(core.ago(0, now), ''); assert.equal(core.ago('bad', now), '')
  assert.match(core.ago(now - 400 * 86400, now), /^\d{4}-\d{1,2}-\d{1,2}$/)
})
test('seek cancellation revokes an in-flight pointer without blocking the next seek', () => {
  const seek = core.seekGesture()
  const old = { currentTime: 7, duration: 40 }, next = { currentTime: 2, duration: 30 }
  seek.begin(1, old)
  assert.ok(seek.preview(old))
  assert.ok(seek.dragging)
  seek.cancel()
  assert.equal(seek.dragging, false)
  assert.equal(seek.preview(old), false)
  assert.equal(seek.preview(next), false)
  seek.finish(next, 22, 1)
  seek.finish(next, 22) // late change
  assert.equal(next.currentTime, 2)
  assert.equal(old.currentTime, 7)
  seek.begin(2, next)
  assert.ok(seek.preview(next))
  seek.finish(next, 24, 9)
  assert.equal(next.currentTime, 2)
  seek.finish(next, 45, 2)
  assert.equal(next.currentTime, 30)
  assert.ok(seek.preview(next))
  seek.finish(next, 12)
  assert.equal(next.currentTime, 12)
})
test('control activation consumes only its own late click, even across a sheet change', () => {
  const taps = core.controlTaps()
  let clicks = 0
  const event = { isPrimary: true, button: 0, pointerId: 5, clientX: 10, clientY: 10, timeStamp: 400 }
  const target = { click() { clicks++ } }
  const click = { ...event, detail: 1, isTrusted: true, timeStamp: 440 }
  const tap = () => { taps.down(event, target); taps.up(event, target) }
  tap()
  assert.equal(clicks, 1)
  assert.equal(taps.duplicate({ ...click, isTrusted: false }), false)
  assert.equal(taps.duplicate({ ...click, target: {}, clientY: 14 }), true)
  assert.equal(taps.duplicate(click), false)
  for (const change of [{ detail: 0 }, { pointerId: 6 }, { timeStamp: 1200 }, { clientX: 60 }]) {
    tap()
    assert.equal(taps.duplicate({ ...click, ...change }), false)
  }
  tap()
  taps.down(event, null) // Chromium dropped the last click; another gesture reuses its ID.
  assert.equal(taps.duplicate(click), false)
  taps.down(event, target); taps.reset(); taps.up(event, target)
  taps.down(event, target); taps.up({ ...event, clientY: 32 }, target)
  assert.equal(clicks, 6)
})

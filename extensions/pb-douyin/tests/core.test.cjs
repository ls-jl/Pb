const { test } = require('node:test')
const assert = require('node:assert/strict')
const { createHash } = require('node:crypto')
const { readFileSync, existsSync } = require('node:fs')
const path = require('node:path')
const core = require('../core.js')
test('routes preserve public video IDs and search, never credentials or unrelated sites', () => {
  assert.equal(core.canonical('https://m.douyin.com/share/video/7356906132482428172/'), 'https://www.douyin.com/video/7356906132482428172')
  assert.equal(core.route('https://www.douyin.com/?modal_id=7356906132482428172').id, '7356906132482428172')
  assert.equal(core.route('https://www.douyin.com/search/%E9%A3%8E%E6%99%AF?type=video').keyword, '风景')
  for (const url of ['http://www.douyin.com/', 'https://www.douyin.com.evil.test/', 'https://user@www.douyin.com/',
    'https://www.douyin.com/user/self', 'https://www.douyin.com/search/%ZZ', 'https://www.douyin.com/video/1', 'javascript:alert(1)']) assert.equal(core.route(url), null, url)
})
test('projects public metadata only, keeps IDs exact, filters unsafe images and placeholders', () => {
  const rows = core.videos([{ id: '7356906132482428172', title: '<img src=x> 中文', poster: 'https://p3.douyinpic.com/test.jpg',
    author: '作者', likes: 12345, cookie: 'secret', authentication_token: 'private', url: 'https://evil.test/' },
  { id: '7356906132482428172', title: 'dup' }, { id: 7356906132482428172, title: 'lossy' }, { id: '7356906132482428173', title: ' ' }])
  assert.equal(rows.length, 1); assert.equal(rows[0].url, 'https://www.douyin.com/video/7356906132482428172')
  assert.equal(rows[0].title, '<img src=x> 中文'); assert.equal(rows[0].comments, null)
  assert.ok(!JSON.stringify(rows).includes('secret') && !JSON.stringify(rows).includes('private'))
  for (const url of ['https://p3.douyinpic.com.evil.test/x', 'http://p3.douyinpic.com/x', 'javascript:evil', 'https://x:y@p3.douyinpic.com/x']) assert.equal(core.picture(url), '')
  assert.equal(core.picture('https://p3.douyinpic.com/a.jpg?signature=public-image'), 'https://p3.douyinpic.com/a.jpg?signature=public-image')
})
test('vertical switches reject taps, diagonals, horizontal drags and long presses', () => {
  const start = { x: 120, y: 180, at: 10 }
  assert.equal(core.swipe(start, { x: 123, y: 70, at: 300 }, 960, 266), 1)
  assert.equal(core.swipe(start, { x: 123, y: 290, at: 300 }, 568, 1210), -1)
  for (const end of [{ x: 120, y: 179, at: 100 }, { x: 230, y: 100, at: 300 }, { x: 120, y: 70, at: 1200 }]) assert.equal(core.swipe(start, end, 960, 266), 0)
})
test('video selection is a single pass, excluding detached, preload and wrong-route players', () => {
  const route = core.route('https://www.douyin.com/video/7356906132482428172')
  const root = id => ({ closest: selector => selector === '[class*="video_"]' || selector === '.video_' + id ? {} : null })
  const matching = root(route.id), wrong = root('7356906132482428173')
  const candidate = (player, extra) => ({
    isConnected: true, paused: false, readyState: 3, videoWidth: 360,
    closest: selector => selector === '.douyin-player, .xgplayer' ? player : null, ...extra,
  })
  const invalid = [candidate(null), candidate(wrong), candidate(matching, { isConnected: false }),
    candidate(matching, { readyState: 1 }), candidate(matching, { error: {} }), candidate(matching, { videoWidth: 0 }),
    candidate(matching, { closest: () => matching })]
  assert.equal(core.chooseVideo(invalid, route), null)
  const first = candidate(matching, { paused: true }), second = candidate(matching, { paused: true })
  assert.equal(core.chooseVideo([...invalid, first, second], route).video, first)
  const playing = candidate(matching)
  function * nodes() {
    yield first; yield* invalid; yield playing
    assert.fail('walked past the first eligible playing video')
  }
  assert.deepEqual(core.chooseVideo(nodes(), route), { video: playing, player: matching })
  playing.readyState = 1
  assert.equal(core.playerFor(playing, route), matching, 'a buffering video still owns its attached player')
})
test('own app is exact-path only; desktop identity uses the current engine', () => {
  const app = 'chrome-extension://aniokpehokacmabpdfnmkfadjbpoclbi/app.html'
  assert.equal(core.ownPage(app + '?route=home', app), true)
  for (const url of [app.replace('/app', '/test'), app.replace('aniok', 'xxxxx'), app + '?route=video', 'https://www.douyin.com/']) assert.equal(core.ownPage(url, app), false)
  assert.ok(core.desktopUA('Chrome/150.0.7871.256 Mobile', 'aarch64').includes('Chrome/150.0.0.0'))
})
test('independent identity, bounded permissions and packaged local resources', () => {
  const root = path.join(__dirname, '..'), manifest = JSON.parse(readFileSync(path.join(root, 'manifest.json')))
  const id = [...createHash('sha256').update(Buffer.from(manifest.key, 'base64')).digest().subarray(0, 16)]
    .flatMap(x => [x >> 4, x & 15]).map(x => String.fromCharCode(97 + x)).join('')
  assert.equal(id, 'aniokpehokacmabpdfnmkfadjbpoclbi')
  assert.ok(!manifest.permissions.some(p => ['cookies', 'debugger', 'nativeMessaging'].includes(p)))
  assert.ok(!manifest.host_permissions.some(p => p.includes('<all_urls>') || p.includes('://*/')))
  for (const entry of manifest.content_scripts) for (const file of [...entry.js, ...(entry.css || [])]) assert.ok(existsSync(path.join(root, file)))
})

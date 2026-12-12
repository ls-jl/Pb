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
  for (const url of ['http://www.bilibili.com/', 'https://www.bilibili.com.evil.test/', 'https://space.bilibili.com/1/favlist', 'https://space.bilibili.com/', 'https://space.bilibili.com/1/fans/follow', 'https://www.bilibili.com/bangumi/media/md1', 'file:///etc/passwd']) assert.equal(core.route(url), null)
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
  for (const url of ['https://www.bilibili.com/vi', 'https://www.bilibili.com/zh-Hans/bangumi/media/md1', 'https://www.bilibili.com/zh-Hansx'])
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

test('search types round-trip and normalize results from ids only', () => {
  const app = 'chrome-extension://test-extension/app.html'
  for (const type of core.searchTypes) {
    const url = 'https://search.bilibili.com/' + (type === 'video' ? 'all' : type) + '?keyword=k&order=totalrank'
    assert.equal(core.route(url).type, type)
    assert.equal(core.canonical(url), url)
    assert.equal(core.appSource(core.lightURL(url, app), app), url)
  }
  assert.equal(core.route('https://search.bilibili.com/video?keyword=k').type, 'video')
  assert.equal(new URL(core.lightURL('https://search.bilibili.com/all?keyword=k', app)).searchParams.has('type'), false)
  assert.equal(core.route('https://search.bilibili.com/photo?keyword=k'), null)
  const users = core.searchItems('upuser', [{ mid: 42, uname: '<em>up</em>', upic: '//i0.hdslb.com/a.jpg', fans: 12345, videos: 3, url: 'https://evil.test/' }, { mid: 'x', uname: 'bad' }])
  assert.equal(users.length, 1); assert.equal(users[0].url, 'https://space.bilibili.com/42'); assert.equal(users[0].title, 'up'); assert.equal(users[0].views, '1.2万')
  const live = core.searchItems('live', [{ roomid: 7, title: 't', uname: 'u', user_cover: 'https://evil.test/x.jpg', online: 5 }])
  assert.equal(live[0].url, 'https://live.bilibili.com/7'); assert.equal(live[0].picture, '')
  assert.equal(core.searchItems('bangumi', [{ season_id: 9, title: 's', cover: '//i0.hdslb.com/c.jpg' }])[0].url, 'https://www.bilibili.com/bangumi/play/ss9')
  assert.equal(core.searchItems('article', [{ id: 5, title: 'a', image_urls: ['//i0.hdslb.com/i.jpg'] }])[0].url, 'https://www.bilibili.com/read/cv5')
  assert.equal(core.searchItems('video', [{ bvid: 'BV1FR1azREux', title: 'v' }])[0].key, 'BV1FR1azREux')
})

test('uploader space pages route, canonicalize and normalize', () => {
  assert.deepEqual({ ...core.route('https://space.bilibili.com/zh-Hans/42/upload/video') }, { kind: 'space', mid: '42', tab: 'video' })
  assert.equal(core.route('https://space.bilibili.com/42/dynamic').tab, 'dynamic')
  assert.equal(core.route('https://space.bilibili.com/42/lists?type=season').tab, 'lists')
  assert.equal(core.canonical('https://m.bilibili.com/space/42'), 'https://space.bilibili.com/42')
  assert.equal(core.lightURL('https://space.bilibili.com/42', 'chrome-extension://x/app.html'), 'https://space.bilibili.com/42')
  const p = core.spaceProfile({ card: { mid: '42', name: 'up', face: '//i0.hdslb.com/f.jpg', sign: 's', fans: 5 }, archive_count: 12 }, { follower: 80190, following: 3 })
  assert.equal(p.name, 'up'); assert.equal(p.fans, '8.0万'); assert.equal(p.videos, '12'); assert.match(p.face, /^https:\/\/i0\.hdslb\.com\//)
  const lists = core.collections({ items_lists: { seasons_list: [{ meta: { season_id: 7, name: 'c', total: 3 } }, { meta: { season_id: 'x', name: 'bad' } }], series_list: [{ meta: { series_id: 8, name: 's' } }] } })
  assert.deepEqual(lists.map(l => [l.kind, l.id, l.total]), [['season', '7', 3], ['series', '8', 0]])
  const feed = core.dynamics({ offset: '99', has_more: true, items: [
    { id_str: '1', type: 'DYNAMIC_TYPE_AV', modules: { module_author: { name: 'up', pub_time: 't' }, module_dynamic: { major: { archive: { bvid: 'BV1FR1azREux', title: 'v', duration_text: '00:37', stat: { play: '5187' } } } } } },
    { id_str: '2', type: 'DYNAMIC_TYPE_DRAW', modules: { module_dynamic: { desc: { text: 'hi' }, major: { draw: { items: [{ src: 'https://i0.hdslb.com/a.jpg' }, { src: 'javascript:alert(1)' }] } } } } },
    { id_str: '3', type: 'DYNAMIC_TYPE_FORWARD', modules: {}, orig: { id_str: '1', modules: { module_dynamic: { desc: { text: 'orig' } } } } },
    { id_str: 'x' }] })
  assert.equal(feed.offset, '99'); assert.equal(feed.more, true); assert.equal(feed.items.length, 3)
  assert.equal(feed.items[0].video.url, 'https://www.bilibili.com/video/BV1FR1azREux/'); assert.equal(feed.items[0].video.duration, '00:37')
  assert.equal(feed.items[1].images.length, 1); assert.equal(feed.items[1].link.url, 'https://www.bilibili.com/opus/2')
  assert.equal(feed.items[2].forward.text, 'orig')
  const site = core.spaceVideos({ page: { count: 152 }, list: { vlist: [{ bvid: 'BV1wm411d74P', title: 't', pic: '//i1.hdslb.com/a.jpg', play: 5187, length: '00:37', author: 'up' }] } })
  assert.equal(site.total, 152); assert.equal(site.cards[0].duration, '00:37'); assert.equal(site.cards[0].views, '5187')
})
test('every other Bilibili page gets the navigation shell', () => {
  for (const url of ['https://live.bilibili.com/', 'https://live.bilibili.com/p/eden/area-tags', 'https://www.bilibili.com/bangumi/media/md1', 'https://www.bilibili.com/read/cv5', 'https://t.bilibili.com/',
    'https://message.bilibili.com/', 'https://space.bilibili.com/42/favlist', 'https://www.bilibili.com/cheese/play/ss1', 'https://passport.bilibili.com/account/security']) assert.ok(core.shellPage(url), url)
  for (const url of ['https://www.bilibili.com/', 'https://www.bilibili.com/video/BV1FR1azREux/', 'https://space.bilibili.com/42', 'https://live.bilibili.com/7', 'https://passport.bilibili.com/login', 'https://search.bilibili.com/all?keyword=a',
    'https://api.bilibili.com/x', 'http://live.bilibili.com/7', 'https://bilibili.com.evil.test/', 'https://evilbilibili.com/', 'not a url']) assert.ok(!core.shellPage(url), url)
})

test('live rooms route and normalize', () => {
  assert.deepEqual({ ...core.route('https://live.bilibili.com/h5/7?x=1') }, { kind: 'live', room: '7' })
  assert.equal(core.canonical('https://live.bilibili.com/h5/7'), 'https://live.bilibili.com/7')
  assert.equal(core.route('https://live.bilibili.com/0'), null); assert.equal(core.route('https://live.bilibili.com/'), null)
  assert.ok(core.sitePage('live') && core.sitePage('space') && core.sitePage('video') && !core.sitePage('home'))
  const room = core.liveRoom({ room_id: 7, uid: 9, title: ' t ', online: 4962, attention: 48790, live_status: 1, parent_area_name: '单机游戏', area_name: '主机游戏', description: '<p>hi</p>' },
    { info: { uname: 'a', face: '//i0.hdslb.com/f.jpg' } })
  assert.equal(room.title, 't'); assert.equal(room.status, 'live'); assert.equal(room.area, '单机游戏 · 主机游戏'); assert.equal(room.description, 'hi')
  assert.equal(room.uid, '9'); assert.equal(room.anchor.name, 'a'); assert.match(room.anchor.face, /^https:/)
  assert.equal(core.liveRoom({ live_status: 0 }, null).status, 'off')
})

test('articles and dynamics route to the reader', () => {
  assert.deepEqual({ ...core.route('https://www.bilibili.com/opus/608843809283632851') }, { kind: 'opus', id: '608843809283632851' })
  assert.equal(core.canonical('https://m.bilibili.com/opus/5'), 'https://www.bilibili.com/opus/5')
  assert.equal(core.route('https://search.bilibili.com/opus/5'), null); assert.equal(core.route('https://www.bilibili.com/opus/x'), null)
  assert.ok(core.sitePage('opus')); assert.ok(!core.shellPage('https://www.bilibili.com/opus/5')); assert.ok(core.shellPage('https://www.bilibili.com/read/cv5'))
})

test('bangumi episodes route and normalize', () => {
  assert.deepEqual({ ...core.route('https://www.bilibili.com/zh-Hans/bangumi/play/ep307247?from=x') }, { kind: 'bangumi', episode: '307247' })
  assert.deepEqual({ ...core.route('https://m.bilibili.com/bangumi/play/ss28747') }, { kind: 'bangumi', season: '28747' })
  assert.equal(core.canonical('https://m.bilibili.com/bangumi/play/ss28747'), 'https://www.bilibili.com/bangumi/play/ss28747')
  assert.equal(core.route('https://www.bilibili.com/bangumi/play/ep0'), null)
  const season = { season_id: 28747, season_title: '凡人', type: 4, evaluate: 'e', rating: { score: 9.8 }, styles: ['仙侠'], stat: { views: 123456, danmakus: 10, favorites: 5 },
    user_status: { progress: { last_ep_id: 2 } },
    episodes: [{ id: 1, aid: 11, title: '1', long_title: 'a' }, { id: 2, aid: 12, title: '2', badge: '会员' }, { id: 'x' }, { ep_id: 3, title: 'PV' }] }
  const b = core.bangumi(season)
  assert.equal(b.episodes.length, 3); assert.equal(b.current.id, '2'); assert.equal(b.episodes[0].title, '第1话'); assert.equal(b.episodes[2].title, 'PV')
  assert.equal(b.episodes[1].url, 'https://www.bilibili.com/bangumi/play/ep2'); assert.equal(b.rating, '9.8'); assert.equal(b.views, core.count(123456))
  assert.equal(core.bangumi(season, '1').current.aid, '11'); assert.equal(core.bangumi({ ...season, type: 2 }).episodes[0].title, '第1集')
  assert.equal(core.bangumi(null).current, null)
})

test('large counts use 亿', () => {
  assert.equal(core.count(7794740000), '78亿'); assert.equal(core.count(123456789), '1.2亿'); assert.equal(core.count(99999999), '1.0亿'); assert.equal(core.count(99940000), '9994万')
})

test('login page routes in place and only returns to Bilibili pages', () => {
  const r = core.route('https://passport.bilibili.com/login?gourl=https%3A%2F%2Fwww.bilibili.com%2Fvideo%2FBV1FR1azREux%2F&site=OVERSEAS')
  assert.equal(r.kind, 'login'); assert.equal(r.back, 'https://www.bilibili.com/video/BV1FR1azREux/'); assert.ok(core.sitePage('login'))
  assert.equal(core.route('https://passport.bilibili.com/h5-app/passport/login').kind, 'login')
  assert.equal(core.canonical('https://passport.bilibili.com/login'), 'https://passport.bilibili.com/login?gourl=https%3A%2F%2Fwww.bilibili.com%2F')
  for (const bad of ['https://evil.test/', 'javascript:alert(1)', 'http://www.bilibili.com/', 'https://passport.bilibili.com/login', 'https://u:p@www.bilibili.com/', 'https://bilibili.com.evil.test/', ''])
    assert.equal(core.loginReturn(bad), 'https://www.bilibili.com/', bad)
  assert.equal(core.loginURL('https://space.bilibili.com/2'), 'https://passport.bilibili.com/login?gourl=https%3A%2F%2Fspace.bilibili.com%2F2')
  for (const url of ['https://passport.bilibili.com/', 'https://passport.bilibili.com/account/security', 'https://passport.bilibili.com/loginx']) assert.equal(core.route(url), null, url)
})

test('account centre routes to the add-on and normalizes account data', () => {
  assert.equal(core.route('https://account.bilibili.com/account/home').kind, 'account')
  assert.equal(core.route('https://account.bilibili.com/account/home?pb_bili_original=1'), null)
  assert.equal(core.appSource('chrome-extension://x/app.html?route=account', 'chrome-extension://x/app.html'), 'https://account.bilibili.com/account/home')
  assert.equal(core.lightURL('https://account.bilibili.com/account/home', 'chrome-extension://x/app.html'), 'chrome-extension://x/app.html?route=account')
  assert.ok(core.shellPage('https://account.bilibili.com/account/security')); assert.ok(!core.shellPage('https://account.bilibili.com/account/home'))
  assert.deepEqual(core.accountHome({ isLogin: false }), { loggedIn: false })
  const a = core.accountHome({ isLogin: true, mid: 42, uname: 'u<b>', face: '//i0.hdslb.com/f.jpg', level_info: { current_level: 5, current_exp: 12000, next_exp: 28800 },
    money: 123.45, wallet: { bcoin_balance: 2 }, vipStatus: 1, vip_label: { text: '年度大会员' }, mobile_verified: 1 },
    { following: 10, follower: 23456, dynamic_count: 3 }, { login: true, watch: false, coins: 20, share: false })
  assert.equal(a.level, 5); assert.equal(a.exp, 12000); assert.equal(a.nextExp, 28800); assert.equal(a.coins, '123.4'); assert.equal(a.bcoins, '2')
  assert.equal(a.vip, '年度大会员'); assert.equal(a.followers, '2.3万'); assert.equal(a.picture, 'https://i0.hdslb.com/f.jpg'); assert.equal(a.phone, true)
  assert.deepEqual(a.tasks.map(t => t.done), [true, false, false, false]); assert.equal(a.tasks[2].detail, '20 / 50 经验')
  const top = core.accountHome({ isLogin: true, mid: 1, level_info: { current_level: 6, current_exp: 30000, next_exp: '--' } }, null, null)
  assert.equal(top.nextExp, null); assert.deepEqual(top.tasks, [])
})

test('profile editor routes over the setting page and validates the update form', () => {
  assert.deepEqual(core.route('https://account.bilibili.com/account/setting'), { kind: 'profile', tab: 'info' })
  assert.deepEqual(core.route('https://account.bilibili.com/account/face/upload/'), { kind: 'profile', tab: 'face' })
  for (const url of ['https://account.bilibili.com/account/setting?pb_bili_original=1', 'https://account.bilibili.com/account/face/mall',
    'https://account.bilibili.com/account/settingx']) assert.equal(core.route(url), null, url)
  assert.equal(core.canonical('https://account.bilibili.com/account/face/upload/?x=1'), 'https://account.bilibili.com/account/face/upload')
  assert.ok(core.sitePage('profile'))
  assert.equal(core.lightURL('https://account.bilibili.com/account/setting', 'chrome-extension://x/app.html'), 'https://account.bilibili.com/account/setting')
  const form = core.profileForm({ mid: 42, uname: 'u', sign: 's', sex: '女', birthday: '2000-02-29', nick_free: false },
    { allow: true, realname_or_tel: false, uname_message: '每次 6 硬币', confirm_message: '将扣除 6 硬币', bind_tel: 'https://passport.bilibili.com/account/mobile' })
  assert.equal(form.sex, '女'); assert.equal(form.birthday, '2000-02-29'); assert.equal(form.mid, '42')
  assert.deepEqual(form.rename, { allow: true, needPhone: true, hint: '每次 6 硬币', confirm: '将扣除 6 硬币', bind: 'https://passport.bilibili.com/account/mobile' })
  const bare = core.profileForm({ uname: 'u', sex: 'x', birthday: '' }, { allow: true, realname_or_tel: true, bind_tel: 'javascript:alert(1)' })
  assert.equal(bare.sex, '保密'); assert.equal(bare.birthday, '0000-00-00'); assert.equal(bare.rename.needPhone, false); assert.equal(bare.rename.bind, '')
  assert.equal(core.profileForm({ uname: 'u' }, null).rename.allow, false)
  const today = new Date(2026, 11, 12)
  assert.deepEqual(core.profileUpdate({ uname: ' 名字 ', sign: 'a\r\nb', sex: '男', birthday: '2000-01-31' }, today),
    { uname: '名字', usersign: 'a\nb', sex: '男', birthday: '2000-01-31', source: 'profile_web' })
  assert.equal(core.profileUpdate({ uname: 'a', sex: '保密', birthday: '0000-00-00' }, today).birthday, '0000-00-00')
  assert.throws(() => core.profileUpdate({ uname: '  ', sex: '男' }, today), /昵称不能为空/)
  assert.throws(() => core.profileUpdate({ uname: 'x'.repeat(17), sex: '男' }, today), /16/)
  assert.throws(() => core.profileUpdate({ uname: 'a', sex: '?' }, today), /性别/)
  for (const birthday of ['2001-02-29', '2026-12-12', '1800-01-01', '2000-1-1'])
    assert.throws(() => core.profileUpdate({ uname: 'a', sex: '男', birthday }, today), /出生日期/, birthday)
  assert.deepEqual(core.avatarCrop(400, 200), { sx: 100, sy: 0, side: 200, size: 200 })
  assert.deepEqual(core.avatarCrop(400, 200, 2, -1, 1), { sx: 0, sy: 100, side: 100, size: 100 })
  assert.equal(core.avatarCrop(4000, 3000).size, 720)
  assert.throws(() => core.avatarCrop(0, 10))
})

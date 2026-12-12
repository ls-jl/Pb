// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
importScripts('core.js', 'vendor/md5.min.js')
const core = globalThis.PbBiliCore
let enabled = true, signing = null
const running = new Map()
const cancelledBefore = new Map()
const ua = core.desktopUA(navigator.userAgent, navigator.platform)
const appDocument = chrome.runtime.getURL('app.html')
// Light-page redirects live in the static "light_pages" ruleset: Chromium
// applies them from the first navigation after a browser restart, before this
// worker has started. They are bound to the package, so a rollback to 0.1.0
// cannot keep a redirect to a missing app.html. The desktop identity needs the
// running engine's version, so header rules stay dynamic (they persist too).
const locale = '(?:(?:zh-Hans|zh-Hant|zh-CN|zh-TW|zh-HK|en|en-US|ja|ko)/)?'
async function configure() {
  enabled = (await chrome.storage.local.get('enabled')).enabled !== false
  if (!enabled) { for (const job of running.values()) job.abort(); running.clear() }
  const headers = [{ header: 'User-Agent', operation: 'set', value: ua },
    { header: 'Sec-CH-UA-Mobile', operation: 'set', value: '?0' },
    { header: 'Sec-CH-UA-Platform', operation: 'set', value: '"Linux"' }]
  const planned = !enabled ? [] : [
    { id: 1, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://(www|m|search)\\.bilibili\\.com/' + locale.replace('/)?', '/?)?') + '(\\?|$)', resourceTypes: ['main_frame'] } },
    { id: 2, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      requestDomains: ['api.bilibili.com', 'api.live.bilibili.com'], initiatorDomains: ['www.bilibili.com', 'm.bilibili.com', 'search.bilibili.com', 'space.bilibili.com', 'live.bilibili.com', chrome.runtime.id], resourceTypes: ['xmlhttprequest'] } },
    { id: 3, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://(www|m)\\.bilibili\\.com/' + locale + 'video/BV[^/?]+/?(\\?|$)', resourceTypes: ['main_frame'] } },
    { id: 4, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://(m\\.bilibili\\.com/search/?|search\\.bilibili\\.com/' + locale + '(all|video))(\\?|$)', resourceTypes: ['main_frame'] } },
    // MSE CDN requests must use the same identity as the page and play API.
    // Only Bilibili-initiated media requests to its video CDN are affected.
    { id: 5, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      requestDomains: ['bilivideo.com', 'bilivideo.cn'], initiatorDomains: ['www.bilibili.com', 'm.bilibili.com', 'search.bilibili.com', 'live.bilibili.com'],
      resourceTypes: ['media', 'xmlhttprequest'] } },
    { id: 6, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      requestDomains: ['www.bilibili.com', 'search.bilibili.com'], initiatorDomains: [chrome.runtime.id], resourceTypes: ['xmlhttprequest'] } },
    // Uploader pages (profile, videos, collections, dynamics) keep the desktop site.
    { id: 7, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      // Kept small: Chromium skips regexes over 2 KB compiled (bounded repeats grow fast).
      regexFilter: '^https://(space\\.bilibili\\.com/([a-zA-Z-]+/)?[0-9]+(/upload)?(/video|/lists|/dynamic)?|m\\.bilibili\\.com/space/[0-9]+)/?(\\?|$)', resourceTypes: ['main_frame'] } },
    // Live rooms keep the desktop site (its player and chat).
    { id: 8, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://live\\.bilibili\\.com/(h5/)?[0-9]+/?(\\?|$)', resourceTypes: ['main_frame'] } },
    // Articles and dynamics (/opus/{id}) keep the desktop page under the reader.
    { id: 9, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://(www|m)\\.bilibili\\.com/([a-zA-Z-]+/)?opus/[0-9]+/?(\\?|$)', resourceTypes: ['main_frame'] } },
    // Bangumi / PGC episodes keep the official player.
    { id: 14, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://(www|m)\\.bilibili\\.com/([a-zA-Z-]+/)?bangumi/play/(ss|ep)[0-9]+/?(\\?|$)', resourceTypes: ['main_frame'] } },
    // The login page keeps the desktop form (QR code, password, SMS) under the add-on.
    { id: 15, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://passport\\.bilibili\\.com/(login|pc/passport/login|h5-app/passport/login)/?(\\?|$)', resourceTypes: ['main_frame'] } },
    // The profile editor (nickname, sign, avatar) keeps the desktop setting page.
    { id: 17, priority: 1, action: { type: 'modifyHeaders', requestHeaders: headers }, condition: {
      regexFilter: '^https://account\\.bilibili\\.com/account/(setting|face/upload)/?(\\?|$)', resourceTypes: ['main_frame'] } },
  ]
  // Earlier builds kept redirects 10-12 (and rule 6) as session rules.
  await chrome.declarativeNetRequest.updateSessionRules({ removeRuleIds: [6, 10, 11, 12] })
  await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 17], addRules: planned })
  await chrome.declarativeNetRequest.updateEnabledRulesets(enabled ? { enableRulesetIds: ['light_pages'] } : { disableRulesetIds: ['light_pages'] })
  return enabled
}
let ready = Promise.resolve()
function reconfigure() {
  ready = ready.catch(() => {}).then(configure)
  return ready
}
reconfigure()
chrome.runtime.onInstalled.addListener(reconfigure)
chrome.runtime.onStartup.addListener(reconfigure)
function fail(code) {
  if ([-101, -111].includes(code)) return '需要登录，可在“我”页面登录'
  if ([-352, -412, -509].includes(code)) return 'B 站暂时限制了请求，请稍后重试或返回原版完成验证'
  if (code === 62002) return '视频暂不可用'
  return 'B 站请求未成功（' + code + '）'
}
async function fetchData(path, params, signal, sign = false) {
  const url = new URL(path, 'https://api.bilibili.com')
  if (sign) url.search = core.signedQuery(params, await signingKey(signal), md5)
  else for (const [key, value] of Object.entries(params)) url.searchParams.set(key, String(value))
  const value = JSON.parse(await fetchText(url, signal))
  if (value.code !== 0 && !(path === '/x/web-interface/nav' && value.code === -101 && value.data))
    throw new Error(fail(Number(value.code)))
  if (value.data?.v_voucher) throw new Error('B 站要求验证，请重试或返回原版完成验证')
  // An empty search omits result instead of sending [].
  if (path.endsWith('/search/type') && value.data && value.data.result == null && Number(value.data.numResults) === 0) value.data.result = []
  if ((path.endsWith('/search/type') && !Array.isArray(value.data?.result)) ||
      (path.endsWith('/feed/rcmd') && !Array.isArray(value.data?.item))) throw new Error('B 站列表数据暂不可用，请重试或返回原版')
  return value.data
}
// PGC endpoints answer { code, result } instead of { code, data }.
async function fetchResult(path, params, signal) {
  const url = new URL(path, 'https://api.bilibili.com')
  for (const [key, value] of Object.entries(params)) url.searchParams.set(key, String(value))
  const value = JSON.parse(await fetchText(url, signal))
  if (value.code !== 0) throw new Error(fail(Number(value.code)))
  return value.result
}
async function fetchText(url, signal) {
  const response = await fetch(url, { credentials: 'include', signal, redirect: 'error', cache: 'no-store' })
  if (!response.ok) throw new Error('B 站服务返回 HTTP ' + response.status)
  const size = Number(response.headers.get('content-length') || 0)
  if (size > 2 * 1024 * 1024) throw new Error('站点数据过大')
  const reader = response.body.getReader(), chunks = []; let bytes = 0
  while (true) {
    const chunk = await reader.read()
    if (chunk.done) break
    bytes += chunk.value.byteLength
    if (bytes > 2 * 1024 * 1024) { await reader.cancel(); throw new Error('站点数据过大') }
    chunks.push(chunk.value)
  }
  const body = new Uint8Array(bytes); let offset = 0
  for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.length }
  return new TextDecoder().decode(body)
}
async function signingKey(signal) {
  if (signing && Date.now() - signing.at < 20 * 60 * 1000) return signing.key
  const data = await fetchData('/x/web-interface/nav', {}, signal)
  const names = [data.wbi_img?.img_url, data.wbi_img?.sub_url].map(url => {
    try { return new URL(url).pathname.split('/').pop().split('.')[0] } catch (_) { return '' }
  })
  if (!names.every(name => /^[0-9a-f]{32}$/.test(name))) throw new Error('站点请求签名暂不可用')
  signing = { at: Date.now(), key: names.join('') }; return signing.key
}
async function execute(message, sender, signal) {
  const page = Math.max(1, Math.min(100, Math.floor(Number(message.page) || 1)))
  if (message.op === 'listingMarkup') {
    if (!['home', 'search'].includes(message.kind) || (message.kind === 'home' && page !== 1)) throw new Error('不支持的列表回退')
    // The site redirects unprefixed pages to its locale path; fetch that
    // directly so redirects can stay refused.
    const url = new URL(message.kind === 'home' ? 'https://www.bilibili.com/zh-Hans/' : 'https://search.bilibili.com/zh-Hans/video')
    if (message.kind === 'search') {
      const keyword = String(message.keyword || '').trim().slice(0, 100)
      if (!keyword) throw new Error('请输入搜索内容')
      url.searchParams.set('keyword', keyword)
      url.searchParams.set('order', ['totalrank', 'click', 'pubdate'].includes(message.order) ? message.order : 'totalrank')
      url.searchParams.set('page', String(page))
    }
    return { html: await fetchText(url, signal), source: url.href }
  }
  if (message.op === 'home') return fetchData('/x/web-interface/wbi/index/top/feed/rcmd', {
    fresh_type: 3, ps: 12, fresh_idx: page, fresh_idx_1h: page, homepage_ver: 1, feed_version: 'V8', fetch_row: page, brush: page - 1,
  }, signal, true)
  if (message.op === 'search') {
    const keyword = String(message.keyword || '').trim().slice(0, 100)
    if (!keyword) throw new Error('请输入搜索内容')
    const type = core.searchTypes.includes(message.type) ? message.type : 'video'
    const searchType = { video: 'video', bangumi: 'media_bangumi', pgc: 'media_ft', live: 'live_room', upuser: 'bili_user', article: 'article' }[type]
    // Sorting applies to videos only; other types use the site's default.
    const order = type === 'video' && ['totalrank', 'click', 'pubdate'].includes(message.order) ? message.order : 'totalrank'
    const data = await fetchData('/x/web-interface/wbi/search/type', { search_type: searchType, keyword, order, page, page_size: 12 }, signal, true)
    return { ...data, result: core.searchItems(type, data.result) }
  }
  if (message.op === 'account') {
    // nav returns -101 for anonymous clients, while its data still carries WBI
    // keys. Account reads do not need signing and anonymous is a normal state.
    try {
      const data = await fetchData('/x/web-interface/nav', {}, signal)
      return { loggedIn: data.isLogin === true, name: core.text(data.uname, 80), picture: core.picture(data.face),
        space: data.isLogin && /^\d{1,20}$/.test(String(data.mid)) ? 'https://space.bilibili.com/' + data.mid : '' }
    } catch (error) { if (error.message.startsWith('需要登录')) return { loggedIn: false }; throw error }
  }
  if (message.op === 'accountHome') {
    let nav
    try { nav = await fetchData('/x/web-interface/nav', {}, signal) } catch (error) { if (error.message.startsWith('需要登录')) return { loggedIn: false }; throw error }
    if (nav?.isLogin !== true) return { loggedIn: false }
    // Counts and daily rewards are extras: the page still shows without them.
    const [stat, reward] = await Promise.all([fetchData('/x/web-interface/nav/stat', {}, signal).catch(() => null),
      fetchData('/x/member/web/exp/reward', {}, signal).catch(() => null)])
    return core.accountHome(nav, stat, reward)
  }
  if (message.op === 'details' && core.bvid(message.bvid)) return fetchData('/x/web-interface/view', { bvid: message.bvid }, signal)
  if (message.op === 'related' && core.bvid(message.bvid)) {
    const rows = await fetchData('/x/web-interface/archive/related', { bvid: message.bvid }, signal)
    return core.cards(Array.isArray(rows) ? rows : []).slice(0, 40)
  }
  if (message.op === 'bangumi') {
    const season = String(message.season || ''), episode = String(message.episode || '')
    if (!/^\d{1,15}$/.test(season || episode)) throw new Error('无效番剧标识')
    const result = await fetchResult('/pgc/view/web/season', season ? { season_id: season } : { ep_id: episode }, signal)
    return core.bangumi(result, episode)
  }
  if (message.op === 'liveRoom') {
    const room = String(message.room || '')
    if (!/^\d{1,15}$/.test(room)) throw new Error('无效直播间')
    const live = async (path, params) => {
      const url = new URL(path, 'https://api.live.bilibili.com')
      for (const [key, value] of Object.entries(params)) url.searchParams.set(key, value)
      const value = JSON.parse(await fetchText(url, signal))
      if (value.code !== 0) throw new Error(fail(Number(value.code)))
      return value.data
    }
    const [info, anchor] = await Promise.all([live('/room/v1/Room/get_info', { room_id: room }),
      live('/live_user/v1/UserInfo/get_anchor_in_room', { roomid: room }).catch(() => null)])
    return core.liveRoom(info, anchor)
  }
  if (typeof message.op === 'string' && message.op.startsWith('space')) {
    const mid = String(message.mid || '')
    if (!/^\d{1,20}$/.test(mid)) throw new Error('无效 UP 主标识')
    if (message.op === 'spaceProfile') {
      const [card, stat] = await Promise.all([fetchData('/x/web-interface/card', { mid, photo: 'false' }, signal),
        fetchData('/x/relation/stat', { vmid: mid }, signal).catch(() => null)])
      return core.spaceProfile(card, stat)
    }
    if (message.op === 'spaceVideos') {
      // The signed space search needs browser fingerprint fields; this
      // listing does not. It sorts by date or by plays.
      const data = await fetchData('/x/series/recArchivesByKeywords', { mid, keywords: '', ps: 12, pn: page, orderby: message.order === 'click' ? 'views' : 'senddate' }, signal)
      return { cards: core.cards(data.archives), total: Number(data.page?.total) || 0 }
    }
    if (message.op === 'spaceLists') {
      const data = await fetchData('/x/polymer/web-space/seasons_series_list', { mid, page_num: page, page_size: 10 }, signal)
      return { lists: core.collections(data), total: Number(data.items_lists?.page?.total) || 0 }
    }
    if (message.op === 'spaceListVideos') {
      const id = String(message.id || '')
      if (!/^\d{1,20}$/.test(id)) throw new Error('无效合集标识')
      const data = message.kind === 'series'
        ? await fetchData('/x/series/archives', { mid, series_id: id, pn: page, ps: 12, sort: 'desc' }, signal)
        : await fetchData('/x/polymer/web-space/seasons_archives_list', { mid, season_id: id, page_num: page, page_size: 12, sort_reverse: 'false' }, signal)
      return { cards: core.cards(data.archives), total: Number(data.page?.total ?? data.page?.count) || 0 }
    }
    if (message.op === 'spaceDynamics') {
      const offset = String(message.offset || '')
      if (offset && !/^\d{1,30}$/.test(offset)) throw new Error('无效动态位置')
      return core.dynamics(await fetchData('/x/polymer/web-dynamic/v1/feed/space', { host_mid: mid, offset, timezone_offset: -480, features: 'itemOpusStyle' }, signal))
    }
  }
  if (message.op === 'comments' || message.op === 'replies') {
    if (!/^\d{1,20}$/.test(String(message.aid))) throw new Error('无效视频标识')
    if (message.op === 'replies' && !/^\d{1,20}$/.test(String(message.root))) throw new Error('无效评论标识')
    return fetchData(message.op === 'replies' ? '/x/v2/reply/reply' : '/x/v2/reply', {
      type: 1, oid: message.aid, pn: page, ps: 10,
      ...(message.op === 'replies' ? { root: message.root } : { sort: message.order === 'time' ? 0 : 2 }),
    }, signal)
  }
  throw new Error('不支持的插件操作')
}
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  const ownApp = core.appSource(sender.url || '', appDocument)
  if (sender.id !== chrome.runtime.id || !message || typeof message !== 'object' ||
      (ownApp ? sender.frameId != null && sender.frameId !== 0 : !sender.tab || !core.route(sender.url || ''))) return false
  const tab = sender.tab?.id ?? 'app'
  const owner = (typeof sender.documentId === 'string' ? sender.documentId : String(message.owner || '')).toLowerCase()
  if (!/^[0-9a-f-]{16,40}$/.test(owner)) return false
  const prefix = tab + ':' + owner + ':'
  if (message.op === 'cancel') {
    if (/^[0-9]{1,10}$/.test(String(message.id || ''))) {
      cancelledBefore.set(prefix, Math.max(Number(message.id), cancelledBefore.get(prefix) || 0))
      if (cancelledBefore.size > 256) cancelledBefore.delete(cancelledBefore.keys().next().value)
    }
    for (const [key, job] of running) if (key.startsWith(prefix)) { job.abort(); running.delete(key) }
    respond({ ok: true }); return false
  }
  ;(async () => {
    await ready
    if (message.op === 'bootstrap') {
      const bounds = await chrome.windows.getCurrent()
      return { enabled, ua, bounds: { width: bounds.width, height: bounds.height } }
    }
    if (message.op === 'setEnabled' && typeof message.enabled === 'boolean') {
      await chrome.storage.local.set({ enabled: message.enabled }); await reconfigure()
      return { enabled }
    }
    if (!enabled) throw new Error('插件已关闭')
    const id = String(message.id || '')
    if (!/^[0-9]{1,10}$/.test(id) || running.size >= 12) throw new Error('请求繁忙，请稍后重试')
    if (Number(id) <= (cancelledBefore.get(prefix) || 0)) throw new Error('请求已停止')
    const key = prefix + id
    if (running.has(key)) throw new Error('重复请求')
    const controller = new AbortController(); running.set(key, controller)
    const timer = setTimeout(() => controller.abort(), 15000)
    try { return await execute(message, sender, controller.signal) }
    finally { clearTimeout(timer); if (running.get(key) === controller) running.delete(key) }
  })().then(data => respond({ ok: true, data }), error => respond({ ok: false,
    error: error.name === 'AbortError' ? '请求已停止或超时' : error.name === 'TypeError' ? '网络连接不可用，请检查连接后重试' :
      error.name === 'SyntaxError' ? '站点数据暂时无法解析，可稍后重试或返回原版' : core.text(error.message, 180) }))
  return true
})
chrome.tabs.onRemoved.addListener(tab => {
  for (const [key, job] of running) if (key.startsWith(tab + ':')) { job.abort(); running.delete(key) }
  for (const key of cancelledBefore.keys()) if (key.startsWith(tab + ':')) cancelledBefore.delete(key)
})

// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(function (scope) {
  'use strict'
  const hosts = new Set(['www.bilibili.com', 'm.bilibili.com', 'search.bilibili.com', 'space.bilibili.com', 'live.bilibili.com', 'passport.bilibili.com', 'account.bilibili.com'])
  const bvid = value => /^BV[0-9A-Za-z]{10}$/.test(String(value || ''))
  // The site now prefixes pages with a locale (/zh-Hans, /zh-Hans/all, ...).
  const localePrefix = /^\/(?:zh-Hans|zh-Hant|zh-CN|zh-TW|zh-HK|en|en-US|ja|ko)(?=\/|$)/
  // Search result types, named like the site's search paths (/all = video).
  const searchTypes = ['video', 'bangumi', 'pgc', 'live', 'upuser', 'article']
  const searchType = value => searchTypes.includes(value) ? value : 'video'
  const searchPath = type => type === 'video' ? 'all' : type
  function route(address) {
    let u
    try { u = new URL(address) } catch (_) { return null }
    if (u.protocol !== 'https:' || !hosts.has(u.hostname)) return null
    const pathname = u.pathname.replace(localePrefix, '') || '/'
    // Account centre home; ?pb_bili_original=1 keeps the site's own page.
    // Profile editing (nickname, sign, sex, birthday) and the avatar upload page.
    if (u.hostname === 'account.bilibili.com') {
      if (u.searchParams.has('pb_bili_original')) return null
      if (/^\/account\/home\/?$/.test(pathname)) return { kind: 'account' }
      const edit = /^\/account\/(setting|face\/upload)\/?$/.exec(pathname)
      return edit ? { kind: 'profile', tab: edit[1] === 'setting' ? 'info' : 'face' } : null
    }
    // Login (desktop page and its mobile H5 form); other passport pages stay with the site.
    if (u.hostname === 'passport.bilibili.com')
      return /^\/(login|pc\/passport\/login|h5-app\/passport\/login)\/?$/.test(pathname) ? { kind: 'login', back: loginReturn(u.searchParams.get('gourl')) } : null
    // Uploader pages: the profile and its videos, collections and dynamics.
    // Other space pages (favourites, followers, ...) stay with the site.
    if (u.hostname === 'space.bilibili.com') {
      const space = /^\/(\d{1,20})(?:\/(upload\/video|video|lists|dynamic))?\/?$/.exec(pathname)
      return space ? { kind: 'space', mid: space[1], tab: space[2] === 'dynamic' ? 'dynamic' : space[2] === 'lists' ? 'lists' : 'video' } : null
    }
    // Live rooms (desktop and the mobile /h5/ form); other live pages stay with the site.
    if (u.hostname === 'live.bilibili.com') {
      const room = /^\/(?:h5\/)?(\d{1,15})\/?$/.exec(pathname)
      return room && Number(room[1]) > 0 ? { kind: 'live', room: room[1] } : null
    }
    const mobileSpace = u.hostname === 'm.bilibili.com' && /^\/space\/(\d{1,20})\/?$/.exec(pathname)
    if (mobileSpace) return { kind: 'space', mid: mobileSpace[1], tab: 'video' }
    // Articles and dynamics (read/cv... jumps here); other /read pages stay with the site.
    const main = u.hostname === 'www.bilibili.com' || u.hostname === 'm.bilibili.com'
    // Bangumi and other PGC (film, documentary, ...) episodes.
    const pgc = main && /^\/bangumi\/play\/(ss|ep)(\d{1,15})\/?$/.exec(pathname)
    if (pgc && Number(pgc[2]) > 0) return pgc[1] === 'ep' ? { kind: 'bangumi', episode: pgc[2] } : { kind: 'bangumi', season: pgc[2] }
    const opus = main && /^\/opus\/(\d{1,20})\/?$/.exec(pathname)
    if (opus) return { kind: 'opus', id: opus[1] }
    const video = /^\/video\/(BV[0-9A-Za-z]{10})\/?$/.exec(pathname)
    if (video) return { kind: 'video', bvid: video[1], part: Math.max(1, Math.min(1000, Math.floor(Number(u.searchParams.get('p')) || 1))) }
    const typed = u.hostname === 'search.bilibili.com' && /^\/(all|video|bangumi|pgc|live|upuser|article)?\/?$/.exec(pathname)
    if (typed || (u.hostname === 'm.bilibili.com' && /^\/search\/?$/.test(pathname)))
      return { kind: 'search', keyword: (u.searchParams.get('keyword') || '').slice(0, 100), order: u.searchParams.get('order') || 'totalrank',
        type: searchType(typed?.[1]) }
    if (pathname === '/') {
      const view = u.searchParams.get('pb_bili_view')
      return { kind: view === 'me' || u.hash === '#pb/me' ? 'me' : view === 'settings' || u.hash === '#pb/settings' ? 'settings' : 'home' }
    }
    return null
  }
  // Where a finished login returns: a Bilibili page, never the login itself.
  function loginReturn(value) {
    try {
      const u = new URL(String(value || ''))
      if (u.protocol === 'https:' && (u.hostname === 'bilibili.com' || u.hostname.endsWith('.bilibili.com')) &&
          !/^(passport|passport-api|api)\./.test(u.hostname) && !u.username && !u.password) return u.href
    } catch (_) {}
    return 'https://www.bilibili.com/'
  }
  function loginURL(back) { return 'https://passport.bilibili.com/login?gourl=' + encodeURIComponent(loginReturn(back)) }
  function canonical(address) {
    const r = route(address)
    if (!r) return null
    if (r.kind === 'login') return loginURL(r.back)
    if (r.kind === 'account') return 'https://account.bilibili.com/account/home'
    if (r.kind === 'profile') return 'https://account.bilibili.com/account/' + (r.tab === 'face' ? 'face/upload' : 'setting')
    if (r.kind === 'video') return 'https://www.bilibili.com/video/' + r.bvid + '/' + (r.part > 1 ? '?p=' + r.part : '')
    if (r.kind === 'live') return 'https://live.bilibili.com/' + r.room
    if (r.kind === 'opus') return 'https://www.bilibili.com/opus/' + r.id
    if (r.kind === 'bangumi') return 'https://www.bilibili.com/bangumi/play/' + (r.episode ? 'ep' + r.episode : 'ss' + r.season)
    if (r.kind === 'space') return 'https://space.bilibili.com/' + r.mid + (r.tab === 'dynamic' ? '/dynamic' : r.tab === 'lists' ? '/lists' : '')
    if (r.kind === 'search') return 'https://search.bilibili.com/' + searchPath(r.type) + '?keyword=' + encodeURIComponent(r.keyword) + '&order=' + encodeURIComponent(r.order)
    return 'https://www.bilibili.com/' + (r.kind === 'me' ? '?pb_bili_view=me' : r.kind === 'settings' ? '?pb_bili_view=settings' : '')
  }
  function desktopUA(source, platform = 'Linux aarch64') {
    const version = /(?:Chrome|Chromium)\/([0-9]+(?:\.[0-9]+){0,3})/.exec(source || '')
    if (!version) throw new Error('无法识别 Chromium 版本')
    const architecture = /arm|aarch64/i.test(platform) ? 'aarch64' : 'x86_64'
    return 'Mozilla/5.0 (X11; Linux ' + architecture + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + version[1].split('.')[0] + '.0.0.0 Safari/537.36'
  }
  function appSource(address, appDocument) {
    try {
      const url = new URL(address), expected = new URL(appDocument)
      if (expected.protocol !== 'chrome-extension:' || url.protocol !== expected.protocol || url.host !== expected.host ||
          url.pathname !== expected.pathname || url.username || url.password) return null
      const kind = url.searchParams.get('route') || 'home'
      if (kind === 'search') return canonical('https://search.bilibili.com/' + searchPath(searchType(url.searchParams.get('type') === 'all' ? 'video' : url.searchParams.get('type'))) + '?' + new URLSearchParams({
        keyword: url.searchParams.get('keyword') || '', order: url.searchParams.get('order') || 'totalrank' }))
      if (kind === 'account') return canonical('https://account.bilibili.com/account/home')
      if (['home', 'me', 'settings'].includes(kind)) {
        const view = kind === 'home' ? url.searchParams.get('pb_bili_view') || (url.hash === '#pb/me' ? 'me' : url.hash === '#pb/settings' ? 'settings' : '') : kind
        return canonical('https://www.bilibili.com/?' + new URLSearchParams({ pb_bili_view: view }))
      }
      return null
    } catch (_) { return null }
  }
  function lightURL(address, appDocument) {
    const source = canonical(address), r = source && route(source)
    // The official embed has not passed account/quality equivalence. Keep
    // videos in the working original document, including the selected part.
    if (!r || sitePage(r.kind)) return source || address
    const url = new URL(appDocument); url.searchParams.set('route', r.kind)
    if (r.kind === 'search') {
      url.searchParams.set('keyword', r.keyword); url.searchParams.set('order', r.order)
      if (r.type !== 'video') url.searchParams.set('type', r.type)
    }
    return url.href
  }
  function text(value, limit = 500) {
    return String(value ?? '').replace(/<\/?em\b[^>]*>/gi, '')
      .replace(/&(amp|quot|lt|gt|apos);/g, (_, key) => ({ amp: '&', quot: '"', lt: '<', gt: '>', apos: "'" })[key])
      .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').slice(0, limit)
  }
  function picture(value) {
    try {
      const u = new URL(String(value || '').replace(/^\/\//, 'https://'))
      if (u.protocol === 'http:') u.protocol = 'https:'
      return u.protocol === 'https:' && (u.hostname === 'hdslb.com' || u.hostname.endsWith('.hdslb.com')) ? u.href : ''
    } catch (_) { return '' }
  }
  function thumbnail(value) {
    const raw = picture(value)
    if (!raw) return ''
    const u = new URL(raw)
    if (!u.pathname.includes('@')) u.pathname += '@480w_270h_1c.webp'
    return u.href
  }
  function count(value) {
    const n = Number(value)
    if (!Number.isFinite(n) || n < 0) return ''
    if (n < 10000) return String(Math.floor(n))
    const wan = (n / 10000).toFixed(n >= 100000 ? 0 : 1)
    // 9999.9万 would round to "10000万": switch to 亿 there.
    return Number(wan) >= 10000 ? (n / 1e8).toFixed(n >= 1e9 ? 0 : 1) + '亿' : wan + '万'
  }
  function duration(value) {
    if (typeof value === 'string' && /^\d{1,3}:\d{2}(?::\d{2})?$/.test(value)) return value
    const n = Math.max(0, Math.floor(Number(value) || 0))
    return (n >= 3600 ? Math.floor(n / 3600) + ':' : '') + String(Math.floor(n / 60) % 60).padStart(n >= 3600 ? 2 : 1, '0') + ':' + String(n % 60).padStart(2, '0')
  }
  function cards(rows) {
    const seen = new Set()
    return (Array.isArray(rows) ? rows : []).slice(0, 100).flatMap(row => {
      if (!row || !bvid(row.bvid) || seen.has(row.bvid) || (row.goto && row.goto !== 'av')) return []
      const title = text(row.title).trim()
      if (!title) return []
      // Space listings (arc/search vlist) send the duration as "length".
      const raw = row.duration ?? row.length, seconds = Number(raw)
      const recordedDuration = typeof raw === 'string' && /^\d{1,3}:\d{2}(?::\d{2})?$/.test(raw) ? raw :
        Number.isFinite(seconds) && seconds > 0 ? duration(seconds) : ''
      seen.add(row.bvid)
      return [{ bvid: row.bvid, title, picture: thumbnail(row.pic),
        owner: text(row.owner?.name || row.author, 80), duration: recordedDuration,
        views: count(row.stat?.view ?? row.play), url: 'https://www.bilibili.com/video/' + row.bvid + '/' }]
    })
  }
  function markupListing(html, address) {
    const source = canonical(address), r = source && route(source)
    if (!r || !['home', 'search'].includes(r.kind) || typeof html !== 'string' || html.length > 2 * 1024 * 1024) return { cards: [], state: '' }
    // Template content belongs to an inert document. Never insert its nodes,
    // scripts, handlers or styles into the live extension document.
    const template = document.createElement('template'); template.innerHTML = html
    const rows = [], seen = new Set(), durations = new Map()
    for (const anchor of template.content.querySelectorAll('a[href*="/video/BV"]')) {
      let target
      try { target = new URL(anchor.getAttribute('href'), source).href } catch (_) { continue }
      const video = route(target)
      if (!video?.bvid || seen.has(video.bvid)) continue
      const parent = anchor.closest('.bili-video-card, .video-item, .video-list-item') || anchor.parentElement
      const title = anchor.getAttribute('title') || parent?.querySelector('h3')?.textContent || (!anchor.querySelector('img') ? anchor.textContent : '')
      if (!title?.trim()) continue
      seen.add(video.bvid)
      const duration = parent?.querySelector('.bili-video-card__stats__duration, .duration')?.textContent.trim()
      if (duration && /^\d{1,3}:\d{2}(?::\d{2})?$/.test(duration)) durations.set(video.bvid, duration)
      const image = parent?.querySelector('img')
      rows.push({ bvid: video.bvid, title: title.trim(), pic: image?.getAttribute('data-src') || image?.getAttribute('src'),
        author: parent?.querySelector('.bili-video-card__info--author, .up-name')?.textContent || '' })
      if (rows.length >= 24) break
    }
    const state = [...template.content.querySelectorAll('script:not([src])')].map(node => node.textContent.trim())
      .find(value => value.startsWith('window.__pinia=') || value.startsWith('window.__pinia =')) || ''
    return { cards: cards(rows).map(row => ({ ...row, duration: durations.get(row.bvid) || '' })), state }
  }
  // Native site dialogs: close the site's own unsolicited login prompts; a
  // dialog that follows the user's action on an official control (or one we
  // cannot close) is lifted above the add-on instead of tearing it down.
  function dialogAction({ kind, userInitiated, closable }) {
    if (userInitiated) return 'lift'
    return kind === 'login' && closable ? 'close' : 'lift'
  }
  // Native range inputs can keep sending input after the site swaps videos.
  // Revoking the owner must not let that pointer start another preview.
  function seekGesture() {
    let pointer = null, owner = null, dragging = false
    function begin(id, video) { pointer = id; owner = video; dragging = false }
    function preview(video) {
      if (!video || pointer != null && owner !== video) return false
      owner = video; dragging = true
      return true
    }
    function cancel() { owner = null; dragging = false }
    function finish(video, value, id) {
      if (id != null && pointer !== id) return
      if (id != null) pointer = null
      if (dragging && video && video === owner && Number.isFinite(video.duration))
        video.currentTime = Math.max(0, Math.min(video.duration, Number(value)))
      cancel()
    }
    return { begin, preview, cancel, finish, get dragging() { return dragging } }
  }
  // Activate on pointerup even if Chromium suppresses the post-swipe click.
  // A sheet can change the click target, but not the originating pointer.
  function controlTaps() {
    let pressed, activated
    function reset() { pressed = activated = null }
    function down(event, target) {
      reset()
      if (target && event.isPrimary && event.button === 0)
        pressed = { target, id: event.pointerId, x: event.clientX, y: event.clientY }
    }
    function up(event, target) {
      const press = pressed; pressed = null
      if (!press || press.id !== event.pointerId || target !== press.target || target.disabled ||
          Math.hypot(event.clientX - press.x, event.clientY - press.y) > 12) return
      activated = { id: press.id, x: event.clientX, y: event.clientY, at: event.timeStamp }
      target.click()
    }
    function duplicate(event) {
      if (!event.isTrusted || !activated) return false
      const tap = activated; activated = null
      return event.detail > 0 && event.pointerId === tap.id && event.timeStamp - tap.at <= 700 &&
        Math.hypot(event.clientX - tap.x, event.clientY - tap.y) <= 24
    }
    return { down, up, duplicate, reset }
  }
  function ago(seconds, now = Date.now() / 1000) {
    const value = Number(seconds)
    if (!Number.isFinite(value) || value <= 0) return ''
    const delta = Math.max(0, Math.floor(now - value))
    if (delta < 60) return '刚刚'
    if (delta < 3600) return Math.floor(delta / 60) + ' 分钟前'
    if (delta < 86400) return Math.floor(delta / 3600) + ' 小时前'
    if (delta < 86400 * 30) return Math.floor(delta / 86400) + ' 天前'
    const date = new Date(value * 1000), year = new Date(now * 1000).getFullYear()
    return (date.getFullYear() !== year ? date.getFullYear() + '-' : '') + (date.getMonth() + 1) + '-' + date.getDate()
  }
  function markupCards(html, address) { return markupListing(html, address).cards }
  const mix = [46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52]
  function signedQuery(params, key, md5, timestamp = Math.floor(Date.now() / 1000)) {
    if (typeof key !== 'string' || key.length !== 64) throw new Error('站点请求签名不可用')
    const salt = mix.map(index => key[index]).join('').slice(0, 32)
    const values = Object.assign({}, params, { wts: timestamp })
    const query = Object.keys(values).sort().map(k => encodeURIComponent(k) + '=' + encodeURIComponent(String(values[k]).replace(/[!'()*]/g, ''))).join('&')
    return query + '&w_rid=' + md5(query + salt)
  }
  // Non-video search results: one shape for every type. Links are built
  // from validated ids, never taken from the response.
  function searchItems(type, rows) {
    if (searchType(type) === 'video') return cards(rows).map(row => ({ ...row, key: row.bvid, type: 'video' }))
    const seen = new Set(), id = value => /^\d{1,20}$/.test(String(value ?? '')) ? String(value) : ''
    return (Array.isArray(rows) ? rows : []).slice(0, 100).flatMap(row => {
      if (!row) return []
      let item = null
      if (type === 'bangumi' || type === 'pgc') {
        const season = id(row.season_id)
        if (season) item = { key: 'ss' + season, title: text(row.title), picture: thumbnail(row.cover), url: 'https://www.bilibili.com/bangumi/play/ss' + season,
          owner: text(row.styles || row.season_type_name, 80), badge: text(row.index_show || row.season_type_name, 40) }
      } else if (type === 'live') {
        const room = id(row.roomid)
        if (room) item = { key: 'live' + room, title: text(row.title), picture: thumbnail(row.user_cover || row.cover), url: 'https://live.bilibili.com/' + room,
          owner: text(row.uname, 80), views: count(row.online), badge: row.live_status === 0 ? '未开播' : '直播' }
      } else if (type === 'upuser') {
        const mid = id(row.mid)
        if (mid) item = { key: 'u' + mid, title: text(row.uname, 80), picture: picture(row.upic), url: 'https://space.bilibili.com/' + mid,
          owner: text(row.usign, 120), views: count(row.fans), badge: row.videos ? row.videos + ' 个视频' : '' }
      } else if (type === 'article') {
        const cv = id(row.id)
        if (cv) item = { key: 'cv' + cv, title: text(row.title), picture: thumbnail(Array.isArray(row.image_urls) ? row.image_urls[0] : ''),
          url: 'https://www.bilibili.com/read/cv' + cv, owner: text(row.category_name || '', 80), views: count(row.view), badge: '专栏' }
      }
      if (!item || !item.title.trim() || seen.has(item.key)) return []
      seen.add(item.key)
      return [{ ...item, type }]
    })
  }
  const numericId = value => /^\d{1,20}$/.test(String(value ?? '')) ? String(value) : ''
  // Uploader profile from /x/web-interface/card and /x/relation/stat.
  function spaceProfile(card, stat) {
    const c = card?.card || {}
    return { mid: numericId(c.mid), name: text(c.name, 80), face: picture(c.face), sign: text(c.sign, 300),
      fans: count(stat?.follower ?? c.fans), following: count(stat?.following ?? c.attention), videos: count(card?.archive_count),
      official: text(c.Official?.title, 80) }
  }
  // Collections (seasons) and series of an uploader.
  function collections(data) {
    const lists = data?.items_lists || {}
    const one = (kind, row) => {
      const meta = row?.meta || {}, id = numericId(kind === 'season' ? meta.season_id : meta.series_id)
      const name = text(meta.name, 120).trim()
      return id && name ? [{ kind, id, name, picture: thumbnail(meta.cover || row.archives?.[0]?.pic), total: Number(meta.total) || 0,
        description: text(meta.description, 200) }] : []
    }
    return [...(lists.seasons_list || []).slice(0, 50).flatMap(row => one('season', row)), ...(lists.series_list || []).slice(0, 50).flatMap(row => one('series', row))]
  }
  // Space dynamics (/x/polymer/web-dynamic/v1/feed/space) in one flat shape.
  function dynamicItem(item, depth = 0) {
    if (!item || typeof item !== 'object') return null
    const modules = item.modules || {}, author = modules.module_author || {}, body = modules.module_dynamic || {}, major = body.major || {}
    const out = { id: numericId(item.id_str), type: String(item.type || ''), author: text(author.name, 80), face: picture(author.face),
      time: text(author.pub_time, 40), text: text(body.desc?.text, 2000), images: [], video: null, link: null, forward: null,
      stats: { comment: count(modules.module_stat?.comment?.count), forward: count(modules.module_stat?.forward?.count), like: count(modules.module_stat?.like?.count) } }
    if (major.archive && bvid(major.archive.bvid)) {
      const a = major.archive
      out.video = { bvid: a.bvid, title: text(a.title), picture: thumbnail(a.cover), duration: /^\d{1,3}:\d{2}(?::\d{2})?$/.test(a.duration_text || '') ? a.duration_text : '',
        views: count(a.stat?.play), owner: out.author, url: 'https://www.bilibili.com/video/' + a.bvid + '/' }
    }
    const pics = major.draw?.items || major.opus?.pics || []
    out.images = pics.slice(0, 9).map(pic => thumbnailSquare(pic?.src || pic?.url)).filter(Boolean)
    if (major.opus) { out.title = text(major.opus.title, 200); out.text ||= text(major.opus.summary?.text, 2000) }
    if (major.article) {
      const cv = numericId(major.article.id)
      out.title = text(major.article.title, 200); out.text ||= text(major.article.desc, 600)
      if (cv) out.link = { url: 'https://www.bilibili.com/read/cv' + cv, label: '阅读专栏' }
      out.images = (major.article.covers || []).slice(0, 3).map(thumbnailSquare).filter(Boolean)
    }
    if (!out.link && out.id && !out.video) out.link = { url: 'https://www.bilibili.com/opus/' + out.id, label: '查看详情' }
    if (item.orig && depth === 0) out.forward = dynamicItem(item.orig, 1)
    return out.id || out.forward || out.video ? out : null
  }
  function thumbnailSquare(value) {
    const raw = picture(value)
    if (!raw) return ''
    const u = new URL(raw)
    if (!u.pathname.includes('@')) u.pathname += '@240w_240h_1c.webp'
    return u.href
  }
  // The site's own space video listing (/x/space/wbi/arc/search).
  function spaceVideos(data) {
    return { cards: cards(data?.list?.vlist), total: Number(data?.page?.count) || 0 }
  }
  function dynamics(data) {
    return { items: (Array.isArray(data?.items) ? data.items : []).slice(0, 30).map(item => dynamicItem(item)).filter(Boolean),
      offset: /^\d{1,30}$/.test(String(data?.offset || '')) ? String(data.offset) : '', more: !!data?.has_more }
  }
  // Account centre: /x/web-interface/nav, /nav/stat and /x/member/web/exp/reward.
  function accountHome(nav, stat, reward) {
    if (nav?.isLogin !== true) return { loggedIn: false }
    const level = nav.level_info || {}, n = value => Number.isFinite(Number(value)) && Number(value) >= 0 ? Number(value) : null
    const next = n(level.next_exp), now = n(level.current_exp)
    const coins = n(reward?.coins)
    return { loggedIn: true, mid: numericId(nav.mid), name: text(nav.uname, 80), picture: picture(nav.face),
      level: Math.max(0, Math.min(7, Math.floor(n(level.current_level) ?? 0))), exp: now, nextExp: next != null && next > 0 ? next : null,
      coins: n(nav.money) != null ? String(Math.floor(n(nav.money) * 10) / 10) : '', bcoins: n(nav.wallet?.bcoin_balance) != null ? String(n(nav.wallet.bcoin_balance)) : '',
      vip: Number(nav.vipStatus) === 1 ? text(nav.vip_label?.text, 20).trim() || '大会员' : '',
      following: count(stat?.following), followers: count(stat?.follower), dynamics: count(stat?.dynamic_count),
      tasks: reward && typeof reward === 'object' ? [
        { name: '每日登录', done: reward.login === true, detail: '+5 经验' },
        { name: '观看视频', done: reward.watch === true, detail: '+5 经验' },
        { name: '投币', done: coins != null && coins >= 50, detail: (coins != null ? Math.min(50, coins) : 0) + ' / 50 经验' },
        { name: '分享视频', done: reward.share === true, detail: '+5 经验' }] : [],
      phone: nav.mobile_verified === 1 || nav.mobile_verified === true, email: nav.email_verified === 1 || nav.email_verified === true }
  }
  // Profile editor: /x/member/web/account and /x/member/uname/update/message,
  // read the way the site's own setting page reads them.
  const sexes = ['男', '女', '保密']
  function profileForm(account, message) {
    const birthday = /^\d{4}-\d{2}-\d{2}$/.test(String(account?.birthday || '')) ? account.birthday : '0000-00-00'
    let bind = ''
    try { const u = new URL(String(message?.bind_tel || '')); if (u.protocol === 'https:' && /(^|\.)bilibili\.com$/.test(u.hostname) && !u.username && !u.password) bind = u.href } catch (_) {}
    const allow = message?.allow === true
    return { mid: numericId(account?.mid), uname: text(account?.uname, 40), sign: text(account?.sign, 300), sex: sexes.includes(account?.sex) ? account.sex : '保密',
      birthday, nickFree: account?.nick_free === true,
      // The site disables the nickname unless renaming is allowed, and asks
      // for a bound phone (or real name) first when it is not.
      rename: { allow, needPhone: allow && !message?.realname_or_tel, hint: text(message?.uname_message, 200).trim(), confirm: text(message?.confirm_message, 200).trim(), bind } }
  }
  // Form fields for POST /x/member/web/update (csrf is added by the caller).
  function profileUpdate(form, today = new Date()) {
    const uname = String(form?.uname ?? '').trim()
    if (!uname) throw new Error('昵称不能为空')
    if ([...uname].length > 16) throw new Error('昵称最多 16 个字')
    if (!sexes.includes(form?.sex)) throw new Error('请选择性别')
    const birthday = String(form?.birthday || '0000-00-00')
    if (birthday !== '0000-00-00') {
      const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(birthday), date = day && new Date(Date.UTC(+day[1], day[2] - 1, +day[3]))
      if (!date || date.toISOString().slice(0, 10) !== birthday || +day[1] < 1900) throw new Error('出生日期无效')
      const limit = new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()))
      if (date >= limit) throw new Error('出生日期需早于今天')
    }
    return { uname, usersign: String(form?.sign ?? '').replace(/\r\n?/g, '\n'), sex: form.sex, birthday, source: 'profile_web' }
  }
  // Square crop of a w×h image: zoom >= 1 and a centre offset in [-1, 1].
  function avatarCrop(w, h, zoom = 1, x = 0, y = 0, limit = 720) {
    if (!(w > 0 && h > 0)) throw new Error('图片无效')
    const side = Math.min(w, h) / Math.max(1, Math.min(8, Number(zoom) || 1))
    const clamp = value => Math.max(-1, Math.min(1, Number(value) || 0))
    const left = (w - side) / 2 * (1 + clamp(x)), top = (h - side) / 2 * (1 + clamp(y))
    return { sx: left, sy: top, side, size: Math.max(1, Math.round(Math.min(limit, side))) }
  }
  // Kinds rendered over the real site page (kept beneath); the others use app.html.
  function sitePage(kind) { return ['video', 'space', 'live', 'opus', 'bangumi', 'login', 'profile'].includes(kind) }
  // PGC season (/pgc/view/web/season): info and the main episode list.
  function bangumi(result, episode = '') {
    const episodes = (Array.isArray(result?.episodes) ? result.episodes : []).slice(0, 2000).flatMap((row, index) => {
      const id = numericId(row?.id ?? row?.ep_id)
      if (!id) return []
      const label = text(row.title, 40).trim()
      return [{ id, aid: numericId(row.aid), title: /^\d+(\.\d+)?$/.test(label) ? '第' + label + (result?.type === 2 ? '集' : '话') : label || String(index + 1),
        longTitle: text(row.long_title, 120).trim(), badge: text(row.badge, 12).trim(), url: 'https://www.bilibili.com/bangumi/play/ep' + id }]
    })
    const wanted = numericId(episode) || numericId(result?.user_status?.progress?.last_ep_id)
    const current = episodes.find(row => row.id === wanted) || episodes[0] || null
    const stat = result?.stat || {}
    return { season: numericId(result?.season_id), title: text(result?.season_title || result?.title, 120).trim(), cover: thumbnail(result?.cover),
      description: text(result?.evaluate, 2000).trim(), rating: Number(result?.rating?.score) > 0 ? String(result.rating.score) : '',
      styles: (Array.isArray(result?.styles) ? result.styles : []).slice(0, 6).map(v => text(v, 12)).filter(Boolean).join(' · '),
      kind: text(result?.type_name || '', 12), views: count(stat.views), danmakus: count(stat.danmakus), followers: count(stat.favorites ?? stat.follow),
      episodes, current }
  }
  // Live room: /room/v1/Room/get_info and the anchor's /get_anchor_in_room.
  function liveRoom(info, anchor) {
    const user = anchor?.info || {}
    return { room: numericId(info?.room_id), uid: numericId(info?.uid || user.uid), title: text(info?.title, 120).trim(),
      cover: thumbnail(info?.user_cover || info?.keyframe), online: count(info?.online), followers: count(info?.attention),
      area: [text(info?.parent_area_name, 30), text(info?.area_name, 30)].filter(Boolean).join(' · '),
      status: Number(info?.live_status) === 1 ? 'live' : Number(info?.live_status) === 2 ? 'round' : 'off',
      description: text(String(info?.description || '').replace(/<[^>]*>/g, ' '), 400).replace(/\s+/g, ' ').trim(),
      anchor: { name: text(user.uname, 80), face: picture(user.face) } }
  }
  // Any other Bilibili page gets the floating navigation shell.
  function shellPage(address) {
    let u
    try { u = new URL(address) } catch (_) { return false }
    return u.protocol === 'https:' && (u.hostname === 'bilibili.com' || u.hostname.endsWith('.bilibili.com')) &&
      !/^(api|passport-api|s1|i\d)\./.test(u.hostname) && !route(u.href)
  }
  const api = { hosts, bvid, route, loginURL, loginReturn, accountHome, profileForm, profileUpdate, avatarCrop, shellPage, sitePage, liveRoom, bangumi, searchTypes, searchItems, spaceProfile, collections, dynamics, spaceVideos, canonical, appSource, lightURL, desktopUA, text, picture, thumbnail, count, duration, cards, markupListing, markupCards, signedQuery, dialogAction, seekGesture, controlTaps, ago }
  if (typeof module !== 'undefined' && module.exports) module.exports = api
  else Object.defineProperty(scope, 'PbBiliCore', { value: api, configurable: true })
})(globalThis)

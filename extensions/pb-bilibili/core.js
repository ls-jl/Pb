// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(function (scope) {
  'use strict'
  const hosts = new Set(['www.bilibili.com', 'm.bilibili.com', 'search.bilibili.com'])
  const bvid = value => /^BV[0-9A-Za-z]{10}$/.test(String(value || ''))
  function route(address) {
    let u
    try { u = new URL(address) } catch (_) { return null }
    if (u.protocol !== 'https:' || !hosts.has(u.hostname)) return null
    const video = /^\/video\/(BV[0-9A-Za-z]{10})\/?$/.exec(u.pathname)
    if (video) return { kind: 'video', bvid: video[1], part: Math.max(1, Math.min(1000, Math.floor(Number(u.searchParams.get('p')) || 1))) }
    if ((u.hostname === 'search.bilibili.com' && ['/all', '/video', '/'].includes(u.pathname)) ||
        (u.hostname === 'm.bilibili.com' && /^\/search\/?$/.test(u.pathname)))
      return { kind: 'search', keyword: (u.searchParams.get('keyword') || '').slice(0, 100), order: u.searchParams.get('order') || 'totalrank' }
    if (u.pathname === '/') {
      const view = u.searchParams.get('pb_bili_view')
      return { kind: view === 'me' || u.hash === '#pb/me' ? 'me' : view === 'settings' || u.hash === '#pb/settings' ? 'settings' : 'home' }
    }
    return null
  }
  function canonical(address) {
    const r = route(address)
    if (!r) return null
    if (r.kind === 'video') return 'https://www.bilibili.com/video/' + r.bvid + '/' + (r.part > 1 ? '?p=' + r.part : '')
    if (r.kind === 'search') return 'https://search.bilibili.com/all?keyword=' + encodeURIComponent(r.keyword) + '&order=' + encodeURIComponent(r.order)
    return 'https://www.bilibili.com/' + (r.kind === 'me' ? '?pb_bili_view=me' : r.kind === 'settings' ? '?pb_bili_view=settings' : '')
  }
  function desktopUA(source, platform = 'Linux aarch64') {
    const version = /(?:Chrome|Chromium)\/([0-9]+(?:\.[0-9]+){0,3})/.exec(source || '')
    if (!version) throw new Error('无法识别 Chromium 版本')
    const architecture = /arm|aarch64/i.test(platform) ? 'aarch64' : 'x86_64'
    return 'Mozilla/5.0 (X11; Linux ' + architecture + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + version[1].split('.')[0] + '.0.0.0 Safari/537.36'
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
    return !Number.isFinite(n) || n < 0 ? '' : n >= 10000 ? (n / 10000).toFixed(n >= 100000 ? 0 : 1) + '万' : String(Math.floor(n))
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
      seen.add(row.bvid)
      return [{ bvid: row.bvid, title: text(row.title), picture: thumbnail(row.pic),
        owner: text(row.owner?.name || row.author, 80), duration: duration(row.duration),
        views: count(row.stat?.view ?? row.play), url: 'https://www.bilibili.com/video/' + row.bvid + '/' }]
    })
  }
  const mix = [46,47,18,2,53,8,23,32,15,50,10,31,58,3,45,35,27,43,5,49,33,9,42,19,29,28,14,39,12,38,41,13,37,48,7,16,24,55,40,61,26,17,0,1,60,51,30,4,22,25,54,21,56,59,6,63,57,62,11,36,20,34,44,52]
  function signedQuery(params, key, md5, timestamp = Math.floor(Date.now() / 1000)) {
    if (typeof key !== 'string' || key.length !== 64) throw new Error('站点请求签名不可用')
    const salt = mix.map(index => key[index]).join('').slice(0, 32)
    const values = Object.assign({}, params, { wts: timestamp })
    const query = Object.keys(values).sort().map(k => encodeURIComponent(k) + '=' + encodeURIComponent(String(values[k]).replace(/[!'()*]/g, ''))).join('&')
    return query + '&w_rid=' + md5(query + salt)
  }
  const api = { hosts, bvid, route, canonical, desktopUA, text, picture, thumbnail, count, duration, cards, signedQuery }
  if (typeof module !== 'undefined' && module.exports) module.exports = api
  else Object.defineProperty(scope, 'PbBiliCore', { value: api, configurable: true })
})(globalThis)

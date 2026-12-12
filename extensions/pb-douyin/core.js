// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
;(function (scope) {
  'use strict'
  const hosts = new Set(['www.douyin.com', 'm.douyin.com'])
  const videoID = value => typeof value === 'string' && /^\d{15,22}$/.test(value)
  const text = (value, max = 500) => String(value ?? '').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').slice(0, max)
  function route(address) {
    try {
      const u = new URL(address)
      if (u.protocol !== 'https:' || !hosts.has(u.hostname) || u.username || u.password || u.port) return null
      const match = /^\/(?:share\/)?video\/(\d{15,22})\/?$/.exec(u.pathname)
      if (match) return { kind: 'video', id: match[1] }
      if (['/', '/jingxuan', '/recommend'].includes(u.pathname)) {
        const id = u.searchParams.get('modal_id')
        return videoID(id) ? { kind: 'video', id } : { kind: 'home' }
      }
      const search = /^\/search\/([^/]+)\/?$/.exec(u.pathname)
      if (search) return { kind: 'search', keyword: text(decodeURIComponent(search[1]), 80).trim() }
    } catch (_) {}
    return null
  }
  function canonical(address) {
    const r = route(address)
    if (!r) return null
    return r.kind === 'video' ? 'https://www.douyin.com/video/' + r.id : r.kind === 'search' ?
      'https://www.douyin.com/search/' + encodeURIComponent(r.keyword) + '?type=video' : 'https://www.douyin.com/?recommend=1&from_nav=1'
  }
  function picture(value) {
    try {
      const u = new URL(String(value || '').replace(/^\/\//, 'https://'))
      return u.href.length <= 4096 && u.protocol === 'https:' && !u.username && !u.password && !u.port &&
        ['douyinpic.com', 'douyinstatic.com', 'byteimg.com', 'pstatp.com'].some(h => u.hostname === h || u.hostname.endsWith('.' + h)) ? u.href : ''
    } catch (_) { return '' }
  }
  function videos(value) {
    const seen = new Set()
    return (Array.isArray(value) ? value : []).slice(0, 80).flatMap(row => {
      if (!row || !videoID(row.id) || seen.has(row.id)) return []
      const title = text(row.title, 600).trim()
      if (!title) return []
      seen.add(row.id)
      const count = number => typeof number === 'number' && Number.isFinite(number) && number >= 0 ? Math.floor(number) : null
      return [{ id: row.id, title, author: text(row.author, 80), poster: picture(row.poster),
        likes: count(row.likes), comments: count(row.comments),
        width: count(row.width), height: count(row.height), url: 'https://www.douyin.com/video/' + row.id }]
    })
  }
  function count(value) { return value == null ? '' : value >= 10000 ? (value / 10000).toFixed(1) + '万' : String(value) }
  function clock(value) { const n = Math.max(0, Math.floor(Number(value) || 0)); return Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0') }
  function desktopUA(source, platform = '') {
    const version = /(?:Chrome|Chromium)\/(\d+)/.exec(source || '')
    if (!version) throw Error('无法识别 Chromium 版本')
    return 'Mozilla/5.0 (X11; Linux ' + (/arm|aarch64/i.test(platform) ? 'aarch64' : 'x86_64') + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + version[1] + '.0.0.0 Safari/537.36'
  }
  function ownPage(address, app) {
    try {
      const u = new URL(address), a = new URL(app)
      return u.protocol === 'chrome-extension:' && u.host === a.host && u.pathname === a.pathname && !u.username && !u.password && !u.port &&
        ['home', 'search', 'me', 'settings'].includes(u.searchParams.get('route') || 'home')
    } catch (_) { return false }
  }
  function swipe(start, end, width, height) {
    const dx = end.x - start.x, dy = end.y - start.y, elapsed = end.at - start.at
    return elapsed > 0 && elapsed <= 750 && Math.abs(dy) >= Math.max(48, Math.min(100, height * .18)) &&
      Math.abs(dy) >= Math.abs(dx) * 2 && Math.abs(dx) < width * .35 ? (dy < 0 ? 1 : -1) : 0
  }
  function playerFor(video, route) {
    if (!video.isConnected || video.error || video.closest('.__pre_create_player__')) return null
    const root = video.closest('.douyin-player, .xgplayer') || video.closest('[data-e2e="player-container"]')
    if (!root || route.kind === 'video' && root.closest('[class*="video_"]') && !root.closest('.video_' + route.id)) return null
    return root
  }
  function chooseVideo(nodes, route) {
    // Preserve DOM order within each priority, without copying or sorting the collection.
    let paused = null
    for (const video of nodes) {
      if (video.readyState < 2 || !video.videoWidth || paused && video.paused) continue
      const player = playerFor(video, route)
      if (!player) continue
      if (!video.paused) return { video, player }
      paused = { video, player }
    }
    return paused
  }
  const api = { hosts, videoID, text, route, canonical, picture, videos, count, clock, desktopUA, ownPage, swipe, playerFor, chooseVideo }
  if (typeof module !== 'undefined' && module.exports) module.exports = api
  else Object.defineProperty(scope, 'PbDouyinCore', { value: api, configurable: true })
})(globalThis)

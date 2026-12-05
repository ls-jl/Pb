// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(() => {
  'use strict'
  if (location.hostname !== 'www.douyin.com' || !(/^\/(?:video\/\d{15,22}\/?|search\/[^/]+\/?|jingxuan|recommend)?$/.test(location.pathname))) return
  const restores = [], readers = new Set()
  let live = true, generation = 1, cached = [], cachedChannel = 'feed', cachedPage = '', seq = 0
  function override(object, property, value) {
    const descriptor = Object.getOwnPropertyDescriptor(object, property)
    if (descriptor && !descriptor.configurable) return
    Object.defineProperty(object, property, { configurable: true, get: () => value })
    restores.push(() => descriptor ? Object.defineProperty(object, property, descriptor) : delete object[property])
  }
  try {
    if (sessionStorage.getItem('pb-douyin-original') !== '1') {
      const major = /(?:Chrome|Chromium)\/(\d+)/.exec(navigator.userAgent)?.[1]
      if (major) {
        const platform = 'Linux ' + (/arm|aarch64/i.test(navigator.platform) ? 'aarch64' : 'x86_64')
        const ua = 'Mozilla/5.0 (X11; ' + platform + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + major + '.0.0.0 Safari/537.36'
        override(Navigator.prototype, 'userAgent', ua); override(Navigator.prototype, 'appVersion', ua.slice(8)); override(Navigator.prototype, 'platform', platform)
        const native = navigator.userAgentData
        if (native) {
          const hints = { brands: native.brands.map(b => ({ ...b })), mobile: false, platform: 'Linux' }
          override(Navigator.prototype, 'userAgentData', Object.freeze({ ...hints, toJSON: () => ({ ...hints }), getHighEntropyValues: async keys => ({
            ...await native.getHighEntropyValues(keys), ...hints, ...(keys.includes('model') ? { model: '' } : {}),
          }) }))
        }
      }
    }
  } catch (_) {}
  const key = () => location.pathname + location.search
  const documentPage = key()
  const allowed = address => {
    try {
      const u = new URL(typeof address === 'string' || address instanceof URL ? address : address.url, location.href)
      if (u.origin !== location.origin) return null
      if (/^\/aweme\/v1\/web\/(?:general\/search\/single|search\/item)\/?$/.test(u.pathname)) return 'search'
      if (/^\/aweme\/v1\/web\/aweme\/detail\/?$/.test(u.pathname)) return 'detail'
      if (/^\/aweme\/v1\/web\/(?:tab\/feed|douyin\/select\/aweme\/recommend)\/?$/.test(u.pathname)) return 'feed'
    } catch (_) { return false }
  }
  function project(value) {
    const rows = [], seen = new Set(); let budget = 6000, bytes = 0
    function visit(x, depth) {
      if (--budget < 0 || depth > 8 || !x || typeof x !== 'object' || rows.length >= 60) return
      const id = x.aweme_id || x.awemeId || x.item_id || x.itemId
      if (typeof id === 'string' && /^\d{15,22}$/.test(id)) {
        if (seen.has(id) || x.is_ads || x.isAd || x.raw_ad_data) return
        const video = x.video || {}, author = x.author || {}, stats = x.statistics || {}
        const description = x.desc || x.description
        const title = typeof description === 'string' ? description.slice(0, 600) : ''
        if (!title || !x.video) return
        seen.add(id)
        const row = { id, title, author: String(author.nickname || '').slice(0, 80),
          poster: String((video.cover?.url_list || video.cover?.urlList || video.origin_cover?.url_list || [])[0] || '').slice(0, 4096),
          likes: Number(stats.digg_count), comments: Number(stats.comment_count), width: Number(video.width), height: Number(video.height) }
        const size = JSON.stringify(row).length
        if (bytes + size <= 96 * 1024) { rows.push(row); bytes += size }
        return
      }
      if (Array.isArray(x)) for (const item of x.slice(0, 100)) visit(item, depth + 1)
      else for (const [name, item] of Object.entries(x)) if (!['author', 'user', 'extra', 'log_pb', 'headers', 'tccConfig', 'abFormatData', 'abTestData', 'backendAbTest', 'adminConfig'].includes(name)) visit(item, depth + 1)
    }
    visit(value, 0); return rows
  }
  function emit(rows, channel, page = key()) {
    if (!live || !rows.length || page !== key()) return
    cached = rows; cachedChannel = channel; cachedPage = page
    document.dispatchEvent(new CustomEvent('pb-douyin-data', { detail: JSON.stringify({ seq: ++seq, page: key(), channel, items: rows }) }))
  }
  async function sample(response, stamp, page, channel) {
    if (!live || stamp !== generation || page !== key() || readers.size >= 2 || !response.ok ||
        !response.headers.get('content-type')?.includes('json') || Number(response.headers.get('content-length') || 0) > 2 * 1024 * 1024) return
    let reader
    try {
      reader = response.clone().body.getReader(); readers.add(reader)
      const chunks = []; let bytes = 0
      while (live && stamp === generation && page === key()) {
        const chunk = await reader.read()
        if (chunk.done) break
        bytes += chunk.value.byteLength
        if (bytes > 2 * 1024 * 1024) return
        chunks.push(chunk.value)
      }
      if (!live || stamp !== generation || page !== key()) return
      const body = new Uint8Array(bytes); let at = 0
      for (const chunk of chunks) { body.set(chunk, at); at += chunk.length }
      emit(project(JSON.parse(new TextDecoder().decode(body))), channel, page)
    } catch (_) { /* The site's response is returned untouched, even on errors. */ }
    finally { if (reader) { readers.delete(reader); await reader.cancel().catch(() => {}) } }
  }
  const originalFetch = window.fetch
  function fetch(...args) {
    const promise = Reflect.apply(originalFetch, this, args)
    const channel = allowed(args[0])
    if (live && channel) {
      const stamp = generation, page = key()
      promise.then(response => sample(response, stamp, page, channel)).catch(() => {})
    }
    return promise
  }
  window.fetch = fetch
  restores.push(() => { if (window.fetch === fetch) window.fetch = originalFetch })
  const proto = XMLHttpRequest.prototype, open = proto.open, send = proto.send, requests = new WeakMap()
  function xhrOpen(...args) { const channel = allowed(args[1]); requests.set(this, channel ? { generation, page: key(), channel } : null); return Reflect.apply(open, this, args) }
  function xhrSend(...args) {
    const request = requests.get(this)
    if (live && request) this.addEventListener('loadend', () => {
      if (!live || request.generation !== generation || request.page !== key() || this.status !== 200) return
      try {
        if (this.responseType === 'json') emit(project(this.response), request.channel, request.page)
        else if ((!this.responseType || this.responseType === 'text') && this.responseText.length < 2 * 1024 * 1024) emit(project(JSON.parse(this.responseText)), request.channel, request.page)
      } catch (_) {}
    }, { once: true })
    return Reflect.apply(send, this, args)
  }
  proto.open = xhrOpen; proto.send = xhrSend
  restores.push(() => { if (proto.open === xhrOpen) proto.open = open; if (proto.send === xhrSend) proto.send = send })
  function invalidate() {
    generation++; cached = []; cachedPage = ''
    for (const reader of readers) reader.cancel().catch(() => {})
    readers.clear()
  }
  for (const method of ['pushState', 'replaceState']) {
    const original = history[method]
    function wrapped(...args) {
      const previous = key(), result = Reflect.apply(original, this, args)
      if (previous !== key()) { invalidate(); document.dispatchEvent(new CustomEvent('pb-douyin-location')) }
      return result
    }
    history[method] = wrapped; restores.push(() => { if (history[method] === wrapped) history[method] = original })
  }
  addEventListener('popstate', invalidate)
  restores.push(() => window.removeEventListener('popstate', invalidate))
  const snapshot = () => {
    if (cached.length && cachedPage === key()) { emit(cached, cachedChannel, cachedPage); return }
    // The server script belongs to this initial document, not a later SPA URL.
    if (key() !== documentPage) return
    const node = document.getElementById?.('RENDER_DATA'), raw = node?.textContent || ''
    if (!raw || raw.length > 2 * 1024 * 1024) return
    try {
      let data
      try { data = JSON.parse(raw) } catch (_) { data = JSON.parse(decodeURIComponent(raw)) }
      emit(project(data), location.pathname.startsWith('/search/') ? 'search' : location.pathname.startsWith('/video/') ? 'detail' : 'feed')
    } catch (_) {}
  }
  document.addEventListener('pb-douyin-snapshot', snapshot)
  function close() {
    if (!live) return
    live = false; generation++; cached = []
    for (const reader of readers) reader.cancel().catch(() => {})
    readers.clear(); document.removeEventListener('pb-douyin-snapshot', snapshot)
    for (const restore of restores.reverse()) restore()
  }
  document.addEventListener('pb-douyin-release', close, { once: true })
  addEventListener('pagehide', close, { once: true })
})()

// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(() => {
  'use strict'
  // Keep this MAIN-world bootstrap independent from the isolated-world core.
  // Chromium may deduplicate a repeated script URL across manifest entries.
  // Same locale prefixes as core.route (/zh-Hans, /zh-Hans/all, ...).
  const pathname = location.pathname.replace(/^\/(?:zh-Hans|zh-Hant|zh-CN|zh-TW|zh-HK|en|en-US|ja|ko)(?=\/|$)/, '') || '/'
  const video = /^\/video\/BV[0-9A-Za-z]{10}\/?$/.test(pathname)
  const main = ['www.bilibili.com', 'm.bilibili.com', 'search.bilibili.com'].includes(location.hostname)
  const managed = main && (pathname === '/' || video || /^\/(opus\/\d{1,20}|bangumi\/play\/(ss|ep)\d{1,15})\/?$/.test(pathname)) ||
    (location.hostname === 'search.bilibili.com' && /^\/(all|video|bangumi|pgc|live|upuser|article)\/?$/.test(pathname)) ||
    (location.hostname === 'm.bilibili.com' && /^\/(search|space\/\d{1,20})\/?$/.test(pathname)) ||
    (location.hostname === 'space.bilibili.com' && /^\/\d{1,20}(\/(upload\/video|video|lists|dynamic))?\/?$/.test(pathname)) ||
    (location.hostname === 'live.bilibili.com' && /^\/(h5\/)?\d{1,15}\/?$/.test(pathname)) ||
    (location.hostname === 'passport.bilibili.com' && /^\/(login|pc\/passport\/login|h5-app\/passport\/login)\/?$/.test(pathname)) ||
    (location.hostname === 'account.bilibili.com' && /^\/account\/(setting|face\/upload)\/?$/.test(pathname) && !/[?&]pb_bili_original=/.test(location.search))
  if (!managed) return
  try { if (sessionStorage.getItem('pb-bili-original') === '1') return } catch (_) {}
  const restorers = []
  function override(object, property, value) {
    const descriptor = Object.getOwnPropertyDescriptor(object, property)
    if (descriptor && !descriptor.configurable) return
    Object.defineProperty(object, property, { configurable: true, get: () => value })
    restorers.push(() => descriptor ? Object.defineProperty(object, property, descriptor) : delete object[property])
  }
  try {
    const version = /(?:Chrome|Chromium)\/([0-9]+(?:\.[0-9]+){0,3})/.exec(navigator.userAgent)
    if (!version) return
    const platform = /arm|aarch64/i.test(navigator.platform) ? 'Linux aarch64' : 'Linux x86_64'
    const ua = 'Mozilla/5.0 (X11; ' + platform + ') AppleWebKit/537.36 (KHTML, like Gecko) Chrome/' + version[1].split('.')[0] + '.0.0.0 Safari/537.36'
    const native = navigator.userAgentData
    override(Navigator.prototype, 'userAgent', ua)
    override(Navigator.prototype, 'appVersion', ua.replace(/^Mozilla\//, ''))
    override(Navigator.prototype, 'platform', platform)
    if (native) {
      const hints = { brands: native.brands.map(b => ({ brand: b.brand, version: b.version })), mobile: false, platform: 'Linux' }
      override(Navigator.prototype, 'userAgentData', Object.freeze({ ...hints,
        toJSON: () => ({ ...hints }), getHighEntropyValues: async keys => {
          const result = await native.getHighEntropyValues(keys)
          return { ...result, ...hints, ...(keys.includes('model') ? { model: '' } : {}) }
        } }))
    }
  } catch (_) { /* The isolated script checks the resulting identity before takeover. */ }
  function viewport() {
    if (!document.head) return
    let meta = document.querySelector('meta[name="viewport"]')
    if (!meta) { meta = document.createElement('meta'); meta.name = 'viewport'; document.head.append(meta) }
    meta.content = 'width=device-width, initial-scale=1'
  }
  viewport()
  const head = new MutationObserver(() => { if (document.head) { viewport(); head.disconnect() } })
  if (!document.head) head.observe(document.documentElement || document, { childList: true, subtree: true })
  // Only a fixed read-only identity operation crosses into the page world.
  // No cookies, raw state, privileged extension operations or fetch proxy.
  document.addEventListener('pb-bili-identity-request', () => {
    document.dispatchEvent(new CustomEvent('pb-bili-identity', { detail: JSON.stringify({
      desktop: !/Mobile|Android/.test(navigator.userAgent), mobile: navigator.userAgentData?.mobile ?? false,
    }) }))
  })
  // The enhanced search route owns its history entries. Do not let the hidden
  // original SPA replay an obsolete route over a browser Back/Forward action.
  const historyChange = event => {
    if (!document.documentElement.hasAttribute('data-pb-bili-active')) return
    event.stopImmediatePropagation()
    document.dispatchEvent(new CustomEvent('pb-bili-history'))
  }
  // Search is rendered by the extension. The hidden original router must not
  // replace its URL from an obsolete search model. Isolated-world calls use
  // their native History bindings, not these MAIN-world wrappers.
  if (location.hostname === 'search.bilibili.com') for (const method of ['pushState', 'replaceState']) {
    const descriptor = Object.getOwnPropertyDescriptor(history, method), original = history[method]
    Object.defineProperty(history, method, { configurable: true, writable: true, value: function (...args) {
      if (document.documentElement.hasAttribute('data-pb-bili-active')) return
      return Reflect.apply(original, this, args)
    } })
    restorers.push(() => descriptor ? Object.defineProperty(history, method, descriptor) : delete history[method])
  }
  // Uploader pages: pass on a read-only copy of the two list responses the
  // site itself requests (its own signed video listing and dynamics feed),
  // so the add-on renders exactly what the site received. Nothing else is
  // forwarded and nothing is requested on the extension's behalf.
  if (location.hostname === 'space.bilibili.com') {
    const watched = /^\/x\/(?:space\/wbi\/arc\/search|polymer\/web-dynamic\/v1\/feed\/space)$/
    const received = [], nativeFetch = window.fetch
    const deliver = detail => document.dispatchEvent(new CustomEvent('pb-bili-site-data', { detail }))
    const wrapped = function (input, init) {
      const pending = Reflect.apply(nativeFetch, this, arguments)
      try {
        const url = new URL(input instanceof Request ? input.url : String(input), location.href)
        if (url.hostname === 'api.bilibili.com' && watched.test(url.pathname)) pending.then(response => response.clone().json()).then(body => {
          if (body?.code !== 0 || !body.data) return
          const q = url.searchParams
          const detail = JSON.stringify({ path: url.pathname, mid: q.get('mid') || q.get('host_mid') || '', pn: q.get('pn') || '',
            order: q.get('order') || '', offset: q.get('offset') || '', data: body.data })
          received.push(detail); if (received.length > 6) received.shift()
          deliver(detail)
        }).catch(() => {})
      } catch (_) {}
      return pending
    }
    Object.defineProperty(window, 'fetch', { configurable: true, writable: true, value: wrapped })
    restorers.push(() => { if (window.fetch === wrapped) window.fetch = nativeFetch })
    document.addEventListener('pb-bili-site-data-request', () => received.forEach(deliver))
  }
  addEventListener('popstate', historyChange)
  document.addEventListener('pb-bili-restore-identity', () => {
    head.disconnect()
    removeEventListener('popstate', historyChange)
    for (const restore of restorers.reverse()) restore()
  }, { once: true })
})()

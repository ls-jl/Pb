// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
;(function (scope) {
  'use strict'
  const schemes = new Set(['snssdk1128:', 'snssdk2329:', 'douyin:', 'aweme:', 'douyinopensdk:', 'douyinsharesdk:'])
  const id = value => typeof value === 'string' && /^\d{15,22}$/.test(value)
  function classify(address, base = 'https://www.douyin.com/') {
    if (typeof address !== 'string' || !address.trim() || address.length > 8192) return null
    let u
    try { u = new URL(address, base) } catch (_) { return null }
    const intent = u.protocol === 'intent:' && u.hash.startsWith('#Intent;') ? new Map(u.hash.slice(8).split(';').map(part => {
      const at = part.indexOf('='); return at < 0 ? [part, ''] : [part.slice(0, at), part.slice(at + 1)]
    })) : null
    const deep = schemes.has(u.protocol) || intent && (schemes.has((intent.get('scheme') || '').toLowerCase() + ':') || intent.get('package') === 'com.ss.android.ugc.aweme')
    const download = ['http:', 'https:'].includes(u.protocol) && ['www.douyin.com', 'm.douyin.com'].includes(u.hostname) &&
      /^\/downloadpage(?:\/(?:app|pc))?\/?$/.test(u.pathname)
    if (!deep && !download) return null
    let video = /^\/(?:aweme\/)?(?:detail|video)\/(\d{15,22})\/?$/.exec(u.pathname)?.[1]
    if (!video) for (const key of ['aweme_id', 'item_id', 'group_id']) if (id(u.searchParams.get(key))) { video = u.searchParams.get(key); break }
    return { category: download ? 'download' : 'scheme', web: id(video) ? 'https://www.douyin.com/video/' + video : null }
  }
  const api = { classify }
  if (typeof module !== 'undefined' && module.exports) module.exports = api
  else Object.defineProperty(scope, 'PbDouyinLinks', { value: api, configurable: true })
})(globalThis)

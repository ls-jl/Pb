// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(() => {
  'use strict'
  const links = globalThis.PbDouyinLinks
  if (!links || !['www.douyin.com', 'm.douyin.com'].includes(location.hostname)) return
  let live = true, count = 0
  const blocked = result => {
    document.dispatchEvent(new CustomEvent('pb-douyin-app-blocked', { detail: JSON.stringify({ category: result.category, count: ++count }) }))
  }
  const fallback = result => {
    if (result.web && result.web !== location.href) location.assign(result.web)
  }
  const click = event => {
    if (!live) return
    const node = event.composedPath().find(n => n?.nodeType === 1 && n.matches('a[href], button, [role="button"]'))
    if (!node) return
    let result = links.classify(node.getAttribute('href') || '', location.href)
    if (!result && !node.matches('a[href]')) {
      const label = (node.getAttribute('aria-label') || node.textContent || '').replace(/\s+/g, '').toLowerCase()
      if (['打开抖音app', '打开抖音', '打开app', '下载抖音app', '下载抖音', '下载app', '去app观看'].includes(label) ||
          ['open-app', 'download-app'].includes(node.getAttribute('data-e2e'))) result = { category: 'app-button', web: null }
    }
    if (!result) return
    event.preventDefault(); event.stopImmediatePropagation(); blocked(result); fallback(result)
  }
  const original = window.open
  function open(...args) {
    const address = args[0]
    const result = links.classify(typeof address === 'string' ? address : '', location.href)
    if (live && result) { blocked(result); fallback(result); return null }
    return Reflect.apply(original, this, args)
  }
  const navigate = event => {
    if (!live) return
    const result = links.classify(event.destination?.url, location.href)
    if (!result || !event.cancelable) return
    event.preventDefault(); blocked(result); fallback(result)
  }
  window.open = open
  addEventListener('click', click, true); addEventListener('auxclick', click, true)
  window.navigation?.addEventListener('navigate', navigate)
  function close() {
    if (!live) return
    live = false; removeEventListener('click', click, true); removeEventListener('auxclick', click, true)
    window.navigation?.removeEventListener('navigate', navigate)
    if (window.open === open) window.open = original
  }
  document.addEventListener('pb-douyin-release', close, { once: true })
  addEventListener('pagehide', close, { once: true })
})()

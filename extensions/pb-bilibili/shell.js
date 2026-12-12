// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Floating touch navigation for Bilibili pages the add-on does not rebuild
// (bangumi, live, articles, dynamics, messages, favourites, ...). It only
// adds a movable button with 返回/主页/搜索/我; the page itself is untouched.
(() => {
  'use strict'
  const core = globalThis.PbBiliCore
  if (!core || window.top !== window || !core.shellPage(location.href) || document.getElementById('pb-bili-shell')) return
  const entries = [
    ['back', '返回', 'chevron-left', ''],
    ['home', '主页', 'house', 'https://www.bilibili.com/'],
    ['search', '搜索', 'search', 'https://search.bilibili.com/all?keyword='],
    ['me', '我', 'user-round', 'https://www.bilibili.com/?pb_bili_view=me'],
  ]
  const css = `
:host { all: initial; --bg: #fff; --fg: #18191c; --muted: #61666d; --line: #e3e5e7; --accent: #d4396f; --on-accent: #fff; --pink: #fb7299;
  font: 15px/1.4 system-ui, "Noto Sans CJK SC", "PingFang SC", sans-serif; }
@media (prefers-color-scheme: dark) { :host { --bg: #202327; --fg: #e8eaed; --muted: #a4a9b0; --line: #34383d; --accent: #ff8db3; --on-accent: #16181b; } }
.root { position: fixed; left: 6px; z-index: 2147483000; display: flex; align-items: flex-end; gap: 6px; touch-action: none; }
.toggle { width: 44px; height: 44px; border: 0; border-radius: 50%; background: var(--pink); color: #fff; display: grid; place-items: center;
  box-shadow: 0 2px 10px #0004; opacity: .85; padding: 0; cursor: pointer; }
.toggle[aria-expanded="true"] { opacity: 1; }
.menu { display: flex; flex-direction: column; min-width: 112px; padding: 4px; border-radius: 12px; background: var(--bg); color: var(--fg);
  box-shadow: 0 4px 18px #0005; border: 1px solid var(--line); }
.menu[hidden] { display: none; }
.item { display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 0 12px; border: 0; border-radius: 8px; background: none;
  color: inherit; font: inherit; text-decoration: none; text-align: left; cursor: pointer; }
.item:active { background: var(--line); }
svg { width: 20px; height: 20px; flex: 0 0 auto; }
button:focus-visible, a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
@media (max-height: 310px) { .menu { flex-direction: row; } .item { flex-direction: column; justify-content: center; gap: 2px; padding: 4px 10px; font-size: 12px; } }
`
  const parse = text => {
    const svg = new DOMParser().parseFromString(text, 'image/svg+xml').documentElement
    if (svg?.localName !== 'svg') return document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    svg.removeAttribute('width'); svg.removeAttribute('height'); svg.setAttribute('aria-hidden', 'true')
    return document.importNode(svg, true)
  }
  async function mount() {
    const stored = await chrome.storage.local.get(['enabled', 'shellY'])
    if (stored.enabled === false) return
    const svgs = await Promise.all(['menu', ...entries.map(e => e[2])].map(name => fetch(chrome.runtime.getURL('icons/' + name + '.svg')).then(r => r.text())))
    if (!document.body) await new Promise(resolve => document.addEventListener('DOMContentLoaded', resolve, { once: true }))
    if (document.getElementById('pb-bili-shell')) return
    const host = document.createElement('div'); host.id = 'pb-bili-shell'
    const shadow = host.attachShadow({ mode: 'open' })
    const sheet = new CSSStyleSheet(); sheet.replaceSync(css); shadow.adoptedStyleSheets = [sheet]
    const root = document.createElement('div'); root.className = 'root'
    const toggle = document.createElement('button')
    Object.assign(toggle, { type: 'button', className: 'toggle', title: 'Pb 导航' })
    toggle.setAttribute('aria-label', 'Pb 导航'); toggle.setAttribute('aria-expanded', 'false'); toggle.setAttribute('aria-controls', 'menu')
    toggle.append(parse(svgs[0]))
    const menu = document.createElement('nav'); menu.id = 'menu'; menu.className = 'menu'; menu.hidden = true; menu.setAttribute('aria-label', 'Pb 导航')
    entries.forEach(([key, label, , url], i) => {
      const item = document.createElement(url ? 'a' : 'button'); item.className = 'item'
      if (url) item.href = url
      else {
        item.type = 'button'
        item.addEventListener('click', () => { if (history.length > 1) history.back(); else location.href = entries[1][3] })
      }
      item.dataset.key = key; item.append(parse(svgs[i + 1]), document.createTextNode(label)); menu.append(item)
    })
    root.append(toggle, menu); shadow.append(root); document.body.append(host)
    const open = value => { menu.hidden = !value; toggle.setAttribute('aria-expanded', String(value)) }
    // Vertical position is movable (drag the button) and remembered.
    const place = ratio => { root.style.top = ''; root.style.bottom = ''; root.style.top = Math.round(Math.max(0, Math.min(1, ratio)) * Math.max(0, innerHeight - 44)) + 'px' }
    let ratio = Number.isFinite(stored.shellY) ? stored.shellY : 0.85
    place(ratio)
    addEventListener('resize', () => place(ratio))
    let drag = null
    toggle.addEventListener('pointerdown', event => {
      drag = { id: event.pointerId, y: event.clientY, top: root.offsetTop, moved: false }
      toggle.setPointerCapture(event.pointerId)
    })
    toggle.addEventListener('pointermove', event => {
      if (!drag || event.pointerId !== drag.id) return
      const dy = event.clientY - drag.y
      if (!drag.moved && Math.abs(dy) < 8) return
      drag.moved = true; open(false)
      ratio = Math.max(0, Math.min(1, (drag.top + dy) / Math.max(1, innerHeight - 44))); place(ratio)
    })
    const end = event => {
      if (!drag || event.pointerId !== drag.id) return
      const moved = drag.moved; drag = null
      if (moved) { chrome.storage.local.set({ shellY: ratio }).catch(() => {}); toggle.dataset.dragged = '1' }
    }
    toggle.addEventListener('pointerup', end); toggle.addEventListener('pointercancel', end)
    toggle.addEventListener('click', () => {
      if (toggle.dataset.dragged) { delete toggle.dataset.dragged; return }
      open(menu.hidden)
    })
    document.addEventListener('pointerdown', event => { if (!event.composedPath().includes(host)) open(false) }, true)
    shadow.addEventListener('keydown', event => { if (event.key === 'Escape') { open(false); toggle.focus() } })
    // Out of the way of fullscreen players.
    document.addEventListener('fullscreenchange', () => { host.style.display = document.fullscreenElement ? 'none' : '' })
    chrome.storage.onChanged.addListener(changes => { if (changes.enabled?.newValue === false) host.remove() })
  }
  mount().catch(() => {})
})()

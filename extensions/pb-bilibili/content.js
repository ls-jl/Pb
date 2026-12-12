// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(() => {
  'use strict'
  const core = globalThis.PbBiliCore
  const appDocument = chrome.runtime.getURL('app.html')
  const appMode = !!core?.appSource(location.href, appDocument)
  const siteAddress = () => appMode ? core.appSource(location.href, appDocument) : location.href
  const link = address => appMode ? core.lightURL(address, appDocument) : core.canonical(address) || address
  const initialRoute = core?.route(siteAddress())
  if (!initialRoute || document.getElementById('pb-bili-host') || appMode && window.top !== window) return
  if (appMode) {
    const canonical = core.lightURL(siteAddress(), appDocument)
    if (canonical !== location.href) history.replaceState({}, '', canonical)
  }
  const owner = Array.from(crypto.getRandomValues(new Uint8Array(8)), x => x.toString(16).padStart(2, '0')).join('')
  let request = 0, epoch = 1, disposed = false, host, shadow, main, app, player = null, touch = null
  let resize, watcher, frame = 0, pendingScan = 0, recovery, ownedOnce = false, sheet
  let appGeometry = '', playerGeometry = '', fullState = false, firstListing = null
  let settings = { enabled: true, recent: [] }, icons = new Map()
  // A native control the user (or the add-on on the user's behalf) just used.
  let nativeIntent = -Infinity, lastPlaying = -Infinity
  const handledDialogs = new WeakSet()
  const tagged = new Set()
  const disposers = []
  const timing = {}
  const loginDialogs = '.bili-mini-mask, .bili-mini-login, .bili-mini-login-wrapper, iframe[src^="https://passport.bilibili.com/"]'
  // .bili-dialog-m wraps the site's coin and favourite dialogs.
  // .geetest_panel / .geetest_box_wrap: the captcha the site shows before a
  // login or SMS code (geetest v3 / v4).
  const nativeDialogs = loginDialogs + ', .bili-dialog-m, .geetest_panel, .geetest_box_wrap, [role="dialog"][aria-modal="true"]'
  const iconNames = ['house', 'search', 'user-round', 'settings', 'play', 'pause', 'maximize', 'minimize', 'ellipsis', 'refresh-cw',
    'x', 'thumbs-up', 'history', 'circle-alert', 'circle-play', 'message-square', 'chevron-down', 'external-link', 'trash-2',
    'volume-2', 'volume-x', 'coins', 'star', 'share-2', 'chevron-left']
  const current = () => !disposed
  // Startup milestones for host tests and device acceptance (milliseconds
  // since this document's navigation started).
  function stamp(name) {
    if (timing[name] != null) return
    timing[name] = Math.round(performance.now())
    try { performance.mark('pb-bili-' + name) } catch (_) {}
    document.documentElement.dataset.pbBiliTiming = JSON.stringify(timing)
  }
  const h = (tag, attributes = {}, children = []) => {
    const element = document.createElement(tag)
    for (const [key, value] of Object.entries(attributes)) {
      if (key === 'text') element.textContent = value
      else if (key.startsWith('on')) element.addEventListener(key.slice(2), value)
      else if (value !== false && value != null) element.setAttribute(key, value === true ? '' : String(value))
    }
    for (const child of [].concat(children)) if (child != null) element.append(typeof child === 'string' ? document.createTextNode(child) : child)
    return element
  }
  // Icons are inline SVG clones so they follow currentColor (pink when active).
  function icon(name, extra = '') {
    const source = icons.get(name)
    const node = source ? document.importNode(source, true) : document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    node.setAttribute('class', 'icon' + (extra ? ' ' + extra : '')); node.setAttribute('aria-hidden', 'true')
    node.dataset.icon = name
    return node
  }
  function setIcon(button, name) {
    const old = button.querySelector('.icon')
    if (old?.dataset.icon !== name) old ? old.replaceWith(icon(name)) : button.prepend(icon(name))
  }
  const button = (label, action, attributes = {}) => h('button', { type: 'button', text: label, onclick: action, ...attributes })
  const iconButton = (name, label, action, attributes = {}) => {
    const node = h('button', { type: 'button', class: 'icon-button', 'aria-label': label, title: label, onclick: action, ...attributes })
    node.append(icon(name)); return node
  }
  const message = (value, error = false) => h('p', { class: 'status' + (error ? ' error' : ''), role: error ? 'alert' : 'status', text: value })
  function stateView(name, text, actions = [], error = false) {
    const view = h('div', { class: 'state' + (error ? ' error' : ''), role: error ? 'alert' : 'status' }, [icon(name, 'state-icon'), h('p', { text })])
    if (actions.length) view.append(h('div', { class: 'state-actions' }, actions))
    return view
  }
  const skeletonCards = count => Array.from({ length: count }, () => h('div', { class: 'card skeleton', 'aria-hidden': 'true' },
    [h('div', { class: 'cover' }), h('div', { class: 'line' }), h('div', { class: 'line short' })]))
  async function send(op, fields = {}) {
    const result = await chrome.runtime.sendMessage({ op, owner, id: String(++request), ...fields })
    if (!result?.ok) throw new Error(result?.error || '扩展连接不可用，请刷新页面')
    return result.data
  }
  function abort() { chrome.runtime.sendMessage({ op: 'cancel', owner, id: String(request) }).catch(() => {}) }
  async function readSettings() {
    const stored = await chrome.storage.local.get(['enabled', 'recent'])
    return { enabled: stored.enabled !== false,
      recent: Array.isArray(stored.recent) ? stored.recent.filter(v => typeof v === 'string' && v.trim()).map(v => v.slice(0, 100)).slice(0, 8) : [] }
  }
  async function loadAssets() {
    const fetchText = file => fetch(chrome.runtime.getURL(file)).then(r => r.text())
    const parser = new DOMParser()
    const [css, ...svgs] = await Promise.all([fetchText('ui.css'), ...iconNames.map(name => fetchText('icons/' + name + '.svg'))])
    const parsed = new Map()
    svgs.forEach((text, i) => {
      const svg = parser.parseFromString(text, 'image/svg+xml').documentElement
      if (svg?.localName !== 'svg') return
      svg.removeAttribute('width'); svg.removeAttribute('height'); parsed.set(iconNames[i], svg)
    })
    return { css, icons: parsed }
  }
  async function original() {
    const address = core.canonical(siteAddress())
    try { await send('setEnabled', { enabled: false }) }
    catch (error) { notify(error.message); return }
    try { sessionStorage.setItem('pb-bili-original', '1') } catch (_) {}
    cleanup()
    if (appMode) location.replace(address)
    else location.reload()
  }
  function notify(value, retry) {
    recovery?.remove()
    recovery = h('aside', { id: 'pb-bili-recovery', role: 'alert' }, [h('p', { text: value }), h('div', {}, [
      ...(retry ? [button('重试', () => { recovery.remove(); retry() }, { class: 'primary' })] : []), button('返回原版', original)])])
    ;(document.body || document.documentElement).append(recovery)
  }
  // Informational messages: a short toast inside the add-on that disappears
  // on its own and never blocks touches. notify() stays for failures that
  // need a way back to the original page.
  let toastTimer = 0
  function toast(value, hold = 2000) {
    if (!shadow) return
    let node = shadow.querySelector('.toast')
    if (!node) { node = h('div', { class: 'toast', role: 'status', 'aria-live': 'polite' }); shadow.append(node) }
    node.textContent = value; node.hidden = false
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { node.hidden = true }, hold)
  }
  function mark(element, attribute) { element.setAttribute(attribute, ''); tagged.add(element) }
  function hideOriginal() {
    if (!document.body || !host) return
    for (const node of tagged) if (!node.isConnected) tagged.delete(node)
    const playerPath = new Set(), dialogPath = new Set()
    if (player?.isConnected) for (let node = player; node && node !== document.body; node = node.parentElement) playerPath.add(node)
    // Only an open dialog keeps its ancestors visible: the site keeps dormant
    // (display:none) coin and favourite dialogs inside its page columns, and
    // keeping those columns would show the original page over the add-on.
    for (const dialog of document.querySelectorAll(nativeDialogs)) {
      if (host.contains(dialog) || getComputedStyle(dialog).display === 'none') continue
      for (let node = dialog; node && node !== document.body; node = node.parentElement) dialogPath.add(node)
    }
    const walk = (parent, depth) => {
      for (const child of parent.children) {
        if (child === host || child === recovery || child.id === 'pb-bili-recovery') continue
        const onPlayer = playerPath.has(child)
        if (!onPlayer && !dialogPath.has(child)) { mark(child, 'data-pb-bili-hidden'); continue }
        child.removeAttribute('data-pb-bili-hidden')
        if (child === player || child.matches(nativeDialogs) || depth >= 30) continue
        if (onPlayer) mark(child, 'data-pb-bili-ancestor')
        walk(child, depth + 1)
      }
    }
    walk(document.body, 0)
  }
  function viewport() {
    if (!app) return
    // Native window width is unzoomed DIP; innerWidth includes page zoom.
    // Compensate only desktop shrink, never undo a user's magnifying zoom.
    // Right after a cold start the embedder may not have sized the window yet
    // (outerWidth 0); screen.width can then be the unrotated panel width. Use
    // no compensation until a real window width is known.
    const native = Number(window.outerWidth)
    const factor = native >= 200 && native <= 5000 ? Math.min(4, Math.max(1, innerWidth / native)) : 1
    const height = (visualViewport?.height || innerHeight) / factor
    const geometry = factor + ':' + height
    if (appGeometry !== geometry) {
      appGeometry = geometry; app.style.zoom = factor
      app.style.height = height + 'px'; app.style.setProperty('--view-height', height + 'px')
    }
    if (player && document.fullscreenElement == null) {
      const slot = shadow.querySelector('.player-slot')
      if (slot) {
        const box = slot.getBoundingClientRect(), style = document.documentElement.style
        const geometry = [box.x, box.y, box.width, box.height].join(':')
        if (playerGeometry !== geometry) {
          playerGeometry = geometry
          for (const [key, value] of Object.entries({ x: box.x, y: box.y, w: box.width, h: box.height }))
            style.setProperty('--pb-player-' + key, value + 'px')
        }
      }
    }
  }
  function scheduleViewport() { if (!frame && current()) frame = requestAnimationFrame(() => { frame = 0; viewport() }) }
  function fullscreenChanged() {
    const full = !!document.fullscreenElement
    if (fullState !== full) {
      fullState = full; document.documentElement.toggleAttribute('data-pb-bili-fullscreen', full)
      playerGeometry = ''; scheduleViewport()
    }
    touch?.mode(full && document.fullscreenElement.contains(touch.element) ? 'full' : 'inline')
  }
  // Site dialogs: close the site's own unsolicited login prompts, lift any
  // other dialog (or one following the user's action) above the add-on.
  function visible(node) {
    const box = node.getBoundingClientRect(), style = getComputedStyle(node)
    return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none'
  }
  function resumePlayback(video) {
    if (!current() || document.hidden || !video.paused || video !== player?.querySelector('video')) return
    const native = player.querySelector('.bpx-player-ctrl-play')
    if (native) native.click(); else video.play().catch(() => {})
  }
  function handleDialogs() {
    for (const node of document.querySelectorAll('[data-pb-bili-dialog]'))
      if (!visible(node)) { node.removeAttribute('data-pb-bili-dialog'); handledDialogs.delete(node) }
    for (const node of document.querySelectorAll(nativeDialogs)) {
      if (host?.contains(node) || node.parentElement?.closest(nativeDialogs)) continue
      if (!visible(node)) { handledDialogs.delete(node); continue }
      if (handledDialogs.has(node)) continue
      handledDialogs.add(node)
      const kind = node.matches(loginDialogs) ? 'login' : 'modal'
      const close = kind === 'login' && node.querySelector('.bili-mini-close-icon, .bili-mini-close, [class*="close-icon"], [class*="close-btn"], [aria-label="关闭"]')
      const action = core.dialogAction({ kind, userInitiated: performance.now() - nativeIntent < 3000, closable: !!close })
      if (action === 'close') {
        const video = player?.querySelector('video')
        const resume = video && (!video.paused || performance.now() - lastPlaying < 1500)
        close.click()
        if (resume) setTimeout(() => resumePlayback(video), 300)
        continue
      }
      mark(node, 'data-pb-bili-dialog')
      if (getComputedStyle(node).position === 'static') node.style.setProperty('position', 'relative', 'important')
    }
    fitDialogs()
  }
  // Desktop-sized dialogs (login, captcha) are scaled down to fit a short
  // strip so every part, including the close button, stays on screen.
  function fitDialogs() {
    for (const node of document.querySelectorAll('[data-pb-bili-dialog]')) {
      const content = node.matches('.geetest_panel') ? node.querySelector('.geetest_panel_box') : node.matches('.geetest_box_wrap') ? node.querySelector('.geetest_box')
        : node.matches('.bili-mini-mask') ? node.querySelector('.bili-mini-content-wp') : null
      if (!content) continue
      const zoom = Number(content.style.zoom) || 1, box = content.getBoundingClientRect()
      if (!box.width || !box.height) continue
      const fit = Math.max(.45, Math.min(1, (innerHeight - 12) / (box.height / zoom), (innerWidth - 12) / (box.width / zoom)))
      if (Math.abs(fit - zoom) < .02) continue
      if (fit >= .99) content.style.removeProperty('zoom'); else content.style.setProperty('zoom', fit.toFixed(3))
      tagged.add(content); content.setAttribute('data-pb-bili-fit', '')
    }
  }
  function activate() {
    // Site pages may mount before <body> is parsed; the watcher needs it.
    if (!appMode && !document.body) {
      const later = () => { if (current()) activate() }
      document.addEventListener('DOMContentLoaded', later, { once: true })
      disposers.push(() => document.removeEventListener('DOMContentLoaded', later))
      return
    }
    recovery?.remove(); recovery = null
    host.style.visibility = ''
    ownedOnce = true
    document.documentElement.setAttribute('data-pb-bili-active', '')
    hideOriginal(); scheduleViewport()
    if (appMode || watcher) return
    watcher = new MutationObserver(records => {
      if (!current() || pendingScan || records.every(r => player?.contains(r.target))) return
      pendingScan = setTimeout(() => {
        pendingScan = 0
        if (!current()) return
        if (player && !player.isConnected) { cleanup(); notify('官方播放器已更换，请刷新页面后重试'); return }
        // Unhide an opened dialog's path first so it can be measured.
        hideOriginal(); handleDialogs()
      }, 150)
    })
    watcher.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style'] })
    handleDialogs()
  }
  function shell(kind) {
    if (!host) {
      host = h('div', { id: 'pb-bili-host' }); host.style.visibility = 'hidden'; shadow = host.attachShadow({ mode: 'open' })
      // The original player sees retargeted Shadow DOM events as a DIV and
      // otherwise treats slider arrows/Space as its global video shortcuts.
      for (const event of ['keydown', 'keyup', 'keypress']) shadow.addEventListener(event, e => e.stopPropagation())
      ;(document.body || document.documentElement).append(host)
    }
    shadow.replaceChildren()
    const nav = h('nav', { class: 'nav', 'aria-label': '主导航' })
    const entry = (key, label, image, url) => h('a', { class: 'nav-link', href: link(url), 'aria-current': kind === key ? 'page' : null },
      [h('span', { class: 'nav-pill' }, [icon(image)]), h('span', { class: 'nav-label', text: label })])
    nav.append(entry('home', '主页', 'house', 'https://www.bilibili.com/'),
      entry('search', '搜索', 'search', 'https://search.bilibili.com/all?keyword='),
      entry('me', '我', 'user-round', 'https://www.bilibili.com/?pb_bili_view=me'), h('div', { class: 'nav-spacer' }),
      entry('settings', '设置', 'settings', 'https://www.bilibili.com/?pb_bili_view=settings'))
    main = h('main', { class: 'main' }); app = h('div', { id: 'app' }, [nav, main]); shadow.append(app)
    appGeometry = ''
    resize?.disconnect(); resize = new ResizeObserver(scheduleViewport); resize.observe(app)
    return main
  }
  function renderCard(data) {
    const cover = h('div', { class: 'cover' })
    if (data.picture) cover.append(h('img', { src: data.picture, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
    const shade = h('div', { class: 'cover-meta' })
    shade.append(h('span', { class: 'views' }, data.views ? [icon('circle-play'), data.views] : []), h('span', { text: data.duration || '' }))
    if (data.views || data.duration) cover.append(shade)
    return h('a', { class: 'card', href: link(data.url), title: data.title }, [cover,
      h('p', { class: 'card-title', text: data.title }), h('p', { class: 'card-meta', text: data.owner || '' })])
  }
  // Compact row for the narrow side column: cover left, text right.
  function renderRelated(data) {
    const cover = h('div', { class: 'related-cover' })
    if (data.picture) cover.append(h('img', { src: data.picture, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
    if (data.duration) cover.append(h('span', { class: 'related-duration', text: data.duration }))
    return h('a', { class: 'related-item', href: link(data.url), title: data.title }, [cover, h('div', { class: 'related-main' }, [
      h('p', { class: 'related-title', text: data.title }), h('p', { class: 'quiet', text: data.owner || '' }),
      data.views ? h('p', { class: 'quiet related-views' }, [icon('circle-play'), data.views]) : null])])
  }
  // Search results of other types: uploaders open the add-on space page;
  // bangumi, live and article pages open the site with the touch shell.
  function renderItem(data) {
    if (!data.type || data.type === 'video') return renderCard(data)
    const cover = h('div', { class: 'cover' })
    if (data.picture) cover.append(h('img', { src: data.picture, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
    const meta = [data.owner, data.views ? (data.type === 'upuser' ? data.views + ' 粉丝' : data.type === 'live' ? data.views + ' 人看过' : data.views + ' 阅读') : ''].filter(Boolean).join(' · ')
    if (data.badge && data.type !== 'upuser') cover.append(h('div', { class: 'cover-meta' }, [h('span', {}), h('span', { text: data.badge })]))
    return h('a', { class: 'card card-' + data.type, href: data.url, title: data.title }, [cover,
      h('div', { class: 'card-body' }, [h('p', { class: 'card-title', text: data.title }), h('p', { class: 'card-meta', text: meta }),
        data.type === 'upuser' && data.badge ? h('p', { class: 'card-meta', text: data.badge }) : null])])
  }
  function spaceLink(mid) { return /^\d{1,20}$/.test(String(mid ?? '')) && Number(mid) > 0 ? link('https://space.bilibili.com/' + mid) : '' }
  function originalCards() {
    if (appMode) return []
    const result = [], seen = new Set()
    for (const a of document.querySelectorAll('a[href*="/video/BV"]')) {
      const r = core.route(new URL(a.href, location.href).href)
      if (!r || seen.has(r.bvid)) continue
      const parent = a.closest('.bili-video-card, .video-item, .video-list-item') || a.parentElement
      const title = a.getAttribute('title') || parent?.querySelector('h3')?.textContent || a.textContent
      if (!title?.trim()) continue
      seen.add(r.bvid)
      result.push({ bvid: r.bvid, title: core.text(title), picture: core.thumbnail(parent?.querySelector('img')?.src),
        owner: core.text(parent?.querySelector('.bili-video-card__info--author, .up-name')?.textContent || '', 80),
        duration: '', views: '', url: core.canonical(a.href) })
      if (result.length === 24) break
    }
    return result
  }
  async function remember(keyword) {
    settings.recent = [keyword, ...settings.recent.filter(value => value !== keyword)].slice(0, 8)
    await chrome.storage.local.set({ recent: settings.recent }).catch(() => {})
  }
  async function listing(r) {
    const parent = main, scroll = h('div', { class: 'scroll page' }), grid = h('div', { class: 'grid' })
    parent.replaceChildren(scroll)
    const status = h('div', { class: 'status', role: 'status' }), more = button('加载更多', () => load(false), { class: 'more' })
    let page = 1, loading = false, serial = 0, seen = new Set(), keyword = r.keyword || '', order = r.order || 'totalrank', type = r.type || 'video'
    const token = epoch
    let recentView = null
    function showRecent() {
      recentView?.remove(); recentView = null
      if (r.kind !== 'search' || keyword || !settings.recent.length) return
      const chips = h('div', { class: 'chips' })
      for (const value of settings.recent) chips.append(button(value, () => { input.value = value; form.requestSubmit() }, { class: 'chip' }))
      recentView = h('section', { class: 'recent', 'aria-label': '最近搜索' }, [h('header', { class: 'section-head' }, [
        h('h2', {}, [icon('history'), '最近搜索']),
        iconButton('trash-2', '清除最近搜索', async () => { settings.recent = []; await chrome.storage.local.set({ recent: [] }).catch(() => {}); showRecent() })]), chips])
      grid.before(recentView)
    }
    let input, form
    if (r.kind === 'search') {
      input = h('input', { type: 'search', value: keyword, placeholder: '搜索', 'aria-label': '搜索', maxlength: '100', enterkeyhint: 'search' })
      const clear = iconButton('x', '清除输入', () => { input.value = ''; clear.hidden = true; input.focus() }, { class: 'icon-button clear', hidden: !keyword })
      input.addEventListener('input', () => { clear.hidden = !input.value })
      form = h('form', { class: 'search-form', onsubmit: event => {
        event.preventDefault(); const value = input.value.trim()
        if (!value) { input.focus(); return }
        keyword = value; r.keyword = value; remember(value); showRecent()
        const url = new URL(siteAddress()); url.searchParams.set('keyword', keyword); url.searchParams.set('order', order)
        history.pushState({}, '', appMode ? link(url.href) : url.href); document.title = keyword + ' - Pb Bilibili'; input.blur(); load(true)
      } }, [h('label', { class: 'search-field' }, [icon('search'), input, clear]), h('button', { type: 'submit', class: 'primary', text: '搜索' })])
      const types = h('div', { class: 'chips types', role: 'group', 'aria-label': '搜索类型' })
      const filters = h('div', { class: 'chips filters', role: 'group', 'aria-label': '排序' })
      for (const [key, label] of [['video', '视频'], ['bangumi', '番剧'], ['pgc', '影视'], ['live', '直播'], ['upuser', '用户'], ['article', '专栏']]) {
        const item = button(label, () => {
          if (type === key) return
          type = key; r.type = key; filters.hidden = type !== 'video'
          for (const child of types.children) child.setAttribute('aria-pressed', String(child === item))
          const url = new URL(siteAddress()); url.pathname = '/' + (type === 'video' ? 'all' : type)
          history.replaceState({}, '', appMode ? link(url.href) : url.href); load(true)
        }, { class: 'chip', 'aria-pressed': String(key === type) })
        types.append(item)
      }
      filters.hidden = type !== 'video'
      for (const [key, label] of [['totalrank', '综合'], ['click', '播放量'], ['pubdate', '最新']]) {
        const item = button(label, () => {
          order = key
          for (const child of filters.children) child.setAttribute('aria-pressed', String(child === item))
          const url = new URL(siteAddress()); url.searchParams.set('order', order)
          history.replaceState({}, '', appMode ? link(url.href) : url.href); load(true)
        }, { class: 'chip', 'aria-pressed': String(key === order) })
        filters.append(item)
      }
      // Type and sort chips share one scrolling row to save height.
      scroll.append(form, h('div', { class: 'search-chips' }, [types, filters]))
    } else scroll.append(h('header', { class: 'topline' }, [h('h1', { text: '推荐' }), iconButton('refresh-cw', '换一批', () => load(true))]))
    scroll.append(grid, status, more)
    showRecent()
    activate()
    const nextBatch = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting) && grid.querySelector('.card[href]') && !more.hidden && more.textContent !== '重试') load(false)
    }, { root: scroll, rootMargin: '160px' })
    nextBatch.observe(more); disposers.push(() => nextBatch.disconnect())
    let serverListing = false
    async function load(reset) {
      if ((loading && !reset) || !current() || token !== epoch) return
      const call = ++serial
      if (loading && reset) abort()
      if (r.kind === 'search' && !keyword) {
        grid.replaceChildren(); status.replaceChildren(stateView('search', '输入关键词开始搜索')); more.hidden = true; return
      }
      loading = true; more.disabled = true; status.className = 'status'; status.replaceChildren()
      if (reset) { page = 1; serverListing = false; seen = new Set(); grid.replaceChildren(); scroll.scrollTop = 0 }
      if (!seen.size) { grid.replaceChildren(...skeletonCards(6)); more.hidden = true }
      try {
        let data, rows, apiError, dataSource = 'api'
        if (!serverListing) {
          try {
            if (page === 1 && firstListing?.key === JSON.stringify([r.kind, keyword, order, type])) {
              const pending = firstListing; firstListing = null
              const result = await pending.promise
              if (result.error) throw result.error
              data = result.data
            } else data = await send(r.kind, { page, keyword, order, type })
            // Search results arrive normalized from the worker.
            rows = r.kind === 'home' ? core.cards(data.item) : data.result || []
          } catch (error) { apiError = error }
        }
        if (!current() || token !== epoch || call !== serial) return
        // The server-markup fallback only knows the video listing.
        if (appMode && (r.kind === 'home' || type === 'video') && (serverListing || page === 1 && apiError)) {
          try {
            const markup = await send('listingMarkup', { kind: r.kind, page, keyword, order })
            if (!current() || token !== epoch || call !== serial) return
            const listing = core.markupListing(markup.html, markup.source)
            rows = listing.cards
            dataSource = 'server-html'
            if (r.kind === 'search') {
              const parser = await import(chrome.runtime.getURL('state.mjs'))
              if (!current() || token !== epoch || call !== serial) return
              const result = parser.searchRows(listing.state, page)
              if (result === null) throw new Error('B 站列表暂不可用，请重试或返回原版完成验证')
              rows = core.cards(result); serverListing = true; dataSource = 'server-state'; apiError = null
            }
          } catch (error) { apiError ||= error }
        }
        if (apiError && !rows?.length) throw apiError
        rows ||= []
        if (!current() || token !== epoch || call !== serial) return
        for (const node of grid.querySelectorAll('.skeleton')) node.remove()
        grid.dataset.source = dataSource
        let added = 0
        for (const row of rows) { const key = row.key || row.bvid; if (!seen.has(key)) { seen.add(key); grid.append(renderItem(row)); added++ } }
        if (added) stamp('data')
        if (grid.children.length > 72) {
          const top = scroll.getBoundingClientRect().top
          const anchor = [...grid.children].find(node => node.getBoundingClientRect().bottom > top)
          const previous = anchor?.getBoundingClientRect().top
          const old = [...grid.children].slice(0, 24)
          if (anchor && !old.includes(anchor) && !old.some(node => node.contains(shadow.activeElement))) {
            old.forEach(node => node.remove())
            scroll.scrollTop += anchor.getBoundingClientRect().top - previous
          }
        }
        if (!added && !seen.size) status.replaceChildren(stateView('search', '没有找到相关内容'))
        else status.textContent = added ? '' : '没有更多了'
        more.hidden = !added; more.textContent = '加载更多'; page++
      } catch (error) {
        if (!current() || token !== epoch || call !== serial) return
        for (const node of grid.querySelectorAll('.skeleton')) node.remove()
        if (!seen.size) for (const row of originalCards()) { seen.add(row.bvid); grid.append(renderCard(row)) }
        status.className = 'status error'; more.textContent = '重试'; more.hidden = false
        if (seen.size) status.textContent = error.message
        else { more.hidden = true; status.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => load(true), { class: 'primary' }), button('返回原版', original)], true)) }
      } finally { if (call === serial) { loading = false; more.disabled = false } }
    }
    await load(false)
  }
  function waitPlayer() {
    const find = () => document.querySelector('#bilibili-player:has(.bpx-player-container), #bilibili-player:has(video), .bpx-player-container')
    const found = find(); if (found) return Promise.resolve(found)
    return new Promise((resolve, reject) => {
      const observer = new MutationObserver(() => { const root = find(); if (root) { clearTimeout(timer); observer.disconnect(); resolve(root) } })
      const timer = setTimeout(() => { observer.disconnect(); reject(new Error('官方播放器未能就绪，可返回原版完成登录或验证')) }, 15000)
      observer.observe(document.documentElement, { childList: true, subtree: true })
      disposers.push(() => { clearTimeout(timer); observer.disconnect() })
    })
  }
  function avatar(url, size = '') {
    const source = core.picture(url)
    const node = h('span', { class: 'avatar' + (size ? ' ' + size : '') })
    if (source) node.append(h('img', { src: source + (source.includes('@') ? '' : '@96w_96h_1c.webp'), alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }))
    return node
  }
  function renderComment(row, aid, replies = false) {
    const memberLink = spaceLink(row.member?.mid)
    const face = avatar(row.member?.avatar, replies ? 'small' : '')
    const name = h('span', { text: core.text(row.member?.uname || '用户', 80) })
    const article = h('article', { class: 'comment' + (replies ? ' reply' : '') }, [memberLink ? h('a', { href: memberLink, 'aria-label': name.textContent + ' 的主页' }, [face]) : face,
      h('div', { class: 'comment-main' }, [
        h('p', { class: 'comment-name' }, [memberLink ? h('a', { href: memberLink, class: 'member' }, [name]) : name, h('span', { class: 'quiet', text: core.ago(row.ctime) })]),
        h('p', { class: 'comment-body', text: core.text(row.content?.message, 5000) })])])
    const body = article.lastChild
    const actions = h('div', { class: 'comment-actions' }, [h('span', { class: 'like' }, [icon('thumbs-up'), core.count(row.like) || '0'])])
    if (!replies && Number(row.rcount) > 0) {
      const region = h('div', { class: 'replies' }); let loaded = false
      const load = button(core.count(row.rcount) + ' 条回复', async () => {
        if (loaded) { region.hidden = !region.hidden; load.textContent = region.hidden ? core.count(row.rcount) + ' 条回复' : '收起回复'; return }
        load.disabled = true
        try {
          const token = epoch, data = await send('replies', { aid, root: String(row.rpid_str || row.rpid), page: 1 })
          if (!current() || epoch !== token) return
          for (const reply of data.replies || []) region.append(renderComment(reply, aid, true))
          loaded = true; load.textContent = '收起回复'
          if ((data.page?.count || 0) > 10) region.append(h('p', { class: 'quiet', text: '仅显示前 10 条回复' }))
        } catch (error) { region.replaceChildren(message(error.message, true)) }
        finally { load.disabled = false }
      }, { class: 'text-button' })
      actions.append(load); body.append(actions, region)
    } else body.append(actions)
    return article
  }
  // One touch control set for the official player, inline and fullscreen.
  // The site's desktop control bar is hidden; its play and quality nodes are
  // still driven so the site's own player state stays authoritative.
  // options.live: a live stream (no seeking, speed, quality or long-press boost).
  function touchPlayer(options = {}) {
    const liveStream = !!options.live
    const stage = () => player.querySelector('.bpx-player-container') || player
    const overlay = h('div', { id: 'pb-bili-touch' })
    const root = overlay.attachShadow({ mode: 'open' }); root.adoptedStyleSheets = [sheet]
    let video = null, qualityTimer = 0, qualityKey = '', qualityNodes = [], hideTimer = 0, feedbackTimer = 0
    let contact = null, previousTap = null, longTimer = 0, boosted = null, scrub = null, sheetOpen = false, playIntent = 0
    const taps = core.controlTaps(), range = core.seekGesture()
    const valid = () => current() && !document.hidden && player?.isConnected && video?.isConnected && player.contains(video)
    const surface = h('button', { type: 'button', class: 'tp-surface', 'aria-label': '显示或隐藏播放控件' })
    const feedback = h('span', { class: 'tp-feedback', role: 'status' })
    const togglePlay = () => {
      if (!valid()) return
      // Drive the media element directly: the site's player follows media
      // events, while clicking its (hidden) button raced with a fallback and
      // could toggle twice. A play the site undoes right away (MSE source
      // replacement) is re-issued once by the pause listener below.
      if (video.paused) {
        playIntent = performance.now()
        const target = video
        target.play().catch(error => { if (valid() && video === target && error.name !== 'AbortError') say('无法播放：' + error.message, 2500) })
      } else { playIntent = 0; video.pause() }
      show()
    }
    const big = iconButton('play', '播放', togglePlay, { class: 'icon-button tp-big', 'aria-hidden': 'true', tabindex: '-1' })
    const play = iconButton('play', '播放', togglePlay)
    const seek = h('input', { class: 'tp-seek', type: 'range', min: '0', max: '0', step: '.1', value: '0', 'aria-label': '播放进度' })
    const time = h('span', { class: 'tp-time', text: '0:00 / 0:00' })
    const full = iconButton('maximize', '全屏', toggleFullscreen)
    const more = iconButton('ellipsis', '播放选项', () => setSheet(!sheetOpen), { class: 'icon-button tp-more' })
    const speeds = h('div', { class: 'chips', role: 'group', 'aria-label': '播放速度' })
    for (const value of [0.5, 0.75, 1, 1.25, 1.5, 2]) speeds.append(button(value + '×', () => { if (valid()) video.playbackRate = value; sync() },
      { class: 'chip', 'data-rate': value, 'aria-pressed': String(value === 1) }))
    const qualities = h('div', { class: 'chips', role: 'group', 'aria-label': '清晰度' })
    const mute = button('静音', () => { if (valid()) { video.muted = !video.muted; sync() } }, { class: 'chip', 'aria-pressed': 'false' })
    const danmaku = button('弹幕', () => {
      const input = player.querySelector('.bui-danmaku-switch-input, .bpx-player-dm-switch input')
      if (input) { nativeIntent = performance.now(); input.click(); syncDanmaku() }
    }, { class: 'chip', 'aria-pressed': 'true' })
    const panel = h('div', { class: 'tp-sheet', role: 'dialog', 'aria-label': '播放选项', hidden: true }, [
      h('div', { class: 'tp-sheet-head' }, [h('h2', { text: '播放选项' }), iconButton('x', '关闭播放选项', () => setSheet(false))]),
      ...(liveStream ? [] : [h('p', { class: 'tp-label', text: '倍速' }), speeds, h('p', { class: 'tp-label', text: '清晰度' }), qualities]),
      h('p', { class: 'tp-label', text: liveStream ? '声音' : '声音与弹幕' }), h('div', { class: 'chips', role: 'group', 'aria-label': '声音与弹幕' }, liveStream ? [mute] : [mute, danmaku])])
    const bar = h('div', { class: 'tp-bar' }, liveStream ? [play, h('span', { class: 'tp-live', text: '直播' }), h('span', { class: 'tp-spacer' }), full] : [play, seek, time, full])
    const layer = h('div', { class: 'tp', 'data-mode': 'inline' }, [surface, feedback, big, more, bar, panel])
    root.append(layer)
    function say(text, hold = 900) {
      feedback.textContent = text; clearTimeout(feedbackTimer)
      if (text && hold) feedbackTimer = setTimeout(() => { feedback.textContent = '' }, hold)
    }
    function show() { overlay.removeAttribute('data-hidden'); arm() }
    function arm() {
      clearTimeout(hideTimer)
      if (document.hidden) return
      hideTimer = setTimeout(() => {
        if (valid() && !video.paused && !range.dragging && !scrub && !sheetOpen && !root.activeElement?.matches(':focus-visible')) overlay.setAttribute('data-hidden', '')
      }, 2800)
    }
    function setSheet(open) { sheetOpen = open; panel.hidden = !open; more.setAttribute('aria-expanded', String(open)); if (open && !liveStream) syncQuality(); show() }
    async function toggleFullscreen() {
      if (document.fullscreenElement) { await document.exitFullscreen().catch(() => {}); return }
      if (overlay.parentElement !== stage()) stage().append(overlay)
      try {
        await stage().requestFullscreen({ navigationUI: 'hide' })
        screen.orientation?.lock?.('landscape').catch(() => {})
      } catch (error) { toast('无法进入全屏：' + error.message) }
    }
    function mode(value) {
      layer.dataset.mode = value
      full.setAttribute('aria-label', value === 'full' ? '退出全屏' : '全屏'); full.title = full.getAttribute('aria-label')
      setIcon(full, value === 'full' ? 'minimize' : 'maximize'); show()
    }
    seek.addEventListener('pointerdown', event => range.begin(event.pointerId, video))
    seek.addEventListener('keydown', () => range.begin(null, video))
    seek.addEventListener('input', () => {
      if (!valid() || !range.preview(video)) { sync(); return }
      showTime(Number(seek.value)); show()
    })
    function finishSeek(event) {
      range.finish(valid() ? video : null, seek.value, event.pointerId)
      sync(); arm()
    }
    // Touch releases capture before the native range's change. Commit once
    // on pointerup; keyboard and accessibility changes still use change.
    seek.addEventListener('pointerup', finishSeek)
    seek.addEventListener('change', finishSeek)
    for (const type of ['lostpointercapture', 'blur']) seek.addEventListener(type, () => { if (range.dragging) cancel() })
    function showTime(at) {
      const duration = valid() && Number.isFinite(video.duration) ? video.duration : 0
      time.textContent = core.duration(at) + ' / ' + core.duration(duration)
    }
    function syncQuality() {
      qualityTimer = 0
      if (!current()) return
      const nodes = [...player.querySelectorAll('.bpx-player-ctrl-quality-menu-item')].slice(0, 16)
      const names = nodes.map(n => core.text(n.textContent, 60).trim().replace(/\s+/g, ' '))
      const disabled = nodes.map(n => n.classList.contains('bpx-state-disabled') || n.getAttribute('aria-disabled') === 'true')
      const active = nodes.findIndex(n => n.classList.contains('bpx-state-active') || n.getAttribute('aria-selected') === 'true')
      const key = names.join('|') + disabled.join('|') + active
      qualityNodes = nodes
      if (key === qualityKey) return
      qualityKey = key
      qualities.replaceChildren(...names.map((name, i) => button(name, () => {
        const node = qualityNodes[i]
        if (node && current() && player.contains(node) && node.isConnected) { nativeIntent = performance.now(); node.click(); qualityTimer ||= setTimeout(syncQuality, 300) }
      }, { class: 'chip', disabled: disabled[i], 'aria-pressed': String(i === active) })))
      if (!names.length) qualities.append(h('span', { class: 'quiet', text: '播放器加载中，稍后可选' }))
    }
    function syncDanmaku() {
      const input = player.querySelector('.bui-danmaku-switch-input, .bpx-player-dm-switch input')
      danmaku.hidden = !input
      if (input) danmaku.setAttribute('aria-pressed', String(!!input.checked))
    }
    const events = ['timeupdate', 'durationchange', 'play', 'pause', 'volumechange', 'ratechange', 'loadedmetadata']
    let lastPaused = null
    function sync() {
      if (!valid()) return
      if (!video.paused) lastPlaying = performance.now()
      if (lastPaused !== video.paused) {
        lastPaused = video.paused
        for (const node of [play, big]) { node.setAttribute('aria-label', video.paused ? '播放' : '暂停'); node.title = node.getAttribute('aria-label'); setIcon(node, video.paused ? 'play' : 'pause') }
        layer.toggleAttribute('data-paused', video.paused)
        if (video.paused) show(); else arm()
      }
      mute.setAttribute('aria-pressed', String(video.muted)); mute.textContent = video.muted ? '已静音' : '静音'
      for (const chip of speeds.children) chip.setAttribute('aria-pressed', String(Number(chip.dataset.rate) === (boosted ?? video.playbackRate)))
      const duration = Number.isFinite(video.duration) ? video.duration : 0
      seek.max = String(duration); seek.disabled = !duration
      if (!range.dragging && !scrub) { seek.value = String(video.currentTime); showTime(video.currentTime) }
      seek.style.setProperty('--progress', duration ? (Number(seek.value) / duration * 100).toFixed(2) + '%' : '0%')
    }
    function bind() {
      if (overlay.parentElement !== stage() && !document.fullscreenElement) stage().append(overlay)
      const next = player.querySelector('video')
      if (next !== video) {
        resetInput()
        if (video) { for (const event of events) video.removeEventListener(event, sync); video.removeEventListener('pause', keepPlaying) }
        video = next; lastPaused = null; lastPlaying = -Infinity
        if (video) { for (const event of events) video.addEventListener(event, sync); video.addEventListener('pause', keepPlaying) }
        else { seek.disabled = true; seek.value = '0'; seek.style.setProperty('--progress', '0%'); showTime(0) }
        sync(); show()
      }
      if (liveStream) return
      if (!qualityTimer) qualityTimer = setTimeout(syncQuality, 200)
      syncDanmaku()
    }
    function keepPlaying(event) {
      if (!valid() || event.target !== video || !playIntent || performance.now() - playIntent > 1500 || video.ended) return
      playIntent = 0; video.play().catch(() => {})
    }
    function restoreBoost() {
      // A detached node can be reused by the site. Restore it before rebinding,
      // even when the document or this player is no longer active.
      if (boosted != null) video.playbackRate = boosted
      boosted = null
    }
    function resetInput() {
      clearTimeout(longTimer); playIntent = 0; restoreBoost()
      contact = scrub = previousTap = null; range.cancel(); taps.reset(); say('')
    }
    function cancel() { resetInput(); sync(); show() }
    function visibility() { if (document.hidden) cancel(); else { sync(); show() } }
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('blur', cancel)
    surface.addEventListener('pointerdown', event => {
      event.stopPropagation()
      if (!valid() || !event.isPrimary || contact) { cancel(); return }
      contact = { id: event.pointerId, x: event.clientX, y: event.clientY }
      surface.setPointerCapture?.(event.pointerId)
      clearTimeout(longTimer)
      longTimer = setTimeout(() => {
        if (!contact || scrub || !valid() || video.paused || liveStream) return
        boosted = video.playbackRate; video.playbackRate = 2; contact.long = true; say('2× 快进中', 0); sync()
      }, 450)
    })
    surface.addEventListener('pointermove', event => {
      if (!contact || event.pointerId !== contact.id || contact.long) return
      const dx = event.clientX - contact.x, dy = event.clientY - contact.y
      if (!scrub && !liveStream && Math.abs(dx) > 14 && Math.abs(dx) > Math.abs(dy) * 1.5 && valid() && Number.isFinite(video.duration) && video.duration > 0) {
        clearTimeout(longTimer); scrub = { from: video.currentTime, to: video.currentTime }; show()
      } else if (!scrub && Math.abs(dy) > 14) { clearTimeout(longTimer); contact.moved = true }
      if (!scrub) return
      // A full-width swipe covers up to three minutes, like phone players.
      const width = surface.getBoundingClientRect().width || 1, span = Math.min(video.duration, 180)
      scrub.to = Math.max(0, Math.min(video.duration, scrub.from + dx / width * span))
      seek.value = String(scrub.to); showTime(scrub.to); sync()
      say(core.duration(scrub.to) + ' / ' + core.duration(video.duration), 0)
    })
    surface.addEventListener('pointerup', event => {
      event.stopPropagation()
      if (!contact || contact.id !== event.pointerId) return
      const start = contact; contact = null; clearTimeout(longTimer)
      if (start.long) { restoreBoost(); say(''); sync(); arm(); previousTap = null; return }
      if (scrub) {
        if (valid()) video.currentTime = scrub.to
        scrub = null; say(''); sync(); arm(); previousTap = null; return
      }
      if (start.moved || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 12) { previousTap = null; return }
      if (sheetOpen) { setSheet(false); previousTap = null; return }
      // Double tap anywhere toggles playback (no side seeking).
      const now = performance.now()
      const double = previousTap && now - previousTap.at <= 300 &&
        Math.hypot(event.clientX - previousTap.x, event.clientY - previousTap.y) <= 48
      if (double) {
        previousTap = null
        togglePlay()
      } else {
        previousTap = { at: now, x: event.clientX, y: event.clientY }
        if (overlay.hasAttribute('data-hidden')) show(); else { overlay.setAttribute('data-hidden', ''); clearTimeout(hideTimer) }
      }
    })
    surface.addEventListener('lostpointercapture', event => { if (contact?.id === event.pointerId) cancel() })
    surface.addEventListener('click', event => {
      event.stopPropagation(); event.preventDefault()
      if (event.detail === 0) { overlay.toggleAttribute('data-hidden'); arm() }
    })
    surface.addEventListener('contextmenu', event => event.preventDefault())
    for (const type of ['dblclick', 'keydown', 'keyup', 'keypress', 'wheel']) root.addEventListener(type, event => event.stopPropagation())
    for (const control of [bar, panel, more, big]) {
      control.addEventListener('pointerdown', event => { event.stopPropagation(); show() })
      control.addEventListener('click', event => event.stopPropagation())
    }
    root.addEventListener('pointerup', arm)
    // Keyboard focus reveals the controls; focusing the tap surface itself
    // (every tap does) must not undo a hide.
    root.addEventListener('focusin', event => { if (event.target !== surface) show() })
    const observer = new MutationObserver(records => {
      if (records.some(record => record.type === 'childList' && [...record.addedNodes, ...record.removedNodes].some(node =>
        node.nodeType === 1 && (node === overlay || node.matches('video, .bpx-player-container, .bpx-player-ctrl-quality, .bui-danmaku-switch, .bpx-player-dm-switch') ||
          node.querySelector('video, .bpx-player-container, .bpx-player-ctrl-quality, .bui-danmaku-switch'))) ||
        record.target.nodeType === 1 && record.target.closest('.bpx-player-ctrl-quality, .bui-danmaku-switch, .bpx-player-dm-switch'))) bind()
    })
    observer.observe(player, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'aria-selected', 'aria-disabled', 'checked'] })
    // Chrome drops the click of the first tap after a swipe on the surface
    // (fling tap suppression). Buttons in this layer activate on a still
    // pointerup instead; the late trusted click, if any, is swallowed.
    const buttonOf = event => event.composedPath().find(node => node instanceof HTMLButtonElement && node !== surface && root.contains(node))
    root.addEventListener('pointerdown', event => {
      if (event.target !== surface) previousTap = null
      taps.down(event, buttonOf(event))
    }, true)
    root.addEventListener('pointerup', event => taps.up(event, buttonOf(event)), true)
    root.addEventListener('pointercancel', cancel, true)
    root.addEventListener('click', event => {
      if (taps.duplicate(event)) { event.preventDefault(); event.stopImmediatePropagation() }
    }, true)
    // The site's player has its own (fullscreen) touch handlers that cancel
    // touches; nothing aimed at the add-on layer reaches them.
    for (const type of ['touchstart', 'touchmove', 'touchend', 'touchcancel', 'pointerdown', 'pointermove', 'pointerup', 'pointercancel',
      'mousedown', 'mousemove', 'mouseup', 'click', 'dblclick', 'contextmenu', 'wheel', 'keydown', 'keyup', 'keypress'])
      overlay.addEventListener(type, event => event.stopPropagation(), { passive: true })
    player.setAttribute('data-pb-bili-touch', '')
    bind(); show()
    return { element: overlay, mode, dispose() {
      observer.disconnect(); clearTimeout(qualityTimer); clearTimeout(hideTimer); resetInput()
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('blur', cancel)
      if (video) { for (const event of events) video.removeEventListener(event, sync); video.removeEventListener('pause', keepPlaying) }
      video = null; qualityNodes = []
      player?.removeAttribute('data-pb-bili-touch'); overlay.remove()
    } }
  }
  // Comment panel shared by video and bangumi pages: sort chips, paging,
  // and a cap that trims old rows while keeping the reading position.
  function commentSection(sideOf, tabsOf, token) {
    const comments = h('section', { class: 'panel comments', 'aria-label': '评论区', hidden: '' })
    const sort = h('div', { class: 'chips small', role: 'group', 'aria-label': '评论排序' })
    let order = 'hot'
    const commentCount = h('span', { class: 'tab-count' })
    const commentRows = h('div'), status = message('正在加载评论')
    commentRows.append(...Array.from({ length: 3 }, () => h('div', { class: 'comment skeleton', 'aria-hidden': 'true' }, [h('span', { class: 'avatar' }),
      h('div', { class: 'comment-main' }, [h('div', { class: 'line short' }), h('div', { class: 'line' })])])))
    const more = button('加载更多评论', () => load(false), { class: 'more' }); more.hidden = true
    comments.append(h('div', { class: 'comment-head' }, [sort]), commentRows, status, more)
    let page = 1, busy = false, aid = ''
    async function load(reset) {
      if (busy || !current() || !aid) return
      busy = true; more.disabled = true
      for (const chip of sort.children) chip.disabled = true
      if (reset) { page = 1; commentRows.replaceChildren(); if (sideOf().scrollTop > tabsOf().offsetTop) sideOf().scrollTop = tabsOf().offsetTop }
      try {
        const response = await send('comments', { aid, page, order })
        if (!current() || token !== epoch) return
        if (page === 1) commentRows.replaceChildren()
        const rows = response.replies || []
        for (const row of rows.slice(0, 20)) commentRows.append(renderComment(row, aid))
        if (commentRows.children.length > 80) {
          const top = sideOf().getBoundingClientRect().top + tabsOf().offsetHeight
          const anchor = [...commentRows.children].find(node => node.getBoundingClientRect().bottom > top)
          const old = [...commentRows.children].slice(0, 20)
          const selection = shadow.getSelection?.() || document.getSelection()
          if (anchor && !old.includes(anchor) && !old.some(node => node.contains(shadow.activeElement) || node.contains(selection?.anchorNode) || node.contains(selection?.focusNode))) {
            const previous = anchor.getBoundingClientRect().top
            old.forEach(node => node.remove()); sideOf().scrollTop += anchor.getBoundingClientRect().top - previous
          }
        }
        status.textContent = rows.length ? '' : page === 1 ? '暂无评论，或需要在原版完成登录' : '已显示全部评论'
        status.className = 'status'; more.hidden = rows.length < 10; more.textContent = '加载更多评论'; page++
      } catch (error) {
        if (page === 1) commentRows.replaceChildren()
        status.textContent = error.message; status.className = 'status error'; more.textContent = '重试评论'; more.hidden = false
      } finally { busy = false; more.disabled = false; for (const chip of sort.children) chip.disabled = false }
    }
    for (const [key, label] of [['hot', '热度'], ['time', '时间']]) {
      const chip = button(label, () => {
        if (order === key) return
        order = key; for (const child of sort.children) child.setAttribute('aria-pressed', String(child === chip)); load(true)
      }, { class: 'chip', 'aria-pressed': String(key === order) })
      sort.append(chip)
    }
    let started = false
    return { element: comments, count: commentCount,
      start() { if (!started) { started = true; load(false) } },
      setAid(value) { aid = value; page = 1; if (started) load(true) },
      clear() { commentRows.replaceChildren(); status.textContent = '' } }
  }
  async function watch(r) {
    const token = epoch
    const slot = h('div', { class: 'player-slot', 'aria-label': 'B站官方播放器' }, [h('div', { class: 'slot-loading' }, [h('span', { class: 'spinner' }), h('span', { text: '正在准备播放器' })])])
    const details = h('section', { class: 'details', 'aria-busy': 'true' }, [h('div', { class: 'line title' }), h('div', { class: 'line' }), h('div', { class: 'line short' })])
    // Related videos and comments share one tab bar under the details.
    const related = h('section', { class: 'panel related', 'aria-label': '推荐视频' }, Array.from({ length: 3 }, () =>
      h('div', { class: 'related-item skeleton', 'aria-hidden': 'true' }, [h('div', { class: 'related-cover' }), h('div', { class: 'related-main' }, [h('div', { class: 'line' }), h('div', { class: 'line short' })])])))
    const commentArea = commentSection(() => side, () => tabs, token)
    const comments = commentArea.element, commentCount = commentArea.count
    const tabs = h('div', { class: 'side-tabs', role: 'tablist', 'aria-label': '推荐与评论' })
    const side = h('div', { class: 'side' }, [details, tabs, related, comments])
    for (const [key, label, panel] of [['related', '推荐', related], ['comments', '评论', comments]]) {
      const tab = h('button', { type: 'button', class: 'side-tab', role: 'tab', 'aria-selected': String(key === 'related') }, key === 'comments' ? [label, commentCount] : [label])
      tab.addEventListener('click', () => {
        const top = tabs.offsetTop, pinned = side.scrollTop > top
        related.hidden = key !== 'related'; comments.hidden = key !== 'comments'
        for (const child of tabs.children) child.setAttribute('aria-selected', String(child === tab))
        // Keep the tab bar where it was instead of jumping to the old offset.
        if (pinned) side.scrollTop = top
        if (key === 'comments') commentArea.start()
      })
      tabs.append(tab)
    }
    main.replaceChildren(h('div', { class: 'watch' }, [slot, side]))
    resize.observe(slot)
    async function loadRelated() {
      try {
        const rows = await send('related', { bvid: r.bvid })
        if (!current() || token !== epoch) return
        related.replaceChildren(...rows.map(renderRelated))
        if (!rows.length) related.replaceChildren(message('暂无推荐视频'))
      } catch (error) {
        if (!current() || token !== epoch) return
        related.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => loadRelated(), { class: 'primary' })], true))
      }
    }
    // Like, coin and favourite drive the site's own (hidden) toolbar, so login,
    // coin and favourite dialogs are the site's and appear above the add-on.
    const actionDefs = [['like', '点赞', 'thumbs-up', '.video-toolbar-left .video-like, .video-like'], ['coin', '投币', 'coins', '.video-toolbar-left .video-coin, .video-coin'],
      ['favorite', '收藏', 'star', '.video-toolbar-left .video-fav, .video-fav']]
    const actionButtons = new Map()
    const followSelector = '.up-info-container .follow-btn, .up-panel-container .follow-btn'
    const follow = button('关注', () => {
      const native = !appMode && document.querySelector(followSelector)
      if (!native) { toast('原站关注按钮尚未就绪，请稍后再试'); return }
      // The site's handler sits on the inner element.
      nativeIntent = performance.now() + 7000; (native.querySelector('.follow-btn-inner') || native).click()
      setTimeout(syncActions, 800); setTimeout(syncActions, 2500)
    }, { class: 'follow', 'aria-pressed': 'false' })
    const syncActions = () => {
      if (!current() || token !== epoch || appMode) return
      const nativeFollow = document.querySelector(followSelector)
      // Joint uploads have no single follow button; hide ours then.
      follow.hidden = !nativeFollow
      if (nativeFollow) {
        // The site's classes flicker while it hydrates; its label does not.
        const following = /已关注|已互粉/.test(nativeFollow.textContent)
        follow.setAttribute('aria-pressed', String(following))
        follow.textContent = following ? '已关注' : '关注'
      }
      for (const [key, , , selector] of [...actionDefs, ['share', , , '.video-share-wrap .video-share, .video-share']]) {
        const native = document.querySelector(selector), item = actionButtons.get(key)
        if (!native || !item) continue
        adoptIcon(item, native)
        if (key === 'share') continue
        item.setAttribute('aria-pressed', String(/\bon\b/.test(native.className)))
        const value = native.textContent.trim()
        if (value && value.length <= 8) item.querySelector('.action-count').textContent = value
      }
    }
    // Use the site's own toolbar icons. Rebuild them from path data only, so
    // no attribute or child of the site's node is carried over.
    const svgNS = 'http://www.w3.org/2000/svg'
    const adoptIcon = (item, native) => {
      if (item.dataset.nativeIcon) return
      const source = native.querySelector('svg'), viewBox = source?.getAttribute('viewBox')
      if (!source || !/^[\d.\s-]+$/.test(viewBox || '')) return
      const svg = document.createElementNS(svgNS, 'svg')
      svg.setAttribute('viewBox', viewBox); svg.setAttribute('class', 'native'); svg.setAttribute('aria-hidden', 'true')
      for (const path of source.querySelectorAll('path')) {
        const d = path.getAttribute('d')
        if (!d || d.length > 8000 || !/^[MmLlHhVvCcSsQqTtAaZz\d.,\s-]+$/.test(d)) continue
        const copy = document.createElementNS(svgNS, 'path'); copy.setAttribute('d', d)
        for (const name of ['fill-rule', 'clip-rule']) if (/^(evenodd|nonzero)$/.test(path.getAttribute(name) || '')) copy.setAttribute(name, path.getAttribute(name))
        svg.append(copy)
      }
      if (!svg.childElementCount) return
      item.querySelector('.icon, svg')?.replaceWith(svg); item.dataset.nativeIcon = '1'
    }
    const actions = data => {
      const row = h('div', { class: 'actions', role: 'group', 'aria-label': '互动' })
      for (const [key, label, name, selector] of actionDefs) {
        const item = button('', () => {
          const native = !appMode && document.querySelector(selector)
          if (!native) { toast('原站按钮尚未就绪，请稍后再试'); return }
          // The site loads its login and coin dialogs lazily, so they can show
          // well after the tap: count it as the user's action for 10 seconds.
          nativeIntent = performance.now() + 7000; native.click()
          setTimeout(syncActions, 800); setTimeout(syncActions, 2500)
        }, { class: 'action', 'aria-label': label, 'aria-pressed': 'false' })
        item.replaceChildren(icon(name), h('span', { class: 'action-count', text: core.count(data.stat?.[key]) || label }))
        actionButtons.set(key, item); row.append(item)
      }
      const share = button('', async () => {
        const address = 'https://www.bilibili.com/video/' + r.bvid + '/'
        try { await navigator.clipboard.writeText(address); toast('链接已复制') } catch (_) { toast(address, 5000) }
      }, { class: 'action', 'aria-label': '分享' })
      share.replaceChildren(icon('share-2'), h('span', { class: 'action-count', text: core.count(data.stat?.share) || '分享' }))
      actionButtons.set('share', share); row.append(share)
      return row
    }
    const fill = data => {
      details.removeAttribute('aria-busy')
      const stats = h('div', { class: 'stats' }, [
        h('span', {}, [icon('circle-play'), core.count(data.stat?.view) || '0']),
        h('span', {}, [icon('message-square'), core.count(data.stat?.danmaku) || '0']),
        h('span', { text: core.ago(data.pubdate) })])
      const description = core.text(data.desc, 16000).trim()
      // The uploader row leads, above the title.
      const ownerLink = spaceLink(data.owner?.mid)
      const ownerBits = [avatar(data.owner?.face, 'small'), h('p', { class: 'owner-name', text: core.text(data.owner?.name, 80) })]
      const children = [h('div', { class: 'owner-row top' }, [ownerLink ? h('a', { class: 'owner-link', href: ownerLink }, ownerBits) : h('div', { class: 'owner-link' }, ownerBits), follow]),
        h('h1', { class: 'video-title', text: core.text(data.title) }), stats]
      if (description && description !== '-') {
        const text = h('p', { class: 'description', 'data-clamped': '', text: description })
        children.push(text)
        if (description.length > 60 || description.split('\n').length > 2) children.push(button('展开简介', event => {
          const open = text.toggleAttribute('data-clamped'); event.currentTarget.textContent = open ? '展开简介' : '收起简介'
        }, { class: 'text-button' }))
      }
      children.push(actions(data))
      const parts = h('div', { class: 'parts', 'aria-label': '分集' })
      for (const part of (data.pages || []).slice(0, 1000)) parts.append(h('a', {
        href: 'https://www.bilibili.com/video/' + r.bvid + '/?p=' + part.page, class: 'part',
        'aria-current': part.page === r.part ? 'page' : null, text: 'P' + part.page + ' ' + core.text(part.part, 200),
      }))
      if (parts.children.length > 1) children.push(h('h2', { class: 'parts-title', text: '分集 · ' + parts.children.length }), parts)
      details.replaceChildren(...children)
      syncActions()
      if (data.stat?.reply) commentCount.textContent = core.count(data.stat.reply)
      // Bring the current part into view horizontally only; scrollIntoView
      // would also scroll the side column.
      const active = parts.querySelector('[aria-current="page"]')
      if (active) requestAnimationFrame(() => { parts.scrollLeft = active.offsetLeft - parts.offsetLeft - 16 })
    }
    const detailsReady = (async function loadDetails() {
      try {
        const data = await send('details', { bvid: r.bvid })
        if (!current() || token !== epoch) return
        stamp('data'); fill(data); commentArea.setAid(String(data.aid))
        await loadRelated()
      } catch (error) {
        if (!current() || token !== epoch) return
        details.removeAttribute('aria-busy')
        details.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => { details.replaceChildren(); loadDetails() }, { class: 'primary' })], true))
        commentArea.clear()
      }
    })()
    const actionTimer = setInterval(syncActions, 5000)
    disposers.push(() => clearInterval(actionTimer))
    const playerReady = (async () => {
      try {
        const root = await waitPlayer()
        if (!current() || token !== epoch) return
        player = root; mark(player, 'data-pb-bili-player')
        slot.replaceChildren()
        touch = touchPlayer(); disposers.push(() => { touch?.dispose(); touch = null })
        activate(); stamp('player')
      } catch (error) { if (current() && token === epoch) notify(error.message) }
    })()
    await Promise.all([detailsReady, playerReady])
  }
  // Bangumi / PGC episode: the official player as on video pages; season
  // info and the episode list from the worker; episodes open by URL.
  async function bangumi(r) {
    const token = epoch, stale = () => !current() || token !== epoch
    const slot = h('div', { class: 'player-slot', 'aria-label': 'B站官方播放器' }, [h('div', { class: 'slot-loading' }, [h('span', { class: 'spinner' }), h('span', { text: '正在准备播放器' })])])
    const details = h('section', { class: 'details', 'aria-busy': 'true' }, [h('div', { class: 'line title' }), h('div', { class: 'line' }), h('div', { class: 'line short' })])
    const episodes = h('section', { class: 'panel episodes', 'aria-label': '选集' }, [message('正在加载选集')])
    const tabs = h('div', { class: 'side-tabs', role: 'tablist', 'aria-label': '选集与评论' })
    let side = null
    const commentArea = commentSection(() => side, () => tabs, token)
    side = h('div', { class: 'side' }, [details, tabs, episodes, commentArea.element])
    for (const [key, label, panel] of [['episodes', '选集', episodes], ['comments', '评论', commentArea.element]]) {
      const tab = h('button', { type: 'button', class: 'side-tab', role: 'tab', 'aria-selected': String(key === 'episodes') }, key === 'comments' ? [label, commentArea.count] : [label])
      tab.addEventListener('click', () => {
        const top = tabs.offsetTop, pinned = side.scrollTop > top
        episodes.hidden = key !== 'episodes'; commentArea.element.hidden = key !== 'comments'
        for (const child of tabs.children) child.setAttribute('aria-selected', String(child === tab))
        if (pinned) side.scrollTop = top
        if (key === 'comments') commentArea.start()
      })
      tabs.append(tab)
    }
    main.replaceChildren(h('div', { class: 'watch' }, [slot, side]))
    resize.observe(slot)
    const detailsReady = (async function loadSeason() {
      try {
        const data = await send('bangumi', r.episode ? { episode: r.episode } : { season: r.season })
        if (stale()) return
        stamp('data')
        const ep = data.current
        details.removeAttribute('aria-busy')
        const description = data.description ? h('p', { class: 'description', 'data-clamped': '', text: data.description }) : null
        const expand = description ? button('展开简介', () => {
          const open = description.toggleAttribute('data-clamped'); expand.textContent = open ? '展开简介' : '收起简介'
        }, { class: 'text-button' }) : null
        details.replaceChildren(...[
          h('h1', { class: 'video-title', text: data.title || '番剧' }),
          ep ? h('p', { class: 'episode-now', text: ep.title + (ep.longTitle ? ' ' + ep.longTitle : '') }) : null,
          h('p', { class: 'stats' }, [data.rating ? h('span', { class: 'rating', text: data.rating + ' 分' }) : null,
            data.views ? h('span', {}, [icon('circle-play'), data.views]) : null, data.danmakus ? h('span', { text: data.danmakus + ' 弹幕' }) : null,
            data.followers ? h('span', { text: data.followers + ' 追番' }) : null, data.styles ? h('span', { text: data.styles }) : null]),
          description, expand].filter(Boolean))
        if (data.title) document.title = data.title + (ep ? ' ' + ep.title : '') + ' - 哔哩哔哩'
        if (!data.episodes.length) episodes.replaceChildren(message('暂无可选剧集'))
        else {
          const grid = h('div', { class: 'episode-grid' }, data.episodes.map(row => h('a', {
            class: 'episode', href: link(row.url), 'aria-current': row.id === ep?.id ? 'true' : null, title: row.title + (row.longTitle ? ' ' + row.longTitle : '') }, [
            h('span', { class: 'episode-title', text: row.title }), row.longTitle ? h('span', { class: 'episode-long', text: row.longTitle }) : null,
            row.badge ? h('span', { class: 'episode-badge', text: row.badge }) : null])))
          episodes.replaceChildren(grid)
        }
        if (ep?.aid) commentArea.setAid(ep.aid)
      } catch (error) {
        if (stale()) return
        details.removeAttribute('aria-busy')
        details.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => { details.replaceChildren(); loadSeason() }, { class: 'primary' }), button('返回原版', original)], true))
        episodes.replaceChildren(); commentArea.clear()
      }
    })()
    const playerReady = (async () => {
      try {
        const root = await waitPlayer()
        if (stale()) return
        player = root; mark(player, 'data-pb-bili-player')
        slot.replaceChildren()
        touch = touchPlayer(); disposers.push(() => { touch?.dispose(); touch = null })
        activate(); stamp('player')
      } catch (error) { if (!stale()) notify(error.message) }
    })()
    await Promise.all([detailsReady, playerReady])
  }
  // Article / dynamic reader (/opus/{id}): the site renders the page beneath;
  // the reader shows a sanitized copy (text structure and hdslb pictures
  // only, no site markup, styles, scripts or handlers).
  function readerContent(source) {
    const out = document.createDocumentFragment(), blocks = { P: 'p', H1: 'h2', H2: 'h2', H3: 'h3', H4: 'h4', H5: 'h4', H6: 'h4', BLOCKQUOTE: 'blockquote', UL: 'ul', OL: 'ol', LI: 'li', PRE: 'pre' }
    const inline = { STRONG: 'strong', B: 'strong', EM: 'em', I: 'em', S: 's', DEL: 's', U: 'u', CODE: 'code', SUP: 'sup', SUB: 'sub' }
    let budget = 6000
    const imageOf = node => {
      const candidates = [...node.querySelectorAll('img, source')].flatMap(n => [n.getAttribute('src'), ...(n.getAttribute('srcset') || '').split(',').map(v => v.trim().split(/\s+/)[0])])
      for (const value of candidates) {
        const url = core.picture(value || '')
        if (url) { const u = new URL(url); u.pathname = u.pathname.replace(/@.*$/, '') + '@720w.webp'; return u.href }
      }
      return ''
    }
    const walk = (node, into) => {
      for (const child of node.childNodes) {
        if (--budget < 0) return
        if (child.nodeType === 3) { if (child.data) into.append(child.data); continue }
        if (child.nodeType !== 1 || child.matches('svg, script, style, template, noscript, button, input, .bili-album__watch, .opus-more')) continue
        if (child.matches('.opus-text-rich-emoji')) {
          const img = child.querySelector('img'), src = core.picture(img?.getAttribute('src') || '')
          if (src) into.append(h('img', { class: 'emoji', src, alt: core.text(img.alt, 20), referrerpolicy: 'no-referrer' }))
          else into.append(core.text(img?.alt || '', 20))
          continue
        }
        if (child.matches('.opus-para-pic, figure, .bili-album, picture') || child.tagName === 'IMG') {
          const pictures = child.matches('.bili-album') || child.querySelector('.bili-album__preview__picture') ? [...child.querySelectorAll('.bili-album__preview__picture')] : [child]
          for (const item of pictures.slice(0, 30)) {
            const src = item.tagName === 'IMG' ? (() => { const u = core.picture(item.getAttribute('src') || ''); return u ? u.replace(/@[^/]*$/, '') + '@720w.webp' : '' })() : imageOf(item)
            if (src) out.append(h('img', { class: 'reader-img', src, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
          }
          const caption = child.querySelector('figcaption')?.textContent.trim()
          if (caption) out.append(h('p', { class: 'quiet reader-caption', text: core.text(caption, 200) }))
          continue
        }
        if (child.tagName === 'BR') { into.append(h('br')); continue }
        if (child.tagName === 'A') {
          const href = child.getAttribute('href') || '', target = (() => { try { return new URL(href, location.href) } catch (_) { return null } })()
          const safe = target && target.protocol === 'https:' && (target.hostname === 'bilibili.com' || target.hostname.endsWith('.bilibili.com') || target.hostname === 'b23.tv')
          const node = safe ? h('a', { href: link(target.href) }) : h('span')
          walk(child, node); into.append(node); continue
        }
        const block = blocks[child.tagName], tag = inline[child.tagName]
        if (block) {
          const node = h(block); walk(child, node)
          if (node.textContent.trim() || node.querySelector('img')) into.append(node)
        } else if (tag) { const node = h(tag); walk(child, node); into.append(node) }
        else walk(child, into)
      }
    }
    walk(source, out)
    return out
  }
  async function reader(r) {
    const token = epoch, stale = () => !current() || token !== epoch
    const scroll = h('div', { class: 'scroll page reader' })
    const article = h('article', { class: 'reader-article', 'aria-busy': 'true' }, [h('div', { class: 'line title' }), h('div', { class: 'line' }), h('div', { class: 'line' }), h('div', { class: 'line short' })])
    scroll.append(article); main.replaceChildren(scroll)
    const waitContent = () => new Promise((resolve, reject) => {
      const find = () => document.querySelector('.opus-module-content')
      const found = find(); if (found) { resolve(found); return }
      const observer = new MutationObserver(() => { const node = find(); if (node) { clearTimeout(timer); observer.disconnect(); resolve(node) } })
      const timer = setTimeout(() => { observer.disconnect(); reject(new Error('原站没有返回正文，可能已删除、需要登录或验证')) }, 20000)
      observer.observe(document.documentElement, { childList: true, subtree: true })
      disposers.push(() => { clearTimeout(timer); observer.disconnect() })
    })
    try {
      const content = await waitContent()
      // Let the site finish this module before copying it.
      await new Promise(resolve => setTimeout(resolve, 300))
      if (stale()) return
      activate()
      stamp('data')
      const title = core.text(document.querySelector('.opus-module-title')?.textContent || '', 200).trim()
      const authorNode = document.querySelector('.opus-module-author')
      const name = core.text(authorNode?.querySelector('.opus-module-author__name')?.textContent || '', 80).trim()
      const time = core.text(authorNode?.querySelector('.opus-module-author__pub__text, .opus-module-author__pub')?.textContent || '', 60).trim()
      const face = authorNode?.querySelector('.opus-module-author__avatar img')?.getAttribute('src') || ''
      const mid = /space\.bilibili\.com\/(\d{1,20})/.exec(authorNode?.querySelector('a[href*="space.bilibili.com"]')?.href || '')?.[1]
      const owner = spaceLink(mid)
      const authorBits = [avatar(face, 'small'), h('div', {}, [h('p', { class: 'owner-name', text: name || 'UP 主' }), time ? h('p', { class: 'quiet', text: time }) : null])]
      // Like / favourite / share act through the site's own side toolbar.
      const actions = h('div', { class: 'actions reader-actions' })
      const proxies = [['like', '点赞', 'thumbs-up'], ['favorite', '收藏', 'star'], ['forward', '转发', 'share-2'], ['comment', '评论', 'message-square']]
      const syncActions = () => {
        for (const node of actions.children) {
          const site = document.querySelector('.side-toolbar__action.' + node.dataset.key)
          const value = core.text(site?.textContent || '', 20).trim()
          node.querySelector('.count').textContent = /^\d/.test(value) ? value : node.dataset.label
          node.setAttribute('aria-pressed', String(!!site?.matches('.is-active, .active, [class*="--active"]')))
        }
      }
      for (const [key, label, image] of proxies) {
        const node = h('button', { type: 'button', class: 'action', 'data-key': key, 'data-label': label, 'aria-label': label }, [icon(image), h('span', { class: 'count', text: label })])
        node.addEventListener('click', () => {
          if (key === 'comment') { toast('评论请在原版页面查看'); return }
          const site = document.querySelector('.side-toolbar__action.' + key)
          if (!site) { toast('原站按钮尚未就绪，请稍后再试'); return }
          nativeIntent = performance.now() + 7000; site.click()
          setTimeout(syncActions, 800); setTimeout(syncActions, 2500)
        })
        actions.append(node)
      }
      const body = h('div', { class: 'reader-body' }, [readerContent(content)])
      article.removeAttribute('aria-busy')
      article.replaceChildren(...(title ? [h('h1', { class: 'reader-title', text: title })] : []),
        h('div', { class: 'owner-row reader-author' }, [owner ? h('a', { class: 'owner-link', href: owner }, authorBits) : h('div', { class: 'owner-link' }, authorBits)]),
        body, actions)
      if (!title) document.title = (name ? name + ' 的动态' : '动态') + ' - 哔哩哔哩'
      syncActions()
      const actionTimer = setInterval(syncActions, 5000); disposers.push(() => clearInterval(actionTimer))
      if (!body.textContent.trim() && !body.querySelector('img')) body.replaceChildren(stateView('circle-alert', '这篇内容没有可显示的正文', [button('返回原版', original)]))
    } catch (error) {
      if (stale()) return
      article.removeAttribute('aria-busy')
      article.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => location.reload(), { class: 'primary' }), button('返回原版', original)], true))
      if (document.body) activate()
    }
  }
  // Live room: the site's live player stays in place (shown in the slot);
  // room data comes from the worker, chat is mirrored from the site's list.
  async function live(r) {
    const token = epoch, stale = () => !current() || token !== epoch
    const slot = h('div', { class: 'player-slot', 'aria-label': 'B站直播播放器' }, [h('div', { class: 'slot-loading' }, [h('span', { class: 'spinner' }), h('span', { text: '正在连接直播' })])])
    const details = h('section', { class: 'details', 'aria-busy': 'true' }, [h('div', { class: 'line title' }), h('div', { class: 'line' }), h('div', { class: 'line short' })])
    const tabs = h('div', { class: 'side-tabs', role: 'tablist', 'aria-label': '直播互动' }, [h('button', { type: 'button', class: 'side-tab', role: 'tab', 'aria-selected': 'true', text: '弹幕' })])
    const chat = h('section', { class: 'panel live-chat', 'aria-label': '直播弹幕', 'aria-live': 'off' })
    const chatEmpty = h('p', { class: 'status', text: '等待弹幕…' })
    chat.append(chatEmpty)
    const side = h('div', { class: 'side' }, [details, tabs, chat])
    main.replaceChildren(h('div', { class: 'watch' }, [slot, side]))
    resize.observe(slot)
    // Follow drives the site's own button in the room header.
    const nativeFollow = () => ['#head-info-vm .follow-ctnr .follow-btn', '#head-info-vm .follow-ctnr', '#head-info-vm [class*="follow-btn"]']
      .map(selector => document.querySelector(selector)).find(Boolean)
    const follow = button('关注', () => {
      const native = nativeFollow()
      if (!native) { toast('原站关注按钮尚未就绪，请稍后再试'); return }
      nativeIntent = performance.now() + 7000; native.click()
      setTimeout(syncFollow, 800); setTimeout(syncFollow, 2500)
    }, { class: 'follow', 'aria-pressed': 'false', hidden: true })
    function syncFollow() {
      if (stale()) return
      const native = nativeFollow()
      follow.hidden = !native
      if (!native) return
      const following = /已关注|取消关注/.test(native.textContent)
      follow.setAttribute('aria-pressed', String(following)); follow.textContent = following ? '已关注' : '关注'
    }
    const followTimer = setInterval(syncFollow, 3000); disposers.push(() => clearInterval(followTimer))
    ;(async function loadRoom() {
      try {
        const room = await send('liveRoom', { room: r.room })
        if (stale()) return
        stamp('data')
        details.removeAttribute('aria-busy')
        const owner = spaceLink(room.uid)
        const ownerBits = [avatar(room.anchor.face, 'small'), h('p', { class: 'owner-name', text: room.anchor.name || '主播' })]
        const state = { live: '直播中', round: '轮播中', off: '未开播' }[room.status]
        details.replaceChildren(
          h('div', { class: 'owner-row top' }, [owner ? h('a', { class: 'owner-link', href: owner }, ownerBits) : h('div', { class: 'owner-link' }, ownerBits), follow]),
          h('h1', { class: 'video-title', text: room.title || '直播间' }),
          h('p', { class: 'stats' }, [h('span', { class: 'live-badge' + (room.status === 'live' ? ' on' : ''), text: state }),
            room.online ? h('span', { text: room.online + ' 人气' }) : null, room.area ? h('span', { text: room.area }) : null,
            room.followers ? h('span', { text: room.followers + ' 粉丝' }) : null]),
          ...(room.description ? [h('p', { class: 'description', 'data-clamped': '', text: room.description })] : []))
        syncFollow()
        if (room.status !== 'live') slot.querySelector('.slot-loading span:last-child')?.replaceChildren(state)
      } catch (error) {
        if (stale()) return
        details.removeAttribute('aria-busy')
        details.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => { details.replaceChildren(); loadRoom() }, { class: 'primary' }), button('返回原版', original)], true))
      }
    })()
    // Chat mirror: text only, newest at the bottom, capped.
    let source = null, chatObserver = null, pinned = true
    chat.addEventListener('scroll', () => { pinned = chat.scrollTop + chat.clientHeight >= chat.scrollHeight - 24 })
    const line = node => {
      const name = core.text(node.dataset.uname || node.querySelector('.user-name')?.textContent || '', 40).replace(/[:：]\s*$/, '').trim()
      const body = core.text(node.dataset.danmaku || node.querySelector('.danmaku-item-right')?.textContent || '', 200).trim()
      return body ? h('p', { class: 'chat-line' }, [name ? h('span', { class: 'chat-name', text: name + '：' }) : null, body]) : null
    }
    function mirror(nodes) {
      const rows = nodes.filter(node => node.nodeType === 1 && node.matches('.chat-item')).map(line).filter(Boolean)
      if (!rows.length) return
      chatEmpty.remove(); chat.append(...rows)
      while (chat.children.length > 150) chat.firstChild.remove()
      if (pinned) chat.scrollTop = chat.scrollHeight
    }
    function attachChat() {
      const list = document.querySelector('#chat-items')
      if (!list || list === source) return
      chatObserver?.disconnect(); source = list
      mirror([...list.children].slice(-60))
      chatObserver = new MutationObserver(records => mirror(records.flatMap(record => [...record.addedNodes])))
      chatObserver.observe(list, { childList: true })
    }
    const chatTimer = setInterval(attachChat, 2000); attachChat()
    const quietTimer = setTimeout(() => { if (chatEmpty.isConnected) chatEmpty.textContent = '暂时没有弹幕；原站可能要求登录后显示' }, 20000)
    disposers.push(() => clearTimeout(quietTimer))
    disposers.push(() => { clearInterval(chatTimer); chatObserver?.disconnect() })
    try {
      const root = await new Promise((resolve, reject) => {
        const find = () => document.querySelector('#live-player:has(video)')
        const found = find(); if (found) { resolve(found); return }
        const observer = new MutationObserver(() => { const node = find(); if (node) { clearTimeout(timer); observer.disconnect(); resolve(node) } })
        const timer = setTimeout(() => { observer.disconnect(); reject(new Error('直播播放器未能就绪，主播可能未开播，或可返回原版')) }, 20000)
        observer.observe(document.documentElement, { childList: true, subtree: true })
        disposers.push(() => { clearTimeout(timer); observer.disconnect() })
      })
      if (stale()) return
      player = root; mark(player, 'data-pb-bili-player')
      slot.replaceChildren()
      touch = touchPlayer({ live: true }); disposers.push(() => { touch?.dispose(); touch = null })
      activate(); stamp('player')
    } catch (error) {
      if (stale()) return
      slot.replaceChildren(stateView('circle-alert', error.message, [button('返回原版', original)], true))
      activate()
    }
  }
  // Uploader page: runs on the real space page (hidden beneath), so the
  // follow button can drive the site's own; data comes from the worker.
  async function space(r) {
    const token = epoch, mid = r.mid
    const scroll = h('div', { class: 'scroll page space' })
    main.replaceChildren(scroll)
    const stale = () => !current() || token !== epoch
    // Most specific first: the outer wrapper has no click handler.
    const nativeFollow = () => ['.space-head-follow .space-follow-btn', '.space-head-follow .follow-btn', '.space-head-follow']
      .map(selector => document.querySelector(selector)).find(Boolean)
    const follow = button('关注', () => {
      const native = nativeFollow()
      if (!native) { toast('原站关注按钮尚未就绪，请稍后再试'); return }
      nativeIntent = performance.now() + 7000; native.click()
      setTimeout(syncFollow, 800); setTimeout(syncFollow, 2500)
    }, { class: 'follow', 'aria-pressed': 'false' })
    const syncFollow = () => {
      if (stale()) return
      const native = nativeFollow()
      follow.hidden = !native
      if (!native) return
      const following = /已关注|已互粉/.test(native.textContent)
      follow.setAttribute('aria-pressed', String(following)); follow.textContent = following ? '已关注' : '关注'
    }
    const followTimer = setInterval(syncFollow, 3000); disposers.push(() => clearInterval(followTimer))
    // The page beneath is the real space page. Its own (signed) list
    // requests are relayed read-only by identity.js; the add-on drives the
    // site's own tabs, sort and pager and renders what the site received.
    const siteSeen = [], waiters = new Set()
    const receive = event => {
      let d; try { d = JSON.parse(event.detail) } catch (_) { return }
      if (!d || typeof d.path !== 'string' || String(d.mid) !== mid) return
      siteSeen.push(d); if (siteSeen.length > 12) siteSeen.shift()
      for (const waiter of [...waiters]) if (waiter.match(d)) { waiters.delete(waiter); waiter.resolve(d) }
    }
    document.addEventListener('pb-bili-site-data', receive); disposers.push(() => document.removeEventListener('pb-bili-site-data', receive))
    disposers.push(() => { for (const waiter of waiters) waiter.reject(new Error('页面已关闭')); waiters.clear() })
    document.dispatchEvent(new CustomEvent('pb-bili-site-data-request'))
    const pause = ms => new Promise(resolve => setTimeout(resolve, ms))
    const waitSite = (match, ms = 10000) => {
      const hit = siteSeen.findLast(match)
      if (hit) return Promise.resolve(hit)
      return new Promise((resolve, reject) => {
        const waiter = { match, resolve, reject }; waiters.add(waiter)
        setTimeout(() => { if (waiters.delete(waiter)) reject(new Error('原站列表未响应')) }, ms)
      })
    }
    const siteControl = (selector, label) => [...document.querySelectorAll(selector)].find(node => node.textContent.trim().startsWith(label))
    async function siteTab(label, ready) {
      if (document.querySelector(ready)) return
      for (let i = 0; i < 40 && !siteControl('a.nav-tab__item', label); i++) await pause(250)
      const tab = siteControl('a.nav-tab__item', label)
      if (!tab) throw new Error('原站页面尚未就绪')
      tab.click()
      for (let i = 0; i < 40 && !document.querySelector(ready); i++) await pause(250)
    }
    const orderLabels = { pubdate: '最新发布', click: '最多播放' }
    async function siteVideos(order, pn) {
      const match = d => d.path.endsWith('/arc/search') && (d.order || 'pubdate') === order && Number(d.pn || 1) === pn
      const cached = siteSeen.findLast(match)
      if (cached) return cached
      const result = waitSite(match)
      result.catch(() => {})
      await siteTab('投稿', '.radio-filter__item')
      const active = document.querySelector('.radio-filter__item--active')
      if (!active?.textContent.trim().startsWith(orderLabels[order])) siteControl('.radio-filter__item', orderLabels[order])?.click()
      else if (pn > 1) {
        const pager = [...document.querySelectorAll('.vui_pagenation--btn')]
        ;(pager.find(node => node.textContent.trim() === String(pn)) || pager.find(node => node.textContent.trim() === '下一页'))?.click()
      }
      return result
    }
    const head = h('section', { class: 'space-head', 'aria-busy': 'true' }, [h('span', { class: 'avatar large' }),
      h('div', { class: 'space-info' }, [h('div', { class: 'line title' }), h('div', { class: 'line short' })])])
    const tabs = h('div', { class: 'side-tabs space-tabs', role: 'tablist', 'aria-label': 'UP 主内容' })
    const panel = h('div', { class: 'space-panel' })
    scroll.append(head, tabs, panel)
    activate()
    ;(async function loadProfile() {
      try {
        const p = await send('spaceProfile', { mid })
        if (stale()) return
        stamp('data')
        const stat = (label, value) => h('span', {}, [h('b', { text: value || '0' }), ' ' + label])
        head.removeAttribute('aria-busy')
        head.replaceChildren(avatar(p.face, 'large'), h('div', { class: 'space-info' }, [
          h('h1', { class: 'space-name', text: p.name || 'UP 主' }),
          p.official ? h('p', { class: 'quiet space-official', text: p.official }) : null,
          p.sign ? h('p', { class: 'space-sign', text: p.sign }) : null,
          h('p', { class: 'space-stats' }, [stat('粉丝', p.fans), stat('关注', p.following), stat('投稿', p.videos)])]), follow)
        syncFollow()
      } catch (error) {
        if (stale()) return
        head.removeAttribute('aria-busy')
        head.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => loadProfile(), { class: 'primary' }), button('返回原版', original)], true))
      }
    })()
    let panelSerial = 0
    const observe = (target, action) => {
      const io = new IntersectionObserver(entries => { if (entries.some(e => e.isIntersecting)) action() }, { root: scroll, rootMargin: '200px' })
      io.observe(target); disposers.push(() => io.disconnect())
    }
    // A paged grid of videos that loads the next page near the bottom.
    function pagedVideos(fetchPage, emptyText) {
      const serial = panelSerial, grid = h('div', { class: 'grid' }, skeletonCards(6)), status = h('div', { class: 'status', role: 'status' })
      const more = button('加载更多', () => next(), { class: 'more' }); more.hidden = true
      let page = 1, busy = false, done = false
      const seen = new Set()
      async function next() {
        if (busy || done || stale() || serial !== panelSerial) return
        busy = true; more.disabled = true
        try {
          const data = await fetchPage(page)
          if (stale() || serial !== panelSerial) return
          grid.querySelectorAll('.skeleton').forEach(node => node.remove())
          let added = 0
          for (const card of data.cards || []) if (!seen.has(card.bvid)) { seen.add(card.bvid); grid.append(renderCard(card)); added++ }
          page++
          done = !added || (data.total > 0 && seen.size >= data.total)
          more.hidden = done; more.textContent = '加载更多'
          if (!seen.size) status.replaceChildren(stateView('circle-play', emptyText))
          else { status.className = 'status'; status.textContent = done ? '没有更多了' : '' }
        } catch (error) {
          if (stale() || serial !== panelSerial) return
          grid.querySelectorAll('.skeleton').forEach(node => node.remove())
          if (seen.size) { status.className = 'status error'; status.textContent = error.message; more.textContent = '重试'; more.hidden = false }
          else status.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => { status.replaceChildren(); next() }, { class: 'primary' }), button('返回原版', original)], true))
        } finally { busy = false; more.disabled = false }
      }
      observe(more, () => { if (!more.hidden && seen.size && more.textContent !== '重试') next() })
      next()
      return [grid, status, more]
    }
    function videosTab() {
      let order = 'pubdate'
      const sort = h('div', { class: 'chips filters', role: 'group', 'aria-label': '投稿排序' })
      const body = h('div')
      const render = () => {
        panelSerial++
        let source = 'site'
        body.replaceChildren(...pagedVideos(async page => {
          if (source === 'site') try { return core.spaceVideos((await siteVideos(order, page)).data) } catch (error) {
            if (page > 1 || !current()) throw error
            source = 'worker'
          }
          return send('spaceVideos', { mid, page, order })
        }, '还没有投稿视频'))
      }
      for (const [key, label] of [['pubdate', '最新发布'], ['click', '最多播放']]) {
        const chip = button(label, () => {
          if (order === key) return
          order = key; for (const child of sort.children) child.setAttribute('aria-pressed', String(child === chip)); render()
        }, { class: 'chip', 'aria-pressed': String(key === order) })
        sort.append(chip)
      }
      panel.replaceChildren(sort, body); render()
    }
    function listsTab() {
      const serial = ++panelSerial
      const grid = h('div', { class: 'grid' }, skeletonCards(3)), status = h('div', { class: 'status', role: 'status' })
      panel.replaceChildren(grid, status)
      ;(async function loadLists() {
        try {
          const lists = []
          for (let page = 1; page <= 5; page++) {
            const data = await send('spaceLists', { mid, page })
            if (stale() || serial !== panelSerial) return
            lists.push(...data.lists)
            if (!data.lists.length || lists.length >= data.total) break
          }
          grid.replaceChildren(...lists.map(list => {
            const cover = h('div', { class: 'cover' })
            if (list.picture) cover.append(h('img', { src: list.picture, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
            cover.append(h('div', { class: 'cover-meta' }, [h('span', { text: list.kind === 'season' ? '合集' : '系列' }), h('span', { text: list.total ? list.total + ' 个视频' : '' })]))
            const card = h('button', { type: 'button', class: 'card collection', 'aria-label': list.name }, [cover, h('p', { class: 'card-title', text: list.name })])
            card.addEventListener('click', () => openList(list))
            return card
          }))
          if (!lists.length) status.replaceChildren(stateView('circle-play', '还没有合集或系列'))
        } catch (error) {
          if (stale() || serial !== panelSerial) return
          grid.replaceChildren()
          status.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => listsTab(), { class: 'primary' }), button('返回原版', original)], true))
        }
      })()
    }
    function openList(list) {
      panelSerial++
      const back = button('', () => { listsTab(); scroll.scrollTop = Math.min(scroll.scrollTop, tabs.offsetTop) }, { class: 'list-back', 'aria-label': '返回合集列表' })
      back.replaceChildren(icon('chevron-left'), h('span', { text: '合集' }))
      const title = h('header', { class: 'list-head' }, [back, h('h2', { text: list.name })])
      panel.replaceChildren(title, ...pagedVideos(page => send('spaceListVideos', { mid, kind: list.kind, id: list.id, page }), '这个合集还没有视频'))
      if (scroll.scrollTop > tabs.offsetTop) scroll.scrollTop = tabs.offsetTop
    }
    function renderDynamic(d, nested = false) {
      const card = h('article', { class: 'dyn' + (nested ? ' nested' : '') })
      card.append(h('header', { class: 'dyn-head' }, [nested ? null : avatar(d.face, 'small'),
        h('div', {}, [h('p', { class: 'dyn-author', text: (nested ? '@' : '') + (d.author || '') }), nested ? null : h('p', { class: 'quiet', text: d.time })])]))
      if (d.title) card.append(h('p', { class: 'dyn-title', text: d.title }))
      if (d.text) card.append(h('p', { class: 'dyn-text', 'data-clamped': '', text: d.text }))
      if (d.video) card.append(renderRelated(d.video))
      if (d.images.length) {
        const pics = h(d.link ? 'a' : 'div', { class: 'dyn-images', ...(d.link ? { href: d.link.url } : {}) })
        for (const src of d.images) pics.append(h('img', { src, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
        card.append(pics)
      }
      if (d.forward) card.append(renderDynamic(d.forward, true))
      if (d.link && !d.images.length && !d.video) card.append(h('a', { class: 'text-button dyn-link', href: d.link.url, text: d.link.label }))
      if (!nested) card.append(h('footer', { class: 'dyn-stats' }, [h('span', {}, [icon('share-2'), d.stats.forward || '转发']),
        h('span', {}, [icon('message-square'), d.stats.comment || '评论']), h('span', {}, [icon('thumbs-up'), d.stats.like || '点赞'])]))
      return card
    }
    function dynamicTab() {
      const serial = ++panelSerial
      const list = h('div', { class: 'dyn-list' }), status = h('div', { class: 'status', role: 'status' }, [message('正在加载动态')])
      const more = button('加载更多', () => next(), { class: 'more' }); more.hidden = true
      panel.replaceChildren(list, status, more)
      let offset = '', busy = false, done = false, retried = false
      const seen = new Set()
      async function next() {
        if (busy || done || stale() || serial !== panelSerial) return
        busy = true; more.disabled = true
        try {
          let data
          if (!offset && !retried) try {
            const first = waitSite(d => d.path.endsWith('/feed/space') && !d.offset); first.catch(() => {})
            await siteTab('动态', '.bili-dyn-list'); data = core.dynamics((await first).data)
          } catch (_) { if (!current()) return }
          data ||= await send('spaceDynamics', { mid, offset })
          if (!offset) retried = true
          if (stale() || serial !== panelSerial) return
          for (const d of data.items) if (!seen.has(d.id)) { seen.add(d.id); list.append(renderDynamic(d)) }
          offset = data.offset; done = !data.more || !offset
          more.hidden = done; more.textContent = '加载更多'
          // The site sometimes answers an empty first page; a retry asks again.
          if (!seen.size) status.replaceChildren(stateView('message-square', '暂时没有获取到动态', [button('重试', () => { status.replaceChildren(); next() }, { class: 'primary' })]))
          else { status.className = 'status'; status.textContent = done ? '没有更多了' : '' }
        } catch (error) {
          if (stale() || serial !== panelSerial) return
          if (seen.size) { status.className = 'status error'; status.textContent = error.message; more.textContent = '重试'; more.hidden = false }
          else status.replaceChildren(stateView('circle-alert', error.message, [button('重试', () => { status.replaceChildren(); next() }, { class: 'primary' }), button('返回原版', original)], true))
        } finally { busy = false; more.disabled = false }
      }
      observe(more, () => { if (!more.hidden && seen.size && more.textContent !== '重试') next() })
      next()
    }
    const show = key => {
      for (const child of tabs.children) child.setAttribute('aria-selected', String(child.dataset.tab === key))
      const path = 'https://space.bilibili.com/' + mid + (key === 'dynamic' ? '/dynamic' : key === 'lists' ? '/lists' : '')
      if (!appMode && core.canonical(location.href) !== path) history.replaceState(history.state, '', path)
      if (scroll.scrollTop > tabs.offsetTop) scroll.scrollTop = tabs.offsetTop
      if (key === 'lists') listsTab(); else if (key === 'dynamic') dynamicTab(); else videosTab()
    }
    for (const [key, label] of [['video', '投稿'], ['lists', '合集'], ['dynamic', '动态']]) {
      const tab = h('button', { type: 'button', class: 'side-tab', role: 'tab', 'data-tab': key, 'aria-selected': 'false', text: label })
      tab.addEventListener('click', () => { if (tab.getAttribute('aria-selected') !== 'true') show(key) })
      tabs.append(tab)
    }
    show(r.tab)
  }
  // Login: the site's own login form stays (hidden) beneath; the add-on shows
  // its QR code, tabs and fields, forwards typing and taps to it, and lifts
  // the site's captcha above. Nothing is read back, stored or sent elsewhere.
  async function login(r) {
    const token = epoch, stale = () => !current() || token !== epoch
    const site = selector => document.querySelector(selector)
    const press = node => {
      if (!node) { toast('原站登录表单尚未就绪，请稍后再试'); return }
      nativeIntent = performance.now() + 7000; node.click()
    }
    const valueSetter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set
    const fill = (input, value) => {
      if (!input || input.value === value) return
      valueSetter.call(input, value)
      input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }))
    }
    const qrImage = h('img', { class: 'login-qr-img', alt: '登录二维码' })
    const qrState = h('p', { class: 'login-qr-state', role: 'status' })
    const qrRefresh = button('刷新二维码', () => {
      const box = site('.login-scan__qrcode')
      press([...(box?.querySelectorAll('*') || [])].reverse().find(n => /刷新/.test(n.textContent)) || box)
    }, { class: 'pill', hidden: true })
    const qrBox = h('div', { class: 'login-qr', 'aria-busy': 'true' }, [qrImage, qrState])
    const tabs = h('div', { class: 'chips small login-tabs', role: 'tablist', 'aria-label': '登录方式' })
    const form = h('div', { class: 'login-form' })
    const siteSubmit = () => site('.main__right .btn_wp .btn_primary') || site('.main__right .btn_primary')
    const submit = button('登录', () => press(siteSubmit()), { class: 'primary login-submit' })
    const note = h('p', { class: 'quiet login-note' })
    const body = h('div', { class: 'login-body' }, [
      h('section', { class: 'card-group login-scan', 'aria-label': '扫码登录' }, [qrBox, h('div', { class: 'login-scan-text' }, [
        h('p', { class: 'setting-title', text: '扫码登录' }), h('p', { class: 'quiet', text: '用哔哩哔哩手机客户端扫码，并在手机上确认' }), qrRefresh])]),
      h('section', { class: 'card-group login-fields', 'aria-label': '账号登录' }, [tabs, form, submit])])
    const page = h('div', { class: 'scroll page' }, [h('div', { class: 'login' }, [
      h('div', { class: 'topline' }, [h('h1', { text: '登录哔哩哔哩' }), button('取消', () => location.assign(r.back), { class: 'pill' })]),
      body, note])])
    main.replaceChildren(page)
    activate()
    const ready = await new Promise(resolve => {
      if (site('.login__main')) { resolve(true); return }
      const timer = setTimeout(() => { observer.disconnect(); resolve(false) }, 20000)
      const observer = new MutationObserver(() => { if (site('.login__main')) { clearTimeout(timer); observer.disconnect(); resolve(true) } })
      observer.observe(document.documentElement, { childList: true, subtree: true })
      disposers.push(() => { clearTimeout(timer); observer.disconnect() })
    })
    if (stale()) return
    if (!ready) {
      body.replaceChildren(stateView('circle-alert', '原站登录页没有加载出来', [button('重试', () => location.reload(), { class: 'primary' }), button('返回原版', original)], true))
      return
    }
    stamp('data')
    let structure = ''
    const sync = () => {
      if (stale()) return
      // QR code: the site's own image (a data: URL) or canvas, as it refreshes.
      const box = site('.login-scan__qrcode'), image = box?.querySelector('img'), canvas = box?.querySelector('canvas')
      let source = image?.currentSrc || image?.src || ''
      if (!source && canvas) try { source = canvas.toDataURL('image/png') } catch (_) {}
      if (/^data:image\/(png|jpeg|gif|webp);base64,/.test(source) || core.picture(source)) {
        if (qrImage.getAttribute('src') !== source) qrImage.src = source
        qrBox.removeAttribute('aria-busy')
      }
      const overlay = core.text(box?.innerText || '', 80).replace(/\s+/g, ' ').trim()
      qrState.textContent = overlay; qrBox.toggleAttribute('data-overlay', !!overlay)
      qrRefresh.hidden = !/失效|过期|刷新/.test(overlay)
      // Tabs (password / SMS).
      const siteTabs = [...document.querySelectorAll('.main__right .tabs_wp > div')].filter(n => n.textContent.trim())
      const formRoot = site('.main__right .tab__form')
      const items = formRoot ? [...formRoot.querySelectorAll('.form__item')].filter(item => item.querySelector('input')) : []
      const key = siteTabs.map(n => n.textContent.trim()).join('|') + '#' + items.map(item => { const i = item.querySelector('input'); return i.type + ':' + i.placeholder }).join('|')
      if (key !== structure) {
        structure = key
        tabs.replaceChildren(...siteTabs.map((tab, index) => button(core.text(tab.textContent, 12).trim(), () => {
          press([...document.querySelectorAll('.main__right .tabs_wp > div')].filter(n => n.textContent.trim())[index])
        }, { class: 'chip', role: 'tab' })))
        form.replaceChildren(...items.map((item, index) => {
          const source = item.querySelector('input')
          const label = [...item.children].find(n => !n.querySelector('input') && n.tagName !== 'INPUT' && !n.classList.contains('clickable') && n.textContent.trim())
          const hint = source.placeholder || ''
          const phone = /手机/.test(hint), code = /验证码/.test(hint)
          const field = h('input', { class: 'login-input', type: source.type === 'password' ? 'password' : phone ? 'tel' : 'text', placeholder: core.text(hint, 40),
            autocomplete: source.type === 'password' ? 'current-password' : phone ? 'tel' : code ? 'one-time-code' : 'username', 'data-index': index,
            inputmode: phone || code ? 'numeric' : null, maxlength: 64, 'aria-label': core.text(label?.textContent || hint, 20).trim() })
          field.value = source.value
          const siteInput = () => site('.main__right .tab__form')?.querySelectorAll('.form__item input')[index]
          field.addEventListener('input', () => fill(siteInput(), field.value))
          field.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); press(siteSubmit()) } })
          const actions = [...item.querySelectorAll('.clickable')].filter(n => !/忘记/.test(n.textContent) && n.textContent.trim()).map((node, which) =>
            button(core.text(node.textContent, 16).trim(), () => {
              const target = site('.main__right .tab__form')?.querySelectorAll('.form__item')[index]?.querySelectorAll('.clickable')
              press([...(target || [])].filter(n => !/忘记/.test(n.textContent) && n.textContent.trim())[which])
            }, { class: 'pill login-action', 'data-action': which }))
          const labelText = core.text(label?.textContent || '', 8).replace(/\s+/g, '')
          return h('div', { class: 'login-field' }, [labelText ? h('span', { class: 'login-label', text: labelText }) : null, field, ...actions])
        }))
      }
      siteTabs.forEach((tab, index) => tabs.children[index]?.setAttribute('aria-pressed', String(tab.classList.contains('tab_active'))))
      // Live state: countdowns on "get code", values the site changed, button state.
      items.forEach((item, index) => {
        const field = form.querySelector(`.login-input[data-index="${index}"]`), source = item.querySelector('input')
        if (field && shadow.activeElement !== field && field.value !== source.value) field.value = source.value
        const actions = [...item.querySelectorAll('.clickable')].filter(n => !/忘记/.test(n.textContent) && n.textContent.trim())
        field?.parentElement.querySelectorAll('.login-action').forEach((node, which) => { if (actions[which]) node.textContent = core.text(actions[which].textContent, 16).trim() })
      })
      const primary = siteSubmit()
      submit.textContent = core.text(primary?.textContent || '登录', 12).trim() || '登录'
      submit.toggleAttribute('data-waiting', !!primary?.classList.contains('disabled'))
      note.textContent = ['账号、密码和验证码直接填入 B 站官方登录页，插件不保存也不上传。',
        core.text(site('.login-protocol')?.innerText || '', 200).replace(/\s+/g, ' ').trim()].filter(Boolean).join(' ')
    }
    // Site messages (wrong code, too many attempts, ...) become add-on toasts.
    let lastMessage = ''
    const messages = records => {
      for (const record of records) for (const node of record.addedNodes) {
        if (node.nodeType !== 1 || host?.contains(node)) continue
        const hit = node.matches('[class*="toast"], [class*="message"], [class*="Message"]') ? node : node.querySelector?.('[class*="toast"], [class*="message"], [class*="Message"]')
        const text = core.text(hit?.textContent || '', 80).trim()
        if (text.length > 1 && text !== lastMessage) { lastMessage = text; toast(text, 3500); setTimeout(() => { if (lastMessage === text) lastMessage = '' }, 4000) }
      }
    }
    let queued = 0
    const observer = new MutationObserver(records => {
      messages(records)
      if (!queued) queued = requestAnimationFrame(() => { queued = 0; sync() })
    })
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, characterData: true, attributeFilter: ['class', 'src', 'style'] })
    disposers.push(() => { observer.disconnect(); cancelAnimationFrame(queued) })
    sync()
  }
  // Profile editor over the site's own setting page: the same requests the
  // page makes (/x/member/web/update and /x/member/web/face/update), from this
  // origin with its cookies and csrf token. Nothing is stored by the add-on.
  async function profile(r) {
    const token = epoch, stale = () => !current() || token !== epoch
    const control = new AbortController(); disposers.push(() => control.abort())
    const csrf = () => (/(?:^|;\s*)bili_jct=([^;]+)/.exec(document.cookie) || [])[1] || ''
    async function api(path, init = {}) {
      const response = await fetch('https://api.bilibili.com' + path, { credentials: 'include', cache: 'no-store', signal: control.signal, ...init })
      if (!response.ok) throw new Error('B 站服务返回 HTTP ' + response.status)
      return response.json()
    }
    const accountHome = link('https://account.bilibili.com/account/home')
    const tabs = h('div', { class: 'chips small', role: 'tablist', 'aria-label': '编辑内容' })
    const body = h('div', { class: 'profile-edit-body' }, [h('div', { class: 'card-group' }, [h('div', { class: 'line' }), h('div', { class: 'line short' }), h('div', { class: 'line' })])])
    const page = h('div', { class: 'scroll page' }, [h('div', { class: 'profile-edit' }, [
      h('div', { class: 'topline' }, [h('h1', { text: '编辑资料' }), h('a', { class: 'pill button-link', href: accountHome, text: '完成' })]), tabs, body])])
    main.replaceChildren(page)
    activate()
    let account, message, nav
    try {
      ;[account, message, nav] = await Promise.all([api('/x/member/web/account'), api('/x/member/uname/update/message').catch(() => null),
        api('/x/web-interface/nav').catch(() => null)])
    } catch (error) {
      if (stale()) return
      body.replaceChildren(stateView('circle-alert', '资料没有加载出来：' + error.message, [button('重试', () => location.reload(), { class: 'primary' })], true)); return
    }
    if (stale()) return
    if (account?.code === -101 || !csrf()) {
      body.replaceChildren(stateView('user-round', '登录后编辑资料', [h('a', { class: 'primary button-link', href: core.loginURL(location.href), text: '登录' })])); return
    }
    if (account?.code !== 0) {
      body.replaceChildren(stateView('circle-alert', core.text(account?.message, 80) || 'B 站请求未成功（' + account?.code + '）', [button('重试', () => location.reload(), { class: 'primary' })], true)); return
    }
    stamp('data')
    let form = core.profileForm(account.data, message?.code === 0 ? message.data : null)
    const original = () => h('a', { class: 'setting-row link', href: location.origin + location.pathname + '?pb_bili_original=1' }, [h('div', {}, [
      h('p', { class: 'setting-title', text: '在原版页面修改' }), h('p', { class: 'quiet', text: '需要身份验证等情况时使用，左下角导航可随时回来' })]), icon('external-link')])
    const field = (label, control, extra) => h('label', { class: 'login-field profile-field' }, [h('span', { class: 'login-label', text: label }), control, extra])
    // ---- Basic information ----
    const info = h('div', { class: 'profile-edit-info' })
    function renderInfo() {
      const uname = h('input', { class: 'login-input', value: form.uname, maxlength: 16, autocomplete: 'nickname', disabled: !form.rename.allow && !form.nickFree })
      const sign = h('textarea', { class: 'login-input profile-sign', rows: 2, placeholder: '设置你的签名' })
      sign.value = form.sign
      let sex = form.sex
      const sexes = h('div', { class: 'chips small', role: 'radiogroup', 'aria-label': '性别' }, ['男', '女', '保密'].map(value =>
        button(value, event => { sex = value; for (const node of sexes.children) node.setAttribute('aria-pressed', String(node === event.currentTarget)) },
          { class: 'chip', 'aria-pressed': String(value === sex) })))
      const yesterday = new Date(Date.now() - 864e5), pad = n => String(n).padStart(2, '0')
      const birthday = h('input', { class: 'login-input', type: 'date', min: '1900-01-01',
        max: yesterday.getFullYear() + '-' + pad(yesterday.getMonth() + 1) + '-' + pad(yesterday.getDate()), value: form.birthday === '0000-00-00' ? '' : form.birthday })
      const hint = form.nickFree ? '新注册未设置昵称的用户，可免硬币设置一次昵称' : form.rename.hint || (form.rename.allow ? '' : '当前不能修改昵称')
      const status = h('p', { class: 'quiet profile-status', role: 'status' })
      const actions = h('div', { class: 'profile-actions' })
      const save = button('保存', () => submit(), { class: 'primary' })
      actions.append(save)
      async function submit(confirmed = false, name) {
        if (name) uname.value = name
        let params
        try { params = core.profileUpdate({ uname: uname.value, sign: sign.value, sex, birthday: birthday.value || form.birthday }) }
        catch (error) { status.textContent = error.message; status.classList.add('error'); return }
        status.textContent = ''; status.classList.remove('error')
        if (params.uname !== form.uname && !confirmed && !name) {
          if (form.rename.needPhone) {
            actions.replaceChildren(h('div', { class: 'profile-confirm' }, [h('p', { text: '根据社区规则，修改昵称需要先绑定手机号' }), h('div', { class: 'chips' }, [
              button('取消', () => actions.replaceChildren(save), { class: 'pill' }),
              form.rename.bind ? h('a', { class: 'primary button-link', href: form.rename.bind, text: '前往绑定手机' }) : null])]))
            return
          }
          actions.replaceChildren(h('div', { class: 'profile-confirm' }, [h('p', {}, ['本次修改昵称为 ', h('b', { text: params.uname })]),
            form.rename.confirm ? h('p', { class: 'quiet', text: form.rename.confirm }) : null,
            h('div', { class: 'chips' }, [button('取消', () => actions.replaceChildren(save), { class: 'pill' }),
              button('确认修改', () => { actions.replaceChildren(save); submit(true) }, { class: 'primary' })])]))
          return
        }
        save.disabled = true; save.textContent = '正在保存'
        try {
          const result = await api('/x/member/web/update', { method: 'POST', body: new URLSearchParams({ ...params, csrf: csrf() }) })
          if (stale()) return
          if (result?.code === 0 && result.data?.code === 40014) {
            const names = (Array.isArray(result.data.name_list) ? result.data.name_list : []).map(n => core.text(n, 16).trim()).filter(Boolean).slice(0, 6)
            actions.replaceChildren(h('div', { class: 'profile-confirm' }, [h('p', { text: '昵称已被占用' + (names.length ? '，可以改用：' : '') }),
              h('div', { class: 'chips' }, [...names.map(n => button(n, () => { actions.replaceChildren(save); submit(true, n) }, { class: 'chip' })),
                button('不使用', () => actions.replaceChildren(save), { class: 'pill' })])]))
            return
          }
          if (result?.code === 0) {
            toast('资料已保存')
            const [fresh, note] = await Promise.all([api('/x/member/web/account').catch(() => null), api('/x/member/uname/update/message').catch(() => null)])
            if (stale()) return
            if (fresh?.code === 0) form = core.profileForm(fresh.data, note?.code === 0 ? note.data : null)
            renderInfo(); return
          }
          if (result?.code === -101) { location.assign(core.loginURL(location.href)); return }
          status.textContent = [61001, 61002].includes(result?.code) ? '需要先完成身份验证，请在原版页面修改' : core.text(result?.message, 120) || '保存未成功（' + result?.code + '）'
          status.classList.add('error')
        } catch (error) { if (!stale()) { status.textContent = '保存未成功：' + error.message; status.classList.add('error') } }
        finally { save.disabled = false; save.textContent = '保存' }
      }
      info.replaceChildren(h('div', { class: 'card-group profile-fields' }, [
        field('昵称', uname), hint ? h('p', { class: 'quiet profile-hint', text: hint }) : null,
        form.mid ? field('UID', h('span', { class: 'profile-value', text: form.mid })) : null,
        field('签名', sign),
        h('div', { class: 'login-field profile-field' }, [h('span', { class: 'login-label', text: '性别' }), sexes]),
        field('生日', birthday), status, actions]), h('div', { class: 'card-group links' }, [original()]))
    }
    // ---- Avatar ----
    const face = h('div', { class: 'profile-edit-face' })
    function renderFace() {
      const faceRow = h('div', { class: 'profile-row' }, [avatar(nav?.data?.face, 'large'), h('div', {}, [h('p', { class: 'setting-title', text: '当前头像' }),
        h('p', { class: 'quiet', text: '支持 JPG、PNG，上传后裁成正方形，不超过 2 MB' })])])
      const input = h('input', { type: 'file', accept: 'image/png,image/jpeg', hidden: true })
      const choose = button('选择图片', () => input.click(), { class: 'primary' })
      const preview = h('canvas', { class: 'avatar-crop', width: 240, height: 240, 'aria-label': '拖动调整头像位置' })
      const zoom = h('input', { class: 'avatar-zoom', type: 'range', min: 1, max: 4, step: 0.01, value: 1, 'aria-label': '缩放' })
      const upload = button('上传头像', () => uploadFace(), { class: 'primary' })
      const status = h('p', { class: 'quiet profile-status', role: 'status' })
      const editor = h('div', { class: 'avatar-editor', hidden: true }, [preview, h('div', { class: 'avatar-tools' }, [
        h('label', { class: 'login-field profile-field' }, [h('span', { class: 'login-label', text: '缩放' }), zoom]),
        h('p', { class: 'quiet', text: '拖动图片调整位置' }), h('div', { class: 'chips' }, [button('重新选择', () => input.click(), { class: 'pill' }), upload])])])
      let bitmap = null, x = 0, y = 0
      const crop = () => core.avatarCrop(bitmap.width, bitmap.height, Number(zoom.value), x, y)
      function draw() {
        if (!bitmap) return
        const c = crop(), g = preview.getContext('2d')
        g.fillStyle = '#fff'; g.fillRect(0, 0, preview.width, preview.height)
        g.drawImage(bitmap, c.sx, c.sy, c.side, c.side, 0, 0, preview.width, preview.height)
      }
      input.addEventListener('change', async () => {
        const file = input.files?.[0]; input.value = ''
        if (!file) return
        status.classList.remove('error')
        if (!/^image\/(png|jpeg)$/.test(file.type)) { status.textContent = '请选择 JPG 或 PNG 图片'; status.classList.add('error'); return }
        try { bitmap?.close?.(); bitmap = await createImageBitmap(file) } catch (_) { status.textContent = '图片无法读取'; status.classList.add('error'); return }
        if (stale()) return
        x = 0; y = 0; zoom.value = 1; editor.hidden = false; choose.hidden = true; status.textContent = ''; draw()
      })
      zoom.addEventListener('input', draw)
      let drag = null
      preview.addEventListener('pointerdown', event => { if (!bitmap) return; preview.setPointerCapture(event.pointerId); drag = { px: event.clientX, py: event.clientY, x, y } })
      preview.addEventListener('pointermove', event => {
        if (!drag || !bitmap) return
        const c = crop(), scale = preview.getBoundingClientRect().width / c.side
        const spanX = (bitmap.width - c.side) / 2, spanY = (bitmap.height - c.side) / 2
        if (spanX > 0) x = Math.max(-1, Math.min(1, drag.x - (event.clientX - drag.px) / scale / spanX))
        if (spanY > 0) y = Math.max(-1, Math.min(1, drag.y - (event.clientY - drag.py) / scale / spanY))
        draw()
      })
      for (const type of ['pointerup', 'pointercancel']) preview.addEventListener(type, () => { drag = null })
      async function uploadFace() {
        if (!bitmap) return
        const c = crop(), out = document.createElement('canvas'); out.width = out.height = c.size
        const g = out.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.size, c.size)
        g.drawImage(bitmap, c.sx, c.sy, c.side, c.side, 0, 0, c.size, c.size)
        let blob = null
        for (const quality of [0.9, 0.8, 0.65]) {
          blob = await new Promise(resolve => out.toBlob(resolve, 'image/jpeg', quality))
          if (blob && blob.size <= 2 * 1024 * 1024) break
        }
        if (!blob || blob.size > 2 * 1024 * 1024) { status.textContent = '头像大小不能超过 2 MB'; status.classList.add('error'); return }
        const data = new FormData(); data.append('dopost', 'save'); data.append('DisplayRank', '10000'); data.append('face', blob, 'face.jpg')
        upload.disabled = true; upload.textContent = '正在上传'; status.classList.remove('error'); status.textContent = ''
        try {
          const result = await api('/x/member/web/face/update?csrf=' + encodeURIComponent(csrf()), { method: 'POST', body: data })
          if (stale()) return
          if (result?.code === 0) {
            toast('头像已更新'); bitmap.close?.(); bitmap = null; editor.hidden = true; choose.hidden = false
            const fresh = await api('/x/web-interface/nav').catch(() => null)
            if (stale()) return
            if (fresh?.code === 0) { nav = fresh; faceRow.firstChild.replaceWith(avatar(fresh.data?.face, 'large')) }
            status.textContent = '新头像可能需要审核后才对其他人显示'
            return
          }
          if (result?.code === -101) { location.assign(core.loginURL(location.href)); return }
          status.textContent = { 40012: '头像格式错误', 40013: '头像大小不能超过 2 MB', 61001: '需要先完成身份验证，请在原版页面上传', 61002: '需要先完成身份验证，请在原版页面上传' }[result?.code] ||
            core.text(result?.message, 120) || '上传未成功（' + result?.code + '）'
          status.classList.add('error')
        } catch (error) { if (!stale()) { status.textContent = '上传未成功：' + error.message; status.classList.add('error') } }
        finally { upload.disabled = false; upload.textContent = '上传头像' }
      }
      disposers.push(() => bitmap?.close?.())
      face.replaceChildren(h('div', { class: 'card-group profile-fields' }, [faceRow, h('div', { class: 'chips' }, [choose]), input, editor, status]),
        h('div', { class: 'card-group links' }, [original()]))
    }
    renderInfo(); renderFace()
    let tab = r.tab === 'face' ? 'face' : 'info'
    const show = which => {
      tab = which; body.replaceChildren(which === 'face' ? face : info)
      for (const node of tabs.children) node.setAttribute('aria-pressed', String(node.dataset.tab === which))
    }
    tabs.replaceChildren(button('基本资料', () => show('info'), { class: 'chip', role: 'tab', 'data-tab': 'info' }),
      button('头像', () => show('face'), { class: 'chip', role: 'tab', 'data-tab': 'face' }))
    show(tab)
  }
  function settingRow(title, detail, control) {
    return h('div', { class: 'setting-row' }, [h('div', {}, [h('p', { class: 'setting-title', text: title }), detail ? h('p', { class: 'quiet', text: detail }) : null]), control])
  }
  async function account(kind) {
    const page = h('div', { class: 'scroll page' }), section = h('div', { class: 'profile' })
    page.append(section); main.replaceChildren(page)
    section.append(h('h1', { text: kind === 'settings' ? '插件设置' : kind === 'account' ? '账号中心' : '我' }))
    if (kind === 'account') {
      section.append(h('div', { class: 'card-group' }, [h('div', { class: 'profile-row' }, [h('span', { class: 'avatar large skeleton' }),
        h('div', {}, [h('div', { class: 'line' }), h('div', { class: 'line short' })])])]))
      activate()
      const original = h('div', { class: 'card-group links' }, [
        h('a', { class: 'setting-row link', href: 'https://account.bilibili.com/account/home?pb_bili_original=1' }, [h('div', {}, [h('p', { class: 'setting-title', text: '安全和其他设置' }),
          h('p', { class: 'quiet', text: '在原版账号中心完成，左下角导航可随时回来' })]), icon('external-link')])])
      try {
        const data = await send('accountHome'); if (!current()) return
        section.replaceChildren(section.firstChild)
        if (!data.loggedIn) {
          section.append(stateView('user-round', '登录后查看账号信息', [h('a', { class: 'primary button-link', href: link(core.loginURL('https://account.bilibili.com/account/home')), text: '登录' })]))
          return
        }
        const badges = h('p', { class: 'account-badges' }, [h('span', { class: 'level-badge', text: 'Lv' + data.level }), data.vip ? h('span', { class: 'vip-badge', text: data.vip }) : null,
          data.mid ? h('span', { class: 'quiet', text: 'UID ' + data.mid }) : null])
        const exp = data.exp != null ? h('div', { class: 'exp' }, [
          h('div', { class: 'exp-bar', role: 'progressbar', 'aria-label': '经验', 'aria-valuemin': 0, 'aria-valuemax': data.nextExp || data.exp, 'aria-valuenow': data.exp },
            [h('span', { style: '--exp:' + (data.nextExp ? Math.min(100, data.exp / data.nextExp * 100).toFixed(1) : 100) + '%' })]),
          h('p', { class: 'quiet', text: data.nextExp ? '经验 ' + data.exp + ' / ' + data.nextExp : '经验 ' + data.exp + '（已满级）' })]) : null
        const profile = h('div', { class: 'card-group' }, [h('div', { class: 'profile-row' }, [avatar(data.picture, 'large'),
          h('div', {}, [h('h2', { class: 'account-name', text: data.name }), badges, exp])])])
        const stat = (value, label, href) => {
          const bits = [h('b', { text: value || '0' }), h('span', { text: label })]
          return href ? h('a', { class: 'account-stat', href }, bits) : h('div', { class: 'account-stat' }, bits)
        }
        const space = data.mid ? 'https://space.bilibili.com/' + data.mid : ''
        const stats = h('div', { class: 'card-group account-stats' }, [stat(data.following, '关注'), stat(data.followers, '粉丝'),
          stat(data.dynamics, '动态', space ? space + '/dynamic' : ''), stat(data.coins, '硬币'), stat(data.bcoins, 'B币')])
        const tasks = data.tasks.length ? h('div', { class: 'card-group' }, [h('p', { class: 'group-title', text: '今日经验' }),
          ...data.tasks.map(task => h('div', { class: 'setting-row task' + (task.done ? ' done' : '') }, [h('p', { class: 'setting-title', text: task.name }),
            h('span', { class: 'task-state', text: task.done ? '已完成' : task.detail })]))]) : null
        const binds = h('div', { class: 'card-group' }, [h('p', { class: 'group-title', text: '账号绑定' }),
          settingRow('手机号', null, h('span', { class: 'task-state' + (data.phone ? ' ok' : ''), text: data.phone ? '已绑定' : '未绑定' })),
          settingRow('邮箱', null, h('span', { class: 'task-state' + (data.email ? ' ok' : ''), text: data.email ? '已绑定' : '未绑定' }))])
        const links = h('div', { class: 'card-group links' }, [
          h('a', { class: 'setting-row link', href: link('https://account.bilibili.com/account/setting') }, [h('p', { class: 'setting-title', text: '编辑资料' }), icon('chevron-left', 'flip')]),
          h('a', { class: 'setting-row link', href: link('https://account.bilibili.com/account/face/upload') }, [h('p', { class: 'setting-title', text: '更换头像' }), icon('chevron-left', 'flip')]),
          ...(space ? [h('a', { class: 'setting-row link', href: space }, [h('p', { class: 'setting-title', text: '我的空间' }), icon('chevron-left', 'flip')])] : []),
          ...original.children])
        section.append(...[profile, stats, tasks, binds, links].filter(Boolean))
      } catch (error) {
        if (!current()) return
        section.replaceChildren(section.firstChild, stateView('circle-alert', error.message, [button('重试', () => location.reload(), { class: 'primary' })], true), original)
      }
      return
    }
    if (kind === 'me') {
      const card = h('div', { class: 'card-group' }, [h('div', { class: 'profile-row' }, [h('span', { class: 'avatar large skeleton' }),
        h('div', {}, [h('div', { class: 'line' }), h('div', { class: 'line short' })])])])
      section.append(card)
      try {
        const data = await send('account'); if (!current()) return
        const row = h('div', { class: 'profile-row' }, [avatar(data.picture, 'large'), h('div', {}, [h('h2', { text: data.loggedIn ? data.name : '尚未登录' }),
          h('p', { class: 'quiet', text: '使用 B 站网页的账号状态' })])])
        card.replaceChildren(row)
        section.append(h('div', { class: 'card-group links' }, [
          data.loggedIn ? h('a', { class: 'setting-row link', href: link('https://account.bilibili.com/account/home') },
            [h('p', { class: 'setting-title', text: '账号中心' }), icon('chevron-left', 'flip')])
            : h('a', { class: 'setting-row link', href: core.loginURL('https://www.bilibili.com/?pb_bili_view=me') },
              [h('p', { class: 'setting-title', text: '登录' }), icon('chevron-left', 'flip')]),
          ...(data.space ? [h('a', { class: 'setting-row link', href: data.space }, [h('p', { class: 'setting-title', text: '打开个人空间（原版）' }), icon('external-link')])] : []),
        ]))
      } catch (error) { card.replaceChildren(stateView('circle-alert', error.message, [], true)) }
    } else {
      const clear = button('清除', async () => { settings.recent = []; await chrome.storage.local.set({ recent: [] }).catch(() => {}); clear.disabled = true; clear.textContent = '已清除' },
        { class: 'pill', disabled: !settings.recent.length })
      section.append(h('div', { class: 'card-group' }, [
        settingRow('返回原版', '关闭精简界面，回到原版网页；原版页面右下角可重新启用', button('返回原版', original, { class: 'pill danger' })),
        settingRow('搜索记录', settings.recent.length ? '已保存 ' + settings.recent.length + ' 条，仅存在本机' : '仅存在本机', clear)]),
      h('div', { class: 'card-group about' }, [h('p', { class: 'setting-title', text: 'Pb Bilibili ' + chrome.runtime.getManifest().version }),
        h('p', { class: 'quiet', text: '非哔哩哔哩官方扩展。不改变账号的播放权限与清晰度；收藏、历史和关注列表尚未接入。' })]))
    }
    activate()
  }
  function cleanup() {
    if (disposed) return
    disposed = true; epoch++; abort()
    firstListing = null; document.documentElement.removeAttribute('data-pb-bili-preparing')
    resize?.disconnect(); watcher?.disconnect()
    for (const dispose of disposers.splice(0)) dispose()
    cancelAnimationFrame(frame); clearTimeout(pendingScan)
    removeEventListener('resize', scheduleViewport); visualViewport?.removeEventListener('resize', scheduleViewport)
    document.removeEventListener('fullscreenchange', fullscreenChanged)
    for (const node of tagged) { for (const attribute of ['data-pb-bili-hidden', 'data-pb-bili-ancestor', 'data-pb-bili-player', 'data-pb-bili-dialog']) node.removeAttribute(attribute); if (node.hasAttribute('data-pb-bili-fit')) { node.removeAttribute('data-pb-bili-fit'); node.style.removeProperty('zoom') } }
    tagged.clear(); document.documentElement.removeAttribute('data-pb-bili-active'); document.documentElement.removeAttribute('data-pb-bili-fullscreen')
    for (const key of ['x', 'y', 'w', 'h']) document.documentElement.style.removeProperty('--pb-player-' + key)
    host?.remove(); recovery?.remove()
    document.dispatchEvent(new CustomEvent('pb-bili-restore-identity'))
  }
  async function start() {
    stamp('script')
    const assets = loadAssets()
    const stored = readSettings()
    if (!appMode && core.sitePage(initialRoute.kind)) document.documentElement.setAttribute('data-pb-bili-preparing', '')
    const r = core.route(siteAddress())
    // The list request does not wait for styles or the document: start it now.
    if (appMode && r.kind === 'home' || appMode && r.kind === 'search' && r.keyword) {
      const keyword = r.keyword || '', order = r.order || 'totalrank', type = r.type || 'video'
      firstListing = { key: JSON.stringify([r.kind, keyword, order, type]),
        promise: send(r.kind, { page: 1, keyword, order, type }).then(data => ({ data }), error => ({ error })) }
    }
    settings = await stored
    if (!current()) return
    // The static ruleset normally redirects home/search before the site
    // loads. If it did not (ruleset not active yet), open the light page
    // directly; it is a web-accessible resource for these sites.
    if (!appMode && !core.sitePage(r.kind) && settings.enabled) {
      const key = 'pb-bili-light-redirect', now = Date.now()
      if (now - Number(sessionStorage.getItem(key) || 0) < 10000) throw new Error('独立页面重复跳转，已停止重试，可返回原版')
      sessionStorage.setItem(key, String(now)); location.replace(core.lightURL(siteAddress(), appDocument)); return
    }
    const documentReady = document.readyState === 'loading' ? new Promise(resolve => {
      const ready = () => resolve()
      document.addEventListener('DOMContentLoaded', ready, { once: true })
      disposers.push(() => document.removeEventListener('DOMContentLoaded', ready))
    }) : Promise.resolve()
    if (!settings.enabled) {
      document.documentElement.removeAttribute('data-pb-bili-preparing')
      await documentReady
      if (!current()) return
      document.dispatchEvent(new CustomEvent('pb-bili-restore-identity'))
      if (appMode) { location.replace(siteAddress()); return }
      recovery = h('aside', { id: 'pb-bili-recovery' }, [button('启用 Pb Bilibili', async () => {
        await send('setEnabled', { enabled: true }); try { sessionStorage.removeItem('pb-bili-original') } catch (_) {}; location.reload()
      }, { class: 'primary' })]); document.body.append(recovery); return
    }
    if (!appMode) try {
      if (sessionStorage.getItem('pb-bili-original') === '1') {
        sessionStorage.removeItem('pb-bili-original'); location.reload(); return
      }
    } catch (_) {}
    if (!appMode) {
      let identity
      const receive = event => { try { identity = JSON.parse(event.detail) } catch (_) {} }
      document.addEventListener('pb-bili-identity', receive)
      document.dispatchEvent(new CustomEvent('pb-bili-identity-request')); document.removeEventListener('pb-bili-identity', receive)
      if (!identity?.desktop || identity.mobile !== false) throw new Error('本站桌面身份未生效，请刷新或返回原版')
      const target = core.canonical(location.href)
      if (target && new URL(target).hostname !== location.hostname) {
        const stamp = Date.now(), key = 'pb-bili-route-at'
        const previous = Number(sessionStorage.getItem(key) || 0)
        if (stamp - previous < 10000) throw new Error('站点重复切换桌面／移动版，已停止自动跳转')
        sessionStorage.setItem(key, String(stamp)); location.replace(target); return
      }
    }
    if (appMode) document.title = (r.kind === 'search' ? core.text(r.keyword, 100).replace(/\s+/g, ' ').trim() || '搜索' :
      { home: '主页', me: '我', settings: '插件设置', account: '账号中心' }[r.kind]) + ' - Pb Bilibili'
    // Keep the site's parser/hydration intact: the add-on host is mounted at
    // once (under <html> if <body> is not parsed yet) and covers the original
    // page while it keeps loading beneath it.
    const loaded = await assets
    if (!current()) return
    sheet = new CSSStyleSheet(); sheet.replaceSync(loaded.css); icons = loaded.icons
    // shell() may replace its content, but not this one per-document sheet.
    shell(['login', 'account', 'profile'].includes(r.kind) ? 'me' : r.kind); shadow.adoptedStyleSheets = [sheet]
    host.style.visibility = ''
    document.documentElement.removeAttribute('data-pb-bili-preparing')
    stamp('shell')
    scheduleViewport()
    addEventListener('resize', scheduleViewport); visualViewport?.addEventListener('resize', scheduleViewport)
    // The window width can settle later without a resize event inside the
    // page (the inner size is unchanged): re-check the geometry often while
    // starting, then once a second. viewport() only writes on a change.
    for (const delay of [100, 300, 700, 1500, 3000]) { const timer = setTimeout(scheduleViewport, delay); disposers.push(() => clearTimeout(timer)) }
    const geometryTimer = setInterval(scheduleViewport, 1000); disposers.push(() => clearInterval(geometryTimer))
    for (const event of ['focus', 'pageshow', 'orientationchange']) { addEventListener(event, scheduleViewport); disposers.push(() => removeEventListener(event, scheduleViewport)) }
    document.addEventListener('visibilitychange', scheduleViewport); disposers.push(() => document.removeEventListener('visibilitychange', scheduleViewport))
    document.addEventListener('fullscreenchange', fullscreenChanged)
    if (r.kind === 'home' || r.kind === 'search') await listing(r)
    else if (r.kind === 'video') await watch(r)
    else if (r.kind === 'space') await space(r)
    else if (r.kind === 'live') await live(r)
    else if (r.kind === 'opus') await reader(r)
    else if (r.kind === 'bangumi') await bangumi(r)
    else if (r.kind === 'login') await login(r)
    else if (r.kind === 'profile') await profile(r)
    else await account(r.kind)
  }
  // Touches on the original site (outside the add-on) count as user intent
  // for a dialog that follows them.
  const intent = event => { if (host && !event.composedPath().some(node => node === host || node?.id === 'pb-bili-touch')) nativeIntent = performance.now() }
  document.addEventListener('pointerdown', intent, true); disposers.push(() => document.removeEventListener('pointerdown', intent, true))
  addEventListener('pagehide', () => { if (player) player.querySelectorAll('video').forEach(v => v.pause()); cleanup() }, { once: true })
  addEventListener('pageshow', event => { if (event.persisted && ownedOnce) location.reload() })
  document.addEventListener('pb-bili-history', () => { if (current()) location.reload() })
  if (appMode) {
    const back = () => { if (current()) location.reload() }
    addEventListener('popstate', back); disposers.push(() => removeEventListener('popstate', back))
  }
  start().catch(error => { if (!current()) return; cleanup(); notify(error.message) })
})()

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
  let request = 0, epoch = 1, disposed = false, host, shadow, main, app, bootstrap, player = null
  let resize, watcher, playerWatcher, frame = 0, pendingScan = 0, recovery
  let ownedOnce = false
  let sheet, fullscreenTarget = null, closeFullscreen = null
  let appGeometry = '', playerGeometry = '', fullState = false
  let firstListing = null
  const tagged = new Set()
  const disposers = []
  const nativeDialogs = '.bili-mini-login, .bili-mini-mask, .bili-mini-login-wrapper, [role="dialog"][aria-modal="true"], iframe[src^="https://passport.bilibili.com/"]'
  const current = () => !disposed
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
  const icon = name => h('img', { class: 'icon', src: chrome.runtime.getURL('icons/' + name + '.svg'), alt: '', 'aria-hidden': 'true' })
  const button = (label, action, attributes = {}) => h('button', { type: 'button', text: label, onclick: action, ...attributes })
  const message = (value, error = false) => h('p', { class: 'status' + (error ? ' error' : ''), role: error ? 'alert' : 'status', text: value })
  async function send(op, fields = {}) {
    const result = await chrome.runtime.sendMessage({ op, owner, id: String(++request), ...fields })
    if (!result?.ok) throw new Error(result?.error || '扩展连接不可用，请刷新页面')
    return result.data
  }
  function abort() { chrome.runtime.sendMessage({ op: 'cancel', owner, id: String(request) }).catch(() => {}) }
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
    recovery = h('aside', { id: 'pb-bili-recovery', role: 'alert' }, [h('p', { text: value }),
      ...(retry ? [button('重试', () => { recovery.remove(); retry() })] : []), button('返回原版', original)])
    ;(document.body || document.documentElement).append(recovery)
  }
  function mark(element, attribute) { element.setAttribute(attribute, ''); tagged.add(element) }
  function hideOriginal() {
    if (!document.body || !host) return
    for (const node of tagged) if (!node.isConnected) tagged.delete(node)
    const path = new Set()
    if (player?.isConnected) for (let node = player; node && node !== document.body; node = node.parentElement) path.add(node)
    let parent = document.body
    for (let depth = 0; depth < 30 && parent; depth++) {
      let next = null
      for (const child of parent.children) {
        if (child === host || child === recovery || child.id === 'pb-bili-recovery') continue
        if (path.has(child)) { child.removeAttribute('data-pb-bili-hidden'); next = child }
        else if (child.matches(nativeDialogs) || child.querySelector(nativeDialogs)) child.removeAttribute('data-pb-bili-hidden')
        else mark(child, 'data-pb-bili-hidden')
      }
      if (!next || next === player) break
      mark(next, 'data-pb-bili-ancestor'); parent = next
    }
  }
  function viewport() {
    if (!app) return
    // Native windows bounds are unzoomed DIP; innerWidth includes page zoom.
    // Compensate only desktop shrink, never undo a user's magnifying zoom.
    const native = Number(window.outerWidth) || Number(bootstrap?.bounds?.width)
    const factor = native >= 200 && native <= 5000 ? Math.min(4, Math.max(1, innerWidth / native)) : 1
    const height = (visualViewport?.height || innerHeight) / factor
    const geometry = factor + ':' + height
    if (appGeometry !== geometry) {
      appGeometry = geometry; app.style.zoom = factor
      app.style.height = height + 'px'; app.style.setProperty('--view-height', height + 'px')
    }
    if (player && document.fullscreenElement == null && !player.matches('.bpx-state-web') && !player.querySelector('.bpx-state-web')) {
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
  function nativeFullscreen() {
    const full = !!document.fullscreenElement || !!player?.matches('.bpx-state-web') || !!player?.querySelector('.bpx-state-web')
    if (fullState !== full) {
      fullState = full; document.documentElement.toggleAttribute('data-pb-bili-fullscreen', full)
      playerGeometry = ''; scheduleViewport()
    }
    const target = full ? document.fullscreenElement || player?.querySelector('.bpx-state-web') || player : null
    if (target === fullscreenTarget) return
    closeFullscreen?.(); closeFullscreen = null; fullscreenTarget = null
    if (target && player && (target.contains(player) || player.contains(target)) && target.tagName !== 'VIDEO') {
      fullscreenTarget = target; closeFullscreen = touchFullscreen(target)
    }
  }
  function activate() {
    recovery?.remove(); recovery = null
    host.style.visibility = ''
    ownedOnce = true
    document.documentElement.setAttribute('data-pb-bili-active', '')
    hideOriginal(); scheduleViewport()
    if (appMode) return
    if (!watcher) {
      watcher = new MutationObserver(records => {
        if (!current() || pendingScan || records.every(r => player?.contains(r.target))) return
        pendingScan = setTimeout(() => {
          pendingScan = 0
          if (!current()) return
          if (player && !player.isConnected) { cleanup(); notify('官方播放器已更换，请刷新页面后重试'); return }
          const dialog = [...document.querySelectorAll(nativeDialogs)].find(node => {
            const box = node.getBoundingClientRect(), style = getComputedStyle(node)
            return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none'
          })
          if (dialog) { cleanup(); notify('已显示 B 站原生弹窗，完成后刷新可恢复精简界面'); return }
          hideOriginal()
        }, 150)
      })
      watcher.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style'] })
    }
  }
  function shell(kind) {
    if (!host) {
      host = h('div', { id: 'pb-bili-host' }); host.style.visibility = 'hidden'; shadow = host.attachShadow({ mode: 'open' })
      // The original player sees retargeted Shadow DOM events as a DIV and
      // otherwise treats slider arrows/Space as its global video shortcuts.
      for (const event of ['keydown', 'keyup', 'keypress']) shadow.addEventListener(event, e => e.stopPropagation())
      document.body.append(host)
    }
    shadow.replaceChildren()
    const nav = h('nav', { class: 'nav', 'aria-label': '主导航' })
    for (const [key, label, image, url] of [
      ['home', '主页', 'house', 'https://www.bilibili.com/'],
      ['search', '搜索', 'search', 'https://search.bilibili.com/all?keyword='],
      ['me', '我', 'user-round', 'https://www.bilibili.com/?pb_bili_view=me'],
    ]) nav.append(h('a', { class: 'nav-link', href: link(url), 'aria-current': kind === key ? 'page' : null }, [icon(image), h('span', { text: label })]))
    nav.append(h('div', { class: 'nav-spacer' }), h('a', { class: 'nav-link', href: link('https://www.bilibili.com/?pb_bili_view=settings'), 'aria-current': kind === 'settings' ? 'page' : null }, [icon('settings'), h('span', { text: '设置' })]),
      h('a', { class: 'nav-link', href: '#', onclick: event => { event.preventDefault(); original() } }, [icon('external-link'), h('span', { text: '原版' })]))
    main = h('main', { class: 'main' }); app = h('div', { id: 'app' }, [nav, main]); shadow.append(app)
    appGeometry = ''
    resize?.disconnect(); resize = new ResizeObserver(scheduleViewport); resize.observe(app)
    return main
  }
  function renderCard(data) {
    const cover = h('div', { class: 'cover' })
    if (data.picture) cover.append(h('img', { src: data.picture, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer' }))
    if (data.duration) cover.append(h('span', { class: 'badge', text: data.duration }))
    return h('a', { class: 'card', href: link(data.url), title: data.title }, [cover,
      h('p', { class: 'card-title', text: data.title }), h('p', { class: 'card-meta', text: [data.owner, data.views && data.views + '播放'].filter(Boolean).join(' · ') })])
  }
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
  async function listing(r) {
    const parent = shell(r.kind), scroll = h('div', { class: 'scroll page' }), grid = h('div', { class: 'grid' })
    parent.append(scroll)
    const status = message('正在加载'), more = button('加载更多', () => load(false), { class: 'more' })
    let page = 1, loading = false, serial = 0, seen = new Set(), keyword = r.keyword || '', order = r.order || 'totalrank'
    const token = epoch
    if (r.kind === 'search') {
      const input = h('input', { type: 'search', value: keyword, placeholder: '搜索视频', 'aria-label': '搜索视频', maxlength: '100', enterkeyhint: 'search' })
      const form = h('form', { class: 'search-form', onsubmit: event => {
        event.preventDefault(); const value = input.value.trim()
        if (!value) { input.focus(); return }
        keyword = value; r.keyword = value
        const url = new URL(siteAddress()); url.searchParams.set('keyword', keyword); url.searchParams.set('order', order)
        history.pushState({}, '', appMode ? link(url.href) : url.href); document.title = keyword + ' - Pb Bilibili'; input.blur(); load(true)
      } }, [input, h('button', { type: 'submit', class: 'primary', text: '搜索' })])
      const filters = h('div', { class: 'filters', 'aria-label': '排序' })
      for (const [key, label] of [['totalrank', '综合'], ['click', '播放量'], ['pubdate', '最新']]) {
        const item = button(label, () => {
          order = key
          for (const child of filters.children) child.setAttribute('aria-pressed', String(child === item))
          const url = new URL(siteAddress()); url.searchParams.set('order', order)
          history.replaceState({}, '', appMode ? link(url.href) : url.href); load(true)
        }, { 'aria-pressed': String(key === order) })
        filters.append(item)
      }
      scroll.append(form, filters)
    } else scroll.append(h('header', { class: 'topline' }, [h('h1', { text: '发现视频' }), button('换一批', () => load(true))]))
    scroll.append(grid, status, more)
    if (appMode || r.kind !== 'home') activate()
    const nextBatch = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting) && grid.children.length && !more.hidden && more.textContent !== '重试') load(false)
    }, { root: scroll, rootMargin: '100px' })
    nextBatch.observe(more); disposers.push(() => nextBatch.disconnect())
    let serverListing = false
    async function load(reset) {
      if ((loading && !reset) || !current() || token !== epoch) return
      const call = ++serial
      if (loading && reset) abort()
      if (r.kind === 'search' && !keyword) { status.textContent = '输入关键词开始搜索'; more.hidden = true; activate(); return }
      loading = true; more.disabled = true; status.textContent = '正在加载'; status.className = 'status'
      if (reset) { page = 1; serverListing = false; seen = new Set(); grid.replaceChildren(); scroll.scrollTop = 0 }
      try {
        let data, rows, apiError, dataSource = 'api'
        if (!serverListing) {
          try {
            if (page === 1 && firstListing?.key === JSON.stringify([r.kind, keyword, order])) {
              const pending = firstListing; firstListing = null
              const result = await pending.promise
              if (result.error) throw result.error
              data = result.data
            } else data = await send(r.kind, { page, keyword, order })
            rows = core.cards(r.kind === 'home' ? data.item : data.result)
          } catch (error) { apiError = error }
        }
        if (!current() || token !== epoch || call !== serial) return
        if (appMode && (serverListing || page === 1 && apiError)) {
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
        grid.dataset.source = dataSource
        let added = 0
        for (const row of rows) if (!seen.has(row.bvid)) { seen.add(row.bvid); grid.append(renderCard(row)); added++ }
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
        status.textContent = added ? '' : seen.size ? '暂无更多视频' : '没有找到视频'
        more.hidden = !added; more.textContent = '加载更多'; page++; activate()
      } catch (error) {
        if (!current() || token !== epoch || call !== serial) return
        if (!seen.size) for (const row of originalCards()) { seen.add(row.bvid); grid.append(renderCard(row)) }
        status.textContent = error.message; status.className = 'status error'; more.textContent = '重试'; more.hidden = false
        if (seen.size) activate()
        else { status.replaceChildren(document.createTextNode(error.message + ' '), button('返回原版', original)); activate() }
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
      observer.observe(document.body, { childList: true, subtree: true })
    })
  }
  function renderComment(row, aid, replies = false) {
    const article = h('article', { class: 'comment' }, [h('p', { class: 'comment-name', text: core.text(row.member?.uname || '用户', 80) }),
      h('p', { class: 'comment-body', text: core.text(row.content?.message, 5000) })])
    const actions = h('div', { class: 'comment-actions' }, [h('span', { class: 'quiet', text: (core.count(row.like) || '0') + '赞' })])
    if (!replies && Number(row.rcount) > 0) {
      const region = h('div', { class: 'replies' }); let loaded = false, page = 1
      const load = button(core.count(row.rcount) + '条回复', async () => {
        if (loaded) { region.hidden = !region.hidden; return }
        load.disabled = true
        try {
          const token = epoch, data = await send('replies', { aid, root: String(row.rpid_str || row.rpid), page })
          if (!current() || epoch !== token) return
          for (const reply of data.replies || []) region.append(renderComment(reply, aid, true))
          loaded = true; load.textContent = '收起／展开回复'
          if ((data.page?.count || 0) > 10) region.append(h('p', { class: 'quiet', text: '仅展开前 10 条回复，更多请查看原版' }))
        } catch (error) { region.replaceChildren(message(error.message, true)) }
        finally { load.disabled = false }
      })
      actions.append(load); article.append(actions, region)
    } else article.append(actions)
    return article
  }
  function mediaTools(root, fullscreen = false) {
    const tool = h('div', { class: 'media-tools', 'aria-label': '视频控制' })
    let video, dragging = false, qualityTimer = 0, qualityKey = '', qualityNodes = []
    const valid = () => current() && root.isConnected && video?.isConnected && root.contains(video)
    const playIcon = icon('play'), muteIcon = icon('volume-2')
    const play = button('', () => {
      if (!valid()) return
      // Let the site's controller keep its own play intent during MSE source
      // replacement; calling only HTMLMediaElement.play() can be undone by it.
      const native = root.querySelector('.bpx-player-ctrl-play')
      if (native) { native.click(); return }
      if (video.paused) video.play().catch(error => notify('无法播放：' + error.message))
      else video.pause()
    }, { 'aria-label': '播放', title: '播放／暂停' }); play.append(playIcon)
    const seek = h('input', { class: 'media-seek', type: 'range', min: '0', max: '0', step: '.1', value: '0', 'aria-label': '播放进度' })
    const time = h('span', { class: 'media-time', text: '0:00' })
    seek.addEventListener('input', () => { dragging = true; time.textContent = core.duration(seek.value) })
    seek.addEventListener('change', () => {
      if (valid() && Number.isFinite(video.duration)) video.currentTime = Math.max(0, Math.min(video.duration, Number(seek.value)))
      dragging = false; sync()
    })
    const full = button('', () => {
      const native = root.querySelector('.bpx-player-ctrl-full')
      if (native) { native.click(); return }
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {})
      else (root.querySelector('.bpx-player-container') || root).requestFullscreen().catch(error => notify('无法进入全屏：' + error.message))
    }, { 'aria-label': fullscreen ? '退出全屏' : '全屏', title: fullscreen ? '退出全屏' : '全屏' }); full.append(icon('maximize'))
    const mute = button('', () => { if (valid()) { video.muted = !video.muted; sync() } }, { 'aria-label': '静音', title: '静音／恢复声音' }); mute.append(muteIcon)
    const speed = h('select', { 'aria-label': '播放速度' }, [0.5, 0.75, 1, 1.25, 1.5, 2].map(value => h('option', { value, text: value + '×', selected: value === 1 })))
    speed.addEventListener('change', () => { if (valid()) video.playbackRate = Number(speed.value) })
    const quality = h('select', { 'aria-label': '清晰度', title: '使用原站提供的画质选项' }, [h('option', { text: '清晰度' })])
    quality.disabled = true
    quality.addEventListener('change', () => {
      const node = qualityNodes[Number(quality.value)]
      if (node && current() && root.contains(node) && node.isConnected) node.click()
    })
    function syncQuality() {
      qualityTimer = 0
      if (!current()) return
      const nodes = [...root.querySelectorAll('.bpx-player-ctrl-quality-menu-item')].slice(0, 16)
      const names = nodes.map(n => core.text(n.textContent, 60).trim().replace(/\s+/g, ' '))
      const disabled = nodes.map(n => n.classList.contains('bpx-state-disabled') || n.getAttribute('aria-disabled') === 'true')
      const key = names.join('|') + disabled.join('|')
      const active = nodes.findIndex(n => n.classList.contains('bpx-state-active') || n.getAttribute('aria-selected') === 'true')
      qualityNodes = nodes
      if (key !== qualityKey) {
        qualityKey = key; quality.replaceChildren(...names.map((name, i) => h('option', { value: i, text: name,
          disabled: disabled[i] })))
        if (!names.length) quality.append(h('option', { text: '清晰度' }))
      }
      quality.disabled = !nodes.length
      if (active >= 0) quality.value = String(active)
    }
    const events = ['timeupdate', 'durationchange', 'play', 'pause', 'volumechange', 'ratechange', 'loadedmetadata']
    let lastPaused = null, lastMuted = null
    function sync() {
      if (!valid()) return
      if (lastPaused !== video.paused) {
        lastPaused = video.paused; play.setAttribute('aria-label', video.paused ? '播放' : '暂停')
        playIcon.src = chrome.runtime.getURL('icons/' + (video.paused ? 'play' : 'pause') + '.svg')
      }
      if (lastMuted !== video.muted) {
        lastMuted = video.muted; mute.setAttribute('aria-label', video.muted ? '恢复声音' : '静音')
        muteIcon.src = chrome.runtime.getURL('icons/' + (video.muted ? 'volume-x' : 'volume-2') + '.svg')
      }
      const duration = Number.isFinite(video.duration) ? video.duration : 0
      seek.max = String(duration); seek.disabled = !duration
      if (!dragging) { seek.value = String(video.currentTime); time.textContent = core.duration(video.currentTime) }
      speed.value = String(video.playbackRate)
    }
    function bind() {
      const next = root.querySelector('video')
      if (next !== video) {
        if (video) for (const event of events) video.removeEventListener(event, sync)
        video = next
        if (video) for (const event of events) video.addEventListener(event, sync)
        sync()
      }
      if (!qualityTimer) qualityTimer = setTimeout(syncQuality, 200)
    }
    const observer = new MutationObserver(records => {
      if (records.some(record => record.type === 'childList' && [...record.addedNodes, ...record.removedNodes].some(node =>
        node.nodeType === 1 && (node.matches('video, .bpx-player-ctrl-quality') || node.querySelector('video, .bpx-player-ctrl-quality'))) ||
        record.target.nodeType === 1 && record.target.closest('.bpx-player-ctrl-quality'))) bind()
    }); observer.observe(root, { childList: true, subtree: true,
      attributes: true, attributeFilter: ['class', 'aria-selected', 'aria-disabled'] })
    bind()
    const dispose = () => {
      observer.disconnect(); clearTimeout(qualityTimer)
      if (video) for (const event of events) video.removeEventListener(event, sync)
      video = null; qualityNodes = []
    }
    tool.append(h('div', { class: 'media-progress' }, [play, seek, time, full]), h('div', { class: 'media-options' }, [mute, speed, quality]))
    return { element: tool, dispose }
  }
  function touchFullscreen(target) {
    const overlay = h('div', { id: 'pb-bili-full-controls' })
    const root = overlay.attachShadow({ mode: 'open' }); root.adoptedStyleSheets = [sheet]
    const surface = button('', null, { class: 'full-surface', 'aria-label': '显示或隐藏播放控件' })
    const feedback = h('span', { class: 'full-feedback', role: 'status' })
    const controls = mediaTools(player, true)
    const group = h('div', { class: 'full-controls' }, [controls.element])
    root.append(surface, feedback, group); target.append(overlay)
    target.setAttribute('data-pb-bili-touch-fullscreen', '')
    let timer = 0, feedbackTimer = 0, contact = null, previousTap = null, drag = false
    const show = () => { overlay.removeAttribute('data-hidden'); arm() }
    function arm() {
      clearTimeout(timer)
      timer = setTimeout(() => {
        const focused = root.activeElement
        if (!player?.querySelector('video')?.paused && !drag && focused?.tagName !== 'SELECT' && !focused?.matches(':focus-visible')) overlay.setAttribute('data-hidden', '')
      }, 2800)
    }
    function cancel() { contact = null; previousTap = null; show() }
    surface.addEventListener('pointerdown', event => {
      event.stopPropagation()
      if (!event.isPrimary || contact) { cancel(); return }
      contact = { id: event.pointerId, x: event.clientX, y: event.clientY }
      surface.setPointerCapture(event.pointerId)
    })
    surface.addEventListener('pointerup', event => {
      event.stopPropagation()
      const start = contact; contact = null
      if (!start || start.id !== event.pointerId || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 12) { previousTap = null; return }
      const now = performance.now(), rect = target.getBoundingClientRect()
      const zone = event.clientX < rect.x + rect.width * .35 ? -1 : event.clientX > rect.x + rect.width * .65 ? 1 : 0
      const double = previousTap && now - previousTap.at <= 300 && zone && previousTap.zone === zone &&
        Math.hypot(event.clientX - previousTap.x, event.clientY - previousTap.y) <= 48
      if (double) {
        const video = player.querySelector('video')
        if (video && Number.isFinite(video.duration)) {
          video.currentTime = Math.max(0, Math.min(video.duration, video.currentTime + zone * 10))
          feedback.textContent = zone < 0 ? '后退 10 秒' : '前进 10 秒'
          clearTimeout(feedbackTimer); feedbackTimer = setTimeout(() => { feedback.textContent = '' }, 900)
        }
        previousTap = null; show()
      } else {
        previousTap = { at: now, x: event.clientX, y: event.clientY, zone }
        overlay.toggleAttribute('data-hidden'); arm()
      }
    })
    surface.addEventListener('pointercancel', cancel)
    surface.addEventListener('click', event => {
      event.stopPropagation(); event.preventDefault()
      if (event.detail === 0) { overlay.toggleAttribute('data-hidden'); arm() }
    })
    root.addEventListener('dblclick', event => { event.stopPropagation(); event.preventDefault() })
    for (const type of ['keydown', 'keyup', 'keypress']) root.addEventListener(type, event => event.stopPropagation())
    group.addEventListener('pointerdown', event => { drag = true; event.stopPropagation(); show() })
    root.addEventListener('pointerup', () => { drag = false; arm() })
    root.addEventListener('pointercancel', () => { drag = false; arm() })
    group.addEventListener('focusin', show); group.addEventListener('focusout', () => { drag = false; arm() })
    group.addEventListener('click', event => event.stopPropagation())
    const state = () => { if (player?.querySelector('video')?.paused) show(); else arm() }
    player.addEventListener('play', state, true); player.addEventListener('pause', state, true)
    arm()
    return () => {
      clearTimeout(timer); clearTimeout(feedbackTimer); controls.dispose(); contact = previousTap = null
      player?.removeEventListener('play', state, true); player?.removeEventListener('pause', state, true)
      target.removeAttribute('data-pb-bili-touch-fullscreen'); overlay.remove()
    }
  }
  async function watch(r) {
    const token = epoch
    const [root, data] = await Promise.all([waitPlayer(), send('details', { bvid: r.bvid })])
    if (!current() || token !== epoch) return
    player = root; mark(player, 'data-pb-bili-player')
    const area = shell('video'), slot = h('div', { class: 'player-slot', 'aria-label': 'B站官方播放器' })
    const details = h('section', { class: 'details' }, [h('h1', { class: 'video-title', text: core.text(data.title) }),
      h('p', { class: 'quiet', text: [core.text(data.owner?.name, 80), core.count(data.stat?.view) + '播放'].join(' · ') }),
      h('p', { class: 'description', text: core.text(data.desc, 16000) })])
    const parts = h('div', { class: 'parts', 'aria-label': '分集' })
    for (const part of (data.pages || []).slice(0, 1000)) parts.append(h('a', {
      href: 'https://www.bilibili.com/video/' + r.bvid + '/?p=' + part.page, class: 'part',
      'aria-current': part.page === r.part ? 'page' : null, text: 'P' + part.page + ' ' + core.text(part.part, 200),
    }))
    if (parts.children.length > 1) details.append(parts)
    const comments = h('section', { class: 'comments', 'data-mobile-hidden': '', 'aria-label': '评论区' })
    const select = h('select', { 'aria-label': '评论排序' }, [h('option', { value: 'hot', text: '热度' }), h('option', { value: 'time', text: '时间' })])
    const commentList = h('div', { class: 'comment-list' }), commentRows = h('div'), status = message('正在加载评论')
    let page = 1, busy = false
    const more = button('加载更多评论', () => load(false), { class: 'more' })
    comments.append(h('header', { class: 'comment-head' }, [h('h2', { text: '评论' }), select]), commentList)
    commentList.append(commentRows, status, more)
    async function load(reset) {
      if (busy || !current()) return
      busy = true; more.disabled = true; select.disabled = true
      if (reset) { page = 1; commentRows.replaceChildren(); commentList.scrollTop = 0 }
      try {
        const response = await send('comments', { aid: String(data.aid), page, order: select.value })
        if (!current() || token !== epoch) return
        const rows = response.replies || []
        for (const row of rows.slice(0, 20)) commentRows.append(renderComment(row, String(data.aid)))
        if (commentRows.children.length > 80) {
          const top = commentList.getBoundingClientRect().top
          const anchor = [...commentRows.children].find(node => node.getBoundingClientRect().bottom > top)
          const old = [...commentRows.children].slice(0, 20)
          const selection = shadow.getSelection?.() || document.getSelection()
          if (anchor && !old.includes(anchor) && !old.some(node => node.contains(shadow.activeElement) || node.contains(selection?.anchorNode) || node.contains(selection?.focusNode))) {
            const previous = anchor.getBoundingClientRect().top
            old.forEach(node => node.remove()); commentList.scrollTop += anchor.getBoundingClientRect().top - previous
          }
        }
        status.textContent = rows.length ? '' : page === 1 ? '暂无评论，或需要在原版完成登录' : '已显示全部评论'
        status.className = 'status'; more.hidden = rows.length < 10; page++
      } catch (error) { status.textContent = error.message; status.className = 'status error'; more.textContent = '重试评论' }
      finally { busy = false; more.disabled = false; select.disabled = false }
    }
    select.addEventListener('change', () => load(true))
    const tabs = h('div', { class: 'portrait-tabs' })
    for (const [key, label] of [['details', '详情'], ['comments', '评论']]) {
      const item = button(label, () => {
        details.toggleAttribute('data-mobile-hidden', key !== 'details'); comments.toggleAttribute('data-mobile-hidden', key !== 'comments')
        for (const child of tabs.children) child.setAttribute('aria-pressed', String(child === item))
        scheduleViewport()
      }, { 'aria-pressed': String(key === 'details') }); tabs.append(item)
    }
    const tools = mediaTools(player); disposers.push(tools.dispose)
    area.append(h('div', { class: 'watch' }, [h('div', { class: 'watch-left' }, [slot, tools.element, tabs, details]), comments]))
    resize.observe(slot)
    playerWatcher = new MutationObserver(records => {
      if (records.some(record => record.target === player || record.target.matches('.bpx-player-container'))) nativeFullscreen()
    }); playerWatcher.observe(player, { attributes: true, subtree: true, attributeFilter: ['class'] })
    activate(); await load(false)
  }
  async function account(kind) {
    const area = shell(kind), page = h('div', { class: 'scroll page' }), section = h('div', { class: 'profile' })
    page.append(section); area.append(page)
    section.append(h('h1', { text: kind === 'settings' ? '插件设置' : '我' }))
    if (kind === 'me') {
      const status = message('正在读取登录状态'); section.append(status)
      try {
        const data = await send('account'); if (!current()) return
        status.remove()
        const row = h('div', { class: 'profile-row' })
        if (data.picture) row.append(h('img', { class: 'avatar', src: data.picture, alt: '' }))
        row.append(h('div', {}, [h('h2', { text: data.loggedIn ? data.name : '尚未登录' }), h('p', { class: 'quiet', text: '使用 B 站网页的账号状态' })]))
        section.append(row, h('div', { class: 'account-links' }, [
          h('a', { href: 'https://passport.bilibili.com/login?gourl=' + encodeURIComponent('https://www.bilibili.com/?pb_bili_view=me'), text: data.loggedIn ? '官方账号页面' : '前往官方登录' }),
          ...(data.space ? [h('a', { href: data.space, text: '打开个人空间（原版）' })] : []),
        ]))
      } catch (error) { status.textContent = error.message; status.className = 'status error' }
    }
    section.append(h('section', { class: 'section settings-list' }, [
      h('h2', { text: 'Pb Bilibili' }), h('p', { class: 'quiet', text: '原型 0.1.0 · 非哔哩哔哩官方扩展' }),
      button('关闭精简界面，返回原版', original), h('p', { class: 'quiet', text: '不改变账号的播放权限与清晰度。收藏、历史和关注列表尚未接入。' }),
    ])); activate()
  }
  function cleanup() {
    if (disposed) return
    disposed = true; epoch++; abort()
    firstListing = null; document.documentElement.removeAttribute('data-pb-bili-preparing')
    closeFullscreen?.(); closeFullscreen = null; fullscreenTarget = null
    resize?.disconnect(); watcher?.disconnect(); playerWatcher?.disconnect()
    for (const dispose of disposers.splice(0)) dispose()
    cancelAnimationFrame(frame); clearTimeout(pendingScan)
    removeEventListener('resize', scheduleViewport); visualViewport?.removeEventListener('resize', scheduleViewport)
    document.removeEventListener('fullscreenchange', nativeFullscreen)
    for (const node of tagged) for (const attribute of ['data-pb-bili-hidden', 'data-pb-bili-ancestor', 'data-pb-bili-player']) node.removeAttribute(attribute)
    tagged.clear(); document.documentElement.removeAttribute('data-pb-bili-active'); document.documentElement.removeAttribute('data-pb-bili-fullscreen')
    for (const key of ['x', 'y', 'w', 'h']) document.documentElement.style.removeProperty('--pb-player-' + key)
    host?.remove(); recovery?.remove()
    document.dispatchEvent(new CustomEvent('pb-bili-restore-identity'))
  }
  async function start() {
    let earlySettings = null
    // A cold rule installation can race the first navigation. Replace that
    // document with our local page, never stop/rewrite the site's parser.
    if (!appMode && initialRoute.kind !== 'video') {
      earlySettings = await send('bootstrap')
      if (!current()) return
      if (earlySettings.enabled) {
        const key = 'pb-bili-light-redirect', now = Date.now()
        if (now - Number(sessionStorage.getItem(key) || 0) < 10000) throw new Error('独立页面重复跳转，已停止重试，可返回原版')
        sessionStorage.setItem(key, String(now)); location.replace(core.canonical(siteAddress())); return
      }
    }
    const documentReady = document.readyState === 'loading' ? new Promise(resolve => {
      const ready = () => resolve()
      document.addEventListener('DOMContentLoaded', ready, { once: true })
      disposers.push(() => document.removeEventListener('DOMContentLoaded', ready))
    }) : Promise.resolve()
    const bodyReady = document.body ? Promise.resolve() : new Promise(resolve => {
      const observer = new MutationObserver(() => { if (document.body) { observer.disconnect(); resolve() } })
      observer.observe(document.documentElement, { childList: true })
      disposers.push(() => observer.disconnect())
    })
    // Early home takeover grew the original homepage's retained DOM in A/B.
    // Keep its published ordering; search/other routes can prepare in parallel.
    const conservativeHome = !appMode && ['home', 'me', 'settings'].includes(initialRoute.kind)
    if (conservativeHome) { await documentReady; if (!current()) return }
    const settingsReady = earlySettings ? Promise.resolve(earlySettings) : send('bootstrap')
    const readCss = () => fetch(chrome.runtime.getURL('ui.css')).then(r => r.text())
    const [settings, css] = await Promise.all([settingsReady, conservativeHome ? settingsReady.then(readCss) : readCss(), bodyReady])
    if (!current()) return
    bootstrap = settings
    if (!bootstrap.enabled) {
      await documentReady
      if (!current()) return
      document.dispatchEvent(new CustomEvent('pb-bili-restore-identity'))
      if (appMode) { location.replace(siteAddress()); return }
      recovery = h('aside', { id: 'pb-bili-recovery' }, [button('启用 Pb Bilibili', async () => {
        await send('setEnabled', { enabled: true }); try { sessionStorage.removeItem('pb-bili-original') } catch (_) {}; location.reload()
      })]); document.body.append(recovery); return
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
    const r = core.route(siteAddress())
    if (appMode) document.title = (r.kind === 'search' ? core.text(r.keyword, 100).replace(/\s+/g, ' ').trim() || '搜索' :
      { home: '主页', me: '我', settings: '插件设置' }[r.kind]) + ' - Pb Bilibili'
    if (appMode && r.kind === 'home' || r.kind === 'search' && r.keyword) {
      const keyword = r.keyword || '', order = r.order || 'totalrank'
      firstListing = { key: JSON.stringify([r.kind, keyword, order]),
        promise: send(r.kind, { page: 1, keyword, order }).then(data => ({ data }), error => ({ error })) }
    }
    if (!conservativeHome) document.documentElement.setAttribute('data-pb-bili-preparing', '')
    // Keep the site's parser/hydration shape intact. Only data and addon CSS
    // are prefetched early; the visible app is mounted at the document boundary.
    await documentReady
    if (!current()) return
    sheet = new CSSStyleSheet(); sheet.replaceSync(css)
    // shell() may replace its content, but not this one per-document sheet.
    shell(r.kind); shadow.adoptedStyleSheets = [sheet]
    if (!conservativeHome) host.style.visibility = ''
    document.documentElement.removeAttribute('data-pb-bili-preparing')
    main.append(message(r.kind === 'video' ? '正在准备官方播放器' : '正在加载'))
    scheduleViewport()
    addEventListener('resize', scheduleViewport); visualViewport?.addEventListener('resize', scheduleViewport)
    document.addEventListener('fullscreenchange', nativeFullscreen)
    if (r.kind === 'home' || r.kind === 'search') await listing(r)
    else if (r.kind === 'video') await watch(r)
    else await account(r.kind)
  }
  addEventListener('pagehide', () => { if (player) player.querySelectorAll('video').forEach(v => v.pause()); cleanup() }, { once: true })
  addEventListener('pageshow', event => { if (event.persisted && ownedOnce) location.reload() })
  document.addEventListener('pb-bili-history', () => { if (current()) location.reload() })
  if (appMode) {
    const back = () => { if (current()) location.reload() }
    addEventListener('popstate', back); disposers.push(() => removeEventListener('popstate', back))
  }
  start().catch(error => { if (!current()) return; cleanup(); notify(error.message) })
})()

// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
(() => {
  'use strict'
  const core = PbDouyinCore, appURL = chrome.runtime.getURL('app.html')
  const local = core.ownPage(location.href, appURL)
  if (window.top !== window) return
  if (!local && !core.route(location.href)) {
    const release = () => document.dispatchEvent(new CustomEvent('pb-douyin-release'))
    chrome.runtime.sendMessage({ op: 'bootstrap' }).then(result => { if (!result?.ok || result.data.enabled === false) release() }, release)
    const change = (value, area) => { if (area === 'local' && value.enabled?.newValue === false) release() }
    chrome.storage.onChanged.addListener(change)
    addEventListener('pagehide', () => chrome.storage.onChanged.removeListener(change), { once: true })
    return
  }
  let live = true, enabled = false, host, shadow, app, main, sheet, player, video, zoneHost, fullHost, fullRoot
  let activeToken = new URL(location.href).searchParams.get('queue')
  let feed = [], source = core.canonical(location.href) || core.canonical('https://www.douyin.com/'), queueIndex = 0
  let frame = 0, observer, timer, warningTimer, handoff = false, revision = 0, dataSeq = 0, latest, videos
  const pending = new Set()
  let mediaOff = [], controls = [], switchButtons = [], hideTimer, gesture, invalidTouch = false, geometry = '', titleText, authorText, positionText, lastVolume = .5
  const pointers = new Set(), cleanups = [], marked = new Set(), ownedStyles = new Map()
  const dialogs = '[id^="login-full-panel-"], [data-e2e="login-dialog"], [role="dialog"][aria-modal="true"], .captcha_verify_container'
  const pageKey = () => location.pathname + location.search
  const active = (stamp, page) => live && stamp === revision && page === pageKey()
  const on = (target, name, fn, options) => { target.addEventListener(name, fn, options); return () => target.removeEventListener(name, fn, options) }
  const h = (tag, attrs = {}, children = []) => {
    const node = document.createElement(tag)
    for (const [key, value] of Object.entries(attrs)) {
      if (key === 'text') node.textContent = value
      else if (key.startsWith('on')) node.addEventListener(key.slice(2), value)
      else if (value !== false && value != null) node.setAttribute(key, value === true ? '' : String(value))
    }
    for (const child of [].concat(children)) if (child != null) node.append(typeof child === 'string' ? document.createTextNode(child) : child)
    return node
  }
  const icon = name => h('img', { class: 'icon', src: chrome.runtime.getURL('icons/' + name + '.svg'), alt: '', 'aria-hidden': true })
  const button = (label, action, attrs = {}) => h('button', { type: 'button', text: label, onclick: action, ...attrs })
  const tool = (label, name, action) => h('button', { type: 'button', 'aria-label': label, title: label, onclick: action }, [icon(name)])
  const send = async (op, fields = {}) => {
    const result = await chrome.runtime.sendMessage({ op, ...fields })
    if (!result?.ok) throw Error(result?.error || '扩展连接不可用，请刷新页面')
    return result.data
  }
  const status = value => h('p', { class: 'status', role: 'status', text: value })
  function isolate(root) {
    // Keep website-wide play/shortcut handlers away from our UI. Default
    // link navigation, editing and the browser's native IME still work.
    for (const event of ['click', 'dblclick', 'pointerdown', 'pointerup', 'pointercancel', 'keydown', 'keyup']) root.addEventListener(event, e => e.stopPropagation())
  }
  function notify(value, action, label = '重试') {
    document.getElementById('pb-douyin-recovery')?.remove()
    const box = h('aside', { id: 'pb-douyin-recovery', role: 'status' }, [h('span', { text: value }),
      ...(action ? [button(label, action)] : []), button('返回原版', () => original())])
    ;(document.body || document.documentElement).append(box)
  }
  function dialog() {
    if (document.title.includes('验证码')) return true
    for (const node of document.querySelectorAll(dialogs)) {
      const b = node.getBoundingClientRect()
      if (b.width <= 5 || b.height <= 5) continue
      const s = getComputedStyle(node)
      if (s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) !== 0) return true
    }
    return false
  }
  function mark(node, attribute) { node.setAttribute(attribute, ''); marked.add(node) }
  function ownStyle(node, name, value) {
    if (!node) return
    if (!ownedStyles.has(node)) ownedStyles.set(node, new Map())
    const values = ownedStyles.get(node)
    if (!values.has(name)) values.set(name, { before: node.style.getPropertyValue(name), priority: node.style.getPropertyPriority(name) })
    const entry = values.get(name)
    if (entry.value === value && node.style.getPropertyValue(name) === entry.applied && node.style.getPropertyPriority(name) === 'important') return
    node.style.setProperty(name, value, 'important')
    entry.value = value; entry.applied = node.style.getPropertyValue(name)
  }
  function restoreStyle(node) {
    const values = ownedStyles.get(node)
    if (!values) return
    for (const [name, entry] of values) if (node.style.getPropertyValue(name) === entry.applied && node.style.getPropertyPriority(name) === 'important') {
      if (entry.before) node.style.setProperty(name, entry.before, entry.priority); else node.style.removeProperty(name)
    }
    ownedStyles.delete(node)
  }
  function restoreNodes() {
    for (const node of marked) { node.removeAttribute('data-pb-douyin-hidden'); node.removeAttribute('data-pb-douyin-ancestor') }
    marked.clear(); player?.removeAttribute('data-pb-douyin-player')
    for (const node of ownedStyles.keys()) restoreStyle(node)
    for (const axis of ['x', 'y', 'w', 'h']) document.documentElement.style.removeProperty('--pb-dy-' + axis)
  }
  function hideOriginal() {
    if (!player || !host) return
    for (const node of marked) if (!node.isConnected) {
      node.removeAttribute('data-pb-douyin-hidden'); node.removeAttribute('data-pb-douyin-ancestor'); node.removeAttribute('data-pb-douyin-player'); marked.delete(node)
      restoreStyle(node)
    }
    const path = new Set()
    for (let node = player; node && node !== document.body; node = node.parentElement) path.add(node)
    let parent = document.body
    for (let depth = 0; depth < 30 && parent; depth++) {
      let next
      for (const child of parent.children) {
        if (child === host || child === fullHost || child.id === 'pb-douyin-recovery') continue
        if (path.has(child)) { child.removeAttribute('data-pb-douyin-hidden'); next = child }
        else if (child.matches(dialogs) || child.querySelector(dialogs)) { child.removeAttribute('data-pb-douyin-hidden'); restoreStyle(child) }
        else { mark(child, 'data-pb-douyin-hidden'); ownStyle(child, 'display', 'none') }
      }
      if (!next || next === player) break
      mark(next, 'data-pb-douyin-ancestor')
      for (const key of ['transform', 'filter', 'perspective']) ownStyle(next, key, 'none')
      ownStyle(next, 'contain', 'none'); ownStyle(next, 'will-change', 'auto')
      parent = next
    }
  }
  async function original() {
    try { await send('setEnabled', { enabled: false }) } catch (error) { notify(error.message); return }
    try { sessionStorage.setItem('pb-douyin-original', '1') } catch (_) {}
    const address = source
    cleanup(false)
    if (local) location.replace(address)
    else recoveryDisabled()
  }
  function recoveryDisabled() {
    document.getElementById('pb-douyin-recovery')?.remove()
    const box = h('aside', { id: 'pb-douyin-recovery' }, [button('启用 Pb Douyin', async () => {
      await send('setEnabled', { enabled: true }); try { sessionStorage.removeItem('pb-douyin-original') } catch (_) {}; location.reload()
    })]); document.body.append(box)
  }
  function appLink(kind) {
    const url = new URL(appURL); url.searchParams.set('route', kind)
    const token = activeToken
    if (token) url.searchParams.set('queue', token)
    const from = local ? source : core.canonical(location.href)
    if (from) url.searchParams.set('from', from)
    return url.href
  }
  function shell(kind) {
    host = h('div', { id: 'pb-douyin-host' }); shadow = host.attachShadow({ mode: 'open' }); shadow.adoptedStyleSheets = [sheet]; isolate(shadow)
    const nav = h('nav', { class: 'nav', 'aria-label': '抖音导航' })
    for (const [key, label, image, url] of [
      ['home', '推荐', 'house', core.canonical('https://www.douyin.com/')],
      ['search', '搜索', 'search', appLink('search')],
      ['me', '我', 'user-round', appLink('me')],
    ]) nav.append(h('a', { href: local && key === 'home' && feed.length ? appLink('home') : url, class: 'nav-link',
      'aria-current': key === kind ? 'page' : null }, [icon(image), h('span', { text: label })]))
    nav.append(h('div', { class: 'nav-spacer' }), h('a', { href: appLink('settings'), class: 'nav-link' }, [icon('settings'), h('span', { text: '设置' })]),
      h('a', { href: source, class: 'nav-link', onclick: event => { event.preventDefault(); original() } }, [icon('external-link'), h('span', { text: '原版' })]))
    main = h('main', { class: 'main' }); app = h('div', { id: 'app' }, [nav, main]); shadow.append(app); document.body.append(host)
    viewport()
  }
  function viewport() {
    if (!app) return
    const native = Number(outerWidth), factor = native >= 200 && native <= 5000 ? Math.min(4, Math.max(1, innerWidth / native)) : 1
    app.style.zoom = factor
    const height = (visualViewport?.height || innerHeight) / factor
    app.style.height = height + 'px'
    app.classList.toggle('portrait', height > innerWidth / factor)
    for (const c of controls) c.root.classList.toggle('narrow', c.root.getBoundingClientRect().width / factor < 350)
    if (player && !document.fullscreenElement) {
      const slot = shadow.querySelector('.player-slot'), b = slot?.getBoundingClientRect()
      if (b) {
        const next = [b.x, b.y, b.width, b.height].join(':')
        if (next !== geometry) {
          geometry = next
          for (const [key, value] of Object.entries({ x: b.x, y: b.y, w: b.width, h: b.height })) document.documentElement.style.setProperty('--pb-dy-' + key, value + 'px')
        }
      }
    }
  }
  // Media ticks never need a document scan or a layout read. Coalesce each
  // kind of work independently, including events raised during a flush.
  function schedule(task = reconcile) {
    if (!live || document.hidden) return
    pending.add(task)
    if (!frame) frame = requestAnimationFrame(() => {
      frame = 0
      const tasks = [...pending]; pending.clear()
      if (live && !document.hidden) for (const run of tasks) run()
    })
  }
  function cancelFrame() { cancelAnimationFrame(frame); frame = 0; pending.clear() }
  function currentItem() {
    const id = !local && core.route(location.href)?.id
    return (id && feed.find(row => row.id === id)) || feed[queueIndex]
  }
  function updateDetails() {
    if (!titleText) return
    const row = currentItem()
    const index = local ? queueIndex : feed.findIndex(v => v.id === row?.id)
    titleText.textContent = row?.title || document.title.replace(/\s*-\s*抖音$/, '')
    authorText.textContent = row?.author ? '@' + row.author : ''
    positionText.textContent = feed.length > 1 ? (Math.max(0, index) + 1) + ' / ' + feed.length : ''
    for (const [i, button] of switchButtons.entries()) {
      const direction = i === 0 ? -1 : 1, target = index + direction
      const native = !local && document.querySelector('[data-e2e="video-switch-' + (direction > 0 ? 'next' : 'prev') + '-arrow"]')
      button.disabled = !(index >= 0 && target >= 0 && target < feed.length) && (!native || native.getAttribute('aria-disabled') === 'true' || native.hasAttribute('disabled'))
    }
  }
  function next(direction) {
    if (local) {
      const target = queueIndex + direction
      if (target >= 0 && target < feed.length) { queueIndex = target; showPoster() }
      return
    }
    const row = currentItem(), index = feed.findIndex(v => v.id === row?.id), target = index + direction
    if (index >= 0 && target >= 0 && target < feed.length) { location.assign(feed[target].url); return }
    const native = document.querySelector('[data-e2e="video-switch-' + (direction > 0 ? 'next' : 'prev') + '-arrow"]')
    if (native) native.click()
  }
  function touchArea() {
    const node = h('div', { class: 'touch-zone', 'aria-hidden': true })
    node.addEventListener('pointerdown', event => {
      if (event.pointerType === 'mouse' && event.button !== 0) return
      pointers.add(event.pointerId)
      if (pointers.size !== 1) { gesture = null; invalidTouch = true; return }
      invalidTouch = false
      gesture = { id: event.pointerId, x: event.clientX, y: event.clientY, at: event.timeStamp }
      node.setPointerCapture(event.pointerId); showControls()
    })
    const finish = (event, cancel) => {
      const start = gesture; pointers.delete(event.pointerId)
      gesture = null
      if (!cancel && !invalidTouch && start?.id === event.pointerId) {
        const direction = core.swipe(start, { x: event.clientX, y: event.clientY, at: event.timeStamp }, innerWidth, innerHeight)
        if (direction) next(direction)
        else if (Math.hypot(event.clientX - start.x, event.clientY - start.y) < 12 && event.timeStamp - start.at < 450) toggle()
      }
      if (!pointers.size) invalidTouch = false
    }
    node.addEventListener('pointerup', e => finish(e, false)); node.addEventListener('pointercancel', e => finish(e, true))
    node.addEventListener('click', event => { event.preventDefault(); event.stopPropagation() })
    return node
  }
  function toggle() {
    if (local) { if (feed[queueIndex]) location.assign(feed[queueIndex].url); return }
    if (!video) return
    const target = video
    if (video.paused) video.play().catch(() => {
      if (live && target === video && !document.hidden) notify('浏览器尚未允许播放，请使用官方播放按钮', () => original(), '打开原版')
    })
    else video.pause()
    showControls()
  }
  function controlsView(full = false) {
    const play = tool('播放', 'play', toggle), mute = tool('恢复声音', 'volume-x', () => {
      if (!video) return
      if (video.muted || video.volume === 0) { if (video.volume === 0) video.volume = lastVolume; video.muted = false }
      else video.muted = true
      syncMedia()
    })
    const seek = h('input', { class: 'seek', type: 'range', min: 0, max: 1, step: '.05', value: 0, 'aria-label': '播放进度' })
    const time = h('span', { class: 'time', text: '0:00' })
    const speed = h('select', { 'aria-label': '播放速度' }, [.75, 1, 1.25, 1.5, 2].map(n => h('option', { value: n, text: n + '×', selected: n === 1 })))
    const expand = tool(full ? '退出全屏' : '全屏', 'maximize', async () => {
      try { if (document.fullscreenElement) await document.exitFullscreen(); else await player?.requestFullscreen() } catch (_) { notify('当前播放器无法进入全屏') }
    })
    const stopKey = event => event.stopPropagation()
    seek.addEventListener('keydown', stopKey)
    let dragging = false
    seek.addEventListener('input', () => { dragging = true; time.textContent = core.clock(seek.value) })
    seek.addEventListener('change', () => {
      if (video && Number.isFinite(video.duration)) video.currentTime = Math.min(video.duration, Math.max(0, Number(seek.value)))
      dragging = false; syncMedia()
    })
    const cancelDrag = () => { dragging = false }
    seek.addEventListener('pointercancel', () => { cancelDrag(); syncMedia() })
    speed.addEventListener('change', () => { if (video) video.playbackRate = Number(speed.value) })
    speed.addEventListener('keydown', stopKey)
    const root = h('div', { class: 'media-controls' + (full ? ' full-controls' : '') }, [play, seek, time, mute, speed, expand])
    const state = { root, play, seek, time, mute, speed, expand, dragging: () => dragging, cancelDrag }
    controls.push(state); syncMedia(); return root
  }
  function syncMedia() {
    if (!video) return
    if (video.volume > 0) lastVolume = video.volume
    for (const c of controls) {
      const label = video.paused ? '播放' : '暂停'
      if (c.play.title !== label) { c.play.title = label; c.play.setAttribute('aria-label', label); c.play.replaceChildren(icon(video.paused ? 'play' : 'pause')) }
      const muted = video.muted || video.volume === 0, sound = muted ? '恢复声音' : '静音'
      if (c.mute.title !== sound) { c.mute.title = sound; c.mute.setAttribute('aria-label', sound); c.mute.replaceChildren(icon(muted ? 'volume-x' : 'volume-2')) }
      const disabled = !Number.isFinite(video.duration) || video.duration <= 0
      const max = String(disabled ? 1 : video.duration)
      if (c.seek.disabled !== disabled) c.seek.disabled = disabled
      if (c.seek.max !== max) c.seek.max = max
      if (!c.dragging()) {
        const time = core.clock(video.currentTime)
        c.seek.value = String(video.currentTime)
        if (c.time.textContent !== time) c.time.textContent = time
      }
      if (c.speed.value !== String(video.playbackRate)) c.speed.value = String(video.playbackRate)
    }
  }
  function showControls() {
    clearTimeout(hideTimer)
    fullHost?.removeAttribute('data-hidden')
    if (fullHost && video && !video.paused) hideTimer = setTimeout(() => fullHost?.setAttribute('data-hidden', ''), 2500)
  }
  function fullscreen() {
    const target = document.fullscreenElement
    fullHost?.remove(); fullHost = null; fullRoot = null; clearTimeout(hideTimer)
    controls = controls.filter(c => !c.root.classList.contains('full-controls'))
    document.documentElement.toggleAttribute('data-pb-douyin-full', !!target)
    if (zoneHost) zoneHost.hidden = !!target
    if (target && player && target !== video && (target === player || target.contains(player) || player.contains(target))) {
      fullHost = h('div', { id: 'pb-douyin-full-host' }); fullRoot = fullHost.attachShadow({ mode: 'open' }); fullRoot.adoptedStyleSheets = [sheet]; isolate(fullRoot)
      fullRoot.append(touchArea(), controlsView(true)); target.append(fullHost); showControls()
    }
    geometry = ''; schedule(viewport)
  }
  function details() {
    titleText = h('h1', { class: 'video-title' }); authorText = h('p', { class: 'author' }); positionText = h('span', { class: 'position' })
    const prev = tool('上一条', 'chevron-up', () => next(-1)), down = tool('下一条', 'chevron-down', () => next(1))
    switchButtons = [prev, down]
    const info = h('section', { class: 'details' }, [h('div', { class: 'switcher' }, [positionText, prev, down]), authorText, titleText,
      h('div', { class: 'detail-actions' }, [button('原版评论', original), button('官方画质与弹幕', original)])])
    updateDetails(); return info
  }
  function watch() {
    shell('home')
    const slot = h('div', { class: 'player-slot' })
    const left = h('div', { class: 'watch-left' }, [slot, controlsView()])
    main.append(h('div', { class: 'watch' }, [left, details()]))
    viewport(); mark(player, 'data-pb-douyin-player'); hideOriginal(); host.style.visibility = ''
    // Attach the gesture plane inside the original player stacking context.
    // Putting it inside the sibling app would leave it below the video.
    zoneHost = h('div', { id: 'pb-douyin-gesture-host' })
    const gestureRoot = zoneHost.attachShadow({ mode: 'open' }); gestureRoot.adoptedStyleSheets = [sheet]; isolate(gestureRoot)
    gestureRoot.append(touchArea()); player.append(zoneHost)
    if (document.fullscreenElement) fullscreen()
  }
  function showPoster() {
    if (!main || !feed.length) return
    main.replaceChildren()
    const row = feed[queueIndex], cover = h('div', { class: 'poster' })
    if (row.poster) cover.append(h('img', { src: row.poster, alt: row.title, decoding: 'async', referrerpolicy: 'no-referrer' }))
    cover.append(tool('播放这条视频', 'play', toggle), touchArea())
    main.append(h('div', { class: 'watch' }, [h('div', { class: 'watch-left' }, [cover]), details()]))
    updateDetails()
    main.querySelectorAll('.switcher button')[0].disabled = queueIndex === 0
    main.querySelectorAll('.switcher button')[1].disabled = queueIndex + 1 >= feed.length
    schedule(viewport)
  }
  function search() {
    const keyword = core.route(source)?.keyword || ''
    const input = h('input', { type: 'search', value: keyword, placeholder: '搜索抖音', 'aria-label': '搜索抖音', maxlength: 80 })
    const form = h('form', { class: 'search-form', onsubmit: event => {
      event.preventDefault(); const value = input.value.trim(); if (value) location.assign('https://www.douyin.com/search/' + encodeURIComponent(value) + '?type=video')
    } }, [input, button('搜索', () => form.requestSubmit(), { class: 'primary' })])
    const grid = h('div', { class: 'results' })
    for (const row of feed) {
      const cover = h('div', { class: 'cover' })
      if (row.poster) cover.append(h('img', { src: row.poster, loading: 'lazy', decoding: 'async', alt: '', referrerpolicy: 'no-referrer' }))
      grid.append(h('a', { href: row.url, class: 'card' }, [cover, h('h2', { text: row.title }), h('p', { class: 'author', text: row.author && '@' + row.author })]))
    }
    main.append(h('section', { class: 'page scroll' }, [form, grid]))
  }
  function resetGestures() {
    pointers.clear(); gesture = null; invalidTouch = false
    for (const c of controls) c.cancelDrag()
  }
  function connected() {
    return player.isConnected && video.isConnected && player.contains(video) && host.isConnected && zoneHost.isConnected
  }
  function releasePlayer() {
    resetGestures()
    mediaOff.splice(0).forEach(off => off()); controls = []; switchButtons = []
    if (video && !video.isConnected && !video.paused) video.pause()
    restoreNodes(); fullHost?.remove(); fullHost = null; fullRoot = null; clearTimeout(hideTimer)
    zoneHost?.remove(); zoneHost = null
    host?.remove(); host = shadow = app = main = player = video = null; geometry = ''
    titleText = authorText = positionText = null
    document.documentElement.removeAttribute('data-pb-douyin-full')
  }
  function mediaChanged(event) {
    if (document.hidden) return
    schedule(syncMedia)
    if (event.type === 'play' || event.type === 'pause') schedule(showControls)
    if (event.type === 'pause') schedule()
  }
  function reconcile() {
    if (!enabled || !live || local || !videos || document.hidden) return
    if (player && !connected()) releasePlayer()
    const route = core.route(location.href)
    if (!route) { latest = null; handoff = false; if (player) releasePlayer(); return }
    if (dialog()) { if (player) releasePlayer(); return }
    if (latest && ['home', 'search'].includes(route.kind) && !handoff) {
      if (document.activeElement?.matches('input:not([type="button"]), textarea, [contenteditable="true"]') || !getSelection()?.isCollapsed) return
      const stamp = ++revision, page = pageKey(); handoff = true
      send('handoff', { items: latest }).then(result => {
        if (!active(stamp, page)) return
        if (!document.hidden && !dialog()) location.replace(result.url); else handoff = false
      }, () => { if (active(stamp, page)) handoff = false })
      return
    }
    const chosen = core.chooseVideo(videos, route)
    if (!chosen) {
      // Buffering alone is not a reason to dismantle an attached player.
      if (player && core.playerFor(video, route) !== player) releasePlayer()
      return
    }
    if (chosen.video === video && chosen.player === player) return
    if (player) releasePlayer()
    video = chosen.video; player = chosen.player
    if (route.kind === 'video' && !feed.some(v => v.id === route.id)) feed.unshift({ id: route.id, title: document.title.replace(/\s*-\s*抖音$/, ''), author: '', url: core.canonical(location.href) })
    watch()
    for (const name of ['timeupdate', 'play', 'pause', 'volumechange', 'durationchange', 'ratechange', 'loadedmetadata'])
      mediaOff.push(on(video, name, mediaChanged))
  }
  function receive(event) {
    if (!live || local || typeof event.detail !== 'string' || event.detail.length > 128 * 1024) return
    try {
      const value = JSON.parse(event.detail)
      if (!Number.isSafeInteger(value.seq) || value.seq <= dataSeq || value.page !== pageKey()) return
      dataSeq = value.seq
      const items = core.videos(value.items)
      if (!items.length) return
      const r = core.route(location.href)
      if (!r || r.kind === 'search' && value.channel !== 'search' || r.kind === 'home' && value.channel !== 'feed') return
      if (r.kind === 'video') {
        const row = items.find(v => v.id === r.id)
        if (!row) return
        const index = feed.findIndex(v => v.id === row.id)
        if (index >= 0) feed[index] = row; else feed.push(row)
      } else { latest = items; feed = items }
      schedule(updateDetails); schedule()
    } catch (_) {}
  }
  cleanups.push(on(document, 'pb-douyin-data', receive))
  const settingChanged = (changes, area) => {
    if (!live || area !== 'local' || changes.enabled?.newValue !== false) return
    cleanup(false)
    if (local) location.replace(source); else recoveryDisabled()
  }
  chrome.storage.onChanged.addListener(settingChanged)
  cleanups.push(() => chrome.storage.onChanged.removeListener(settingChanged))
  function cleanup(pause = true) {
    if (!live) return
    live = false; revision++; clearInterval(timer); clearTimeout(warningTimer); clearTimeout(hideTimer); cancelFrame()
    observer?.disconnect(); cleanups.splice(0).forEach(off => off())
    if (pause && video) video.pause()
    releasePlayer(); document.getElementById('pb-douyin-recovery')?.remove()
    document.dispatchEvent(new CustomEvent('pb-douyin-release'))
  }
  async function start() {
    const boot = await send('bootstrap'); enabled = boot.enabled
    if (document.readyState === 'loading') await new Promise(resolve => document.addEventListener('DOMContentLoaded', resolve, { once: true }))
    if (!live) return
    if (!enabled) { document.dispatchEvent(new CustomEvent('pb-douyin-release')); if (local) location.replace(source); else recoveryDisabled(); return }
    if (!local && location.hostname === 'm.douyin.com') { location.replace(core.canonical(location.href)); return }
    const css = await (await fetch(chrome.runtime.getURL('ui.css'))).text()
    if (!live) return
    sheet = new CSSStyleSheet(); sheet.replaceSync(css)
    const resize = () => schedule(viewport)
    cleanups.push(on(window, 'resize', resize), on(document, 'fullscreenchange', fullscreen))
    if (visualViewport) cleanups.push(on(visualViewport, 'resize', resize))
    if (local) {
      const r = new URL(location.href).searchParams.get('route') || 'home'
      const token = activeToken
      if (token) {
        const stamp = revision, page = pageKey()
        try {
          const data = await send('queue', { token })
          if (!active(stamp, page)) return
          feed = core.videos(data.items); source = data.source
        } catch (error) {
          if (!active(stamp, page)) return
          shell(r); main.append(h('section', { class: 'page' }, [status(error.message), h('a', { href: source, class: 'action-link', text: '重新打开抖音' })])); return
        }
      }
      const from = core.canonical(new URL(location.href).searchParams.get('from'))
      if (from && ['me', 'settings'].includes(r)) source = from
      if (r === 'search' && core.route(source)?.kind !== 'search') feed = []
      shell(r)
      if (r === 'home' && feed.length) showPoster()
      else if (r === 'search') search()
      else if (r === 'me') main.append(h('section', { class: 'page scroll' }, [h('h1', { text: '账号' }),
        h('a', { href: 'https://www.douyin.com/user/self', class: 'action-link', text: '打开官方个人主页／登录' })]))
      else if (r === 'settings') main.append(h('section', { class: 'page scroll' }, [h('h1', { text: '插件设置' }), button('关闭插件，返回原版', original)]))
      else main.append(h('section', { class: 'page' }, [status('尚无可用视频'), h('a', { href: source, class: 'action-link', text: '打开抖音' })]))
      return
    }
    const changed = () => {
      revision++; handoff = false; latest = null; feed = []; activeToken = null
      if (player) releasePlayer()
      const stamp = revision, page = pageKey(), route = core.route(location.href)
      if (route?.kind === 'video') send('context').then(context => {
        if (!active(stamp, page)) return
        feed = core.videos(context.items); source = context.source; activeToken = context.token || null
        schedule(updateDetails); schedule()
      }, () => {})
      schedule()
    }
    cleanups.push(on(document, 'pb-douyin-location', changed), on(window, 'popstate', changed))
    const r = core.route(location.href)
    if (r?.kind === 'video') {
      const stamp = revision, page = pageKey(), context = await send('context')
      if (!live) return
      // A SPA transition retires this reply, not the document's observers.
      if (active(stamp, page)) {
        feed = core.videos(context.items); source = context.source; activeToken = context.token || null
      }
    }
    videos = document.getElementsByTagName('video')
    const relevant = 'video, ' + dialogs
    const changedTree = node => node.nodeType === 1 && (node.matches(relevant) || node.firstElementChild && node.querySelector(relevant))
    observer = new MutationObserver(records => {
      // A removed video may be inside the owned player, with no successor.
      // Release synchronously even when a hidden page has no animation frames.
      if (player && !connected()) { releasePlayer(); schedule(); return }
      if (document.hidden || pending.has(reconcile)) return
      for (const record of records) {
        for (const node of record.addedNodes) if (changedTree(node)) { schedule(); return }
        for (const node of record.removedNodes) if (changedTree(node)) { schedule(); return }
      }
    })
    observer.observe(document.body, { childList: true, subtree: true })
    for (const name of ['loadeddata', 'play', 'error']) cleanups.push(on(document, name, event => {
      if (event.target.localName === 'video' && (event.target !== video || name === 'error')) schedule()
    }, true))
    const visibility = () => {
      clearInterval(timer)
      if (document.hidden) {
        // Suspend UI work only. Playback stays under the user's control.
        cancelFrame(); clearTimeout(hideTimer); resetGestures()
        return
      }
      // Fallback for class-only changes to dialogs and native player wrappers.
      timer = setInterval(schedule, 2000)
      schedule()
      if (player) { schedule(viewport); schedule(updateDetails); schedule(syncMedia); schedule(showControls) }
    }
    cleanups.push(on(document, 'visibilitychange', visibility))
    visibility()
    warningTimer = setTimeout(() => {
      if (live && !document.hidden && !host && !handoff) notify(document.title.includes('验证码') ? '请先在官方页面完成验证' : '尚未取得可用视频，当前保留原版', () => document.dispatchEvent(new CustomEvent('pb-douyin-snapshot')))
    }, 20000)
    document.dispatchEvent(new CustomEvent('pb-douyin-snapshot'))
  }
  cleanups.push(on(window, 'pagehide', () => cleanup(), { once: true }))
  // Keep this listener for BFCache restoration after pagehide has cleaned up.
  addEventListener('pageshow', e => { if (e.persisted) location.reload() })
  start().catch(error => { if (live) { cleanup(false); notify(error.message) } })
})()

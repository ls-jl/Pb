import {
  browserDataPath,
  browserOptions,
  LAST_BROWSER_MODE,
  normalizeBrowserMode,
} from './display-resolver'
import { SystemHomeObserver } from './browser-foreground'

// Includes the native GPU probe, first-presentation attempt and one CPU retry.
const CHROMIUM_PRESENTATION_TIMEOUT_MS = 60000
const RENDERER_STATUSES = ['busy', 'gpu', 'gpu-mali', 'cpu-off', 'cpu-fallback', 'cpu-unavailable', 'renderer-unknown']

export function parseBrowserExitStatus(raw) {
  if (!raw) return { reason: 'exited', code: null, browserMode: '', message: '浏览器已退出' }
  try {
    const status = typeof raw === 'string' ? JSON.parse(raw) : raw
    const code = Number(status.code)
    const normalizedCode = Number.isFinite(code) ? code : null
    if (status.reason === 'rotation_change' && normalizedCode === 72) {
      return {
        reason: 'rotation_change',
        code: 72,
        browserMode: normalizeBrowserMode(status.browserMode),
        message: '正在应用显示方向',
      }
    }
    if (status.reason === 'user_shutdown') {
      return { reason: 'user_shutdown', code: normalizedCode, browserMode: '', message: '浏览器已关闭' }
    }
    if (status.reason === 'start_failed') {
      return { reason: 'start_failed', code: normalizedCode, browserMode: '', message: `浏览器启动失败（错误码 ${normalizedCode === null ? 'unknown' : normalizedCode}）` }
    }
    if (status.reason === 'diagnostic_timeout' && normalizedCode === 124) {
      return { reason: 'diagnostic_timeout', code: 124, browserMode: '', message: '限时诊断已结束，浏览器已关闭' }
    }
    if (status.reason === 'crash') {
      return { reason: 'crash', code: normalizedCode, browserMode: '', message: `浏览器异常退出（错误码 ${normalizedCode === null ? 'unknown' : normalizedCode}）` }
    }
    return { reason: status.reason || 'exited', code: normalizedCode, browserMode: '', message: '浏览器已退出' }
  } catch (err) {
    console.warn(`parse browser exit status failed ${err}`)
    return { reason: 'invalid', code: null, browserMode: '', message: '浏览器已退出' }
  }
}

export function createBrowserLifecycleState() {
  return {
    running: false,
    starting: false,
    awaitingReady: false,
    session: '',
    visibleSession: '',
    inputVisible: null,
    readyDeadline: 0,
    leaving: false,
    startToken: 0,
    watchdogTimer: null,
    watchdogToken: 0,
    startTimer: null,
    displayTimer: null,
    stopTimer: null,
    waitingDisplay: false,
    waitingStop: false,
    rotationTimer: null,
    navigationTimer: null,
    exitMessage: '',
    browserModeOverride: '',
    rotationRestartCount: 0,
  }
}

export class BrowserLifecycle {
  constructor(component, browserPlayer, keyboardBridge) {
    this.component = component
    this.browserPlayer = browserPlayer
    this.keyboardBridge = keyboardBridge
    // Telemetry is controller state, not reactive data for the fullscreen hole.
    this.rendererEvidence = null
    this.rendererEvidenceKey = ''
    this.foregroundObserver = typeof browserPlayer.getHostApplicationConfig === 'function'
      ? new SystemHomeObserver(() => browserPlayer.getHostApplicationConfig()) : null
  }

  get state() {
    return this.component.browser
  }

  pageOptions() {
    const options = this.component.pageOptions()
    if (!this.state.browserModeOverride) return options
    const resolved = Object.assign({}, options, {
      browserMode: this.state.browserModeOverride,
    })
    if (options.engine === 'chromium') {
      resolved.url = 'about:blank'
      resolved.resumeSession = true
    }
    return resolved
  }

  isChromium() {
    return this.pageOptions().engine === 'chromium'
  }

  updateNativeStatus() {
    const raw = this.browserPlayer.getBrowserStatus({ workdir: this.workdir() })
    const status = typeof raw === 'string' ? JSON.parse(raw) : raw
    if (!status || !['starting', 'ready', 'stopping', 'exited', 'error'].includes(status.state)) {
      throw new Error('浏览器状态无效')
    }
    if (this.state.session && status.session !== this.state.session) {
      this.rendererEvidence = null
      this.rendererEvidenceKey = ''
      throw new Error('浏览器会话已被替换')
    }
    if (!this.state.session && status.session) this.state.session = status.session
    this.updateRendererStatus(status)
    if (status.state === 'starting' && this.state.running) {
      this.state.readyDeadline = Date.now() + CHROMIUM_PRESENTATION_TIMEOUT_MS
    } else if (status.state === 'ready') {
      this.state.readyDeadline = 0
    }
    this.state.running = status.state === 'ready'
    this.state.awaitingReady = status.state === 'starting'
    if (this.state.awaitingReady && this.state.readyDeadline && Date.now() > this.state.readyDeadline) {
      throw new Error('浏览器首帧呈现超时')
    }
    this.publishVisibility()
    this.startHostSceneObserver()
    return status
  }

  updateRendererStatus(status) {
    const evidence = status.renderer
    if (status.state !== 'ready' || !evidence || evidence.source !== 'browser_gpu_manager' ||
        typeof evidence.session !== 'string' || !/^[0-9a-f]{32}$/.test(evidence.session) ||
        evidence.session !== this.state.session || evidence.presented !== true ||
        !RENDERER_STATUSES.includes(evidence.status) ||
        !Number.isSafeInteger(evidence.generation) || evidence.generation <= 0 ||
        !Number.isSafeInteger(evidence.presentation_epoch) || evidence.presentation_epoch <= 0 ||
        typeof evidence.sequence !== 'string' || !/^[1-9][0-9]{0,19}$/.test(evidence.sequence)) {
      this.rendererEvidence = null
      this.rendererEvidenceKey = ''
      return
    }
    const key = `${evidence.session}:${evidence.generation}:${evidence.presentation_epoch}:${evidence.sequence}:${evidence.status}`
    this.rendererEvidence = evidence
    if (key === this.rendererEvidenceKey) return
    this.rendererEvidenceKey = key
    console.warn(`browser renderer observed session=${evidence.session} status=${evidence.status} generation=${evidence.generation} epoch=${evidence.presentation_epoch} sequence=${evidence.sequence}`)
  }

  refreshHostScene(override) {
    if (!this.isChromium() || !this.state.session || !this.browserPlayer.refreshHostScene) return
    const visible = override === false ? false : this.state.running &&
      this.component.pageVisible !== false && !(this.keyboardBridge && this.keyboardBridge.isActive())
    try {
      this.browserPlayer.refreshHostScene({ workdir: this.workdir(), session: this.state.session, visible })
    } catch (error) {
      // Native evidence expires independently. A failed heartbeat cannot keep
      // a stale exception to the upper-plane transparency check alive.
      console.warn('browser host scene refresh unavailable')
    }
  }

  startHostSceneObserver() {
    if (!this.isChromium() || !this.state.session || !this.browserPlayer.refreshHostScene) return
    if (this.hostSceneSession === this.state.session && this.hostSceneTimer != null) return
    this.stopHostSceneObserver()
    const session = this.state.session
    this.hostSceneSession = session
    const token = this.hostSceneToken
    const tick = () => {
      if (token !== this.hostSceneToken || this.state.session !== session || this.state.leaving) return
      this.hostSceneTimer = null
      this.configureHostPageGestures()
      this.refreshHostScene()
      if (token === this.hostSceneToken && this.state.session === session && !this.state.leaving) {
        // Leave room for both UI observation and caller-looper publication.
        // The native 500ms expiry remains authoritative under a stalled host.
        this.hostSceneTimer = setTimeout(tick, 100)
      }
    }
    tick()
  }

  stopHostSceneObserver() {
    this.hostSceneToken = (this.hostSceneToken || 0) + 1
    if (this.hostSceneTimer != null) clearTimeout(this.hostSceneTimer)
    this.hostSceneTimer = null
    this.hostSceneSession = ''
  }

  publishVisibility(override) {
    if (!this.isChromium() || !this.state.session || !this.browserPlayer.setBrowserVisible) return
    const visible = override === false ? false : this.state.running &&
      this.component.pageVisible !== false && !(this.keyboardBridge && this.keyboardBridge.isActive())
    if (this.state.visibleSession === this.state.session && this.state.inputVisible === visible) return
    this.refreshHostScene(override)
    try {
      if (this.browserPlayer.setBrowserVisible({ workdir: this.workdir(), session: this.state.session, visible })) {
        this.state.visibleSession = this.state.session
        this.state.inputVisible = visible
      }
    } catch (error) {
      console.warn(`browser input permission failed ${error}`)
    }
  }

  workdir() {
    const options = this.pageOptions()
    return options.workdir || browserDataPath('')
  }

  requireWorkdir() {
    const workdir = this.workdir()
    if (!workdir) throw new Error('MiniApp 数据目录不可用，已阻止浏览器启动')
    return workdir
  }

  async resolveOptions() {
    return browserOptions(this.component, this.browserPlayer, this.pageOptions())
  }

  start() {
    if (this.state.starting || this.state.awaitingReady || this.state.leaving || this.component.pageVisible === false) return
    const entryToken = this.state.startToken
    for (const timer of ['displayTimer', 'stopTimer']) {
      if (this.state[timer] != null) clearTimeout(this.state[timer])
      this.state[timer] = null
    }
    this.configureHostPageGestures()
    try {
      this.requireWorkdir()
    } catch (err) {
      if (this.isCurrentStart(entryToken)) this.leaveFrame(err.message)
      return
    }
    if (!this.isCurrentStart(entryToken)) return
    try {
      const running = this.browserPlayer.isBrowserRunning && this.browserPlayer.isBrowserRunning({ workdir: this.workdir() })
      if (!this.isCurrentStart(entryToken)) return
      if (running) {
        if (this.isChromium()) {
          const displayOff = this.isDisplayOff()
          if (!this.isCurrentStart(entryToken)) return
          if (displayOff) { this.deferStart('display_off', entryToken); return }
          if (!this.state.readyDeadline) this.state.readyDeadline = Date.now() + CHROMIUM_PRESENTATION_TIMEOUT_MS
          const status = this.updateNativeStatus()
          if (!this.isCurrentStart(entryToken)) return
          if (status.state === 'stopping') { this.deferStart('owner_stopping', entryToken); return }
        } else this.state.running = true
        this.state.waitingDisplay = false
        this.state.waitingStop = false
        this.startWatchdog()
        if (this.keyboardBridge) this.keyboardBridge.startPolling()
        return
      }
    } catch (err) {
      if (!this.isCurrentStart(entryToken)) return
      if (this.isChromium()) { this.leaveFrame(err.message); return }
      console.warn(`check browser running failed ${err}`)
    }

    this.state.waitingStop = false
    this.state.starting = true
    const token = this.state.startToken + 1
    this.state.startToken = token
    this.state.startTimer = setTimeout(() => {
      this.state.startTimer = null
      if (!this.isCurrentStart(token)) return
      const displayOff = this.isDisplayOff()
      if (!this.isCurrentStart(token)) return
      if (displayOff) {
        this.deferStart('display_off', token)
        return
      }
      this.state.waitingDisplay = false
      this.resolveOptions().then((launchOptions) => {
        if (!this.isCurrentStart(token)) return
        const pid = this.browserPlayer.startBrowser(launchOptions)
        const launched = Number(pid) > 0
        if (this.isChromium() && launched) {
          this.state.session = ''
          this.state.readyDeadline = Date.now() + CHROMIUM_PRESENTATION_TIMEOUT_MS
          this.updateNativeStatus()
        } else this.state.running = launched
        console.warn(`wpe browser pid ${pid}`)
        if (launched) {
          this.startWatchdog()
          if (this.keyboardBridge) this.keyboardBridge.startPolling()
        } else {
          this.leaveFrame('start failed')
        }
      }).catch((err) => {
        if (!this.isCurrentStart(token)) return
        console.warn(`start browser failed ${err}`)
        this.state.running = false
        this.leaveFrame(err && err.message ? err.message : 'start exception')
      }).then(() => {
        if (token === this.state.startToken) this.state.starting = false
      })
    }, 0)
  }

  deferStart(reason, token) {
    if (!this.isCurrentStart(token)) return
    this.stopWatchdog()
    if (!this.isCurrentStart(token)) return
    const displayOff = reason === 'display_off'
    const field = displayOff ? 'displayTimer' : 'stopTimer'
    if (!(displayOff ? this.state.waitingDisplay : this.state.waitingStop)) {
      console.warn(`browser startup deferred reason=${reason}`)
    }
    this.state.running = false
    this.state.starting = false
    this.state.awaitingReady = false
    this.state.readyDeadline = 0
    this.state.waitingDisplay = displayOff
    this.state.waitingStop = !displayOff
    this.state[field] = setTimeout(() => {
      if (!this.isCurrentStart(token)) return
      this.state[field] = null
      this.start()
    }, displayOff ? 1000 : 250)
  }

  isDisplayOff() {
    if (!this.isChromium() || typeof this.browserPlayer.getSystemDisplayConfig !== 'function') return false
    try {
      const raw = this.browserPlayer.getSystemDisplayConfig()
      const config = typeof raw === 'string' ? JSON.parse(raw) : raw
      return !!config && config.displayPowerKnown === true && config.displayPower === 4
    } catch (error) {
      // Older firmware/API results do not prove that the display is off.
      return false
    }
  }

  configureHostPageGestures() {
    if (!this.isChromium() || this.hostPageGesturesConfigured) return
    try {
      const page = this.component.$page && this.component.$page.$npage
      if (!page || typeof page.setDisableLeftSwipeBack !== 'function') return
      // This flag belongs to this native Page, not to the app or system. Its
      // lifetime follows Frame, including keyboard hides and rotation restarts.
      page.setDisableLeftSwipeBack(true)
      this.hostPageGesturesConfigured = true
      console.warn('browser host Page left-swipe back disabled')
    } catch (error) {
      if (!this.hostPageGestureWarned) console.warn('browser host Page gesture policy unavailable')
      this.hostPageGestureWarned = true
    }
  }

  isCurrentStart(token) {
    return token === this.state.startToken && !this.state.leaving &&
      this.component.pageVisible !== false
  }

  cancelPendingStart() {
    this.state.startToken += 1
    this.rendererEvidence = null
    this.rendererEvidenceKey = ''
    for (const timer of ['startTimer', 'displayTimer', 'stopTimer', 'rotationTimer', 'navigationTimer']) {
      if (this.state[timer] != null) clearTimeout(this.state[timer])
      this.state[timer] = null
    }
    this.state.starting = false
    this.state.waitingDisplay = false
    this.state.waitingStop = false
    this.state.awaitingReady = false
    this.state.readyDeadline = 0
  }

  startWatchdog() {
    if (this.state.watchdogTimer) return
    if (!this.isChromium()) {
      this.state.watchdogTimer = setInterval(() => this.watch(), 1000)
      return
    }
    if (this.foregroundObserver) this.foregroundObserver.start(this.state.session)
    const token = ++this.state.watchdogToken
    const poll = () => {
      this.state.watchdogTimer = null
      this.watch()
      if (token === this.state.watchdogToken && !this.state.leaving) schedule()
    }
    const schedule = () => {
      const delay = this.isChromium() && this.state.awaitingReady ? 100 : 1000
      this.state.watchdogTimer = setTimeout(poll, delay)
    }
    schedule()
  }

  stopWatchdog() {
    this.stopHostSceneObserver()
    if (this.foregroundObserver) this.foregroundObserver.stop()
    this.state.watchdogToken += 1
    if (this.state.watchdogTimer) {
      if (this.isChromium()) clearTimeout(this.state.watchdogTimer)
      else clearInterval(this.state.watchdogTimer)
      this.state.watchdogTimer = null
    }
  }

  watch() {
    if (this.state.starting || this.state.leaving) return
    let running = false
    try {
      if (this.isChromium()) {
        const status = this.updateNativeStatus()
        if (status.state === 'ready' && this.foregroundObserver) {
          this.foregroundObserver.start(this.state.session)
          const keyboardActive = !!(this.keyboardBridge && this.keyboardBridge.isActive())
          const inputState = status.host && status.host.session === status.session &&
            status.host.id === 'host-scene' ? status.host : null
          if (this.foregroundObserver.observe(this.state.session, this.component.pageVisible !== false,
            keyboardActive, inputState)) {
            console.warn('browser host departure confirmed; stopping owned session')
            this.leaveFrame('浏览器已关闭')
            return
          }
        }
        if (status.state === 'starting' || status.state === 'ready' || status.state === 'stopping') return
        if (status.state === 'error') throw new Error(status.reason || '浏览器状态错误')
      } else running = this.browserPlayer.isBrowserRunning({ workdir: this.workdir() })
    } catch (err) {
      if (this.isChromium()) { this.leaveFrame(err.message); return }
      console.warn(`watch browser failed ${err}`)
    }
    if (running) {
      this.state.running = true
      return
    }
    this.state.running = false
    const status = this.consumeExitStatus()
    if (status.reason === 'rotation_change') {
      this.restartForRotation(status.browserMode)
      return
    }
    this.leaveFrame(status.message)
  }

  consumeExitStatus() {
    if (!this.browserPlayer.consumeBrowserExitStatus) return parseBrowserExitStatus('')
    try {
      const raw = this.browserPlayer.consumeBrowserExitStatus({ workdir: this.workdir() })
      if (this.isChromium() && raw && this.state.session) {
        const value = typeof raw === 'string' ? JSON.parse(raw) : raw
        if (value.session !== this.state.session) return parseBrowserExitStatus('')
      }
      return parseBrowserExitStatus(raw)
    } catch (err) {
      console.warn(`consume browser exit status failed ${err}`)
      return parseBrowserExitStatus('')
    }
  }

  restartForRotation(browserMode) {
    const mode = normalizeBrowserMode(browserMode)
    this.stopWatchdog()
    this.cancelPendingStart()
    const token = this.state.startToken
    this.state.running = false
    this.state.session = ''
    this.state.browserModeOverride = mode
    this.state.rotationRestartCount += 1
    if (this.keyboardBridge) {
      this.keyboardBridge.stopPolling()
      this.keyboardBridge.cancelActiveRequest('rotation change')
    }
    console.warn(`wpe rotation restart mode=${mode} count=${this.state.rotationRestartCount}`)
    this.state.rotationTimer = setTimeout(() => {
      this.state.rotationTimer = null
      if (this.isCurrentStart(token) && this.state.browserModeOverride === mode) this.start()
    }, 100)
  }

  stop() {
    this.publishVisibility(false)
    this.stopWatchdog()
    this.cancelPendingStart()
    this.state.running = false
    this.state.browserModeOverride = ''
    if (this.keyboardBridge) {
      this.keyboardBridge.stopPolling()
      this.keyboardBridge.cancelActiveRequest('stop browser')
    }
    const workdir = this.workdir()
    if (!workdir) return
    try {
      const options = { workdir }
      if (this.isChromium() && this.state.session) options.session = this.state.session
      this.browserPlayer.stopBrowser(options)
    } catch (err) {
      console.warn(`stop browser failed ${err}`)
    }
  }

  leaveFrame(reason) {
    if (this.state.leaving) return
    this.state.leaving = true
    this.state.exitMessage = reason || 'stopped'
    console.warn(`wpe leave frame: ${reason}`)
    this.stop()
    this.scheduleReturn()
  }

  scheduleReturn() {
    if (!this.state.leaving || this.component.pageVisible === false ||
        this.state.navigationTimer != null) return
    const options = this.pageOptions()
    const token = this.state.startToken
    this.state.navigationTimer = setTimeout(() => {
      this.state.navigationTimer = null
      if (token !== this.state.startToken || this.component.pageVisible === false) return
      try {
        $falcon.navTo(options.returnPage || 'index', {
          browserStatus: this.state.exitMessage,
          browserMode: LAST_BROWSER_MODE,
        })
      } catch (err) {
        console.warn(`nav index failed ${err}`)
      }
    }, 100)
  }
}

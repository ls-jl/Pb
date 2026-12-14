// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
import {
  browserDataPath,
  browserOptions,
  LAST_BROWSER_MODE,
  normalizeBrowserMode,
} from './display-resolver'
import { SystemHomeObserver } from './browser-foreground'
import { BrowserHostPlatform } from './browser-host-platform'

// Includes the native GPU probe, first-presentation attempt and one CPU retry.
const CHROMIUM_PRESENTATION_TIMEOUT_MS = 60000
const OFFICIAL_KEYBOARD_RETENTION_MS = 120000
const RENDERER_STATUSES = ['busy', 'gpu', 'gpu-mali', 'cpu-off', 'cpu-fallback', 'cpu-unavailable', 'renderer-unknown']

export function parseBrowserExitStatus(raw, everReady = true) {
  const missing = () => everReady
    ? { reason: 'exited', code: null, browserMode: '', message: '浏览器已退出' }
    : { reason: 'start_failed', code: null, browserMode: '', message: '浏览器启动失败（未收到首帧或退出记录）' }
  if (!raw) return missing()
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
    if (status.reason === 'memory_pressure' && normalizedCode === 137) {
      return { reason: 'memory_pressure', code: 137, browserMode: '', message: '设备内存不足，已关闭浏览器以保护系统' }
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
    if (!status.reason || status.reason === 'exited') return missing()
    return { reason: status.reason, code: normalizedCode, browserMode: '', message: '浏览器已退出' }
  } catch (err) {
    console.warn(`parse browser exit status failed ${err}`)
    return everReady ? { reason: 'invalid', code: null, browserMode: '', message: '浏览器已退出' } : missing()
  }
}

export function createBrowserLifecycleState() {
  return {
    running: false,
    starting: false,
    awaitingReady: false,
    everReady: false,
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
    ownerStopDeadline: 0,
    waitingDisplay: false,
    waitingStop: false,
    rotationTimer: null,
    navigationTimer: null,
    exitMessage: '',
    exitReason: '',
    returnDeadline: 0,
    browserModeOverride: '',
    rotationRestartCount: 0,
    backgroundMode: 'close',
  }
}

export class BrowserLifecycle {
  constructor(component, browserPlayer, keyboardBridge) {
    this.component = component
    this.browserPlayer = browserPlayer
    this.keyboardBridge = keyboardBridge
    this.hostPlatform = new BrowserHostPlatform(component, browserPlayer, {
      getState: () => this.state,
      workdir: () => this.workdir(),
      supported: () => this.isChromium(),
      keyboardActive: () => !!(this.keyboardBridge && this.keyboardBridge.isActive()),
      configureGestures: () => this.configureHostPageGestures(),
    })
    this.launchIntent = this.component.pageOptions().launchIntent || ''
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
    resolved.url = 'about:blank'
    resolved.resumeSession = true
    return resolved
  }

  acceptLaunchIntent() {
    const intent = this.component.pageOptions().launchIntent
    if (this.component.pageVisible !== true || typeof intent !== 'string' ||
        !/^launch-[0-9]{1,16}-[1-9][0-9]{0,9}$/.test(intent) || intent === this.launchIntent) return false
    // A cached Page retains its completed session. Only a new launcher action
    // delivered with a real onShow may replace it; IME returns are not launches.
    this.launchIntent = intent
    this.stop()
    this.state.session = ''
    this.state.visibleSession = ''
    this.state.inputVisible = null
    this.state.everReady = false
    this.state.leaving = false
    this.state.exitMessage = ''
    this.state.exitReason = ''
    this.state.returnDeadline = 0
    this.state.rotationRestartCount = 0
    console.warn('browser accepted new launcher intent')
    return true
  }

  isChromium() {
    const engine = this.pageOptions().engine
    return engine === undefined || engine === 'chromium'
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
    this.hostPlatform.observeProvider(status)
    const background = status.performance && status.performance.background
    this.state.backgroundMode = ['freeze', 'slow'].includes(background) ? background : 'close'
    this.updateRendererStatus(status)
    if (status.state === 'starting' && this.state.running) {
      this.state.readyDeadline = Date.now() + CHROMIUM_PRESENTATION_TIMEOUT_MS
    } else if (status.state === 'ready') {
      this.state.readyDeadline = 0
      this.state.everReady = true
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

  startHostSceneObserver() {
    this.hostPlatform.startHostSceneObserver()
  }

  stopHostSceneObserver() {
    this.hostPlatform.stopHostSceneObserver()
  }

  publishVisibility(override) {
    if (!this.isChromium() || !this.state.session || !this.browserPlayer.setBrowserVisible) return
    const visible = override === false ? false : this.state.running &&
      this.component.pageVisible !== false && !(this.keyboardBridge && this.keyboardBridge.isActive())
    if (this.state.visibleSession === this.state.session && this.state.inputVisible === visible) return
    this.hostPlatform.refreshHostScene(override)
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
    return options.workdir || browserDataPath('chromium')
  }

  isKeyboardHostReturnPending() {
    if (!this.state.session || this.state.leaving || !this.browserPlayer.getBrowserStatus) return false
    const session = this.state.session
    try {
      const raw = this.browserPlayer.getBrowserStatus({ workdir: this.workdir() })
      const status = typeof raw === 'string' ? JSON.parse(raw) : raw
      const host = status && status.host
      // Retain only on fresh, session-bound native facts. This does not grant
      // input permission or synthesize the framework's missing onShow event.
      return this.state.session === session && status.state === 'ready' && status.session === session &&
        host && host.session === session && host.id === 'host-scene' && host.status === 'ready' &&
        Number.isFinite(host.ageMs) && host.ageMs >= 0 && host.ageMs <= 500 &&
        (host.foreground === true || host.keyboard === true || host.controlCenter === true)
    } catch (error) {
      return false
    }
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
    if (!this.isChromium()) { this.leaveFrame('不支持的浏览器引擎'); return }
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
        const displayOff = this.isDisplayOff()
        if (!this.isCurrentStart(entryToken)) return
        if (displayOff) { this.deferStart('display_off', entryToken); return }
        if (!this.state.readyDeadline) this.state.readyDeadline = Date.now() + CHROMIUM_PRESENTATION_TIMEOUT_MS
        const status = this.updateNativeStatus()
        if (!this.isCurrentStart(entryToken)) return
        if (status.state === 'stopping') { this.deferStart('owner_stopping', entryToken); return }
        this.state.ownerStopDeadline = 0
        this.state.waitingDisplay = false
        this.state.waitingStop = false
        this.startWatchdog()
        if (this.keyboardBridge) this.keyboardBridge.startPolling()
        return
      }
    } catch (err) {
      if (!this.isCurrentStart(entryToken)) return
      this.leaveFrame(err.message)
      return
    }

    this.state.waitingStop = false
    this.state.ownerStopDeadline = 0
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
        if (launched) {
          this.state.session = ''
          this.state.everReady = false
          this.state.readyDeadline = Date.now() + CHROMIUM_PRESENTATION_TIMEOUT_MS
          this.updateNativeStatus()
        }
        console.warn(`chromium browser pid ${pid}`)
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
    if (!displayOff) {
      if (!this.state.ownerStopDeadline) this.state.ownerStopDeadline = Date.now() + 15000
      if (Date.now() >= this.state.ownerStopDeadline) {
        this.leaveFrame('上次浏览器仍在清理，请稍后再打开')
        return
      }
    }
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
    this.state.ownerStopDeadline = 0
    this.state.awaitingReady = false
    this.state.readyDeadline = 0
  }

  startWatchdog() {
    if (this.state.watchdogTimer) return
    if (this.foregroundObserver) this.foregroundObserver.start(this.state.session)
    const token = ++this.state.watchdogToken
    const poll = () => {
      this.state.watchdogTimer = null
      this.watch()
      if (token === this.state.watchdogToken && !this.state.leaving) schedule()
    }
    const schedule = () => {
      const delay = this.state.awaitingReady ? 100 : 1000
      this.state.watchdogTimer = setTimeout(poll, delay)
    }
    schedule()
  }

  stopWatchdog() {
    this.officialKeyboardRetention = null
    this.stopHostSceneObserver()
    if (this.foregroundObserver) this.foregroundObserver.stop()
    this.state.watchdogToken += 1
    if (this.state.watchdogTimer) {
      clearTimeout(this.state.watchdogTimer)
      this.state.watchdogTimer = null
    }
  }

  officialKeyboardOwner(session) {
    const bridge = this.keyboardBridge
    const keyboard = bridge && bridge.state
    const request = keyboard && keyboard.activeRequest
    const ime = keyboard && keyboard.session
    const id = request && request.id
    const uuid = ime && ime.activeUuid
    const generation = keyboard && keyboard.generation
    if (typeof session !== 'string' || !/^[0-9a-f]{32}$/.test(session) ||
        typeof id !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id) ||
        typeof uuid !== 'string' || !uuid || typeof ime.isActive !== 'function') {
      this.officialKeyboardRetention = null
      return null
    }
    const now = Date.now()
    let retention = this.officialKeyboardRetention
    if (!retention || retention.session !== session || retention.request !== request ||
        retention.generation !== generation || retention.ime !== ime || retention.uuid !== uuid) {
      retention = { session, request, generation, ime, uuid, since: now }
      this.officialKeyboardRetention = retention
    }
    const current = () => {
      const observed = Date.now()
      return Number.isFinite(retention.since) && Number.isFinite(observed) && observed >= retention.since &&
        observed - retention.since < OFFICIAL_KEYBOARD_RETENTION_MS &&
        !this.state.leaving && this.state.session === session && this.officialKeyboardRetention === retention &&
        this.keyboardBridge === bridge && bridge.state === keyboard && keyboard.generation === generation &&
        keyboard.activeRequest === request && request.id === id && request.session === session &&
        keyboard.activeBackend === 'global' && ['opening', 'active'].includes(keyboard.phase) &&
        keyboard.session === ime && ime.activeUuid === uuid && ime.isActive()
    }
    return current() ? { session, id, backend: 'global', uuid, current } : null
  }

  watch() {
    if (this.state.starting || this.state.leaving || this.component.updateInstallBusy) return
    try {
      const status = this.updateNativeStatus()
      if (status.state === 'ready' && this.foregroundObserver && this.state.backgroundMode === 'close') {
        this.foregroundObserver.start(this.state.session)
        const keyboardActive = !!(this.keyboardBridge && this.keyboardBridge.isActive())
        const inputState = status.host && status.host.session === status.session &&
          status.host.id === 'host-scene' ? status.host : null
        if (this.foregroundObserver.observe(this.state.session, this.component.pageVisible !== false,
          keyboardActive, inputState, this.officialKeyboardOwner(this.state.session))) {
          console.warn('browser host departure confirmed; stopping owned session')
          this.leaveFrame('浏览器已关闭')
          return
        }
      }
      if (status.state === 'ready' && this.component.updateRestoreOperation && this.browserPlayer.updateInstall) {
        const operation = this.component.updateRestoreOperation
        this.component.updateRestoreOperation = ''
        this.browserPlayer.updateInstall({ action: 'ack', operation }).catch(() => { this.component.updateRestoreOperation = operation })
      }
      if (status.state === 'starting' || status.state === 'ready' || status.state === 'stopping') return
      if (status.state === 'error') throw new Error(status.reason || '浏览器状态错误')
    } catch (err) {
      this.leaveFrame(err.message)
      return
    }
    this.state.running = false
    const status = this.consumeExitStatus()
    if (status.reason === 'update_install' && status.code === 71 && this.component.onNativeUpdateExit) {
      this.component.onNativeUpdateExit()
      return
    }
    if (status.reason === 'rotation_change') {
      this.restartForRotation(status.browserMode)
      return
    }
    this.leaveFrame(status.message, status.reason)
  }

  consumeExitStatus() {
    const parse = raw => parseBrowserExitStatus(raw, this.state.everReady)
    if (!this.browserPlayer.consumeBrowserExitStatus) return parse('')
    try {
      const raw = this.browserPlayer.consumeBrowserExitStatus({ workdir: this.workdir() })
      if (raw && this.state.session) {
        const value = typeof raw === 'string' ? JSON.parse(raw) : raw
        if (value.session !== this.state.session) return parse('')
        if (value.everReady === true) this.state.everReady = true
      }
      return parse(raw)
    } catch (err) {
      console.warn(`consume browser exit status failed ${err}`)
      return parse('')
    }
  }

  restartForRotation(browserMode) {
    const mode = normalizeBrowserMode(browserMode)
    this.stopWatchdog()
    this.cancelPendingStart()
    const token = this.state.startToken
    this.state.running = false
    this.state.session = ''
    this.state.everReady = false
    this.state.browserModeOverride = mode
    this.state.rotationRestartCount += 1
    if (this.keyboardBridge) {
      this.keyboardBridge.stopPolling()
      this.keyboardBridge.cancelActiveRequest('rotation change')
    }
    console.warn(`chromium rotation restart mode=${mode} count=${this.state.rotationRestartCount}`)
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
    if (!workdir || !this.isChromium()) return
    const session = this.state.session
    const options = session ? { workdir, session } : { workdir }
    const request = (attempt) => {
      try {
        if (this.browserPlayer.stopBrowser(options) === true) return
      } catch (err) {
        console.warn(`stop browser failed ${err}`)
      }
      // A retry must never resolve the current owner by workdir alone.
      if (session && attempt < 2) setTimeout(() => request(attempt + 1), 100 * (attempt + 1))
    }
    request(0)
  }

  leaveFrame(reason, exitReason = '') {
    if (this.state.leaving) return
    this.state.leaving = true
    this.state.exitMessage = reason || 'stopped'
    this.state.exitReason = exitReason
    this.state.returnDeadline = Date.now() + 15000
    console.warn(`chromium leave frame: ${reason}`)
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
        if (options.directLaunch && this.state.exitReason === 'user_shutdown') {
          const raw = this.browserPlayer.getBrowserStatus({ workdir: this.workdir() })
          const status = typeof raw === 'string' ? JSON.parse(raw) : raw
          if (!status || (this.state.session && status.session !== this.state.session))
            throw new Error('退出会话已变化，未关闭应用')
          if (['starting', 'ready', 'stopping'].includes(status.state)) {
            if (Date.now() >= this.state.returnDeadline) throw new Error('浏览器资源仍在释放，请稍后重试')
            this.scheduleReturn()
            return
          }
          if (status.state !== 'exited') throw new Error('无法确认浏览器已退出')
          if (this.component.closeBrowserApplication) {
            this.component.closeBrowserApplication()
            return
          }
          throw new Error('返回系统桌面接口不可用')
        }
        $falcon.navTo(options.returnPage || 'browser', {
          browserStatus: this.state.exitMessage,
          browserMode: LAST_BROWSER_MODE,
          autoLaunchBlocked: true,
        })
      } catch (err) {
        console.warn(`nav browser failed ${err}`)
        if (options.directLaunch) $falcon.navTo('browser', {
          browserStatus: err && err.message || this.state.exitMessage,
          browserMode: LAST_BROWSER_MODE, autoLaunchBlocked: true,
        })
      }
    }, 100)
  }
}

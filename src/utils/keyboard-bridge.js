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
import { KeyboardSession } from './keyboard'
import { keyboardBackendOverride } from './display-resolver'
import { normalizeKeyboardEvent, parseTextEditResult } from './keyboard-event'

const TEXTAREA_PROBE_MS = 1500
const NATIVE_UI_RETRY_MS = 250
const NATIVE_UI_MAX_RETRIES = 8
const BACKEND_SWITCH_SETTLE_MS = 250
const TEXTAREA_RETURN_CANCEL_MS = 800
const TEXTAREA_READ_TIMEOUT_MS = 1500
const COMPLETION_TIMEOUT_MS = 15000
// Native keeps a keyboard request alive for up to 120 seconds. Remember a
// locally completed request beyond that window so a delayed/missing
// completion file cannot reopen the same keyboard session.
const COMPLETED_REQUEST_TTL_MS = 130000
const RESPONSE_RETRY_DELAYS_MS = [100, 250, 500, 1000, 1500, 2000, 2500]
const WRITE_POLICIES = {
  update: { pending: 'pendingUpdate', timer: 'updateRetryTimer', attempt: 'updateRetryAttempt', delays: [50, 200, 750] },
  response: { pending: 'pendingResponse', timer: 'responseRetryTimer', attempt: 'responseRetryAttempt', delays: RESPONSE_RETRY_DELAYS_MS },
}

export function createKeyboardBridgeState() {
  return {
    profileMode: 'auto',
    profileSource: 'probe',
    profileOverride: 'auto',
    phase: 'idle',
    session: null,
    pollTimer: null,
    pollTick: 0,
    activeRequest: null,
    activeBackend: '',
    attemptedBackends: {},
    probeTimer: null,
    focusTimer: null,
    inactiveTimer: null,
    generation: 0,
    backendSwitchTimer: null,
    returnCancelTimer: null,
    sequence: 0,
    lastUpdateText: null,
    completionDeadline: 0,
    responseRetryTimer: null,
    responseRetryAttempt: 0,
    pendingResponse: null,
    updateRetryTimer: null,
    updateRetryAttempt: 0,
    pendingUpdate: null,
    completedRequestIds: {},
    textareaVisible: false,
    textareaFocused: false,
    textareaBlurred: false,
    textareaValue: '',
    textareaInputType: 'ZhCNPreferred',
    textareaMaxlength: 512,
    textareaSeenInput: false,
    textareaPanelSeen: false,
    textareaCommitPending: false,
    textareaCommitError: false,
    terminalReadTimer: null,
    nativeUiRetries: 0,
    nativeUiStatus: '',
  }
}

export class KeyboardBridge {
  constructor(component, browserPlayer, workdirGetter, runningGetter) {
    this.component = component
    this.browserPlayer = browserPlayer
    this.workdirGetter = workdirGetter
    this.runningGetter = runningGetter
  }

  get state() {
    return this.component.keyboard
  }

  workdir() {
    return this.workdirGetter ? this.workdirGetter() : ''
  }

  captureOwner() {
    const state = this.state
    return { state, generation: state.generation, request: state.activeRequest,
      session: state.session, browserSession: this.component.browser.session }
  }

  ownsOwner(owner) {
    return this.state === owner.state && this.state.generation === owner.generation &&
      this.state.activeRequest === owner.request && this.state.session === owner.session &&
      this.component.browser.session === owner.browserSession
  }

  setup() {
    if (this.component.systemKeyboardEnabled === false) return
    if (!this.workdir()) {
      console.warn('keyboard bridge disabled: browser workdir is unavailable')
      return
    }
    this.readProfile()
    if (this.state.session) return
    this.state.session = new KeyboardSession({
      onConfirm: (text) => {
        if (this.state.activeBackend !== 'global') return
        if (this.markBackendSuccess('global', 'confirmed') === false) return
        this.finishRequest(true, text)
      },
      onCancel: () => {
        if (this.state.activeBackend !== 'global') return
        if (this.markBackendSuccess('global', 'cancelled') === false) return
        this.finishRequest(false, '')
      },
    })
    this.state.session.mount()
  }

  teardown() {
    const owner = this.captureOwner()
    this.stopPolling()
    this.clearBackendTimers()
    this.clearResponseRetryTimer()
    if (this.state.activeRequest && this.state.phase !== 'responding') {
      this.writeResponse(false, '')
    }
    if (!this.ownsOwner(owner)) {
      if (owner.session && this.state.session !== owner.session) owner.session.unmount()
      return
    }
    this.state.session = null
    const detached = this.captureOwner()
    if (owner.session) owner.session.unmount()
    if (this.ownsOwner(detached)) this.resetActiveRequest('teardown', false)
  }

  readProfile() {
    let profile = null
    this.state.profileOverride = keyboardBackendOverride()
    try {
      if (this.browserPlayer.getKeyboardProfile) {
        const raw = this.browserPlayer.getKeyboardProfile({
          workdir: this.workdir(),
          override: this.state.profileOverride,
        }) || ''
        profile = raw ? JSON.parse(raw) : null
      }
    } catch (err) {
      console.warn(`read keyboard profile failed ${err}`)
    }
    const mode = profile && `${profile.mode || ''}`
    this.state.profileMode = mode === 'textarea' || mode === 'global' ? mode : 'auto'
    this.state.profileSource = profile && profile.source ? `${profile.source}` : 'probe'
    console.warn(`keyboard profile mode=${this.state.profileMode} source=${this.state.profileSource} override=${this.state.profileOverride}`)
  }

  reportBackend(backend, successful, evidence) {
    if (!this.browserPlayer.reportKeyboardBackend || this.state.profileOverride !== 'auto') return
    try {
      this.browserPlayer.reportKeyboardBackend({
        workdir: this.workdir(),
        backend,
        successful: !!successful,
        evidence: evidence || '',
      })
    } catch (err) {
      console.warn(`report keyboard backend failed ${err}`)
    }
  }

  markBackendSuccess(backend, evidence) {
    if (!backend || this.state.activeBackend !== backend || this.component.browser.leaving ||
        !this.ownsRequestSession(this.state.activeRequest) ||
        (this.runningGetter && !this.runningGetter())) return false
    const owner = this.captureOwner()
    this.clearProbeTimer()
    if (this.state.profileOverride === 'auto') {
      const shouldPersist = this.state.profileMode !== backend ||
        this.state.profileSource !== 'learned'
      this.state.profileMode = backend
      this.state.profileSource = 'learned'
      if (shouldPersist) this.reportBackend(backend, true, evidence)
    }
    if (!this.ownsOwner(owner)) return false
    console.warn(`keyboard backend ready backend=${backend} evidence=${evidence || ''} id=${this.state.activeRequest ? this.state.activeRequest.id : ''}`)
    return true
  }

  startPolling() {
    if (this.component.systemKeyboardEnabled === false) return
    if (this.state.pollTimer) return
    this.state.pollTimer = setInterval(() => this.onPollTick(), 200)
    this.pollRequest()
  }

  stopPolling() {
    if (!this.state.pollTimer) return
    clearInterval(this.state.pollTimer)
    this.state.pollTimer = null
  }

  onPollTick() {
    this.state.pollTick += 1
    this.pruneCompletedRequests()
    if (this.state.activeRequest) {
      if (this.component.browser.leaving || !this.ownsRequestSession(this.state.activeRequest) ||
          (this.runningGetter && !this.runningGetter())) {
        this.cancelActiveRequest('browser session invalidated')
        return
      }
      const owner = this.captureOwner()
      this.pollCompletion()
      if (!this.ownsOwner(owner)) return
      if (this.state.phase === 'responding' && this.state.completionDeadline > 0 &&
          Date.now() >= this.state.completionDeadline) {
        console.warn(`keyboard completion timeout id=${this.state.activeRequest.id}`)
        this.resetActiveRequest('completion timeout')
      }
      return
    }
    if (this.state.pollTick % 3 === 0) this.pollRequest()
  }

  reconcileActiveRequest() {
    if (this.state.activeRequest) {
      this.pollCompletion()
      return false
    }
    this.pollRequest()
    return false
  }

  pollCompletion() {
    const owner = this.captureOwner()
    const request = owner.request
    if (!request || !request.id || !this.browserPlayer.pollKeyboardCompletion) return
    let raw = ''
    try {
      raw = this.browserPlayer.pollKeyboardCompletion({
        workdir: this.workdir(),
        id: request.id,
      }) || ''
    } catch (err) {
      console.warn(`poll keyboard completion failed ${err}`)
      return
    }
    if (!this.ownsOwner(owner) || !raw) return
    let completion = null
    try {
      completion = JSON.parse(raw)
    } catch (err) {
      console.warn(`parse keyboard completion failed id=${request.id} ${err}`)
      return
    }
    if (!completion || `${completion.id || ''}` !== `${request.id}` ||
        !['confirmed', 'cancelled', 'expired', 'superseded', 'failed'].includes(completion.status)) return
    if (!this.ownsRequestSession(request) || completion.session !== request.session) {
      const ignored = `${request.id}:${completion.session || ''}`
      if (this.ignoredSessionCompletion !== ignored) {
        this.ignoredSessionCompletion = ignored
        console.warn(`keyboard ignored stale browser completion id=${request.id}`)
      }
      return
    }
    this.ignoredSessionCompletion = ''
    try {
      if (this.browserPlayer.ackKeyboardCompletion) {
        const acknowledged = this.browserPlayer.ackKeyboardCompletion({
          workdir: this.workdir(),
          id: request.id,
        })
        if (acknowledged === false) return
      }
    } catch (err) {
      console.warn(`ack keyboard completion failed id=${request.id} ${err}`)
      return
    }
    if (!this.ownsOwner(owner)) return
    console.warn(`keyboard completion id=${request.id} status=${completion.status} detail=${completion.detail || ''}`)
    this.resetActiveRequest(`native ${completion.status}`)
  }

  optionsForRequest(request) {
    const kind = request && request.kind ? `${request.kind}` : ''
    const text = request && request.text != null ? `${request.text}` : ''
    const placeholder = request && request.placeholder
      ? `${request.placeholder}`
      : (kind === 'web_input' ? '请输入内容' : '输入网址或搜索')
    const inputType = request && request.inputType
      ? `${request.inputType}`
      : (kind === 'web_input' ? 'ZhCNPreferred' : 'EnUSPreferred')
    let maxlength = request && request.maxlength != null ? Number(request.maxlength) : 512
    if (!Number.isFinite(maxlength)) maxlength = 512
    return {
      text,
      placeholder,
      maxlength,
      inputType,
      multiLinesEditVisible: !!(request && request.multiLinesEditVisible),
      stripNewlines: !(request && request.multiLinesEditVisible),
      confirmButtonDisabledOnTextEmpty: false,
      enterButtonText: '确认',
    }
  }

  preferredBackend() {
    return this.state.profileMode === 'global' ? 'global' : 'textarea'
  }

  openBackend(request, backend) {
    if (this.component.browser.leaving || this.state.activeRequest !== request ||
        !this.ownsRequestSession(request) || (this.runningGetter && !this.runningGetter())) return false
    this.state.activeBackend = backend
    this.state.attemptedBackends[backend] = true
    return backend === 'textarea' ? this.openTextarea(request) : this.openGlobal(request)
  }

  openTextarea(request) {
    const options = this.optionsForRequest(request)
    this.state.textareaValue = options.text
    this.state.textareaInputType = options.inputType
    this.state.textareaMaxlength = options.maxlength || 512
    this.state.textareaVisible = true
    this.state.textareaFocused = false
    this.state.textareaBlurred = false
    this.state.textareaSeenInput = false
    this.state.textareaPanelSeen = false
    this.state.textareaCommitError = false
    this.state.nativeUiRetries = 0
    this.state.nativeUiStatus = ''
    this.state.phase = 'opening'
    console.warn(`keyboard textarea request id=${request.id} kind=${request.kind || ''} type=${options.inputType}`)
    const generation = this.state.generation
    const focusTimer = setTimeout(() => {
      if (generation !== this.state.generation || this.state.activeRequest !== request ||
          this.state.focusTimer !== focusTimer) return
      this.state.focusTimer = null
      if (this.component.browser.leaving || !this.ownsRequestSession(request) ||
          (this.runningGetter && !this.runningGetter())) return
      if (!this.isCurrentRequest(request.id) || this.state.activeBackend !== 'textarea' ||
          this.state.phase !== 'opening') return
      this.state.textareaFocused = true
      try {
        const field = this.component.$refs.keyboardTextarea
        // Transfer native UTF-16 caret metadata. Old requests default to the
        // end, since a fresh Y07 textarea otherwise starts at zero. This does
        // not claim noncollapsed range-selection support.
        if (field && typeof field.setCursorPosition === 'function') {
          try { field.setCursorPosition(this.textareaInitialCursor(request, options.text)) }
          catch (error) { console.warn(`keyboard textarea initial cursor unavailable id=${request.id}`) }
        }
        if (generation !== this.state.generation || this.state.activeRequest !== request) return
        if (field && field.focus) field.focus()
      } catch (err) {
        console.warn(`keyboard textarea focus failed ${err}`)
        if (generation !== this.state.generation || this.state.activeRequest !== request) return
        this.failBackend('textarea', 'focus_error')
        return
      }
      if (generation !== this.state.generation || this.state.activeRequest !== request) return
      this.startTextareaProbe(request.id)
    }, 0)
    this.state.focusTimer = focusTimer
    return true
  }

  textareaInitialCursor(request, text) {
    const start = request.selectionStart, end = request.selectionEnd
    const boundary = index => Number.isInteger(index) && index >= 0 && index <= text.length &&
      !(index > 0 && index < text.length && text.charCodeAt(index - 1) >= 0xd800 &&
        text.charCodeAt(index - 1) <= 0xdbff && text.charCodeAt(index) >= 0xdc00 && text.charCodeAt(index) <= 0xdfff)
    if (request.selectionUnit === 'utf16' && boundary(start) && boundary(end)) {
      if (start !== end) console.warn(`keyboard textarea initial range not transferred id=${request.id}`)
      return end
    }
    return text.length
  }

  startTextareaProbe(requestId, delay = TEXTAREA_PROBE_MS) {
    if (!this.isCurrentRequest(requestId) || this.state.activeBackend !== 'textarea' ||
        this.state.phase !== 'opening') return
    this.clearProbeTimer()
    const request = this.state.activeRequest
    const generation = this.state.generation
    const probeTimer = setTimeout(() => {
      if (generation !== this.state.generation || this.state.activeRequest !== request ||
          this.state.probeTimer !== probeTimer) return
      this.state.probeTimer = null
      if (!this.isCurrentRequest(requestId) || this.state.activeBackend !== 'textarea' ||
          this.state.phase !== 'opening') return
      const owner = this.captureOwner()
      const state = this.readNativeInputState(request)
      if (!this.ownsOwner(owner)) return
      if (state) {
        const status = `${state.status}:${state.foreground === true}:${state.keyboard === true}:${state.controlCenter === true}`
        if (status !== this.state.nativeUiStatus) {
          this.state.nativeUiStatus = status
          console.warn(`keyboard textarea visibility id=${requestId} status=${status}`)
        }
      }
      if (state && state.status !== 'unsupported') {
        if (state.status === 'ready' && state.foreground === true && state.keyboard === true) {
          if (!this.state.textareaPanelSeen) console.warn(`keyboard textarea panel observed id=${requestId}`)
          this.state.textareaPanelSeen = true
          this.state.nativeUiRetries = 0
          this.startTextareaProbe(requestId, NATIVE_UI_RETRY_MS)
          return
        }
        if (state.status === 'ready' && state.foreground === true && state.controlCenter === false &&
            state.keyboard === false) {
          if (this.state.textareaPanelSeen) {
            // No input/terminal was received while opening. Dismiss unchanged
            // input, not a second global editor and not a fabricated confirm.
            console.warn(`keyboard textarea panel dismissed before input id=${requestId}`)
            this.finishRequest(false, '')
            return
          }
        } else {
          this.state.nativeUiRetries += 1
          if (this.state.nativeUiRetries <= NATIVE_UI_MAX_RETRIES) {
            this.startTextareaProbe(requestId, NATIVE_UI_RETRY_MS)
          } else {
            console.warn(`keyboard textarea native visibility unavailable id=${requestId}`)
            this.finishRequest(false, '')
          }
          return
        }
      }
      console.warn(`keyboard textarea probe timeout id=${requestId}`)
      this.failBackend('textarea', 'probe_timeout')
    }, delay)
    this.state.probeTimer = probeTimer
  }

  readNativeInputState(request) {
    if (!this.ownsRequestSession(request) || !this.browserPlayer.getHostInputState) return null
    try {
      const raw = this.browserPlayer.getHostInputState({ workdir: this.workdir(),
        session: request.session || '', id: request.id })
      const value = typeof raw === 'string' ? JSON.parse(raw) : null
      if (!value || value.session !== request.session || value.id !== request.id) return { status: 'uncertain' }
      if (['ready', 'unsupported'].includes(value.status) &&
          (!Number.isFinite(value.ageMs) || value.ageMs < 0 || value.ageMs > 500)) {
        return { status: 'uncertain' }
      }
      return value
    } catch (error) {
      console.warn(`keyboard native visibility read failed id=${request.id}`)
      return { status: 'uncertain' }
    }
  }

  openGlobal(request) {
    const session = this.state.session
    const generation = this.state.generation
    const current = () => generation === this.state.generation &&
      this.state.activeRequest === request && this.state.session === session &&
      this.state.activeBackend === 'global'
    if (!session || !current()) return false
    this.closeTextarea()
    if (!current()) return false
    this.state.phase = 'opening'
    const uuid = session.open(this.optionsForRequest(request))
    if (!current()) return false
    // Some legacy IMEs provide no visibility/input events. A UUID is only
    // acceptance, but silence is not evidence of failure while the user types.
    if (uuid) this.clearProbeTimer()
    console.warn(`keyboard global request id=${request.id} kind=${request.kind || ''} uuid=${uuid || ''}`)
    if (!uuid) this.failBackend('global', 'empty_uuid')
    return !!uuid
  }

  failBackend(backend, evidence) {
    const request = this.state.activeRequest
    if (!request || this.state.activeBackend !== backend || this.state.phase !== 'opening') return
    const owner = this.captureOwner()
    this.reportBackend(backend, false, evidence)
    if (!this.ownsOwner(owner) || this.state.phase !== 'opening') return
    if (backend === 'global' && this.state.session && this.state.session.isActive()) {
      this.state.session.close()
    }
    if (backend === 'textarea') this.closeTextarea()
    if (!this.ownsOwner(owner) || this.state.phase !== 'opening') return
    const fallback = backend === 'textarea' ? 'global' : 'textarea'
    const allowFallback = this.state.profileOverride === 'auto' && !this.state.attemptedBackends[fallback]
    if (!allowFallback) {
      this.finishRequest(false, '')
      return
    }
    this.state.phase = 'opening'
    this.clearBackendSwitchTimer()
    const timer = setTimeout(() => {
      if (this.state.backendSwitchTimer !== timer) return
      this.state.backendSwitchTimer = null
      if (!this.ownsOwner(owner) || this.state.phase !== 'opening') return
      console.warn(`keyboard backend fallback from=${backend} to=${fallback} id=${request.id}`)
      this.openBackend(request, fallback)
    }, BACKEND_SWITCH_SETTLE_MS)
    this.state.backendSwitchTimer = timer
  }

  clearProbeTimer() {
    if (!this.state.probeTimer) return
    clearTimeout(this.state.probeTimer)
    this.state.probeTimer = null
  }

  clearBackendSwitchTimer() {
    if (!this.state.backendSwitchTimer) return
    clearTimeout(this.state.backendSwitchTimer)
    this.state.backendSwitchTimer = null
  }

  clearReturnCancelTimer() {
    if (!this.state.returnCancelTimer) return
    clearTimeout(this.state.returnCancelTimer)
    this.state.returnCancelTimer = null
  }

  clearBackendTimers() {
    this.clearTextareaTerminalRead()
    this.clearPendingUpdate()
    this.clearProbeTimer()
    this.clearBackendSwitchTimer()
    this.clearReturnCancelTimer()
    for (const key of ['focusTimer', 'inactiveTimer']) {
      if (this.state[key] != null) clearTimeout(this.state[key])
      this.state[key] = null
    }
  }

  clearResponseRetryTimer() {
    this.clearWriteRetryTimer('response')
  }

  clearWriteRetryTimer(kind) {
    const key = WRITE_POLICIES[kind].timer
    if (this.state[key] == null) return
    clearTimeout(this.state[key])
    this.state[key] = null
  }

  clearPendingUpdate() {
    this.clearWriteRetryTimer('update')
    this.state.pendingUpdate = null
    this.state.updateRetryAttempt = 0
  }

  closeTextarea() {
    const owner = this.captureOwner()
    this.clearTextareaTerminalRead()
    this.clearProbeTimer()
    // Remove native focus before unmounting. Merely changing Vue's focus/v-if
    // fields can leave the legacy component's input-method session attached.
    if (this.state.textareaVisible || this.state.textareaFocused) {
      try {
        const field = this.component.$refs && this.component.$refs.keyboardTextarea
        if (field && field.blur) field.blur()
      } catch (error) {
        console.warn(`keyboard textarea native blur failed ${error}`)
      }
    }
    if (!this.ownsOwner(owner)) return
    this.state.textareaFocused = false
    this.state.textareaVisible = false
    this.state.textareaBlurred = false
    this.state.textareaSeenInput = false
    this.state.textareaPanelSeen = false
    this.state.nativeUiRetries = 0
    this.state.nativeUiStatus = ''
  }

  closeLocalKeyboard() {
    const owner = this.captureOwner()
    if (owner.session && owner.session.isActive()) {
      if (!this.ownsOwner(owner)) return
      owner.session.close()
    }
    if (this.ownsOwner(owner)) this.closeTextarea()
  }

  onTextareaInput(value) {
    if (!this.state.activeRequest || this.state.activeBackend !== 'textarea' ||
        this.state.phase === 'responding') return
    const normalized = normalizeKeyboardEvent(value)
    if (!normalized.found) {
      console.warn('keyboard textarea input ignored: no text field')
      return
    }
    if (this.markBackendSuccess('textarea', 'input') === false) return
    this.state.phase = 'active'
    this.state.textareaValue = normalized.text
    this.state.textareaSeenInput = true
    this.state.textareaCommitError = false
    if (this.state.lastUpdateText === normalized.text) return
    this.state.lastUpdateText = normalized.text
    this.state.sequence += 1
    this.updateRequest(normalized.text, this.state.sequence)
  }

  onTextareaConfirm(value) {
    if (!this.state.activeRequest || this.state.activeBackend !== 'textarea' ||
        this.state.phase === 'responding') return
    const normalized = normalizeKeyboardEvent(value)
    if (this.markBackendSuccess('textarea', 'confirm') === false) return
    const text = normalized.found ? normalized.text : this.state.textareaValue
    this.finishRequest(true, text)
  }

  clearTextareaTerminalRead() {
    if (this.state.terminalReadTimer != null) clearTimeout(this.state.terminalReadTimer)
    this.state.terminalReadTimer = null
    this.state.textareaCommitPending = false
  }

  confirmTextarea() {
    if (!this.state.activeRequest || this.state.activeBackend !== 'textarea' ||
        !['opening', 'active'].includes(this.state.phase) || this.state.textareaCommitPending) return false
    this.state.textareaCommitPending = true
    this.state.textareaCommitError = false
    this.clearReturnCancelTimer()
    this.readTextareaTerminal(this.captureOwner(), 0)
    return true
  }

  readTextareaTerminal(owner, attempt) {
    if (!this.ownsOwner(owner) || this.state.activeBackend !== 'textarea' ||
        !['opening', 'active'].includes(this.state.phase)) return
    const sequence = this.state.sequence
    const fail = () => {
      if (!this.ownsOwner(owner)) return
      this.clearTextareaTerminalRead()
      this.state.textareaCommitError = true
      console.warn(`keyboard owned confirm read failed id=${owner.request.id}`)
    }
    const timer = setTimeout(() => {
      if (this.ownsOwner(owner) && this.state.terminalReadTimer === timer) fail()
    }, TEXTAREA_READ_TIMEOUT_MS)
    this.state.terminalReadTimer = timer
    try {
      const field = this.component.$refs && this.component.$refs.keyboardTextarea
      if (!field || typeof field.getValue !== 'function') { fail(); return }
      field.getValue(value => {
        if (!this.ownsOwner(owner) || this.state.terminalReadTimer !== timer ||
            !['opening', 'active'].includes(this.state.phase)) return
        clearTimeout(timer)
        this.state.terminalReadTimer = null
        if (sequence !== this.state.sequence) {
          // A public getter can reply after a newer input notification. Read
          // again rather than overwriting that input with an older snapshot.
          if (attempt < 2) this.readTextareaTerminal(owner, attempt + 1)
          else fail()
          return
        }
        // getValue strings are complete literal text, not serialized events.
        const decoded = normalizeKeyboardEvent(typeof value === 'string' ? { value } : value)
        if (!decoded.found) { fail(); return }
        if ((this.state.textareaSeenInput || this.state.textareaPanelSeen) &&
            this.markBackendSuccess('textarea', 'owned_confirm') === false) {
          if (this.ownsOwner(owner)) fail()
          return
        }
        if (!this.ownsOwner(owner)) return
        console.warn(`keyboard owned confirm id=${owner.request.id} sequence=${sequence}`)
        this.finishRequest(true, decoded.text)
      })
    } catch (error) {
      // A native callback may complete synchronously before the call returns.
      if (this.state.terminalReadTimer === timer) fail()
    }
  }

  cancelTextarea() {
    if (!this.state.activeRequest || this.state.activeBackend !== 'textarea' ||
        !['opening', 'active'].includes(this.state.phase)) return false
    console.warn(`keyboard owned cancel id=${this.state.activeRequest.id}`)
    this.finishRequest(false, '')
    return true
  }

  onTextareaFinished(value) {
    if (!this.state.activeRequest || this.state.activeBackend !== 'textarea' ||
        this.state.phase === 'responding') return
    const result = parseTextEditResult(value)
    if (!result.terminal) {
      if (result.found) this.onTextareaInput({ value: result.text })
      return
    }
    if (this.markBackendSuccess('textarea', 'textEditFinished') === false) return
    if (!result.confirmed) {
      this.finishRequest(false, '')
      return
    }
    const text = result.found ? result.text : this.state.textareaValue
    this.finishRequest(true, text)
  }

  onTextareaFocus() {
    this.state.textareaFocused = true
    this.state.textareaBlurred = false
    this.clearReturnCancelTimer()
    console.warn('keyboard textarea focused')
  }

  onTextareaBlur() {
    this.state.textareaFocused = false
    this.state.textareaBlurred = true
    console.warn('keyboard textarea blurred; waiting for page return or terminal event')
  }

  onPageHide() {
    if (!this.isActive()) return false
    if (['textarea', 'global'].includes(this.state.activeBackend) &&
        (this.state.phase === 'opening' || this.state.phase === 'active')) {
      if (this.markBackendSuccess(this.state.activeBackend, 'page_hide') === false) return true
      this.state.phase = 'active'
    }
    return true
  }

  onPageShow() {
    this.clearReturnCancelTimer()
    if (!this.state.activeRequest || this.state.activeBackend !== 'textarea' ||
        !this.state.textareaBlurred || this.state.phase === 'responding' ||
        this.state.textareaCommitPending) return
    const owner = this.captureOwner()
    const requestId = owner.request.id
    const timer = setTimeout(() => {
      if (this.state.returnCancelTimer !== timer) return
      this.state.returnCancelTimer = null
      if (!this.ownsOwner(owner) || this.state.textareaFocused ||
          !this.state.textareaBlurred || this.state.phase === 'responding' ||
          this.state.textareaCommitPending) return
      console.warn(`keyboard textarea cancelled after page return id=${requestId}`)
      this.finishRequest(false, '')
    }, TEXTAREA_RETURN_CANCEL_MS)
    this.state.returnCancelTimer = timer
  }

  ownsRequestSession(request) {
    const session = this.component.browser.session
    return !!request && typeof session === 'string' && /^[0-9a-f]{32}$/.test(session) &&
      request.session === session
  }

  updateRequest(text, sequence) {
    const request = this.state.activeRequest
    if (!request || !request.id || !this.ownsRequestSession(request) || !this.browserPlayer.updateKeyboardRequest) return
    this.clearPendingUpdate()
    this.state.pendingUpdate = { request, generation: this.state.generation, text, sequence }
    this.publishPendingWrite('update')
  }

  pollRequest() {
    if (this.component.systemKeyboardEnabled === false || this.component.browser.leaving ||
        this.state.phase !== 'idle') return
    if (!this.browserPlayer.pollKeyboardRequest || !this.state.session) return
    if (this.runningGetter && !this.runningGetter()) return
    const owner = this.captureOwner()

    let raw = ''
    try {
      raw = this.browserPlayer.pollKeyboardRequest({ workdir: this.workdir() }) || ''
    } catch (err) {
      console.warn(`poll keyboard request failed ${err}`)
      return
    }
    if (!this.ownsOwner(owner) || this.component.browser.leaving || this.state.phase !== 'idle' ||
        (this.runningGetter && !this.runningGetter()) || !raw) return
    let request = null
    try {
      request = JSON.parse(raw)
    } catch (err) {
      console.warn(`parse keyboard request failed ${err}`)
      return
    }
    if (!request || !request.id || this.state.completedRequestIds[request.id]) return
    if (!this.ownsRequestSession(request)) {
      const ignored = `${request.id}:${request.session || ''}`
      if (this.ignoredSessionRequest !== ignored) {
        this.ignoredSessionRequest = ignored
        console.warn(`keyboard ignored stale browser session request id=${request.id}`)
      }
      return
    }
    this.ignoredSessionRequest = ''

    this.state.generation += 1
    this.state.activeRequest = request
    this.state.activeBackend = ''
    this.state.attemptedBackends = {}
    this.state.sequence = 0
    this.state.lastUpdateText = request.text == null ? '' : `${request.text}`
    this.state.completionDeadline = 0
    const active = this.captureOwner()
    if (this.component.onKeyboardBridgeActive) this.component.onKeyboardBridgeActive()
    if (!this.ownsOwner(active)) return
    console.warn(`keyboard request id=${request.id} kind=${request.kind || ''} preferred=${this.preferredBackend()}`)
    this.openBackend(request, this.preferredBackend())
  }

  writeResponse(confirmed, text) {
    const request = this.state.activeRequest
    if (!request || !request.id || !this.ownsRequestSession(request)) return false
    try {
      const result = this.browserPlayer.respondKeyboardRequest({
        workdir: this.workdir(),
        id: request.id,
        session: request.session || '',
        sequence: this.state.sequence,
        confirmed: !!confirmed,
        text: confirmed ? text : '',
      })
      if (result === false) return false
      console.warn(`keyboard ${confirmed ? 'confirmed' : 'cancelled'} id=${request.id} backend=${this.state.activeBackend} kind=${request.kind || ''} sequence=${this.state.sequence}`)
      return true
    } catch (err) {
      console.warn(`respond keyboard request failed ${err}`)
      return false
    }
  }

  publishPendingResponse() {
    this.publishPendingWrite('response')
  }

  publishPendingWrite(kind) {
    const policy = WRITE_POLICIES[kind]
    const payload = this.state[policy.pending]
    if (!payload) return
    const request = payload.request
    const terminal = kind === 'response'
    const current = () => this.state[policy.pending] === payload &&
      this.state.activeRequest === request && this.state.generation === payload.generation &&
      this.ownsRequestSession(request) && (terminal ? this.state.phase === 'responding' :
        this.state.activeBackend === 'textarea' && ['opening', 'active'].includes(this.state.phase))
    if (!current()) {
      this.clearWriteRetryTimer(kind)
      this.state[policy.pending] = null
      this.state[policy.attempt] = 0
      return
    }
    this.clearWriteRetryTimer(kind)
    let successful = false
    try {
      if (terminal) successful = this.writeResponse(payload.confirmed, payload.text)
      else {
        successful = this.browserPlayer.updateKeyboardRequest({
          workdir: this.workdir(), id: request.id, session: request.session || '',
          sequence: payload.sequence, text: payload.text,
        }) !== false
      }
    } catch (err) {
      console.warn(`keyboard ${kind} write failed ${err}`)
    }
    // Native methods may synchronously replace the page/request. Neither a
    // successful old return nor its error owns the replacement's pending write.
    if (!current()) return
    if (successful) {
      if (!terminal) console.warn(`keyboard update id=${request.id} backend=${this.state.activeBackend} kind=${request.kind || ''} sequence=${payload.sequence} units=${payload.text.length}`)
      this.state[policy.pending] = null
      this.state[policy.attempt] = 0
      if (terminal) this.closeLocalKeyboard()
      return
    }
    const attempt = this.state[policy.attempt]
    if (attempt >= policy.delays.length) {
      this.state[policy.pending] = null
      this.state[policy.attempt] = 0
      console.warn(`keyboard ${kind} write abandoned id=${request.id} attempts=${attempt + 1}`)
      if (terminal) this.resetActiveRequest('terminal response write failed')
      return
    }
    const delay = policy.delays[attempt]
    this.state[policy.attempt] = attempt + 1
    console.warn(`keyboard ${kind} write retry id=${request.id} attempt=${attempt + 1} delay=${delay}`)
    const timer = setTimeout(() => {
      if (this.state[policy.timer] !== timer || this.state[policy.pending] !== payload) return
      this.state[policy.timer] = null
      this.publishPendingWrite(kind)
    }, delay)
    this.state[policy.timer] = timer
  }

  finishRequest(confirmed, value) {
    if (!this.state.activeRequest || this.state.phase === 'responding' ||
        this.component.browser.leaving || !this.ownsRequestSession(this.state.activeRequest) ||
        (this.runningGetter && !this.runningGetter())) return
    // A missing terminal field is not an explicit deletion to empty.
    // Callers have already decoded native events; never parse user text twice.
    let text = typeof value === 'string' ? value : this.state.lastUpdateText
    if (!confirmed || typeof text !== 'string') text = ''
    if (confirmed && text !== this.state.lastUpdateText) {
      this.state.lastUpdateText = text
      this.state.sequence += 1
    }
    this.state.phase = 'responding'
    this.state.completionDeadline = Date.now() + COMPLETION_TIMEOUT_MS
    this.clearBackendTimers()
    this.state.pendingResponse = {
      request: this.state.activeRequest, generation: this.state.generation,
      confirmed: !!confirmed, text,
    }
    this.state.responseRetryAttempt = 0
    this.publishPendingResponse()
  }

  resetActiveRequest(reason, notify = true) {
    this.state.generation += 1
    const owner = this.captureOwner()
    const request = this.state.activeRequest
    if (request && request.id) {
      this.state.completedRequestIds[request.id] = Date.now() + COMPLETED_REQUEST_TTL_MS
    }
    this.clearBackendTimers()
    this.clearResponseRetryTimer()
    this.closeLocalKeyboard()
    if (!this.ownsOwner(owner)) return false
    this.state.activeRequest = null
    this.state.activeBackend = ''
    this.state.attemptedBackends = {}
    this.state.sequence = 0
    this.state.lastUpdateText = null
    this.state.completionDeadline = 0
    this.state.responseRetryAttempt = 0
    this.state.pendingResponse = null
    this.state.phase = 'idle'
    console.warn(`keyboard session reset reason=${reason || ''}`)
    if (notify) this.notifyInactive()
    return true
  }

  pruneCompletedRequests() {
    const now = Date.now()
    Object.keys(this.state.completedRequestIds).forEach((id) => {
      if (this.state.completedRequestIds[id] <= now) delete this.state.completedRequestIds[id]
    })
  }

  isCurrentRequest(id) {
    return !!(this.state.activeRequest && `${this.state.activeRequest.id}` === `${id}`)
  }

  notifyInactive() {
    if (!this.component || !this.component.onKeyboardBridgeInactive) return
    const owner = this.captureOwner()
    const timer = setTimeout(() => {
      if (this.state.inactiveTimer !== timer) return
      this.state.inactiveTimer = null
      if (!this.ownsOwner(owner) || this.state.activeRequest) return
      this.component.onKeyboardBridgeInactive()
    }, 0)
    this.state.inactiveTimer = timer
  }

  cancelActiveRequest(reason) {
    if (!this.state.activeRequest) {
      this.closeLocalKeyboard()
      return
    }
    const owner = this.captureOwner()
    console.warn(`keyboard cancel active reason=${reason || ''} id=${this.state.activeRequest.id}`)
    if (this.state.phase !== 'responding') this.writeResponse(false, '')
    if (this.ownsOwner(owner)) this.resetActiveRequest(reason || 'cancelled')
  }

  isActive() {
    return this.state.phase !== 'idle' ||
      !!(this.state.session && this.state.session.isActive()) ||
      this.state.textareaVisible
  }
}

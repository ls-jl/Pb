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
import globalModule from 'global'
import { parseTextEditResult } from './keyboard-event'

function closeNativeUuid(manager, uuid, reason) {
  try {
    if (!manager || !manager.closeTextEdit) return
    manager.closeTextEdit(uuid)
    console.warn(`keyboard global closeTextEdit uuid=${uuid} reason=${reason || ''}`)
  } catch (err) {
    console.warn(`keyboard closeTextEdit failed ${err}`)
  }
}

function clampMaxlength(value) {
  let maxlength = value == null ? 100 : Number(value)
  if (!Number.isFinite(maxlength)) maxlength = 100
  // Match the native bridge's surrounding-text bound, not an unrelated 4096
  // ceiling which prevents otherwise valid edits in larger HTML controls.
  if (maxlength !== -1) maxlength = Math.max(1, Math.min(Math.trunc(maxlength || 100), 32768))
  return maxlength
}

export class KeyboardSession {
  constructor({ onConfirm, onCancel } = {}) {
    this.activeUuid = ''
    this.opening = null
    this.initialText = ''
    this.editFinished = null
    this.onConfirm = onConfirm
    this.onCancel = onCancel
    this.stripNewlines = true
    this.closeDelayMs = 350
    this.closedUuids = {}
    this.closeTimers = {}
    this.resultTimers = new Set()
    this.manager = null
    this.disposed = false
  }

  getManager() {
    if (!this.manager) this.manager = new globalModule.Global()
    return this.manager
  }

  mount() {
    if (this.editFinished) return
    this.disposed = false
    const gm = this.getManager()
    const results = this.resultTimers
    const listener = (uuid, jsonData) => {
      const pendingClose = uuid && this.closeTimers[uuid]
      const active = !!this.activeUuid && uuid === this.activeUuid
      if (this.disposed || this.manager !== gm || this.editFinished !== listener ||
          (!active && (!pendingClose || pendingClose.manager !== gm))) {
        if (uuid) console.warn(`keyboard global result ignored uuid=${uuid} active=${this.activeUuid}`)
        return
      }
      const result = parseTextEditResult(jsonData)
      if (!result.terminal) return
      // The input app owns natural dismissal from this point, even if page
      // teardown runs before the queued result handler. Never close it twice.
      this.retireUuid(uuid)
      // External cancellation may already have detached this UUID. Retire its
      // pending close without delivering old text into the next request.
      if (!active) return
      const timer = setTimeout(() => {
        results.delete(timer)
        if (this.disposed || this.manager !== gm || this.editFinished !== listener ||
            !this.activeUuid || uuid !== this.activeUuid) return
        if (result.confirmed) {
          this.finish(result.found ? result.text : undefined)
        } else {
          this.cancel()
        }
      }, 0)
      results.add(timer)
    }
    this.editFinished = listener
    if (gm.textEditFinished && gm.textEditFinished.on) {
      gm.textEditFinished.on(this.editFinished)
      console.warn('keyboard global listener mounted')
    } else {
      console.warn('keyboard global listener unavailable')
    }
  }

  unmount() {
    const gm = this.manager
    const listener = this.editFinished
    const results = this.resultTimers
    const pending = Object.assign({}, this.closeTimers)
    const closed = this.closedUuids
    if (this.activeUuid && !closed[this.activeUuid] && !pending[this.activeUuid]) {
      pending[this.activeUuid] = { manager: gm, timer: null }
    }
    // Detach before native callbacks can mount/open another session. Everything
    // below this boundary operates on old resources, never current fields.
    this.disposed = true
    this.manager = null
    this.editFinished = null
    this.activeUuid = ''
    this.opening = null
    this.resultTimers = new Set()
    this.closeTimers = {}
    this.closedUuids = {}
    this.initialText = ''
    results.forEach(timer => clearTimeout(timer))
    results.clear()
    Object.values(pending).forEach(value => { if (value.timer != null) clearTimeout(value.timer) })
    try {
      if (gm && gm.textEditFinished && gm.textEditFinished.off && listener) gm.textEditFinished.off(listener)
    } catch (err) {
      console.warn(`keyboard global listener removal failed ${err}`)
    }
    Object.keys(pending).forEach(uuid => {
      if (!closed[uuid]) closeNativeUuid(pending[uuid].manager, uuid, 'unmount')
    })
  }

  open(options = {}) {
    if (this.disposed || this.opening) return ''
    if (this.activeUuid) return this.activeUuid
    this.stripNewlines = options.stripNewlines !== false
    this.closeDelayMs = options.closeDelayMs == null ? 350 : options.closeDelayMs
    const gm = this.getManager()
    if (!gm.startTextEdit) {
      console.warn('keyboard global startTextEdit unavailable')
      return ''
    }

    const config = {
      text: options.text == null ? '' : `${options.text}`,
      placeholder: options.placeholder || '',
      autofocus: true,
      maxlength: clampMaxlength(options.maxlength),
      showCursor: true,
      cursorColor: options.cursorColor || '#008CFF',
      cursorSize: options.cursorSize || 3,
      confirmButtonDisabledOnTextEmpty: options.confirmButtonDisabledOnTextEmpty !== false,
      inputType: options.inputType || 'ZhCNPreferred',
      multiLinesEditVisible: !!options.multiLinesEditVisible,
      capsLockSwitchOn: false,
      enterButtonText: options.enterButtonText || '确认',
    }

    const opening = { manager: gm }
    const closeDelayMs = this.closeDelayMs
    this.opening = opening
    let uuid = ''
    try {
      uuid = gm.startTextEdit(JSON.stringify(config)) || ''
    } catch (err) {
      if (this.opening === opening) this.opening = null
      console.warn(`keyboard global startTextEdit string failed ${err}`)
      return ''
    }
    if (this.disposed || this.opening !== opening || this.manager !== gm) {
      // Native startup can reenter page teardown before returning its UUID.
      // Release through that call's manager without reviving the old session.
      this.deferClose(uuid, gm, closeDelayMs)
      return ''
    }
    this.opening = null
    this.activeUuid = uuid
    this.initialText = uuid ? config.text : ''
    console.warn(`keyboard global startTextEdit string uuid ${uuid || 'empty'} maxlength=${config.maxlength} units=${config.text.length}`)
    return uuid
  }

  finish(text) {
    if (!this.activeUuid) return
    const uuid = this.activeUuid
    this.activeUuid = ''
    const value = text == null ? this.initialText : `${text}`
    this.initialText = ''
    const cleaned = this.stripNewlines ? value.replace(/\n/g, '') : value
    this.deferClose(uuid)
    try {
      if (this.onConfirm) this.onConfirm(cleaned)
    } catch (err) {
      console.warn(`keyboard confirm handler failed ${err}`)
    }
  }

  cancel() {
    if (!this.activeUuid) return
    const uuid = this.activeUuid
    this.activeUuid = ''
    this.initialText = ''
    this.deferClose(uuid)
    try {
      if (this.onCancel) this.onCancel()
    } catch (err) {
      console.warn(`keyboard cancel handler failed ${err}`)
    }
  }

  deferClose(uuid, manager = this.manager, delayMs = this.closeDelayMs) {
    if (!uuid || this.closedUuids[uuid] || this.closeTimers[uuid]) return
    const pending = { manager, timer: null }
    pending.timer = setTimeout(() => {
      if (this.closeTimers[uuid] !== pending) return
      this.closeUuid(uuid, 'deferred')
    }, delayMs)
    this.closeTimers[uuid] = pending
  }

  closeUuid(uuid, reason) {
    if (!uuid || this.closedUuids[uuid]) return
    const pending = this.closeTimers[uuid]
    const gm = pending ? pending.manager : this.manager
    this.retireUuid(uuid)
    closeNativeUuid(gm, uuid, reason)
  }

  retireUuid(uuid) {
    const pending = this.closeTimers[uuid]
    if (pending) {
      clearTimeout(pending.timer)
      delete this.closeTimers[uuid]
    }
    this.closedUuids[uuid] = true
    const closed = Object.keys(this.closedUuids)
    if (closed.length > 128) delete this.closedUuids[closed[0]]
  }

  close() {
    this.opening = null
    const uuid = this.activeUuid
    this.initialText = ''
    if (!uuid) return
    this.activeUuid = ''
    this.deferClose(uuid)
  }

  isActive() {
    return !!(this.activeUuid || this.opening)
  }
}

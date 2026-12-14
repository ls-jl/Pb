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
import assert from 'node:assert/strict'
import { KeyboardBridge, KeyboardSession, bridgeFixture, managers, withWriteTimers,
  createKeyboardBridgeState } from './keyboard_test_support.mjs'

const session = 'a'.repeat(32)
function fixture(read) {
  const { bridge, component } = bridgeFixture()
  Object.assign(component.keyboard, { phase: 'opening', textareaSeenInput: false,
    textareaVisible: true, textareaFocused: true, attemptedBackends: { textarea: true },
    activeRequest: { id: 'current', session, text: 'original' }, lastUpdateText: 'original' })
  component.browser.session = session
  component.pageOptions = () => ({ engine: 'chromium' })
  component.$refs = { keyboardTextarea: { blur() {} } }
  const replies = [], reports = [], updates = []
  let reads = 0, opens = 0
  bridge.finishRequest = KeyboardBridge.prototype.finishRequest.bind(bridge)
  bridge.markBackendSuccess = KeyboardBridge.prototype.markBackendSuccess.bind(bridge)
  bridge.browserPlayer.respondKeyboardRequest = value => { replies.push(value); return true }
  bridge.browserPlayer.updateKeyboardRequest = value => { updates.push(value); return true }
  bridge.browserPlayer.reportKeyboardBackend = value => reports.push(value)
  bridge.browserPlayer.getHostInputState = options => {
    reads += 1
    assert.deepEqual(options, { workdir: '/tmp/keyboard-fixture', session, id: 'current' })
    const state = read({ bridge, component, count: reads })
    return JSON.stringify(Object.assign({ id: 'current', session, ageMs: 0,
      status: 'ready', foreground: true, keyboard: true, controlCenter: false }, state))
  }
  const keyboard = new KeyboardSession()
  keyboard.mount()
  component.keyboard.session = keyboard
  const manager = managers.at(-1)
  const start = manager.startTextEdit.bind(manager)
  manager.startTextEdit = (...args) => { opens += 1; return start(...args) }
  return { bridge, component, replies, reports, updates, reads: () => reads, opens: () => opens,
    cleanup: () => keyboard.unmount() }
}

function fire(timers) {
  const timer = timers.at(-1)
  assert.ok(timer && !timer.cancelled)
  timer.callback()
}

withWriteTimers(timers => {
  const f = fixture(() => ({}))
  try {
    f.bridge.startTextareaProbe('current')
    assert.equal(timers.at(-1).milliseconds, 1500)
    for (let i = 0; i < 12; ++i) {
      fire(timers)
      assert.equal(timers.at(-1).milliseconds, 250)
    }
    assert.equal(f.opens(), 0)
    assert.equal(f.component.keyboard.phase, 'opening')
    assert.equal(f.component.keyboard.profileMode, 'auto')
    assert.equal(f.reports.length, 0, 'window presence is not backend-learning evidence')
    const stale = timers.at(-1)
    f.bridge.onTextareaInput({ value: '' })
    assert.equal(f.component.keyboard.phase, 'active')
    assert.equal(f.component.keyboard.profileMode, 'textarea')
    assert.equal(f.updates.at(-1).text, '')
    assert.equal(f.reports.length, 1)
    assert.ok(stale.cancelled)
    const reads = f.reads()
    stale.callback()
    assert.equal(f.reads(), reads)
  } finally { f.cleanup() }
})

withWriteTimers(timers => {
  const f = fixture(({ count }) => ({ keyboard: count === 1 }))
  try {
    f.bridge.startTextareaProbe('current'); fire(timers); fire(timers)
    assert.equal(f.opens(), 0)
    assert.equal(f.replies.length, 1)
    assert.equal(f.replies[0].confirmed, false)
    assert.equal(f.component.keyboard.phase, 'responding')
  } finally { f.cleanup() }
})

for (const kind of ['pending', 'uncertain', 'stale', 'foreign-session', 'foreign-id', 'bad-age', 'throws', 'control-center']) {
  withWriteTimers(timers => {
    const f = fixture(() => {
      if (kind === 'throws') throw new Error('native unavailable')
      if (kind === 'foreign-session') return { session: 'b'.repeat(32) }
      if (kind === 'foreign-id') return { id: 'old' }
      if (kind === 'stale') return { ageMs: 501 }
      if (kind === 'bad-age') return { ageMs: -1 }
      if (kind === 'control-center') return { keyboard: false, controlCenter: true }
      return { status: kind }
    })
    try {
      f.bridge.startTextareaProbe('current')
      for (let i = 0; i < 9; ++i) fire(timers)
      assert.equal(f.opens(), 0, kind)
      assert.equal(f.replies.length, 1, kind)
      assert.equal(f.replies[0].confirmed, false, kind)
    } finally { f.cleanup() }
  })
}

for (const mode of ['absent', 'unsupported', 'empty-panel', 'default-engine']) {
  withWriteTimers(timers => {
    const f = fixture(() => mode === 'unsupported' ? { status: 'unsupported' } : { keyboard: false })
    try {
      if (mode === 'absent') delete f.bridge.browserPlayer.getHostInputState
      if (mode === 'default-engine') f.component.pageOptions = () => ({})
      f.bridge.startTextareaProbe('current'); fire(timers)
      assert.equal(timers.at(-1).milliseconds, 250)
      fire(timers)
      assert.equal(f.opens(), 1, mode)
      assert.equal(f.component.keyboard.activeBackend, 'global')
      if (mode === 'absent') assert.equal(f.reads(), 0)
    } finally { f.cleanup() }
  })
}

for (const throwAfter of [false, true]) {
  withWriteTimers(timers => {
    let replacement
    const f = fixture(({ component }) => {
      replacement = createKeyboardBridgeState()
      replacement.activeRequest = { id: 'replacement', session }
      replacement.phase = 'active'
      component.keyboard = replacement
      if (throwAfter) throw new Error('old native throw after replacement')
      return {}
    })
    try {
      f.bridge.startTextareaProbe('current'); fire(timers)
      assert.equal(f.component.keyboard, replacement)
      assert.equal(replacement.phase, 'active')
      assert.equal(replacement.probeTimer, null)
      assert.equal(f.replies.length, 0)
      assert.equal(f.opens(), 0)
    } finally { f.cleanup() }
  })
}

console.log('Native textarea visibility: live panel deferral, unknown-state cancellation, legacy fallback and stale-owner isolation passed')

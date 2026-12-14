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
import fs from 'node:fs'
import vm from 'node:vm'
import test from 'node:test'
import { KeyboardBridge, createKeyboardBridgeState, managers, withWriteTimers } from './keyboard_test_support.mjs'

const config = JSON.parse(fs.readFileSync('src/app.json', 'utf8'))
const vue = fs.readFileSync('src/pages/frame/frame.vue', 'utf8')
const context = vm.createContext({ BrowserTerms: {}, appConfig: config, createKeyboardBridgeState, createBrowserLifecycleState: () => ({}) })
vm.runInContext(vue.match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '').replace('export default', 'this.Frame ='), context)

function fixture() {
  const component = Object.assign(context.Frame.data(), {
    browser: { session: 'a'.repeat(32), running: true, leaving: false },
    $refs: { keyboardTextarea: { focus() {}, blur() {} } },
  })
  let request = '', completion = '', opens = 0
  const writes = []
  const native = {
    pollKeyboardRequest: () => request,
    pollKeyboardCompletion: () => completion,
    ackKeyboardCompletion: () => { completion = ''; return true },
    updateKeyboardRequest: value => { writes.push({ ...value, update: true }); return true },
    respondKeyboardRequest: value => { writes.push(value); return true },
  }
  component.$refs.keyboardTextarea.focus = () => { ++opens }
  const bridge = new KeyboardBridge(component, native, () => '/tmp/local-keyboard', () => component.browser.running)
  bridge.setup()
  return { component, bridge, writes, opens: () => opens,
    request: value => { request = JSON.stringify(value) },
    complete: value => { completion = JSON.stringify(value) } }
}

test('ordinary frame enables bridge without mounting official editor', () => withWriteTimers(() => {
  assert.equal(config.props.browser_keyboard_renderer, 'chromium')
  assert.notEqual(config.props.browser_diagnostics, true)
  const f = fixture()
  assert.equal(f.component.systemKeyboardEnabled, true)
  assert.match(vue, /v-if="systemKeyboardEnabled && keyboard.textareaVisible"/)
  assert.equal(f.component.keyboard.textareaVisible, false)
  managers.at(-1).startTextEdit = () => assert.fail('ordinary startup cannot open global editor')
  for (let i = 0; i < 12; ++i) f.bridge.onPollTick()
  f.bridge.reconcileActiveRequest()
  assert.equal(f.opens(), 0)
  assert.equal(f.component.keyboard.activeRequest, null)
  assert.equal(f.component.keyboard.session.isActive(), false)
  f.bridge.teardown()
}))

for (const confirmed of [true, false]) {
  test(`ordinary explicit request opens once and ${confirmed ? 'confirms' : 'cancels'}`, () => withWriteTimers(() => {
    const f = fixture()
    const request = { id: 'official-1', session: f.component.browser.session, text: 'seed', kind: 'web_input' }
    f.request(request)
    f.bridge.pollRequest()
    assert.equal(f.component.keyboard.textareaVisible, true)
    f.component.keyboard.focusTimer.callback()
    assert.equal(f.opens(), 1)
    f.bridge.pollRequest()
    assert.equal(f.opens(), 1)
    f.bridge.onTextareaInput({ value: 'intermediate' })
    assert.equal(f.writes.at(-1).update, true)
    if (confirmed) f.bridge.onTextareaConfirm({ value: '' })
    else f.bridge.cancelTextarea()
    assert.equal(f.writes.at(-1).confirmed, confirmed)
    assert.equal(f.writes.at(-1).text, '')
    assert.equal(f.component.keyboard.textareaVisible, false)
    f.complete({ ...request, status: confirmed ? 'confirmed' : 'cancelled' })
    f.bridge.pollCompletion()
    assert.equal(f.component.keyboard.phase, 'idle')
    f.bridge.pollRequest()
    assert.equal(f.component.keyboard.activeRequest, null, 'completed mailbox must not reopen')
    f.bridge.teardown()
  }))
}

for (const status of ['failed', 'expired', 'superseded']) {
  test(`native ${status} closes official editor without stopping browser`, () => withWriteTimers(() => {
    const f = fixture()
    const request = { id: status, session: f.component.browser.session, text: 'original' }
    f.request(request)
    f.bridge.pollRequest()
    const focus = f.component.keyboard.focusTimer
    f.complete({ ...request, status })
    f.bridge.pollCompletion()
    focus.callback()
    f.bridge.pollRequest()
    assert.equal(f.opens(), 0)
    assert.equal(f.component.keyboard.textareaVisible, false)
    assert.equal(f.component.keyboard.activeRequest, null)
    assert.equal(f.component.browser.running, true)
    f.bridge.teardown()
  }))
}

for (const invalidate of ['Home', 'session', 'stopped']) {
  test(`${invalidate} fences delayed focus, replies and old mailbox reopening`, () => withWriteTimers(() => {
    const f = fixture()
    f.request({ id: 'obsolete', session: f.component.browser.session, text: 'original' })
    f.bridge.pollRequest()
    const focus = f.component.keyboard.focusTimer
    if (invalidate === 'Home') f.component.browser.leaving = true
    else if (invalidate === 'session') f.component.browser.session = 'b'.repeat(32)
    else f.component.browser.running = false
    focus.callback()
    f.bridge.onTextareaConfirm({ value: 'obsolete' })
    f.bridge.onPollTick()
    f.bridge.reconcileActiveRequest()
    assert.equal(f.opens(), 0)
    assert.equal(f.component.keyboard.activeRequest, null)
    assert.equal(f.component.keyboard.textareaVisible, false)
    assert.equal(f.writes.filter(value => value.confirmed).length, 0)
    f.bridge.teardown()
  }))
}

test('disabled bridge cannot open explicit mailbox request', () => withWriteTimers(() => {
  const f = fixture()
  f.component.systemKeyboardEnabled = false
  f.request({ id: 'disabled', session: f.component.browser.session })
  f.bridge.pollRequest()
  assert.equal(f.component.keyboard.activeRequest, null)
  f.bridge.teardown()
}))

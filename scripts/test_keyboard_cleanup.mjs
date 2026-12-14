// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict'
import test from 'node:test'
import { KeyboardSession, managers, bridgeFixture, withWriteTimers } from './test_keyboard_fixture.mjs'

function replace(component) {
  component.keyboard.generation += 1
  Object.assign(component.keyboard, {
    activeRequest: { id: 'replacement', session: component.browser.session }, phase: 'active', activeBackend: 'textarea',
    textareaVisible: true, textareaFocused: true, textareaBlurred: false,
  })
  let closed = 0
  component.$refs = { keyboardTextarea: { blur() { closed += 1 } } }
  return () => {
    assert.equal(component.keyboard.activeRequest.id, 'replacement')
    assert.equal(component.keyboard.phase, 'active')
    assert.equal(component.keyboard.textareaVisible, true)
    assert.equal(component.keyboard.textareaFocused, true)
    assert.equal(closed, 0, 'obsolete cleanup must not blur the replacement')
  }
}
for (const boundary of ['read', 'ack']) {
  test(`completion ${boundary} reentry cannot reset the replacement`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    const old = component.keyboard.activeRequest
    let verify, acknowledgements = 0
    bridge.browserPlayer.pollKeyboardCompletion = () => {
      if (boundary === 'read') verify = replace(component)
      return JSON.stringify({ id: old.id, session: old.session, status: 'confirmed' })
    }
    bridge.browserPlayer.ackKeyboardCompletion = () => {
      acknowledgements += 1
      if (boundary === 'ack') verify = replace(component)
      return true
    }
    bridge.pollCompletion()
    verify()
    assert.equal(acknowledgements, boundary === 'ack' ? 1 : 0)
    bridge.clearBackendTimers()
  }))
}
test('an explicit failed ACK retains the completion for a later poll', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  const request = component.keyboard.activeRequest
  bridge.browserPlayer.pollKeyboardCompletion = () => JSON.stringify({ id: request.id, session: request.session, status: 'confirmed' })
  bridge.browserPlayer.ackKeyboardCompletion = () => false
  bridge.pollCompletion()
  assert.equal(component.keyboard.activeRequest, request)
  bridge.browserPlayer.ackKeyboardCompletion = () => true
  bridge.pollCompletion()
  assert.equal(component.keyboard.activeRequest, null)
  bridge.clearBackendTimers()
}))
for (const result of ['true', 'false', 'throw']) {
  test(`cancel ${result} after native reentry cannot end the replacement`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    let verify
    bridge.browserPlayer.respondKeyboardRequest = () => {
      verify = replace(component)
      if (result === 'throw') throw new Error('fixture obsolete cancellation')
      return result === 'true'
    }
    bridge.cancelActiveRequest('fixture cancellation')
    verify()
    bridge.clearBackendTimers()
  }))
}
for (const operation of ['closeTextarea', 'resetActiveRequest']) {
  test(`${operation} must not clear replacement flags after native blur`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    Object.assign(component.keyboard, { textareaVisible: true, textareaFocused: true })
    let verify
    component.$refs = { keyboardTextarea: { blur() { verify = replace(component) } } }
    bridge[operation]('fixture native blur')
    verify()
    bridge.clearBackendTimers()
  }))
}
test('global local-close cannot continue into a replacement textarea', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  let verify
  component.keyboard.session = { isActive: () => true, close() { verify = replace(component) } }
  bridge.closeLocalKeyboard()
  verify()
  bridge.clearBackendTimers()
}))
for (const boundary of ['response', 'unmount']) {
  test(`teardown ${boundary} reentry releases only the original session`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    let verify, oldUnmounts = 0, newUnmounts = 0
    const replacement = { isActive: () => false, unmount() { newUnmounts += 1 } }
    const supersede = () => { verify = replace(component); component.keyboard.session = replacement }
    const original = { isActive: () => false, unmount() {
      oldUnmounts += 1
      if (boundary === 'unmount') supersede()
    } }
    component.keyboard.session = original
    bridge.browserPlayer.respondKeyboardRequest = () => {
      if (boundary === 'response') supersede()
      return true
    }
    bridge.teardown()
    verify()
    assert.equal(component.keyboard.session, replacement)
    assert.equal(oldUnmounts, 1)
    assert.equal(newUnmounts, 0)
    bridge.clearBackendTimers()
  }))
}
test('an obsolete inactive callback cannot erase the next notification timer', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.keyboard.activeRequest = null
  let notifications = 0
  component.onKeyboardBridgeInactive = () => { notifications += 1 }
  bridge.notifyInactive()
  const old = component.keyboard.inactiveTimer
  component.keyboard.generation += 1
  bridge.notifyInactive()
  const current = component.keyboard.inactiveTimer
  old.callback()
  assert.equal(component.keyboard.inactiveTimer, current)
  current.callback()
  assert.equal(notifications, 1)
}))
for (const boundary of ['off', 'close']) {
  test(`global unmount ${boundary} callback preserves a newly mounted manager`, () => withWriteTimers(() => {
    const session = new KeyboardSession()
    session.mount()
    const original = managers.at(-1)
    const old = session.open({ text: 'old' })
    let replacement, next
    const mount = () => { session.mount(); replacement = managers.at(-1); next = session.open({ text: 'new' }) }
    if (boundary === 'off') original.textEditFinished.off = () => { original.listener = null; mount() }
    else original.closeTextEdit = uuid => { original.closed.push(uuid); mount() }
    session.unmount()
    assert.ok(next)
    assert.notEqual(replacement, original)
    assert.equal(session.manager, replacement)
    assert.equal(session.activeUuid, next)
    assert.equal(session.initialText, 'new')
    assert.equal(session.disposed, false)
    assert.deepEqual(original.closed, [old])
    assert.deepEqual(replacement.closed, [])
    session.unmount()
    assert.deepEqual(replacement.closed, [next])
  }))
}
test('global listener removal errors still release the original UUID once', () => withWriteTimers(() => {
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ text: 'old' })
  manager.textEditFinished.off = () => { throw new Error('fixture disabled native listener') }
  assert.doesNotThrow(() => session.unmount())
  session.unmount()
  assert.deepEqual(manager.closed, [uuid])
  assert.equal(session.manager, null)
  assert.equal(session.activeUuid, '')
}))
test('old global callbacks cannot act on a remounted manager with the same UUID', () => withWriteTimers(timers => {
  let confirmed = 0
  const session = new KeyboardSession({ onConfirm: () => { confirmed += 1 } })
  session.mount()
  const original = managers.at(-1)
  const uuid = session.open({ text: 'old' })
  const listener = original.listener
  listener(uuid, { editConfirmed: true, text: 'obsolete' })
  const pendingResult = timers.at(-1)
  session.unmount()
  session.mount()
  const replacement = managers.at(-1)
  replacement.startTextEdit = () => uuid
  session.open({ text: 'new' })
  const before = timers.length
  listener(uuid, { editConfirmed: true, text: 'obsolete' })
  assert.equal(timers.length, before, 'an old listener cannot queue work for a new manager')
  pendingResult.callback()
  assert.equal(confirmed, 0)
  assert.equal(session.activeUuid, uuid)
  assert.equal(session.initialText, 'new')
  replacement.listener(uuid, { editConfirmed: true, text: 'new result' })
  timers.at(-1).callback()
  assert.equal(confirmed, 1, 'the current manager still delivers its valid result')
  assert.equal(session.activeUuid, '')
  session.unmount()
  assert.deepEqual(original.closed, [], 'the old manager already delivered its natural terminal')
  assert.deepEqual(replacement.closed, [], 'the remounted session received a natural terminal')
}))
test('normal cancellation is idempotent and tears down its manager once', () => withWriteTimers(timers => {
  const { bridge, component } = bridgeFixture()
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ text: 'current' })
  component.keyboard.session = session
  component.keyboard.activeBackend = 'global'
  const responses = []
  bridge.browserPlayer.respondKeyboardRequest = response => { responses.push(response); return true }
  bridge.cancelActiveRequest('fixture normal cancel')
  bridge.cancelActiveRequest('fixture duplicate cancel')
  assert.equal(component.keyboard.activeRequest, null)
  assert.equal(component.keyboard.phase, 'idle')
  assert.equal(responses.length, 1)
  assert.equal(responses[0].confirmed, false)
  assert.equal(responses[0].text, '')
  const pendingClose = timers.find(timer => timer.milliseconds === 350)
  assert.ok(pendingClose)
  pendingClose.callback()
  bridge.teardown()
  bridge.teardown()
  assert.deepEqual(manager.closed, [uuid])
  assert.equal(component.keyboard.session, null)
}))
test('bridge teardown and real global adapter preserve a reentrant new request', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  const original = new KeyboardSession()
  original.mount()
  const oldManager = managers.at(-1)
  const oldUuid = original.open({ text: 'old' })
  component.keyboard.session = original
  component.keyboard.activeBackend = 'global'
  bridge.browserPlayer.getKeyboardProfile = () => JSON.stringify({ mode: 'global', source: 'learned' })
  bridge.browserPlayer.respondKeyboardRequest = () => true
  bridge.browserPlayer.pollKeyboardRequest = () => JSON.stringify({ id: 'replacement', session: component.browser.session, text: 'new' })
  oldManager.closeTextEdit = uuid => {
    oldManager.closed.push(uuid)
    component.keyboard.generation += 1
    component.keyboard.activeRequest = null
    component.keyboard.phase = 'idle'
    bridge.setup()
    bridge.pollRequest()
  }
  bridge.teardown()
  const replacement = component.keyboard.session
  const newManager = managers.at(-1)
  assert.ok(replacement && replacement !== original)
  assert.notEqual(newManager, oldManager)
  const newUuid = replacement.activeUuid
  assert.ok(newUuid)
  assert.equal(component.keyboard.activeRequest.id, 'replacement')
  assert.equal(component.keyboard.phase, 'opening')
  assert.deepEqual(oldManager.closed, [oldUuid])
  assert.deepEqual(newManager.closed, [])
  bridge.teardown()
  assert.deepEqual(oldManager.closed, [oldUuid])
  assert.deepEqual(newManager.closed, [newUuid])
  assert.equal(component.keyboard.activeRequest, null)
  assert.equal(component.keyboard.session, null)
}))
for (const operation of ['onTextareaInput', 'onTextareaConfirm', 'onTextareaFinished']) {
  test(`${operation} cannot use old text after backend persistence reenters`, () => withWriteTimers(() => {
    const { bridge, component, completions } = bridgeFixture()
    delete bridge.markBackendSuccess
    let verify
    bridge.browserPlayer.reportKeyboardBackend = () => {
      verify = replace(component)
      component.keyboard.textareaValue = 'replacement value'
    }
    const updates = []
    bridge.browserPlayer.updateKeyboardRequest = value => { updates.push(value); return true }
    bridge[operation]({ value: 'obsolete value', editConfirmed: true })
    verify()
    assert.equal(component.keyboard.textareaValue, 'replacement value')
    assert.deepEqual(completions, [])
    assert.deepEqual(updates, [])
    bridge.clearBackendTimers()
  }))
}
for (const terminal of ['finish', 'cancel']) {
  test(`global ${terminal} ignores a backend-report return after replacement`, () => withWriteTimers(() => {
    const { bridge, component, completions } = bridgeFixture()
    delete bridge.markBackendSuccess
    component.keyboard.activeRequest = null
    component.keyboard.phase = 'idle'
    bridge.setup()
    const session = component.keyboard.session
    session.open({ text: 'old' })
    component.keyboard.activeRequest = { id: 'request-1', session: component.browser.session }
    component.keyboard.activeBackend = 'global'
    component.keyboard.phase = 'active'
    let verify
    bridge.browserPlayer.reportKeyboardBackend = () => { verify = replace(component) }
    session[terminal]('obsolete value')
    verify()
    assert.deepEqual(completions, [])
    bridge.teardown()
  }))
}
test('request polling cannot overwrite a request created during the native read', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.keyboard.activeRequest = null
  component.keyboard.phase = 'idle'
  component.keyboard.session = {}
  let verify
  bridge.browserPlayer.pollKeyboardRequest = () => {
    verify = replace(component)
    return JSON.stringify({ id: 'obsolete' })
  }
  const opened = []
  bridge.openBackend = request => opened.push(request)
  bridge.pollRequest()
  verify()
  assert.deepEqual(opened, [])
  bridge.clearBackendTimers()
}))
test('host admission reentry cannot start the obsolete keyboard backend', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.keyboard.activeRequest = null
  component.keyboard.phase = 'idle'
  component.keyboard.session = {}
  bridge.browserPlayer.pollKeyboardRequest = () => JSON.stringify({ id: 'obsolete', session: component.browser.session })
  let verify
  component.onKeyboardBridgeActive = () => { verify = replace(component) }
  const opened = []
  bridge.openBackend = request => opened.push(request)
  bridge.pollRequest()
  verify()
  assert.deepEqual(opened, [])
  bridge.clearBackendTimers()
}))
test('backend failure cannot close a replacement created by the native report', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.keyboard.phase = 'opening'
  let verify
  bridge.browserPlayer.reportKeyboardBackend = () => { verify = replace(component) }
  bridge.failBackend('textarea', 'fixture failure')
  verify()
  assert.equal(component.keyboard.backendSwitchTimer, null)
  bridge.clearBackendTimers()
}))
test('an old completion poll cannot apply its timeout logic to a replacement', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  bridge.browserPlayer.pollKeyboardCompletion = () => {
    replace(component)
    component.keyboard.phase = 'responding'
    component.keyboard.completionDeadline = Date.now() - 1
    return ''
  }
  bridge.onPollTick()
  assert.equal(component.keyboard.activeRequest.id, 'replacement')
  assert.equal(component.keyboard.phase, 'responding')
  bridge.clearBackendTimers()
}))
test('backend fallback timers keep their own request and handle', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.keyboard.phase = 'opening'
  component.keyboard.session = { isActive: () => false, open: () => 'current-native-uuid' }
  bridge.failBackend('textarea', 'fixture first failure')
  const old = component.keyboard.backendSwitchTimer
  component.keyboard.generation += 1
  component.keyboard.activeRequest = { id: 'replacement', session: component.browser.session }
  bridge.failBackend('textarea', 'fixture new failure')
  const current = component.keyboard.backendSwitchTimer
  old.callback()
  assert.equal(component.keyboard.backendSwitchTimer, current)
  assert.equal(component.keyboard.activeBackend, 'textarea')
  current.callback()
  assert.equal(component.keyboard.activeBackend, 'global')
  bridge.clearBackendTimers()
}))
test('page-return cancellation timers reject an obsolete generation and handle', () => withWriteTimers(() => {
  const { bridge, component, completions } = bridgeFixture()
  component.keyboard.textareaBlurred = true
  component.keyboard.textareaFocused = false
  bridge.onPageShow()
  const old = component.keyboard.returnCancelTimer
  component.keyboard.generation += 1
  component.keyboard.activeRequest = { ...component.keyboard.activeRequest }
  bridge.onPageShow()
  const current = component.keyboard.returnCancelTimer
  old.callback()
  assert.equal(component.keyboard.returnCancelTimer, current)
  assert.deepEqual(completions, [])
  current.callback()
  assert.deepEqual(completions, [{ confirmed: false, text: '' }])
  bridge.clearBackendTimers()
}))
test('page-hide learning cannot activate a replacement after native reentry', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  delete bridge.markBackendSuccess
  bridge.browserPlayer.reportKeyboardBackend = () => {
    replace(component)
    component.keyboard.phase = 'opening'
  }
  assert.equal(bridge.onPageHide(), true)
  assert.equal(component.keyboard.activeRequest.id, 'replacement')
  assert.equal(component.keyboard.phase, 'opening')
  bridge.clearBackendTimers()
}))

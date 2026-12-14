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

const read = name => fs.readFileSync(new URL(`../${name}`, import.meta.url), 'utf8')
const vue = read('src/pages/frame/frame.vue').match(/<script>([\s\S]*?)<\/script>/)[1]
const session = 'a'.repeat(32)

class Timers {
  now = 0
  next = 0
  pending = new Map()
  set = (fn, ms, interval = false) => {
    const timer = { id: ++this.next, fn, ms, due: this.now + ms, interval }
    this.pending.set(timer.id, timer)
    return timer
  }
  clear = timer => { if (timer) this.pending.delete(timer.id) }
  advance(ms) {
    const end = this.now + ms
    for (;;) {
      const timer = [...this.pending.values()].filter(t => t.due <= end).sort((a, b) => a.due - b.due || a.id - b.id)[0]
      if (!timer) break
      this.now = timer.due
      if (timer.interval) timer.due += timer.ms
      else this.pending.delete(timer.id)
      timer.fn()
    }
    this.now = end
  }
}

function fixture(engine, ready = true, inputRegistry) {
  const timers = new Timers()
  const calls = { starts: [], stops: [], visibility: [], scenes: [], navigation: [], warnings: [],
    keyboardOpens: [], keyboardCloses: [], responses: [], updates: [] }
  const native = { running: ready, state: ready ? 'ready' : 'exited', session, top: '111',
    registry: { PackageList: [{ Category: 'HOME', SystemApp: true, id: '222' }] },
    inputRegistry,
    scene: { id: 'host-scene', session, status: 'ready', ageMs: 0, foreground: true, keyboard: false, controlCenter: false } }
  const browserPlayer = {
    isBrowserRunning: () => native.running,
    getBrowserStatus: () => ({ state: native.running ? native.state : 'exited', session: native.session, host: native.scene }),
    getSystemDisplayConfig: () => ({ displayPowerKnown: true, displayPower: 0 }),
    getHostApplicationConfig: () => JSON.stringify({ appId: '111', registry: JSON.stringify(native.registry),
      inputRegistry: native.inputRegistry }),
    setBrowserVisible: value => { calls.visibility.push({ session: value.session, visible: value.visible }); return true },
    refreshHostScene: value => calls.scenes.push({ session: value.session, visible: value.visible }),
    startBrowser: value => { calls.starts.push(value); native.running = true; return 123 },
    stopBrowser: value => {
      calls.stops.push({ session: value.session, workdir: value.workdir })
      native.running = false
      return true
    },
    consumeBrowserExitStatus: () => ({ reason: 'user_shutdown', code: 74, session: native.session }),
    pollKeyboardRequest: () => native.request ? JSON.stringify(native.request) : '',
    pollKeyboardCompletion: () => native.completion ? JSON.stringify(native.completion) : '',
    ackKeyboardCompletion: () => { native.completion = null; return true },
    respondKeyboardRequest: value => { calls.responses.push(value); return true },
    updateKeyboardRequest: value => { calls.updates.push(value); return true },
  }
  const context = vm.createContext({
    BrowserTerms: {}, browserPlayer, appConfig: { props: { browser_engine: engine } },
    browserDataPath: () => '/work', browserOptions: async () => ({ engine, workdir: '/work' }),
    normalizeBrowserMode: value => value, LAST_BROWSER_MODE: 'last', keyboardBackendOverride: () => 'auto',
    console: { warn: (...args) => calls.warnings.push(args.join(' ')) },
    Date: class extends Date { static now() { return timers.now } },
    setTimeout: (fn, ms) => timers.set(fn, ms), clearTimeout: timers.clear,
    setInterval: (fn, ms) => timers.set(fn, ms, true), clearInterval: timers.clear,
    $falcon: { navTo: (...args) => calls.navigation.push(args) },
    globalModule: { Global: class {
      textEditFinished = { on: fn => { this.listener = fn }, off: () => {} }
      startTextEdit(options) { calls.keyboardOpens.push(options); return `ime-${calls.keyboardOpens.length}` }
      closeTextEdit(id) { calls.keyboardCloses.push(id) }
    } },
  })
  const evaluate = (source, filename) => vm.runInContext(source.replace(/^export /gm, ''), context, { filename })
  evaluate(read('src/utils/browser-foreground.js'), 'browser-foreground.js')
  evaluate(read('src/utils/browser-host-platform.js'), 'browser-host-platform.js')
  evaluate(read('src/utils/keyboard-event.js'), 'keyboard-event.js')
  evaluate(read('src/utils/keyboard.js').replace(/^import .*$/gm, ''), 'keyboard.js')
  evaluate(read('src/utils/keyboard-bridge.js').replace(/^import .*$/gm, ''), 'keyboard-bridge.js')
  evaluate(read('src/utils/browser-lifecycle.js')
    .replace(/import \{[\s\S]*?\} from '\.\/display-resolver'/, '')
    .replace(/^import .*$/gm, ''), 'browser-lifecycle.js')
  vm.runInContext(vue.replace(/^import .*$/gm, '').replace('export default', 'this.Frame ='), context, { filename: 'frame.vue' })
  const definition = context.Frame
  const frame = Object.assign(definition.data(), { $page: { options: { workdir: '/work' } } })
  for (const [name, method] of Object.entries(definition.methods)) frame[name] = method.bind(frame)
  frame.termsPending = false
  frame.frameInitialized = true
  frame.ensureControllers()
  Object.assign(frame.browser, { running: ready, session: ready ? session : '', startToken: 7 })
  frame.browserLifecycle.foregroundObserver.loadManager = async () => ({ getTopApp: () => native.top })
  if (ready) {
    frame.browserLifecycle.publishVisibility()
    frame.browserLifecycle.startWatchdog()
    frame.browserLifecycle.watch()
  }
  return { frame, definition, timers, calls, native }
}

for (const terminal of ['confirmed', 'cancelled']) {
  test(`Y02 separate official global IME survives false host keyboard sample beyond 15s, then ${terminal}`, async () => {
    const { frame, timers, calls, native } = fixture()
    await new Promise(resolve => setImmediate(resolve))
    frame.keyboardBridge.setup()
    frame.keyboard.profileMode = 'global'
    native.request = { id: '04942fa3-83e6-43a5-8483-3d8e59d1a962', session, kind: 'address', text: 'nihao' }
    frame.keyboardBridge.startPolling()
    const manager = frame.keyboard.session.manager
    const uuid = frame.keyboard.session.activeUuid
    assert.ok(uuid)
    frame.onHide()
    native.top = '333'
    native.scene = { ...native.scene, foreground: false, keyboard: false, controlCenter: false }
    frame.browserLifecycle.watch()
    timers.advance(30000)
    assert.equal(frame.browser.leaving, false)
    assert.equal(frame.browser.running, true)
    assert.equal(frame.browser.session, session)
    assert.equal(calls.stops.length, 0)
    assert.equal(calls.keyboardCloses.length, 0)
    assert.equal(frame.keyboard.activeRequest.id, native.request.id)
    assert.equal(frame.keyboard.session.activeUuid, uuid)
    assert.equal(frame.keyboardHideTimer, null)
    assert.equal(calls.visibility.at(-1).visible, false, 'retention cannot grant hidden native input')
    assert.equal(native.scene.keyboard, false, 'retention cannot forge native scene evidence')
    manager.listener(uuid, { editConfirmed: terminal === 'confirmed', text: 'final' })
    timers.advance(0)
    assert.equal(calls.responses.length, 1)
    assert.equal(calls.responses[0].confirmed, terminal === 'confirmed')
    native.completion = { ...native.request, status: terminal }
    frame.keyboardBridge.pollCompletion()
    native.top = '111'
    native.scene = { ...native.scene, foreground: true }
    frame.onShow()
    timers.advance(20000)
    assert.equal(calls.stops.length, 0)
    assert.equal(calls.starts.length, 0)
    assert.equal(calls.keyboardCloses.length, 0, 'natural terminal must not close the returned host')
    assert.equal(frame.keyboard.activeRequest, null)
    frame.onUnload()
  })
}

async function activeOfficial(inputRegistry) {
  const value = fixture(undefined, true, inputRegistry)
  const { frame, native } = value
  await new Promise(resolve => setImmediate(resolve))
  frame.keyboardBridge.setup()
  frame.keyboard.profileMode = 'global'
  native.request = { id: '04942fa3-83e6-43a5-8483-3d8e59d1a962', session, text: 'seed' }
  frame.keyboardBridge.startPolling()
  frame.onHide()
  native.top = '333'
  native.scene = { ...native.scene, foreground: false, keyboard: false, controlCenter: false }
  return value
}

test('split Youdao_IM registry recognizes official top app but original Home still overrides the request', async () => {
  const inputRegistry = JSON.stringify({ PackageList: [
    { Category: 'Youdao_IM', SystemApp: true, id: '8001666679481944' },
    { Category: 'HOME', SystemApp: true, id: '999' },
  ] })
  const { frame, native, timers, calls } = await activeOfficial(inputRegistry)
  const observer = frame.browserLifecycle.foregroundObserver
  assert.equal(observer.configuration.inputMethodId, '8001666679481944')
  assert.equal(observer.configuration.homeId, '222')
  native.top = '8001666679481944'
  frame.browserLifecycle.watch()
  timers.advance(30000)
  assert.equal(calls.stops.length, 0)
  const evidence = calls.warnings.filter(message => message.includes('browser official input retained'))
  assert.equal(evidence.length, 1, 'registered top identity is transition evidence, not a per-poll log')
  assert.ok(evidence[0].includes('registered_top_app'))
  native.top = '222'
  frame.browserLifecycle.watch()
  timers.advance(1000)
  assert.equal(calls.stops.length, 1)
})

for (const manager of ['available', 'null', 'throws', 'no-config']) {
  test(`owned official global request has bounded 120s retention with ${manager} top-app manager`, async () => {
    const { frame, timers, calls } = await activeOfficial()
    const observer = frame.browserLifecycle.foregroundObserver
    if (manager === 'null') observer.manager = null
    if (manager === 'throws') observer.manager = { getTopApp() { throw Error('native object disabled onPageHide') } }
    if (manager === 'no-config') observer.configuration = null
    frame.browserLifecycle.watch()
    timers.advance(30000)
    assert.equal(calls.stops.length, 0)
    assert.equal(calls.keyboardCloses.length, 0)
    timers.advance(89999)
    assert.equal(calls.stops.length, 0)
    timers.advance(1)
    assert.equal(frame.browserLifecycle.officialKeyboardOwner(session), null,
      'repeated polls must not renew an old request after 120s')
    timers.advance(15000)
    assert.equal(calls.stops.length, 1, 'generic native departure regains authority after the bounded exception')
    frame.onShow()
    timers.advance(1000)
    assert.equal(calls.starts.length, 0)
    assert.equal(calls.stops.length, 1)
  })
}

for (const reason of ['Home', 'unload']) {
  test(`${reason} still stops a retained live official global request`, async () => {
    const { frame, timers, calls, native } = await activeOfficial()
    frame.browserLifecycle.watch()
    timers.advance(30000)
    assert.equal(calls.stops.length, 0)
    if (reason === 'Home') {
      native.top = '222'
      frame.browserLifecycle.watch()
      timers.advance(999)
      assert.equal(calls.stops.length, 0)
      timers.advance(1)
    } else {
      frame.browserLifecycle.foregroundObserver.manager = null
      frame.onUnload()
    }
    assert.equal(calls.stops.length, 1)
    timers.advance(1000)
    assert.equal(calls.keyboardCloses.length, 1)
    assert.equal(frame.keyboard.activeRequest, null)
    assert.equal(calls.starts.length, 0)
  })
}

for (const invalid of ['foreign-session', 'bad-id', 'empty-ime-uuid', 'responding', 'textarea']) {
  test(`lifecycle does not retain a ${invalid} official request merely because the bridge is active`, async () => {
    const { frame, timers, calls } = await activeOfficial()
    if (invalid === 'foreign-session') frame.keyboard.activeRequest.session = 'b'.repeat(32)
    if (invalid === 'bad-id') frame.keyboard.activeRequest.id = 'not-a-native-uuid'
    if (invalid === 'empty-ime-uuid') frame.keyboard.session.activeUuid = ''
    if (invalid === 'responding') frame.keyboard.phase = 'responding'
    if (invalid === 'textarea') frame.keyboard.activeBackend = 'textarea'
    assert.equal(frame.browserLifecycle.officialKeyboardOwner(session), null)
    frame.browserLifecycle.watch()
    timers.advance(15000)
    assert.equal(calls.stops.length, 1)
  })
}

test('top-app getter cancelling its keyboard request cannot retain the old request proof', async () => {
  const { frame, timers, calls } = await activeOfficial()
  const observer = frame.browserLifecycle.foregroundObserver
  observer.manager = { getTopApp() {
    frame.keyboardBridge.cancelActiveRequest('reentrant cancellation')
    return '333'
  } }
  frame.browserLifecycle.watch()
  assert.equal(frame.keyboard.activeRequest, null)
  timers.advance(15000)
  assert.equal(calls.stops.length, 1)
})

test('ordinary official handoff survives hide, confirms once and keeps the same native browser', () => {
  const { frame, timers, calls, native } = fixture()
  frame.keyboardBridge.setup()
  frame.keyboardBridge.startPolling()
  timers.advance(600)
  assert.equal(frame.keyboard.textareaVisible, false)
  assert.equal(calls.keyboardOpens.length, 0)
  native.request = { id: 'ordinary-official', session, kind: 'web_input', text: 'seed' }
  let focuses = 0, blurs = 0
  frame.$refs = { keyboardTextarea: { focus() { ++focuses }, blur() { ++blurs } } }
  frame.keyboardBridge.pollRequest()
  timers.advance(0)
  assert.equal(focuses, 1)
  frame.onHide()
  assert.equal(frame.browser.running, true)
  assert.equal(calls.stops.length, 0)
  frame.onKeyboardTextareaInput({ value: 'intermediate' })
  assert.equal(calls.updates.length, 1)
  frame.onKeyboardTextareaConfirm({ value: 'final' })
  assert.equal(calls.responses.length, 1)
  assert.equal(calls.responses[0].text, 'final')
  assert.equal(blurs, 1)
  native.completion = { ...native.request, status: 'confirmed' }
  frame.keyboardBridge.pollCompletion()
  timers.advance(0)
  frame.onShow()
  timers.advance(20000)
  assert.equal(frame.keyboard.textareaVisible, false)
  assert.equal(frame.keyboard.activeRequest, null)
  assert.equal(calls.starts.length, 0)
  assert.equal(calls.stops.length, 0)
  assert.equal(frame.browser.session, session)
  assert.equal(focuses, 1, 'completed retained request cannot mount another IME')
  frame.onUnload()
})

for (const backend of ['textarea', 'global']) {
  test(`Home cancels active ordinary ${backend} handoff without late focus or restart`, async () => {
    const { frame, timers, calls, native } = fixture()
    await new Promise(resolve => setImmediate(resolve))
    frame.keyboardBridge.setup()
    frame.keyboard.profileMode = backend
    native.request = { id: `ordinary-home-${backend}`, session, text: 'seed' }
    frame.$refs = { keyboardTextarea: { focus() { calls.keyboardOpens.push('textarea') }, blur() {} } }
    frame.keyboardBridge.startPolling()
    const focus = frame.keyboard.focusTimer
    const manager = frame.keyboard.session.manager
    const uuid = frame.keyboard.session.activeUuid
    timers.advance(0)
    frame.onHide()
    native.top = '222'
    native.scene = { ...native.scene, foreground: false, keyboard: false }
    frame.browserLifecycle.watch()
    timers.advance(1500)
    assert.equal(frame.browser.leaving, true)
    assert.equal(calls.stops.length, 1)
    if (focus) focus.fn()
    if (manager.listener && uuid) manager.listener(uuid, { editConfirmed: true, text: 'obsolete' })
    frame.onKeyboardTextareaConfirm({ value: 'obsolete' })
    frame.onShow()
    timers.advance(20000)
    assert.equal(calls.responses.filter(response => response.confirmed).length, 0)
    assert.equal(frame.keyboard.activeRequest, null)
    assert.equal(frame.keyboard.textareaVisible, false)
    assert.equal(calls.starts.length, 0)
    assert.equal(calls.stops.length, 1)
    assert.equal(calls.keyboardOpens.length, 1)
    if (backend === 'global') assert.deepEqual(calls.keyboardCloses, [uuid])
  })
}

test('Chromium transient hide/show retains the presented session and native browser', () => {
  const { frame, timers, calls, native } = fixture()
  const watchdog = frame.browser.watchdogTimer
  const watchdogToken = frame.browser.watchdogToken
  const startToken = frame.browser.startToken
  frame.onHide()
  assert.equal(frame.pageVisible, false)
  assert.equal(calls.visibility.at(-1).visible, false)
  assert.equal(calls.scenes.at(-1).visible, false)
  assert.equal(calls.stops.length, 0)
  assert.equal(frame.browser.running, true)
  assert.equal(frame.browser.startToken, startToken + 1)
  assert.equal(frame.browser.watchdogTimer, watchdog)
  assert.equal(frame.browser.watchdogToken, watchdogToken)
  assert.equal(frame.keyboardHideTimer.ms, 15000)
  const stale = frame.keyboardHideTimer
  timers.advance(900)
  assert.equal(calls.visibility.at(-1).visible, false)
  frame.onShow()
  assert.equal(frame.pageVisible, true)
  assert.equal(frame.keyboardHideTimer, null)
  assert.equal(frame.browser.session, session)
  assert.equal(native.session, session)
  assert.equal(calls.visibility.at(-1).visible, true)
  assert.equal(calls.scenes.at(-1).visible, true)
  stale.fn()
  assert.equal(calls.starts.length, 0)
  assert.equal(calls.stops.length, 0)
})

test('ordinary hidden Chromium stops after 15 seconds and cannot auto-start on a late show', () => {
  const { frame, timers, calls } = fixture()
  frame.onHide()
  timers.advance(14999)
  assert.equal(calls.stops.length, 0)
  timers.advance(1)
  assert.equal(calls.stops.length, 1)
  assert.equal(calls.stops[0].session, session)
  assert.equal(frame.pageVisible, false, 'deadline must not synthesize a page-show event')
  frame.onShow()
  timers.advance(100)
  assert.equal(calls.starts.length, 0)
})

test('old hidden timers cannot stop a new session or start token, or clear its timer', () => {
  for (const field of ['session', 'startToken']) {
    const { frame, calls } = fixture()
    frame.onHide()
    const stale = frame.keyboardHideTimer
    frame.browser[field] = field === 'session' ? 'b'.repeat(32) : frame.browser.startToken + 1
    stale.fn()
    assert.equal(calls.stops.length, 0, field)
    frame.onKeyboardBridgeInactive()
    const current = frame.keyboardHideTimer
    stale.fn()
    assert.equal(frame.keyboardHideTimer, current)
    assert.equal(calls.stops.length, 0)
  }
})

test('the existing keyboard-close timer is also fenced by session and token', () => {
  for (const field of ['session', 'startToken']) {
    const { frame, calls } = fixture()
    frame.pageVisible = false
    frame.onKeyboardBridgeInactive()
    const stale = frame.keyboardHideTimer
    frame.browser[field] = field === 'session' ? 'b'.repeat(32) : frame.browser.startToken + 1
    stale.fn()
    assert.equal(calls.stops.length, 0, field)
  }
})

test('unload and beforeDestroy still stop immediately and invalidate queued callbacks', () => {
  for (const hook of ['onUnload', 'beforeDestroy']) {
    const { frame, definition, calls } = fixture()
    frame.onHide()
    const stale = frame.keyboardHideTimer
    if (hook === 'onUnload') frame.onUnload()
    else definition.beforeDestroy.call(frame)
    assert.equal(calls.stops.length, 1)
    stale.fn()
    assert.equal(calls.stops.length, 1)
    assert.equal(frame.browser.watchdogTimer, null)
  }
})

test('missing engine keeps Chromium hide retention and the keyboard hide exemption', () => {
  const { frame, calls } = fixture(undefined)
  frame.onHide()
  assert.equal(calls.stops.length, 0)
  assert.ok(frame.keyboardHideTimer)
  const keyboard = fixture(undefined)
  Object.assign(keyboard.frame.keyboard, { phase: 'active', textareaVisible: true })
  keyboard.frame.onHide()
  assert.equal(keyboard.calls.stops.length, 0)
})

test('keyboard hide/show stays blocked while active and resumes its existing session when inactive', () => {
  const { frame, calls } = fixture()
  Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
  frame.onHide()
  assert.equal(calls.stops.length, 0)
  assert.equal(frame.keyboardHideTimer, null)
  frame.onShow()
  assert.equal(calls.visibility.at(-1).visible, false)
  assert.equal(calls.starts.length, 0)
  Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
  frame.onKeyboardBridgeInactive()
  assert.equal(calls.visibility.at(-1).visible, true)
  assert.equal(frame.browser.session, session)
})

test('an active keyboard keeps its hide exemption but a confirmed departure still expires', () => {
  const { frame, timers, calls, native } = fixture()
  Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
  frame.onHide()
  timers.advance(20000)
  assert.equal(calls.stops.length, 0)
  Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
  native.scene = { ...native.scene, foreground: false }
  frame.onKeyboardBridgeInactive()
  assert.equal(calls.visibility.at(-1).visible, false)
  timers.advance(14999)
  assert.equal(calls.stops.length, 0)
  timers.advance(1)
  assert.equal(calls.stops.length, 1)
  assert.equal(calls.starts.length, 0)
})

test('system terminal with a late onShow does not close the returned browser', () => {
  const { frame, timers, calls, native } = fixture()
  Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
  frame.onHide()
  Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
  native.scene = { ...native.scene, foreground: false, keyboard: true }
  frame.onKeyboardBridgeInactive()
  timers.advance(30000)
  assert.equal(calls.stops.length, 0, 'native input-method presence outlives the JS terminal')
  native.scene = { ...native.scene, foreground: true, keyboard: false }
  timers.advance(30000)
  assert.equal(calls.stops.length, 0, 'fresh own foreground is not a browser departure')
  assert.equal(frame.pageVisible, false, 'native retention must not invent onShow or input permission')
  assert.equal(calls.visibility.at(-1).visible, false)
  frame.onShow()
  timers.advance(20000)
  assert.equal(calls.stops.length, 0)
  assert.equal(calls.starts.length, 0)
})

test('keyboard return retention rejects stale, foreign or unavailable native proof', () => {
  for (const change of [{ ageMs: 501 }, { ageMs: -1 }, { status: 'pending' },
    { session: 'b'.repeat(32) }, { id: 'different-observer' }, { foreground: false }]) {
    const { frame, timers, calls, native } = fixture()
    Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
    frame.onHide()
    Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
    native.scene = { ...native.scene, ...change }
    frame.onKeyboardBridgeInactive()
    timers.advance(15000)
    assert.equal(calls.stops.length, 1, JSON.stringify(change))
  }
})

test('control-center cover retains a returning IME but departure expires after cover clears', () => {
  const { frame, timers, calls, native } = fixture()
  Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
  frame.onHide()
  Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
  native.scene = { ...native.scene, foreground: false, controlCenter: true }
  frame.onKeyboardBridgeInactive()
  timers.advance(30000)
  assert.equal(calls.stops.length, 0)
  assert.equal(calls.visibility.at(-1).visible, false)
  native.scene = { ...native.scene, controlCenter: false }
  timers.advance(15000)
  assert.equal(calls.stops.length, 1)
  assert.equal(calls.starts.length, 0)
})

test('a native status getter reentering onShow cannot stop the now-visible frame', () => {
  const { frame, calls } = fixture()
  Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
  frame.onHide()
  Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
  frame.onKeyboardBridgeInactive()
  const timer = frame.keyboardHideTimer
  const player = frame.browserLifecycle.browserPlayer
  const read = player.getBrowserStatus
  player.getBrowserStatus = () => {
    player.getBrowserStatus = read
    frame.onShow()
    return null
  }
  timer.fn()
  assert.equal(frame.pageVisible, true)
  assert.equal(calls.stops.length, 0)
  assert.equal(calls.starts.length, 0)
})

test('Home and unload retain exit authority while a keyboard return is pending', async () => {
  for (const action of ['home', 'unload']) {
    const { frame, timers, calls, native } = fixture()
    await new Promise(resolve => setImmediate(resolve))
    Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
    frame.onHide()
    Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
    frame.onKeyboardBridgeInactive()
    if (action === 'unload') frame.onUnload()
    else {
      native.top = '222'
      native.scene = { ...native.scene, foreground: false }
      frame.browserLifecycle.watch()
      timers.advance(1000)
    }
    assert.equal(calls.stops.length, 1, action)
    timers.advance(30000)
    assert.equal(calls.stops.length, 1)
    assert.equal(calls.starts.length, 0)
  }
})

test('natural show does not manufacture native foreground or bypass a native control-center state', () => {
  const { frame, native, calls } = fixture()
  frame.onHide()
  const scene = { ...native.scene, foreground: false, controlCenter: true }
  native.scene = scene
  frame.onShow()
  assert.equal(native.scene, scene)
  assert.equal(native.scene.foreground, false)
  assert.equal(native.scene.controlCenter, true)
  assert.equal(frame.browser.session, session)
  assert.equal(calls.starts.length, 0)
  assert.equal(calls.stops.length, 0)
})

test('confirmed system Home retains its native-proof one-second exit, not the 15-second deadline', async () => {
  const { frame, timers, calls, native } = fixture()
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(typeof frame.browserLifecycle.foregroundObserver.manager?.getTopApp, 'function')
  native.top = '222'
  native.scene = { ...native.scene, foreground: false }
  frame.onHide()
  frame.browserLifecycle.watch()
  timers.advance(999)
  assert.equal(calls.stops.length, 0)
  timers.advance(1)
  assert.equal(calls.stops.length, 1)
  assert.equal(frame.browser.leaving, true)
  frame.onShow()
  timers.advance(15000)
  assert.equal(calls.starts.length, 0)
  assert.equal(calls.stops.length, 1)
})

test('starting, deferred and awaiting-ready hides cancel pending launch and never launch later', async () => {
  for (const phase of ['scheduled', 'resolving', 'display', 'awaiting']) {
    const { frame, timers, calls, native } = fixture('chromium', false)
    let resolveOptions
    frame.browserLifecycle.resolveOptions = () => new Promise(resolve => { resolveOptions = resolve })
    if (phase === 'display') frame.browserLifecycle.isDisplayOff = () => true
    frame.browserLifecycle.start()
    const queued = frame.browser.startTimer
    if (phase !== 'scheduled') timers.advance(0)
    if (phase === 'awaiting') {
      Object.assign(frame.browser, { starting: false, awaitingReady: true, session })
      native.state = 'starting'; native.running = true
    }
    frame.onHide()
    assert.equal(frame.browser.leaving, true, phase)
    queued.fn()
    if (resolveOptions) resolveOptions({ engine: 'chromium', workdir: '/work' })
    await Promise.resolve(); await Promise.resolve()
    timers.advance(20000)
    assert.equal(calls.starts.length, 0, phase)
    assert.equal(calls.stops.length, 1, phase)
    frame.onShow()
    assert.equal(frame.browser.startTimer, null, phase)
    timers.advance(0)
    await Promise.resolve()
    assert.equal(calls.starts.length, 0, `late show: ${phase}`)
  }
})

test('a native browser that exited while hidden is not replaced by onShow', () => {
  const { frame, calls, native } = fixture()
  frame.onHide()
  native.running = false
  frame.onShow()
  assert.equal(frame.browser.startTimer, null)
  assert.equal(frame.browser.leaving, true)
  assert.equal(calls.starts.length, 0)
})

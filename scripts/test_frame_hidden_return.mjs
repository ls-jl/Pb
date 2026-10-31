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

function fixture(engine = 'chromium', ready = true) {
  const timers = new Timers()
  const calls = { starts: [], stops: [], visibility: [], scenes: [], navigation: [], warnings: [] }
  const native = { running: ready, state: ready ? 'ready' : 'exited', session, top: '111',
    scene: { id: 'host-scene', session, status: 'ready', ageMs: 0, foreground: true, keyboard: false, controlCenter: false } }
  const browserPlayer = {
    isBrowserRunning: () => native.running,
    getBrowserStatus: () => ({ state: native.running ? native.state : 'exited', session: native.session, host: native.scene }),
    getSystemDisplayConfig: () => ({ displayPowerKnown: true, displayPower: 0 }),
    getHostApplicationConfig: () => JSON.stringify({ appId: '111', registry: JSON.stringify({
      PackageList: [{ Category: 'HOME', SystemApp: true, id: '222' }],
    }) }),
    setBrowserVisible: value => { calls.visibility.push({ session: value.session, visible: value.visible }); return true },
    refreshHostScene: value => calls.scenes.push({ session: value.session, visible: value.visible }),
    startBrowser: value => { calls.starts.push(value); native.running = true; return 123 },
    stopBrowser: value => { calls.stops.push({ session: value.session, workdir: value.workdir }); native.running = false },
    consumeBrowserExitStatus: () => ({ reason: 'user_shutdown', code: 74, session: native.session }),
  }
  const context = vm.createContext({
    browserPlayer, appConfig: { props: { browser_engine: engine } },
    browserDataPath: () => '/work', browserOptions: async () => ({ engine, workdir: '/work' }),
    normalizeBrowserMode: value => value, LAST_BROWSER_MODE: 'last', keyboardBackendOverride: () => 'auto',
    console: { warn: (...args) => calls.warnings.push(args.join(' ')) },
    Date: class extends Date { static now() { return timers.now } },
    setTimeout: (fn, ms) => timers.set(fn, ms), clearTimeout: timers.clear,
    setInterval: (fn, ms) => timers.set(fn, ms, true), clearInterval: timers.clear,
    $falcon: { navTo: (...args) => calls.navigation.push(args) },
  })
  const evaluate = (source, filename) => vm.runInContext(source.replace(/^export /gm, ''), context, { filename })
  evaluate(read('src/utils/browser-foreground.js'), 'browser-foreground.js')
  evaluate(read('src/utils/keyboard-event.js'), 'keyboard-event.js')
  evaluate(read('src/utils/keyboard-bridge.js').replace(/^import .*$/gm, ''), 'keyboard-bridge.js')
  evaluate(read('src/utils/browser-lifecycle.js')
    .replace(/import \{[\s\S]*?\} from '\.\/display-resolver'/, '')
    .replace(/^import .*$/gm, ''), 'browser-lifecycle.js')
  vm.runInContext(vue.replace(/^import .*$/gm, '').replace('export default', 'this.Frame ='), context, { filename: 'frame.vue' })
  const definition = context.Frame
  const frame = Object.assign(definition.data(), { $page: { options: { workdir: '/work' } } })
  for (const [name, method] of Object.entries(definition.methods)) frame[name] = method.bind(frame)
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

test('WPE keeps immediate hide stop and the keyboard hide exemption', () => {
  const { frame, calls } = fixture('wpe')
  frame.onHide()
  assert.equal(calls.stops.length, 1)
  assert.equal(frame.keyboardHideTimer, null)
  const keyboard = fixture('wpe')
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

test('an active keyboard keeps its old hide exemption and closing it starts the bounded hidden deadline', () => {
  const { frame, timers, calls } = fixture()
  Object.assign(frame.keyboard, { phase: 'active', textareaVisible: true })
  frame.onHide()
  timers.advance(20000)
  assert.equal(calls.stops.length, 0)
  Object.assign(frame.keyboard, { phase: 'idle', textareaVisible: false })
  frame.onKeyboardBridgeInactive()
  assert.equal(calls.visibility.at(-1).visible, false)
  timers.advance(14999)
  assert.equal(calls.stops.length, 0)
  timers.advance(1)
  assert.equal(calls.stops.length, 1)
  assert.equal(calls.starts.length, 0)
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

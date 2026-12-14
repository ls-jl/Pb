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

let source = fs.readFileSync(new URL('../src/utils/browser-lifecycle.js', import.meta.url), 'utf8')
const foreground = fs.readFileSync(new URL('../src/utils/browser-foreground.js', import.meta.url), 'utf8')
source = source.replace("'./browser-foreground'", `'data:text/javascript;base64,${Buffer.from(foreground).toString('base64')}'`)
const host = fs.readFileSync(new URL('../src/utils/browser-host-platform.js', import.meta.url), 'utf8')
source = source.replace("'./browser-host-platform'", `'data:text/javascript;base64,${Buffer.from(host).toString('base64')}'`)
source = source.replace(
  /import \{[\s\S]*?\} from '\.\/display-resolver'/,
  `const LAST_BROWSER_MODE = 'last'
const browserDataPath = () => ''
const browserOptions = async () => ({})
const normalizeBrowserMode = (value) => ['native', 'rotate90', 'rotate180', 'rotate270'].includes(String(value)) ? String(value) : 'native'`,
)
const lifecycle = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)

assert.deepEqual(lifecycle.parseBrowserExitStatus(''), {
  reason: 'exited', code: null, browserMode: '', message: '浏览器已退出',
})
assert.deepEqual(lifecycle.parseBrowserExitStatus(JSON.stringify({
  reason: 'rotation_change', code: 72, browserMode: 'rotate90',
})), {
  reason: 'rotation_change', code: 72, browserMode: 'rotate90', message: '正在应用显示方向',
})
assert.equal(lifecycle.parseBrowserExitStatus(JSON.stringify({
  reason: 'rotation_change', code: 72, browserMode: 'invalid',
})).browserMode, 'native')
assert.equal(lifecycle.parseBrowserExitStatus(JSON.stringify({
  reason: 'user_shutdown', code: 74,
})).reason, 'user_shutdown')
assert.equal(lifecycle.parseBrowserExitStatus(JSON.stringify({
  reason: 'start_failed', code: 91,
})).message, '浏览器启动失败（错误码 91）')
assert.equal(lifecycle.parseBrowserExitStatus('{bad json').reason, 'invalid')
assert.deepEqual(lifecycle.parseBrowserExitStatus('{"reason":"diagnostic_timeout","code":124}'), {
  reason: 'diagnostic_timeout', code: 124, browserMode: '', message: '限时诊断已结束，浏览器已关闭',
})
assert.deepEqual(lifecycle.parseBrowserExitStatus('{"reason":"memory_pressure","code":137}'), {
  reason: 'memory_pressure', code: 137, browserMode: '', message: '设备内存不足，已关闭浏览器以保护系统',
})

console.log('browser lifecycle exit fixtures passed: 7')

const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
function controller() {
  const component = {
    pageVisible: true,
    browser: lifecycle.createBrowserLifecycleState(),
    pageOptions: () => ({ workdir: '/tmp/lifecycle-fixture' }),
  }
  const calls = []
  const native = {
    isBrowserRunning: () => false,
    stopBrowser: () => calls.push('stop'),
    startBrowser: () => { calls.push('start'); return 123 },
  }
  const instance = new lifecycle.BrowserLifecycle(component, native, null)
  instance.leaveFrame = reason => calls.push(`leave:${reason}`)
  return { instance, component, calls }
}

{
  const { instance, component } = controller()
  const old = 'a'.repeat(32)
  const attempts = []
  component.browser.session = old
  instance.browserPlayer.stopBrowser = ({ session }) => {
    attempts.push(session)
    return attempts.length === 3
  }
  instance.stop()
  component.browser.session = 'b'.repeat(32)
  await delay(360)
  assert.deepEqual(attempts, [old, old, old], 'deferred stop must never retarget the replacement')
}

{
  const { instance, component } = controller()
  const session = 'a'.repeat(32)
  let evidence = { source: 'browser_gpu_manager', status: 'gpu', session, generation: 1,
    presentation_epoch: 1, sequence: '1', presented: true, age_us: '50' }
  let phase = 'ready'
  instance.browserPlayer.getBrowserStatus = () => JSON.stringify({ state: phase, session, renderer: evidence })
  instance.publishVisibility = () => {}
  instance.startHostSceneObserver = () => {}
  Object.preventExtensions(component.browser)
  const warn = console.warn
  const logs = []
  console.warn = message => logs.push(message)
  try {
    instance.updateNativeStatus()
    assert.equal(instance.rendererEvidence.status, 'gpu')
    evidence = { ...evidence, age_us: '1000000' }
    instance.updateNativeStatus()
    assert.equal(logs.length, 1, 'age changes must not become per-poll log writes')
    evidence = { ...evidence, status: 'busy', sequence: '2', presentation_epoch: 2 }
    instance.updateNativeStatus()
    assert.equal(instance.rendererEvidence.status, 'busy')
    assert.equal(logs.length, 2)
    const valid = evidence
    for (const invalid of [null, { ...valid, session: 'b'.repeat(32) },
      { ...valid, source: 'probe' }, { ...valid, sequence: '0' },
      { ...valid, generation: 0 }, { ...valid, presented: false },
      { ...valid, status: 'gpu\nprivate-data' }]) {
      evidence = invalid
      instance.updateNativeStatus()
      assert.equal(instance.rendererEvidence, null)
      assert.equal(component.browser.running, true, 'optional evidence is not readiness authority')
    }
    evidence = valid
    phase = 'starting'
    instance.updateNativeStatus()
    assert.equal(instance.rendererEvidence, null)
    phase = 'ready'
    instance.updateNativeStatus()
    instance.cancelPendingStart()
    assert.equal(instance.rendererEvidence, null)
    assert.equal(instance.rendererEvidenceKey, '')
  } finally {
    console.warn = warn
  }
}

{
  const { instance, component, calls } = controller()
  let rejectOld
  instance.resolveOptions = () => new Promise((resolve, reject) => { rejectOld = reject })
  instance.start()
  await delay(10)
  instance.stop()
  component.browser.running = true
  component.browser.starting = true
  rejectOld(new Error('stale rejection'))
  await delay(10)
  assert.deepEqual(calls, ['stop'], 'stale failures must not leave the new session')
  assert.equal(component.browser.running, true)
  assert.equal(component.browser.starting, true, 'stale finally must not clear new startup')
}
{
  const { instance, component, calls } = controller()
  instance.restartForRotation('rotate90')
  component.pageVisible = false
  instance.stop()
  assert.equal(component.browser.browserModeOverride, '', 'stopped frame cannot apply a stale rotation to a normal launch')
  await delay(130)
  assert.deepEqual(calls, ['stop'], 'rotation timer must not start after stop/hide')
}
{
  const { instance, component, calls } = controller()
  component.pageVisible = false
  instance.start()
  await delay(10)
  assert.deepEqual(calls, [], 'a hidden page cannot start Chromium')
}
{
  const { instance, component, calls } = controller()
  const navigations = []
  globalThis.$falcon = { navTo: (...args) => navigations.push(args) }
  instance.leaveFrame = lifecycle.BrowserLifecycle.prototype.leaveFrame.bind(instance)
  instance.leaveFrame('closed')
  component.pageVisible = false
  instance.stop()
  await delay(130)
  assert.equal(navigations.length, 0, 'hidden or unloaded page cannot navigate later')
  component.pageVisible = true
  instance.scheduleReturn()
  await delay(130)
  assert.equal(navigations.length, 1, 'show resumes pending exit instead of restarting Chromium')
  assert.equal(navigations[0][1].browserStatus, 'closed')
  assert.deepEqual(calls, ['stop', 'stop'])
  delete globalThis.$falcon
}
console.log('browser lifecycle async fixtures passed: 4')

{
  const { instance, component } = controller()
  component.pageOptions = () => ({ engine: 'chromium', workdir: '/tmp/lifecycle-fixture', directLaunch: true })
  component.browser.session = 'a'.repeat(32)
  const routes = []
  let closed = 0, phase = 'stopping'
  component.closeBrowserApplication = () => { closed++ }
  instance.browserPlayer.getBrowserStatus = () => ({ state: phase, session: component.browser.session })
  globalThis.$falcon = { navTo: (...args) => routes.push(args) }
  instance.leaveFrame = lifecycle.BrowserLifecycle.prototype.leaveFrame.bind(instance)
  instance.leaveFrame('浏览器已关闭', 'user_shutdown')
  await delay(130)
  assert.equal(closed, 0, 'cannot close the host app while supervisor resources are still held')
  phase = 'exited'
  await delay(130)
  assert.equal(closed, 1)
  assert.equal(routes.length, 0)
  delete globalThis.$falcon
}
for (const reason of ['start_failed', 'crash', 'memory_pressure']) {
  const { instance, component } = controller()
  component.pageOptions = () => ({ engine: 'chromium', workdir: '/tmp/lifecycle-fixture', directLaunch: true })
  const routes = []
  globalThis.$falcon = { navTo: (...args) => routes.push(args) }
  instance.leaveFrame = lifecycle.BrowserLifecycle.prototype.leaveFrame.bind(instance)
  instance.leaveFrame(reason, reason)
  await delay(130)
  assert.equal(routes.length, 1)
  assert.equal(routes[0][0], 'browser')
  assert.equal(routes[0][1].autoLaunchBlocked, true)
  instance.scheduleReturn = () => { throw new Error('must not restart') }
  instance.leaveFrame('second failure')
  delete globalThis.$falcon
}

{
  const { instance, component, calls } = controller()
  component.pageOptions = () => ({ engine: 'wpe', workdir: '/tmp/foreign-wpe' })
  instance.leaveFrame = lifecycle.BrowserLifecycle.prototype.leaveFrame.bind(instance)
  instance.scheduleReturn = () => {}
  instance.browserPlayer.isBrowserRunning = () => { throw new Error('must not inspect a rejected engine') }
  instance.start()
  instance.stop()
  await delay(10)
  assert.equal(component.browser.leaving, true)
  assert.deepEqual(calls, [], 'explicit WPE cannot launch or stop a foreign browser')
}

{
  const { instance, component } = controller()
  component.pageOptions = () => ({ workdir: '/tmp/chromium-fixture', engine: 'chromium', url: 'https://example.test' })
  assert.equal(instance.pageOptions().resumeSession, undefined, 'ordinary launch respects startup preferences')
  component.browser.browserModeOverride = 'rotate90'
  const options = instance.pageOptions()
  assert.equal(options.url, 'about:blank', 'rotation must not navigate to the launch URL')
  assert.equal(options.resumeSession, true, 'rotation must preserve tabs even when restore-on-start is off')
}

{
  const { instance, component, calls } = controller()
  component.pageOptions = () => ({ workdir: '/tmp/chromium-fixture', engine: 'chromium' })
  let status = { state: 'starting', session: 'a'.repeat(32), pid: 123 }
  instance.browserPlayer.getBrowserStatus = () => JSON.stringify(status)
  instance.resolveOptions = async () => ({ engine: 'chromium' })
  instance.start()
  await delay(10)
  assert.equal(component.browser.running, false, 'PID must not mean first-frame ready')
  assert.equal(component.browser.awaitingReady, true)
  instance.start()
  await delay(10)
  assert.equal(calls.filter(x => x === 'start').length, 1, 'waiting for first frame must not duplicate startup')
  status.state = 'ready'
  instance.watch()
  assert.equal(component.browser.running, true)
  component.browser.readyDeadline = Date.now() - 1
  status.state = 'starting'
  instance.watch()
  assert.equal(component.browser.running, false, 'GPU/Profile restart clears ready until a new presented frame')
  assert.equal(calls.filter(x => x.startsWith('leave:')).length, 0,
    'a controlled restart must not reuse the initial startup deadline')
  assert.ok(component.browser.readyDeadline > Date.now(), 'controlled restart gets its own presentation deadline')
  assert.ok(component.browser.readyDeadline - Date.now() > 55000,
    'presentation budget must include GPU probing, safe cleanup and one CPU attempt')
  const restartDeadline = component.browser.readyDeadline
  instance.watch()
  assert.equal(component.browser.readyDeadline, restartDeadline, 'polling cannot extend the restart deadline')
  status.session = 'b'.repeat(32)
  instance.watch()
  assert.equal(calls.at(-1), 'leave:浏览器会话已被替换')
  instance.stop()
  assert.equal(component.browser.awaitingReady, false)
}
{
  const { instance, component, calls } = controller()
  component.pageOptions = () => ({ workdir: '/tmp/chromium-fixture', engine: 'chromium' })
  component.browser.readyDeadline = Date.now() - 1
  instance.browserPlayer.getBrowserStatus = () => ({ state: 'starting', session: 'c'.repeat(32) })
  instance.watch()
  assert.equal(calls.at(-1), 'leave:浏览器首帧呈现超时')
  instance.stop()
}
console.log('Chromium lifecycle fixtures passed: presented readiness, restart, generation, timeout and stop')

{
  const originalSetTimeout = globalThis.setTimeout
  const originalClearTimeout = globalThis.clearTimeout
  const timers = new Map()
  let nextTimer = 1
  globalThis.setTimeout = (fn, ms) => {
    const id = nextTimer++
    timers.set(id, { fn, ms })
    return id
  }
  globalThis.clearTimeout = id => timers.delete(id)
  const run = id => {
    const task = timers.get(id)
    assert.ok(task, 'timer must still be owned')
    timers.delete(id)
    task.fn()
  }
  function powerController() {
    const value = controller()
    value.component.pageOptions = () => ({ engine: 'chromium', workdir: '/tmp/power-fixture' })
    value.instance.startWatchdog = () => {}
    value.instance.updateNativeStatus = () => ({ state: 'ready' })
    value.instance.resolveOptions = async () => ({ engine: 'chromium' })
    return value
  }
  try {
    const { instance, component, calls } = powerController()
    let power = 4
    instance.browserPlayer.getSystemDisplayConfig = () => JSON.stringify({ displayPowerKnown: true, displayPower: power })
    instance.start()
    run(component.browser.startTimer)
    assert.deepEqual(calls, [])
    assert.equal(component.browser.waitingDisplay, true)
    assert.equal(component.browser.starting, false)
    assert.equal(component.browser.readyDeadline, 0, 'off-screen waiting does not spend presentation timeout')
    const firstRetry = component.browser.displayTimer
    assert.equal(timers.get(firstRetry).ms, 1000)
    run(firstRetry)
    run(component.browser.startTimer)
    assert.deepEqual(calls, [], 'sleep polling must not prepare or spawn a runtime')
    power = 0
    instance.start() // onShow can race with the pending retry.
    assert.equal(timers.has(component.browser.displayTimer), false)
    run(component.browser.startTimer)
    await Promise.resolve()
    assert.deepEqual(calls, ['start'])
    assert.equal(component.browser.waitingDisplay, false)
    instance.stop()

    for (const cancel of ['stop', 'hidden', 'leaving']) {
      const trial = powerController()
      trial.instance.browserPlayer.getSystemDisplayConfig = () => ({ displayPowerKnown: true, displayPower: 4 })
      trial.instance.start()
      run(trial.component.browser.startTimer)
      const retry = timers.get(trial.component.browser.displayTimer).fn
      if (cancel === 'stop') trial.instance.stop()
      else {
        if (cancel === 'hidden') trial.component.pageVisible = false
        else trial.component.browser.leaving = true
        trial.instance.cancelPendingStart()
      }
      retry()
      assert.equal(trial.component.browser.displayTimer, null)
      assert.equal(trial.component.browser.waitingDisplay, false)
      assert.deepEqual(trial.calls, cancel === 'stop' ? ['stop'] : [])
    }
    const reentrant = powerController()
    reentrant.instance.browserPlayer.getSystemDisplayConfig = () => {
      reentrant.instance.stop()
      return { displayPowerKnown: true, displayPower: 4 }
    }
    reentrant.instance.start()
    run(reentrant.component.browser.startTimer)
    assert.deepEqual(reentrant.calls, ['stop'])
    assert.equal(reentrant.component.browser.waitingDisplay, false, 'stale getter result cannot arm a new timer')

    for (const raw of [undefined, null, '{}', '{invalid', {}, { displayPowerKnown: false, displayPower: 4 },
      { displayPowerKnown: true, displayPower: '4' }, { displayPowerKnown: true, displayPower: 0 }]) {
      instance.browserPlayer.getSystemDisplayConfig = () => raw
      assert.equal(instance.isDisplayOff(), false, 'unknown power does not disable older APIs')
    }
    instance.browserPlayer.getSystemDisplayConfig = () => { throw Error('unavailable') }
    assert.equal(instance.isDisplayOff(), false)
    assert.equal(timers.size, 0)

    const resuming = powerController()
    let oldRunning = true
    resuming.instance.browserPlayer.isBrowserRunning = () => oldRunning
    resuming.instance.browserPlayer.getSystemDisplayConfig = () => ({ displayPowerKnown: true, displayPower: 0 })
    resuming.instance.updateNativeStatus = () => ({ state: 'stopping' })
    resuming.instance.start()
    assert.deepEqual(resuming.calls, [], 'normal teardown onShow must not leave Frame or launch over the old owner')
    assert.equal(resuming.component.browser.waitingStop, true)
    assert.equal(resuming.component.browser.readyDeadline, 0)
    assert.equal(timers.get(resuming.component.browser.stopTimer).ms, 250)
    run(resuming.component.browser.stopTimer)
    assert.deepEqual(resuming.calls, [], 'retry must still wait for actual owner exit')
    oldRunning = false
    run(resuming.component.browser.stopTimer)
    run(resuming.component.browser.startTimer)
    await Promise.resolve()
    assert.deepEqual(resuming.calls, ['start'])
    assert.equal(resuming.component.browser.waitingStop, false)
    resuming.instance.stop()

    const asleepOld = powerController()
    asleepOld.instance.browserPlayer.isBrowserRunning = () => true
    asleepOld.instance.browserPlayer.getSystemDisplayConfig = () => ({ displayPowerKnown: true, displayPower: 4 })
    asleepOld.instance.updateNativeStatus = () => { throw Error('must not attach/watch a sleeping old owner') }
    asleepOld.instance.start()
    assert.deepEqual(asleepOld.calls, [])
    assert.equal(asleepOld.component.browser.waitingDisplay, true)
    assert.equal(asleepOld.component.browser.waitingStop, false)
    asleepOld.instance.stop()

    for (const cancel of ['stop', 'hidden', 'leaving']) {
      const trial = powerController()
      trial.instance.browserPlayer.isBrowserRunning = () => true
      trial.instance.updateNativeStatus = () => ({ state: 'stopping' })
      trial.instance.start()
      const retry = timers.get(trial.component.browser.stopTimer).fn
      if (cancel === 'stop') trial.instance.stop()
      else {
        trial.component.pageVisible = cancel !== 'hidden'
        trial.component.browser.leaving = cancel === 'leaving'
        trial.instance.cancelPendingStart()
      }
      retry()
      assert.equal(trial.component.browser.stopTimer, null)
      assert.equal(trial.component.browser.waitingStop, false)
      assert.deepEqual(trial.calls, cancel === 'stop' ? ['stop'] : [])
    }
    for (const boundary of ['running', 'status']) {
      const trial = powerController()
      trial.instance.browserPlayer.isBrowserRunning = () => {
        if (boundary === 'running') trial.instance.stop()
        return true
      }
      trial.instance.updateNativeStatus = () => {
        trial.instance.stop()
        throw Error('stale native status failure')
      }
      trial.instance.start()
      assert.deepEqual(trial.calls, ['stop'], 'a stale preflight cannot navigate or arm another retry')
      assert.equal(trial.component.browser.stopTimer, null)
    }
    assert.equal(timers.size, 0)
  } finally {
    globalThis.setTimeout = originalSetTimeout
    globalThis.clearTimeout = originalClearTimeout
  }
  console.log('Chromium display-power startup passed: asleep, wake, cancel, stale and unknown state')
}

{
  const { instance, component } = controller()
  component.pageOptions = () => ({ workdir: '/tmp/chromium-fixture', engine: 'chromium' })
  const status = { state: 'starting', session: 'f'.repeat(32), pid: 123 }
  instance.browserPlayer.getBrowserStatus = () => status
  instance.resolveOptions = async () => ({ engine: 'chromium' })
  instance.start()
  await delay(10)
  status.state = 'ready'
  await delay(250)
  assert.equal(component.browser.running, true, 'presented startup must not wait for the idle one-second poll')
  instance.stop()
}

{
  const { instance, component } = controller()
  component.pageOptions = () => ({ engine: 'chromium', workdir:'/tmp/permission' })
  let status = {state:'ready',session:'d'.repeat(32)}
  const permissions = []
  instance.browserPlayer.getBrowserStatus = () => status
  instance.browserPlayer.setBrowserVisible = value => { permissions.push(value); return true }
  instance.updateNativeStatus()
  instance.updateNativeStatus()
  assert.equal(permissions.length,1,'unchanged status must not cause repeated permission fsync')
  assert.equal(permissions[0].visible,true)
  instance.publishVisibility(false)
  assert.equal(permissions.at(-1).visible,false,'keyboard/hide blocks input immediately')
  instance.keyboardBridge = {isActive:()=>true}
  instance.updateNativeStatus()
  assert.equal(permissions.length,2,'active keyboard remains blocked even when page reports shown')
  instance.keyboardBridge = null
  instance.updateNativeStatus()
  assert.equal(permissions.at(-1).visible,true)
  status={state:'starting',session:'d'.repeat(32)}
  instance.updateNativeStatus()
  assert.equal(permissions.at(-1).visible,false,'controlled restart stays blocked until presented')
  component.browser.session=''
  status={state:'ready',session:'e'.repeat(32)}
  instance.updateNativeStatus()
  assert.equal(permissions.at(-1).session,status.session,'new session must publish even if visible state is unchanged')
}
console.log('Chromium permission fixtures passed: deduplication, IME block, presented restart and new session')

const { SystemHomeObserver } = await import(`data:text/javascript;base64,${Buffer.from(foreground).toString('base64')}`)
async function homeController(nativeDeparture = false, completedKeyboard = false) {
  const fixture = controller()
  const { instance, component } = fixture
  component.pageOptions = () => ({ engine:'chromium', workdir:'/tmp/owned-home' })
  const status = { state:'ready', session:'a'.repeat(32) }
  const state = { top:'111', now:0, closes:[], reads:0 }
  const stops = []
  instance.browserPlayer.stopBrowser = options => { stops.push(options); fixture.calls.push('stop') }
  instance.browserPlayer.getBrowserStatus = () => { state.reads++; return status }
  instance.keyboardBridge = { isActive:()=>!completedKeyboard, stopPolling() {}, cancelActiveRequest() {} }
  if (nativeDeparture) {
    status.host = {id:'host-scene',session:status.session,status:'ready',ageMs:20,
      foreground:false,keyboard:false,controlCenter:false}
  }
  instance.leaveFrame = lifecycle.BrowserLifecycle.prototype.leaveFrame.bind(instance)
  instance.foregroundObserver = new SystemHomeObserver(() => JSON.stringify({ appId:'111',
    registry:JSON.stringify({ PackageList:[{ Category:'HOME', SystemApp:true, id:'222' }] }) }),
  async () => ({ getTopApp:()=>state.top, closeApp:(...args)=>state.closes.push(args) }), () => state.now)
  instance.watch(); await delay(0); instance.watch()
  component.pageVisible = false; state.top = nativeDeparture ? '333' : '222'; state.now = 1000; instance.watch()
  state.now = nativeDeparture ? 16000 : 2000; instance.watch()
  assert.equal(component.browser.leaving,true)
  assert.deepEqual(fixture.calls,['stop'],'Home only stops the currently owned browser once')
  assert.deepEqual(stops,[{workdir:'/tmp/owned-home',session:status.session}],
    'Home shutdown must pass its observed session to the native stop fence')
  assert.equal(state.closes.length,0,'the MiniApp must outlive native browser exit')
  return { ...fixture, status, state }
}
{
  const { instance, state, calls } = await homeController()
  for(let i=0;i<5;i++)instance.watch()
  assert.deepEqual(calls,['stop'],'late watches cannot repeat the owned shutdown')
  assert.deepEqual(state.closes,[],'Home observation must not close any MiniApp')
  instance.stop()
}
{
  const { instance } = await homeController(true)
  instance.stop()
}
{
  const { instance } = await homeController(true,true)
  instance.stop()
}
console.log('Production Home shutdown: existing owned stop path, no MiniApp closure or extra polling loop passed')

for (const mode of ['freeze', 'slow']) {
  const { instance, component, calls } = controller()
  const session = 'a'.repeat(32)
  instance.browserPlayer.getBrowserStatus = () => ({ state: 'ready', session,
    performance: { background: mode } })
  instance.publishVisibility = () => {}
  instance.startHostSceneObserver = () => {}
  let departures = 0
  instance.foregroundObserver = { start() {}, stop() {}, observe() { departures++; return true } }
  component.pageVisible = false
  instance.watch()
  assert.equal(component.browser.backgroundMode, mode)
  assert.equal(component.browser.running, true)
  assert.equal(departures, 0, 'retained background mode must not run the close-only observer')
  assert.deepEqual(calls, [])
  instance.browserPlayer.getBrowserStatus = () => ({ state: 'ready', session,
    performance: { background: 'unknown' } })
  instance.watch()
  assert.equal(component.browser.backgroundMode, 'close', 'unknown native policy fails to close mode')
  assert.equal(departures, 1)
  assert.deepEqual(calls, ['leave:浏览器已关闭'])
}
console.log('Performance background fixtures passed: freeze, slow and unknown-policy close')

{
  const { instance, component } = controller()
  const calls = []
  let legacyReads = 0
  component.browser.session = 'e'.repeat(32)
  component.browser.running = true
  component.$refs = { browserRoot: {} }
  component.hostWindowManager = () => ({ hasWindowFocus: () => { legacyReads++; return true } })
  instance.browserPlayer.refreshHostScene = value => calls.push(value)
  instance.hostPlatform.observeProvider({session: component.browser.session,
    platformFocus: {provider: 'native-root', state: 'native-root:focused'}})
  instance.hostPlatform.refreshHostScene()
  assert.equal(legacyReads, 0, 'native capability must stop redundant legacy focus polling')
  assert.equal(calls.at(-1).element, component.$refs.browserRoot)
  assert.equal(calls.at(-1).focus, -1)
  instance.hostPlatform.observeProvider({session: component.browser.session,
    platformFocus: {provider: 'legacy-am', state: 'legacy-am:api-unavailable'}})
  instance.hostPlatform.refreshHostScene()
  assert.equal(legacyReads, 1)
  assert.equal(calls.at(-1).focus, 1)
  instance.hostPlatform.observeProvider({session: 'f'.repeat(32)})
  assert.equal(instance.hostPlatform.nativeFocus, false, 'a replacement session cannot inherit the old provider')
}

{
  const realSet = globalThis.setTimeout, realClear = globalThis.clearTimeout
  const timers = [], calls = []
  globalThis.setTimeout = (callback, milliseconds) => {
    const timer = { callback, milliseconds, cancelled: false }; timers.push(timer); return timer
  }
  globalThis.clearTimeout = timer => { if (timer) timer.cancelled = true }
  const { instance, component } = controller()
  try {
    component.pageOptions = () => ({ engine: 'chromium', workdir: '/tmp/host-scene' })
    component.browser.session = '1'.repeat(32)
    component.browser.running = true
    component.$refs = { browserRoot: { nativeElement: true } }
    instance.browserPlayer.refreshHostScene = value => calls.push(value)
    instance.startHostSceneObserver()
    assert.equal(calls.length, 1)
    assert.deepEqual(calls[0], { session: '1'.repeat(32), workdir: '/tmp/host-scene', visible: true, displayVisible: true,
      focus: -1, element: component.$refs.browserRoot, ime: false, page: instance.hostPlatform.page, sequence: 1 })
    assert.equal(timers.at(-1).milliseconds, 100)
    instance.startHostSceneObserver()
    assert.equal(calls.length, 1, 'same owner must not create another heartbeat')
    component.browser.running = false
    component.browser.awaitingReady = true
    timers.at(-1).callback()
    assert.equal(calls.at(-1).visible, false, 'bootstrap must not grant input')
    assert.equal(calls.at(-1).displayVisible, true, 'bootstrap display cannot wait for first presentation')
    component.browser.running = true
    component.browser.awaitingReady = false
    instance.keyboardBridge = { isActive: () => true }
    timers.at(-1).callback()
    assert.equal(calls.at(-1).visible, false)
    const stale = timers.at(-1)
    component.browser.session = '2'.repeat(32)
    stale.callback()
    assert.equal(calls.length, 3, 'old-session callback must not refresh the new owner')
    instance.startHostSceneObserver()
    assert.equal(calls.at(-1).session, '2'.repeat(32))
    const late = timers.at(-1)
    instance.stopHostSceneObserver()
    assert.ok(late.cancelled)
    late.callback()
    assert.equal(calls.length, 4)
    component.pageOptions = () => ({})
    instance.startHostSceneObserver()
    assert.equal(calls.length, 5, 'missing engine still samples the Chromium scene')
  } finally {
    instance.stopHostSceneObserver()
    globalThis.setTimeout = realSet; globalThis.clearTimeout = realClear
  }
}
console.log('Production host-scene heartbeat: single owner, bounded cadence, IME block, stale session and teardown passed')

{
  const { component, instance } = controller()
  const callbacks = new Map(), samples = []
  let focus = true
  const manager = { on: (e, cb) => callbacks.set(e, cb),
    off: (e, cb) => { assert.equal(callbacks.get(e), cb); callbacks.delete(e) },
    hasWindowFocus: () => focus }
  component.hostWindowManager = () => manager
  component.browser.session = 'c'.repeat(32)
  component.browser.running = true
  instance.browserPlayer.refreshHostScene = sample => samples.push(sample)
  instance.startHostSceneObserver()
  assert.equal(samples.at(-1).focus, 1)
  const old = callbacks.get('windowAttachState')
  focus = false; old()
  assert.equal(samples.at(-1).focus, 0)
  focus = undefined; callbacks.get('topApp')()
  assert.equal(samples.at(-1).focus, -1)
  focus = true; instance.keyboardBridge = { isActive: () => true }; old()
  assert.equal(samples.at(-1).ime, true)
  assert.equal(samples.at(-1).visible, false)
  assert.deepEqual(samples.map(s => s.sequence), [1, 2, 3, 4])
  instance.stopHostSceneObserver()
  old()
  assert.equal(callbacks.size, 0)
  assert.equal(samples.length, 4)
}

{
  const { instance, component } = controller()
  const values = []
  component.$page = { $npage: { setDisableLeftSwipeBack: value => values.push(value) } }
  instance.configureHostPageGestures()
  assert.deepEqual(values, [true], 'missing engine uses Chromium Page gesture policy')
  component.pageOptions = () => ({ engine: 'chromium' })
  instance.configureHostPageGestures()
  instance.configureHostPageGestures()
  assert.deepEqual(values, [true], 'Only the owned Chromium Page is configured once')
  const another = controller()
  another.component.pageOptions = () => ({ engine: 'chromium' })
  another.instance.configureHostPageGestures()
  assert.ok(!another.instance.hostPageGesturesConfigured, 'missing native Page must remain retryable')
  let fail = true
  another.component.$page = { $npage: { setDisableLeftSwipeBack: value => {
    if (fail) throw new Error('not attached yet')
    values.push(value)
  } } }
  another.instance.configureHostPageGestures()
  assert.ok(!another.instance.hostPageGesturesConfigured)
  fail = false
  another.instance.configureHostPageGestures()
  assert.equal(another.instance.hostPageGesturesConfigured, true)
  assert.deepEqual(values, [true, true])
}
console.log('Chromium native Page gesture flag: owned lifetime, Chromium default, late attachment and failed call passed')

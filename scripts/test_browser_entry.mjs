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

const read = path => fs.readFileSync(new URL(`../${path}`, import.meta.url), 'utf8')
const { BrowserEntry, browserLaunchOptions } = await import(`data:text/javascript;base64,${Buffer.from(read('src/utils/browser-entry.js')).toString('base64')}`)
function fixture(reply) {
  const calls = []
  const native = { getStartupPreference: async () => reply,
    launchDiagnostics: ({ operation }) => { calls.push(operation); return { owner: 'temporary-owner' } } }
  const entry = new BrowserEntry({ native, table: () => calls.push('table'),
    navigate: (...args) => calls.push(args), options: () => ({ url: 'https://example.test/', browserMode: 'rotate90' }) })
  return { calls, native, entry }
}
{
  const { entry, calls } = fixture({ directBrowser: false })
  await entry.show(); await entry.show()
  assert.deepEqual(calls, ['table'])
}
{
  const { entry, calls } = fixture({ directBrowser: true })
  await Promise.all([entry.show(), entry.show()])
  const routes = calls.filter(Array.isArray)
  assert.equal(routes.length, 1)
  assert.equal(routes[0][0], 'frame')
  assert.equal(routes[0][1].browserMode, 'last')
  assert.equal(routes[0][1].directLaunch, true)
  assert.equal(routes[0][1].observeLaunch, '')
  assert.equal(routes[0][1].url, 'https://example.test/')
  assert.ok(!calls.includes('table'))
  assert.deepEqual(calls, routes, 'no diagnostics before the frame confirms browser terms')
  entry.hide(); await entry.show()
  assert.equal(calls.filter(Array.isArray).length, 2, 'a fresh application entry can launch again')
}
{
  const { entry, native, calls } = fixture(null)
  let resolve
  native.getStartupPreference = () => new Promise(done => { resolve = done })
  const pending = entry.show()
  entry.hide(); resolve({ directBrowser: true }); await pending
  assert.deepEqual(calls, [], 'Home invalidates the pending preference reply, including diagnostics')
  native.getStartupPreference = async () => ({ directBrowser: false })
  await entry.show()
  assert.deepEqual(calls, ['table'])
}
for (const reply of [null, {}, { directBrowser: 'true' }, '{bad']) {
  const { entry, calls } = fixture(reply)
  await entry.show()
  await entry.show()
  assert.deepEqual(calls, ['table'], 'unreadable preferences preserve the default periodic table')
}
for (const failure of ['missing', 'throw', 'reject']) {
  const { entry, calls, native } = fixture(null)
  if (failure === 'missing') delete native.getStartupPreference
  if (failure === 'throw') native.getStartupPreference = () => { throw new Error('this object call is disabled') }
  if (failure === 'reject') native.getStartupPreference = async () => { throw new Error('startup_preference_unavailable') }
  await entry.show(); entry.hide(); await entry.show()
  assert.deepEqual(calls, ['table'], 'native startup errors must not skip the table, launch, or start uploads')
}
{
  const { entry, calls, native } = fixture({ directBrowser: true })
  native.launchDiagnostics = () => { throw new Error('diagnostics unavailable') }
  await entry.show()
  assert.equal(calls[0][0], 'frame', 'diagnostics failure does not break browsing')
}
class Clock {
  constructor() { this.tasks = new Map(); this.sequence = 0; this.now = 0 }
  setTimeout = (callback, delay) => { const id = ++this.sequence; this.tasks.set(id, { callback, at: this.now + delay }); return id }
  clearTimeout = id => this.tasks.delete(id)
  advance(delay) {
    this.now += delay
    for (const [id, task] of [...this.tasks]) if (task.at <= this.now) { this.tasks.delete(id); task.callback() }
  }
}
const flush = async () => { for (let i = 0; i < 12; i += 1) await Promise.resolve() }
function entryPage(native, props = {}) {
  const clock = new Clock(), roots = [], routes = []
  const lifecycle = { phase: 'created', tableMounts: 0 }
  class TimedEntry extends BrowserEntry {
    constructor(options) { super({ ...options, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout }) }
  }
  const context = vm.createContext({ BrowserEntry: TimedEntry, browserPlayer: native, appConfig: { props },
    PeriodicTable: 'table-widgets', $falcon: { navTo: (...args) => routes.push(args) } })
  vm.runInContext(read('src/pages/index/entry.vue').match(/<script>([\s\S]*?)<\/script>/)[1]
    .replace(/^import .*$/gm, '').replace('export default', 'this.EntryComponent ='), context)
  context.BasePage = class {
    onLoad(options) { lifecycle.phase = 'loading'; this.options = options }
    setRootComponent(component) {
      assert.equal(lifecycle.phase, 'loading', 'Falcon root must be installed synchronously during onLoad')
      roots.push(component)
      const root = { ...component.data(), ...component.methods, $page: this }
      let show = false
      Object.defineProperty(root, 'showTable', { get: () => show, set: value => {
        if (value && !show) lifecycle.tableMounts += 1
        show = value
      } })
      this.$root = root
    }
    onShow() {
      lifecycle.phase = 'shown'
      if (!this.mounted) { this.mounted = true; context.EntryComponent.mounted.call(this.$root) }
      this.$root.onShow()
    }
    onHide() { lifecycle.phase = 'hidden'; this.$root.onHide() }
    onUnload() { this.$root.onUnload(); context.EntryComponent.beforeDestroy.call(this.$root) }
  }
  vm.runInContext(read('src/pages/index/index.js').replace(/^import .*$/gm, '')
    .replace('export default PageIndex', 'this.PageIndex = PageIndex'), context)
  const page = new context.PageIndex()
  page.onLoad({})
  assert.equal(roots.length, 1, 'even a pending preference has a real native root')
  return { page, roots, routes, lifecycle, clock }
}
for (const directBrowser of [false, true]) {
  const test = entryPage({ getStartupPreference: async () => ({ directBrowser }) })
  test.page.onShow(); test.page.onShow(); await flush()
  assert.equal(test.roots.length, 1, 'async routing must never replace the Falcon root')
  assert.equal(test.lifecycle.tableMounts, directBrowser ? 0 : 1)
  assert.equal(test.routes.length, directBrowser ? 1 : 0)
  if (directBrowser) assert.equal(test.routes[0][0], 'frame')
  assert.equal(test.clock.tasks.size, 0)
  test.page.onHide(); test.page.onUnload()
}
{
  let resolve
  const native = { getStartupPreference: () => new Promise(done => { resolve = done }) }
  const test = entryPage(native)
  test.page.onShow(); await flush()
  assert.equal(test.lifecycle.tableMounts, 0)
  test.clock.advance(999); await flush(); assert.equal(test.lifecycle.tableMounts, 0)
  test.clock.advance(1); await flush(); assert.equal(test.lifecycle.tableMounts, 1)
  resolve({ directBrowser: true }); await flush()
  assert.equal(test.routes.length, 0, 'a late preference cannot steal a visible table')
  assert.equal(test.clock.tasks.size, 0)
  test.page.onHide(); test.page.onUnload()
}
{
  let resolve
  const native = { getStartupPreference: () => new Promise(done => { resolve = done }) }
  const test = entryPage(native)
  test.page.onShow(); await flush(); test.page.onHide()
  assert.equal(test.clock.tasks.size, 0, 'Home cancels the pending timeout')
  resolve({ directBrowser: true }); test.clock.advance(2000); await flush()
  assert.equal(test.routes.length, 0); assert.equal(test.lifecycle.tableMounts, 0)
  native.getStartupPreference = async () => ({ directBrowser: false })
  test.page.onShow(); await flush(); assert.equal(test.lifecycle.tableMounts, 1)
  test.page.onHide()
  native.getStartupPreference = async () => ({ directBrowser: true })
  test.page.onShow(); await flush()
  assert.equal(test.routes.length, 1, 'cached entry reads the new preference on each application entry')
  assert.equal(test.lifecycle.tableMounts, 1, 'direct re-entry does not mount another table')
  test.page.onUnload()
}
for (const native of [{}, { getStartupPreference: async () => { throw Error('unavailable') } }]) {
  const test = entryPage(native); test.page.onShow(); await flush()
  assert.equal(test.lifecycle.tableMounts, 1); assert.equal(test.routes.length, 0)
  assert.equal(test.clock.tasks.size, 0); test.page.onUnload()
}
{
  const native = { getStartupPreference: async () => ({ directBrowser: true }) }
  const t = entryPage(native)
  t.page.options = { termsReturn: 'table' }
  t.page.onShow(); await flush()
  assert.equal(t.routes.length, 0)
  assert.equal(t.lifecycle.tableMounts, 1)
  assert.equal(t.page.$root.skipRecovery, true)
  t.page.onHide(); t.page.onShow(); await flush()
  assert.equal(t.routes.length, 1, 'refusal does not change the saved preference')
}
function component(file, context) {
  const script = read('src/pages/frame/' + file + '.vue').match(/<script>([\s\S]*?)<\/script>/)[1]
    .replace(/^import .*$/gm, '').replace('export default', 'this.definition =')
  vm.runInNewContext(script, context)
  const definition = context.definition
  return Object.assign(definition.data(), definition.methods, { $nextTick: fn => Promise.resolve().then(fn) })
}

for (const options of [{}, { directLaunch: true }, { resumeSession: true }, { recoverUpdate: true }]) {
  const previous = '1.0:true:true'
  let record = previous
  let navigationFails = false
  let writable = false
  const events = []
  function open(maliOnly = true, noSandbox = true) {
    const context = {
      BrowserTerms: {}, createKeyboardBridgeState: () => ({}), createBrowserLifecycleState: () => ({}),
      appConfig: { props: { development_no_sandbox: noSandbox, browser_distribution_target: maliOnly ? 'mali-only' : 'generic' } },
      $falcon: { navTo(name, args) {
        if (navigationFails) throw Error('route unavailable')
        events.push([name, args.termsReturn])
      } },
      browserPlayer: { launchDiagnostics(req) {
        if (req.operation !== 'browserTermsV1') { events.push(req.operation); return { owner: 'fixture' } }
        const key = ['1.1', req.maliOnly, req.noSandbox].join(':')
        if (writable && req.confirmed) record = key
        return record === key
      } },
    }
    const frame = component('frame', context)
    frame.$page = { options: { ...options, launchIntent: 'launch-123-1' } }
    frame.initializeFrame = () => events.push('initialize')
    context.definition.mounted.call(frame)
    frame.onShow()
    return frame
  }
  const first = open()
  await flush()
  assert.equal(first.termsPending, true)
  assert.deepEqual(events, [], 'old notice does not start a browser or diagnostics')
  const epoch = first.termsEpoch
  navigationFails = true
  first.decideTerms(false, epoch)
  navigationFails = false
  assert.equal(first.termsReturning, false)
  first.decideTerms(true, epoch)
  assert.equal(first.termsPending, true)
  first.decideTerms(false, first.termsEpoch)
  first.decideTerms(true, first.termsEpoch)
  assert.deepEqual(events.splice(0), [['index', 'table']])
  const stale = open()
  stale.$page.options.launchIntent = 'launch-123-2'
  const staleEpoch = stale.termsEpoch
  stale.decideTerms(true, staleEpoch)
  stale.decideTerms(true, staleEpoch)
  await flush()
  assert.equal(stale.termsPending, true)
  assert.deepEqual(events, [])
  const interrupted = open()
  interrupted.decideTerms(true, interrupted.termsEpoch)
  interrupted.onHide()
  await flush()
  assert.deepEqual(events, [], 'Home before the hole is ready cancels entry')
  const transient = open()
  transient.decideTerms(true, transient.termsEpoch); transient.decideTerms(true, transient.termsEpoch)
  await flush()
  assert.deepEqual(events.splice(0), ['open','start','initialize'])
  writable = true
  const next = open()
  assert.equal(next.termsPending, true, 'failed write is only valid for that session')
  next.onHide(); next.decideTerms(true, next.termsEpoch)
  assert.equal(record, previous)
  next.onShow(); next.decideTerms(true, next.termsEpoch); await flush()
  assert.equal(record, '1.1:true:true')
  assert.deepEqual(events.splice(0), ['open','start','initialize'])
  open(); await flush()
  assert.deepEqual(events.splice(0), ['open','start','initialize'])
  assert.equal(open(false).termsPending, true, 'changed risk scope requires a new decision')
  assert.equal(open(true, false).termsPending, true, 'sandbox change requires a new decision')
}
{
  const copy = read('src/pages/frame/terms.vue').split('</template>')[0]
  assert.match(copy, /条款版本 1\.1 · 重点摘要[\s\S]*完整条款/)
  for (const phrase of ['不同意仍可使用离线元素周期表', '网页进程缺少这层隔离', '使用 CPU 渲染也不例外',
    '自动上传诊断默认关闭，需另行同意', '最近最多 2 MiB', '停止记录或清空日志', '手动反馈每次发送前单独确认',
    '公告、自动检查更新、更新服务器异常报告和网络登录检测默认开启', '各有独立开关', '总开关暂停自动联网',
    '来源 IP', '启动页诊断上传不跟随浏览器代理', '设置了手动代理时，检测默认关闭', '跟随代理或绕过代理直连',
    '若记录未能保存，仅本次有效']) assert.ok(copy.includes(phrase), phrase)
  function terms(height, viewHeight, screen) {
    const decisions = []
    const ctx = { setTimeout, clearTimeout, browserPlayer: { getSystemDisplayConfig: () => screen } }
    const t = component('terms', ctx)
    t.decisionEpoch = 7
    t.$emit = (name, value, epoch) => {
      assert.equal(name, 'decision')
      assert.equal(epoch, t.decisionEpoch)
      decisions.push(value)
    }
    t.$refs = { viewport: { height: viewHeight }, body: { height } }
    t.$page = { $dom: { getComponentRect: ref => ({ size: ref }) } }
    ctx.definition.mounted.call(t)
    return { t, decisions }
  }
  const wait = () => new Promise(resolve => setTimeout(resolve, 80))
  const short = terms(500, 1078, JSON.stringify({ width: 568, height: 1210 }))
  const long = terms(910, 210, { width: 936, height: 280 }), unknown = terms(0, 210)
  assert.equal(short.t.reserveHomeBar, true)
  assert.equal(long.t.reserveHomeBar, false)
  assert.equal(unknown.t.reserveHomeBar, false)
  for (const [width, height, expected] of [[600, 1280, true], [960, 266, false], [800, 254, false], [280, 936, false]]) {
    const sample = terms(500, height, { width, height })
    assert.equal(sample.t.reserveHomeBar, expected)
    sample.t.finish()
  }
  const overlap = terms(1090, 1078, { width: 568, height: 1210 })
  await wait()
  assert.equal(overlap.t.reached, false, 'text behind the reserved area still requires scrolling')
  overlap.t.finish()
  assert.equal(short.t.reached, true)
  assert.equal(unknown.t.reached, false)
  unknown.t.decline()
  assert.deepEqual(unknown.decisions, [false])
  long.t.onScroll({ contentOffset: { y: -600 } })
  long.t.atEnd()
  await wait()
  long.t.agree()
  assert.deepEqual(long.decisions, [])
  long.t.onScroll({ detail: { contentOffset: { y: -700 } } })
  await wait()
  assert.equal(long.t.reached, true)
  assert.deepEqual(long.decisions, [], 'reaching the end is not consent')
  long.t.agree(); long.t.agree()
  assert.deepEqual(long.decisions, [true])
}
const manual = browserLaunchOptions({}, { browserMode: 'rotate270', resumeSession: true }, 'existing')
assert.equal(manual.browserMode, 'rotate270')
assert.equal(manual.directLaunch, false)
assert.equal(manual.resumeSession, true)
assert.equal(manual.observeLaunch, 'existing')
console.log('Browser entry: defaults, mounted-before-route guard, last orientation, duplicate events, Home, failures and shared manual launch passed')

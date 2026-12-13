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
  assert.equal(routes[0][1].observeLaunch, 'temporary-owner')
  assert.equal(routes[0][1].url, 'https://example.test/')
  assert.ok(!calls.includes('table'))
  assert.deepEqual(calls.slice(0, 2), ['open', 'start'])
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
for (const directBrowser of [false, true]) {
  let stored = false
  const native = {
    getStartupPreference: async () => ({ directBrowser }),
    launchDiagnostics(request) {
      if (request.operation !== 'startupNotice') return ''
      assert.equal(request.maliOnly, true)
      assert.equal(request.noSandbox, true)
      if (request.confirmed) stored = true
      return stored
    },
  }
  const props = { development_no_sandbox: true, browser_distribution_target: 'mali-only' }
  const first = entryPage(native, props)
  first.page.onShow(); await flush()
  assert.equal(first.page.$root.noticePending, true)
  assert.equal(first.routes.length + first.lifecycle.tableMounts, 0)
  first.page.onHide(); first.page.$root.acknowledgeNotice()
  assert.equal(stored, false)
  first.page.onShow()
  first.page.$root.acknowledgeNotice(); first.page.$root.acknowledgeNotice()
  await flush()
  assert.equal(stored, true)
  assert.equal(first.routes.length, Number(directBrowser))
  assert.equal(first.lifecycle.tableMounts, Number(!directBrowser))
  const next = entryPage(native, props)
  next.page.onShow(); await flush()
  assert.equal(next.page.$root.noticePending, false)
  assert.equal(next.routes.length + next.lifecycle.tableMounts, 1)
}
{
  const native = {
    getStartupPreference: async () => ({ directBrowser: false }),
    launchDiagnostics() { throw Error('storage unavailable') },
  }
  const cpu = entryPage(native, { development_no_sandbox: true, browser_distribution_target: 'generic' })
  cpu.page.onShow()
  assert.equal(cpu.page.$root.noticePending, true)
  assert.equal(cpu.page.$root.maliOnly, false)
  cpu.page.$root.acknowledgeNotice(); await flush()
  assert.equal(cpu.lifecycle.tableMounts, 1)
  cpu.page.onHide(); cpu.page.onShow()
  assert.equal(cpu.page.$root.noticePending, true)
}
const manual = browserLaunchOptions({}, { browserMode: 'rotate270', resumeSession: true }, 'existing')
assert.equal(manual.browserMode, 'rotate270')
assert.equal(manual.directLaunch, false)
assert.equal(manual.resumeSession, true)
assert.equal(manual.observeLaunch, 'existing')
console.log('Browser entry: defaults, mounted-before-route guard, last orientation, duplicate events, Home, failures and shared manual launch passed')

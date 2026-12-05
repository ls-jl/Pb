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
{
  const events = []
  const context = vm.createContext({ BrowserEntry, browserPlayer: { getStartupPreference: async () => ({ directBrowser: true }) },
    BasePage: class { onLoad() {} onShow() {} onHide() {} onUnload() {} setRootComponent(value) { events.push(value) } },
    IndexComponent: 'table-widgets', $falcon: { navTo: (...args) => events.push(args) } })
  vm.runInContext(read('src/pages/index/index.js').replace(/^import .*$/gm, '')
    .replace('export default PageIndex', 'this.PageIndex = PageIndex'), context)
  const page = new context.PageIndex()
  page.onLoad({}); page.onShow()
  await Promise.resolve(); await Promise.resolve()
  assert.equal(events.length, 1)
  assert.equal(events[0][0], 'frame')
  assert.ok(!events.includes('table-widgets'), 'actual Page never mounts periodic widgets for direct launch')
}
const manual = browserLaunchOptions({}, { browserMode: 'rotate270', resumeSession: true }, 'existing')
assert.equal(manual.browserMode, 'rotate270')
assert.equal(manual.directLaunch, false)
assert.equal(manual.resumeSession, true)
assert.equal(manual.observeLaunch, 'existing')
console.log('Browser entry: defaults, mounted-before-route guard, last orientation, duplicate events, Home, failures and shared manual launch passed')

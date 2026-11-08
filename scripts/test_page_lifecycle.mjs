import fs from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'

const calls = []
class Page {
  constructor(marker) { this.marker = marker }
  onLoad() {}
  onNewOptions() {}
  onShow() { calls.push('baseShow') }
  onHide() { calls.push('baseHide') }
  onUnload() { calls.push('baseUnload') }
}
const context = vm.createContext({ $falcon: { Page } })
vm.runInContext(fs.readFileSync('src/base-page.js', 'utf8').replace(/^import .*$/gm, '').replace('export class BasePage', 'class BasePage') + '\nthis.BasePage = BasePage', context)
const page = new context.BasePage('inherited argument')
assert.equal(page.marker, 'inherited argument')
for (const method of ['onShow', 'onHide', 'onUnload']) page[method]()
assert.deepEqual(calls, ['baseShow', 'baseHide', 'baseUnload'])
page.$root = {
  onShow() { calls.push('rootShow') },
  onHide() { calls.push('rootHide') },
  onUnload() { calls.push('rootUnload') },
  onNewOptions(options) { calls.push(options.value) },
}
for (const method of ['onShow', 'onHide', 'onUnload']) page[method]()
page.onNewOptions({ value: 'updated' })
assert.deepEqual(calls.slice(3), ['baseShow', 'rootShow', 'baseHide', 'rootHide', 'baseUnload', 'rootUnload', 'updated'])
console.log('Page lifecycle passed: early hooks, inherited construction and mounted forwarding')

{
  const hooks = []
  context.$falcon.App = class {
    onLaunch(options) { hooks.push(options) }
    onDestroy() { hooks.push('destroy') }
  }
  context.$falcon.useDefaultBasePageClass = value => hooks.push(value)
  context.requestAnimationFrame = () => {}
  context.cancelAnimationFrame = () => {}
  vm.runInContext(fs.readFileSync('src/app.js', 'utf8')
    .replace(/^import .*$/gm, '').replace('export default App', 'this.Application = App'), context)
  const app = new context.Application()
  const options = { source: 'launch' }
  app.onLaunch(options)
  app.onDestroy()
  assert.deepEqual(hooks, [options, context.BasePage, 'destroy'])
  assert.equal(Object.hasOwn(context.Application.prototype, 'onDestroy'), false,
    'no-op destroy override is unnecessary; inherited framework cleanup still runs')
}

const displaySource = fs.readFileSync('src/utils/display-resolver.js', 'utf8')
const display = await import(`data:text/javascript;base64,${Buffer.from(displaySource).toString('base64')}`)
const navigationSource = fs.readFileSync('src/utils/navigation.js', 'utf8')
const navigation = await import(`data:text/javascript;base64,${Buffer.from(navigationSource).toString('base64')}`)
Object.assign(context, {
  normalizeBrowserLaunchMode: display.normalizeBrowserLaunchMode,
  DEFAULT_BROWSER_URL: navigation.DEFAULT_BROWSER_URL,
  normalizeLaunchUrl: navigation.normalizeLaunchUrl,
  console,
})
const navigations = []
context.appConfig = { props: {} }
context.$falcon.navTo = (...args) => navigations.push(args)
const launcherScript = fs.readFileSync('src/pages/index/index.vue', 'utf8')
  .match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '')
  .replace('export default', 'this.Launcher =')
vm.runInContext(launcherScript, context)
const launcherPage = new context.BasePage()
const root = Object.assign(context.Launcher.data(), { $page: launcherPage })
for (const [name, method] of Object.entries(context.Launcher.methods)) root[name] = method.bind(root)
launcherPage.$root = root
context.Launcher.mounted.call(root)
assert.equal(root.messageText, '准备启动 Chromium')
root.launchBrowser()
assert.equal(root.busy, true)
assert.equal(navigations.length, 1)
assert.equal(navigations[0][1].engine, 'chromium', 'ordinary navigation must carry a concrete engine, never undefined')
assert.equal(String(navigations[0][1].engine), 'chromium', 'native navigation string conversion must preserve the default engine')
launcherPage.onNewOptions({ browserStatus: '浏览器已关闭', browserMode: 'last' })
assert.equal(root.busy, false, 'cached launcher must reset via actual page onNewOptions forwarding')
assert.equal(root.statusText, 'Ready')
assert.equal(root.messageText, '准备启动 Chromium')
assert.equal(root.detailText, '浏览器已关闭')
root.launchBrowser()
launcherPage.onShow()
assert.equal(root.messageText, '准备启动 Chromium')
assert.equal(root.busy, false, 'cached launcher must reset via actual page onShow forwarding')
assert.equal(root.statusText, 'Ready')
assert.equal(navigations.length, 2, 'return hooks must not restart the browser')
launcherPage.options = { engine: 'wpe' }
root.launchBrowser()
assert.equal(navigations.at(-1)[1].engine, 'wpe', 'launcher cannot silently replace an explicit rejected engine')
console.log('Launcher lifecycle passed: cached return, shutdown status and no automatic restart')

const frameScript = fs.readFileSync('src/pages/frame/frame.vue', 'utf8')
  .match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '')
  .replace('export default', 'this.Frame =')
context.browserDataPath = () => '/data/browser/chromium'
vm.runInContext(frameScript, context)
const frame = { $page: { options: { browserMode: 'native' } } }
assert.equal(context.Frame.methods.pageOptions.call(frame).engine, 'chromium', 'missing engine defaults to Chromium')
assert.equal(context.Frame.methods.pageOptions.call(frame).workdir, '/data/browser/chromium')
assert.equal(root.titleText, 'Chromium')
assert.equal(JSON.parse(fs.readFileSync('package.json', 'utf8')).appName, root.titleText)
assert.equal(navigations[0][1].url, 'about:blank')
const nativeOptions = Object.fromEntries(Object.entries(navigations[0][1]).map(([key, value]) => [key, String(value)]))
assert.equal(context.Frame.methods.pageOptions.call({ $page: { options: nativeOptions } }).engine, 'chromium', 'launcher-to-frame route survives native string conversion')
context.appConfig.props = { browser_engine: 'chromium', browser_diagnostic_timeout_seconds: 0 }
assert.equal(context.Frame.methods.pageOptions.call(frame).diagnosticTimeoutSeconds, 0, 'frame forwards explicit untimed policy')
context.appConfig.props.browser_diagnostic_timeout_seconds = 15
assert.equal(context.Frame.methods.pageOptions.call(frame).diagnosticTimeoutSeconds, 15)
delete context.appConfig.props.browser_diagnostic_timeout_seconds
assert.equal(context.Frame.methods.pageOptions.call(frame).diagnosticTimeoutSeconds, undefined, 'missing policy is resolved natively, not by a JS default')
console.log('Frame session policy passed: ordinary, explicit zero and bounded diagnostic options')

const keyboardActions=[]
const editorFrame={ensureControllers(){keyboardActions.push('ensure')},keyboardBridge:{
  confirmTextarea(){keyboardActions.push('done')},cancelTextarea(){keyboardActions.push('dismiss')},
}}
context.Frame.methods.onKeyboardConfirm.call(editorFrame)
context.Frame.methods.onKeyboardCancel.call(editorFrame)
assert.deepEqual(keyboardActions,['ensure','done','ensure','dismiss'])
context.createKeyboardBridgeState=()=>({})
context.createBrowserLifecycleState=()=>({})
assert.equal(context.Frame.data().keyboardEditorEnabled,true)
context.appConfig.props.browser_engine='wpe'
assert.equal(context.Frame.methods.pageOptions.call(frame).engine,'wpe','explicit unsupported engine reaches launch rejection')
context.appConfig.props.browser_engine='chromium'
frame.$page.options.engine='wpe'
assert.equal(context.Frame.methods.pageOptions.call(frame).engine,'wpe','page engine is not silently overridden by app config')
assert.equal(context.Frame.data().keyboardEditorEnabled,true,'keyboard capability does not switch engines')
console.log('Frame owned keyboard actions: actual controller forwarding and Chromium-only capability passed')

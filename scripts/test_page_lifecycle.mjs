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
import fs from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'

const calls = []
const appMetadata = JSON.parse(fs.readFileSync('package.json', 'utf8'))
class Page {
  constructor(marker) { this.marker = marker }
  onLoad() {}
  onNewOptions() {}
  onShow() { calls.push('baseShow') }
  onHide() { calls.push('baseHide') }
  onUnload() { calls.push('baseUnload') }
}
const context = vm.createContext({ $falcon: { Page }, appMetadata })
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
// Keep the resolver's MiniApp globals in the same VM as the actual frame.
// A closure keeps its module constants separate from the launcher's constants.
const display = vm.runInContext(`(function () {
'use strict'
${displaySource.replace(/^export /gm, '')}
return { normalizeBrowserLaunchMode, browserSessionDataPath, browserOptions }
})()`, context)
const navigationSource = fs.readFileSync('src/utils/navigation.js', 'utf8')
const navigation = await import(`data:text/javascript;base64,${Buffer.from(navigationSource).toString('base64')}`)
const entrySource = fs.readFileSync('src/utils/browser-entry.js', 'utf8')
const entry = await import(`data:text/javascript;base64,${Buffer.from(entrySource).toString('base64')}`)
Object.assign(context, {
  browserLaunchOptions: entry.browserLaunchOptions,
  browserPlayer: {},
  normalizeBrowserLaunchMode: display.normalizeBrowserLaunchMode,
  browserSessionDataPath: display.browserSessionDataPath,
  DEFAULT_BROWSER_URL: navigation.DEFAULT_BROWSER_URL,
  normalizeLaunchUrl: navigation.normalizeLaunchUrl,
  console,
})
const navigations = []
context.appConfig = { props: {} }
context.$falcon.navTo = (...args) => navigations.push(args)
const launcherSource = fs.readFileSync('src/pages/browser/browser.vue', 'utf8')
const manualPanel = launcherSource.match(/<div v-if="uploadConfirm"[^>]*>([\s\S]*?)<\/div>/)[1]
for (const warning of ['仅授权本次，不开启自动上传', '可能绕过浏览器代理直连', '服务器可见来源 IP', '已发送内容无法撤回']) {
  assert.ok(manualPanel.includes(warning), warning)
}
assert.match(manualPanel, /@click="confirmLogUpload\(\)"/)
assert.match(manualPanel, /@click="uploadConfirm = false"/)
const launcherScript = launcherSource
  .match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '')
  .replace('export default', 'this.Launcher =')
vm.runInContext(launcherScript, context)
const launcherPage = new context.BasePage()
const root = Object.assign(context.Launcher.data(), { $page: launcherPage })
for (const [name, method] of Object.entries(context.Launcher.methods)) root[name] = method.bind(root)
launcherPage.$root = root
context.Launcher.mounted.call(root)
assert.equal(root.messageText, `准备启动 ${appMetadata.projectName}`)
root.launchBrowser()
assert.equal(root.busy, true)
assert.equal(navigations.length, 1)
assert.equal(navigations[0][1].engine, 'chromium', 'ordinary navigation must carry a concrete engine, never undefined')
assert.equal(String(navigations[0][1].engine), 'chromium', 'native navigation string conversion must preserve the default engine')
launcherPage.onNewOptions({ browserStatus: '浏览器已关闭', browserMode: 'last' })
assert.equal(root.busy, false, 'cached launcher must reset via actual page onNewOptions forwarding')
assert.equal(root.statusText, 'Ready')
assert.equal(root.messageText, `准备启动 ${appMetadata.projectName}`)
assert.equal(root.detailText, '浏览器已关闭')
root.launchBrowser()
launcherPage.onShow()
assert.equal(root.messageText, `准备启动 ${appMetadata.projectName}`)
assert.equal(root.busy, false, 'cached launcher must reset via actual page onShow forwarding')
assert.equal(root.statusText, 'Ready')
assert.equal(navigations.length, 2, 'return hooks must not restart the browser')
launcherPage.options = { engine: 'wpe' }
root.launchBrowser()
assert.equal(navigations.at(-1)[1].engine, 'wpe', 'launcher cannot silently replace an explicit rejected engine')
console.log('Launcher lifecycle passed: cached return, shutdown status and no automatic restart')

{
  let reply = { consent: 'on', startupPolicy: 'beta-auto', uploadConfigured: true, owner: 'beta', status: '' }
  const operations = []
  context.browserPlayer = { launchDiagnostics: ({operation}) => {
    operations.push(operation)
    return JSON.stringify(reply)
  } }
  const page = Object.assign(context.Launcher.data(), context.Launcher.methods)
  context.Launcher.mounted.call(page)
  assert.deepEqual(operations, ['open'])
  assert.equal(Object.hasOwn(page, 'diagAuto'), false, 'legacy automatic-grant state is removed')
  assert.equal(page.diagInfo, false, 'native reports an explicit existing decision')
  reply = {...reply, consent: 'off'}
  page.chooseDiagnostics(false)
  page.onShow()
  assert.deepEqual(operations, ['open', 'disable', 'open'])
  assert.equal(page.diagInfo, false, 'reopening after opt-out must not prompt')
  reply = { consent: 'unset', startupPolicy: 'consent-v2', uploadConfigured: true, owner: 'host',
    status: '', logBytes: 0, logEnabled: false }
  const ordinary = Object.assign(context.Launcher.data(), context.Launcher.methods)
  context.Launcher.mounted.call(ordinary)
  assert.equal(ordinary.diagConsent, 'unset')
  assert.equal(ordinary.diagInfo, true, 'regular build still asks')
  assert.equal(ordinary.logEmpty, true)
  assert.equal(ordinary.logSizeText, '0 KiB')
  ordinary.requestLogUpload()
  ordinary.confirmLogUpload()
  assert.equal(ordinary.uploadConfirm, false)
  assert.equal(ordinary.manualMessage, '暂无可上传日志')
  assert.deepEqual(operations, ['open', 'disable', 'open', 'open'], 'no upload or consent change for empty logs')
  reply = {...reply, logBytes: 1024, uploadConfigured: false}
  ordinary.onShow()
  assert.equal(ordinary.logEmpty, false)
  assert.equal(ordinary.logEnabled, false, 'stopping logging does not clear previous entries')
  assert.equal(ordinary.logSizeText, '1 KiB')
  ordinary.requestLogUpload()
  assert.equal(ordinary.uploadConfirm, false)
  assert.match(ordinary.manualMessage, /未配置上传凭据/)
  reply = {...reply, uploadConfigured: true, consent: 'off'}
  ordinary.chooseDiagnostics(false)
  assert.equal(ordinary.diagConsent, 'off')
  const payloads = []
  const timers = new Map()
  context.setInterval = callback => { timers.set(1, callback); return 1 }
  context.clearInterval = id => timers.delete(id)
  context.browserPlayer.launchDiagnostics = value => {
    payloads.push(value)
    return JSON.stringify(reply)
  }
  ordinary.requestLogUpload()
  assert.equal(ordinary.uploadConfirm, true)
  ordinary.uploadConfirm = false
  ordinary.confirmLogUpload()
  assert.equal(payloads.length, 0, 'cancelled confirmation must not submit')
  ordinary.requestLogUpload()
  assert.equal(payloads.length, 0, 'opening confirmation must not submit')
  reply = {...reply, consent: 'off', manualStatus: 'abcdef01:uploading:1024:0', logBytes: 1024}
  ordinary.confirmLogUpload()
  ordinary.requestLogUpload()
  ordinary.confirmLogUpload()
  assert.equal(payloads.length, 1, 'busy upload cannot be submitted twice')
  assert.equal(ordinary.uploadConfirm, false)
  assert.equal(payloads[0].owner, 'host')
  assert.equal(payloads[0].operation, 'manualUpload')
  assert.equal(payloads[0].confirmed, true)
  assert.equal(ordinary.diagConsent, 'off', 'manual upload cannot enable automatic reporting')
  assert.equal(ordinary.manualBusy, true)
  assert.equal(timers.size, 1)
  ordinary.onHide()
  assert.equal(timers.size, 0)
  assert.equal(payloads.at(-1).operation, 'end')
  assert.deepEqual(payloads.map(request => request.operation), ['manualUpload', 'end'])
  console.log('Launcher manual feedback passed: proxy warning, empty logs, one-shot consent and polling lifecycle')
  context.browserPlayer.launchDiagnostics = () => ''
  ordinary.chooseDiagnostics(true)
  assert.equal(ordinary.diagInfo, true, 'missing native acknowledgement cannot dismiss consent as saved')
  assert.equal(ordinary.consentStorageError, true)
  delete context.browserPlayer
}

context.BrowserTerms = {}
const frameScript = fs.readFileSync('src/pages/frame/frame.vue', 'utf8')
  .match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '')
  .replace('export default', 'this.Frame =')
vm.runInContext(frameScript, context)
function frameFor(options) {
  const value = { $page: { options } }
  for (const name of ['pageOptions', 'browserWorkdir']) value[name] = context.Frame.methods[name].bind(value)
  return value
}
function assertFrameWorkdir(value, expected, message = 'page options use the real session data resolver') {
  assert.equal(value.pageOptions().workdir, expected, message)
  assert.equal(value.browserWorkdir(), expected, 'keyboard and lifecycle controllers share the frame workdir')
}
const frame = frameFor({ browserMode: 'native' })
assertFrameWorkdir(frame, '')
context.$falcon.$dataDir = '/private/falcon-fixture/data'
assertFrameWorkdir(frame, '/private/falcon-fixture/data/browser/chromium')
context.$dataDir = '/private/page-fixture/data'
const ordinaryWorkdir = '/private/page-fixture/data/browser/chromium'
assert.equal(context.Frame.methods.pageOptions.call(frame).engine, 'chromium', 'missing engine defaults to Chromium')
assertFrameWorkdir(frame, ordinaryWorkdir)
assertFrameWorkdir(frameFor(), ordinaryWorkdir)
assert.equal(context.Frame.methods.pageOptions.call({}).engine, 'chromium', 'early frame options tolerate a missing Page')
assert.equal(context.Frame.methods.pageOptions.call({}).workdir, ordinaryWorkdir)
assertFrameWorkdir(frameFor({ workdir: '/private/explicit-session' }), '/private/explicit-session')
const diagnosticTag = 'lab-page-lifecycle-20261108'
const diagnosticWorkdir = `${ordinaryWorkdir}-${diagnosticTag}`
context.appConfig.props = { browser_diagnostics: true }
assertFrameWorkdir(frame, ordinaryWorkdir, 'diagnostics alone must not move existing user data')
context.appConfig.props.browser_diagnostic_data_tag = diagnosticTag
assertFrameWorkdir(frame, diagnosticWorkdir)
assert.notEqual(diagnosticWorkdir, ordinaryWorkdir, 'tagged diagnostics must use a separate data directory')
assertFrameWorkdir(frameFor({ workdir: '/private/explicit-diagnostic-session' }), '/private/explicit-diagnostic-session')
assertFrameWorkdir(frameFor({ workdir: '' }), diagnosticWorkdir)
for (const tag of ['../chromium', '/tmp/lab', 'lab-', 'lab-A', 'lab-a/b', 'lab-a b',
  `lab-${'a'.repeat(49)}`, true, null, 1]) {
  context.appConfig.props = { browser_diagnostics: true, browser_diagnostic_data_tag: tag }
  assert.throws(() => frame.pageOptions(), /Invalid diagnostic data tag/)
  assert.throws(() => frame.browserWorkdir(), /Invalid diagnostic data tag/)
}
for (const diagnostics of [undefined, false, 'true', 1]) {
  context.appConfig.props = { browser_diagnostics: diagnostics, browser_diagnostic_data_tag: diagnosticTag }
  assert.throws(() => frame.pageOptions(), /Invalid diagnostic data tag/, 'tagged data requires explicit diagnostic authority')
  assert.throws(() => frame.browserWorkdir(), /Invalid diagnostic data tag/)
}
context.appConfig.props = { browser_diagnostic_data_tag: '' }
assertFrameWorkdir(frame, ordinaryWorkdir)
context.appConfig.props = {}
console.log('Frame data paths passed: real resolver, private default, explicit override and diagnostic tag isolation/rejection')

assert.equal(root.titleText, appMetadata.projectName)
assert.equal(navigations[0][1].url, 'about:blank')
const nativeOptions = Object.fromEntries(Object.entries(navigations[0][1]).map(([key, value]) => [key, String(value)]))
assert.equal(context.Frame.methods.pageOptions.call({ $page: { options: nativeOptions } }).engine, 'chromium', 'launcher-to-frame route survives native string conversion')
const routedFrame = frameFor(nativeOptions)
assertFrameWorkdir(routedFrame, ordinaryWorkdir)
for (const key of ['engine', 'browserMode', 'returnPage', 'launchIntent', 'url']) {
  assert.equal(routedFrame.pageOptions()[key], nativeOptions[key], `frame preserves routed lifecycle option ${key}`)
}
assert.equal(routedFrame.pageOptions().returnPage, 'browser')
assert.equal(routedFrame.pageOptions().browserMode, 'last', 'cached launcher mode reaches the frame unchanged')
assert.match(routedFrame.pageOptions().launchIntent, /^launch-[0-9]{1,16}-[1-9][0-9]{0,9}$/)
context.appConfig.props = { browser_engine: 'chromium', browser_diagnostic_timeout_seconds: 0 }
assert.equal(context.Frame.methods.pageOptions.call(frame).diagnosticTimeoutSeconds, 0, 'frame forwards explicit untimed policy')
context.appConfig.props.browser_diagnostic_timeout_seconds = 15
assert.equal(context.Frame.methods.pageOptions.call(frame).diagnosticTimeoutSeconds, 15)
delete context.appConfig.props.browser_diagnostic_timeout_seconds
assert.equal(context.Frame.methods.pageOptions.call(frame).diagnosticTimeoutSeconds, undefined, 'missing policy is resolved natively, not by a JS default')
console.log('Frame session policy passed: ordinary, explicit zero and bounded diagnostic options')

const prepared = []
const native = {
  prepareRuntime(options) { prepared.push({ ...options }); return '/fixture-package/assets/browser-runtime' },
  getSystemDisplayConfig() {
    return JSON.stringify({ width: 960, height: 266, frameworkRotation: 270, touchRotation: 270,
      screenOffsetX: 0, screenOffsetY: 107, drmMode: '480x960' })
  },
}
const ordinaryLaunch = await display.browserOptions({ $workspace: '/fixture-package' }, native, routedFrame.pageOptions())
assert.equal(ordinaryLaunch.engine, 'chromium')
assert.equal(ordinaryLaunch.workdir, ordinaryWorkdir)
assert.equal(ordinaryLaunch.logPath, `${ordinaryWorkdir}/chromium.log`)
assert.equal(ordinaryLaunch.url, 'about:blank')
assert.equal(ordinaryLaunch.diagnostics, false)
assert.equal(ordinaryLaunch.diagnosticTimeoutSeconds, undefined)
assert.deepEqual(prepared, [{ workspace: '/fixture-package', engine: 'chromium' }])
const explicitLaunch = await display.browserOptions({ $workspace: '/fixture-package' }, native,
  frameFor({ workdir: '/private/explicit-session' }).pageOptions())
assert.equal(explicitLaunch.workdir, '/private/explicit-session')
assert.equal(explicitLaunch.logPath, '/private/explicit-session/chromium.log')

const lifecycleOptions = { engine: 'chromium', browserMode: 'rotate90', resumeSession: true,
  returnPage: 'index', launchIntent: 'launch-123-1', url: 'https://page.example.test/', gpuMode: 'off' }
const originalLifecycleOptions = { ...lifecycleOptions }
context.appConfig.props = { browser_engine: 'chromium', browser_diagnostics: true,
  browser_diagnostic_data_tag: diagnosticTag, browser_diagnostic_timeout_seconds: 0,
  development_no_sandbox: true, browser_diagnostic_capture: true, browser_input_enabled: true,
  browser_webgl_sync_timing: true, browser_webgl_sync_experiment: 'fixture-experiment',
  browser_update_download_trial: 'fixture-trial', browser_update_connections: 8,
  browser_gpu_mode: 'on', browser_gpu_startup_override: 'off', browser_test_url: 'https://config.example.test/' }
const diagnosticFrame = frameFor(lifecycleOptions)
const diagnosticOptions = diagnosticFrame.pageOptions()
assertFrameWorkdir(diagnosticFrame, diagnosticWorkdir)
const expectedPolicies = { developmentNoSandbox: true, diagnosticCapture: true, diagnostics: true,
  inputEnabled: true, webglSyncTiming: true, webglSyncExperiment: 'fixture-experiment',
  updateDownloadTrial: 'fixture-trial', updateConnections: 8, diagnosticTimeoutSeconds: 0,
  gpuStartupOverride: 'off' }
for (const [key, expected] of Object.entries({ ...lifecycleOptions, ...expectedPolicies })) {
  assert.equal(diagnosticOptions[key], expected, `frame forwards lifecycle/diagnostic option ${key}`)
}
const diagnosticLaunch = await display.browserOptions({ $workspace: '/fixture-package' }, native, diagnosticOptions)
for (const [key, expected] of Object.entries({ ...expectedPolicies, engine: 'chromium', resumeSession: true,
  browserMode: 'rotate90', url: lifecycleOptions.url, gpuMode: 'off', workdir: diagnosticWorkdir,
  logPath: `${diagnosticWorkdir}/chromium.log` })) {
  assert.equal(diagnosticLaunch[key], expected, `actual resolver preserves frame launch policy ${key}`)
}
assert.deepEqual(lifecycleOptions, originalLifecycleOptions, 'frame/resolver must not mutate incoming lifecycle options')
assert.equal(frameFor().pageOptions().url, 'https://config.example.test/', 'app URL supplies a missing page URL')
assert.equal(frameFor().pageOptions().gpuMode, 'on', 'app GPU policy supplies a missing page mode')
context.appConfig.props = { browser_diagnostics: false, browser_update_download_trial: 'must-not-forward' }
const untrustedOptions = frameFor({ diagnostics: true, diagnosticCapture: true, developmentNoSandbox: true,
  inputEnabled: true, webglSyncTiming: true }).pageOptions()
for (const key of ['diagnostics', 'diagnosticCapture', 'developmentNoSandbox', 'inputEnabled', 'webglSyncTiming']) {
  assert.equal(untrustedOptions[key], false, `page options cannot grant app-owned policy ${key}`)
}
assert.equal(untrustedOptions.updateDownloadTrial, '', 'ordinary sessions cannot enable diagnostic update trials')
context.appConfig.props = { browser_test_url: 'http://192.168.100.121:19382/update-bridge' }
assert.equal(frameFor({ url: 'about:blank' }).pageOptions().url,
  context.appConfig.props.browser_test_url, 'default launcher URL must not mask an explicit test fixture')
assert.equal(frameFor({ url: 'https://example.com/' }).pageOptions().url,
  'https://example.com/', 'an explicit launch URL retains precedence')
context.appConfig.props = {}
assert.equal(frameFor({ url: 'about:blank' }).pageOptions().url, 'about:blank')

const preparedBeforeRejection = prepared.length
for (const engine of ['wpe', '', null, 'other', 'undefined']) {
  context.appConfig.props = { browser_engine: engine }
  const configured = frameFor().pageOptions()
  assert.equal(configured.engine, engine, 'frame preserves an explicit app engine for rejection')
  assert.equal(frameFor({ engine: undefined }).pageOptions().engine, engine, 'undefined page engine retains explicit app policy')
  await assert.rejects(display.browserOptions({}, native, configured), /不支持的浏览器引擎/)
  assert.equal(frameFor({ engine: 'chromium' }).pageOptions().engine, 'chromium', 'explicit page engine takes precedence over app config')
  context.appConfig.props = { browser_engine: 'chromium' }
  const requested = frameFor({ engine }).pageOptions()
  assert.equal(requested.engine, engine, 'frame preserves an explicit page engine for rejection')
  await assert.rejects(display.browserOptions({}, native, requested), /不支持的浏览器引擎/)
}
assert.equal(prepared.length, preparedBeforeRejection, 'rejected engines cannot prepare or fall back to a runtime')
context.appConfig.props = { browser_engine: 'chromium' }
console.log('Frame launch options passed: actual resolver, concrete engine rejection and lifecycle/diagnostic policy forwarding')
{
  let stops = 0
  const hidden = {
    stopDiagnosticPoll() {}, frameInitialized: true,
    ensureControllers() {}, pageVisible: true, updateInstallBusy: true,
    updateCoordinator: { reopening: false, hide() {} },
    browser: { session: 'a'.repeat(32) }, browserLifecycle: { stop() { stops++ } },
  }
  context.Frame.methods.onHide.call(hidden)
  assert.equal(stops,1,'Home during preparation must stop its still-owned browser session')
  hidden.updateCoordinator.reopening = true
  context.Frame.methods.onHide.call(hidden)
  assert.equal(stops,1,'Expected Page replacement must not stop the new launch')
  hidden.updateCoordinator.reopening = false;hidden.browser.session = ''
  context.Frame.methods.onHide.call(hidden)
  assert.equal(stops,1,'A recovery Page must not stop by workdir without a session')
}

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

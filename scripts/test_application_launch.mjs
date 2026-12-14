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
const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`
const navigation = await import(moduleUrl(read('src/utils/navigation.js')))
const display = await import(moduleUrl(read('src/utils/display-resolver.js')))
const entry = await import(moduleUrl(read('src/utils/browser-entry.js')))
const context = vm.createContext({ ...navigation, ...display, ...entry, console, $falcon: {},
  appMetadata: JSON.parse(read('package.json')) })
const script = read('src/pages/browser/browser.vue').match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace(/^import .*$/gm, '').replace('export default', 'this.Launcher =')
vm.runInContext(script, context)
const page = {}
const launcher = Object.assign(context.Launcher.data(), { $page: page })
for (const [key, value] of Object.entries(context.Launcher.methods)) launcher[key] = value.bind(launcher)
const urls = [
  'https://example.test/?q=a%26admin%3D1',
  'HTTPS://example.test/a%2Fb?q=%2526#x%23y',
  'http://example.test/?q=%E4%B8%AD%E6%96%87&literal=%25',
  'file:///tmp/a%20b.html',
  'https://example.test/?q=%broken',
]
for (const key of ['loadOptions', 'newOptions', 'options', 'launchOptions']) {
  for (const alias of ['url', 'href', 'u']) for (const url of urls) {
    for (const field of ['loadOptions', 'newOptions', 'options']) delete page[field]
    context.$falcon.$app = {}
    if (key === 'launchOptions') context.$falcon.$app.launchOptions = { [alias]: url }
    else page[key] = { [alias]: url }
    assert.equal(launcher.readInitialUrl(), url)
  }
}
console.log('Actual launcher: percent-encoded delimiters/path/UTF-8 preserved in all 12 option routes')

const lifecycleSource = read('src/utils/browser-lifecycle.js')
  .replace("'./display-resolver'", `'${moduleUrl(read('src/utils/display-resolver.js'))}'`)
  .replace("'./browser-foreground'", `'${moduleUrl(read('src/utils/browser-foreground.js'))}'`)
  .replace("'./browser-host-platform'", `'${moduleUrl(read('src/utils/browser-host-platform.js'))}'`)
const { BrowserLifecycle, createBrowserLifecycleState } = await import(moduleUrl(lifecycleSource))
const session = 'a'.repeat(32)
for (const observedReady of [false, true]) {
  for (const receipt of [undefined, '', '{invalid', { reason: 'crash', code: 19, session: 'b'.repeat(32) }]) {
    const component = { browser: createBrowserLifecycleState(), pageVisible: true,
      pageOptions: () => ({ engine: 'chromium', workdir: '/tmp/app-regression' }) }
    let phase = 'starting'
    const player = { getBrowserStatus: () => ({ state: phase, session }),
      consumeBrowserExitStatus: () => receipt }
    if (receipt === undefined) delete player.consumeBrowserExitStatus
    const controller = new BrowserLifecycle(component, player, null)
    let message = ''
    controller.leaveFrame = value => { message = value }
    controller.updateNativeStatus()
    if (observedReady) {
      phase = 'ready'
      controller.updateNativeStatus()
      phase = 'starting' // An internal restart must retain session readiness history.
      controller.updateNativeStatus()
    }
    phase = 'exited'
    controller.watch()
    assert.equal(component.browser.everReady, observedReady)
    assert.equal(component.browser.awaitingReady, false)
    assert.equal(component.browser.running, false)
    assert.equal(message, observedReady ? '浏览器已退出' : '浏览器启动失败（未收到首帧或退出记录）')
  }
}
{
  const component = { browser: createBrowserLifecycleState(), pageOptions: () => ({ engine: 'chromium' }) }
  component.browser.session = session
  const controller = new BrowserLifecycle(component, {
    consumeBrowserExitStatus: () => ({ reason: 'start_failed', code: 2, session, everReady: false }),
  }, null)
  assert.match(controller.consumeExitStatus().message, /启动失败.*2/)
  controller.browserPlayer.consumeBrowserExitStatus = () => ({ reason: 'crash', code: 42, session, everReady: true })
  assert.match(controller.consumeExitStatus().message, /异常退出.*42/)
  assert.equal(component.browser.everReady, true, 'session-bound native readiness survives a missed ready poll')
}
{
  const component = { browser: createBrowserLifecycleState(), pageVisible: true,
    pageOptions: () => ({ engine: 'chromium', workdir: '/tmp/app-regression' }) }
  component.browser.session = session
  component.browser.everReady = true
  const nextSession = 'c'.repeat(32)
  const controller = new BrowserLifecycle(component, {
    startBrowser: () => 123,
    getBrowserStatus: () => ({ state: 'starting', session: nextSession }),
  }, null)
  controller.resolveOptions = async () => ({})
  controller.startWatchdog = () => {}
  controller.start()
  await new Promise(resolve => setTimeout(resolve, 10))
  assert.equal(component.browser.session, nextSession)
  assert.equal(component.browser.everReady, false, 'a fresh process session cannot inherit previous readiness')
  controller.cancelPendingStart()
}
console.log('Actual lifecycle: early exit, missing/malformed/foreign receipts, restart readiness history and failure codes passed')

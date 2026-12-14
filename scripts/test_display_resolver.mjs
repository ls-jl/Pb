// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict'
import fs from 'node:fs'

const source = fs.readFileSync(new URL('../src/utils/display-resolver.js', import.meta.url), 'utf8')
const display = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)

assert.equal(display.dataRootPath(), '', 'missing MiniApp data directory must fail closed')
assert.equal(display.browserDataPath('chromium/chromium.log'), '', 'browser path must not use shared /tmp storage')
globalThis.$dataDir = '/private/app/data'
try {
  assert.equal(display.browserSessionDataPath({}), '/private/app/data/browser/chromium')
  assert.equal(display.browserSessionDataPath({browser_diagnostics: true, browser_diagnostic_data_tag: 'lab-poki-next-20261107'}),
    '/private/app/data/browser/chromium-lab-poki-next-20261107')
  for (const tag of ['../chromium', '/tmp/lab', 'lab-', 'lab-A', true, null]) {
    assert.throws(() => display.browserSessionDataPath({browser_diagnostics: true, browser_diagnostic_data_tag: tag}))
  }
  assert.throws(() => display.browserSessionDataPath({browser_diagnostic_data_tag: 'lab-poki-next-20261107'}))
} finally {
  delete globalThis.$dataDir
}

function player(config, persistedMode = 'native') {
  return {
    getSystemDisplayConfig() {
      return JSON.stringify(config)
    },
    getDrmScreenSize() {
      return config.drmMode || ''
    },
    getDisplayMode() {
      return persistedMode
    },
  }
}

function parseSize(spec) {
  const match = `${spec}`.match(/^(\d+)x(\d+)$/)
  assert.ok(match, `invalid size ${spec}`)
  return { width: Number(match[1]), height: Number(match[2]) }
}

function framebufferSize(panelSpec, rotation) {
  const panel = parseSize(panelSpec)
  return rotation === 90 || rotation === 270
    ? { width: panel.height, height: panel.width }
    : panel
}

function orientation(size) {
  if (size.width === size.height) return 'square'
  return size.width > size.height ? 'landscape' : 'portrait'
}

function assertOpposite(a, b, message) {
  assert.equal((Number(a) + 180) % 360, Number(b), message)
}

async function resolveModes(config) {
  const entries = await Promise.all([
    'native',
    'rotate90',
    'rotate180',
    'rotate270',
  ].map(async (mode) => [mode, await display.resolveDisplayConfig({}, player(config), {
    browserMode: mode,
  })]))
  return Object.fromEntries(entries)
}

async function assertTwoTemplateDevice(name, config, expected) {
  const modes = await resolveModes(config)
  const drm = parseSize(config.drmMode)

  assert.equal(modes.native.panelSize, expected.nativePanel, `${name}: native panel`)
  assert.equal(modes.rotate180.panelSize, expected.nativePanel, `${name}: rotate180 must reuse native panel`)
  assert.equal(modes.native.viewport, modes.rotate180.viewport, `${name}: native/180 viewport`)
  assert.equal(modes.native.layoutTemplate, 'native', `${name}: native layout template`)
  assert.equal(modes.rotate180.layoutTemplate, 'native', `${name}: rotate180 layout template`)
  assert.equal(modes.native.layoutRotation, modes.rotate180.layoutRotation, `${name}: native/180 layout rotation`)

  assert.equal(modes.rotate90.panelSize, expected.rotatedPanel, `${name}: rotate90 panel`)
  assert.equal(modes.rotate270.panelSize, expected.rotatedPanel, `${name}: rotate270 panel`)
  assert.equal(modes.rotate90.viewport, modes.rotate270.viewport, `${name}: 90/270 viewport`)
  assert.equal(modes.rotate90.layoutTemplate, 'rotate270', `${name}: rotate90 layout template`)
  assert.equal(modes.rotate270.layoutTemplate, 'rotate270', `${name}: rotate270 layout template`)
  assert.equal(modes.rotate90.layoutRotation, modes.rotate270.layoutRotation, `${name}: 90/270 layout rotation`)

  assertOpposite(modes.native.rotation, modes.rotate180.rotation, `${name}: native/180 output rotation`)
  assertOpposite(modes.native.touchRotation, modes.rotate180.touchRotation, `${name}: native/180 touch rotation`)
  assertOpposite(modes.rotate90.rotation, modes.rotate270.rotation, `${name}: 90/270 output rotation`)
  assertOpposite(modes.rotate90.touchRotation, modes.rotate270.touchRotation, `${name}: 90/270 touch rotation`)

  for (const [mode, resolved] of Object.entries(modes)) {
    assert.equal(
      orientation(framebufferSize(resolved.panelSize, resolved.rotation)),
      orientation(drm),
      `${name}: ${mode} framebuffer orientation must match DRM envelope`,
    )
    assert.equal(resolved.touchDevice, config.touchDevice, `${name}: ${mode} touch device`)
  }
  return modes
}

const legacyX7 = await assertTwoTemplateDevice('266x960-x7', {
  width: 266,
  height: 960,
  frameworkRotation: 270,
  videoRotation: 270,
  touchRotation: 270,
  touchDevice: '/dev/input/by-path/hyn_ts',
  drmMode: '480x960',
}, {
  nativePanel: '960x266',
  rotatedPanel: '266x960',
})
assert.equal(legacyX7.native.rotation, 270)
assert.equal(legacyX7.rotate90.rotation, 0)
assert.equal(legacyX7.rotate180.rotation, 90)
assert.equal(legacyX7.rotate270.rotation, 180)

const wideX7 = await assertTwoTemplateDevice('936x280-x7', {
  width: 936,
  height: 280,
  frameworkRotation: 270,
  videoRotation: 270,
  touchRotation: 270,
  touchDevice: '/dev/input/by-path/sitronix_ts_spi',
  drmMode: '280x936',
}, {
  nativePanel: '936x280',
  rotatedPanel: '280x936',
})
assert.equal(wideX7.native.rotation, 270)
assert.equal(wideX7.rotate90.rotation, 0)
assert.equal(wideX7.rotate180.rotation, 90)
assert.equal(wideX7.rotate270.rotation, 180)

const portraitX7 = await assertTwoTemplateDevice('568x1210-x7', {
  width: 568,
  height: 1210,
  frameworkRotation: 180,
  videoRotation: 90,
  touchRotation: 180,
  touchDevice: '/dev/input/by-path/touchscreen',
  drmMode: '568x1210',
}, {
  nativePanel: '568x1210',
  rotatedPanel: '1210x568',
})
assert.equal(portraitX7.native.rotation, 180)
assert.equal(portraitX7.rotate90.rotation, 270)
assert.equal(portraitX7.rotate180.rotation, 0)
assert.equal(portraitX7.rotate270.rotation, 90)

assert.equal(display.browserLayoutTemplate('native'), 'native')
assert.equal(display.browserLayoutTemplate('rotate180'), 'native')
assert.equal(display.browserLayoutTemplate('rotate90'), 'rotate270')
assert.equal(display.browserLayoutTemplate('rotate270'), 'rotate270')
assert.equal(display.browserLayoutDelta('rotate90'), 270)
assert.equal(display.browserModeDelta('rotate90'), 90)
assert.equal(display.normalizeBrowserMode('invalid'), 'native')
assert.equal(display.normalizeBrowserLaunchMode('last'), 'last')
assert.equal(display.normalizeBrowserLaunchMode(), 'last')
assert.equal(display.resolvePersistedBrowserMode({
  getDisplayMode() { return 'rotate180' },
}, { browserMode: 'last', workdir: '/tmp/browser' }), 'rotate180')
assert.equal(display.resolvePersistedBrowserMode({
  getDisplayMode() { return 'invalid' },
}, { browserMode: 'last', workdir: '/tmp/browser' }), 'native')

const directStart = await display.browserOptions({ $workspace: '/pkg' }, player({
  width: 936,
  height: 280,
  frameworkRotation: 270,
  touchRotation: 270,
  touchDevice: '/dev/input/by-path/sitronix_ts_spi',
  drmMode: '280x936',
}), {
  browserMode: 'rotate90',
  runtimePath: '/pkg/assets/browser-runtime',
  workdir: '/data/browser',
})
const menuRestart = await display.browserOptions({ $workspace: '/pkg' }, player({
  width: 936,
  height: 280,
  frameworkRotation: 270,
  touchRotation: 270,
  touchDevice: '/dev/input/by-path/sitronix_ts_spi',
  drmMode: '280x936',
}, 'rotate90'), {
  browserMode: 'last',
  runtimePath: '/pkg/assets/browser-runtime',
  workdir: '/data/browser',
})
for (const key of ['browserMode', 'panelSize', 'viewport', 'drmMode', 'layoutTemplate', 'layoutRotation', 'rotation', 'touchRotation']) {
  assert.equal(menuRestart[key], directStart[key], `launcher/menu restart must share ${key}`)
}
assert.equal(directStart.lockOrientationOnLaunch, true)
assert.equal(menuRestart.lockOrientationOnLaunch, false)
assert.equal(directStart.displayVariants.length, 4)
for (const geometry of directStart.displayVariants) {
  const panel=parseSize(geometry.panelSize)
  const swapped=geometry.rotation%180!==0
  assert.deepEqual(swapped?[panel.height,panel.width]:[panel.width,panel.height],[280,936])
}

console.log('display resolver fixtures passed: 3 devices x 4 modes, two locked layout templates')

for (const browserMode of ['native', 'rotate90', 'rotate180', 'rotate270']) {
  const chromium = await display.browserOptions({ $workspace: '/pkg' }, player({
    width: 960, height: 266, frameworkRotation: 270, touchRotation: 270,
    screenOffsetX: 0, screenOffsetY: 107, drmMode: '480x960',
  }), { engine: 'chromium', developmentNoSandbox: true, browserMode,
    runtimePath: '/pkg/assets/browser-runtime', workdir: '/data/browser/chromium' })
  assert.equal(chromium.resumeSession, false)
  assert.equal(chromium.diagnosticTimeoutSeconds, undefined, 'ordinary default is resolved by native policy')
  assert.equal(chromium.gpuStartupOverride, '')
  assert.equal(Object.hasOwn(chromium, 'importWpeData'), false)
  assert.equal(chromium.scanoutOffsetX, 107, 'calibration origin is in physical DRM coordinates')
  assert.equal(chromium.scanoutOffsetY, 0, 'rotation must not push 960px scanout past the 960px CRTC')
  assert.equal(chromium.logPath, '/data/browser/chromium/chromium.log')
  assert.equal(chromium.engine, 'chromium')
}
const resumedChromium = await display.browserOptions({ $workspace:'/pkg' }, player({
  width:960,height:266,frameworkRotation:270,touchRotation:270,screenOffsetX:0,screenOffsetY:107,drmMode:'480x960',
}), { engine:'chromium',browserMode:'rotate90',resumeSession:true,importWpeData:false,diagnostics:true,gpuStartupOverride:'off',diagnosticTimeoutSeconds:0,
  runtimePath:'/pkg/assets/browser-runtime',workdir:'/data/browser/chromium' })
assert.equal(resumedChromium.resumeSession,true,'rotation restoration reaches native launch options')
assert.equal(resumedChromium.diagnosticTimeoutSeconds,0,'explicit untimed diagnostics must not become the old 600s default')
assert.equal(Object.hasOwn(resumedChromium, 'importWpeData'),false,'removed options must not reach native launch')
assert.equal(resumedChromium.gpuStartupOverride,'off','diagnostic first-generation override reaches native launch options')
console.log('Chromium launch fixtures passed: isolated engine/data and four-mode physical calibration')

{
  globalThis.$dataDir = '/data/integration-app'
  const prepared = []
  const native = player({ width: 960, height: 266, frameworkRotation: 270,
    touchRotation: 270, screenOffsetX: 0, screenOffsetY: 107, drmMode: '480x960' })
  native.prepareRuntime = options => { prepared.push(options); return '/pkg/assets/browser-runtime' }
  try {
    const options = await display.browserOptions({ $workspace: '/pkg' }, native)
    assert.equal(options.engine, 'chromium')
    assert.equal(options.workdir, '/data/integration-app/browser/chromium')
    assert.equal(options.logPath, '/data/integration-app/browser/chromium/chromium.log')
    assert.equal(options.url, 'about:blank')
    assert.deepEqual(prepared, [{ workspace: '/pkg', engine: 'chromium' }])
    for (const engine of ['wpe', '', null, 'other', 'undefined']) {
      await assert.rejects(display.browserOptions({}, native, { engine }), /不支持的浏览器引擎/)
    }
    assert.equal(prepared.length, 1, 'unsupported engines cannot prepare or fall back to another runtime')
    native.prepareRuntime = () => { throw new Error('Chromium runtime unavailable') }
    await assert.rejects(display.browserOptions({}, native), /Chromium runtime unavailable/)
    await assert.rejects(display.browserOptions({}, {}, { runtimePath: '/pkg/assets/browser-runtime' }),
      /Chromium 需要系统配置/, 'missing native display calibration cannot use legacy launch defaults')
  } finally {
    delete globalThis.$dataDir
  }
}
console.log('Chromium-only launch: default engine/data, explicit WPE rejection and no runtime/display fallback passed')

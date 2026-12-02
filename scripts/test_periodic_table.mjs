import assert from 'node:assert/strict'
import fs from 'node:fs'
import vm from 'node:vm'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const read = name => fs.readFileSync(new URL(`../${name}`, import.meta.url), 'utf8')
const model = await import(`data:text/javascript;base64,${Buffer.from(read('src/utils/periodic-table.js')).toString('base64')}`)
const { PeriodicViewport, PbEntry, touchPoints, resumeInstalledUpdate, TABLE_WIDTH, TABLE_HEIGHT } = model
const data = JSON.parse(read('src/data/periodic-elements.json'))
const metadata = JSON.parse(read('package.json'))
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const provenance = JSON.parse(read('src/assets/periodic/provenance.json'))
const points = (...pairs) => pairs.map(([x, y], id) => ({ id, x, y }))

assert.equal(metadata.projectName, 'Pb')
assert.equal(metadata.appName, '元素周期表Pro')
assert.equal(metadata.appid, '8001237796221269')
assert.equal(metadata.version, JSON.parse(read('package-lock.json')).version)
assert.equal(data.edition, 'CIAAW 2024')
assert.equal(data.elements.length, 118)
const positions = new Set()
for (const [index, element] of data.elements.entries()) {
  assert.equal(element.number, index + 1)
  assert.match(element.symbol, /^[A-Z][a-z]?$/)
  assert.ok(element.period >= 1 && element.period <= 7)
  assert.ok(element.column >= 1 && element.column <= 18)
  assert.ok(!positions.has(`${element.column},${element.row}`), 'no overlapping elements')
  positions.add(`${element.column},${element.row}`)
  assert.equal(element.group === null, ['lanthanoids', 'actinoids'].includes(element.region))
  const asset = fs.readFileSync(new URL(`../src/assets/periodic/${element.symbol}.png`, import.meta.url))
  assert.equal(asset.readUInt32BE(16), 160)
  assert.equal(asset.readUInt32BE(20), 160)
  assert.ok(read('src/data/periodic-glyphs.js').includes(`/${element.symbol}.png`))
  assert.ok(JSON.stringify(provenance).includes(sha(asset)), 'every packaged name glyph is provenance-bound')
}
assert.equal(data.elements[81].standard, '[206.14,207.94]')
assert.equal(data.elements[39].standard, '91.222(3)')
assert.equal(data.elements[63].standard, '157.249(2)')
assert.equal(data.elements[42].standard, null)
assert.equal(data.elements[60].standard, null)
assert.notEqual(data.elements[91].standard, null, 'uranium has a standard atomic weight')
assert.equal(data.elements[115].nameZh, '𫟷')
const icon = fs.readFileSync(new URL('../icon.png', import.meta.url))
assert.equal(icon.readUInt32BE(16), 240)
assert.equal(icon.readUInt32BE(20), 240)
assert.ok(JSON.stringify(provenance).includes(sha(icon)))

assert.deepEqual(touchPoints({ detail: { touches: [{ identifier: 2, pageX: 30, pageY: 40 },
  { identifier: 1, x: 10, y: 20 }, { identifier: 3, pageX: NaN, pageY: 0 }] } }),
[{ id: 1, x: 10, y: 20 }, { id: 2, x: 30, y: 40 }])
assert.deepEqual(touchPoints({ changedTouches: [{ identifier: 0, clientX: 5, clientY: 6 }] }, true),
[{ id: 0, x: 5, y: 6 }])

for (const [width, height] of [[266, 842], [280, 818], [936, 162], [960, 148], [568, 1092]]) {
  const view = new PeriodicViewport(width, height)
  view.begin(points([100, 100]), 100)
  const tap = view.end(points([100, 100]), 0, 200)
  assert.equal(tap.x * view.zoom + view.x, 100)
  view.begin(points([100, 100]), 300)
  view.move(points([-10000, -10000]))
  assert.equal(view.end(points([-10000, -10000]), 0, 400), null, 'pan cannot select an element')
  assert.equal(view.x, Math.min(0, width - TABLE_WIDTH * view.zoom))
  assert.equal(view.y, Math.min(0, height - TABLE_HEIGHT * view.zoom))
  const before = { x: (width / 2 - view.x) / view.zoom, y: (height / 2 - view.y) / view.zoom }
  view.setZoom(view.zoom * 1.2)
  assert.ok(Math.abs(before.x - (width / 2 - view.x) / view.zoom) < 0.001)
  view.setZoom(100)
  assert.equal(view.zoom, 3)
  view.setZoom(-100)
  assert.equal(view.zoom, 0.35)
  view.fit()
  assert.equal(view.x, 0)
  assert.equal(view.y, 0)
}
{
  const view = new PeriodicViewport(500, 300)
  view.setZoom(1)
  view.x = -200; view.y = -200
  view.begin(points([100, 100]), 1)
  view.begin(points([100, 100], [200, 100]), 2)
  const anchor = (150 - view.x) / view.zoom
  view.move(points([50, 100], [250, 100]))
  assert.equal(view.zoom, 2)
  assert.equal((150 - view.x) / view.zoom, anchor, 'pinch keeps the same world point under the midpoint')
  assert.equal(view.end(points([50, 100]), 1, 3), null)
  const snapshot = [view.zoom, view.x, view.y]
  view.move([{ id: 1, x: 300, y: 100 }])
  assert.deepEqual([view.zoom, view.x, view.y], snapshot, 'remaining finger cannot jump or click')
  assert.equal(view.end([{ id: 1, x: 300, y: 100 }], 0, 4), null)
  view.begin(points([100, 100], [200, 100], [300, 100]), 5)
  view.move(points([0, 100], [400, 100]))
  assert.deepEqual([view.zoom, view.x, view.y], snapshot, 'third finger cancels gesture until all fingers lift')
  view.resetGesture()
  assert.equal(view.first, null)
}
{
  const entry = new PbEntry()
  for (let i = 0; i < 4; i += 1) assert.equal(entry.tap(82, 1000 + i * 100), false)
  assert.equal(entry.tap(82, 1400), true)
  assert.equal(entry.tap(82, 1500), false, 'five-tap navigation is one-shot')
  entry.reset()
  entry.tap(82, 1000); entry.tap(81, 1100)
  assert.equal(entry.count, 0)
  entry.tap(82, 2000); entry.tap(82, 3000)
  assert.equal(entry.count, 1, 'slow taps do not accumulate')
  entry.tap(82, 100)
  assert.equal(entry.count, 1, 'clock rollback cannot complete the sequence')
}

const status = { operation: '12345678-1234-1234-1234-123456789abc', target: metadata.version,
  current: metadata.version, reopen: true, stage: 'installed' }
assert.equal(resumeInstalledUpdate(status), true)
for (const change of [{ stage: 'complete' }, { stage: 'cancelled' }, { reopen: false },
  { target: '0.0.1' }, { operation: 'not-an-operation' }]) {
  assert.equal(resumeInstalledUpdate({ ...status, ...change }), false)
}

// Run the real Falcon page methods, not a substitute controller.
const navigations = [], timers = new Map()
const context = vm.createContext({ ...model, dataset: data, glyphs: {}, appMetadata: metadata,
  browserPlayer: { getSystemDisplayConfig: () => ({ width: 280, height: 936 }),
    updateInstall: async () => ({ stage: 'idle' }),
    startBrowser: () => assert.fail('periodic table must never start Chromium') },
  $falcon: { navTo: (...args) => navigations.push(args) },
  setTimeout: callback => { const id = timers.size + 1; timers.set(id, callback); return id },
  clearTimeout: id => timers.delete(id), Date, console })
const source = read('src/pages/index/index.vue').match(/<script>([\s\S]*?)<\/script>/)[1]
vm.runInContext(source.replace(/^import .*$/gm, '').replace('export default', 'this.Component ='), context)
const component = context.Component
const page = Object.assign(component.data(), { $page: { options: { url: 'https://example.test/?q=%26', workdir: '/must-not-pass' } } })
for (const [key, method] of Object.entries(component.methods)) page[key] = method.bind(page)
for (const [key, getter] of Object.entries(component.computed)) Object.defineProperty(page, key, { get: getter.bind(page) })
component.mounted.call(page)
await Promise.resolve()
assert.equal(navigations.length, 0, 'opening periodic table cannot automatically enter the browser')
assert.equal(page.width, 280)
assert.equal(page.cells.length < 118, true, 'only visible elements create native cells')
page.queuePresent()
assert.equal(timers.size, 1)
page.onHide()
assert.equal(timers.size, 0, 'hide clears pending paints')
await page.recoverUpdate(page.epoch - 1)
assert.equal(navigations.length, 0, 'hidden or stale page cannot reopen a browser')
page.onShow()
for (let i = 0; i < 5; i += 1) page.tapSelection()
assert.equal(navigations.length, 1)
assert.equal(navigations[0][0], 'browser')
assert.equal(navigations[0][1].url, 'https://example.test/?q=%26')
assert.equal(navigations[0][1].workdir, undefined)
page.tapSelection()
assert.equal(navigations.length, 1)
page.onShow()
context.browserPlayer.updateInstall = async () => status
await page.recoverUpdate(page.epoch)
assert.equal(navigations.length, 2)
assert.equal(navigations[1][1].recoverUpdate, true, 'validated OTA reopen retains the old launcher flow')
page.onUnload()

const routes = JSON.parse(read('src/app.json')).pages
assert.deepEqual(Object.keys(routes), ['index', 'browser', 'frame'])
const require = createRequire(import.meta.url)
const compiler = require('../node_modules/aiot-vue-cli/cli-libs/vue/packages/weex-template-compiler')
const parser = require('../node_modules/aiot-vue-cli/cli-libs/vue/packages/vue-template-compiler')
const styler = require('../node_modules/aiot-vue-cli/cli-libs/falcon-styler')
for (const name of ['index/index', 'browser/browser']) {
  const parsed = parser.parseComponent(read(`src/pages/${name}.vue`))
  const result = compiler.compile(parsed.template.content, { preserveWhitespace: false })
  assert.deepEqual(result.errors, [], `native Falcon template compiles: ${name}`)
  new Function(result.render)
  if (name === 'index/index') {
    const styles = await new Promise((resolve, reject) => styler.parse(parsed.styles[0].content,
      (error, value) => error ? reject(error) : resolve(value)))
    assert.deepEqual(styles.log, [], 'native periodic-table styles have no unsupported declarations')
  }
}
// Exercise the native asset plugins without CommonJS globals in Falcon.
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'pb-native-glyphs-'))
const appInfo = require('../node_modules/aiot-vue-cli/src/libs/appinfo')
const originalRoot = appInfo.getAppRoot, originalOutput = appInfo.getFalconBuildDir
try {
  const project = fileURLToPath(new URL('../', import.meta.url))
  appInfo.getAppRoot = () => project
  appInfo.getFalconBuildDir = () => temporary
  const { rollup } = require('rollup')
  const { nodeResolve } = require('@rollup/plugin-node-resolve')
  const commonjs = require('@rollup/plugin-commonjs')
  const image = require('../node_modules/aiot-vue-cli/src/rollup-plugins/image')
  const bundle = await rollup({ input: path.join(project, 'src/data/periodic-glyphs.js'),
    plugins: [nodeResolve(), commonjs(), image()] })
  try {
    const { output } = await bundle.generate({ format: 'iife', name: 'Glyphs' })
    const native = vm.createContext({})
    vm.runInContext(output[0].code, native)
    assert.equal(Object.keys(native.Glyphs).length, 118)
    for (const element of data.elements) {
      const asset = native.Glyphs[element.symbol]
      assert.match(asset, /^images\/[a-f0-9]+\.png$/)
      assert.equal(sha(fs.readFileSync(path.join(temporary, asset))), provenance.glyphs[`${element.symbol}.png`])
    }
  } finally { await bundle.close() }
} finally {
  appInfo.getAppRoot = originalRoot; appInfo.getFalconBuildDir = originalOutput
  fs.rmSync(temporary, { recursive: true, force: true })
}
console.log('Pb periodic table: data, gestures, lifecycle, native templates and all 118 bundled assets passed without require')

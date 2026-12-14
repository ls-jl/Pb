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
import vm from 'node:vm'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { execFileSync } from 'node:child_process'

const read = name => fs.readFileSync(new URL(`../${name}`, import.meta.url), 'utf8')
const loadModule = source => import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
const layout = JSON.parse(read('src/data/periodic-layout.json'))
const model = await loadModule(read('src/utils/periodic-table.js').replace(
  "import layout from '../data/periodic-layout.json'", `const layout = ${JSON.stringify(layout)}`))
const { PeriodicViewport, PeriodicEntry, PeriodicPresentation, elementBounds, periodicHitIndex,
  touchPoints, resumeInstalledUpdate, TABLE_WIDTH, TABLE_HEIGHT, MIN_ZOOM, MAX_ZOOM } = model
const { default: chart } = await loadModule(read('src/data/periodic-chart.js').replace(
  /^import (\w+) from '([^']+)'$/gm, (_, name, file) => `const ${name} = ${JSON.stringify(file)}`))
const data = JSON.parse(read('src/data/periodic-elements.json'))
const themes = JSON.parse(read('src/data/periodic-theme.json'))
const metadata = JSON.parse(read('package.json'))
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const provenance = JSON.parse(read('src/assets/periodic/provenance.json'))
const chartProvenance = JSON.parse(read('src/assets/periodic-chart/provenance.json'))
const points = (...pairs) => pairs.map(([x, y], id) => ({ id, x, y }))
execFileSync('python3', [fileURLToPath(new URL('./test_periodic_vector.py', import.meta.url))], { stdio: 'inherit' })

assert.equal(metadata.projectName, 'Pb')
assert.equal(metadata.appName, '元素周期表')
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
assert.equal(icon[25], 6, 'launcher icon keeps RGBA transparency for its rounded corners')
assert.ok(JSON.stringify(provenance).includes(sha(icon)))
assert.equal(provenance.generator_sha256, sha(read('scripts/generate_periodic_glyphs.py')))
assert.deepEqual(provenance.icon_design, { motif: 'lead-element', labels: ['82', 'Pb', '207.2'],
  size: 240, corner_radius: 56, transparent_corners: true, chinese_name: false })
assert.equal(provenance.icon_design.labels[2], data.elements[81].displayWeight)
assert.equal(chartProvenance.dataset_sha256, sha(read('src/data/periodic-elements.json')))
assert.equal(chartProvenance.layout_sha256, sha(read('src/data/periodic-layout.json')))
assert.equal(chartProvenance.generator_sha256, sha(read('scripts/generate_periodic_chart.py')))
assert.equal(chartProvenance.vector_generator_sha256, sha(read('scripts/periodic_vector.py')))
assert.equal(chartProvenance.theme_sha256, sha(read('src/data/periodic-theme.json')))
for (const [name, hash] of Object.entries(chartProvenance.vectors)) {
  const body = read(`src/assets/periodic-chart/${name}`)
  assert.equal(sha(body), hash)
  assert.ok(body.startsWith('<svg ') && !/<(?:image|script|foreignObject|text)\b/.test(body), 'portable vector outlines, not embedded bitmaps or device fonts')
  assert.equal((body.match(/id="element-\d+"/g) || []).length, 118)
}
assert.equal(chartProvenance.font_sha256, provenance.font_sha256)
assert.equal(chartProvenance.width, TABLE_WIDTH)
assert.equal(chartProvenance.height, TABLE_HEIGHT)
assert.equal(chartProvenance.tiles, chart.tiles.length)
assert.equal(chart.tiles.length, Math.ceil(TABLE_WIDTH / layout.tileSize) * Math.ceil(TABLE_HEIGHT / layout.tileSize))
assert.ok(TABLE_WIDTH * TABLE_HEIGHT * 4 < 4 * 1024 ** 2, 'overview decoded pixels stay below 4 MiB')
for (const [name, hash] of Object.entries(chartProvenance.files)) {
  const bytes = fs.readFileSync(new URL(`../src/assets/periodic-chart/${name}`, import.meta.url))
  assert.equal(sha(bytes), hash)
  const tile = chart.tiles.find(value => `tile-${value.key}.png` === name || `tile-${value.key}-dark.png` === name)
  const glyph = name.startsWith('name-')
  assert.equal(bytes.readUInt32BE(16), glyph ? 160 : tile ? tile.width * layout.detailScale : TABLE_WIDTH)
  assert.equal(bytes.readUInt32BE(20), glyph ? 160 : tile ? tile.height * layout.detailScale : TABLE_HEIGHT)
}

assert.deepEqual(touchPoints({ detail: { touches: [{ identifier: 2, pageX: 30, pageY: 40 },
  { identifier: 1, x: 10, y: 20 }, { identifier: 3, pageX: NaN, pageY: 0 }] } }),
[{ id: 1, x: 10, y: 20 }, { id: 2, x: 30, y: 40 }])
assert.deepEqual(touchPoints({ changedTouches: [{ identifier: 0, clientX: 5, clientY: 6 }] }, true),
[{ id: 0, x: 5, y: 6 }])

const hitElement = periodicHitIndex(data.elements)
for (const element of data.elements) {
  const box = elementBounds(element)
  assert.equal(hitElement(box.x + box.width / 2, box.y + box.height / 2), element)
  assert.equal(hitElement(box.x + box.width + layout.gap / 2, box.y + 2), null, 'gaps are not adjacent cells')
}
assert.equal(hitElement(-1, -1), null)
assert.equal(hitElement(0, 0), null, 'axes are not element cells')
assert.equal(hitElement(TABLE_WIDTH, TABLE_HEIGHT), null)

for (const [width, height] of [[266, 960], [280, 936], [936, 280], [960, 266], [568, 1210], [1210, 568]]) {
  const view = new PeriodicViewport(width, height)
  assert.equal(view.zoom, 1, 'default preserves readable type; full-table fit is explicit')
  view.fit()
  for (const element of data.elements) {
    const box = elementBounds(element)
    assert.ok(box.x * view.zoom + view.x >= 0 && box.y * view.zoom + view.y >= 0)
    assert.ok((box.x + box.width) * view.zoom + view.x <= width + 0.001 &&
      (box.y + box.height) * view.zoom + view.y <= height + 0.001, 'fit shows all 118 elements')
  }
  view.begin(points([100, 100]), 100)
  const tap = view.end(points([100, 100]), 0, 200)
  assert.ok(Math.abs(tap.x * view.zoom + view.x - 100) < 0.001)
  view.setZoom(2)
  view.begin(points([100, 100]), 300)
  view.move(points([-10000, -10000]))
  assert.equal(view.end(points([-10000, -10000]), 0, 400), null, 'pan cannot select an element')
  assert.equal(view.x, Math.min(0, width - TABLE_WIDTH * view.zoom))
  assert.equal(view.y, Math.min(0, height - TABLE_HEIGHT * view.zoom))
  view.setZoom(100)
  assert.equal(view.zoom, MAX_ZOOM)
  view.setZoom(-100)
  assert.equal(view.zoom, MIN_ZOOM)
  view.fit()
  assert.equal(view.x, (width - TABLE_WIDTH * view.zoom) / 2)
  assert.equal(view.y, (height - TABLE_HEIGHT * view.zoom) / 2)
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
  const entry = new PeriodicEntry()
  for (const number of [24, 82]) {
    entry.reset()
    for (let i = 0; i < 4; i += 1) assert.equal(entry.tap(number, 1000 + i * 100), false)
    assert.equal(entry.tap(number, 1400), true)
    assert.equal(entry.tap(number, 1500), false, 'five-tap navigation is one-shot')
  }
  entry.reset()
  entry.tap(82, 1000); entry.tap(81, 1100)
  assert.equal(entry.count, 0)
  entry.tap(82, 2000); entry.tap(82, 3000)
  assert.equal(entry.count, 1, 'slow taps do not accumulate')
  entry.tap(82, 100)
  assert.equal(entry.count, 1, 'clock rollback cannot complete the sequence')
  entry.tap(24, 110)
  assert.equal(entry.count, 1, 'switching between Cr and Pb starts a new sequence')
  entry.tap(24, NaN)
  assert.equal(entry.count, 0)
}
{
  const renderer = new PeriodicPresentation(chart.tiles)
  const view = new PeriodicViewport(936, 280)
  assert.equal(renderer.present(view).tiles.length, 0, 'overview needs no detail widgets')
  view.setZoom(1.5); view.x = -50; view.y = -50
  const first = renderer.present(view)
  view.x -= 1; view.y -= 1
  const next = renderer.present(view)
  assert.equal(first.tiles, next.tiles, 'panning inside the same tile range reuses all child styles')
  assert.equal(first.tiles[0].style, next.tiles[0].style)
  const dark = renderer.present(view, true)
  assert.notEqual(dark.tiles, next.tiles)
  assert.equal(dark.tiles.length, next.tiles.length, 'dark mode adds no layers or decoded pixels')
  assert.ok(dark.tiles.every(tile => tile.src.includes('-dark.png')))
  assert.equal(renderer.present(view, true).tiles, dark.tiles, 'steady theme reuses tile widgets')
  for (const [width, height] of [[266, 960], [280, 936], [936, 280], [960, 266], [568, 1210], [1210, 568], [4096, 4096]]) {
    view.resize(width, height)
    for (const zoom of [0.15, 1, 1.3, 2, 3]) {
      view.setZoom(zoom)
      for (const [x, y] of [[0, 0], [-100, -100], [-10000, -10000]]) {
        view.x = x; view.y = y; view.constrain()
        const result = renderer.present(view)
        const bytes = result.tiles.reduce((sum, tile) => sum + parseFloat(tile.style.width) / view.zoom *
          parseFloat(tile.style.height) / view.zoom * 4 * layout.detailScale ** 2, 0)
        assert.ok(bytes <= layout.detailBudgetBytes + 0.001, 'detail decode memory stays bounded')
        assert.ok(result.tiles.length <= chart.tiles.length)
      }
    }
  }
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
let timerId = 0
const context = vm.createContext({ ...model, dataset: data, glyphs: {}, chart, themes,
  browserPlayer: { getSystemDisplayConfig: () => ({ width: 280, height: 936 }),
    updateInstall: async () => ({ stage: 'idle' }),
    startBrowser: () => assert.fail('periodic table must never start Chromium') },
  $falcon: { navTo: (...args) => navigations.push(args) },
  setTimeout: callback => { const id = ++timerId; timers.set(id, callback); return id },
  clearTimeout: id => timers.delete(id), Date, console })
const source = read('src/pages/index/index.vue').match(/<script>([\s\S]*?)<\/script>/)[1]
vm.runInContext(source.replace(/^import .*$/gm, '').replace('export default', 'this.Component ='), context)
const component = context.Component
const page = Object.assign(component.data(), { $page: { options: { url: 'https://example.test/?q=%26', workdir: '/must-not-pass' } } })
for (const [key, method] of Object.entries(component.methods)) page[key] = method.bind(page)
for (const [key, getter] of Object.entries(component.computed)) Object.defineProperty(page, key, { get: getter.bind(page) })
page.onShow(); page.onHide()
assert.equal(page.shown, false, 'early Falcon lifecycle hooks need no unmounted controllers')
component.mounted.call(page)
await Promise.resolve()
assert.equal(navigations.length, 0, 'opening periodic table cannot automatically enter the browser')
assert.equal(page.width, 280)
page.select(data.elements[23])
page.resize(page.width, page.height)
assert.equal(page.entry.count, 1, 'identical native measurements cannot break a Cr/Pb tap sequence')
page.closeDetails()
assert.equal(page.viewportStyle.height, '936px', 'table uses the full screen, not fixed header/detail bands')
assert.equal(Object.hasOwn(component.data(), 'paintTimer'), false, 'scheduling never triggers Vue render')
assert.equal(Object.hasOwn(component.data(), 'model'), false, 'gesture state never triggers Vue render')
page.model.setZoom(2)
page.present()
const stableWorld = page.worldStyle
page.present()
assert.equal(page.worldStyle, stableWorld, 'unchanged viewport creates no new bridge style object')
const beforeTheme = [page.model.x, page.model.y, page.model.zoom]
page.toggleTheme()
assert.equal(page.dark, true)
assert.equal(page.pageStyle.backgroundColor, themes.dark.background)
assert.deepEqual([page.model.x, page.model.y, page.model.zoom], beforeTheme)
assert.ok(page.tiles.every(tile => tile.src.includes('-dark.png')))
page.toggleTheme()
assert.equal(page.dark, false)
page.touchStart({ touches: [{ identifier: 0, x: 100, y: 100 }] })
for (let i = 0; i < 300; i += 1) page.touchMove({ touches: [{ identifier: 0, x: 90 - i / 3, y: 100 }] })
assert.equal(timers.size, 1, '300 input updates coalesce into one pending paint')
page.touchEnd({ touches: [], changedTouches: [{ identifier: 0, x: -10, y: 100 }] })
assert.equal(timers.size, 0, 'release cancels the pending duplicate frame and flushes once')
assert.equal(page.selected, null, 'pan never selects or enters browser')
page.queuePresent()
assert.equal(timers.size, 1)
page.onHide()
assert.equal(timers.size, 0, 'hide clears pending paints')
assert.equal(page.tiles.length, 0, 'hidden table releases high-resolution image widgets')
const hiddenTheme = page.dark
page.toggleTheme()
assert.equal(page.dark, hiddenTheme, 'hidden controls cannot change theme or revive tiles')
page.touchCancel()
assert.equal(page.tiles.length, 0, 'late cancel cannot restore hidden image widgets')
await page.recoverUpdate(page.epoch - 1)
assert.equal(navigations.length, 0, 'hidden or stale page cannot reopen a browser')
page.onShow()
page.fitTable()
page.touchStart({ touches: [{ identifier: 0, x: 50, y: 50 }] })
page.resize(936, 280)
assert.equal(page.width, 280, 'geometry changes wait for active contacts to finish')
page.touchEnd({ touches: [], changedTouches: [{ identifier: 0, x: 50, y: 50 }] })
assert.equal(page.width, 936)
assert.equal(page.selected, null, 'old geometry cannot select under a new orientation')
for (const number of [24, 82]) {
  page.onShow(); page.fitTable()
  const box = elementBounds(data.elements[number - 1])
  const point = { identifier: 0, x: (box.x + box.width / 2) * page.model.zoom + page.model.x,
    y: (box.y + box.height / 2) * page.model.zoom + page.model.y }
  const before = navigations.length
  for (let i = 0; i < 5; i += 1) {
    page.touchStart({ touches: [point] })
    page.touchEnd({ touches: [], changedTouches: [point] })
    if (i === 0) {
      const top = parseFloat(page.detailsStyle.top), bottom = top + parseFloat(page.detailsStyle.height)
      assert.ok(point.y < top || point.y > bottom, 'detail card does not intercept repeated element taps')
    }
  }
  assert.equal(navigations.length, before + 1, `${data.elements[number - 1].symbol} enters the browser`)
  page.tapSelection()
  assert.equal(navigations.length, before + 1, 'navigation is one-shot until next show')
}
assert.equal(navigations[0][0], 'browser')
assert.equal(navigations[0][1].url, 'https://example.test/?q=%26')
assert.equal(navigations[0][1].workdir, undefined)
page.onShow()
context.browserPlayer.updateInstall = async () => status
await page.recoverUpdate(page.epoch)
assert.equal(navigations.length, 3)
assert.equal(navigations[2][1].recoverUpdate, true, 'validated OTA reopen retains the old launcher flow')
page.onShow()
let resolveMeasure
page.$page.$dom = { getComponentRect: () => new Promise(resolve => { resolveMeasure = resolve }) }
page.$refs = { periodicRoot: {} }
const pendingMeasure = page.measureViewport(page.epoch)
assert.equal(timers.size, 1)
page.onUnload()
await pendingMeasure
assert.equal(timers.size, 0, 'hidden page cancels and settles geometry timeout')
resolveMeasure({ width: 1210, height: 568 })
await Promise.resolve()
assert.equal(page.width, 280, 'stale native measurement cannot mutate a hidden page')

const routes = JSON.parse(read('src/app.json')).pages
assert.deepEqual(Object.keys(routes), ['index', 'browser', 'frame'])
const require = createRequire(import.meta.url)
const compiler = require('../node_modules/aiot-vue-cli/cli-libs/vue/packages/weex-template-compiler')
const parser = require('../node_modules/aiot-vue-cli/cli-libs/vue/packages/vue-template-compiler')
const styler = require('../node_modules/aiot-vue-cli/cli-libs/falcon-styler')
for (const name of ['index/index', 'index/entry', 'browser/browser', 'frame/terms']) {
  const parsed = parser.parseComponent(read(`src/pages/${name}.vue`))
  const result = compiler.compile(parsed.template.content, { preserveWhitespace: false })
  assert.deepEqual(result.errors, [], `native Falcon template compiles: ${name}`)
  new Function(result.render)
  if (name.startsWith('index/') || name === 'frame/terms') {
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
  for (const entry of ['periodic-glyphs', 'periodic-chart']) {
    const bundle = await rollup({ input: path.join(project, `src/data/${entry}.js`),
      plugins: [nodeResolve(), commonjs(), image()] })
    try {
      const { output } = await bundle.generate({ format: 'iife', name: 'Assets' })
      const native = vm.createContext({})
      vm.runInContext(output[0].code, native)
      const assets = entry === 'periodic-glyphs' ? data.elements.map(element =>
        [native.Assets[element.symbol], provenance.glyphs[`${element.symbol}.png`]]) :
        [[native.Assets.overview, chartProvenance.files['overview.png']],
          [native.Assets.darkOverview, chartProvenance.files['overview-dark.png']],
          ...native.Assets.tiles.flatMap(tile => [
            [tile.src, chartProvenance.files[`tile-${tile.key}.png`]],
            [tile.darkSrc, chartProvenance.files[`tile-${tile.key}-dark.png`]]]),
          ...data.elements.map(element => [native.Assets.darkNames[element.symbol], chartProvenance.files[`name-${element.symbol}-dark.png`]])]
      assert.equal(assets.length, entry === 'periodic-glyphs' ? 118 : chart.tiles.length * 2 + 2 + 118)
      for (const [asset, hash] of assets) {
        assert.match(asset, /^images\/[a-f0-9]+\.png$/)
        assert.equal(sha(fs.readFileSync(path.join(temporary, asset))), hash)
      }
    } finally { await bundle.close() }
  }
  await appInfo.init(project)
  const { generateCommonConfig } = require('../node_modules/aiot-vue-cli/src/libs/rollup.config')
  const config = generateCommonConfig({}, { mock: false })
  for (const file of ['src/pages/index/index.vue', 'src/pages/index/index.js']) {
    const nativePage = await rollup({ ...config.input, input: path.join(project, file) })
    try {
      const { output } = await nativePage.generate(config.output)
      assert.ok(output.some(chunk => chunk.type === 'chunk' && chunk.code.includes('class PeriodicPresentation')),
        'complete production Falcon page compiles with shared JSON geometry and native asset plugins')
      if (file.endsWith('.js')) assert.ok(output.some(chunk => chunk.type === 'chunk' && chunk.code.includes('class BrowserEntry')),
        'the real default Page, synchronous gate and lazy table must be compiled together')
    } finally { await nativePage.close() }
  }
} finally {
  appInfo.getAppRoot = originalRoot; appInfo.getFalconBuildDir = originalOutput
  fs.rmSync(temporary, { recursive: true, force: true })
}
console.log('Pb periodic table: fullscreen, cached tiles, Cr/Pb entry, gestures, lifecycle and native assets passed')

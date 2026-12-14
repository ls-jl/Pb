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
import { createRequire } from 'node:module'
import vm from 'node:vm'

const read = file => fs.readFileSync(new URL('../' + file, import.meta.url), 'utf8')
const json = file => JSON.parse(read('src/data/' + file + '.json'))
const moduleUrl = source => 'data:text/javascript;base64,' + Buffer.from(source).toString('base64')
const model = await import(moduleUrl(read('src/utils/periodic-table.js').replace(
  "import layout from '../data/periodic-layout.json'", 'const layout = ' + JSON.stringify(json('periodic-layout')))))
const dataUrl = moduleUrl(read('src/data/pb-legal.js'))
const { legalPages } = await import(dataUrl)
const loadReader = url => import(moduleUrl(read('src/utils/falcon-legal.js').replace('../data/pb-legal.js', url)))
const reader = await loadReader(dataUrl)
assert.ok(legalPages.length > 0)
for (const file of ['AGPL-3.0-only.txt', 'Pb-Mali-Linking-Exception-1.0.txt', 'LicenseRef-Pb-Alternative.txt']) {
  assert.equal(legalPages.filter(page => page.text === read('LICENSES/' + file)).length, 1, file)
}
assert.deepEqual(reader.legalTitles, legalPages.map(section => section.title))

// Exercise forced breaks as well as natural ones, including CRLF and surrogate pairs.
const stress = ['甲' + '𫟷'.repeat(20000), 'a'.repeat(895) + '\r\n' + 'b'.repeat(895),
  '许可 notice\n'.repeat(4000), 'x'.repeat(897)].map(text => ({ title: '测试', text }))
const synthetic = await loadReader(moduleUrl('export const legalPages = ' + JSON.stringify(stress)))
for (const [index, section] of stress.entries()) {
  const { count } = synthetic.legalPage(index, 1)
  let assembled = ''
  for (let n = 1; n <= count; n++) {
    const { text } = synthetic.legalPage(index, n)
    assert.ok(text.length > 0 && text.length <= 1024)
    assert.doesNotMatch(text, /^[\udc00-\udfff]|[\ud800-\udbff\r]$/)
    assembled += text
  }
  assert.ok(assembled === section.text)
}

// Evaluate the real table and native template, stubbing only platform calls, assets and module timing.
const require = createRequire(import.meta.url)
const parser = require('../node_modules/aiot-vue-cli/cli-libs/vue/packages/vue-template-compiler')
const compiler = require('../node_modules/aiot-vue-cli/cli-libs/vue/packages/weex-template-compiler')
const styler = require('../node_modules/aiot-vue-cli/cli-libs/falcon-styler')
const parsed = parser.parseComponent(read('src/pages/index/index.vue'))
assert.doesNotMatch(parsed.script.content, /^import .*\b(?:pb|falcon)-legal/m, 'no static legal import in the entry page')
const template = compiler.compile(parsed.template.content, { preserveWhitespace: false })
assert.deepEqual(template.errors, [])
const render = new Function(template.render)
const styles = await new Promise((resolve, reject) => styler.parse(parsed.styles[0].content,
  (error, result) => error ? reject(error) : resolve(result)))
assert.deepEqual(styles.log, [])
const width = name => parseFloat(styles.jsonStyle[name].width)
const dataset = json('periodic-elements'), themes = json('periodic-theme')
const routes = [], loads = []
const context = vm.createContext({ ...model, dataset, themes, glyphs: {}, chart: { tiles: [], darkNames: {} },
  browserPlayer: { getSystemDisplayConfig: () => ({ width: 800, height: 254 }) },
  $falcon: { navTo: name => routes.push(name) },
  loadLegal: () => new Promise((resolve, reject) => loads.push({ resolve, reject })),
  setTimeout, clearTimeout })
vm.runInContext(parsed.script.content.replace(/^import .*$/gm, '')
  .replace("import('../../utils/falcon-legal.js')", 'loadLegal()')
  .replace('export default', 'this.component ='), context)
const component = context.component, page = component.data()
for (const [key, method] of Object.entries(component.methods)) page[key] = method.bind(page)
for (const [key, get] of Object.entries(component.computed)) Object.defineProperty(page, key, { get })
component.mounted.call(page)

function nodes(name) {
  const found = []
  render.call(Object.assign(Object.create(page), {
    _s: String, _v: value => value, _e() {}, _l: (items, fn) => items.map(fn),
    _c(tag, props, children = []) {
      if (props.staticClass.includes(name)) found.push({ tag, ...props, text: children.join('') })
    },
  }))
  return found
}
const click = (name, index = 0) => nodes(name)[index].on.click()
const open = () => click('theme-button', 1)
assert.equal(nodes('theme-button')[1].text, '许可证')
assert.equal(nodes('legal-reader').length, 0)
assert.equal(loads.length, 0, 'no legal import while mounting the table')
assert.equal(Object.keys(page).includes('legalReader'), false)

const first = open()
await page.openLegal()
assert.equal(loads.length, 1, 'ignore duplicate opens')
click('legal-action')
const second = open()
loads.shift().resolve(reader)
await first
assert.ok(page.legal.status, 'a stale load cannot replace a fresh request')
loads.shift().reject(new Error('unavailable'))
await second
assert.ok(page.legal.status)
click('legal-action')
const hidden = open()
page.onHide()
loads.shift().resolve(reader)
await hidden
assert.equal(page.legal, null)
page.onShow()
page.toggleTheme()
page.changeZoom(0.5)
page.touchStart({ touches: [{ x: 110, y: 90 }] })
page.touchMove({ touches: [{ x: 70, y: 60 }] })
const position = () => [page.model.x, page.model.y, page.model.zoom, page.dark]
const before = position()
const opening = open()
loads.shift().resolve(reader)
await opening
assert.equal(page.paintTimer, null)
assert.equal(page.model.first, null)
assert.equal(nodes('table-tools').length, 0)
assert.equal(nodes('legal-reader')[0].style.backgroundColor, themes.dark.background)
assert.deepEqual(nodes('legal-name').map(node => node.text), reader.legalTitles)
page.touchStart({ touches: [{ x: 100, y: 80 }] })
page.touchMove({ touches: [{ x: 10, y: 10 }] })
page.touchEnd({ touches: [], changedTouches: [{ x: 10, y: 10 }] })
page.changeZoom(0.15); page.toggleTheme(); page.fitTable()
assert.deepEqual(position(), before, 'reader gestures cannot move or change the table')

for (const [index, section] of legalPages.entries()) {
  click('legal-row', index)
  assert.equal(nodes('legal-title')[0].text, section.title)
  const { count } = page.legal
  let assembled = ''
  const keys = new Set()
  if (count > 1) click('legal-turn', 0)
  for (let n = 1; n <= count; n++) {
    assert.equal(page.legal.page, n)
    const scroll = nodes('legal-scroll')[0], body = nodes('legal-body')[0]
    assert.equal(scroll.tag, 'scroller')
    keys.add(scroll.key)
    assert.equal(body.style.color, themes.dark.text)
    assert.ok(body.text.length > 0 && body.text.length <= 1024)
    assembled += body.text
    if (count > 1) click('legal-turn', 1)
  }
  assert.equal(keys.size, count, 'each page starts at the top of a fresh scroller')
  assert.equal(page.legal.page, count, 'no wrap past the end')
  assert.ok(assembled === section.text, 'all plain text is reachable: ' + section.title)
  if (count > 1) {
    click('legal-turn', 0)
    assert.equal(page.legal.page, count - 1)
  }
  click('legal-action')
}
assert.deepEqual(routes, [])
click('legal-row')
click('legal-action', 1)
assert.equal(page.legalReader, null)
assert.deepEqual(position(), before)
assert.equal(loads.length, 0)

page.toggleTheme()
const reopened = open()
loads.shift().resolve(reader)
await reopened
click('legal-row', legalPages.findIndex(section => section.text.length > 1024))
click('legal-turn', 1)
const lateTurn = nodes('legal-turn')[0].on.click
const current = page.legal
for (const [w, h] of [[254, 800], [800, 254], [266, 960], [960, 266], [280, 936], [936, 280], [568, 1210], [1210, 568]]) {
  page.resize(w, h)
  const left = parseFloat(page.zoomStyle.left)
  assert.ok(left >= 0 && left + width('table-tools') <= w)
  assert.ok(width('legal-pager') + 2 * width('legal-action') <= w)
  const { style } = nodes('legal-reader')[0]
  assert.equal(style.width, w + 'px')
  assert.equal(style.height, h + 'px')
  assert.equal(style.backgroundColor, themes.light.background)
  assert.equal(nodes('legal-body')[0].style.color, themes.light.text)
  assert.equal(page.legal, current, 'resizing keeps the current page')
}
click('legal-action', 1)
lateTurn()
assert.equal(page.legal, null)
for (const number of [24, 82]) {
  page.onShow()
  page.fitTable()
  const box = model.elementBounds(dataset.elements[number - 1])
  const point = { x: page.model.x + (box.x + box.width / 2) * page.model.zoom,
    y: page.model.y + (box.y + box.height / 2) * page.model.zoom }
  for (let i = 0; i < 5; i++) {
    page.touchStart({ touches: [point] })
    page.touchEnd({ touches: [], changedTouches: [point] })
    assert.equal(nodes('table-tools').length, 0)
  }
  page.onHide()
}
assert.deepEqual(routes, ['browser', 'browser'])
assert.equal(loads.length, 0)
console.log('Falcon legal: lazy offline reader, complete bounded text, native controls, lifecycle and table entry passed')

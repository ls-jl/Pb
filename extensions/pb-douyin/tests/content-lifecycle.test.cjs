// Production content implementation; DOM/transport doubles expose late writes.
// This is state-machine evidence, not real site or native input acceptance.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const { readFileSync } = require('node:fs')
const path = require('node:path')
const core = require('../core.js')
class CustomEvent extends Event { constructor(type, options = {}) { super(type); this.detail = options.detail } }
const tick = () => new Promise(resolve => setImmediate(resolve))
for (const rejects of [false, true]) test('late queue ' + (rejects ? 'failure' : 'success') + ' cannot rebuild a disabled page', async () => {
  const window = new EventTarget(), document = new EventTarget(), changes = new Set()
  const app = 'chrome-extension://aniokpehokacmabpdfnmkfadjbpoclbi/app.html'
  const location = new URL(app + '?route=home&queue=' + 'a'.repeat(32))
  location.replace = () => {}
  window.top = window
  let created = 0, requested = false, resolveQueue, rejectQueue
  const queue = new Promise((resolve, reject) => { resolveQueue = resolve; rejectQueue = reject })
  Object.assign(document, { readyState: 'complete', body: { append() { assert.fail('late append') } },
    documentElement: { style: { removeProperty() {} }, removeAttribute() {} }, getElementById: () => null,
    createElement() { created++; throw Error('late DOM construction') } })
  const context = vm.createContext({ PbDouyinCore: core, window, document, location, URL, CustomEvent, console,
    clearTimeout, clearInterval, cancelAnimationFrame() {}, visualViewport: null,
    addEventListener: (...a) => window.addEventListener(...a),
    CSSStyleSheet: class { replaceSync() {} }, fetch: async () => ({ text: async () => '' }),
    chrome: { runtime: { getURL: () => app, sendMessage: async message => {
      if (message.op === 'bootstrap') return { ok: true, data: { enabled: true } }
      if (message.op === 'queue') { requested = true; return queue }
      throw Error('unexpected operation')
    } }, storage: { onChanged: { addListener: fn => changes.add(fn), removeListener: fn => changes.delete(fn) } } },
  })
  vm.runInContext(readFileSync(path.join(__dirname, '../content.js'), 'utf8'), context)
  await tick(); assert.equal(requested, true)
  for (const listener of [...changes]) listener({ enabled: { newValue: false } }, 'local')
  if (rejects) rejectQueue(Error('late failure'))
  else resolveQueue({ ok: true, data: { source: 'https://www.douyin.com/', items: [{ id: '7356906132482428172', title: 'late data' }] } })
  await tick(); await tick()
  assert.equal(created, 0); assert.equal(changes.size, 0)
})

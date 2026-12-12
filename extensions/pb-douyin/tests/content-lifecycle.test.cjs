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

test('SPA during bootstrap keeps observers; only relevant visible changes rescan once per frame', async () => {
  const window = new EventTarget(), document = new EventTarget()
  const location = new URL('https://www.douyin.com/video/7356906132482428172')
  window.top = window
  let reply, mutate, poll, scans = 0, next = 0
  const frames = new Map()
  const flush = () => {
    assert.equal(frames.size, 1)
    const [id, run] = frames.entries().next().value
    frames.delete(id); run()
  }
  Object.assign(document, {
    readyState: 'complete', title: '', hidden: false, body: {}, getElementById: () => null,
    documentElement: { style: { removeProperty() {} }, removeAttribute() {} },
    getElementsByTagName(name) { assert.equal(name, 'video'); return [] },
    querySelectorAll(selector) { assert.match(selector, /dialog/); scans++; return [] },
  })
  const context = vm.createContext({ PbDouyinCore: core, window, document, location, URL, CustomEvent,
    addEventListener: (...args) => window.addEventListener(...args), visualViewport: null,
    CSSStyleSheet: class { replaceSync() {} }, fetch: async () => ({ text: async () => '' }),
    MutationObserver: class {
      constructor(callback) { mutate = callback }
      observe() {}
      disconnect() { mutate = null }
    },
    requestAnimationFrame(fn) { frames.set(++next, fn); return next },
    cancelAnimationFrame(id) { frames.delete(id) },
    setInterval(fn) { poll = fn; return 1 }, clearInterval() { poll = null },
    setTimeout() {}, clearTimeout() {},
    chrome: { runtime: {
      getURL: () => 'chrome-extension://aniokpehokacmabpdfnmkfadjbpoclbi/app.html',
      sendMessage: async ({ op }) => {
        if (op === 'bootstrap') return { ok: true, data: { enabled: true } }
        assert.equal(op, 'context')
        return new Promise(resolve => { reply = resolve })
      },
    }, storage: { onChanged: { addListener() {}, removeListener() {} } } },
  })
  vm.runInContext(readFileSync(path.join(__dirname, '../content.js'), 'utf8'), context)
  await tick()
  location.pathname = '/recommend'
  document.dispatchEvent(new Event('pb-douyin-location'))
  reply({ ok: true, data: { items: [], source: 'https://www.douyin.com/' } })
  await tick()
  flush(); assert.equal(scans, 1)
  const change = relevant => mutate([{ addedNodes: [{ nodeType: 1, matches: () => relevant }], removedNodes: [] }])
  change(false)
  assert.equal(frames.size, 0)
  window.dispatchEvent(new Event('resize'))
  flush(); assert.equal(scans, 1)
  for (let i = 0; i < 20; i++) { change(true); poll() }
  flush(); assert.equal(scans, 2)
  poll()
  document.hidden = true; document.dispatchEvent(new Event('visibilitychange'))
  change(true)
  assert.equal(poll, null); assert.equal(frames.size, 0)
  document.hidden = false; document.dispatchEvent(new Event('visibilitychange'))
  flush(); assert.equal(scans, 3)
  poll()
  window.dispatchEvent(new Event('pagehide'))
  assert.equal(mutate, null); assert.equal(poll, null); assert.equal(frames.size, 0)
})

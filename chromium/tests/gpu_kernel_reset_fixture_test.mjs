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

const source = fs.readFileSync(process.argv[2], 'utf8')

function load(fault = '') {
  const events = new Map(), jobs = new Map()
  let serial = 0, uniform, drawn, contexts = 0, programs = 0, reads = 0, error = 0
  const gl = {
    VERTEX_SHADER: 1, FRAGMENT_SHADER: 2, COMPILE_STATUS: 3, LINK_STATUS: 4,
    ARRAY_BUFFER: 5, STATIC_DRAW: 6, FLOAT: 7, TRIANGLES: 8, RGBA: 9,
    UNSIGNED_BYTE: 10, NO_ERROR: 0,
    getExtension: () => ({ UNMASKED_RENDERER_WEBGL: 11 }),
    getParameter: () => 'Mali-G52',
    createShader: () => ({}), shaderSource() {}, compileShader() {},
    getShaderParameter: () => true,
    createProgram() { ++programs; return {} },
    attachShader() {}, linkProgram() {}, getProgramParameter: () => true,
    useProgram() {}, viewport() {}, createBuffer: () => ({}), bindBuffer() {},
    bufferData() {}, getAttribLocation: () => 0, enableVertexAttribArray() {},
    vertexAttribPointer() {}, getUniformLocation: () => ({}), isContextLost: () => false,
    uniform4f(_location, ...values) { uniform = values.map(v => Math.round(v * 255)) },
    drawArrays() { drawn = uniform; if (fault === 'draw') error = 1282 },
    readPixels(_x, _y, _w, _h, _format, _type, target) {
      ++reads; target.set(fault === 'pixels' ? [0, 0, 0, 255] : drawn)
    },
    getError: () => error
  }
  const canvas = {
    getContext(type) { assert.equal(type, 'webgl'); ++contexts; return gl },
    addEventListener(name, callback) { events.set(name, callback) }
  }
  const button = {}
  const context = {
    document: { querySelector: name => name === 'canvas' ? canvas : button },
    crypto: { randomUUID: () => 'owned-frame-token' },
    location: { href: 'http://127.0.0.1:49153/gpu-kernel-reset.html' },
    innerWidth: 960, innerHeight: 222,
    requestAnimationFrame(callback) { jobs.set(++serial, callback); return serial },
    cancelAnimationFrame(id) { jobs.delete(id) },
    addEventListener(name, callback) { events.set(name, callback) },
    setTimeout(callback, duration) { assert.equal(duration, 90000); events.set('deadline', callback) }
  }
  context.window = context
  vm.runInNewContext(source, context, { timeout: 1000 })
  return {
    read: () => JSON.parse(JSON.stringify(context.kernelResetResult())),
    paint: phase => context.kernelResetPaint(phase),
    witness: () => context.kernelResetWitness(),
    tick() {
      const next = jobs.entries().next()
      if (!next.done) { const [id, callback] = next.value; jobs.delete(id); callback() }
    },
    event(name) { events.get(name)({ preventDefault() {} }) },
    click(trusted) { button.onclick({ isTrusted: trusted }) },
    counters: () => ({ contexts, programs, reads, jobs: jobs.size })
  }
}

const fixture = load()
assert.equal(fixture.read().frames, 1)
assert.deepEqual(fixture.read().pixel, [51, 153, 230, 255])
for (const invalid of [0, 2, -1, true, '1', null, 4]) assert.equal(fixture.paint(invalid), false)
for (const [phase, rgb] of [[1, [230, 153, 51]], [2, [51, 204, 102]], [3, [179, 77, 204]]]) {
  assert.equal(fixture.paint(phase), true)
  assert.equal(fixture.paint(phase + 1), false)
  fixture.tick()
  assert.equal(fixture.read().painted, phase)
  assert.deepEqual(fixture.read().pixel, [...rgb, 255])
  assert.equal(fixture.paint(phase), false)
  assert.equal(fixture.witness(), true)
  assert.equal(fixture.witness(), false)
  fixture.tick()
  assert.equal(fixture.read().witnesses, phase)
  assert.equal(fixture.read().witnessFrame, fixture.read().frames)
}
for (let i = 0; i < 5; ++i) fixture.tick()
assert.equal(fixture.witness(), true)
fixture.tick()
assert.equal(fixture.read().witnesses, 4)
fixture.click(true); fixture.click(true)
assert.equal(fixture.read().trusted, true)
fixture.click(false)
assert.equal(fixture.read().trusted, false)
assert.equal(fixture.read().builds, 1)
assert.equal(fixture.read().lost, 0)
assert.equal(fixture.read().restored, 0)
assert.deepEqual(fixture.counters(), { contexts: 1, programs: 1, reads: 8, jobs: 1 })

const lost = load()
lost.event('webglcontextlost')
const stopped = lost.read().frames
lost.tick(); lost.event('webglcontextrestored')
assert.equal(lost.read().frames, stopped)
assert.equal(lost.read().lost, 1)
assert.equal(lost.read().restored, 1)
assert.ok(lost.read().error)
assert.equal(lost.read().builds, 1)
assert.equal(lost.paint(1), false)
assert.equal(lost.witness(), false)
assert.equal(lost.counters().jobs, 0)

for (const fault of ['pixels', 'draw']) {
  const failed = load(fault)
  assert.ok(failed.read().error)
  assert.equal(failed.read().frames, 0)
  assert.equal(failed.paint(1), false)
  assert.equal(failed.counters().jobs, 0)
}
for (const event of ['pagehide', 'deadline']) {
  const closed = load(); closed.event(event)
  assert.equal(closed.paint(1), false)
  assert.equal(closed.counters().jobs, 0)
}
console.log('Actual kernel-reset fixture: retained program, ordered phase readback, asynchronous RAFs, lost/stale/deadline rejection; WebGL/DOM mocked')

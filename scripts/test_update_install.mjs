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
const code = fs.readFileSync(new URL('../src/utils/update-install.js', import.meta.url), 'utf8')
const { UpdateInstallCoordinator } = await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)
const operation = '00000000-0000-4000-8000-000000000001'
function fixture() {
  const calls = [], messages = []
  const state = { operation, stage: 'stopping', target: '1.1.2', current: '1.1.1', reopen: true }
  let version = '1.1.2'
  const adapter = {
    appid: '8001237796221269', setTimeout, clearTimeout, setInterval, clearInterval,
    native: async request => { calls.push(request.action); return { ...state } },
    packageInfo: () => ({ appid: '8001237796221269', version }),
    changed: () => {}, pause: () => calls.push('pause'), message: value => messages.push(value),
  }
  return { instance: new UpdateInstallCoordinator(adapter), adapter, calls, messages, state, version: value => { version = value } }
}
{
  const f = fixture()
  await f.instance.initialize()
  await Promise.all([f.instance.install(operation), f.instance.install(operation)])
  assert.equal(f.calls.filter(v => v === 'submit').length, 1)
  assert(f.calls.indexOf('prepare') < f.calls.indexOf('submit'))
  assert(f.calls.indexOf('reconcile') < f.calls.indexOf('reopen'))
  f.instance.dispose()
}
{
  const f = fixture(); f.version('1.1.1')
  await f.instance.initialize(); await f.instance.install(operation)
  assert(f.calls.includes('unknown') && !f.calls.includes('reopen'))
  assert(!f.calls.includes('reconcile'))
  f.instance.dispose()
}
{
  const f = fixture(); let finish
  f.adapter.native = async request => {
    f.calls.push(request.action)
    if (request.action === 'prepare') await new Promise(resolve => { finish = resolve })
    return { ...f.state }
  }
  await f.instance.initialize()
  const pending = f.instance.install(operation)
  await Promise.resolve(); f.instance.hide(); finish(); await pending
  assert(f.calls.includes('cancel') && !f.calls.includes('submit'))
  f.instance.dispose()
}
{
  const f = fixture(); f.state.stage = 'unknown'
  await f.instance.initialize(); await f.instance.poll()
  assert(!f.calls.includes('submit'), 'Unknown outcomes require reconciliation, never automatic resubmission')
  await f.instance.reconcile(operation, true)
  assert(f.calls.includes('reopen'))
  f.instance.dispose()
}
{
  const f = fixture(); f.state.stage = 'submitted'
  await f.instance.initialize(); f.instance.dispose(); const before = f.calls.length
  await f.instance.poll(); await f.instance.reconcile(operation, true)
  assert.equal(f.calls.length, before)
}
{
  const f = fixture()
  f.adapter.setTimeout = callback => { queueMicrotask(callback); return 1 }
  f.adapter.clearTimeout = () => {}
  f.adapter.native = async request => {
    f.calls.push(request.action)
    if (request.action === 'submit') return new Promise(() => {})
    return { ...f.state }
  }
  await f.instance.initialize(); await f.instance.install(operation)
  assert(f.calls.includes('reconcile') && f.calls.includes('reopen'), 'A timed-out callback may still have installed the exact target')
  f.instance.dispose()
}
{
  const f = fixture(); f.state.stage = 'unknown'; f.state.reopen = false
  await f.instance.initialize(); await f.instance.reconcile(operation, true)
  assert(!f.calls.includes('reopen') && !f.calls.includes('open'), 'Home suppresses automatic reopen')
  await f.instance.reconcile(operation, true, true)
  assert(f.calls.includes('open'), 'A new explicit foreground action may open a confirmed installed version')
  f.instance.dispose()
}
{
  const f = fixture(); let finish
  f.adapter.native = async request => {
    f.calls.push(request.action)
    if (request.action === 'submit') await new Promise(resolve => { finish = resolve })
    return { ...f.state }
  }
  await f.instance.initialize(); const pending = f.instance.install(operation)
  while (!finish) await Promise.resolve()
  f.instance.hide(); finish(); await pending
  assert(f.calls.includes('cancel') && !f.calls.includes('reconcile') && !f.calls.includes('reopen'))
  f.instance.dispose()
}
for (const actualVersion of ['1.1.1', '1.1.2']) {
  const f = fixture(); let finish
  f.version(actualVersion)
  await f.instance.initialize()
  let changes = 0
  f.adapter.changed = () => { changes++ }
  const action = actualVersion === '1.1.1' ? 'unknown' : 'reconcile'
  f.adapter.native = async request => {
    f.calls.push(request.action)
    if (request.action === action) await new Promise(resolve => { finish = resolve })
    return { ...f.state }
  }
  const pending = f.instance.reconcile(operation, true)
  while (!finish) await Promise.resolve()
  f.instance.dispose(); finish(); await pending
  assert.equal(changes, 0, 'A destroyed Page must not receive late reconciliation state')
  assert(!f.calls.includes('reopen') && !f.calls.includes('open'))
}
{
  const f = fixture(); f.state.stage = 'idle'; f.state.operation = ''
  f.adapter.session = () => 'a'.repeat(32)
  const requests = []
  f.adapter.native = async request => { requests.push(request); return { ...f.state } }
  await f.instance.initialize(); f.instance.hide()
  await Promise.resolve()
  assert.deepEqual(requests.at(-1), { action: 'cancel', operation: '', session: 'a'.repeat(32) },
    'Home must cancel its native session before a polling Page learns the operation UUID')
  f.instance.dispose()
}
{
  const f = fixture();f.state.stage = 'installed'
  await f.instance.initialize();await f.instance.reconcile(operation,true)
  const before = f.calls.filter(action => action === 'cancel').length
  f.instance.hide()
  assert.equal(f.calls.filter(action => action === 'cancel').length,before,
    'Expected asynchronous close must not cancel reopening after its Promise resolved')
  f.instance.dispose()
}
{
  const f = fixture()
  f.state.stage = 'idle'
  const intervals = [], changes = []
  f.adapter.changed = status => changes.push(status.stage)
  f.adapter.setInterval = (_, ms) => intervals.push(ms)
  f.adapter.clearInterval = () => {}
  await f.instance.initialize()
  f.instance.start()
  await f.instance.poll()
  assert.deepEqual(changes, ['idle'])
  let release
  f.adapter.native = async () => {
    const status = { ...f.state }
    await new Promise(resolve => { release = resolve })
    return status
  }
  const pending = f.instance.poll()
  f.state.stage = 'submitted'
  f.adapter.native = async () => ({ ...f.state })
  await f.instance.poll(true)
  release()
  await pending
  await Promise.resolve()
  assert.deepEqual(intervals, [3000, 500])
  assert.deepEqual(changes, ['idle', 'submitted'])
  f.state.stage = 'complete'
  await f.instance.poll()
  assert.deepEqual(intervals, [3000, 500, 3000])
  f.instance.dispose()
}
console.log('Update Page coordinator: prepare barrier, one submission, exact readback, Home and stale callbacks passed')

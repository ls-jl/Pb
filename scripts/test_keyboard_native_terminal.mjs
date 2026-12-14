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
import test from 'node:test'
import { KeyboardSession, managers, withWriteTimers } from './test_keyboard_fixture.mjs'

function drain(timers) {
  for (let index = 0; index < timers.length; index += 1) {
    assert.ok(index < 50, 'terminal callbacks must remain bounded')
    if (!timers[index].cancelled) timers[index].callback()
  }
}

for (const confirmed of [true, false]) {
  test(`natural ${confirmed ? 'confirm' : 'cancel'} cannot close the returned host`, () => withWriteTimers(timers => {
    let delivered = 0, hostCloses = 0
    const session = new KeyboardSession({
      onConfirm: text => { assert.equal(text, 'fixture'); delivered += 1 },
      onCancel: () => { delivered += 1 },
    })
    session.mount()
    const manager = managers.at(-1)
    // Instrument the native boundary: after its terminal it belongs to the
    // returned host, not to an input window that JS can still dismiss.
    manager.closeTextEdit = () => { hostCloses += 1 }
    const id = session.open({ text: 'old' })
    const listener = manager.listener
    listener(id, { editConfirmed: confirmed, text: 'fixture' })
    drain(timers)
    listener(id, { editConfirmed: confirmed, text: 'duplicate' })
    session.close()
    session.unmount()
    drain(timers)
    assert.equal(delivered, 1)
    assert.equal(hostCloses, 0, 'a natural terminal must not schedule a second native close')
  }))
}

test('a completed old UUID cannot close a new system keyboard', () => withWriteTimers(timers => {
  let second
  const session = new KeyboardSession({ onConfirm: () => { second = session.open({ text: 'new' }) } })
  session.mount()
  const manager = managers.at(-1)
  const first = session.open({ text: 'old' })
  manager.listener(first, { editConfirmed: true, text: '' })
  drain(timers)
  assert.ok(second && second !== first)
  assert.equal(session.activeUuid, second)
  assert.deepEqual(manager.closed, [])
  session.unmount()
  drain(timers)
  assert.deepEqual(manager.closed, [second], 'only the still-open new window is owned at teardown')
}))

test('explicit cancellation still closes its owned input window once', () => withWriteTimers(timers => {
  let cancelled = 0
  const session = new KeyboardSession({ onCancel: () => { cancelled += 1 } })
  session.mount()
  const manager = managers.at(-1)
  const id = session.open()
  session.cancel()
  session.close()
  drain(timers)
  session.unmount()
  assert.equal(cancelled, 1)
  assert.deepEqual(manager.closed, [id])
}))

for (const operation of ['close', 'cancel', 'unmount']) {
  test(`natural terminal retires the window before queued delivery and ${operation}`, () => withWriteTimers(timers => {
    let confirmed = 0
    const session = new KeyboardSession({ onConfirm: () => { confirmed += 1 } })
    session.mount()
    const manager = managers.at(-1)
    const id = session.open()
    manager.listener(id, { editConfirmed: true, text: 'fixture' })
    session[operation]()
    drain(timers)
    session.unmount()
    assert.equal(confirmed, 0, 'an invalidated request cannot receive the old queued result')
    assert.deepEqual(manager.closed, [], 'a retired native window cannot be closed during the 0ms dispatch gap')
  }))
}

for (const replacement of [false, true]) {
  test(`natural terminal cancels a queued external close${replacement ? ' with a newer session' : ''}`, () => withWriteTimers(timers => {
    let confirmed = 0
    const session = new KeyboardSession({ onConfirm: () => { confirmed += 1 } })
    session.mount()
    const manager = managers.at(-1)
    const old = session.open()
    session.close()
    const stale = timers.at(-1)
    const current = replacement ? session.open() : ''
    manager.listener(old, { editConfirmed: true, text: 'obsolete' })
    stale.callback()
    drain(timers)
    assert.equal(confirmed, 0, 'cancelled input cannot deliver into a newer request')
    assert.equal(session.activeUuid, current)
    assert.deepEqual(manager.closed, [], 'a natural terminal must retire an already queued close')
    session.unmount()
    assert.deepEqual(manager.closed, current ? [current] : [])
  }))
}

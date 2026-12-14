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
import fs from 'node:fs'

const moduleURL = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`
const eventURL = moduleURL(fs.readFileSync('src/utils/keyboard-event.js', 'utf8'))
let uuidCounter = 0
export const managers = []
globalThis.__keyboardFixtureGlobal = class {
  constructor() {
    this.closed = []
    this.textEditFinished = { on: fn => { this.listener = fn }, off: () => { this.listener = null } }
    managers.push(this)
  }
  startTextEdit() { return `uuid-${++uuidCounter}` }
  closeTextEdit(uuid) { this.closed.push(uuid) }
}
const sessionURL = moduleURL(fs.readFileSync('src/utils/keyboard.js', 'utf8')
  .replace("import globalModule from 'global'", 'const globalModule = { Global: globalThis.__keyboardFixtureGlobal }')
  .replace("'./keyboard-event'", JSON.stringify(eventURL)))
export const { KeyboardSession } = await import(sessionURL)
const bridgeURL = moduleURL(fs.readFileSync('src/utils/keyboard-bridge.js', 'utf8')
  .replace("'./keyboard'", JSON.stringify(sessionURL))
  .replace("import { keyboardBackendOverride } from './display-resolver'", "const keyboardBackendOverride = () => 'auto'")
  .replace("'./keyboard-event'", JSON.stringify(eventURL)))
export const { KeyboardBridge, createKeyboardBridgeState } = await import(bridgeURL)

export function bridgeFixture() {
  const component = { keyboard: createKeyboardBridgeState(), browser: { leaving: false } }
  const bridge = new KeyboardBridge(component, {}, () => '/tmp/keyboard-fixture', () => true)
  Object.assign(component.keyboard, {
    activeRequest: { id: 'request-1' }, activeBackend: 'textarea',
    textareaSeenInput: true, textareaValue: '12345', phase: 'active',
  })
  bridge.markBackendSuccess = () => {}
  const completions = []
  bridge.finishRequest = (confirmed, text) => completions.push({ confirmed, text })
  return { bridge, component, completions }
}

export function withWriteTimers(run) {
  const originalSet = globalThis.setTimeout
  const originalClear = globalThis.clearTimeout
  const timers = []
  globalThis.setTimeout = (callback, milliseconds) => {
    const timer = { callback, milliseconds, cancelled: false }
    timers.push(timer)
    return timer
  }
  globalThis.clearTimeout = timer => { if (timer) timer.cancelled = true }
  try { run(timers) } finally {
    globalThis.setTimeout = originalSet
    globalThis.clearTimeout = originalClear
  }
}

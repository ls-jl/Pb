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

const source = fs.readFileSync(new URL('../src/utils/keyboard-event.js', import.meta.url), 'utf8')
const keyboard = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)

const fixtures = [
  ['direct string', 'hello', true, 'hello'],
  ['detail value', { detail: { value: '中文' } }, true, '中文'],
  ['target empty', { target: { value: '' } }, true, ''],
  ['current target text', { currentTarget: { text: 'abc' } }, true, 'abc'],
  ['records', { records: [{ text: 'record' }] }, true, 'record'],
  ['root array', [{ detail: { value: 'array' } }], true, 'array'],
  ['json wrapper', '{"detail":{"value":"json"}}', true, 'json'],
  ['literal JSON value', { detail: { value: '{"value":"literal"}' } }, true, '{"value":"literal"}'],
  ['literal JSON contents', { contents: '[{"text":"literal"}]' }, true, '[{"text":"literal"}]'],
  ['literal empty JSON text', { text: '{"value":""}' }, true, '{"value":""}'],
  ['serialized event keeps literal JSON', JSON.stringify({ value: '{"contents":"literal"}' }), true, '{"contents":"literal"}'],
  ['malformed object', { detail: { payload: 1 } }, false, ''],
]

for (const [name, input, found, text] of fixtures) {
  const result = keyboard.normalizeKeyboardEvent(input)
  assert.equal(result.found, found, `${name}: found`)
  assert.equal(result.text, text, `${name}: text`)
  assert.notEqual(result.text, '[object Object]', `${name}: object coercion`)
}

assert.deepEqual(
  keyboard.parseTextEditResult({ detail: { editConfirmed: true, text: '' } }),
  { terminal: true, confirmed: true, found: true, text: '' },
)
assert.deepEqual(
  keyboard.parseTextEditResult('{"editConfirmed":false,"text":"ignored"}'),
  { terminal: true, confirmed: false, found: true, text: 'ignored' },
)
assert.deepEqual(
  keyboard.parseTextEditResult({ records: [{ editConfirmed: 'true', value: 'record-ok' }] }),
  { terminal: true, confirmed: true, found: true, text: 'record-ok' },
)
for (const text of ['{"value":"literal"}', '[{"contents":"literal"}]', '{"editConfirmed":false,"text":"inner"}']) {
  assert.deepEqual(keyboard.parseTextEditResult(JSON.stringify({ editConfirmed: true, contents: text })),
    { terminal: true, confirmed: true, found: true, text }, 'terminal contents are text, not another event')
}
for (const text of ['{"editConfirmed":false,"text":"inner"}', '{"editConfirmed":true,"text":"inner"}']) {
  assert.deepEqual(keyboard.parseTextEditResult({ detail: { value: text } }),
    { terminal: false, confirmed: false, found: true, text }, 'text slots cannot supply terminal metadata')
}

console.log(`keyboard event fixtures passed: ${fixtures.length + 8}`)

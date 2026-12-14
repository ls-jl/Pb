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
import { KeyboardSession, managers, withWriteTimers } from './keyboard_test_support.mjs'

function forwarded(maximum, text = '') {
  let config
  withWriteTimers(() => {
    const session = new KeyboardSession()
    session.mount()
    managers.at(-1).startTextEdit = value => { config = JSON.parse(value); return 'owned-limit-probe' }
    session.open({ text, maxlength: maximum })
    session.unmount()
  })
  return config
}

const long = forwarded(8192, 'a'.repeat(5000))
assert.equal(long.text.length, 5000)
assert.equal(long.maxlength, 8192, 'A legitimate native HTML hint must not become an implicit 4096-character ceiling')
for (const [input, expected] of [[undefined,100],[null,100],[0,100],[NaN,100],[Infinity,100],
  [-1,-1],[6,6],[11,11],[512,512],[4096,4096],[4097,4097],['8192',8192],
  [8192.75,8192],[32768,32768],[1000000,32768],[-2,1]]) {
  assert.equal(forwarded(input).maxlength, expected)
}
console.log('Global keyboard maximum: preserve legitimate long hints, bounded native capacity and legacy small/default/unlimited cases passed')

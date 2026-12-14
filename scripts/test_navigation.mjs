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

const source = fs.readFileSync('src/utils/navigation.js', 'utf8')
const moduleUrl = `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`
const { DEFAULT_BROWSER_URL, normalizeLaunchUrl } = await import(moduleUrl)

assert.equal(normalizeLaunchUrl(''), DEFAULT_BROWSER_URL)
assert.equal(normalizeLaunchUrl('baidu'), DEFAULT_BROWSER_URL)
assert.equal(normalizeLaunchUrl('bing'), 'https://www.bing.com/')
assert.equal(normalizeLaunchUrl('example.com/path'), 'https://example.com/path')
assert.equal(normalizeLaunchUrl('测试 搜索'), 'https://m.baidu.com/s?word=%E6%B5%8B%E8%AF%95%20%E6%90%9C%E7%B4%A2')
assert.equal(normalizeLaunchUrl('https://example.com/'), 'https://example.com/')
assert.equal(normalizeLaunchUrl('about:blank'), 'about:blank')
assert.equal(normalizeLaunchUrl('file:///tmp/test.html'), 'file:///tmp/test.html')
assert.equal(normalizeLaunchUrl('baiduboxapp://search'), DEFAULT_BROWSER_URL)
assert.equal(normalizeLaunchUrl('intent://game'), DEFAULT_BROWSER_URL)
assert.equal(normalizeLaunchUrl('javascript:alert(1)'), DEFAULT_BROWSER_URL)
assert.equal(normalizeLaunchUrl('bad://scheme'), DEFAULT_BROWSER_URL)

console.log('launcher navigation fixtures passed: 12')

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
export const DEFAULT_BROWSER_URL = 'https://m.baidu.com/'

const ALLOWED_SCHEMES = ['http', 'https', 'about', 'file']

export function normalizeLaunchUrl(url) {
  const value = `${url || ''}`.trim()
  if (!value) return DEFAULT_BROWSER_URL
  if (value === 'baidu') return DEFAULT_BROWSER_URL
  if (value === 'bing') return 'https://www.bing.com/'

  const schemeMatch = value.match(/^([a-z][a-z0-9+.-]*):/i)
  if (schemeMatch) {
    const scheme = schemeMatch[1].toLowerCase()
    return ALLOWED_SCHEMES.indexOf(scheme) >= 0 ? value : DEFAULT_BROWSER_URL
  }
  if (value.indexOf('://') >= 0) return DEFAULT_BROWSER_URL
  if (/\s/.test(value) || value.indexOf('.') < 0) {
    return `https://m.baidu.com/s?word=${encodeURIComponent(value)}`
  }
  return `https://${value}`
}

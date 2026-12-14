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
import { legalPages } from '../data/pb-legal.js'

export const legalTitles = Object.freeze(legalPages.map(section => section.title))
const LOOKBACK = 128
const PAGE_SIZE = 1024 - LOOKBACK

// Look back only near a page edge. Two adjacent pages compute the same cut,
// without splitting or walking the entire license on the Falcon UI thread.
function boundary(text, page, count) {
  if (page === 0) return 0
  if (page === count) return text.length
  const end = Math.floor(text.length * page / count)
  const tail = text.slice(end - LOOKBACK, end)
  const newline = tail.lastIndexOf('\n')
  const gap = newline < 0 ? tail.lastIndexOf(' ') : newline
  if (gap >= 0) return end - tail.length + gap + 1
  const next = text.charCodeAt(end)
  if ((next >= 0xdc00 && next <= 0xdfff) || (text[end - 1] === '\r' && text[end] === '\n')) return end - 1
  return end
}

export function legalPage(index, page) {
  const section = legalPages[index]
  if (!section) return null
  const { title, text } = section
  const count = Math.max(1, Math.ceil(text.length / PAGE_SIZE))
  if (page < 1 || page > count) return null
  return { index, title, page, count,
    text: text.slice(boundary(text, page - 1, count), boundary(text, page, count)) }
}

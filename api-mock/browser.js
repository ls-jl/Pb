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
// Falcon web preview only; build_miniapp.py never copies api-mock into an AMR.
import metadata from '../package.json'
export const browserPlayer = {
  getSystemDisplayConfig() { return JSON.stringify({ width: window.innerWidth, height: window.innerHeight }) },
  updateInstall() { return Promise.resolve({ stage: 'idle', current: metadata.version, reopen: false }) },
  startBrowser() { throw new Error('The web preview cannot start the native browser') },
}

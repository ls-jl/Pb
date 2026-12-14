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
import path from 'node:path'

const root = fs.realpathSync(process.argv[2])
if (root === '/' || !fs.existsSync(path.join(root, '.chromium-sdk-owned')) ||
    fs.readFileSync(path.join(root, '.chromium-sdk-owned'), 'utf8').trim() !== 'chromium-sdk-sysroot-v1') {
  throw new Error(`Refusing non-SDK root: ${root}`)
}
let count = 0
function visit(directory) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const file = path.join(directory, entry.name)
    if (entry.isDirectory()) visit(file)
    else if (entry.isFile() && entry.name.endsWith('.pc')) {
      const original = fs.readFileSync(file, 'utf8')
      const updated = original.replace(/(^|[=:\s]|-[IL])\/(usr|lib)(?=\/|\s|$)/gm, `$1${root}/$2`)
      fs.writeFileSync(file, updated)
      count++
    } else if (entry.isSymbolicLink()) {
      const target = fs.readlinkSync(file)
      if (target.startsWith('/')) {
        const relocated = path.join(root, target)
        if (!relocated.startsWith(`${root}/`)) throw new Error(`Unsafe SDK link: ${file}`)
        const temporary = `${file}.relocating-${process.pid}`
        fs.symlinkSync(path.relative(path.dirname(file), relocated), temporary)
        fs.renameSync(temporary, file)
      }
    }
  }
}
visit(root)
console.log(`Relocated ${count} target pkg-config files and rooted absolute symlinks`)

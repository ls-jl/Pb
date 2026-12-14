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
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { readFileSync, existsSync, mkdirSync, renameSync, rmSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const source = JSON.parse(readFileSync(resolve(root, 'licenses/mali/source.json')))
const hash = path => createHash('sha256').update(readFileSync(path)).digest('hex')
for (const [name, expected] of Object.entries(source.notices)) {
  if (hash(resolve(root, 'licenses/mali', name)) !== expected)
    throw new Error(`Mali notice checksum mismatch: ${name}`)
}
const directory = process.argv[2]
if (!directory) throw new Error('Usage: node scripts/fetch_mali_driver.mjs CACHE_DIRECTORY')
mkdirSync(directory, { recursive: true })
// A changed default must not reuse or overwrite an older driver's cache entry.
const output = resolve(directory, source.sha256, 'libmali.so.1')
mkdirSync(dirname(output), { recursive: true })
if (existsSync(output)) {
  if (hash(output) !== source.sha256) throw new Error(`Mali cache checksum mismatch: ${output}`)
} else {
  const temporary = `${output}.${process.pid}.tmp`
  try {
    execFileSync('curl', ['--fail', '--location', '--silent', '--show-error',
      '--proto', '=https', '--tlsv1.2', '--max-time', '180', '--retry', '2',
      `https://raw.githubusercontent.com/JeffyCN/mirrors/${source.revision}/${source.path}`,
      '--output', temporary], { stdio: 'inherit' })
    if (hash(temporary) !== source.sha256) throw new Error('Downloaded Mali checksum mismatch')
    renameSync(temporary, output)
  } finally {
    rmSync(temporary, { force: true })
  }
}
console.log(output)

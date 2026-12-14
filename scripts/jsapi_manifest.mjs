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
import crypto from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const [operation, binary, manifest, compiler] = process.argv.slice(2)
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const hash = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')
const inputs = JSON.parse(execFileSync('python3', [path.join(root, 'chromium/package_inputs.py'),
  '--jsapi-inputs', root], { encoding: 'utf8' }))
if (operation === 'write') {
  const data = { schema: 2, sha256: hash(binary), source_inputs: inputs,
    compiler, compiler_version: execFileSync(compiler, ['--version'], { encoding: 'utf8' }).trim() }
  fs.writeFileSync(`${manifest}.tmp`, JSON.stringify(data, null, 2))
  fs.renameSync(`${manifest}.tmp`, manifest)
} else if (operation === 'check') {
  const data = JSON.parse(fs.readFileSync(manifest))
  if (data.schema !== 2 || data.sha256 !== hash(binary) || JSON.stringify(data.source_inputs) !== JSON.stringify(inputs)) {
    throw new Error('JSAPI binary/source provenance mismatch')
  }
} else throw new Error('Expected write|check')
console.log(`JSAPI provenance ${operation} passed`)

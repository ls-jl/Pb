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
import { readFileSync, readdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const pinned = JSON.parse(readFileSync(resolve(root, 'licenses/mali/source.json')))
const hash = file => createHash('sha256').update(readFileSync(file)).digest('hex')

export function verifyMaliRuntime(runtime) {
  const lib = resolve(runtime, 'gpu/mali/lib')
  const notices = resolve(runtime, 'share/licenses/mali')
  if (hash(resolve(lib, 'libmali.so.1')) !== pinned.sha256)
    throw new Error('Mali binary does not match licensed upstream hash')
  if (pinned.profile !== 'g29p1-gles-dev-v1' ||
      readFileSync(resolve(runtime, 'mali-driver-profile'), 'utf8') !== `${pinned.profile}\n`)
    throw new Error('Mali development profile mismatch')
  for (const [name, expected] of Object.entries(pinned.notices)) {
    if (hash(resolve(notices, name)) !== expected)
      throw new Error(`Mali notice missing or changed: ${name}`)
  }
  if (hash(resolve(notices, 'source.json')) !== hash(resolve(root, 'licenses/mali/source.json')))
    throw new Error('Mali provenance mismatch')
  if (hash(resolve(notices, 'WRAPPERS-LICENSE.txt')) !== hash(resolve(root, 'LICENSE')))
    throw new Error('Mali facade license mismatch')
  const allowed = ['libmali.so.1', 'libEGL.so.1', 'libGLESv2.so.2',
    'libgbm.so.1', 'libpen-mali-gbm-compat.so']
  for (const name of readdirSync(lib)) {
    if (!allowed.includes(name)) throw new Error(`Unreviewed Mali file: ${name}`)
  }
  for (const name of allowed.slice(1, 4)) {
    const dynamic = execFileSync('readelf', ['-d', resolve(lib, name)], {
      encoding: 'utf8', env: { ...process.env, LC_ALL: 'C' },
    })
    if (!dynamic.includes(`Library soname: [${name}]`)
        || !dynamic.includes('Shared library: [libmali.so.1]'))
      throw new Error(`Invalid Mali ABI facade: ${name}`)
  }
  const files = [...allowed.map(name => `gpu/mali/lib/${name}`),
    ...Object.keys(pinned.notices).map(name => `share/licenses/mali/${name}`),
    'share/licenses/mali/source.json', 'share/licenses/mali/WRAPPERS-LICENSE.txt', 'mali-driver-profile']
  return {
    kind: 'mali-userspace-redistribution-inputs-v1',
    grant: 'conditional-redistribution',
    source: structuredClone(pinned),
    files: Object.fromEntries(files.sort().map(name => [name, hash(resolve(runtime, name))])),
    kernel_modules_covered: false,
    whole_runtime_release_accepted: false,
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (!process.argv[2] || process.argv.length > 4 ||
      (process.argv[3] && process.argv[3] !== '--json'))
    throw new Error('Usage: verify_mali_runtime.mjs RUNTIME [--json]')
  const result = verifyMaliRuntime(process.argv[2])
  console.log(process.argv[3] === '--json' ? JSON.stringify(result) :
    'Mali upstream binary, notices, provenance and ABI facades verified')
}

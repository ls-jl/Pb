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
import os from 'node:os'
import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import { execFileSync, spawnSync } from 'node:child_process'

const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'chromium-soname-'))
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const materialize = path.join(root, 'scripts/materialize_sonames.mjs')
const options = { env: { ...process.env, PROJECT_ROOT: root }, encoding: 'utf8', timeout: 10000 }
try {
  const library = path.join(directory, 'lib')
  fs.mkdirSync(library)
  const source = path.join(directory, 'test.c')
  fs.writeFileSync(source, 'int example(void) { return 1; }\n')
  const versioned = path.join(library, 'libexample.so.1.2')
  execFileSync('cc', ['-shared', '-fPIC', source, '-Wl,-soname,libexample.so.1', '-o', versioned])
  fs.copyFileSync(versioned, path.join(library, 'libexample.so.1'))
  fs.writeFileSync(path.join(directory, '.wpe-bundle-staging'), 'wpe-bundle-staging-v1\n')
  const legacyMarker = spawnSync(process.execPath, [materialize, library], options)
  assert.equal(legacyMarker.status, 1)
  assert.match(legacyMarker.stderr, /staging-only/)
  assert.ok(fs.existsSync(versioned), 'legacy marker must not authorize deleting input libraries')
  fs.rmSync(path.join(directory, '.wpe-bundle-staging'))
  fs.writeFileSync(path.join(directory, '.chromium-bundle-staging'), 'chromium-bundle-staging-v1\n')
  execFileSync(process.execPath, [materialize, library], options)
  assert.ok(fs.existsSync(path.join(library, 'libexample.so.1')))
  assert.ok(!fs.existsSync(versioned))
  const canonicalBytes = fs.readFileSync(path.join(library, 'libexample.so.1'))
  execFileSync(process.execPath, [materialize, library], options)
  assert.deepEqual(fs.readFileSync(path.join(library, 'libexample.so.1')), canonicalBytes)
  fs.writeFileSync(source, 'int example(void) { return 2; }\n')
  execFileSync('cc', ['-shared', '-fPIC', source, '-Wl,-soname,libexample.so.1', '-o', versioned])
  const conflictingBytes = fs.readFileSync(versioned)
  const failed = spawnSync(process.execPath, [materialize, library], options)
  assert.equal(failed.status, 1)
  assert.match(failed.stderr, /Conflicting runtime versions/)
  assert.deepEqual(fs.readFileSync(versioned), conflictingBytes, 'conflict must preserve input libraries')
  assert.deepEqual(fs.readFileSync(path.join(library, 'libexample.so.1')), canonicalBytes)
  fs.rmSync(path.join(directory, '.chromium-bundle-staging'))
  const noMarker = spawnSync(process.execPath, [materialize, library], options)
  assert.equal(noMarker.status, 1)
  assert.match(noMarker.stderr, /staging-only/)
  assert.deepEqual(fs.readFileSync(versioned), conflictingBytes)
  assert.deepEqual(fs.readFileSync(path.join(library, 'libexample.so.1')), canonicalBytes)
  console.log('SONAME tests passed: exact duplicate cleanup, conflicts and staging ownership')
} finally {
  fs.rmSync(directory, { recursive: true, force: true })
}

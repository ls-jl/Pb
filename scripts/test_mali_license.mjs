// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, cpSync, symlinkSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { resolve, join } from 'node:path'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { verifyMaliRuntime } from './verify_mali_runtime.mjs'

if (!process.env.CHROMIUM_GPU_TEST_STAGE) throw new Error('Set CHROMIUM_GPU_TEST_STAGE to an explicitly verified Mali stage')
const runtime = resolve(process.env.CHROMIUM_GPU_TEST_STAGE)
const tmp = mkdtempSync(join(tmpdir(), 'pen-mali-license-'))
try {
  const lib = join(tmp, 'gpu/mali/lib')
  const notices = join(tmp, 'share/licenses/mali')
  mkdirSync(lib, { recursive: true })
  cpSync(join(runtime, 'share/licenses/mali'), notices, { recursive: true })
  cpSync(join(runtime, 'mali-driver-profile'), join(tmp, 'mali-driver-profile'))
  for (const name of ['libmali.so.1', 'libEGL.so.1', 'libGLESv2.so.2', 'libgbm.so.1', 'libpen-mali-gbm-compat.so'])
    symlinkSync(join(runtime, 'gpu/mali/lib', name), join(lib, name))
  const record = verifyMaliRuntime(tmp)
  assert.equal(record.grant, 'conditional-redistribution')
  assert.equal(record.kernel_modules_covered, false)
  assert.equal(record.whole_runtime_release_accepted, false)
  assert.equal(record.files['gpu/mali/lib/libmali.so.1'], record.source.sha256)
  for (const [name, expected] of Object.entries(record.files))
    assert.equal(createHash('sha256').update(readFileSync(join(tmp, name))).digest('hex'), expected)
  assert.deepEqual(JSON.parse(execFileSync(process.execPath,
    ['scripts/verify_mali_runtime.mjs', tmp, '--json'], { encoding: 'utf8' })), record)
  // A machine-readable ABI gate must not depend on translated readelf labels.
  const reader = execFileSync('sh', ['-c', 'command -v readelf'], { encoding: 'utf8' }).trim()
  const bin = join(tmp, 'bin')
  mkdirSync(bin)
  writeFileSync(join(bin, 'readelf'), '#!/bin/sh\n[ "$LC_ALL" = C ] || exit 88\nexec ' +
    "'" + reader.replaceAll("'", "'\\''") + "' \"$@\"\n", { mode: 0o700 })
  const locales = ['C', 'zh_CN.UTF-8', 'de_DE.UTF-8']
  for (const locale of locales) {
    const env = { ...process.env, LC_ALL: locale, LANG: locale, LANGUAGE: 'zh_CN:zh',
      PATH: bin + ':' + process.env.PATH }
    const verified = execFileSync(process.execPath,
      ['scripts/verify_mali_runtime.mjs', tmp, '--json'],
      { encoding: 'utf8', env, stdio: ['ignore', 'pipe', 'pipe'] })
    assert.deepEqual(JSON.parse(verified), record)
  }
  // The same valid ELF under the wrong facade name must still fail every locale.
  rmSync(join(lib, 'libEGL.so.1'))
  symlinkSync(join(runtime, 'gpu/mali/lib/libGLESv2.so.2'), join(lib, 'libEGL.so.1'))
  for (const locale of locales) {
    assert.throws(() => execFileSync(process.execPath,
      ['scripts/verify_mali_runtime.mjs', tmp, '--json'],
      { encoding: 'utf8', env: { ...process.env, LC_ALL: locale, LANG: locale },
        stdio: ['ignore', 'pipe', 'pipe'] }), error => error.status === 1 &&
          /Invalid Mali ABI facade: libEGL\.so\.1/.test(error.stderr.toString()))
  }
  rmSync(join(lib, 'libEGL.so.1'))
  symlinkSync(join(runtime, 'gpu/mali/lib/libEGL.so.1'), join(lib, 'libEGL.so.1'))
  const changedReport = verifyMaliRuntime(tmp)
  changedReport.source.sha256 = 'caller-modified'
  changedReport.source.notices['END_USER_LICENCE_AGREEMENT.txt'] = 'caller-modified'
  assert.deepEqual(verifyMaliRuntime(tmp), record)
  writeFileSync(join(lib, 'libmali_hook.so.1'), 'unreviewed firmware file')
  assert.throws(() => verifyMaliRuntime(tmp), /Unreviewed Mali file/)
  rmSync(join(lib, 'libmali_hook.so.1'))
  writeFileSync(join(notices, 'END_USER_LICENCE_AGREEMENT.txt'), 'incorrect license')
  assert.throws(() => verifyMaliRuntime(tmp), /notice missing or changed/)
  cpSync(join(runtime, 'share/licenses/mali/END_USER_LICENCE_AGREEMENT.txt'),
    join(notices, 'END_USER_LICENCE_AGREEMENT.txt'))
  rmSync(join(lib, 'libmali.so.1'))
  writeFileSync(join(lib, 'libmali.so.1'), 'unreviewed binary')
  assert.throws(() => verifyMaliRuntime(tmp), /licensed upstream hash/)
  console.log('Mali licensing regression tests passed')
} finally {
  rmSync(tmp, { recursive: true, force: true })
}

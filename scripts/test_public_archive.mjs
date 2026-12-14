// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { execFileSync, spawnSync } from 'node:child_process'

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'wpe-release-policy-'))
const verifier = path.resolve('scripts/verify_public_archive.mjs')
try {
  fs.writeFileSync(path.join(temporary, 'README.md'), 'public runtime fixture')
  const archive = path.join(temporary, 'fixture.amr')
  execFileSync('zip', ['-q', archive, 'README.md'], { cwd: temporary })
  assert.equal(spawnSync(process.execPath, [verifier, archive]).status, 0)
  const plugin = 'assets/browser-runtime/lib/libv4l/plugins/libv4l-rkmpp.so'
  fs.mkdirSync(path.dirname(path.join(temporary, plugin)), {recursive:true})
  fs.writeFileSync(path.join(temporary, plugin), 'disputed plugin fixture')
  const pluginArchive = path.join(temporary,'plugin.amr')
  execFileSync('zip', ['-q',pluginArchive,plugin], {cwd:temporary})
  assert.equal(spawnSync(process.execPath,[verifier,pluginArchive]).status,1)
  const manifest = 'assets/browser-runtime/runtime-manifest.json'
  fs.writeFileSync(path.join(temporary,manifest),JSON.stringify({distribution_variant:'cpu-clean',
    public_delivery_blocked:'sandbox and license audit pending',release_accepted:false,sandbox_accepted:false}))
  const candidateArchive = path.join(temporary,'candidate.amr')
  execFileSync('zip',['-q',candidateArchive,manifest],{cwd:temporary})
  assert.equal(spawnSync(process.execPath,[verifier,candidateArchive]).status,1,'Removing GPU files is not release acceptance')
  const blob = 'assets/wpe-runtime/gpu/mali/lib/libmali.so.1'
  fs.mkdirSync(path.dirname(path.join(temporary, blob)), { recursive: true })
  fs.writeFileSync(path.join(temporary, blob), 'unreviewed driver fixture')
  execFileSync('zip', ['-q', archive, blob], { cwd: temporary })
  assert.equal(spawnSync(process.execPath, [verifier, archive]).status, 1)
  assert.equal(spawnSync(process.execPath, [verifier, path.join(temporary, 'missing.amr')]).status, 1)
  console.log('public archive fixtures passed: neutral, unreviewed GPU, disputed MPP, unaccepted CPU candidate, missing archive')
} finally {
  fs.rmSync(temporary, { recursive: true, force: true })
}

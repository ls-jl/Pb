// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

// Keep the existing build-hook entry; ZIP parsing and policy live in one place.
const result = spawnSync('python3', [fileURLToPath(new URL('./verify_public_archive.py', import.meta.url)),
  ...process.argv.slice(2)], { stdio: 'inherit' })
if (result.error) console.error(`Public release blocked: ${result.error.message}`)
process.exitCode = result.status ?? 1

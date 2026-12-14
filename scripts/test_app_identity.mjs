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
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const read = name => fs.readFileSync(path.join(root, name), 'utf8')
const metadata = JSON.parse(read('package.json'))
const appId = metadata.appid
const retired = '8001779591038450'
assert.match(appId, /^[1-9][0-9]{15}$/)
assert.ok(Number.isSafeInteger(Number(appId)), 'App ID must round-trip through the framework numeric registry')
assert.notEqual(appId, retired)
assert.notEqual(appId, '8001779591038449')

const declarations = new Map([
  ['chromium/package_launch.py', /APP_ID = '([0-9]+)'/],
  ['chromium/build_miniapp.py', /APP_ID = '([0-9]+)'/],
  ['scripts/check_standalone.py', /APP_ID = '([0-9]+)'/],
  ['chromium/embedder/pen_update_archive.h', /kUpdateAppId\[\] = "([0-9]+)"/],
  ['chromium/shared/pen-update-job.h', /kAppId\[\] = "([0-9]+)"/],
])
for (const [name, pattern] of declarations) {
  const match = read(name).match(pattern)
  assert.ok(match, `Missing app identity declaration: ${name}`)
  assert.equal(match[1], appId, `App identity drift: ${name}`)
}

const api = read('jsapi/src/jsapi_browser/JSBrowser.cpp')
const gates = [...api.matchAll(/(?:JQuick::getAppid\(ctx\)|\bapp)\s*(?:==|!=)\s*"([0-9]{16})"/g)]
assert.ok(gates.length >= 5, 'Expected native input, visibility, readiness and update identity gates')
for (const gate of gates) assert.equal(gate[1], appId, 'Native permission gate uses another application')
assert.ok(read('chromium/prune_package_staging.py').includes("archive_filename(package_metadata()['version'])"))
assert.ok(read('scripts/verify_public_archive.py').includes("archive_filename(package_metadata()['version'])"))

const extensions = new Set(['.c', '.h', '.cc', '.cpp', '.py', '.sh', '.js', '.mjs', '.vue', '.json', '.gn', '.gni', '.patch'])
const ignored = new Set(['node_modules', '__pycache__', '.git', '.build', '.private'])
const retiredRejections = new Map([
  ['chromium/tests/test_package_launch.py', new Set([
    `('8001779591038449', '${retired}') if key == 'appid' else ('wrong',))`,
  ])],
  ['chromium/tests/test_update_archive.py', new Set([
    `for value in ['8001779591038449', '${retired}', ${appId}]:`,
  ])],
  ['chromium/tests/test_package_staging_cleanup.py', new Set([
    `meta['appid']='${retired}' if mode=='retired-appid' else '8449'`,
  ])],
])
function scan(directory) {
  for (const entry of fs.readdirSync(path.join(root, directory), { withFileTypes: true })) {
    if (ignored.has(entry.name)) continue
    const name = path.posix.join(directory, entry.name)
    if (entry.isDirectory()) scan(name)
    else if (entry.isFile() && name !== 'scripts/test_app_identity.mjs' && extensions.has(path.extname(name))) {
      for (const line of read(name).split('\n')) {
        if (line.includes(retired)) {
          assert.ok(retiredRejections.get(name)?.has(line.trim()), `Retired app ID outside an explicit rejection fixture: ${name}`)
        }
      }
    }
  }
}
for (const directory of ['chromium', 'jsapi', 'src', 'scripts', 'tools/diagnostics']) scan(directory)
console.log(`Application identity ${appId}: metadata, native gates, update identity, cleanup and active-source isolation passed`)

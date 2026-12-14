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
import { fileURLToPath } from 'node:url'
import { execFileSync, spawnSync } from 'node:child_process'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'chromium-build-env-'))
const cleanEnvironment = { PATH: process.env.PATH, HOME: process.env.HOME }
const variables = [
  'PROJECT_ROOT', 'CHROMIUM_WORK_ROOT', 'CHROMIUM_PEN_ROOT', 'CHROMIUM_SDK_ROOT',
  'CHROMIUM_BUILD_ROOT', 'CHROMIUM_NATIVE_BUILD_ROOT', 'CHROMIUM_DOWNLOADS_ROOT', 'JSAPI_BUILD_ROOT',
  'JSAPI_TOOLCHAIN_ROOT', 'BR_TOOLCHAIN', 'BR_SYSROOT', 'DEB_SYSROOT', 'DEVICE_CXX',
  'FULL_PREFIX', 'CROSS_FILE', 'JOBS', 'LINK_JOBS', 'THINLTO_JOBS',
  'CHROMIUM_CLANG', 'CHROMIUM_CLANGXX', 'CHROMIUM_NODE_ROOT', 'PATH',
]

function resolveEnvironment(script, env = {}, cwd = temporary) {
  const output = execFileSync('bash', ['-c',
    'set -eu; source "$1"; shift; for name; do printf "%s\\0%s\\0" "$name" "${!name-}"; done',
    'build-environment-fixture', script, ...variables], {
    cwd, env: { ...cleanEnvironment, ...env }, encoding: 'utf8', timeout: 10000,
  }).split('\0')
  output.pop()
  return Object.fromEntries(variables.map((name, index) => {
    assert.equal(output[index * 2], name)
    return [name, output[index * 2 + 1]]
  }))
}

function snapshot(directory) {
  const entries = []
  for (const name of fs.readdirSync(directory).sort()) {
    const file = path.join(directory, name)
    const stat = fs.lstatSync(file)
    const value = stat.isSymbolicLink() ? fs.readlinkSync(file)
      : stat.isDirectory() ? snapshot(file) : fs.readFileSync(file).toString('hex')
    entries.push([name, stat.mode, stat.mtimeMs, value])
  }
  return entries
}

try {
  const unrelated = path.join(temporary, 'unrelated')
  fs.mkdirSync(unrelated)
  fs.writeFileSync(path.join(unrelated, 'keep.txt'), 'uncommitted user work\n')
  fs.symlinkSync('keep.txt', path.join(unrelated, 'keep-link'))
  const originalUnrelated = snapshot(unrelated)
  const originalTree = snapshot(temporary)
  const script = path.join(root, 'scripts/build-env.sh')
  const resolved = resolveEnvironment(script, {}, unrelated)
  const sdkRoot = '/srv/Pb-build/sdk'
  const toolchain = `${sdkRoot}/toolchains/aarch64--glibc--stable-2018.11-1`
  assert.deepEqual(resolved, {
    PROJECT_ROOT: fs.realpathSync(root),
    CHROMIUM_WORK_ROOT: '/srv/Pb-build',
    CHROMIUM_PEN_ROOT: '/srv/Pb-build/Pb',
    CHROMIUM_SDK_ROOT: sdkRoot,
    CHROMIUM_BUILD_ROOT: '',
    CHROMIUM_NATIVE_BUILD_ROOT: '/srv/Pb-build/Pb/build',
    CHROMIUM_DOWNLOADS_ROOT: '/srv/Pb-build/downloads',
    JSAPI_BUILD_ROOT: '/srv/Pb-build/Pb/build/jsapi',
    JSAPI_TOOLCHAIN_ROOT: toolchain,
    BR_TOOLCHAIN: toolchain,
    BR_SYSROOT: `${toolchain}/aarch64-buildroot-linux-gnu/sysroot`,
    DEB_SYSROOT: `${sdkRoot}/debian12-arm64`,
    DEVICE_CXX: `${sdkRoot}/device-libstdcxx29/lib`,
    FULL_PREFIX: `${sdkRoot}/debian12-arm64/usr`,
    CROSS_FILE: `${sdkRoot}/meson-arm64.ini`,
    JOBS: '6', LINK_JOBS: '1', THINLTO_JOBS: '2',
    CHROMIUM_CLANG: 'clang-18', CHROMIUM_CLANGXX: 'clang++-18',
    CHROMIUM_NODE_ROOT: `${sdkRoot}/host/node-v20.15.1-linux-x64`,
    PATH: `${sdkRoot}/host/node-v20.15.1-linux-x64/bin:${sdkRoot}/host/bin:${cleanEnvironment.PATH}`,
  })
  const legacy = Object.fromEntries([
    'WPE_WORK_ROOT', 'WPE_SDK_ROOT', 'WPE_BUILD_ROOT', 'WPE_DOWNLOADS_ROOT',
    'WPE_SOURCE_ROOT', 'WPE_NODE_ROOT', 'WPE_CLANG', 'WPE_CLANGXX',
    'WEBKIT_BASE', 'WEBKIT_WORKTREE', 'WEBKIT_BUILD',
  ].map(name => [name, path.join(unrelated, name)]))
  assert.deepEqual(resolveEnvironment(script, legacy, unrelated), resolved,
    'legacy WPE/WebKit variables must not select standalone paths or tools')
  assert.deepEqual(snapshot(temporary), originalTree, 'resolving defaults must not mutate unrelated files')

  const relocatedProject = path.join(temporary, 'relocated project')
  fs.mkdirSync(path.join(relocatedProject, 'scripts'), { recursive: true })
  const relocatedScript = path.join(relocatedProject, 'scripts/build-env.sh')
  fs.copyFileSync(script, relocatedScript)
  const work = path.join(temporary, 'external work')
  const relocated = resolveEnvironment(relocatedScript, { CHROMIUM_WORK_ROOT: work }, unrelated)
  assert.equal(relocated.PROJECT_ROOT, fs.realpathSync(relocatedProject))
  assert.equal(relocated.CHROMIUM_PEN_ROOT, `${work}/Pb`)
  assert.equal(relocated.CHROMIUM_SDK_ROOT, `${work}/sdk`)
  assert.equal(relocated.CHROMIUM_BUILD_ROOT, '', 'native environment must leave host-tools selection unset')
  assert.equal(relocated.CHROMIUM_NATIVE_BUILD_ROOT, `${work}/Pb/build`)
  assert.equal(relocated.JSAPI_BUILD_ROOT, `${work}/Pb/build/jsapi`)
  assert.equal(relocated.CHROMIUM_DOWNLOADS_ROOT, `${work}/downloads`)
  assert.ok(!fs.existsSync(work), 'sourcing the environment must not create output/SDK directories')

  for (const foreignRoot of [root, unrelated, path.join(temporary, 'absent checkout')]) {
    const refused = spawnSync('bash', ['-c', 'set -eu; source "$1"',
      'foreign-project-fixture', relocatedScript], {
      cwd: unrelated, env: { ...cleanEnvironment, PROJECT_ROOT: foreignRoot }, encoding: 'utf8',
    })
    assert.equal(refused.status, 2, 'inherited source roots must not redirect a standalone build')
    assert.match(refused.stderr, /PROJECT_ROOT belongs to another checkout/)
  }
  const projectAlias = path.join(temporary, 'project alias')
  fs.symlinkSync(relocatedProject, projectAlias, 'dir')
  assert.equal(resolveEnvironment(relocatedScript, { PROJECT_ROOT: projectAlias }).PROJECT_ROOT,
    fs.realpathSync(relocatedProject), 'aliases of the same checkout remain valid')

  const overrides = {
    PROJECT_ROOT: fs.realpathSync(relocatedProject),
    CHROMIUM_WORK_ROOT: work,
    CHROMIUM_PEN_ROOT: path.join(temporary, 'pen output'),
    CHROMIUM_SDK_ROOT: path.join(temporary, 'external sdk'),
    CHROMIUM_BUILD_ROOT: path.join(temporary, 'host tools'),
    CHROMIUM_NATIVE_BUILD_ROOT: path.join(temporary, 'native output'),
    CHROMIUM_DOWNLOADS_ROOT: path.join(temporary, 'downloads'),
    JSAPI_BUILD_ROOT: path.join(temporary, 'jsapi output'),
    JSAPI_TOOLCHAIN_ROOT: path.join(temporary, 'toolchain'),
    DEB_SYSROOT: path.join(temporary, 'sysroot'),
    DEVICE_CXX: path.join(temporary, 'device cxx'),
    FULL_PREFIX: path.join(temporary, 'prefix'),
    CROSS_FILE: path.join(temporary, 'cross file.ini'),
    CHROMIUM_NODE_ROOT: path.join(temporary, 'node'),
    CHROMIUM_CLANG: '/custom/clang', CHROMIUM_CLANGXX: '/custom/clang++',
    JOBS: '3', LINK_JOBS: '2', THINLTO_JOBS: '1',
  }
  const beforeResolution = snapshot(temporary)
  const override = resolveEnvironment(relocatedScript, { ...legacy, ...overrides }, unrelated)
  for (const [name, value] of Object.entries(overrides)) assert.equal(override[name], value, name)
  assert.equal(override.BR_TOOLCHAIN, overrides.JSAPI_TOOLCHAIN_ROOT)
  assert.equal(override.BR_SYSROOT, `${overrides.JSAPI_TOOLCHAIN_ROOT}/aarch64-buildroot-linux-gnu/sysroot`)
  assert.equal(override.PATH, `${overrides.CHROMIUM_NODE_ROOT}/bin:${overrides.CHROMIUM_SDK_ROOT}/host/bin:${cleanEnvironment.PATH}`)
  assert.deepEqual(snapshot(temporary), beforeResolution, 'path overrides must not create or mutate directories')

  const derived = resolveEnvironment(relocatedScript, {
    CHROMIUM_PEN_ROOT: overrides.CHROMIUM_PEN_ROOT,
    CHROMIUM_SDK_ROOT: overrides.CHROMIUM_SDK_ROOT,
  }, unrelated)
  assert.equal(derived.CHROMIUM_BUILD_ROOT, '')
  assert.equal(derived.CHROMIUM_NATIVE_BUILD_ROOT, `${overrides.CHROMIUM_PEN_ROOT}/build`)
  assert.equal(derived.JSAPI_BUILD_ROOT, `${overrides.CHROMIUM_PEN_ROOT}/build/jsapi`)
  assert.equal(derived.DEB_SYSROOT, `${overrides.CHROMIUM_SDK_ROOT}/debian12-arm64`)
  assert.equal(derived.FULL_PREFIX, `${overrides.CHROMIUM_SDK_ROOT}/debian12-arm64/usr`)
  assert.equal(derived.CROSS_FILE, `${overrides.CHROMIUM_SDK_ROOT}/meson-arm64.ini`)
  assert.deepEqual(snapshot(temporary), beforeResolution)

  const hostRoot = path.join(temporary, 'host tools')
  const hostScript = path.join(relocatedProject, 'chromium/build-support/env.sh')
  fs.mkdirSync(path.dirname(hostScript), { recursive: true })
  fs.copyFileSync(path.join(root, 'chromium/build-support/env.sh'), hostScript)
  const hostResolved = execFileSync('bash', ['-c',
    'set -eu; source "$1"; source "$2"; printf "%s\\0" "$CHROMIUM_BUILD_ROOT" "$CHROMIUM_NATIVE_BUILD_ROOT" "$HOME" "$PATH"',
    'host-environment-fixture', relocatedScript, hostScript], {
    cwd: unrelated, encoding: 'utf8', timeout: 10000,
    env: { ...cleanEnvironment, CHROMIUM_BUILD_ROOT: hostRoot,
      CHROMIUM_PEN_ROOT: overrides.CHROMIUM_PEN_ROOT,
      CHROMIUM_SOURCE: path.join(temporary, 'absent upstream') },
  }).split('\0')
  assert.deepEqual(hostResolved.slice(0, 3), [hostRoot, `${overrides.CHROMIUM_PEN_ROOT}/build`, `${hostRoot}/home`])
  assert.equal(hostResolved[3], `${hostRoot}/tools/depot_tools:/usr/local/bin:/usr/bin:/bin`)
  assert.ok(!fs.existsSync(overrides.CHROMIUM_PEN_ROOT), 'host environment must not create native output directories')
  assert.deepEqual(snapshot(unrelated), originalUnrelated, 'host environment must preserve unrelated working data')

  const oldRoot = path.join('/srv', 'wpe-build')
  const oldAlias = path.join(temporary, 'legacy SDK alias')
  fs.symlinkSync(oldRoot, oldAlias)
  for (const [name, value] of [
    ['CHROMIUM_WORK_ROOT', oldRoot], ['CHROMIUM_SDK_ROOT', path.join(oldRoot, 'sdk')],
    ['CHROMIUM_SOURCE', path.join(oldRoot, 'research/chromium/chromium-150')],
    ['CHROMIUM_SDK_ROOT', path.join(oldAlias, 'sdk')],
    ['CHROMIUM_SOURCE', path.join(path.dirname(root), 'web_browser/chromium')],
  ]) {
    const rejected = spawnSync('bash', ['-c', 'set -eu; source "$1"',
      'legacy-path-fixture', script], {
      env: { ...cleanEnvironment, [name]: value }, encoding: 'utf8', timeout: 10000,
    })
    assert.equal(rejected.status, 2, `legacy path must fail, not fall back: ${name}`)
    assert.match(rejected.stderr, /Legacy WPE build\/source paths are not Chromium inputs/)
  }

  const sdk = path.join(temporary, 'sdk', 'target')
  fs.mkdirSync(path.join(sdk, 'usr/lib/pkgconfig'), { recursive: true })
  const pc = path.join(sdk, 'usr/lib/pkgconfig/example.pc')
  fs.writeFileSync(pc, 'prefix=/usr\nName: fixture\nVersion: 1\nCflags: -I/usr/include\nLibs: -L/usr/lib -lexample\n')
  fs.symlinkSync('/usr/lib/pkgconfig/example.pc', path.join(sdk, 'example.pc'))
  const relocate = path.join(root, 'scripts/relocate_sdk_metadata.mjs')
  fs.writeFileSync(path.join(sdk, '.wpe-sdk-owned'), 'wpe-sdk-sysroot-v1\n')
  const unownedTree = snapshot(sdk)
  const unowned = spawnSync(process.execPath, [relocate, sdk], { encoding: 'utf8', timeout: 10000 })
  assert.equal(unowned.status, 1)
  assert.match(unowned.stderr, /Refusing non-SDK root/)
  assert.deepEqual(snapshot(sdk), unownedTree, 'legacy ownership marker must not authorize SDK mutation')
  fs.rmSync(path.join(sdk, '.wpe-sdk-owned'))
  fs.writeFileSync(path.join(sdk, '.chromium-sdk-owned'), 'chromium-sdk-sysroot-v1\n')
  const unrelatedBeforeRelocation = snapshot(unrelated)
  execFileSync(process.execPath, [relocate, sdk], { timeout: 10000 })
  const first = fs.readFileSync(pc, 'utf8')
  assert.ok(first.includes(`prefix=${sdk}/usr`))
  assert.ok(first.includes(`-I${sdk}/usr/include`))
  assert.ok(first.includes(`-L${sdk}/usr/lib`))
  assert.equal(fs.readlinkSync(path.join(sdk, 'example.pc')), 'usr/lib/pkgconfig/example.pc')
  execFileSync(process.execPath, [relocate, sdk], { timeout: 10000 })
  assert.equal(fs.readFileSync(pc, 'utf8'), first, 'metadata relocation is idempotent')
  assert.equal(fs.readlinkSync(path.join(sdk, 'example.pc')), 'usr/lib/pkgconfig/example.pc')
  assert.deepEqual(snapshot(unrelated), unrelatedBeforeRelocation, 'SDK relocation must preserve unrelated directories')
  console.log('build environment fixtures passed: standalone/relocated paths, overrides, ignored legacy variables, SDK metadata and unrelated data preservation')
} finally {
  fs.rmSync(temporary, { recursive: true, force: true })
}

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
// Preload in the isolated aiot-cli process only. Observe its actual Rollup write.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const { createRequire } = require('node:module')

const root = path.resolve(__dirname, '..')
const stage = process.cwd()
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const read = file => fs.readFileSync(path.join(root, file))
const sourceLock = read('licenses/frontend/source-lock.json')
const pins = JSON.parse(sourceLock)
const cli = 'node_modules/aiot-vue-cli/'
const firmware = ['$am', 'global', 'pm']
const external = [...firmware, 'browser'].sort()
const prologue = 'var _vm=this;var _h=_vm.$createElement;var _c=_vm._self._c||_h;'

function checkRegistry() {
  const lock = read('package-lock.json')
  assert.equal(pins.schema, 1)
  assert.equal(sha(lock), pins.lock_sha256, 'npm lock drift')
  assert.equal(sha(read('licenses/frontend/NOTICE.txt')), pins.notice_sha256, 'notice drift')
  const { packages } = JSON.parse(lock)
  for (const [name, pin] of Object.entries(pins.npm)) {
    const dir = 'node_modules/' + name
    const meta = JSON.parse(read(dir + '/package.json'))
    assert.equal(meta.name, name)
    for (const key of ['version', 'license', 'author']) assert.equal(meta[key], pin[key], dir + ':' + key)
    for (const key of ['version', 'resolved', 'integrity']) assert.equal(packages[dir][key], pin[key], dir + ':' + key)
    for (const [file, digest] of Object.entries(pin.sha256)) {
      assert.equal(sha(read(dir + '/' + file)), digest, dir + '/' + file)
    }
  }
  assert.equal(pins.npm['aiot-vue-cli'].version, '1.0.32')
  assert.ok(read('node_modules/vue-template-es2015-compiler/buble.js').includes(prologue))
}

function source(id) {
  // Do not silently attribute virtual, linked, dependency or fallback modules to Pb.
  const file = id.split('?', 1)[0]
  const query = id.slice(file.length)
  assert.ok(path.isAbsolute(file) && fs.realpathSync(file) === file, 'unknown Rollup module: ' + id)
  const name = path.relative(stage, file)
  assert.ok(name === 'package.json' || (name.startsWith('src/') &&
    !name.split('/').includes('node_modules') && /\.(js|vue|json|png)$/.test(name)), 'unreviewed module: ' + name)
  if (query) {
    assert.ok((name === 'src/app.js' && query === '?from=originapp.js') ||
      (name.endsWith('.vue') && /^\?scopeId=data-v-[a-f0-9]+&aiot-vue-cli=(script\.js|styles\.\d+\.(css|less))$/.test(query)),
    'unreviewed transform: ' + id)
  }
  const digest = sha(fs.readFileSync(file))
  if (name !== 'package.json' && name !== 'src/app.json') assert.equal(digest, sha(read(name)), name)
  return { id: name + (query || ''), sha256: digest }
}

function observe(context, bundle) {
  const resolved = [...context.getModuleIds()].filter(id => context.getModuleInfo(id).isExternal)
  assert.deepEqual(resolved.sort(), external, 'unreviewed resolved external')
  const chunks = {}
  const images = {}
  const helpers = {}
  const imports = new Set()
  for (const key of Object.keys(bundle).sort()) {
    const chunk = bundle[key]
    assert.ok(chunk.type === 'chunk' && /^[\w-]+\.js$/.test(key), 'unexpected Rollup output: ' + key)
    for (const dep of [...chunk.imports, ...chunk.dynamicImports]) {
      if (!Object.hasOwn(bundle, dep)) imports.add(dep)
    }
    const modules = []
    let views = 0
    for (const [id, { renderedLength }] of Object.entries(chunk.modules)) {
      const row = source(id)
      const { code } = context.getModuleInfo(id)
      if (row.id.endsWith('.png')) {
        // Falcon's image plugin copies files directly, outside Rollup assets.
        const output = /^export default "(images\/[a-f0-9]{32}\.png)"$/.exec(code)?.[1]
        assert.ok(output && renderedLength && chunk.code.includes(output) && !images[output], row.id)
        images[output] = { ...row, chunk: key, renderedLength, transformed_sha256: sha(code) }
        continue
      }
      modules.push({ ...row, transformed_sha256: sha(code), renderedLength })
      if (row.id === 'src/app.js') {
        assert.ok(renderedLength && chunk.code.includes('$falcon.__AppClazz =') &&
          chunk.code.includes('$falcon.__loadModuleDefault = async function') && chunk.code.includes('import(pagePath)'))
        helpers[key] = { appLoader: 1 }
      }
      if (row.id.endsWith('.vue') && renderedLength) {
        assert.ok(code.includes(prologue) && code.includes('_exports._scopeId = _scopeId'))
        views++
      }
    }
    assert.equal(chunk.code.split(prologue).length - 1, views, key)
    assert.equal(chunk.code.match(/\.render = render(?:\$\d+)?;/g)?.length || 0, views, key)
    if (views) helpers[key] = { ...helpers[key], componentBindings: views, renderPrologues: views }
    chunks[key] = { sha256: sha(chunk.code), imports: chunk.imports, dynamicImports: chunk.dynamicImports, modules }
  }
  assert.deepEqual([...imports].sort(), external, 'unreviewed emitted external')
  assert.ok(helpers['app.js']?.appLoader && helpers['index.js']?.renderPrologues)
  assert.equal(Object.keys(images).length, 308)
  return { schema: 1, version: JSON.parse(read('package.json')).version,
    source_lock_sha256: sha(sourceLock), notice_sha256: pins.notice_sha256,
    bundler: 'rollup', npmModules: [], injected: ['aiot-vue-cli', 'vue-template-es2015-compiler'],
    firmware, nativeBridge: ['browser'], helpers, chunks, images }
}

function preload() {
  assert.notEqual(stage, root, 'use an isolated stage')
  assert.equal(fs.realpathSync(process.argv[1]), path.join(root, cli, 'src/cli.js'))
  assert.deepEqual(process.argv.slice(2), ['--silent', 'build', ...(process.argv.includes('-p') ? ['-p'] : [])])
  let attempted = false
  function offline() {
    attempted = true
    throw new Error('network disabled for Falcon build')
  }
  // Block optional downloads even if a plugin catches the failed request.
  require('node:net').Socket.prototype.connect = offline
  require('node:tls').connect = offline
  globalThis.fetch = offline
  checkRegistry()
  const build = createRequire(path.join(root, cli, 'src/steps/build.js'))
  const vue = createRequire(path.join(root, cli, 'src/rollup-plugins/falcon-vue.js'))
  assert.equal(vue.resolve('vue-template-es2015-compiler'), path.join(root, 'node_modules/vue-template-es2015-compiler/index.js'))
  assert.equal(build.resolve('rollup'), path.join(root, 'node_modules/rollup/dist/rollup.js'))
  const api = build('rollup')
  const run = api.rollup
  let result
  api.rollup = options => {
    options.plugins.push({
      name: 'pb-frontend-audit',
      writeBundle(output, bundle) {
        assert.equal(output.format, 'es')
        assert.equal(output.dir, path.join(stage, '.falcon_'))
        assert.ok(!result, 'unexpected additional build')
        result = observe(this, bundle)
      }
    })
    return run(options)
  }
  process.once('exit', code => {
    if (code !== 0) return
    assert.ok(result && !attempted, 'missing offline Rollup evidence')
    fs.writeFileSync('frontend-bundle.json', JSON.stringify(result, null, 2) + '\n', { flag: 'wx', mode: 0o600 })
  })
}

if (require.main === module) checkRegistry()
else preload()

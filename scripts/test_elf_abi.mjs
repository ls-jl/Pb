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
import os from 'node:os'
import path from 'node:path'
import assert from 'node:assert/strict'
import { execFileSync, spawnSync } from 'node:child_process'

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'wpe-abi-'))
const verifier = path.resolve('scripts/verify_elf_abi.mjs')
try {
  const wrong = Buffer.alloc(64)
  wrong.set([127, 69, 76, 70, 2, 1])
  wrong.writeUInt16LE(3, 16)
  wrong.writeUInt16LE(62, 18)
  const foreign = path.join(temporary, 'host.so')
  fs.writeFileSync(foreign, wrong)
  assert.equal(spawnSync(process.execPath, [verifier, foreign]).status, 1)
  fs.unlinkSync(foreign)
  const toolchain = process.env.JSAPI_TOOLCHAIN_ROOT || '/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1'
  const cc = path.join(toolchain, 'bin/aarch64-buildroot-linux-gnu-gcc')
  if (fs.existsSync(cc)) {
    fs.writeFileSync(path.join(temporary, 'provider.c'), 'int provider(void) { return 7; }\n')
    fs.writeFileSync(path.join(temporary, 'consumer.c'), 'extern int provider(void); int consume(void) { return provider(); }\n')
    execFileSync(cc, ['-fPIC', '-shared', path.join(temporary, 'provider.c'), '-Wl,-soname,libprovider.so.1', '-o', path.join(temporary, 'libprovider.so')])
    execFileSync(cc, ['-fPIC', '-shared', path.join(temporary, 'consumer.c'), `-L${temporary}`, '-lprovider', '-o', path.join(temporary, 'libconsumer.so')])
    assert.equal(spawnSync(process.execPath, [verifier, temporary, '--closure']).status, 1,
      'an embedded SONAME alone does not make a loadable file')
    fs.symlinkSync('libprovider.so', path.join(temporary, 'libprovider.so.1'))
    assert.equal(spawnSync(process.execPath, [verifier, temporary, '--closure']).status, 0)
    fs.unlinkSync(path.join(temporary, 'libprovider.so'))
    assert.equal(spawnSync(process.execPath, [verifier, temporary, '--closure']).status, 1)
    console.log('ELF fixtures passed: foreign architecture, AArch64 ABI, missing dependency')
  } else console.log('ELF foreign architecture fixture passed; cross compiler fixture skipped (SDK absent)')
} finally {
  fs.rmSync(temporary, { recursive: true, force: true })
}

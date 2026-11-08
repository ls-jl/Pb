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

import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'

export async function sourceHashes(root) {
  const files = ['manifest.json', 'rules.json', 'background.js', 'core.js', 'identity.js', 'content.js', 'shell.js', 'native.css', 'ui.css']
  try { await readFile(path.join(root, 'app.html')); files.push('app.html', 'state.mjs', 'vendor/acorn.mjs') } catch (error) { if (error.code !== 'ENOENT') throw error }
  return Object.fromEntries(await Promise.all(files.map(async file =>
    [file, createHash('sha256').update(await readFile(path.join(root, file))).digest('hex') ])))
}

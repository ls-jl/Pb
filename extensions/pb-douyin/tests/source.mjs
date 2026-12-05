import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
export async function sourceHashes(root) {
  const files = ['manifest.json', 'core.js', 'app-links.js', 'app-blocker.js', 'bridge.js', 'background.js', 'content.js', 'app.html', 'native.css', 'ui.css']
  return Object.fromEntries(await Promise.all(files.map(async file => [file, createHash('sha256').update(await readFile(path.join(root, file))).digest('hex')])))
}

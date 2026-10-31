import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

// Keep the existing build-hook entry; ZIP parsing and policy live in one place.
const result = spawnSync('python3', [fileURLToPath(new URL('./verify_public_archive.py', import.meta.url)),
  ...process.argv.slice(2)], { stdio: 'inherit' })
if (result.error) console.error(`Public release blocked: ${result.error.message}`)
process.exitCode = result.status ?? 1

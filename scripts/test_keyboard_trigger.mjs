import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { execFileSync } from 'node:child_process'

const source = fs.readFileSync('chromium/embedder/pen_native_keyboard.cc', 'utf8')
function block(start, end) {
  const first = source.indexOf(start)
  const last = source.indexOf(end, first)
  assert.ok(first >= 0 && last > first, 'Chromium keyboard method boundary missing: ' + start)
  return source.slice(first, last)
}
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'chromium-keyboard-trigger-'))
try {
  const methods = block('bool Editable(', '}  // namespace') +
    block('void NativeKeyboard::Activate(', 'void NativeKeyboard::OnFocusChangedInPage(')
  // Exercise production physical/focus admission only. Backend dispatch and
  // mailbox writeback are covered by the production system handoff fixture.
  const admission = block('void NativeKeyboard::TryOpen()', '  const auto backend =') + '  ++admitted;\n}\n'
  fs.writeFileSync(path.join(directory, 'keyboard-trigger-impl.inc'), methods + admission)
  const binary = path.join(directory, 'trigger-test')
  execFileSync('c++', ['-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1',
    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + directory,
    '-Ichromium/embedder', 'jsapi/tests/browser-keyboard-trigger-test.cpp',
    'chromium/embedder/pen_keyboard_edge_contacts.cc', '-o', binary], { stdio: 'inherit' })
  execFileSync(binary, [], { stdio: 'inherit', env: { ...process.env,
    ASAN_OPTIONS: 'abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS: 'halt_on_error=1' } })
  console.log('Chromium keyboard trigger: production tap/focus admission, synthetic input, drag, multitouch, stale/active session and numeric hints passed')
} finally {
  fs.rmSync(directory, { recursive: true, force: true })
}

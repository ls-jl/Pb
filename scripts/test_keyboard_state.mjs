// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict'
import test from 'node:test'
import { KeyboardSession, KeyboardBridge, createKeyboardBridgeState, managers,
  bridgeFixture, withWriteTimers } from './test_keyboard_fixture.mjs'
const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
const unicodeText = 'A\ud83d\ude00\u4e2dZ'

function ownedTextarea(getValue) {
  const fixture=bridgeFixture()
  const {bridge,component}=fixture
  delete bridge.finishRequest
  component.browser.session=component.keyboard.activeRequest.session='a'.repeat(32)
  component.pageOptions=()=>({engine:'chromium'})
  component.$refs={keyboardTextarea:{getValue}}
  fixture.responses=[]
  bridge.browserPlayer.respondKeyboardRequest=value=>{fixture.responses.push(value);return true}
  bridge.browserPlayer.updateKeyboardRequest=()=>true
  return fixture
}

test('fresh textarea initializes the UTF-16 end caret before native focus',()=>withWriteTimers(timers=>{
  const {bridge,component}=bridgeFixture()
  const calls=[]
  component.pageOptions=()=>({engine:'chromium'})
  component.keyboard.activeRequest.text=unicodeText
  component.$refs={keyboardTextarea:{setCursorPosition:index=>calls.push(['cursor',index]),focus:()=>calls.push(['focus'])}}
  bridge.openTextarea(component.keyboard.activeRequest)
  timers.find(timer=>timer.milliseconds===0).callback()
  assert.deepEqual(calls,[['cursor',unicodeText.length],['focus']])
  bridge.clearBackendTimers()
}))

test('a native cursor setter cannot focus a replaced request',()=>withWriteTimers(timers=>{
  const {bridge,component}=bridgeFixture()
  let focused=false
  component.pageOptions=()=>({engine:'chromium'})
  component.$refs={keyboardTextarea:{setCursorPosition:()=>{component.keyboard.generation++},focus:()=>{focused=true}}}
  bridge.openTextarea(component.keyboard.activeRequest)
  timers.find(timer=>timer.milliseconds===0).callback()
  assert.equal(focused,false)
  bridge.clearBackendTimers()
}))

test('textarea initial caret validates native UTF-16 metadata without pretending range support',()=>{
  const {bridge}=bridgeFixture()
  const request={id:'fixture',selectionUnit:'utf16',selectionStart:3,selectionEnd:3}
  assert.equal(bridge.textareaInitialCursor(request,unicodeText),3)
  for(const change of [{selectionEnd:2},{selectionStart:-1},{selectionEnd:99},
    {selectionStart:'3'},{selectionUnit:'codepoints'}])
    assert.equal(bridge.textareaInitialCursor({...request,...change},unicodeText),unicodeText.length)
  assert.equal(bridge.textareaInitialCursor({...request,selectionStart:1},unicodeText),3)
  assert.equal(bridge.textareaInitialCursor({},unicodeText),unicodeText.length)
})

for(const text of ['',unicodeText,'123456','{"value":"literal user text"}']) {
  test('owned textarea Done reads exact complete text: '+JSON.stringify(text),()=>withWriteTimers(()=>{
    const {bridge,component,responses}=ownedTextarea(callback=>callback(text))
    assert.equal(bridge.confirmTextarea(),true)
    assert.equal(responses.length,1)
    assert.equal(responses[0].confirmed,true)
    assert.equal(responses[0].text,text)
    assert.equal(component.keyboard.phase,'responding')
    assert.equal(component.keyboard.textareaCommitPending,false)
    assert.equal(bridge.confirmTextarea(),false)
    assert.equal(bridge.cancelTextarea(),false)
    bridge.clearBackendTimers()
  }))
}

test('owned textarea Done ignores duplicate clicks, late callbacks and Cancel races',()=>withWriteTimers(()=>{
  let reply,reads=0
  const {bridge,component,responses}=ownedTextarea(callback=>{reply=callback;reads++})
  assert.equal(bridge.confirmTextarea(),true)
  assert.equal(bridge.confirmTextarea(),false)
  assert.equal(reads,1)
  assert.equal(bridge.cancelTextarea(),true)
  assert.equal(responses.length,1)
  assert.equal(responses[0].confirmed,false)
  reply('must not commit')
  assert.equal(responses.length,1)
  assert.equal(component.keyboard.terminalReadTimer,null)
}))

test('page-return blur cannot cancel an owned Done while its public getter is pending',()=>withWriteTimers(timers=>{
  let reply
  const {bridge,component,responses}=ownedTextarea(callback=>{reply=callback})
  bridge.onTextareaBlur()
  bridge.onPageShow()
  const oldReturn=timers.find(timer=>timer.milliseconds===800)
  assert(oldReturn)
  assert.equal(bridge.confirmTextarea(),true)
  const retiredAtConfirm=oldReturn.cancelled
  bridge.onPageShow()
  for(const timer of timers.filter(timer=>timer.milliseconds===800))timer.callback()
  assert.equal(responses.length,0)
  assert(retiredAtConfirm,'Confirm must retire the pre-existing implicit return timer')
  assert.equal(timers.filter(timer=>timer.milliseconds===800).length,1)
  reply('last word')
  assert.equal(responses.length,1)
  assert.equal(responses[0].confirmed,true)
  assert.equal(responses[0].text,'last word')
  assert.equal(component.keyboard.phase,'responding')
  bridge.clearBackendTimers()
}))

for(const fault of ['missing','throw','timeout','object','new-owner','global']) {
  test('owned textarea Done does not fabricate a terminal on '+fault,()=>withWriteTimers(timers=>{
    let reply
    const {bridge,component,responses}=ownedTextarea(callback=>{reply=callback})
    if(fault==='missing')delete component.$refs.keyboardTextarea.getValue
    if(fault==='throw')component.$refs.keyboardTextarea.getValue=()=>{throw Error('native read failure')}
    if(fault==='global')component.keyboard.activeBackend='global'
    bridge.confirmTextarea()
    if(fault==='timeout')timers.find(timer=>timer.milliseconds===1500).callback()
    if(fault==='object')reply({unrelated:'never coerce an object'})
    if(fault==='new-owner') {
      component.keyboard.generation++
      component.keyboard.activeRequest={id:'replacement',session:component.browser.session}
      reply('obsolete read')
    }
    if(fault==='timeout')reply('late read')
    assert.equal(responses.length,0)
    if(!['new-owner','global'].includes(fault))assert.equal(component.keyboard.textareaCommitError,true)
    bridge.clearBackendTimers()
  }))
}

test('owned textarea Done retries a stale getter but bounds continuous editing',()=>withWriteTimers(()=>{
  for(const busy of [false,true]) {
    let reads=0
    const fixture=ownedTextarea(callback=>{
      if(++reads===1 || busy)fixture.bridge.onTextareaInput({value:String(reads)})
      callback(reads===1?'stale':String(reads))
    })
    fixture.bridge.confirmTextarea()
    assert.equal(reads,busy?3:2)
    assert.equal(fixture.responses.length,busy?0:1)
    if(busy)assert.equal(fixture.component.keyboard.textareaCommitError,true)
    else assert.equal(fixture.responses[0].text,'2')
    fixture.bridge.clearBackendTimers()
  }
}))

for (const operation of ['close', 'unmount']) {
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  manager.startTextEdit = () => {
    session[operation]()
    return 'late-' + operation
  }
  assert.equal(session.open({ text: 'obsolete fallback', closeDelayMs: 0 }), '',
    'a native return after cancellation cannot register an active UUID')
  assert.equal(session.activeUuid, '')
  assert.equal(session.initialText, '')
  await delay(10)
  assert.deepEqual(manager.closed, ['late-' + operation],
    'the obsolete UUID is released once through its original manager')
  session.unmount()
  assert.deepEqual(manager.closed, ['late-' + operation])
}
for (const oldResult of ['return', 'throw']) {
  const session = new KeyboardSession()
  session.mount()
  const original = managers.at(-1)
  let replacement
  original.startTextEdit = () => {
    session.unmount()
    session.mount()
    replacement = session.open({ text: 'current fallback', closeDelayMs: 0 })
    if (oldResult === 'throw') throw new Error('fixture obsolete native open')
    return 'obsolete-uuid'
  }
  assert.equal(session.open({ text: 'obsolete fallback', closeDelayMs: 0 }), '')
  assert.equal(session.activeUuid, replacement, 'old return/error cannot erase the replacement UUID')
  assert.equal(session.initialText, 'current fallback')
  const current = managers.at(-1)
  await delay(10)
  assert.deepEqual(current.closed, [], 'old cleanup cannot use the replacement native manager')
  assert.deepEqual(original.closed, oldResult === 'throw' ? [] : ['obsolete-uuid'])
  session.unmount()
  assert.deepEqual(current.closed, [replacement])
}
{
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  let reentrant
  manager.startTextEdit = () => {
    reentrant = session.open({ text: 'not a second native open' })
    return 'one-open'
  }
  assert.equal(session.open({ closeDelayMs: 0 }), 'one-open')
  assert.equal(reentrant, '', 'the same session cannot start another backend during native open')
  session.unmount()
  assert.deepEqual(manager.closed, ['one-open'])
}

for (const method of ['cancel', 'close', 'unmount']) {
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ text: 'fallback-to-release', closeDelayMs: 30 })
  assert.equal(session.initialText, 'fallback-to-release')
  session[method]()
  assert.equal(session.initialText, '', `${method} must release fallback text`)
  session.unmount()
  assert.deepEqual(manager.closed, [uuid])
}
{
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  manager.startTextEdit = () => ''
  assert.equal(session.open({ text: 'must-not-be-retained' }), '')
  assert.equal(session.initialText, '')
  manager.startTextEdit = () => { throw new Error('fixture start failure') }
  assert.equal(session.open({ text: 'must-not-be-retained' }), '')
  assert.equal(session.initialText, '')
  session.unmount()
  assert.deepEqual(manager.closed, [])
}

for (const terminal of [{ editConfirmed: true }, { editConfirmed: true, text: '' }]) {
  const results = []
  const session = new KeyboardSession({ onConfirm: text => results.push(text) })
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ text: 'initial-value', closeDelayMs: 30 })
  manager.listener(uuid, JSON.stringify(terminal))
  await delay(10)
  assert.deepEqual(results, [Object.hasOwn(terminal, 'text') ? '' : 'initial-value'],
    'missing global terminal text preserves the request value; explicit empty clears it')
  assert.equal(session.initialText, '', 'finished sessions release their fallback text')
  session.unmount()
  assert.deepEqual(manager.closed, [], 'natural completion already returned the input window')
}
{
  const results = []
  const session = new KeyboardSession({ onConfirm: text => results.push(text) })
  session.mount()
  const manager = managers.at(-1)
  const first = session.open({ text: 'first', closeDelayMs: 30 })
  manager.listener(first, { editConfirmed: true })
  await delay(10)
  const second = session.open({ text: unicodeText, closeDelayMs: 30 })
  manager.listener(first, { editConfirmed: true, text: 'stale' })
  manager.listener(second, { editConfirmed: true })
  await delay(10)
  assert.deepEqual(results, ['first', unicodeText], 'fallback state belongs to its current UUID only')
  session.unmount()
  assert.equal(session.initialText, '')
  assert.deepEqual(manager.closed, [], 'neither natural terminal owns a delayed native close')
}

{
  const { bridge, component } = bridgeFixture()
  const session = new KeyboardSession()
  session.mount()
  component.keyboard.session = session
  component.keyboard.activeBackend = 'global'
  component.keyboard.phase = 'opening'
  const manager = managers.at(-1)
  let pendingActive
  manager.startTextEdit = () => {
    pendingActive = session.isActive()
    bridge.resetActiveRequest('fixture native supersession', false)
    return 'superseded-in-open'
  }
  assert.equal(bridge.openGlobal(component.keyboard.activeRequest), false)
  assert.equal(pendingActive, true, 'pending native open is owned work and must be cancellable')
  assert.equal(session.isActive(), false)
  assert.equal(session.activeUuid, '')
  await delay(370)
  assert.deepEqual(manager.closed, ['superseded-in-open'])
  session.unmount()
  bridge.clearBackendTimers()
}
for (const nativeBoundary of ['blur', 'open']) {
  const { bridge, component, completions } = bridgeFixture()
  component.keyboard.activeBackend = 'global'
  component.keyboard.phase = 'opening'
  let calls = 0
  const replace = () => {
    component.keyboard.generation += 1
    component.keyboard.activeRequest = { ...component.keyboard.activeRequest }
    component.keyboard.phase = 'opening'
    component.keyboard.attemptedBackends = { global: true }
  }
  component.keyboard.session = {
    open() { calls += 1; if (nativeBoundary === 'open') replace(); return '' },
    isActive() { return false },
  }
  if (nativeBoundary === 'blur') {
    component.keyboard.textareaVisible = true
    component.$refs = { keyboardTextarea: { blur: replace } }
  }
  const request = component.keyboard.activeRequest
  try {
    assert.equal(bridge.openGlobal(request), false)
    assert.notEqual(component.keyboard.activeRequest, request)
    assert.deepEqual(completions, [], 'an obsolete native call cannot cancel its replacement')
    assert.equal(component.keyboard.backendSwitchTimer, null)
    assert.equal(calls, nativeBoundary === 'open' ? 1 : 0)
  } finally { bridge.clearBackendTimers() }
}
for (const signal of ['hide', 'input', 'hide-then-error', 'owner-replaced']) {
  const { bridge, component } = bridgeFixture()
  delete bridge.markBackendSuccess
  component.keyboard.activeRequest.text = 'initial'
  component.keyboard.lastUpdateText = 'initial'
  component.$refs = { keyboardTextarea: { focus() {
    if (signal === 'input') bridge.onTextareaInput({ value: 'initialq' })
    else if (signal === 'owner-replaced') bridge.resetActiveRequest('fixture replacement', false)
    else bridge.onPageHide()
    if (signal === 'hide-then-error') throw new Error('fixture late focus return')
  } } }
  try {
    bridge.openTextarea(component.keyboard.activeRequest)
    await delay(10)
    assert.equal(component.keyboard.probeTimer, null,
      'focus callbacks cannot arm a startup probe after success or ownership loss')
    if (signal !== 'owner-replaced') {
      assert.equal(component.keyboard.phase, 'active', 'observed keyboard success cannot become another backend attempt')
      assert.equal(component.keyboard.backendSwitchTimer, null)
      assert.equal(component.keyboard.activeBackend, 'textarea')
    }
  } finally { bridge.clearBackendTimers() }
}
{
  const { bridge, component } = bridgeFixture()
  const timeout = globalThis.setTimeout
  const clear = globalThis.clearTimeout
  globalThis.setTimeout = (callback, milliseconds) => ({ callback, milliseconds })
  globalThis.clearTimeout = () => {}
  try {
    const old = component.keyboard.activeRequest
    bridge.openTextarea(old)
    const oldFocus = component.keyboard.focusTimer
    bridge.startTextareaProbe(old.id)
    const oldProbe = component.keyboard.probeTimer
    component.keyboard.generation += 1
    component.keyboard.activeRequest = { id: 'replacement', session: component.browser.session }
    bridge.openTextarea(component.keyboard.activeRequest)
    const newFocus = component.keyboard.focusTimer
    bridge.startTextareaProbe('replacement')
    const newProbe = component.keyboard.probeTimer
    oldFocus.callback()
    oldProbe.callback()
    bridge.startTextareaProbe(old.id)
    assert.equal(component.keyboard.focusTimer, newFocus, 'late focus cannot erase the new owner timer')
    assert.equal(component.keyboard.probeTimer, newProbe, 'late probe or stale startup cannot cancel the new owner probe')
  } finally {
    bridge.clearBackendTimers()
    globalThis.setTimeout = timeout
    globalThis.clearTimeout = clear
  }
}
{
  const { bridge, component } = bridgeFixture()
  let replacementProbe
  component.$refs = { keyboardTextarea: { focus() {
    component.keyboard.generation += 1
    component.keyboard.activeRequest = { ...component.keyboard.activeRequest }
    replacementProbe = setTimeout(() => {}, 60000)
    component.keyboard.probeTimer = replacementProbe
  } } }
  try {
    bridge.openTextarea(component.keyboard.activeRequest)
    await delay(10)
    assert.equal(component.keyboard.probeTimer, replacementProbe,
      'a replacement request with the same ID still owns its own probe')
  } finally { bridge.clearBackendTimers() }
}
{
  const { bridge, component } = bridgeFixture()
  let replacementProbe
  component.$refs = { keyboardTextarea: { focus() {
    bridge.resetActiveRequest('fixture replacement', false)
    component.keyboard.activeRequest = { id: 'replacement', session: component.browser.session }
    component.keyboard.activeBackend = 'textarea'
    component.keyboard.phase = 'opening'
    replacementProbe = setTimeout(() => {}, 60000)
    component.keyboard.probeTimer = replacementProbe
    throw new Error('fixture old focus failed after replacement')
  } } }
  try {
    bridge.openTextarea(component.keyboard.activeRequest)
    await delay(10)
    assert.equal(component.keyboard.activeRequest.id, 'replacement')
    assert.equal(component.keyboard.probeTimer, replacementProbe)
    assert.equal(component.keyboard.phase, 'opening')
    assert.equal(component.keyboard.backendSwitchTimer, null, 'old focus failure cannot restart the new request')
  } finally { bridge.clearBackendTimers() }
}
for (const engine of [undefined, 'chromium']) {
  for (const [lastText, value, expected, sequence] of [
    ['12345', undefined, '12345', 7],
    ['', undefined, '', 7],
    ['12345', {}, '12345', 7],
    ['12345', '', '', 8],
    ['12345', '123456', '123456', 8],
    ['12345', '{"value":"literal"}', '{"value":"literal"}', 8],
    ['12345', '[{"text":"literal"}]', '[{"text":"literal"}]', 8],
  ]) {
    const { bridge, component } = bridgeFixture()
    delete bridge.finishRequest
    component.pageOptions = () => ({ engine })
    component.browser.session = 'a'.repeat(32)
    component.keyboard.activeRequest.session = component.browser.session
    component.keyboard.lastUpdateText = lastText
    component.keyboard.sequence = 7
    const writes = []
    bridge.browserPlayer.respondKeyboardRequest = response => { writes.push(response); return true }
    bridge.finishRequest(true, value)
    assert.equal(writes.length, 1)
    assert.equal(writes[0].text, expected, 'only an explicit text state can replace the last known state')
    assert.equal(writes[0].sequence, sequence)
    assert.equal(writes[0].session, component.browser.session)
  }
}
for (const terminal of [{ editConfirmed: true }, { editConfirmed: true, text: '' },
  { editConfirmed: true, contents: '{"value":"literal"}' },
  { editConfirmed: true, text: '[{"text":"literal"}]' }]) {
  const sessionId = 'a'.repeat(32)
  const request = { id: 'integration-request', session: sessionId, kind: 'web_input', text: unicodeText }
  const writes = []
  const component = {
    keyboard: createKeyboardBridgeState(),
    browser: { leaving: false, session: sessionId },
    pageOptions: () => ({ engine: 'chromium' }),
  }
  const player = {
    getKeyboardProfile: () => JSON.stringify({ mode: 'global', source: 'learned' }),
    pollKeyboardRequest: () => JSON.stringify(request),
    respondKeyboardRequest: response => { writes.push(response); return true },
  }
  const bridge = new KeyboardBridge(component, player, () => '/tmp/keyboard-fixture', () => true)
  bridge.setup()
  bridge.pollRequest()
  const nativeSession = component.keyboard.session
  const manager = managers.at(-1)
  const uuid = nativeSession.activeUuid
  assert.ok(uuid)
  manager.listener('foreign-uuid', terminal)
  await delay(10)
  assert.equal(writes.length, 0)
  manager.listener(uuid, terminal)
  await delay(10)
  assert.equal(writes.length, 1, 'one public native callback produces one terminal response')
  const expected = terminal.text ?? terminal.contents ?? request.text
  assert.equal(writes[0].text, expected)
  assert.equal(writes[0].sequence, expected === request.text ? 0 : 1)
  assert.equal(writes[0].session, sessionId)
  manager.listener(uuid, terminal)
  await delay(10)
  assert.equal(writes.length, 1, 'duplicate terminals cannot overwrite the completed state')
  bridge.teardown()
  assert.equal(nativeSession.initialText, '')
  assert.deepEqual(manager.closed, [], 'teardown must not re-close an already finished input app')
}
for (const engine of [undefined, 'chromium']) {
  for (const terminal of ['confirm', 'finished']) {
    const { bridge, component } = bridgeFixture()
    delete bridge.finishRequest
    const text = '{"editConfirmed":false,"value":"literal"}'
    component.pageOptions = () => ({ engine })
    component.browser.session = 'b'.repeat(32)
    component.keyboard.activeRequest.session = component.browser.session
    component.keyboard.lastUpdateText = 'before'
    const updates = [], responses = []
    bridge.browserPlayer.updateKeyboardRequest = value => updates.push(value)
    bridge.browserPlayer.respondKeyboardRequest = value => { responses.push(value); return true }
    bridge.onTextareaFinished(JSON.stringify({ value: text }))
    bridge.onTextareaInput({ detail: { value: text } })
    if (terminal === 'confirm') bridge.onTextareaConfirm({ target: { value: text } })
    else bridge.onTextareaFinished(JSON.stringify({ editConfirmed: true, contents: text }))
    assert.equal(updates.length, 1, 'nonterminal full-text decoding must not parse the literal twice')
    assert.equal(updates[0].text, text)
    assert.equal(responses.length, 1)
    assert.equal(responses[0].text, text)
    assert.equal(responses[0].sequence, 1)
    bridge.clearBackendTimers()
  }
}
for (const text of ['123456', '']) {
  const { bridge, completions } = bridgeFixture()
  bridge.onTextareaConfirm({ detail: { value: text } })
  assert.deepEqual(completions, [{ confirmed: true, text }], 'terminal text is authoritative including empty')
}
{
  const { bridge, completions } = bridgeFixture()
  bridge.onTextareaConfirm({})
  assert.equal(completions[0].text, '12345', 'missing terminal text uses last input')
}
{
  const { bridge, completions } = bridgeFixture()
  bridge.onTextareaFinished({ editConfirmed: true, text: '123456' })
  assert.equal(completions[0].text, '123456')
}
{
  let confirmed = ''
  let cancelled = 0
  const session = new KeyboardSession({ onConfirm: text => { confirmed = text; session.close() }, onCancel: () => cancelled++ })
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ closeDelayMs: 30 })
  manager.listener(uuid, { text: 'partial' })
  await delay(10)
  assert.equal(cancelled, 0, 'nonterminal event cannot cancel global session')
  manager.listener(uuid, { editConfirmed: true, text: 'complete' })
  await delay(10)
  assert.equal(confirmed, 'complete')
  assert.deepEqual(manager.closed, [], 'reentrant bridge.close cannot close a naturally finished input app')
  await delay(40)
  assert.deepEqual(manager.closed, [])
  session.unmount()
  assert.deepEqual(manager.closed, [], 'unmount must not close a retired native UUID')
  const next = new KeyboardSession()
  next.mount()
  assert.notEqual(managers.at(-1), manager, 'native keyboard object belongs to page/session')
  next.unmount()
}
{
  const { bridge, component } = bridgeFixture()
  component.keyboard.activeBackend = 'global'
  component.keyboard.session = { open: () => 'accepted-uuid', isActive: () => false }
  const evidence = []
  bridge.markBackendSuccess = (backend, reason) => evidence.push(reason)
  bridge.openGlobal(component.keyboard.activeRequest)
  assert.deepEqual(evidence, [], 'a UUID alone is not evidence of keyboard visibility')
  assert.equal(component.keyboard.probeTimer, null, 'silent legacy IMEs must not be closed while typing')
  bridge.clearBackendTimers()
}
{
  let session
  session = new KeyboardSession({ onConfirm: () => session.unmount() })
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ closeDelayMs: 30 })
  session.finish('done')
  await delay(40)
  assert.deepEqual(manager.closed, [uuid], 'reentrant unload flushes pending close exactly once')
}
{
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ closeDelayMs: 30 })
  session.close()
  session.close()
  assert.deepEqual(manager.closed, [], 'external completion must not synchronously close a native IME')
  await delay(40)
  assert.deepEqual(manager.closed, [uuid], 'one deferred close per UUID')
  session.unmount()
  assert.deepEqual(manager.closed, [uuid], 'unmount cannot repeat completed external close')
}
{
  const session = new KeyboardSession()
  session.mount()
  const manager = managers.at(-1)
  const uuid = session.open({ closeDelayMs: 300 })
  session.close()
  session.unmount()
  assert.deepEqual(manager.closed, [uuid], 'destroy flushes a pending external close immediately')
  await delay(310)
  assert.deepEqual(manager.closed, [uuid], 'destroy cancels the obsolete close timer')
}
delete globalThis.__keyboardFixtureGlobal
{
  const {bridge,component}=bridgeFixture()
  component.keyboard.textareaVisible=true
  component.keyboard.textareaFocused=true
  let blurred=0
  component.$refs={keyboardTextarea:{blur(){
    assert.equal(component.keyboard.textareaVisible,true,'release native focus before removing the component')
    blurred++
  }}}
  bridge.closeTextarea()
  bridge.closeTextarea()
  assert.equal(blurred,1,'hidden component cannot be blurred repeatedly')
  assert.equal(component.keyboard.textareaVisible,false)
}
console.log('keyboard state fixtures passed: terminal text, empty, nonterminal, close ownership, backend evidence')

{
  const {bridge,component}=bridgeFixture()
  component.pageOptions=()=>({engine:'chromium'})
  Object.assign(component.keyboard,{phase:'idle',activeRequest:null,session:{}})
  component.browser.session='a'.repeat(32)
  const opened=[]
  let request={id:'host-request',session:'b'.repeat(32),text:''}
  bridge.browserPlayer.pollKeyboardRequest=()=>JSON.stringify(request)
  bridge.openBackend=(value)=>opened.push(value)
  bridge.pollRequest()
  assert.equal(opened.length,0,'old native session must not open the system keyboard')
  component.browser.session=''
  request.session='a'.repeat(32)
  bridge.pollRequest()
  assert.equal(opened.length,0,'host readiness must establish a session before opening input')
  component.browser.session=request.session
  bridge.pollRequest()
  assert.equal(opened.length,1,'matching browser session can open input')
}
{
  const {bridge,component}=bridgeFixture()
  component.pageOptions=()=>({engine:'chromium'})
  component.browser.session='a'.repeat(32)
  component.keyboard.activeRequest.session=component.browser.session
  const acknowledged=[];const resets=[]
  let completion={id:'request-1',status:'confirmed',session:'b'.repeat(32)}
  bridge.browserPlayer.pollKeyboardCompletion=()=>JSON.stringify(completion)
  bridge.browserPlayer.ackKeyboardCompletion=value=>acknowledged.push(value.id)
  bridge.resetActiveRequest=reason=>resets.push(reason)
  bridge.pollCompletion()
  assert.deepEqual(acknowledged,[],'foreign terminal must remain unacknowledged')
  assert.deepEqual(resets,[],'foreign terminal cannot close current keyboard')
  delete completion.session
  bridge.pollCompletion()
  assert.deepEqual(resets,[],'Chromium terminal requires an explicit host session')
  completion.session=component.browser.session
  bridge.pollCompletion()
  assert.deepEqual(acknowledged,['request-1'])
  assert.deepEqual(resets,['native confirmed'])
}
{
  const {bridge,component}=bridgeFixture()
  component.pageOptions=()=>({engine:'chromium'})
  component.browser.session='a'.repeat(32)
  component.keyboard.activeRequest.session=component.browser.session
  const writes=[]
  bridge.browserPlayer.updateKeyboardRequest=value=>writes.push(value)
  bridge.browserPlayer.respondKeyboardRequest=value=>{writes.push(value);return true}
  bridge.updateRequest('',3)
  assert.equal(bridge.writeResponse(true,'final'),true)
  assert.deepEqual(writes.map(value=>value.session),[component.browser.session,component.browser.session],
    'incremental and final replies carry the originating browser session')
  component.browser.session='b'.repeat(32)
  bridge.updateRequest('stale',4)
  assert.equal(bridge.writeResponse(false,''),false)
  assert.equal(writes.length,2,'an old request cannot write into a replacement browser session')
}

for (const engine of [undefined, 'chromium']) {
  for (const failure of ['throw', 'false']) {
    test(`incremental ${engine} retries an empty state after native ${failure}`, () => withWriteTimers(() => {
      const { bridge, component } = bridgeFixture()
      component.pageOptions = () => ({ engine })
      component.browser.session = 'a'.repeat(32)
      component.keyboard.activeRequest.session = component.browser.session
      component.keyboard.lastUpdateText = 'before'
      const writes = []
      bridge.browserPlayer.updateKeyboardRequest = value => {
        writes.push(value)
        if (writes.length === 1) {
          if (failure === 'throw') throw new Error('fixture temporary update IO failure')
          return false
        }
        return true
      }
      bridge.onTextareaInput({ detail: { value: '' } })
      const retry = component.keyboard.updateRetryTimer
      assert.ok(retry, 'a failed incremental state must remain scheduled, not silently dropped')
      assert.equal(retry.milliseconds, 50)
      bridge.onTextareaInput({ value: '' })
      assert.equal(writes.length, 1, 'duplicate component events share the same pending retry')
      retry.callback()
      assert.deepEqual(writes.map(value => [value.text, value.sequence, value.session]),
        [['', 1, component.browser.session], ['', 1, component.browser.session]])
      assert.equal(component.keyboard.pendingUpdate, null)
      assert.equal(component.keyboard.updateRetryTimer, null)
      assert.equal(component.keyboard.updateRetryAttempt, 0)
      assert.equal(component.keyboard.phase, 'active')
      bridge.clearBackendTimers()
    }))
  }
}
test('incremental retries coalesce to the latest state and reject a late old timer', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.keyboard.lastUpdateText = 'before'
  const writes = []
  let recovered = false
  bridge.browserPlayer.updateKeyboardRequest = value => { writes.push(value); return recovered }
  bridge.onTextareaInput({ value: 'first' })
  const old = component.keyboard.updateRetryTimer
  bridge.onTextareaInput({ value: '' })
  const latest = component.keyboard.updateRetryTimer
  assert.ok(old && latest && old !== latest)
  assert.equal(old.cancelled, true)
  recovered = true
  old.callback()  // A callback already posted by the framework is still obsolete.
  assert.equal(writes.length, 2)
  assert.equal(component.keyboard.updateRetryTimer, latest)
  latest.callback()
  assert.deepEqual(writes.map(value => [value.text, value.sequence]), [['first', 1], ['', 2], ['', 2]])
  assert.equal(component.keyboard.pendingUpdate, null)
  bridge.clearBackendTimers()
}))
test('incremental retry IO remains bounded without cancelling the keyboard', () => withWriteTimers(() => {
  const { bridge, component, completions } = bridgeFixture()
  let calls = 0
  bridge.browserPlayer.updateKeyboardRequest = () => { calls += 1; return false }
  bridge.onTextareaInput({ value: 'new' })
  const waits = []
  while (component.keyboard.updateRetryTimer && waits.length < 10) {
    const timer = component.keyboard.updateRetryTimer
    waits.push(timer.milliseconds)
    timer.callback()
  }
  assert.deepEqual(waits, [50, 200, 750])
  assert.equal(calls, 4)
  assert.equal(component.keyboard.pendingUpdate, null)
  assert.equal(component.keyboard.updateRetryTimer, null)
  assert.equal(component.keyboard.phase, 'active')
  assert.deepEqual(completions, [])
  bridge.clearBackendTimers()
}))
for (const finish of ['confirm', 'teardown']) {
  test(`${finish} supersedes unsent updates without a late write`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    delete bridge.finishRequest
    const updates = [], responses = []
    bridge.browserPlayer.updateKeyboardRequest = value => { updates.push(value); return false }
    bridge.browserPlayer.respondKeyboardRequest = value => { responses.push(value); return true }
    bridge.onTextareaInput({ value: 'intermediate' })
    const old = component.keyboard.updateRetryTimer
    assert.ok(old)
    if (finish === 'confirm') bridge.onTextareaConfirm({ value: 'final' })
    else bridge.teardown()
    old.callback()
    assert.equal(updates.length, 1)
    assert.equal(responses.length, 1)
    assert.equal(responses[0].confirmed, finish === 'confirm')
    assert.equal(responses[0].text, finish === 'confirm' ? 'final' : '')
    assert.equal(component.keyboard.pendingUpdate, null)
    assert.equal(component.keyboard.updateRetryTimer, null)
    bridge.clearBackendTimers()
    bridge.clearResponseRetryTimer()
  }))
}
test('incremental callback cannot erase a replacement request timer', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  const updates = []
  bridge.browserPlayer.updateKeyboardRequest = value => { updates.push(value); return false }
  bridge.onTextareaInput({ value: 'obsolete' })
  const old = component.keyboard.updateRetryTimer
  assert.ok(old)
  bridge.resetActiveRequest('fixture replacement', false)
  Object.assign(component.keyboard, {
    activeRequest: { id: 'replacement', session: component.browser.session }, activeBackend: 'textarea', phase: 'active',
  })
  bridge.onTextareaInput({ value: 'current' })
  const current = component.keyboard.updateRetryTimer
  old.callback()
  assert.equal(updates.length, 2)
  assert.equal(component.keyboard.updateRetryTimer, current)
  assert.equal(component.keyboard.pendingUpdate.request, component.keyboard.activeRequest)
  bridge.clearBackendTimers()
}))
for (const oldResult of ['true', 'false', 'throw']) {
  test(`old terminal ${oldResult} after reentry cannot modify the replacement write`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    delete bridge.finishRequest
    const writes = []
    let replacementTimer
    bridge.browserPlayer.respondKeyboardRequest = value => {
      writes.push(value)
      if (writes.length > 1) return false
      bridge.resetActiveRequest('fixture native replacement', false)
      Object.assign(component.keyboard, {
        activeRequest: { id: 'replacement', session: component.browser.session }, activeBackend: 'textarea', phase: 'active',
      })
      bridge.finishRequest(true, 'replacement final')
      replacementTimer = component.keyboard.responseRetryTimer
      if (oldResult === 'throw') throw new Error('fixture obsolete native return')
      return oldResult === 'true'
    }
    bridge.finishRequest(true, 'obsolete final')
    assert.equal(component.keyboard.activeRequest.id, 'replacement')
    assert.equal(component.keyboard.phase, 'responding')
    assert.equal(component.keyboard.pendingResponse.text, 'replacement final')
    assert.equal(component.keyboard.responseRetryTimer, replacementTimer)
    assert.equal(component.keyboard.responseRetryAttempt, 1)
    assert.equal(writes.length, 2)
    bridge.clearBackendTimers()
    bridge.clearResponseRetryTimer()
  }))
}
test('a late terminal retry cannot consume a replacement retry timer', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  delete bridge.finishRequest
  const writes = []
  bridge.browserPlayer.respondKeyboardRequest = value => { writes.push(value); return false }
  bridge.finishRequest(true, 'obsolete final')
  const old = component.keyboard.responseRetryTimer
  bridge.resetActiveRequest('fixture terminal replacement', false)
  Object.assign(component.keyboard, {
    activeRequest: { id: 'replacement', session: component.browser.session }, activeBackend: 'textarea', phase: 'active',
  })
  bridge.finishRequest(true, 'replacement final')
  const current = component.keyboard.responseRetryTimer
  old.callback()
  assert.equal(writes.length, 2)
  assert.equal(component.keyboard.responseRetryTimer, current)
  assert.equal(component.keyboard.responseRetryAttempt, 1)
  bridge.clearBackendTimers()
  bridge.clearResponseRetryTimer()
}))
for (const oldResult of ['true', 'false', 'throw']) {
  test(`old incremental ${oldResult} cannot erase a reentrant latest state`, () => withWriteTimers(() => {
    const { bridge, component } = bridgeFixture()
    const writes = []
    let latest
    bridge.browserPlayer.updateKeyboardRequest = value => {
      writes.push(value)
      if (writes.length > 1) return false
      bridge.onTextareaInput({ value: 'latest' })
      latest = component.keyboard.updateRetryTimer
      if (oldResult === 'throw') throw new Error('fixture obsolete update return')
      return oldResult === 'true'
    }
    bridge.onTextareaInput({ value: 'obsolete' })
    assert.equal(writes.length, 2)
    assert.equal(component.keyboard.updateRetryTimer, latest)
    assert.equal(component.keyboard.pendingUpdate.text, 'latest')
    assert.equal(component.keyboard.pendingUpdate.sequence, 2)
    assert.equal(component.keyboard.updateRetryAttempt, 1)
    bridge.clearBackendTimers()
  }))
}
test('a browser-session change cancels incremental retry ownership', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  component.pageOptions = () => ({ engine: 'chromium' })
  component.browser.session = 'a'.repeat(32)
  component.keyboard.activeRequest.session = component.browser.session
  let calls = 0
  bridge.browserPlayer.updateKeyboardRequest = () => { calls += 1; return false }
  bridge.onTextareaInput({ value: 'unsent' })
  const old = component.keyboard.updateRetryTimer
  component.browser.session = 'b'.repeat(32)
  old.callback()
  assert.equal(calls, 1)
  assert.equal(component.keyboard.pendingUpdate, null)
  assert.equal(component.keyboard.updateRetryTimer, null)
  assert.equal(component.keyboard.phase, 'active', 'a stale write does not end a keyboard session')
  bridge.clearBackendTimers()
}))
test('terminal failure remains bounded and remembers its completed request', () => withWriteTimers(() => {
  const { bridge, component } = bridgeFixture()
  delete bridge.finishRequest
  let calls = 0
  bridge.browserPlayer.respondKeyboardRequest = () => { calls += 1; return false }
  bridge.finishRequest(true, 'final')
  const waits = []
  while (component.keyboard.responseRetryTimer && waits.length < 10) {
    const timer = component.keyboard.responseRetryTimer
    waits.push(timer.milliseconds)
    timer.callback()
  }
  assert.deepEqual(waits, [100, 250, 500, 1000, 1500, 2000, 2500])
  assert.equal(calls, 8)
  assert.equal(component.keyboard.phase, 'idle')
  assert.equal(component.keyboard.activeRequest, null)
  assert.ok(component.keyboard.completedRequestIds['request-1'] > Date.now())
  assert.equal(component.keyboard.pendingResponse, null)
  assert.equal(component.keyboard.responseRetryTimer, null)
}))
test('healthy incremental and final writes schedule no retry timers', () => withWriteTimers(timers => {
  const { bridge, component } = bridgeFixture()
  delete bridge.finishRequest
  const writes = []
  bridge.browserPlayer.updateKeyboardRequest = value => { writes.push(value); return true }
  bridge.browserPlayer.respondKeyboardRequest = value => { writes.push(value); return true }
  bridge.onTextareaInput({ value: 'complete' })
  bridge.onTextareaConfirm({ value: 'complete' })
  assert.equal(writes.length, 2)
  assert.equal(timers.length, 0)
  assert.equal(component.keyboard.pendingUpdate, null)
  assert.equal(component.keyboard.pendingResponse, null)
  assert.equal(component.keyboard.phase, 'responding')
  bridge.clearBackendTimers()
}))

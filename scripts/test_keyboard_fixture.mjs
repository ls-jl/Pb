import { bridgeFixture as baseFixture } from './keyboard_test_support.mjs'

export { KeyboardSession, KeyboardBridge, createKeyboardBridgeState, managers, withWriteTimers } from './keyboard_test_support.mjs'

export function bridgeFixture() {
  const fixture = baseFixture()
  fixture.component.browser.session = 'a'.repeat(32)
  fixture.component.keyboard.activeRequest.session = fixture.component.browser.session
  return fixture
}

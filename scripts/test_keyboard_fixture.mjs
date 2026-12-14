// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import { bridgeFixture as baseFixture } from './keyboard_test_support.mjs'

export { KeyboardSession, KeyboardBridge, createKeyboardBridgeState, managers, withWriteTimers } from './keyboard_test_support.mjs'

export function bridgeFixture() {
  const fixture = baseFixture()
  fixture.component.browser.session = 'a'.repeat(32)
  fixture.component.keyboard.activeRequest.session = fixture.component.browser.session
  return fixture
}

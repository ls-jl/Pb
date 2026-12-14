// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Exercise the extracted production reply/privacy branches with fake platform
// objects. The ARM64 engine build separately checks Chromium's actual APIs.
#include "pen_pinyin_engine.h"
#include "pen_keyboard_emoji.h"
#include "pen_keyboard_performance.h"
#include <memory>
#include <cassert>
#include <cstdint>
#include <string>
#include <utility>

namespace ui {
enum { TEXT_INPUT_TYPE_TEXT, TEXT_INPUT_TYPE_PASSWORD, TEXT_INPUT_TYPE_NUMBER,
       TEXT_INPUT_TYPE_TELEPHONE };
enum { TEXT_INPUT_MODE_DEFAULT, TEXT_INPUT_MODE_NUMERIC, TEXT_INPUT_MODE_DECIMAL,
       TEXT_INPUT_MODE_TEL };
enum { TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD = 1 << 12,
       TEXT_INPUT_FLAG_HAS_BEEN_CUSTOM_PASSWORD = 1 << 14 };
struct TextInputClient {
  int type = TEXT_INPUT_TYPE_TEXT, flags = 0, mode = TEXT_INPUT_MODE_DEFAULT;
  int GetTextInputType() const { return type; }
  int GetTextInputFlags() const { return flags; }
  int GetTextInputMode() const { return mode; }
};
}  // namespace ui

namespace pen {
class NativeKeyboard {
 public:
  void LocalQueryReady(uint64_t job, std::string request, uint64_t revision,
                       PinyinEngine::Result result);
  void RunLocalQuery() { ++queries; local_query_busy_ = true; local_query_pending_ = false; }
  bool RefreshLocalPrivacy() { return true; }
  bool ConsumeLocalDefault(uint64_t) { return false; } // No accept action in this fixture.
  void RefreshLocalState(bool) { ++refreshes; }
  uint64_t local_query_job_ = 3, local_revision_ = 9;
  std::unique_ptr<KeyboardPerformance> performance_;
  uint64_t query_started_us_=0;
  bool local_query_busy_ = true, local_open_ = true;
  bool local_query_pending_ = true, local_candidates_dirty_ = false;
  std::string id_ = "current", local_preedit_ = "n";
  PinyinEngine::Result local_candidates_;
  std::u16string local_status_;
  int queries = 0, refreshes = 0;
};
#include "local-keyboard-controller.inc"
}  // namespace pen

int main() {
  ui::TextInputClient client;
  assert(!pen::Sensitive(&client));
  assert(pen::EmojiAllowed(&client));
  client.type = ui::TEXT_INPUT_TYPE_PASSWORD;
  assert(pen::Sensitive(&client));
  client.type = ui::TEXT_INPUT_TYPE_TEXT;
  for (int flag : {ui::TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD,
                   ui::TEXT_INPUT_FLAG_HAS_BEEN_CUSTOM_PASSWORD}) {
    client.flags = flag;
    assert(pen::Sensitive(&client)); // Revealed/custom password stays private.
    assert(!pen::EmojiAllowed(&client));
  }
  client.flags = pen::kPenOneTimeCodeFlag;
  assert(!pen::EmojiAllowed(&client));
  client.flags = 0;
  for (int mode:{ui::TEXT_INPUT_MODE_NUMERIC, ui::TEXT_INPUT_MODE_DECIMAL, ui::TEXT_INPUT_MODE_TEL}) {
    client.mode=mode;
    assert(!pen::EmojiAllowed(&client));
  }
  client.mode=ui::TEXT_INPUT_MODE_DEFAULT;
  for (int type:{ui::TEXT_INPUT_TYPE_NUMBER, ui::TEXT_INPUT_TYPE_TELEPHONE}) {
    client.type=type;
    assert(!pen::EmojiAllowed(&client));
  }
  pen::PinyinEngine::Result result;
  result.ok = true;
  result.candidates.push_back({"word", "spelling", 1, false});
  for (int stale = 0; stale < 2; ++stale) {
    pen::NativeKeyboard keyboard;
    keyboard.LocalQueryReady(3, stale ? "previous" : "current", stale ? 9 : 8, result);
    assert(keyboard.local_query_busy_ && keyboard.queries == 1 && !keyboard.local_query_pending_);
    assert(keyboard.refreshes == 1 && keyboard.local_candidates_.candidates.empty());
  }
  {
    pen::NativeKeyboard idle;
    idle.local_query_pending_ = false;
    idle.LocalQueryReady(3, "previous", 9, result);
    assert(!idle.local_query_busy_ && idle.queries == 0 && idle.refreshes == 1);
    assert(idle.local_candidates_.candidates.empty());
  }
  pen::NativeKeyboard keyboard;
  keyboard.LocalQueryReady(2, "current", 9, result);
  assert(keyboard.local_query_busy_ && keyboard.queries == 0 && keyboard.refreshes == 0);
  keyboard.LocalQueryReady(3, "current", 9, result);
  assert(!keyboard.local_query_busy_ && keyboard.queries == 0 && keyboard.refreshes == 1);
  assert(!keyboard.local_query_pending_ && keyboard.local_candidates_dirty_);
  assert(keyboard.local_candidates_.ok && keyboard.local_candidates_.candidates.size() == 1);
  keyboard.local_open_ = false;
  keyboard.local_query_busy_ = true;
  keyboard.LocalQueryReady(3, "current", 9, {});
  assert(!keyboard.local_query_busy_ && keyboard.refreshes == 1 && keyboard.queries == 0);
  assert(!keyboard.local_query_pending_);
}

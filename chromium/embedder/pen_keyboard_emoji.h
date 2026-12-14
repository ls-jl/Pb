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
#ifndef PEN_BROWSER_KEYBOARD_EMOJI_H_
#define PEN_BROWSER_KEYBOARD_EMOJI_H_
#include <array>
#include <string_view>
namespace pen {
// Mirrored by the pinned Blink TextInputFlags patch. The existing integer
// transport does not need another IPC field to carry this editing hint.
inline constexpr int kPenOneTimeCodeFlag = 1 << 15;
inline constexpr std::array<std::array<std::u16string_view,12>,4> kKeyboardEmoji = {{
    {u"\U0001f600",u"\U0001f602",u"\U0001f970",u"\U0001f60d",u"\U0001f60e",u"\U0001f914",
     u"\U0001f62d",u"\U0001f609",u"\U0001f973",u"\U0001f643",u"\U0001f610",u"\U0001f60a"},
    {u"\U0001f44d",u"\U0001f44d\U0001f3fd",u"\U0001f44f",u"\U0001f64f",u"\u270c\ufe0f",u"\U0001f44b",
     u"\U0001f4aa",u"\U0001f91d",u"\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466",
     u"\U0001f469\u200d\U0001f4bb",u"\U0001f44c",u"\U0001f91e"},
    {u"\u2764\ufe0f",u"\u2728",u"\U0001f389",u"\U0001f381",u"\U0001f31f",u"\U0001f525",
     u"\u2615",u"\U0001f382",u"\U0001f3b5",u"\U0001f4a1",u"\u2705",u"\U0001f4af"},
    {u"\U0001f30d",u"\U0001f308",u"\u2600\ufe0f",u"\U0001f319",u"\u2744\ufe0f",u"\U0001f33b",
     u"\U0001f1e8\U0001f1f3",u"\U0001f1fa\U0001f1f8",u"\U0001f1ec\U0001f1e7",
     u"\U0001f1ef\U0001f1f5",u"\U0001f1ea\U0001f1fa",u"\U0001f3f3\ufe0f\u200d\U0001f308"},
}};
inline std::u16string_view KeyboardEmoji(size_t index) {
  constexpr size_t count=kKeyboardEmoji[0].size();
  return index<kKeyboardEmoji.size()*count?kKeyboardEmoji[index/count][index%count]:u"";
}
}  // namespace pen
#endif

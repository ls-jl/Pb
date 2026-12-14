// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main: key_inset, main: physical_size, main: logical_size
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_local_keyboard_layout.h"
#ifdef PEN_REFERENCE_LAYOUT
#include "pen_local_keyboard_surface.h"
#endif
#include <codecvt>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <locale>

void Rect(pen::LocalKeyboardRect r) {
  std::cout << '[' << r.x << ',' << r.y << ',' << r.width << ',' << r.height << ']';
}
int main(int argc, char** argv) {
  if (argc < 3 || argc > 14) return 2;
  const int width = std::atoi(argv[1]), height = std::atoi(argv[2]);
  if (width < 1 || height < 1 || width > 2000 || height > 2000) return 2;
  const int layout = argc > 3 ? std::atoi(argv[3]) : 0;
  const int page = argc > 4 ? std::atoi(argv[4]) : 0;
  if (layout < 0 || layout > 2 || page < 0 || page > 2) return 2;
  std::wstring_convert<std::codecvt_utf8_utf16<char16_t>, char16_t> utf8;
#ifdef PEN_REFERENCE_LAYOUT
  // width height layout page composing popup password portrait expanded count
  const bool composing = argc > 5 && std::atoi(argv[5]);
  const int popup = argc > 6 ? std::atoi(argv[6]) : 0;
  const bool password = argc > 7 && std::atoi(argv[7]);
  const bool portrait_toggle = argc > 8 && std::atoi(argv[8]);
  const bool requested_expansion = argc > 9 && std::atoi(argv[9]);
  const int candidate_count = argc > 10 ? std::atoi(argv[10]) : 10;
  const bool rounded=argc>11 && std::atoi(argv[11]);
  const bool emoji=argc>12 && std::atoi(argv[12]) && !password;
  const std::string browser_mode=argc>13?argv[13]:"native";
  if (candidate_count < 0 || candidate_count > 10) return 2;
  const bool can_expand = pen::LocalKeyboardCanExpand(layout, page, password,
      composing ? u"ni" : u"", static_cast<size_t>(candidate_count));
  const bool candidates_expanded = can_expand && requested_expansion;
  const auto surface = pen::LocalKeyboardPresentation(width,height,portrait_toggle,false,false,browser_mode);
  if (popup < 0 || popup > 2) return 2;
  const auto g = pen::LocalKeyboardBounds(surface.width, surface.height, layout, page,
                                         can_expand, password, candidates_expanded, rounded);
  const auto rows = pen::LocalKeyboardKeys(layout, page, false, password);
#else
  const auto g = pen::LocalKeyboardBounds(width, height, layout, page);
  const auto rows = pen::LocalKeyboardKeys(layout, page, false);
#endif
  std::cout << "{\"preview\":"; Rect(g.preview);
  std::cout << ",\"candidates\":"; Rect(g.candidates);
  std::cout << ",\"keys\":[";
  size_t i = 0;
  for (const auto& row : rows)
    for (const auto& key : row) {
      if (i) std::cout << ',';
      std::cout << "{\"action\":" << std::quoted(key.action)
                << ",\"label\":" << std::quoted(utf8.to_bytes(key.label)) << ",\"rect\":";
      Rect(g.keys[i++]); std::cout << '}';
    }
  std::cout << "],\"finish\":[";
  for (size_t j = 0; j < g.finish.size(); ++j) { if (j) std::cout << ','; Rect(g.finish[j]); }
  std::cout << ']';
  std::cout << ",\"key_inset\":"<<g.key_inset;
#ifdef PEN_REFERENCE_LAYOUT
  std::cout << ",\"physical_size\":[" << width << ',' << height << ']';
  std::cout << ",\"logical_size\":[" << surface.width << ',' << surface.height << ']';
  std::cout << ",\"portrait_toggle\":" << (portrait_toggle ? "true" : "false");
  std::cout << ",\"browser_mode\":" << std::quoted(browser_mode);
  std::cout << ",\"rotated\":" << (surface.rotated ? "true" : "false");
  std::cout << ",\"affine\":[";
  for (size_t j = 0; j < surface.affine.size(); ++j) {
    if (j) std::cout << ',';
    std::cout << surface.affine[j];
  }
  std::cout << ']';
  std::cout << ",\"official\":"; Rect(g.official);
  std::cout << ",\"clipboard\":"; Rect(g.clipboard);
  const auto clip=pen::LocalKeyboardClipboardBounds(g,0);
  std::cout << ",\"clipboard_first_row\":";Rect({clip.x+4,clip.y+4,
      std::max(0,clip.width-8),std::clamp(clip.height-8,0,44)});
  const auto preview=pen::LocalKeyboardInset(g.preview,1);
  const int hold_x=g.preview.x+18,hold_y=g.preview.y+std::min(14,g.preview.height/2);
  const auto menu=pen::LocalKeyboardEditMenuBounds(g.safety,preview,hold_x,hold_y,5,false);
  std::cout << ",\"selected_menu_anchor\":["<<hold_x<<','<<hold_y<<']';
  std::cout << ",\"selected_menu_items\":[";
  for(int command=0;command<5;++command) {
    if(command) std::cout << ',';
    Rect(pen::LocalKeyboardCell(menu,command,5,true));
  }
  std::cout << ']';
  std::cout << ",\"can_expand\":" << (can_expand ? "true" : "false");
  std::cout << ",\"candidates_expanded\":" << (candidates_expanded ? "true" : "false");
  std::cout << ",\"candidate_expand\":"; Rect(g.candidate_expand);
  std::cout << ",\"candidate_cells\":[";
  // Illustrative measured widths; the live view uses gfx::GetStringWidth.
  auto measurements = std::vector<int>{36,18,36,72,54,90,18,108,36,72};
  measurements.resize(static_cast<size_t>(candidate_count));
  const auto cells = can_expand ? pen::LocalKeyboardCandidateCells(
      std::max(0, g.candidates.width-2), measurements, candidates_expanded)
      : std::vector<pen::LocalKeyboardRect>();
  for (size_t j = 0; j < cells.size(); ++j) { if (j) std::cout << ','; Rect(cells[j]); }
  std::cout << ']';
  std::cout << ",\"keyboard\":"; Rect(g.keyboard);
  std::cout << ",\"exact\":"; Rect(g.exact);
  std::cout << ",\"preedit\":"; Rect(g.preedit);
  std::cout << ",\"status\":"; Rect(g.status);
  const auto kind = static_cast<pen::LocalKeyboardPopup>(popup);
  const auto popup_bounds = pen::LocalKeyboardPopupBounds(g, kind,emoji);
  std::cout << ",\"popup\":"; Rect(popup_bounds.panel);
  std::cout << ",\"popup_keys\":[";
  const auto popup_keys = pen::LocalKeyboardPopupKeys(kind,false,emoji);
  for (size_t j = 0; j < popup_keys.size(); ++j) {
    if (j) std::cout << ',';
    std::cout << "{\"action\":" << std::quoted(popup_keys[j].action)
              << ",\"label\":" << std::quoted(utf8.to_bytes(popup_keys[j].label))
              << ",\"rect\":";
    Rect(popup_bounds.items[j]); std::cout << '}';
  }
  std::cout << ']';
#endif
  std::cout << "}\n";
}

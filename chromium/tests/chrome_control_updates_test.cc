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
// Production setters are extracted by the runner. Views painting, image
// resolution and animation are boundary counters, not physical UI acceptance.
#include <array>
#include <cassert>
#include <cstdint>

using SkColor = uint32_t;
namespace ui {
struct ImageModel {
  int id = 0;
  friend bool operator==(const ImageModel&, const ImageModel&) = default;
};
}
namespace views {
struct ImageButton {
  enum ButtonState { STATE_NORMAL, STATE_HOVERED, STATE_PRESSED, STATE_DISABLED };
  std::array<ui::ImageModel, 4> images_;
  unsigned paints = 0, image_updates = 0, hover_updates = 0;
  void SchedulePaint() { ++paints; }
  void SetImageModel(ButtonState state, const ui::ImageModel& image) {
    ++image_updates;
    if (state == STATE_HOVERED) ++hover_updates;
    images_[state] = image;
    SchedulePaint();
  }
};
}
namespace pen {
struct ToolButton : views::ImageButton {
  enum Shape { kImage, kMore, kCount };
  Shape shape_ = kImage;
  SkColor color_ = 0;
  int count_ = 0;
  void SetShape(Shape, SkColor, int = 0);
  void SetImageModel(ButtonState, const ui::ImageModel&);
};
PRODUCTION_METHODS
}
int main() {
  pen::ToolButton button;
  button.SetShape(pen::ToolButton::kCount, 0xffffff, 42);
  button.SetImageModel(button.STATE_NORMAL, {1});
  button.SetImageModel(button.STATE_DISABLED, {2});
  assert(button.paints == 3);
  for (int i = 0; i < 100; ++i) {
    button.SetShape(pen::ToolButton::kCount, 0xffffff, 42);
    button.SetImageModel(button.STATE_NORMAL, {1});
    button.SetImageModel(button.STATE_DISABLED, {2});
  }
  assert(button.paints == 3 && button.image_updates == 2);
  button.SetShape(pen::ToolButton::kCount, 0xffffff, 43);
  button.SetShape(pen::ToolButton::kCount, 0, 43);
  button.SetShape(pen::ToolButton::kMore, 0, 43);
  button.SetImageModel(button.STATE_NORMAL, {2});
  button.SetImageModel(button.STATE_DISABLED, {1});
  assert(button.paints == 8);
  // These updates have base-class animation/state side effects, even if equal.
  button.SetImageModel(button.STATE_HOVERED, {});
  button.SetImageModel(button.STATE_HOVERED, {});
  button.SetImageModel(button.STATE_PRESSED, {3});
  button.SetImageModel(button.STATE_PRESSED, {3});
  assert(button.hover_updates == 2 && button.paints == 12);
}

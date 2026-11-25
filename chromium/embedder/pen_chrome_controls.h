// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_CHROME_CONTROLS_H_
#define PEN_BROWSER_CHROME_CONTROLS_H_
#include "ui/views/controls/button/image_button.h"
#include "base/functional/callback.h"
namespace views { class Label; class MdTextButton; class ProgressBar; class Textfield; class View; }
namespace pen {
SkColor ChromeOutlineColor(bool dark);
void StyleChromeTextfield(views::Textfield* field, bool dark);
void StyleAddressCapsule(views::View* surface, bool dark);
void StyleChromeAction(views::MdTextButton* button);
void StylePageProgress(views::ProgressBar* progress);
class PermissionStatusButton final : public views::Button {
  METADATA_HEADER(PermissionStatusButton, views::Button)
 public:
  explicit PermissionStatusButton(PressedCallback);
  ~PermissionStatusButton() override;
  void SetStatus(std::u16string origin, std::u16string summary,
      std::u16string detail, bool dark, bool active, bool alert);
  bool expanded() const { return !summary_.empty(); }
 protected:
  void PaintButtonContents(gfx::Canvas*) override;
 private:
  std::u16string origin_, summary_;
  bool dark_ = false, active_ = false, alert_ = false;
};
class ToolButton final : public views::ImageButton {
  METADATA_HEADER(ToolButton, views::ImageButton)
 public:
  enum Shape { kImage, kMore, kPower, kCount };
  explicit ToolButton(PressedCallback);
  ~ToolButton() override;
  void SetShape(Shape shape, SkColor color, int count = 0);
  void SetImageModel(ButtonState, const ui::ImageModel&) override;
 protected:
  void PaintButtonContents(gfx::Canvas*) override;
 private:
  Shape shape_ = kImage;
  SkColor color_ = SK_ColorBLACK;
  int count_ = 0;
};
class RecoveryView final : public views::View {
  METADATA_HEADER(RecoveryView, views::View)
 public:
  RecoveryView(bool dark,std::u16string title,std::u16string message,
      std::u16string retry,std::u16string home,
      base::RepeatingClosure retry_action,base::RepeatingClosure home_action);
  ~RecoveryView() override;
 protected:
  void Layout(PassKey) override;
  void VisibilityChanged(views::View*,bool) override;
 private:
  raw_ptr<views::Label> title_;
  raw_ptr<views::Label> message_;
  raw_ptr<views::MdTextButton> retry_;
  raw_ptr<views::MdTextButton> home_;
  gfx::Size logged_size_;
};
}  // namespace pen
#endif

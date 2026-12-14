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
#ifndef PEN_BROWSER_CHROME_CONTROLS_H_
#define PEN_BROWSER_CHROME_CONTROLS_H_
#include "ui/views/controls/button/image_button.h"
#include "base/functional/callback.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/gfx/font_list.h"
namespace views { class Label; class MdTextButton; class ProgressBar; class Textfield; }
namespace pen {
SkColor ChromeOutlineColor(bool dark);
void StyleChromeTextfield(views::Textfield* field, bool dark);
void StyleChromeAction(views::MdTextButton* button);
void StylePageProgress(views::ProgressBar* progress);
void StyleCapsuleSurface(views::View* view, bool dark, bool glass = true);
// Native panel controls (tabs, edit panel, dialogs, diagnostics confirm) in
// the chrome palette at the Pen UI scale, with the internal pages' roles:
// a card row, the main (accent) button, a destructive button and a quiet
// text button. kChoice: a neutral pill of the same weight as its neighbor,
// for decisions where neither answer should be favored (capture consent).
enum class ChromeButtonRole { kRow, kPrimary, kDanger, kQuiet, kChoice };
gfx::FontList ChromeFont(double scale, int pixels, bool bold = false);
void SetChromeButtonFont(views::MdTextButton* button, const gfx::FontList& font);
void StyleChromeButton(views::MdTextButton* button, bool dark, double scale, ChromeButtonRole role);
// Panel/dialog text input: card fill, accent outline, scaled text and inset.
void StyleChromeEditor(views::Textfield* field, bool dark, double scale);
struct CapsuleAddressMetrics { int domain, body, scheme, compact_domain; };
class CapsuleAddressField final : public views::Textfield {
  METADATA_HEADER(CapsuleAddressField, views::Textfield)
 public:
  explicit CapsuleAddressField(base::RepeatingClosure expand,int navigation_height=40);
  ~CapsuleAddressField() override;
  CapsuleAddressMetrics MeasureAddress();
  void SetNavigationHeight(int);
  void SetPresentation(bool dark, double progress, double optional, bool scheme, bool editable);
  void SetSecurityWarning(bool value) {
    if (warning_!=value) { warning_=value;SchedulePaint(); }
  }
  // Internal pages: shown instead of the address while the field is not
  // being edited (the text stays the pb:// route). Empty for web pages.
  void SetDisplayTitle(std::u16string title) {
    if (display_title_!=title) { display_title_=std::move(title);domain_.clear();SchedulePaint(); }
  }
  bool OnMousePressed(const ui::MouseEvent&) override;
  bool OnMouseDragged(const ui::MouseEvent&) override;
  void OnMouseReleased(const ui::MouseEvent&) override;
  void OnMouseCaptureLost() override;
  void OnGestureEvent(ui::GestureEvent*) override;
  void OnFocus() override;
  void OnPaint(gfx::Canvas*) override;
 private:
  void RefreshAddressParts();
  base::RepeatingClosure expand_;
  int navigation_height_;
  std::u16string measured_, domain_, scheme_, path_, display_title_;
  bool dark_ = false, scheme_allowed_ = true, warning_ = false;
  bool editable_ = false, mouse_expand_only_ = false, gesture_expand_only_ = false;
  double progress_ = 1, optional_ = 0;
};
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
  enum Shape { kImage, kMore, kCount };
  ToolButton(PressedCallback, int navigation_height);
  ~ToolButton() override;
  void SetShape(Shape shape, SkColor color, int count = 0);
  void SetNavigationHeight(int height) { chrome_scale_=height/40.f;SchedulePaint(); }
  void SetPermissionStatus(bool visible, bool active, bool alert);
  void SetImageModel(ButtonState, const ui::ImageModel&) override;
 protected:
  void PaintButtonContents(gfx::Canvas*) override;
 private:
  Shape shape_ = kImage;
  SkColor color_ = SK_ColorBLACK;
  int count_ = 0;
  SkColor permission_color_ = SK_ColorTRANSPARENT;
  float chrome_scale_;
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

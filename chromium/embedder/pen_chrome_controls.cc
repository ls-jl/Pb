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
#include "pen_browser/pen_chrome_controls.h"
#include <cmath>
#include <string>
#include <utility>
#include "pen_browser/pen_ui_geometry.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "pen_browser/pen_capsule.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "ui/events/event.h"
#include "url/gurl.h"
#include "components/vector_icons/vector_icons.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/gfx/canvas.h"
#include "ui/gfx/font_list.h"
#include "ui/gfx/text_utils.h"
#include "ui/gfx/geometry/insets.h"
#include "ui/gfx/geometry/vector2d.h"
#include "ui/gfx/paint_vector_icon.h"
#include "ui/compositor/layer.h"
#include "cc/paint/paint_flags.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/progress_bar.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/view_utils.h"
namespace pen {
namespace {
class CapsuleBackground final : public views::Background {
 public:
  explicit CapsuleBackground(bool dark) : dark_(dark) {}
  void Paint(gfx::Canvas* canvas, views::View* view) const override {
    canvas->DrawColor(SK_ColorTRANSPARENT,SkBlendMode::kSrc);
    cc::PaintFlags flags; flags.setAntiAlias(true);
    const auto bounds = gfx::RectF(view->GetLocalBounds());
    flags.setColor(dark_ ? SkColorSetARGB(CapsuleFillAlpha(true),52,56,62)
                         : SkColorSetARGB(CapsuleFillAlpha(false),255,255,255));
    canvas->DrawRoundRect(bounds, view->height() / 2.f, flags);
    flags.setStyle(cc::PaintFlags::kStroke_Style); flags.setStrokeWidth(1);
    flags.setColor(dark_ ? SkColorSetARGB(61,160,170,185) : SkColorSetARGB(153,187,195,207));
    auto inset = bounds; inset.Inset(.5f);
    canvas->DrawRoundRect(inset, std::max(0.f, view->height()/2.f-.5f), flags);
  }
 private:
  bool dark_;
};
}
void StyleCapsuleSurface(views::View* view, bool dark, bool glass) {
  if (!view->layer()) view->SetPaintToLayer();
  view->layer()->SetFillsBoundsOpaquely(false);
  view->layer()->SetBackgroundBlur(glass ? 14 : 0);
  view->layer()->SetMasksToBounds(true);
  view->SetBackground(glass ? std::make_unique<CapsuleBackground>(dark) : nullptr);
}
namespace {
gfx::FontList AddressFont(int height,int base) {
  return gfx::FontList("sans-serif, "+std::to_string(std::lround(height*base/40.))+"px");
}
}
CapsuleAddressField::CapsuleAddressField(base::RepeatingClosure expand,int navigation_height)
    : expand_(std::move(expand)),navigation_height_(navigation_height) {
  // This field paints only text; an opaque compositor layer otherwise exposes
  // its default black backing before the first content repaint.
  SetPaintToLayer();
  layer()->SetFillsBoundsOpaquely(false);
  SetBackgroundColor(SK_ColorTRANSPARENT);
  SetFontList(AddressFont(navigation_height_,14));
  SetFocusBehavior(FocusBehavior::NEVER);
}
CapsuleAddressField::~CapsuleAddressField() = default;
void CapsuleAddressField::SetNavigationHeight(int height) {
  if(navigation_height_==height)return;
  navigation_height_=height;SetFontList(AddressFont(height,14));SchedulePaint();
}
void CapsuleAddressField::RefreshAddressParts() {
  if (!display_title_.empty()) {
    measured_.clear();scheme_.clear();path_.clear();domain_=display_title_;
    return;
  }
  if ((!HasFocus() && measured_ != GetText()) || domain_.empty()) {
    measured_ = GetText();
    const GURL url(base::UTF16ToUTF8(measured_));
    scheme_.clear();path_.clear();domain_ = measured_;
    if (url.SchemeIsHTTPOrHTTPS() && !url.host().empty()) {
      scheme_ = base::UTF8ToUTF16(url.scheme()) + u"://";
      domain_ = base::UTF8ToUTF16(url.host());
      if (url.has_port()) domain_ += u":" + base::UTF8ToUTF16(url.port());
      path_ = base::UTF8ToUTF16(url.PathForRequest());
      if (url.has_ref()) path_ += u"#" + base::UTF8ToUTF16(url.ref());
    }
  }
}
CapsuleAddressMetrics CapsuleAddressField::MeasureAddress() {
  RefreshAddressParts();
  const auto font=AddressFont(navigation_height_,14);
  return {gfx::GetStringWidth(domain_, font), gfx::GetStringWidth(domain_ + path_, font),
          gfx::GetStringWidth(scheme_, font),
          gfx::GetStringWidth(domain_,AddressFont(navigation_height_,12))};
}
void CapsuleAddressField::SetPresentation(bool dark, double progress, double optional, bool scheme,
    bool editable) {
  if (dark_==dark && progress_==progress && optional_==optional &&
      scheme_allowed_==scheme && editable_==editable) return;
  dark_ = dark; progress_ = progress; optional_ = optional; scheme_allowed_ = scheme;
  if (editable_ != editable) {
    editable_ = editable;
    SetFocusBehavior(editable ? FocusBehavior::ALWAYS : FocusBehavior::NEVER);
  }
  SchedulePaint();
}
bool CapsuleAddressField::OnMousePressed(const ui::MouseEvent& event) {
  mouse_expand_only_ = !editable_;
  return mouse_expand_only_ || views::Textfield::OnMousePressed(event);
}
bool CapsuleAddressField::OnMouseDragged(const ui::MouseEvent& event) {
  return mouse_expand_only_ || !editable_ || views::Textfield::OnMouseDragged(event);
}
void CapsuleAddressField::OnMouseReleased(const ui::MouseEvent& event) {
  if (std::exchange(mouse_expand_only_, false)) {
    if ((event.changed_button_flags() & ui::EF_LEFT_MOUSE_BUTTON) &&
        HitTestPoint(event.location())) expand_.Run();
    return;
  }
  if (editable_) views::Textfield::OnMouseReleased(event);
}
void CapsuleAddressField::OnMouseCaptureLost() {
  if (!std::exchange(mouse_expand_only_, false)) views::Textfield::OnMouseCaptureLost();
}
void CapsuleAddressField::OnGestureEvent(ui::GestureEvent* event) {
  using Type = ui::EventType;
  const auto type = event->type();
  // Latch at touch-down: an animation may finish before the same tap is up.
  if (type == Type::kGestureTapDown) gesture_expand_only_ = !editable_;
  if (!editable_ || gesture_expand_only_) {
    if (type == Type::kGestureTap || type == Type::kGestureEnd)
      gesture_expand_only_ = false;
    if (type == Type::kGestureTap) expand_.Run();
    event->SetHandled(); return;
  }
  views::Textfield::OnGestureEvent(event);
}
void CapsuleAddressField::OnFocus() {
  if (editable_) views::Textfield::OnFocus();
}
void CapsuleAddressField::OnPaint(gfx::Canvas* canvas) {
  canvas->DrawColor(SK_ColorTRANSPARENT,SkBlendMode::kSrc);
  if (HasFocus()) { views::Textfield::OnPaint(canvas); return; }
  RefreshAddressParts();
  const auto color = warning_ ? (dark_ ? SkColorSetRGB(255,180,170) : SkColorSetRGB(159,31,25)) :
      dark_ ? SkColorSetRGB(226,229,234) : SkColorSetRGB(37,41,48);
  auto fit_domain = [&](int size,int padding) {
    gfx::FontList font("sans-serif, " + std::to_string(size) + "px");
    while (font.GetFontSize() > 1 && gfx::GetStringWidth(domain_, font) > std::max(1,width()-padding))
      font = font.DeriveWithSizeDelta(-1);
    return font;
  };
  auto draw = [&](const std::u16string& text, const gfx::FontList& font,
                  int x, int full, int clip, double opacity) {
    if (clip <= 0 || opacity <= 0) return;
    canvas->Save(); canvas->ClipRect(gfx::Rect(x,0,clip,height()));
    canvas->DrawStringRectWithFlags(text, font, SkColorSetA(color, std::lround(255*opacity)),
        gfx::Rect(x,0,std::max(1,full),height()), gfx::Canvas::TEXT_ALIGN_LEFT |
        gfx::Canvas::NO_ELLIPSIS | gfx::Canvas::NO_SUBPIXEL_RENDERING);
    canvas->Restore();
  };
  const double t = std::clamp((progress_-.87)/.13, 0., 1.);
  const double compact = t*t*(3-2*t);
  if (compact>0) {
    const auto small=fit_domain(AddressFont(navigation_height_,12).GetFontSize(),
        2*std::lround(navigation_height_*8/40.));
    const int sw=gfx::GetStringWidth(domain_,small);
    draw(domain_,small,(width()-sw)/2,sw,sw,compact);
    if (compact==1) return;
  }
  const auto large=fit_domain(AddressFont(navigation_height_,14).GetFontSize(),20);
  const int host = gfx::GetStringWidth(domain_, large);
  const int scheme = gfx::GetStringWidth(scheme_, large);
  const int visible_scheme = scheme_allowed_ ? std::lround(scheme*optional_) : 0;
  const int path = gfx::GetStringWidth(path_, large);
  const int visible_path = std::min(path, std::max(0,width()-28-host-visible_scheme));
  int x = (width()-host-visible_scheme-visible_path)/2;
  draw(scheme_,large,x,scheme,visible_scheme,optional_*(1-compact)); x += visible_scheme;
  draw(domain_,large,x,host,host,1-compact); x += host;
  draw(path_,large,x,path,visible_path,1-compact);
}
BEGIN_METADATA(CapsuleAddressField)
END_METADATA
SkColor ChromeOutlineColor(bool dark) {
  // Keep border insets stable without a light outline on dark surfaces.
  return dark ? SK_ColorTRANSPARENT : SkColorSetRGB(218,220,224);
}
void StyleChromeTextfield(views::Textfield* field, bool dark) {
  field->SetBackgroundColor(dark ? SkColorSetRGB(60,64,67) : SK_ColorWHITE);
  field->SetBorder(views::CreateRoundedRectBorder(1, 8, ChromeOutlineColor(dark)));
}
void StyleChromeAction(views::MdTextButton* button) {
  // Cards and dialog containers own the outline, not the platform button theme.
  button->SetStrokeColorOverrideDeprecated(SK_ColorTRANSPARENT);
}
gfx::FontList ChromeFont(double scale, int pixels, bool bold) {
  return gfx::FontList(std::string("sans-serif, ")+(bold ? "Bold " : "")+
                       base::NumberToString(UiDp(pixels,scale))+"px");
}
void SetChromeButtonFont(views::MdTextButton* button, const gfx::FontList& font) {
  // LabelButton's label accessor is protected; use the public child metadata.
  for (const auto& child : button->children()) {
    if (auto* label = views::AsViewClass<views::Label>(child.get())) {
      label->SetFontList(font);
      break;
    }
  }
}
void StyleChromeButton(views::MdTextButton* button, bool dark, double scale, ChromeButtonRole role) {
  const auto c=ChromePalette(dark);
  StyleChromeAction(button);
  SkColor background=c.card, text=c.text;
  switch (role) {
    case ChromeButtonRole::kPrimary: background=c.accent;text=c.on_accent;break;
    case ChromeButtonRole::kDanger: background=c.danger_soft;text=c.danger;break;
    case ChromeButtonRole::kQuiet: background=SK_ColorTRANSPARENT;text=c.muted;break;
    case ChromeButtonRole::kChoice: background=c.page;break;
    case ChromeButtonRole::kRow: break;
  }
  const bool row=role==ChromeButtonRole::kRow;
  button->SetBgColorOverrideDeprecated(background);
  button->SetEnabledTextColors(text);
  button->SetTextColor(views::Button::STATE_DISABLED, c.disabled_text);
  // Rows are cards (radius like the internal pages); buttons are pills.
  button->SetCornerRadius(row ? UiDp(14,scale) : UiTouch(scale)/2);
  button->SetHorizontalAlignment(row ? gfx::ALIGN_LEFT : gfx::ALIGN_CENTER);
  button->SetCustomPadding(gfx::Insets::VH(0,UiDp(16,scale)));
  button->SetMinSize(gfx::Size(0,UiTouch(scale)));
  SetChromeButtonFont(button,ChromeFont(scale,row ? 17 : 16,!row && role!=ChromeButtonRole::kQuiet));
}
void StyleChromeEditor(views::Textfield* field, bool dark, double scale) {
  const auto c=ChromePalette(dark);
  field->SetBackgroundColor(c.card);
  field->SetColor(c.text);
  field->SetFontList(ChromeFont(scale,18));
  field->SetBorder(views::CreatePaddedBorder(
      views::CreateRoundedRectBorder(2,UiDp(12,scale),c.accent),gfx::Insets::VH(0,UiDp(12,scale))));
}
void StylePageProgress(views::ProgressBar* progress) {
  // WebView owns a compositor layer; ordinary View painting stays behind it.
  progress->SetPaintToLayer();
  progress->layer()->SetFillsBoundsOpaquely(false);
  progress->SetCanProcessEventsWithinSubtree(false);
  progress->SetForegroundColor(SkColorSetRGB(26,115,232));
  progress->SetBackgroundColor(SK_ColorTRANSPARENT);
  progress->SetPreferredHeight(kPageProgressHeight);
  progress->SetPreferredCornerRadii(std::nullopt);
  progress->SetVisible(false);
}
PermissionStatusButton::PermissionStatusButton(PressedCallback callback) : views::Button(std::move(callback)) {}
PermissionStatusButton::~PermissionStatusButton() = default;
void PermissionStatusButton::SetStatus(std::u16string origin, std::u16string summary,
    std::u16string detail, bool dark, bool active, bool alert) {
  const bool changed = origin_ != origin || summary_ != summary || dark_ != dark ||
      active_ != active || alert_ != alert;
  origin_=std::move(origin);summary_=std::move(summary);dark_=dark;active_=active;alert_=alert;
  SetAccessibleName(detail);SetTooltipText(detail);
  if (changed) SchedulePaint();
}
void PermissionStatusButton::PaintButtonContents(gfx::Canvas* canvas) {
  cc::PaintFlags flags;flags.setAntiAlias(true);
  flags.setColor(dark_ ? SkColorSetRGB(60,64,67) : SkColorSetRGB(232,240,254));
  if(GetState()==STATE_PRESSED)flags.setColor(dark_ ? SkColorSetRGB(80,84,89) : SkColorSetRGB(210,227,252));
  if(width()>=56 || GetState()==STATE_PRESSED)
    canvas->DrawRoundRect(gfx::RectF(GetLocalBounds()),6,flags);
  SkColor foreground=dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36);
  SkColor status=alert_ ? (dark_ ? SkColorSetRGB(242,139,130) : SkColorSetRGB(179,38,30)) :
      active_ ? (dark_ ? SkColorSetRGB(129,201,149) : SkColorSetRGB(24,128,56)) :
      dark_ ? SkColorSetRGB(138,180,248) : SkColorSetRGB(26,85,173);
  if(!expanded() || width()<56) {
    canvas->DrawImageInt(gfx::CreateVectorIcon(vector_icons::kTuneIcon,20,foreground),width()/2-10,height()/2-10);
    if(active_ || alert_) {
      flags.setColor(status);
      canvas->DrawCircle(gfx::PointF(width()-5,5),3,flags);
    }
    return;
  }
  auto font=gfx::FontList("sans-serif, 12px");
  int center=height()/2;
  canvas->DrawStringRectWithFlags(origin_,font,foreground,gfx::Rect(6,center-14,std::max(1,width()-12),14),gfx::Canvas::TEXT_ALIGN_LEFT);
  canvas->DrawStringRectWithFlags(summary_,font,status,gfx::Rect(6,center,std::max(1,width()-12),14),gfx::Canvas::TEXT_ALIGN_LEFT);
}
BEGIN_METADATA(PermissionStatusButton)
END_METADATA
ToolButton::ToolButton(PressedCallback callback, int navigation_height)
    : views::ImageButton(std::move(callback)), chrome_scale_(navigation_height/40.f) {
  SetImageHorizontalAlignment(ALIGN_CENTER);
  SetImageVerticalAlignment(ALIGN_MIDDLE);
}
ToolButton::~ToolButton() = default;
void ToolButton::SetPermissionStatus(bool visible, bool active, bool alert) {
  const SkColor color = !visible ? SK_ColorTRANSPARENT : alert ? SkColorSetRGB(217,48,37) :
      active ? SkColorSetRGB(24,128,56) : SkColorSetRGB(26,115,232);
  if (permission_color_ == color) return;
  permission_color_ = color;SchedulePaint();
}
void ToolButton::SetShape(Shape shape, SkColor color, int count) {
  if (shape_ == shape && color_ == color && count_ == count) return;
  shape_ = shape;
  color_ = color;
  count_ = count;
  SchedulePaint();
}
void ToolButton::SetImageModel(ButtonState state, const ui::ImageModel& image) {
  // ImageButton always repaints and recomputes preferred size, even for an
  // identical model. Hover updates retain its animation side effects.
  if ((state == STATE_NORMAL || state == STATE_DISABLED) && images_[state] == image) return;
  views::ImageButton::SetImageModel(state, image);
}
void ToolButton::PaintButtonContents(gfx::Canvas* canvas) {
  if (shape_ == kImage) {
    const float scale=std::min(1.f,width()/(36.f*chrome_scale_));
    canvas->Save();
    canvas->Translate(gfx::Vector2d(width()/2,height()/2));
    canvas->Scale(scale,scale);
    canvas->Translate(gfx::Vector2d(-width()/2,-height()/2));
    views::ImageButton::PaintButtonContents(canvas);canvas->Restore();return;
  }
  float x = width() / 2.f, y = height() / 2.f;
  cc::PaintFlags flags;
  flags.setAntiAlias(true);
  flags.setColor(GetEnabled() ? color_ : SkColorSetRGB(128,128,128));
  if (shape_ == kMore) {
    const float scale=std::min(chrome_scale_,width()/36.f);
    flags.setStyle(cc::PaintFlags::kStroke_Style);flags.setStrokeWidth(1.6f*scale);
    flags.setStrokeCap(cc::PaintFlags::kRound_Cap);
    for (int i = 0; i < 3; ++i)
      canvas->DrawLine(gfx::PointF(x-9*scale,y+(-5+i*5)*scale), gfx::PointF(x+(9-i*3)*scale,y+(-5+i*5)*scale), flags);
    if(permission_color_!=SK_ColorTRANSPARENT) {
      flags.setStyle(cc::PaintFlags::kFill_Style);flags.setColor(permission_color_);
      canvas->DrawCircle(gfx::PointF(width()-5*scale,height()-5*scale),2.5f*scale,flags);
    }
  } else if (shape_ == kCount) {
    const auto label = base::NumberToString16(count_);
    auto font = gfx::FontList("sans-serif, "+std::to_string(std::lround(chrome_scale_*13))+"px");
    const int available = std::max(1, width() - 12);
    while (font.GetFontSize() > 6 && gfx::GetStringWidth(label, font) > available)
      font = font.DeriveWithSizeDelta(-1);
    const int badge_height=std::min(height(),static_cast<int>(20*chrome_scale_));
    const int badge_width = std::min(std::max(badge_height, gfx::GetStringWidth(label, font) + 6),
        std::max(1, width() - 8));
    flags.setStyle(cc::PaintFlags::kStroke_Style);
    flags.setStrokeWidth(2);
    canvas->DrawRoundRect(gfx::RectF(x-badge_width/2.f,y-badge_height/2.f,badge_width,badge_height), 5*chrome_scale_, flags);
    canvas->DrawStringRectWithFlags(label, font, flags.getColor(),
        gfx::Rect(static_cast<int>(x)-badge_width/2+2,static_cast<int>(y)-badge_height/2+1,
                  std::max(1,badge_width-4),std::max(1,badge_height-2)), gfx::Canvas::TEXT_ALIGN_CENTER);
  }
}
BEGIN_METADATA(ToolButton)
END_METADATA
RecoveryView::RecoveryView(bool dark,std::u16string title,std::u16string message,
    std::u16string retry,std::u16string home,
    base::RepeatingClosure retry_action,base::RepeatingClosure home_action) {
  SetBackground(views::CreateSolidBackground(dark?SkColorSetRGB(41,42,45):SkColorSetRGB(241,243,244)));
  const SkColor foreground=dark?SkColorSetRGB(232,234,237):SkColorSetRGB(32,33,36);
  title_=AddChildView(std::make_unique<views::Label>(std::move(title)));
  title_->SetFontList(gfx::FontList("sans-serif, 18px"));
  title_->SetEnabledColor(foreground);title_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  message_=AddChildView(std::make_unique<views::Label>(std::move(message)));
  message_->SetFontList(gfx::FontList("sans-serif, 14px"));
  message_->SetEnabledColor(foreground);message_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  message_->SetMultiLine(true);message_->SetMaxLines(4);
  retry_=AddChildView(std::make_unique<views::MdTextButton>(std::move(retry_action),retry));
  home_=AddChildView(std::make_unique<views::MdTextButton>(std::move(home_action),home));
  retry_->SetCornerRadius(8);home_->SetCornerRadius(8);
  StyleChromeAction(retry_);StyleChromeAction(home_);
  retry_->SetBgColorOverrideDeprecated(SkColorSetRGB(26,115,232));retry_->SetEnabledTextColors(SK_ColorWHITE);
  home_->SetBgColorOverrideDeprecated(dark?SkColorSetRGB(60,64,67):SK_ColorWHITE);home_->SetEnabledTextColors(foreground);
}
RecoveryView::~RecoveryView() = default;
void RecoveryView::VisibilityChanged(views::View* source,bool visible) {
  views::View::VisibilityChanged(source,visible);
  if(visible){logged_size_=gfx::Size();InvalidateLayout();}
}
void RecoveryView::Layout(PassKey) {
  const auto geometry=RecoveryBounds(width(),height());
  auto bounds=[](UiRect r){return gfx::Rect(r.x,r.y,r.width,r.height);};
  title_->SetBoundsRect(bounds(geometry.title));message_->SetBoundsRect(bounds(geometry.message));
  retry_->SetBoundsRect(bounds(geometry.retry));home_->SetBoundsRect(bounds(geometry.home));
  if(GetVisible() && geometry.retry.width && logged_size_!=size()){
    logged_size_=size();
    auto rect=[](UiRect r){return std::to_string(r.x)+","+std::to_string(r.y)+","+std::to_string(r.width)+","+std::to_string(r.height);};
    LOG(INFO)<<"Pen renderer recovery layout retry="<<rect(geometry.retry)<<" home="<<rect(geometry.home);
  }
}
BEGIN_METADATA(RecoveryView)
END_METADATA
}  // namespace pen

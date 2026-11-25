// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_ui_geometry.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "components/vector_icons/vector_icons.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/gfx/canvas.h"
#include "ui/gfx/font_list.h"
#include "ui/gfx/text_utils.h"
#include "ui/gfx/paint_vector_icon.h"
#include "ui/compositor/layer.h"
#include "cc/paint/paint_flags.h"
#include "third_party/skia/include/core/SkPathBuilder.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/progress_bar.h"
#include "ui/views/controls/textfield/textfield.h"
namespace pen {
SkColor ChromeOutlineColor(bool dark) {
  // Keep border insets stable without a light outline on dark surfaces.
  return dark ? SK_ColorTRANSPARENT : SkColorSetRGB(218,220,224);
}
void StyleAddressCapsule(views::View* surface, bool dark) {
  surface->SetBackground(views::CreateRoundedRectBackground(
      dark ? SkColorSetRGB(52,56,62) : SkColorSetRGB(255,255,255),14));
  surface->SetBorder(views::CreateRoundedRectBorder(
      1,14,dark ? SkColorSetRGB(73,78,86) : SkColorSetRGB(215,221,229)));
}
void StyleChromeTextfield(views::Textfield* field, bool dark) {
  field->SetBackgroundColor(dark ? SkColorSetRGB(60,64,67) : SK_ColorWHITE);
  field->SetBorder(views::CreateRoundedRectBorder(1, 8, ChromeOutlineColor(dark)));
}
void StyleChromeAction(views::MdTextButton* button) {
  // Cards and dialog containers own the outline, not the platform button theme.
  button->SetStrokeColorOverrideDeprecated(SK_ColorTRANSPARENT);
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
ToolButton::ToolButton(PressedCallback callback) : views::ImageButton(std::move(callback)) {
  SetImageHorizontalAlignment(ALIGN_CENTER);
  SetImageVerticalAlignment(ALIGN_MIDDLE);
}
ToolButton::~ToolButton() = default;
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
  if (shape_ == kImage) { views::ImageButton::PaintButtonContents(canvas); return; }
  float x = width() / 2.f, y = height() / 2.f;
  cc::PaintFlags flags;
  flags.setAntiAlias(true);
  flags.setColor(GetEnabled() ? color_ : SkColorSetRGB(128,128,128));
  if (shape_ == kMore) {
    for (int i : {-1,0,1}) canvas->DrawCircle(gfx::PointF(x, y + i * 6), 2, flags);
  } else if (shape_ == kCount) {
    const auto label = base::NumberToString16(count_);
    auto font = gfx::FontList("sans-serif, 13px");
    const int available = std::max(1, width() - 12);
    while (font.GetFontSize() > 6 && gfx::GetStringWidth(label, font) > available)
      font = font.DeriveWithSizeDelta(-1);
    const int badge_width = std::min(std::max(20, gfx::GetStringWidth(label, font) + 6),
        std::max(1, width() - 8));
    flags.setStyle(cc::PaintFlags::kStroke_Style);
    flags.setStrokeWidth(2);
    canvas->DrawRoundRect(gfx::RectF(x-badge_width/2.f,y-10,badge_width,20), 5, flags);
    canvas->DrawStringRectWithFlags(label, font, flags.getColor(),
        gfx::Rect(static_cast<int>(x)-badge_width/2+2,static_cast<int>(y)-9,
                  std::max(1,badge_width-4),18), gfx::Canvas::TEXT_ALIGN_CENTER);
  } else {
    flags.setStyle(cc::PaintFlags::kStroke_Style);
    flags.setStrokeWidth(2.5f);
    flags.setStrokeCap(cc::PaintFlags::kRound_Cap);
    canvas->DrawPath(SkPathBuilder().addArc(SkRect::MakeXYWH(x-9,y-9,18,18), -50, 280).detach(), flags);
    canvas->DrawLine(gfx::PointF(x,y-11), gfx::PointF(x,y-1), flags);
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

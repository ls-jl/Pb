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
// Production color methods with mocked Views/painting APIs, not pixel rendering.
#include "pen_local_keyboard_theme.h"
#include "pen_local_keyboard_layout.h"
#include <array>
#include <cassert>
#include <optional>
#include <string>
#include <utility>

using SkColor=uint32_t;
constexpr SkColor SK_ColorTRANSPARENT=0;
enum class SkBlendMode { kSrcOver };
namespace gfx { struct VectorIcon {};
struct RoundedCornersF { float radius; RoundedCornersF(float value=0):radius(value){} }; }
namespace vector_icons { const gfx::VectorIcon kKeyboardArrowUpIcon,kKeyboardArrowDownIcon; }
namespace ui {
constexpr uint32_t kColorLabelForegroundDisabled=1;
struct ImageModel {
  uint32_t color;
  static ImageModel FromVectorIcon(const gfx::VectorIcon&,uint32_t color,int) { return {color}; }
};
}
struct Paint { uint32_t background=0,outline=0;float radius=0; };
namespace views {
struct Button { enum ButtonState { STATE_NORMAL,STATE_HOVERED,STATE_PRESSED,STATE_DISABLED,STATE_COUNT }; };
struct Painter {
  static Paint CreateRoundRectWith1PxBorderPainter(uint32_t bg,uint32_t stroke,gfx::RoundedCornersF r,
      SkBlendMode,bool,bool) { return {bg,stroke,r.radius}; }
};
inline Paint CreateBackgroundFromPainter(Paint p) { return p; }
struct MdTextButton : Button {
  virtual ~MdTextButton()=default;
  bool attached=true,focused=false,enabled=true;
  int visual=STATE_NORMAL;
  uint32_t base_background=0,base_outline=0;
  Paint paint;
  std::array<uint32_t,STATE_COUNT> text_colors{};
  std::array<bool,STATE_COUNT> explicit_colors{};
  std::array<std::optional<ui::ImageModel>,STATE_COUNT> icons;
  std::u16string text;
  struct Accessibility { void SetName(const std::u16string&) {} } accessibility;
  virtual void UpdateColors() { paint={base_background,base_outline}; }
  void SetTextColor(int state,uint32_t color) { text_colors[state]=color;explicit_colors[state]=true; }
  auto explicitly_set_colors() { return explicit_colors; }
  void set_explicitly_set_colors(std::array<bool,STATE_COUNT> v) { explicit_colors=v; }
  bool GetWidget() { return attached; }
  int GetVisualState() { return visual; }
  bool HasFocus() { return focused; }
  int radius=8;
  void SetCornerRadius(int value) { radius=value; }
  gfx::RoundedCornersF GetCornerRadii() { return gfx::RoundedCornersF(radius); }
  int width() { return 48; }
  int height() { return 44; }
  void SetBackground(Paint p) { paint=p; }
  void SetBackground(std::nullptr_t) { paint={}; }
  void SetBgColorOverrideDeprecated(uint32_t color) { base_background=color;UpdateColors(); }
  void SetEnabledTextColors(uint32_t color) { for(int i=0;i<STATE_DISABLED;++i)text_colors[i]=color;UpdateColors(); }
  void SetImageModel(int state,std::optional<ui::ImageModel> image) { icons[state]=image; }
  void SetEnabled(bool value) { enabled=value;if(!value)visual=STATE_DISABLED;UpdateColors(); }
  void SetText(std::u16string value) { text=std::move(value); }
  const std::u16string& GetText() { return text; }
  void SetTooltipText(const std::u16string&) {}
  Accessibility& GetViewAccessibility() { return accessibility; }
};
}
namespace pen {
struct LocalKeyboardState {
  bool dark=false,english_ui=false,shift=false,shift_locked=false,busy=false,password=false,phone=false;
  bool tall_display_ui=false;
  int page=0,layout=0;
};
const gfx::VectorIcon kShiftLockIcon;
const gfx::VectorIcon* ActionIcon(const std::string& action) {
  return action=="language" || action=="shift" ? &kShiftLockIcon : nullptr;
}
std::u16string ActionLabel(const std::string&,std::u16string fallback,const LocalKeyboardState&) { return fallback; }
struct LocalKeyboardButton final : views::MdTextButton {
  void FitText() {}
  bool dark_=true,selected_=false,primary_=false;
  bool bare_=false,popup_row_=false;
  void ConfigureColors(bool,bool,bool,bool);
  void UpdateColors() override;
};
struct LocalKeyboardView {
  LocalKeyboardState state_;
  bool candidates_expanded_=false;
  int dock_top_=0;
  std::optional<size_t> emoji_category_;
  int width() const { return 936; }
  int height() const { return 280; }
  void StyleAction(views::MdTextButton*,const std::string&);
};
#include "keyboard-theme-methods.inc"
}
int main() {
  using pen::KeyboardVisualState;
  const auto light=pen::LocalKeyboardPalette(false),dark=pen::LocalKeyboardPalette(true);
  pen::LocalKeyboardView view;
  pen::LocalKeyboardButton key;
  view.StyleAction(&key,"language");
  // PenChat caps: opaque white light cap, no outline, 9px radius.
  assert(key.paint.background==0xffffffff && key.paint.outline==0xffffffff);
  assert(key.paint.radius==9 && key.text_colors[key.STATE_NORMAL]==0xff20242d);
  for(auto [state,visual]:std::array{
      std::pair{key.STATE_HOVERED,KeyboardVisualState::kHovered},
      std::pair{key.STATE_PRESSED,KeyboardVisualState::kPressed},
      std::pair{key.STATE_DISABLED,KeyboardVisualState::kDisabled}}) {
    key.visual=state;key.UpdateColors();
    const auto expected=pen::LocalKeyboardKeyColors(false,false,false,visual);
    assert(key.paint.background==expected.background && key.paint.outline==expected.outline);
    assert(key.icons[state] && key.icons[state]->color==expected.foreground);
  }
  key.visual=key.STATE_PRESSED;key.UpdateColors();
  assert(key.paint.background==light.key_pressed);
  key.visual=key.STATE_NORMAL;key.focused=true;key.UpdateColors();
  assert(key.paint.outline==0xff3464ef);
  key.focused=false;
  view.state_.shift=true;view.StyleAction(&key,"shift");
  assert(key.paint.background==light.key_selected && key.text_colors[key.STATE_NORMAL]==0xff20242d);
  view.StyleAction(&key,"done");
  assert(key.paint.background==0xff20242d && key.text_colors[key.STATE_NORMAL]==0xffffffff);
  assert(key.paint.radius==10);
  view.emoji_category_=2;
  view.StyleAction(&key,"emoji-category:2");
  assert(key.paint.background==light.key_selected && key.paint.radius==9);
  view.StyleAction(&key,"emoji-category:1");
  assert(key.paint.background==0xffffffff);
  view.state_.phone=true;
  for (bool tall:{false,true}) {
    view.state_.tall_display_ui=tall;
    view.StyleAction(&key,"language");assert(key.paint.background==0 && key.bare_);
    view.StyleAction(&key,"done");assert(key.paint.background==0 && key.bare_);
    view.StyleAction(&key,"shift");assert(key.paint.background==light.key_selected && !key.bare_);
  }
  view.state_.phone=false;
  view.state_.tall_display_ui=false;

  // Both themes paint PenChat state colors; theme changes leave no stale state.
  for(bool is_dark:{true,false,true,false}) {
    view.state_.dark=is_dark;view.state_.shift=false;
    view.StyleAction(&key,"language");
    for(auto [state,visual]:std::array{
        std::pair{key.STATE_NORMAL,KeyboardVisualState::kNormal},
        std::pair{key.STATE_HOVERED,KeyboardVisualState::kHovered},
        std::pair{key.STATE_PRESSED,KeyboardVisualState::kPressed},
        std::pair{key.STATE_DISABLED,KeyboardVisualState::kDisabled}}) {
      key.visual=state;key.UpdateColors();
      const auto expected=pen::LocalKeyboardKeyColors(is_dark,false,false,visual);
      assert(key.paint.background==expected.background && key.paint.outline==expected.outline);
      assert(key.icons[state] && key.icons[state]->color==expected.foreground);
      assert(key.text_colors[key.STATE_DISABLED]==(is_dark?dark:light).muted);
    }
    key.visual=key.STATE_NORMAL;
  }
  view.state_.dark=true;view.StyleAction(&key,"language");
  key.visual=key.STATE_NORMAL;key.UpdateColors();
  assert(key.paint.background==0xff242424);
  key.visual=key.STATE_PRESSED;key.UpdateColors();
  assert(key.paint.background==dark.key_pressed && dark.key_pressed!=dark.key);
  key.visual=key.STATE_NORMAL;
  view.state_.dark=false;
  view.state_.password=true;view.StyleAction(&key,"language");
  assert(!key.enabled && key.paint.background==0xffffffff);
  assert(key.icons[key.STATE_DISABLED]->color==0xff626b78);
  view.state_.password=false;key.enabled=true;key.visual=key.STATE_NORMAL;

  // Popup rows are PenChat pills: popup fill, highlight when checked.
  view.StyleAction(&key,"layout:1");
  key.popup_row_=true;key.UpdateColors();
  assert(key.paint.background==light.popup && key.paint.radius==22);
  view.state_.layout=1;view.StyleAction(&key,"layout:1");
  assert(key.paint.background==light.popup_highlight);
  key.visual=key.STATE_PRESSED;key.UpdateColors();
  assert(key.paint.background==light.outline);
  key.popup_row_=false;key.visual=key.STATE_NORMAL;

  key.attached=false;key.visual=key.STATE_NORMAL;key.UpdateColors();
  assert(key.paint.background==key.base_background); // Detached/native lifecycle stays guarded.
}

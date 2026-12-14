# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Native panel style helpers: run the production ChromeFont/StyleChromeButton/
StyleChromeEditor under ASan/UBSan with the real chrome palette and UI scale.
Views painting itself needs device coverage."""
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

project = Path(__file__).resolve().parents[2]
embedder = project / 'chromium/embedder'
source = (embedder / 'pen_chrome_controls.cc').read_text()
helpers = '\n'.join(method(source, signature) for signature in (
    'void StyleChromeAction(', 'gfx::FontList ChromeFont(', 'void SetChromeButtonFont(', 'void StyleChromeButton(',
    'void StyleChromeEditor('))
header = (embedder / 'pen_chrome_controls.h').read_text()
role = header[header.index('enum class ChromeButtonRole'):]
role = role[:role.index(';') + 1]
# The header's declarations carry the default arguments.
role += '\n' + header[header.index('gfx::FontList ChromeFont('):header.index('void StyleChromeEditor(')]
fixture = r'''
#include <cassert>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>
#include "pen_capsule.h"
#include "pen_local_keyboard_theme.h"
using SkColor=uint32_t;
constexpr SkColor SK_ColorTRANSPARENT=0;
namespace base { inline std::string NumberToString(int v) { return std::to_string(v); } }
namespace gfx {
enum HorizontalAlignment { ALIGN_LEFT, ALIGN_CENTER };
struct FontList { std::string spec; explicit FontList(std::string s) : spec(std::move(s)) {} FontList()=default; };
struct Insets { int v=0,h=0; static Insets VH(int a,int b) { return {a,b}; } };
struct Size { int w=0,h=0; Size(int a,int b) : w(a),h(b) {} Size()=default; };
}
namespace views {
struct Border { int thickness=0; int radius=0; SkColor color=0; gfx::Insets padding; };
std::unique_ptr<Border> CreateRoundedRectBorder(int t,int r,SkColor c) { return std::make_unique<Border>(Border{t,r,c,{}}); }
std::unique_ptr<Border> CreatePaddedBorder(std::unique_ptr<Border> b,gfx::Insets i) { b->padding=i; return b; }
struct View { virtual ~View()=default; };
template<class V> V* AsViewClass(View* view) { return dynamic_cast<V*>(view); }
struct Label : View { gfx::FontList font; void SetFontList(gfx::FontList f) { font=std::move(f); } };
struct Button { enum State { STATE_NORMAL, STATE_DISABLED }; };
struct MdTextButton : Button {
  SkColor stroke=1,background=1,text=1,disabled=1; int radius=-1,min_height=0; gfx::HorizontalAlignment align=gfx::ALIGN_CENTER;
  gfx::Insets padding; View decoration; Label text_label;
  struct Child { View* view; View* get()const { return view; } };
  std::vector<Child> children_{{&decoration},{&text_label}};
  const std::vector<Child>& children()const { return children_; }
  void SetStrokeColorOverrideDeprecated(SkColor c) { stroke=c; }
  void SetBgColorOverrideDeprecated(SkColor c) { background=c; }
  void SetEnabledTextColors(SkColor c) { text=c; }
  void SetTextColor(State,SkColor c) { disabled=c; }
  void SetCornerRadius(int r) { radius=r; }
  void SetHorizontalAlignment(gfx::HorizontalAlignment a) { align=a; }
  void SetCustomPadding(gfx::Insets i) { padding=i; }
  void SetMinSize(gfx::Size s) { min_height=s.h; }
 protected:
  Label* label() { return &text_label; }
};
struct Textfield {
  SkColor background=0,text=0; gfx::FontList font; std::unique_ptr<Border> border;
  void SetBackgroundColor(SkColor c) { background=c; }
  void SetColor(SkColor c) { text=c; }
  void SetFontList(gfx::FontList f) { font=std::move(f); }
  void SetBorder(std::unique_ptr<Border> b) { border=std::move(b); }
};
}
namespace pen {
ROLE
HELPERS
}
using namespace pen;
int main() {
  for (bool dark : {false,true}) {
    const auto c=ChromePalette(dark);
    for (double scale : {.75,1.,1.5}) {
      views::MdTextButton primary,danger,quiet,row,choice;
      StyleChromeButton(&primary,dark,scale,ChromeButtonRole::kPrimary);
      StyleChromeButton(&danger,dark,scale,ChromeButtonRole::kDanger);
      StyleChromeButton(&quiet,dark,scale,ChromeButtonRole::kQuiet);
      StyleChromeButton(&row,dark,scale,ChromeButtonRole::kRow);
      StyleChromeButton(&choice,dark,scale,ChromeButtonRole::kChoice);
      // Consent choices: neutral, centered, same weight as each other.
      assert(choice.background==c.page && choice.text==c.text && choice.align==gfx::ALIGN_CENTER);
      assert(choice.radius==primary.radius && choice.text_label.font.spec==primary.text_label.font.spec);
      assert(primary.background==c.accent && primary.text==c.on_accent);
      assert(danger.background==c.danger_soft && danger.text==c.danger);
      assert(quiet.background==SK_ColorTRANSPARENT && quiet.text==c.muted);
      assert(row.background==c.card && row.text==c.text && row.align==gfx::ALIGN_LEFT);
      for (auto* b : {&primary,&danger,&quiet,&row,&choice}) {
        // No platform outline, a full touch target, readable disabled text.
        assert(b->stroke==SK_ColorTRANSPARENT && b->disabled==c.disabled_text);
        assert(b->min_height>=44 && b->min_height==UiTouch(scale));
      }
      assert(primary.radius==UiTouch(scale)/2 && row.radius==UiDp(14,scale));
      assert(primary.text_label.font.spec=="sans-serif, Bold "+std::to_string(UiDp(16,scale))+"px");
      assert(quiet.text_label.font.spec=="sans-serif, "+std::to_string(UiDp(16,scale))+"px");
      assert(row.text_label.font.spec=="sans-serif, "+std::to_string(UiDp(17,scale))+"px");
      views::Textfield field;StyleChromeEditor(&field,dark,scale);
      assert(field.background==c.card && field.text==c.text && field.border->color==c.accent);
      assert(field.border->radius==UiDp(12,scale) && field.border->padding.h==UiDp(12,scale));
    }
  }
}
'''.replace('ROLE', role).replace('HELPERS', helpers)
with tempfile.TemporaryDirectory(prefix='pen-chrome-native-') as directory:
    root = Path(directory); cpp = root / 'test.cc'; binary = root / 'test'; cpp.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                    '-fno-pie', '-no-pie', '-I' + str(embedder), str(cpp), '-o', str(binary)],
                   check=True, timeout=120)
    subprocess.run([str(binary)], check=True, timeout=10)

# The four native surfaces use the shared helpers at the Pen UI scale.
window = (embedder / 'pen_window.cc').read_text()
menus = (embedder / 'pen_window_menus.cc').read_text()
update = (embedder / 'pen_window_update.cc').read_text()
dialog = (embedder / 'pen_web_dialog.cc').read_text()
assert 'ChromePalette(dark)' in method(window, 'void Update(const StoredTab& tab')
assert 'UiTouch(UiScale(*navigation_height_' in window
rebuild = method(menus, 'void Window::RebuildPanel(')
assert 'StyleChromeEditor(editor_,dark_,native_scale);' in rebuild
assert 'StyleChromeButton(button,dark_,native_scale' in rebuild
confirm = method(update, 'std::unique_ptr<views::View> Window::BuildDiagnosticsConfirmation(')
assert 'ChromeButtonRole::kQuiet' in confirm and 'ChromeButtonRole::kDanger' in confirm
assert 'WebDialogBounds(width(),height(),prompt_kind_,cancel_!=nullptr,scale)' in dialog
assert 'StyleChromeEditor(prompt_,dark,scale);' in dialog
capture = (embedder / 'pen_capture_prompt.cc').read_text()
assert 'WebDialogBounds(width(), height(), false, true, scale)' in capture
# Allow and deny share one role; deny keeps the initial focus.
assert capture.count('ChromeButtonRole::kChoice') == 1 and 'accept_.get(), cancel_.get()' in capture
assert 'cancel_->RequestFocus();' in capture
print('Native chrome styles ASan/UBSan: button roles, touch height, fonts and editor at three scales; '
      'tabs, header, edit panel, dialogs, capture consent and diagnostics confirm use them')

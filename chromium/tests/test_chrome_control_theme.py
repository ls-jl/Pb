# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the production theme setters; Views rasterization is checked on-device."""
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

project=Path(__file__).resolve().parents[2]
source=(project/'chromium/embedder/pen_chrome_controls.cc').read_text()
setters='\n'.join(method(source,signature) for signature in (
    'SkColor ChromeOutlineColor(', 'void StyleChromeTextfield(', 'void StyleChromeAction('))
fixture=r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include <memory>
using SkColor=uint32_t;
constexpr SkColor SK_ColorWHITE=0xffffffff, SK_ColorTRANSPARENT=0;
constexpr SkColor SkColorSetRGB(int r,int g,int b) { return 0xff000000u|(r<<16)|(g<<8)|b; }
namespace views {
struct Border { int thickness; float radius; SkColor color; };
std::unique_ptr<Border> CreateRoundedRectBorder(int thickness,float radius,SkColor color) {
  return std::make_unique<Border>(Border{thickness,radius,color});
}
struct Textfield {
  SkColor background=SK_ColorWHITE;
  std::unique_ptr<Border> border=CreateRoundedRectBorder(1,4,SK_ColorWHITE);
  void SetBackgroundColor(SkColor color) { background=color; }
  void SetBorder(std::unique_ptr<Border> next) { border=std::move(next); }
};
struct MdTextButton {
  SkColor stroke=SK_ColorWHITE;
  void SetStrokeColorOverrideDeprecated(SkColor color) { stroke=color; }
};
}
PRODUCTION_SETTERS
int main() {
  views::Textfield address,editor,prompt;
  for(bool dark : {true,false,true,false}) {
    for(auto* field : {&address,&editor,&prompt}) {
      StyleChromeTextfield(field,dark);
      assert(field->background==(dark?SkColorSetRGB(60,64,67):SK_ColorWHITE));
      assert(field->border->color==(dark?SK_ColorTRANSPARENT:SkColorSetRGB(218,220,224)));
      assert(field->border->thickness==1 && field->border->radius==8);
    }
  }
  views::MdTextButton action;
  StyleChromeAction(&action);
  assert(action.stroke==SK_ColorTRANSPARENT);
}
'''.replace('PRODUCTION_SETTERS',setters)
with tempfile.TemporaryDirectory(prefix='pen-chrome-theme-') as directory:
    root=Path(directory);cpp=root/'test.cc';binary=root/'test';cpp.write_text(fixture)
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
        '-fno-pie','-no-pie',str(cpp),'-o',str(binary)],check=True,timeout=30)
    subprocess.run([str(binary)],check=True,timeout=5)

# Creation and live theme changes must use the same production setters.
window=(project/'chromium/embedder/pen_window.cc').read_text()
menus=(project/'chromium/embedder/pen_window_menus.cc').read_text()
dialog=(project/'chromium/embedder/pen_web_dialog.cc').read_text()
assert 'StyleChromeTextfield(address_, dark_);' in window
assert 'StyleChromeTextfield(address_,dark_);' in method(menus,'void Window::ApplyTheme(')
assert 'StyleChromeTextfield(editor_,dark_);' in method(menus,'void Window::RebuildPanel(')
assert 'StyleChromeTextfield(prompt_,dark);' in dialog
for filename, control in (('pen_file_chooser.cc','view'),
                          ('pen_extension_permission_prompt.cc','button')):
    assert f'StyleChromeAction({control});' in (project/'chromium/embedder'/filename).read_text()
# Diagnostics confirm buttons use the role styler, which starts with
# StyleChromeAction (run by test_chrome_native_styles.py).
assert 'StyleChromeButton(button, dark_, scale, role);' in (project/'chromium/embedder/pen_window_update.cc').read_text()
assert 'StyleChromeAction(button);' in method(source,'void StyleChromeButton(')
assert 'StyleChromeAction(accept_);' in dialog and 'StyleChromeAction(cancel_);' in dialog
assert 'ChromeOutlineColor(dark_)' in window
assert 'ChromeOutlineColor(dark_)' in method(menus,'void Window::ApplyTheme(')
assert 'ChromeOutlineColor(dark)' in dialog
capture=(project/'chromium/embedder/pen_capture_prompt.cc').read_text()
assert 'ChromeOutlineColor(dark)' in capture
assert 'root->SetBackground(views::CreateSolidBackground(background));' in window
assert 'root_->SetBackground(views::CreateSolidBackground(Background(dark_)));' in method(menus,'void Window::ApplyTheme(')
print('Chrome theme setters ASan/UBSan: dark/light field borders and explicit action outlines pass; Views pixels require device coverage')

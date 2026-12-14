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
"""Pb scheme ownership and production dino wrapper/error selection.

The C++ test mocks resource and template boundaries, not the game. Optional
--upstream-template renders the freshly built Chromium resource for browser tests.
"""
import argparse,os,subprocess,tempfile
from pathlib import Path
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'chromium/embedder'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--render-dir',type=Path)
parser.add_argument('--upstream-template',type=Path)
args=parser.parse_args()
if args.render_dir:args.render_dir.mkdir(parents=True,exist_ok=True)
scheme=(E/'pen_internal_scheme.h').read_text()
assert 'kInternalScheme[]="pb"' in scheme and 'kDinoUrl[]="pb://dino/"' in scheme
for path in E.iterdir():
    if path.suffix in ('.cc','.h'):assert 'chromium://' not in path.read_text(),path
delegate=(E/'pen_main_delegate.cc').read_text()
assert 'SchemeIs("chromium")' not in delegate
client=(E/'pen_browser_client.cc').read_text()
assert 'prefs->javascript_enabled=internal->IsDino()' in client
page=(E/'pen_internal_page.cc').read_text()
assert 'sandbox allow-same-origin' in page and 'sandbox allow-scripts' in page
assert 'internal->route_==GURL(kDinoUrl)' in page
assert 'Content-Security-Policy: "+csp' in page
assert 'scripts_changed' in page and 'NotifyPreferencesChanged()' in page
menus=(E/'pen_window_internal.cc').read_text()
assert '{Panel::kDino,"dino/"}' in menus and 'std::string(kInternalUrlPrefix)' in menus
assert 'kInternalScheme' in method(delegate,'void UpdateInternalPage(')
assert 'body.GetAttribute("data-pen-owner").Utf8()!=owner' in method(delegate,'void UpdateInternalPage(')
patch=(ROOT/'chromium/patches/1000-pb-internal-pages-and-dino.patch').read_text()
assert patch.count('ProtocolIs("pb")')==3
assert '+    const auto image_prefix = "pb://"' in patch
assert "+const ARCADE_MODE_URL: string = 'pb://dino/';" in patch
fixture=(ROOT/'chromium/tests/dino_page_fixture.cc').read_text()
fixture=fixture.replace('PRODUCTION_DINO_PAGE',method((E/'pen_dino.cc').read_text(),'std::string DinoPage('))
fixture=fixture.replace('PRODUCTION_ERROR_PAGE',method(delegate,'void PrepareErrorPage('))
with tempfile.TemporaryDirectory(prefix='pb-dino-test-') as folder:
    unit=Path(folder)/'fixture.cc';binary=Path(folder)/'test';unit.write_text(fixture)
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(E),str(unit),'-o',str(binary)],check=True,timeout=60)
    command=[str(binary)]
    if args.render_dir:command.append(str(args.render_dir))
    if args.upstream_template:
        assert args.render_dir
        command.append(str(args.upstream_template))
    subprocess.run(command,check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Pb routes and production dino builder/error selection passed; JSON/resource boundaries mocked')

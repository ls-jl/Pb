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
"""Execute patched native conversion functions; the UTF codec boundary is mocked."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
patch = (ROOT/'chromium/patches/1020-linux-native-utf8-file-paths.patch').read_text()
assert [line for line in patch.splitlines() if line.startswith('+++ b/')] == [
    '+++ b/base/strings/sys_string_conversions_posix.cc']
rebuilt = '\n'.join(line[1:] for line in patch.splitlines()
                    if line[:1] in (' ', '+') and not line.startswith('+++'))
actual = rebuilt[rebuilt.index('#if defined(SYSTEM_NATIVE_UTF8)'):rebuilt.index('#else')]
fixture = r'''
#include <cassert>
#include <clocale>
#include <codecvt>
#include <cwchar>
#include <locale>
#include <string>
#include <string_view>
#define BUILDFLAG(flag) flag
#define IS_ANDROID 0
namespace base {
std::string WideToUTF8(const std::wstring& wide) {
  return std::wstring_convert<std::codecvt_utf8<wchar_t>>().to_bytes(wide);
}
std::wstring SysUTF8ToWide(std::string_view bytes) {
  return std::wstring_convert<std::codecvt_utf8<wchar_t>>().from_bytes(bytes.data(),bytes.data()+bytes.size());
}
PRODUCTION
#else
std::string SysWideToNativeMB(const std::wstring& wide) {
  mbstate_t state{}; const wchar_t* begin=wide.c_str();
  size_t size=std::wcsrtombs(nullptr,&begin,0,&state);
  if(size==size_t(-1))return {};
  std::string result(size,'\0');begin=wide.c_str();std::wcsrtombs(result.data(),&begin,size,&state);return result;
}
std::wstring SysNativeMBToWide(std::string_view bytes) {
  std::string terminated(bytes);const char* begin=terminated.c_str();mbstate_t state{};
  size_t size=std::mbsrtowcs(nullptr,&begin,0,&state);if(size==size_t(-1))return {};
  std::wstring result(size,L'\0');begin=terminated.c_str();std::mbsrtowcs(result.data(),&begin,size,&state);return result;
}
#endif
}
int main() {
  assert(std::setlocale(LC_CTYPE,"C"));
  assert(base::SysWideToNativeMB(L"/userdisk/Favorite/ascii.txt")=="/userdisk/Favorite/ascii.txt");
  const std::wstring path=L"/userdisk/Favorite/\u4e2d\u6587-\U0001f9ea/\u94f6\u884c.txt";
  const auto granted=base::WideToUTF8(path);
  const auto referenced=base::SysWideToNativeMB(path);
#if IS_LINUX
  assert(referenced==granted && !referenced.empty());
  assert(base::SysNativeMBToWide(granted)==path);
#else
  assert(referenced.empty() && referenced!=granted);
#endif
  assert(std::string(std::setlocale(LC_CTYPE,nullptr))=="C");
}
'''
with tempfile.TemporaryDirectory(prefix='pb-native-filename-') as temporary:
    cpp=Path(temporary)/'test.cc'
    cpp.write_text(fixture.replace('PRODUCTION',actual))
    for linux in (0,1):
        binary=Path(temporary)/('test-'+str(linux))
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                        '-fsanitize=address,undefined','-fno-pie','-no-pie','-DIS_LINUX='+str(linux),
                        str(cpp),'-o',str(binary)],check=True,timeout=60)
        subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
            ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Native filename conversion: C-locale failure reproduced; patched UTF-8 Chinese/emoji roundtrip passed, UTF codec mocked')

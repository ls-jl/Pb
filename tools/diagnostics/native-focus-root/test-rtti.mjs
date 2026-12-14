// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 构建编排和产物核对，不含 SDK、上游源片段、驱动、ABI 常量及许可文本。
// Only Pb build orchestration and output checks, excluding SDK, upstream fragments, drivers, ABI constants and license texts.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {execFileSync} from 'node:child_process'
const source=readFileSync(fileURLToPath(new URL('../../../jsapi/src/jsapi_browser/BrowserElementFocus.cpp',import.meta.url)),'utf8')
const begin=source.indexOf('using Type=')
const end=source.indexOf('struct ElementFocus::Api {',begin)
if(begin<0||end<=begin)throw Error('RTTI implementation boundary changed')
const root=mkdtempSync(join(tmpdir(),'pb-focus-rtti-'))
try {
  const test=`#include <cxxabi.h>
#include <cassert>
${source.slice(begin,end)}
struct Root {virtual ~Root()=default;};
struct Other {virtual ~Other()=default; long padding[3];};
struct Plain:Root {};
struct Mixed:Other,Root {};
struct Left:Root {}; struct Right:Root {}; struct Ambiguous:Left,Right {};
struct Virtual:virtual Root {}; struct Private:private Root {};
int main(){
  auto type=[](const std::type_info& t){return dynamic_cast<const Type*>(&t);};
  const auto target=type(typeid(Root));
  Plain p;Mixed m;
  assert(publicBase(type(typeid(p)),target)==0);
  const auto offset=reinterpret_cast<char*>(static_cast<Root*>(&m))-reinterpret_cast<char*>(&m);
  assert(offset>0 && publicBase(type(typeid(m)),target)==offset);
  assert(publicBase(type(typeid(Ambiguous)),target)==-1);
  assert(publicBase(type(typeid(Virtual)),target)==-1);
  assert(publicBase(type(typeid(Private)),target)==-1);
  assert(publicBase(type(typeid(Other)),target)==-1);
  assert(publicBase(nullptr,target)==-1);
  assert(publicBase(target,target,0,13)==-1);
}
`
  writeFileSync(join(root,'test.cc'),test)
  execFileSync(process.env.PEN_HOST_CXX||'c++',['-std=c++17','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
    '-fno-omit-frame-pointer',join(root,'test.cc'),'-o',join(root,'test')],{stdio:'inherit'})
  execFileSync(join(root,'test'),[],{stdio:'inherit',env:{...process.env,ASAN_OPTIONS:'detect_leaks=1:abort_on_error=1'}})
  console.log('Actual RTTI walker: single/multiple, nonzero base, private/virtual/ambiguous and bounds passed under ASan/UBSan')
} finally {rmSync(root,{recursive:true,force:true})}

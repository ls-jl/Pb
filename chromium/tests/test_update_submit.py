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
"""Actual SDK submission transaction with explicit thread/SDK boundaries.

Real journal/files are used. SDK installation and archive verification are test
boundaries; this is not firmware ABI or device acceptance.
"""
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
native = (ROOT/'jsapi/src/jsapi_browser/BrowserUpdateBridge.cpp').read_text()
helpers = (ROOT/'chromium/tests/update_bridge_test.cc').read_text().split('int main(){')[0]
with tempfile.TemporaryDirectory(prefix='pen-update-submit-') as temporary:
    source = Path(temporary)/'submit.cc'
    source.write_text(helpers + '''
#include <atomic>
#include <chrono>
#include <thread>
#include <memory>
namespace JQuick {
class PackageInfo {};
std::string getTopApp(){return ub::kAppId;}
}
struct Bson {using object=std::map<std::string,std::string>;Bson(object){}};
struct Completion {std::atomic<int> posts{0},errors{0};};
struct JQAsyncInfo {
 std::shared_ptr<Completion> state;
 void post(Bson)const{++state->posts;}
 void postError(const std::string&)const{++state->errors;}
};
const char* kInstance="instance";const char* kInstall="install";
std::string actual_work;int calls=0;bool synchronous=false;
std::function<void(int,const JQuick::PackageInfo&)> pending;
void* Manager(){static int value;return &value;}
void Install(void*,const std::string& path,std::function<void(int,const JQuick::PackageInfo&)> callback,int){
 assert(path==ub::Package(actual_work,id));
 ub::Fd dir(ub::Directory(actual_work+"/updates/operations/"+id));
 assert(ub::Decode(ub::Read(dir.value,"install.v1")).at("stage")=="accepted");
 ++calls;pending=callback;if(synchronous)callback(0,JQuick::PackageInfo{});
}
void* PackageSymbol(const char* name){return name==kInstance?reinterpret_cast<void*>(&Manager):reinterpret_cast<void*>(&Install);}
class UpdateBridge:public std::enable_shared_from_this<UpdateBridge> {
 public:
 std::string workdir_,appid_=ub::kAppId;bool available_=true;
 std::function<bool(std::function<void()>)> schedule_;
 explicit UpdateBridge(std::string root):workdir_(root){}
 void Prepare(const std::string&){} // Archive/old-process verification boundary.
 void Submit(JQAsyncInfo,const std::string&);
};
''' + method(native,'void UpdateBridge::Submit(') + '''
void Wait(const std::shared_ptr<Completion>& result){
 auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(5);
 while(!result->posts&&!result->errors&&std::chrono::steady_clock::now()<deadline)std::this_thread::sleep_for(std::chrono::milliseconds(1));
 assert(result->posts+result->errors==1);
}
int main(){
 for(int scenario=0;scenario<4;++scenario){
  Root root;auto file=root.Candidate();actual_work=root.path;calls=0;synchronous=scenario==1;pending={};
  {ub::Journal journal(root.path);journal.Prepare(Job(),file);journal.Released(journal.Load(id));}
  std::vector<std::function<void()>> tasks;
  auto bridge=std::make_shared<UpdateBridge>(root.path);
  bridge->schedule_=[&](std::function<void()> task){tasks.push_back(task);return true;};
  auto result=std::make_shared<Completion>();JQAsyncInfo info{result};bridge->Submit(info,id);
  assert(tasks.size()==1&&calls==0&&result->posts==0&&result->errors==0);
  {ub::Journal journal(root.path);assert(journal.Load(id).at("stage")=="stopping");}
  if(scenario==2)ub::Cancel(root.path,id);
  if(scenario==3){ub::Journal journal(root.path);ub::Fd dir(journal.Operation(id));assert(!mkdirat(dir.value,"install.v1.new",0700));}
  tasks[0]();
  if(scenario>=2){assert(calls==0&&result->errors==1);continue;}
  assert(calls==1);
  if(!synchronous){assert(result->posts==0&&result->errors==0);pending(0,JQuick::PackageInfo{});}
  Wait(result);assert(result->posts==1&&result->errors==0);
  {ub::Journal journal(root.path);auto record=journal.Load(id);assert(record.at("stage")=="unknown"&&record.at("pm_result")=="0");}
  auto repeated=std::make_shared<Completion>();bridge->Submit(JQAsyncInfo{repeated},id);tasks.back()();
  assert(calls==1&&repeated->errors==1);
 }
 pending={};
}
''')
    binary = Path(temporary)/'submit'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-pthread',
        '-I'+str(ROOT/'chromium/shared'),str(source),'-o',str(binary)],check=True,timeout=90)
    subprocess.run([str(binary)],check=True,timeout=30)
    print('Actual native submission: accepted fsync before SDK, delayed/synchronous callback, no premature Promise completion, cancel/write failure and duplicate denial passed')

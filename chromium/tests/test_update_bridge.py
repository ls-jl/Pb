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
"""Actual native update journal, POSIX files/locks/processes; no device mutation."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-update-bridge-test-') as scratch:
    binary = Path(scratch)/'bridge'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    '-I'+str(ROOT/'chromium/shared'),
                    str(ROOT/'chromium/tests/update_bridge_test.cc'), '-o', str(binary)],
                   check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
                    ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    # Compile the actual Falcon boundary's reaper without the vendor SDK. Real
    # children prove that a stale/reused PID is rejected before it is reaped.
    from test_mpp_video_encoder_rates import method
    native = (ROOT/'jsapi/src/jsapi_browser/BrowserUpdateBridge.cpp').read_text()
    source = Path(scratch)/'reap.cc'
    source.write_text('''#include "pen-update-bridge.h"
#include <sys/wait.h>
#include <cassert>
namespace ub=pen_update_bridge;
''' + method(native, 'void ReapSupervisor(') + '''
int main(){
  int pipefd[2];assert(!pipe(pipefd));pid_t child=fork();assert(child>=0);
  if(!child){close(pipefd[1]);char c;assert(read(pipefd[0],&c,1)==1);_exit(71);}
  close(pipefd[0]);auto born=ub::Birth(child);
  ub::Fields job{{"supervisor",std::to_string(child)},{"birth",std::to_string(born+1)}};
  bool denied=false;try{ReapSupervisor(job);}catch(...){denied=true;}assert(denied);
  assert(write(pipefd[1],"x",1)==1);close(pipefd[1]);
  siginfo_t info{};assert(!waitid(P_PID,child,&info,WEXITED|WNOWAIT));
  denied=false;try{ReapSupervisor(job);}catch(...){denied=true;}assert(denied);
  job["birth"]=std::to_string(born);ReapSupervisor(job);
  int status;assert(waitpid(child,&status,WNOHANG)<0&&errno==ECHILD);
  ReapSupervisor(job);
}
''')
    reaper = Path(scratch)/'reap'
    subprocess.run(['c++','-std=c++11','-O1','-g','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined','-fno-pie','-no-pie',
                    '-I'+str(ROOT/'chromium/shared'),str(source),'-o',str(reaper)],check=True,timeout=90)
    subprocess.run([str(reaper)],check=True,timeout=20)
    print('Actual Falcon reaper: stale birth rejected before live/zombie child reap; correct child and already-reaped exit passed')
    prepare = Path(scratch)/'prepare.cc'
    helpers = (ROOT/'chromium/tests/update_bridge_test.cc').read_text().split('int main(){')[0]
    prepare.write_text(helpers + '''
#include <chrono>
#include <thread>
''' + method(native,'void ReapSupervisor(') + '''
class UpdateBridge {
 public:
  bool available_=true;std::string workdir_;int copies=0,checks=0;
  explicit UpdateBridge(std::string path):workdir_(path){}
  void Prepare(const std::string& operation);
  void CopyVerifier(const std::string&){++copies;}
  bool Helper(const std::string&,const std::string&,bool){++checks;return true;}
};
''' + method(native,'void UpdateBridge::Prepare(') + '''
int main(){
  for(bool stale:{false,true}) {
    Root root;auto file=root.Candidate();int p[2];assert(!pipe(p));pid_t child=fork();assert(child>=0);
    if(!child){close(p[1]);char c;assert(read(p[0],&c,1)==1);_exit(stale?71:76);}
    close(p[0]);auto f=Job();f["supervisor"]=std::to_string(child);
    f["birth"]=std::to_string(ub::Birth(child)+(stale?1:0));
    {ub::Journal journal(root.path);journal.Prepare(f,file);journal.Released(f);}
    assert(write(p[1],"x",1)==1);close(p[1]);siginfo_t info{};
    assert(!waitid(P_PID,child,&info,WEXITED|WNOWAIT));
    UpdateBridge bridge(root.path);Denied([&]{bridge.Prepare(id);});
    assert(bridge.copies==0&&bridge.checks==0);
    {ub::Journal journal(root.path);assert(journal.Load(id).at("stage")=="failed");}
    Denied([&]{bridge.Prepare(id);});assert(bridge.copies==0&&bridge.checks==0);
    if(stale){int status;assert(waitpid(child,&status,0)==child);}
  }
}
''')
    barrier = Path(scratch)/'prepare'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra',
                    '-fsanitize=address,undefined','-fno-pie','-no-pie',
                    '-I'+str(ROOT/'chromium/shared'),str(prepare),'-o',str(barrier)],check=True,timeout=90)
    subprocess.run([str(barrier)],check=True,timeout=20)
    print('Actual Falcon preparation: bad exit and PID reuse persist failure; repeated Page cannot retry past a consumed failure')
    metadata = Path(scratch)/'metadata.cc'
    metadata.write_text('''#include "pen-update-bridge.h"
#include "jqutil_v2/jqbson.h"
// Only SDK reference-count atomics are host boundaries; JSON parsing is real.
extern "C" int32_t jquick_atomic_inc(volatile int32_t* p){return __atomic_fetch_add(p,1,__ATOMIC_SEQ_CST);}
extern "C" int32_t jquick_atomic_dec(volatile int32_t* p){return __atomic_fetch_sub(p,1,__ATOMIC_SEQ_CST);}
using namespace JQUTIL_NS;
namespace ub=pen_update_bridge;
''' + method(native,'Bson Metadata(') + '''
int main(int n,char**v){if(n!=2)return 2;try{return Metadata(v[1])["appid"].string_value()==ub::kAppId?0:1;}catch(...){return 1;}}
''')
    sdk = ROOT/'jsapi/iot-miniapp-sdk'
    reader = Path(scratch)/'metadata'
    subprocess.run(['c++','-std=c++11','-O1','-g','-Wall','-Wextra',
                    '-fsanitize=address,undefined','-fno-pie','-no-pie',
                    '-I'+str(ROOT/'chromium/shared'),'-I'+str(sdk/'include'),
                    str(metadata),str(sdk/'src/jqutil_v2/jqbson.cpp'),'-o',str(reader)],check=True,timeout=90)
    import json
    record = Path(scratch)/'manifest.json'
    record.write_text(json.dumps(dict(appid='8001237796221269',icon='a'*200000)))
    subprocess.run([str(reader),str(record)],check=True,timeout=20)
    record.write_text(json.dumps(dict(appid='8001237796221269',icon='a'*(4*1024*1024))))
    assert subprocess.run([str(reader),str(record)],timeout=20).returncode == 1
    record.write_text('{invalid')
    assert subprocess.run([str(reader),str(record)],timeout=20).returncode == 1
    record.unlink();os.mkfifo(record)
    assert subprocess.run([str(reader),str(record)],timeout=20).returncode == 1
    record.unlink();record.symlink_to(metadata)
    assert subprocess.run([str(reader),str(record)],timeout=20).returncode == 1
    print('Actual Falcon metadata reader and SDK JSON parser: >64KiB manifests accepted; >4MiB, malformed, FIFO and symlink rejected')
    status = Path(scratch)/'status.cc'
    status.write_text('''#include "pen-update-bridge.h"
#include "jqutil_v2/jqbson.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <filesystem>
#include <mutex>
extern "C" int32_t jquick_atomic_inc(volatile int32_t* p){return __atomic_fetch_add(p,1,__ATOMIC_SEQ_CST);}
extern "C" int32_t jquick_atomic_dec(volatile int32_t* p){return __atomic_fetch_sub(p,1,__ATOMIC_SEQ_CST);}
using namespace JQUTIL_NS;
namespace ub=pen_update_bridge;
bool metadata_valid=true;int api_capability=0;
Bson Metadata(const std::string&){return Bson::object{{"version","1.1.2"},{"appid",metadata_valid?ub::kAppId:"foreign"}};}
int ApiCapability(){return api_capability;}
class UpdateBridge {
 public:
  std::string current_version_,workspace_,workdir_,appid_=ub::kAppId;
  bool capability_checked_=false,probe_result=false;
  std::atomic<bool> available_{false};std::atomic<int> capability_probe_{-1};
  std::mutex capability_mutex_;
  std::chrono::steady_clock::time_point capability_retry_{};
  unsigned probes=0;
  bool Helper(const std::string&,const std::string&,bool){++probes;return probe_result;}
  Bson Status();std::string CapabilityNote()const;
};
''' + method(native,'std::string UpdateBridge::CapabilityNote(') + '\n' +
        method(native,'Bson UpdateBridge::Status(') + '''
int main(){
  char path[]="/tmp/pen-capability-XXXXXX";assert(mkdtemp(path));
  UpdateBridge bridge;bridge.workdir_=path;ub::Fd root(ub::Directory(path));
  const std::string session(32,'a');ub::Atomic(root.value,"browser-session",session+"\\n");
  auto note=[&]{return ub::Read(root.value,"update-bridge-capability",128);};
  assert(!bridge.Status()["available"].bool_value());assert(bridge.probes==1);
  assert(note()==session+"\\nunavailable\\nverifier_unavailable\\n");
  bridge.probe_result=true;bridge.Status();assert(bridge.probes==1&&!bridge.available_);
  bridge.capability_retry_={};assert(bridge.Status()["available"].bool_value());
  assert(bridge.probes==2&&note()==session+"\\nfalcon-v1\\n");
  struct stat before{},after{};assert(!fstatat(root.value,"update-bridge-capability",&before,0));
  bridge.Status();assert(!fstatat(root.value,"update-bridge-capability",&after,0));
  assert(before.st_ino==after.st_ino&&bridge.probes==2);
  const std::string next(32,'b');ub::Atomic(root.value,"browser-session",next+"\\n");
  bridge.Status();assert(note()==next+"\\nfalcon-v1\\n");
  ub::Atomic(root.value,"browser-session","invalid");bridge.Status();
  assert(note()==next+"\\nfalcon-v1\\n");
  for(int failure:{1,2}) {
    UpdateBridge missing;missing.workdir_=path;api_capability=failure;
    assert(!missing.Status()["available"].bool_value()&&missing.probes==0);
    assert(missing.capability_probe_==failure);
  }
  api_capability=0;metadata_valid=false;
  UpdateBridge foreign;foreign.workdir_=path;
  assert(!foreign.Status()["available"].bool_value()&&foreign.capability_probe_==4&&foreign.probes==0);
  metadata_valid=true;
  std::filesystem::remove_all(path);
}
''')
    capability = Path(scratch)/'status'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra',
                    '-fsanitize=address,undefined','-fno-pie','-no-pie',
                    '-I'+str(ROOT/'chromium/shared'),'-I'+str(sdk/'include'),
                    str(status),str(sdk/'src/jqutil_v2/jqbson.cpp'),'-o',str(capability)],check=True,timeout=90)
    subprocess.run([str(capability)],check=True,timeout=20)
    print('Actual Falcon capability status: bounded retry, late-session publication, unchanged marker not rewritten, invalid session ignored')
    api = Path(scratch)/'api.cc'
    api.write_text('''#include <cassert>
#include <cstring>
constexpr const char* kInstance="instance";constexpr const char* kInstall="install";
bool instance_symbol=true,install_symbol=true,manager=true;int installations=0;
void* Instance(){return manager?reinterpret_cast<void*>(1):nullptr;}
void Install(){++installations;}
void* PackageSymbol(const char* name){
  if(!std::strcmp(name,kInstance))return instance_symbol?reinterpret_cast<void*>(&Instance):nullptr;
  return install_symbol?reinterpret_cast<void*>(&Install):nullptr;
}
''' + method(native,'int ApiCapability(') + '''
int main(){
  assert(ApiCapability()==0);instance_symbol=false;assert(ApiCapability()==1);
  instance_symbol=true;install_symbol=false;assert(ApiCapability()==1);
  install_symbol=true;manager=false;assert(ApiCapability()==2);
  manager=true;assert(ApiCapability()==0&&installations==0);
}
''')
    probe=Path(scratch)/'api'
    subprocess.run(['c++','-std=c++11','-fsanitize=address,undefined','-fno-pie','-no-pie',
                    str(api),'-o',str(probe)],check=True,timeout=60)
    subprocess.run([str(probe)],check=True,timeout=10)
    capability_body=method((ROOT/'chromium/embedder/pen_update_verify_main.cc').read_text(), 'int RunRequest(')
    selftest=capability_body.split('if (mode=="capability") {',1)[1].split('if (mode=="prepare")',1)[0]
    assert 'Hash(' not in selftest and 'qualified' not in selftest and 'trial' not in selftest
    print('Actual API probe: missing symbols/null instance rejected; unknown firmware is not consulted; no install side effect')

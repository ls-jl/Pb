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

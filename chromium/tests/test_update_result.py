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
"""Real private result pipe, including the firmware's ignored-SIGCHLD policy."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-update-result-') as directory:
    source = Path(directory)/'result.cc'
    source.write_text('''#include "pen-update-result.h"
#include <cassert>
#include <signal.h>
#include <sys/wait.h>
#include <poll.h>
#include <chrono>
namespace result=pen_update_result;
int main(){
  const std::string nonce(32,'a');assert(result::Nonce(nonce));
  assert(!result::Nonce(std::string(32,'A'))&&!result::Nonce("../bad"));
  struct sigaction ignored{};ignored.sa_handler=SIG_IGN;
  assert(!sigaction(SIGCHLD,&ignored,nullptr));
  for(int code:{0,1,2}) {
    int pipefd[2];assert(!pipe2(pipefd,O_CLOEXEC|O_NONBLOCK));
    pid_t child=fork();assert(child>=0);
    if(!child){close(pipefd[0]);assert(result::Send(pipefd[1],nonce,code));close(pipefd[1]);_exit(code);}
    close(pipefd[1]);std::string bytes;bool eof=false;
    auto until=std::chrono::steady_clock::now()+std::chrono::seconds(5);
    while(!eof&&std::chrono::steady_clock::now()<until){
      assert(result::Drain(pipefd[0],bytes,eof));pollfd fd{pipefd[0],POLLIN|POLLHUP,0};poll(&fd,1,10);
    }
    assert(eof);close(pipefd[0]);
    assert(result::Success(bytes,eof,nonce,child)==(code==0));
    assert(!result::Success(bytes,eof,std::string(32,'b'),child));
    assert(!result::Success(bytes,eof,nonce,child+1));
    assert(!result::Success(bytes,false,nonce,child));
    int status;while(waitpid(child,&status,WNOHANG)==0)poll(nullptr,0,1);
    assert(errno==ECHILD);
  }
  assert(!result::Success(result::Frame(nonce,getpid(),0)+"x",true,nonce,getpid()));
  int pipefd[2];assert(!pipe2(pipefd,O_NONBLOCK|O_CLOEXEC));
  assert(!result::Channel(pipefd[0]));
  assert(write(pipefd[1],std::string(257,'x').data(),257)==257);
  std::string bytes;bool eof=false;assert(!result::Drain(pipefd[0],bytes,eof));close(pipefd[0]);close(pipefd[1]);
}
''')
    binary = Path(directory)/'result'
    subprocess.run(['c++','-std=c++11','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/shared'),
        str(source),'-o',str(binary)],check=True,timeout=90)
    subprocess.run([str(binary)],check=True,timeout=20)
    print('Actual verifier result pipe: SIGCHLD ignored/ECHILD, exact nonce/PID/result/EOF, wrong identity and overflow passed')
    from test_mpp_video_encoder_rates import method
    fixture = Path(directory)/'verifier.cc'
    fixture.write_text('''#include "pen-update-result.h"
int main(int n,char**v){if(n!=5)return 2;std::string mode=v[1],nonce=v[4];
if(mode=="missing")_exit(0);
if(mode=="nonce")nonce=std::string(32,'b');
if(mode=="pid"){auto text=pen_update_result::Frame(nonce,getpid()+1,0);write(3,text.data(),text.size());_exit(0);}
int code=mode=="bad"?1:mode=="enabled"?2:0;bool ok=pen_update_result::Send(3,nonce,code);close(3);_exit(ok?code:2);}
''')
    verifier = Path(directory)/'pen-update-verify'
    includes = ['-I'+str(ROOT/'chromium/shared')]
    subprocess.run(['c++','-std=c++11','-O1',*includes,str(fixture),'-o',str(verifier)],check=True,timeout=90)
    verifier.chmod(0o755)
    native = (ROOT/'jsapi/src/jsapi_browser/BrowserUpdateBridge.cpp').read_text()
    rng = (ROOT/'jsapi/src/jsapi_browser/BrowserSpawn.cpp').read_text()
    runner = Path(directory)/'runner.cc'
    helper_body = method(native,'bool UpdateBridge::Helper(')
    runner.write_text('''#include "pen-update-bridge.h"
#include "pen-update-result.h"
#include <cstdio>
#include <cassert>
#include <chrono>
#include <memory>
#include <vector>
#include <thread>
#include <signal.h>
#include <spawn.h>
#include <sys/wait.h>
namespace ub=pen_update_bridge;
namespace process {
''' + method(rng,'bool newSessionId(') + '''
}
class UpdateBridge {
 public:
  std::string workdir_,runtime_,data_;bool trial_=false;
  bool Helper(const std::string&,const std::string&,bool,int* = nullptr);
};
''' + helper_body + '''
int main(int n,char**v){assert(n==2);UpdateBridge bridge;bridge.workdir_=bridge.runtime_=bridge.data_=v[1];
for(auto action:{SIG_DFL,SIG_IGN}) {
  struct sigaction sa{};sa.sa_handler=action;assert(!sigaction(SIGCHLD,&sa,nullptr));
  assert(bridge.Helper("good","",false));
  int startup=-1;
  assert(bridge.Helper("good","",false,&startup) && startup==0);
  assert(bridge.Helper("enabled","",false,&startup) && startup==2);
  assert(!bridge.Helper("enabled","",false)); // An enabled preference cannot grant update installation.
  assert(!bridge.Helper("bad","",false,&startup));
  for(const char* mode:{"bad","missing","nonce","pid"})assert(!bridge.Helper(mode,"",false));
}}
''')
    executable = Path(directory)/'runner'
    subprocess.run(['c++','-std=c++11','-O1','-g','-Wall','-Wextra',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-pthread',*includes,
        str(runner),'-o',str(executable)],check=True,timeout=90)
    subprocess.run([str(executable),directory],check=True,timeout=30)
    print('Actual Falcon Helper runner: normal and ignored SIGCHLD; good, bad, missing and forged nonce/PID completion passed')

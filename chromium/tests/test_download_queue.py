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
"""Execute production queue scheduling; network and modal boundaries are mocked."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_downloads.cc').read_text()
fixture=r'''
#include <cassert>
#include <deque>
#include <map>
#include <memory>
#include <string>
#include <vector>
namespace base {template<class... T>int BindOnce(T&&...){return 0;}}
namespace pen {
struct Row {std::string state="queued";};
struct Job {Row row;bool resume_queued=false;};
struct Document {bool live=true;void* AsRenderFrameHostIfValid(){return live?this:nullptr;}};
struct Pending {Document document;};
struct Prompt {bool enabled=true;int calls=0;explicit operator bool()const{return enabled;}void Run(Row&,int){++calls;}};
struct Dismiss {int calls=0;explicit operator bool()const{return true;}void Run(){++calls;}};
struct Weak {void* GetWeakPtr(){return nullptr;}};
struct Downloads {
 bool stopping_=false,ready_=true;Prompt prompt_;Dismiss dismiss_;Weak weak_;
 std::string shown_;std::deque<std::string> consent_queue_,start_queue_;
 std::map<std::string,std::unique_ptr<Job>> jobs_;
 std::map<std::string,std::unique_ptr<Pending>> pending_;
 std::vector<std::string> started,resumed,rejected;
 Job* Find(const std::string& id){auto it=jobs_.find(id);return it==jobs_.end()?nullptr:it->second.get();}
 void ResolveConsent(std::string,bool){}
 void Notify(){}
 void Reject(std::string id,std::string){
   rejected.push_back(id);if(auto* j=Find(id))j->row.state="cancelled";pending_.erase(id);
   if(shown_==id){shown_.clear();dismiss_.Run();}
 }
 void Begin(std::string id){started.push_back(id);}
 void Resume(std::string id){resumed.push_back(id);Find(id)->row.state="starting";}
 void Add(std::string id,bool consent=false){jobs_[id]=std::make_unique<Job>();if(consent){pending_[id]=std::make_unique<Pending>();consent_queue_.push_back(id);}else start_queue_.push_back(id);}
 void Pump();
};
ACTIVE
PRODUCTION
}
int main(){
 {
  pen::Downloads d;for(auto id:{"one","two","three","four"})d.Add(id);
  d.Pump();assert(d.started.size()==2 && d.start_queue_.size()==2);
  d.Pump();assert(d.started.size()==2);
  d.Find("one")->row.state="paused";d.Pump();assert(d.started.size()==3 && d.start_queue_.size()==1);
  d.Find("two")->row.state="complete";d.Pump();assert(d.started.size()==4 && d.start_queue_.empty());
 }
 {
  pen::Downloads d;d.Add("one");d.Add("two");d.Add("resume");d.Find("resume")->resume_queued=true;
  d.Pump();assert(d.resumed.empty());d.Find("two")->row.state="failed";d.Pump();
  assert(d.resumed==std::vector<std::string>{"resume"} && !d.Find("resume")->resume_queued);
 }
 {
  pen::Downloads d;d.Add("gone",true);d.Add("first",true);d.Add("next",true);
  d.pending_["gone"]->document.live=false;d.Pump();
  assert(d.rejected==std::vector<std::string>{"gone"} && d.shown_=="first" && d.prompt_.calls==1);
  d.Pump();assert(d.prompt_.calls==1);
  d.pending_["first"]->document.live=false;d.Pump();
  assert(d.dismiss_.calls==1 && d.shown_=="next" && d.prompt_.calls==2);
  d.Pump();assert(d.dismiss_.calls==1 && d.prompt_.calls==2);
 }
 for(int gate=0;gate<3;++gate){
  pen::Downloads d;d.Add("one");d.Add("prompt",true);
  if(gate==0)d.stopping_=true;else if(gate==1)d.ready_=false;else d.prompt_.enabled=false;
  d.Pump();assert(d.started.empty() && d.prompt_.calls==0);
 }
 {
  pen::Downloads d;d.Add("shown",true);d.Add("hidden",true);d.Pump();
  d.pending_["hidden"]->document.live=false;d.Pump();
  assert(d.rejected==std::vector<std::string>{"hidden"} && d.shown_=="shown" && !d.dismiss_.calls);
 }
 {
  pen::Downloads d;d.Add("stale");d.Add("cancelled");d.Add("ok");d.jobs_.erase("stale");
  d.Find("cancelled")->row.state="cancelled";d.Pump();assert(d.started==std::vector<std::string>{"ok"});
 }
}
'''
with tempfile.TemporaryDirectory(prefix='pb-download-queue-') as folder:
    cpp=Path(folder)/'test.cc';binary=Path(folder)/'test'
    cpp.write_text(fixture.replace('ACTIVE',method(source,'bool Active(')).replace('PRODUCTION',method(source,'void Downloads::Pump()')))
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(cpp),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Actual download queue: two active, one prompt, stale documents, resume and shutdown gates passed; transport mocked')

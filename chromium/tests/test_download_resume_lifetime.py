"""Execute the production resume reply against mocked manager/network boundaries.

Real descriptor duplication; stale task, cancellation and shutdown gates run
under ASan/UBSan. This does not certify Chromium HTTP transport or device IO.
"""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_downloads.cc').read_text()
fixture=r'''
#include <cassert>
#include <cstdint>
#include <fcntl.h>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>
#include <unistd.h>
struct GURL {std::string text;explicit GURL(std::string value):text(std::move(value)){}};
namespace base {
struct FilePath {std::string value;explicit FilePath(std::string s):value(std::move(s)){}};
struct File {
  int value=-1;File()=default;explicit File(int fd):value(fd){}
  File(File&& other):value(std::exchange(other.value,-1)){}
  File& operator=(File&& other){if(value>=0)close(value);value=std::exchange(other.value,-1);return *this;}
  ~File(){if(value>=0)close(value);}bool IsValid()const{return value>=0;}
};
struct Uuid {static Uuid GenerateRandomV4(){return {};}std::string AsLowercaseString()const{return "new-guid";}};
}
namespace download {
struct DownloadUrlParameters {
  GURL url;std::string guid,method,etag,hash,path;bool range=false,initiated=true;int64_t offset=0;base::File file;
  DownloadUrlParameters(GURL value,int):url(std::move(value)){}
  void set_guid(std::string v){guid=std::move(v);}void set_method(std::string v){method=std::move(v);}
  void set_etag(std::string v){etag=std::move(v);}void set_use_if_range(bool v){range=v;}
  void set_offset(int64_t v){offset=v;}void set_hash_of_partial_file(std::string v){hash=std::move(v);}
  void set_file_path(base::FilePath v){path=std::move(v.value);}void set_file(base::File v){file=std::move(v);}
  void set_content_initiated(bool v){initiated=v;}
  template<class T>void set_hash_state(T state){assert(state);}
};
}
namespace pen {
constexpr int kDownloadTraffic=0;
namespace downloads {
struct Directory {std::string Path(const std::string& leaf){return "/owned/"+leaf;}};
struct Identity {std::string name="part";};
struct Descriptor {int value=-1;int get()const{return value;}};
struct Hash {std::unique_ptr<Hash> Clone(){return std::make_unique<Hash>();}};
struct Lease {std::shared_ptr<Directory> directory=std::make_shared<Directory>();Identity identity;Descriptor fd;
  std::unique_ptr<Hash> hash=std::make_unique<Hash>();};
}
struct Row {std::string state="starting",error;int64_t received=0;};
struct Job {Row row;uint64_t operation=9;bool package=false,resuming=false;std::string guid,url="https://example.test/file",etag="\"v1\"";};
struct Manager {std::vector<std::unique_ptr<download::DownloadUrlParameters>> started;
  void DownloadUrl(std::unique_ptr<download::DownloadUrlParameters> p){started.push_back(std::move(p));}};
struct Downloads {
  Job job;Manager manager;Manager* manager_=&manager;bool stopping_=false;int notifications=0,stores=0;
  std::shared_ptr<std::map<std::string,std::shared_ptr<downloads::Lease>>> leases_=std::make_shared<std::map<std::string,std::shared_ptr<downloads::Lease>>>();
  Job* Find(const std::string& id){return id=="owned"?&job:nullptr;}
  void Notify(){++notifications;}
  void StartStore(Job&,std::shared_ptr<downloads::Lease>){++stores;}
  void ResumePrepared(std::string,uint64_t,std::shared_ptr<downloads::Lease>,int64_t,std::string);
};
PRODUCTION
}
int main() {
  auto lease=std::make_shared<pen::downloads::Lease>();lease->fd.value=open("/dev/null",O_RDONLY);assert(lease->fd.value>=0);
  for(const auto* state:{"cancelled","paused","complete","downloading","queued"}) {
    pen::Downloads d;d.job.row.state=state;d.ResumePrepared("owned",9,lease,100,std::string(32,'a'));
    assert(d.manager.started.empty() && d.leases_->empty() && d.stores==0 && d.notifications==0);
  }
  for(uint64_t generation:{0,8,10}) {
    pen::Downloads d;d.ResumePrepared("owned",generation,lease,100,std::string(32,'a'));
    assert(d.manager.started.empty() && d.leases_->empty());
  }
  {pen::Downloads d;d.stopping_=true;d.ResumePrepared("owned",9,lease,100,"hash");assert(d.manager.started.empty());}
  {pen::Downloads d;d.manager_=nullptr;d.ResumePrepared("owned",9,lease,100,"hash");assert(d.manager.started.empty());}
  {pen::Downloads d;d.ResumePrepared("other",9,lease,100,"hash");assert(d.manager.started.empty());}
  {pen::Downloads d;d.ResumePrepared("owned",9,{},100,"hash");assert(d.job.row.state=="failed" && d.manager.started.empty());}
  {pen::Downloads d;d.ResumePrepared("owned",9,lease,0,"hash");assert(d.job.row.state=="failed" && d.manager.started.empty());}
  {
    pen::Downloads d;auto invalid=std::make_shared<pen::downloads::Lease>();
    d.ResumePrepared("owned",9,invalid,100,"hash");assert(d.job.row.error=="download_storage_failed" && d.manager.started.empty());
  }
  {
    pen::Downloads d;d.ResumePrepared("owned",9,lease,100,std::string(32,'a'));assert(d.manager.started.size()==1);
    const auto& request=*d.manager.started[0];assert(request.method=="GET" && request.range && !request.initiated &&
        request.offset==100 && request.etag=="\"v1\"" && request.path=="/owned/part" && request.file.IsValid());
    assert(d.job.resuming && d.job.row.received==100);
  }
  {pen::Downloads d;d.job.package=true;d.ResumePrepared("owned",9,lease,100,"hash");assert(d.stores==1 && d.manager.started.empty());}
  close(lease->fd.value);
}
'''
with tempfile.TemporaryDirectory(prefix='pb-download-reply-') as folder:
    path=Path(folder)/'test.cc';binary=Path(folder)/'test'
    path.write_text(fixture.replace('PRODUCTION',method(source,'void Downloads::ResumePrepared(')))
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                    '-fno-pie','-no-pie',str(path),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production resume reply: stale/cancelled/shutdown/invalid-FD cases cannot restart a transfer; transport mocked')

# Keep the scheduler regression on the same existing download-test entry point.
import runpy
runpy.run_path(str(Path(__file__).with_name('test_download_queue.py')), run_name='__main__')

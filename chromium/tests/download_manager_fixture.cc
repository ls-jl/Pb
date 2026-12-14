// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production Downloads methods with a deterministic UI clock and task runner.
// The network moves the actual duplicated descriptor into the response.
#include "pen_download_files.h"
#include "pen_download_policy.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <deque>
#include <fcntl.h>
#include <functional>
#include <map>
#include <optional>
#include <unistd.h>
#include <utility>

#define FROM_HERE 0
struct GURL {
  std::string text;
  explicit GURL(std::string value):text(std::move(value)){}
  bool operator==(const GURL&)const=default;
  bool SchemeIsHTTPOrHTTPS()const{return text.starts_with("https://");}
  bool SchemeIsBlob()const{return false;}
  bool SchemeIs(const char*)const{return false;}
  std::string spec()const{return text;}
};
namespace base {
template<class T>using WeakPtr=T*;
template<class T>struct OnceCallback {
  std::function<T> task;
  void Run(bool ok){task(ok);}
  void operator()(bool ok){Run(ok);}
};
using std::bind_front;
template<class... A>auto BindOnce(A&&... args){return bind_front(std::forward<A>(args)...);}
template<class... A>auto BindRepeating(A&&... args){return bind_front(std::forward<A>(args)...);}
struct TimeTicks {
  static inline int clock=100;
  int seconds=0;
  static TimeTicks Now(){return {clock};}
  TimeTicks operator-(TimeTicks other)const{return {seconds-other.seconds};}
  bool operator<(TimeTicks other)const{return seconds<other.seconds;}
  double InSecondsF()const{return seconds;}
};
TimeTicks Seconds(int n){return {n};}
struct Timer {
  std::function<void()> tick;
  bool IsRunning()const{return !!tick;}
  void Start(int,TimeTicks interval,std::function<void()> f){
    assert(!tick && interval.seconds==1);tick=std::move(f);
  }
  void Stop(){tick={};}
  void Step(){assert(tick);++TimeTicks::clock;auto run=tick;run();}
};
struct FilePath {
  std::string path;
  const std::string& value()const{return path;}
  FilePath BaseName()const{return *this;}
};
struct File {
  int fd=-1;
  File()=default;explicit File(int value):fd(value){}
  File(File&& other):fd(std::exchange(other.fd,-1)){}
  File& operator=(File&& other){std::swap(fd,other.fd);return *this;}
  ~File(){if(fd>=0)close(fd);}
  bool IsValid()const{return fd>=0;}
  int GetPlatformFile()const{return fd;}
};
struct Uuid {
  static Uuid GenerateRandomV4(){return {};}
  std::string AsLowercaseString()const{static int n=0;return "guid-"+std::to_string(++n);}
};
std::string HexEncodeLower(const std::string& raw){
  constexpr char hex[]="0123456789abcdef";
  std::string out;
  for(unsigned char c:raw){out+=hex[c>>4];out+=hex[c&15];}
  return out;
}
bool IsStringUTF8(const std::string&){return true;}
std::string UTF16ToUTF8(const std::u16string&){return {};}
template<size_t N>std::string HexEncodeLower(const std::array<uint8_t,N>& bytes){
  return HexEncodeLower(std::string(bytes.begin(),bytes.end()));
}
std::string NumberToString(int64_t n){return std::to_string(n);}
struct DictValue {
  std::map<std::string,std::string> fields;
  void Set(std::string key,std::string value){fields[key]=value;}
};
std::optional<std::string> WriteJson(const DictValue& v){return v.fields.at("state")+":"+v.fields.at("bytes");}
}
namespace crypto::hash {constexpr size_t kSha256Size=32;}
namespace net {
template<class... A>base::FilePath GenerateFileName(A...){return {"file"};}
}
namespace url {struct Origin{};}
namespace ui {struct PageTransition{};}
namespace content {
struct WebContents {struct Getter {bool valid=true;bool Run()const{return valid;}};};
struct CheckDownloadAllowedCallback {bool& result;void Run(bool value){result=value;}};
struct Document {bool live=true;bool AsRenderFrameHostIfValid(){return live;}};
struct RenderFrameHost {
  static RenderFrameHost* FromID(int,int){static RenderFrameHost frame;return &frame;}
  bool IsActive(){return true;}
  RenderFrameHost& GetLastCommittedOrigin(){return *this;}
  std::string Serialize(){return "example.test";}
  Document GetWeakDocumentPtr(){return {};}
};
}
namespace download {
enum DownloadInterruptReason {DOWNLOAD_INTERRUPT_REASON_NONE,DOWNLOAD_INTERRUPT_REASON_USER_CANCELED};
std::string DownloadInterruptReasonToString(int){return "download_interrupted";}
struct Save {
  base::FilePath file_path;
  base::File file;
  std::string hash_of_partial_file;
  std::u16string suggested_name;
  int64_t offset=0;
  int64_t GetStartingFileWriteOffset()const{return offset;}
};
struct DownloadUrlParameters {
  GURL url;std::string guid,method,etag,hash,path;bool range=false,initiated=true;
  int64_t offset=0;base::File file;
  std::function<void(std::nullptr_t,DownloadInterruptReason)> failed;
  DownloadUrlParameters(GURL value,int):url(std::move(value)){}
  void set_guid(std::string v){guid=std::move(v);}void set_method(std::string v){method=std::move(v);}
  void set_etag(std::string v){etag=std::move(v);}void set_use_if_range(bool v){range=v;}
  void set_offset(int64_t v){offset=v;}void set_hash_of_partial_file(std::string v){hash=std::move(v);}
  void set_file_path(base::FilePath v){path=std::move(v.path);}void set_file(base::File v){file=std::move(v);}
  void set_content_initiated(bool v){initiated=v;}
  template<class T>void set_hash_state(T state){assert(state);}
  template<class T>void set_callback(T cb){failed=std::move(cb);}
};
}
namespace pen {
std::string String(const base::DictValue& v,const char* name){return v.fields.at(name);}
int64_t Number(const base::DictValue& v,const char* name){return std::stoll(String(v,name));}
constexpr int kDownloadTraffic=0;
const std::string kHash(32,'a');
const std::string kPart=".pb-download-owned.part";
bool Strong(const std::string&);
std::string NewId(){return "fresh";}
struct Headers {
  int status=206;
  int64_t first=100,last=199,total=200;
  int response_code()const{return status;}
  bool GetContentRangeFor206(int64_t* a,int64_t* b,int64_t* c)const{*a=first;*b=last;*c=total;return true;}
};
struct Info {
  std::unique_ptr<download::Save> save_info=std::make_unique<download::Save>();
  std::unique_ptr<Headers> response_headers=std::make_unique<Headers>();
  int result=0,render_process_id=1,render_frame_id=1;
  std::string guid,method="GET",etag="\"v1\"",content_disposition,mime_type;
  int64_t offset=0,total_bytes=100;
  bool is_new_download=true;
  std::vector<GURL> url_chain={GURL("https://example.test/file")};
  const GURL& url()const{return url_chain.back();}
};
struct Ready {
  int* result=nullptr;
  Ready()=default;Ready(int& out):result(&out){}
  void Run(std::unique_ptr<Info> info){assert(result && *result==-1);*result=info->result;}
};
struct Item {
  enum State {IN_PROGRESS,COMPLETE,CANCELLED,INTERRUPTED} state=IN_PROGRESS;
  bool paused=false;
  int64_t bytes=100,speed=0;
  std::string guid;
  const std::string& GetGuid(){return guid;}
  State GetState(){return state;}
  bool IsPaused(){return paused;}
  std::function<void()> updated;
  void Pause(){paused=true;updated();}
  void Resume(bool){paused=false;updated();}
  void Cancel(bool){state=CANCELLED;}
  void Remove(){}
  void AddObserver(void*){}
  void RemoveObserver(void*){}
  int64_t GetReceivedBytes(){return bytes;}
  int64_t GetTotalBytes(){return 100;}
  int64_t CurrentSpeed(){return speed;}
  int GetLastReason(){return 0;}
  base::FilePath GetTargetFilePath(){return {"published"};}
  std::string GetHash(){return kHash;}
};
namespace content_mock {
struct Manager {
  std::vector<std::unique_ptr<download::DownloadUrlParameters>> started;
  void DownloadUrl(std::unique_ptr<download::DownloadUrlParameters> p){started.push_back(std::move(p));}
};
}
struct Folder {
  int scans=0,deletes=0;bool valid=true;
  downloads::FileIdentity part={kPart,1,2,110,0};
  bool Inspect(const std::string& name,downloads::FileIdentity* file){
    *file=part;return name==part.name;
  }
  std::vector<downloads::FileIdentity> entries;
  std::string Path(const std::string& name){return "/owned/"+name;}
  bool Delete(const downloads::FileIdentity&){++deletes;return true;}
  bool List(std::vector<downloads::FileIdentity>* files){++scans;*files=entries;return valid;}
};
namespace downloads {
struct Lease {
  std::shared_ptr<Folder> directory=std::make_shared<Folder>();
  FileIdentity identity={kPart,1,2,100,0};
  struct Descriptor {int value=-1;int get()const{return value;}} fd;
  int64_t bytes=100;
  struct Hash {
    std::unique_ptr<Hash> Clone(){return std::make_unique<Hash>();}
    void Finish(std::array<uint8_t,32>& value){value.fill('a');}
  };
  std::unique_ptr<Hash> hash=std::make_unique<Hash>();
  bool keep=false;
};
}
struct Disk {
  std::shared_ptr<Folder> directory=std::make_shared<Folder>();
  struct Database {
    std::vector<std::string> writes,erased;
    bool Put(const std::string&,std::string json){writes.push_back(json);return true;}
    bool EraseMany(const std::vector<std::string>& ids){erased=ids;return true;}
  } database;
};
struct IO {
  std::deque<std::function<void()>> replies;
  template<class T>void PostTask(int,T task){task();}
  template<class T,class R>void PostTaskAndReplyWithResult(int,T task,R reply){
    auto result=task();
    replies.push_back([reply,result]()mutable{reply(std::move(result));});
  }
  void Reply(){auto cb=std::move(replies.front());replies.pop_front();cb();}
  void Drain(){while(!replies.empty())Reply();}
};
#include "download_row.inc"
struct Downloads {
  struct Callback {
    int calls=0;bool enabled=true;
    explicit operator bool()const{return enabled;}
    template<class... A>void Run(A&&...){++calls;}
    void Run(std::string,std::string){++calls;}
    void Reset(){enabled=false;}
  };
  struct Job {
    DownloadRow row;
    std::string guid,url="https://example.test/file",etag="\"v1\"",method="GET",hash=base::HexEncodeLower(kHash);
    downloads::FileIdentity file;
    Item* item=nullptr;
    bool accepted=false,package=false,resume_queued=false;
    int64_t retained=0;
    std::optional<uint64_t> resume_operation;
    int resume_fd=-1;
    std::shared_ptr<std::atomic_bool> resume_read;
    std::unique_ptr<int> transfer;
    Callback store_done;
    int64_t transferred=0,saved_bytes=0,saved_total=0;
    base::TimeTicks sampled_at,saved_at;
    base::DictValue Encode()const{
      base::DictValue result;
      result.Set("state",row.state);result.Set("bytes",std::to_string(row.received));
      result.Set("file",file.name);result.Set("device",std::to_string(file.device));
      result.Set("inode",std::to_string(file.inode));return result;
    }
#include "download_job.inc"
  };
  struct Pending {
    std::unique_ptr<Info> info;
    content::Document document;
    Ready done;
  };
  struct Weak {Downloads* owner;Downloads* GetWeakPtr(){return owner;}} weak_{this};
  std::map<std::string,std::unique_ptr<Job>> jobs_;
  std::map<std::string,std::unique_ptr<Pending>> pending_;
  std::map<std::string,std::string> guid_index_;
  std::deque<std::string> consent_queue_,start_queue_;
  std::vector<DownloadRow> rows_;
  std::vector<downloads::FileIdentity> files_;
  std::string error_,shown_,notified_error_;
  bool stopping_=false,ready_=true,listing_=false,refresh_pending_=false,notified_ready_=false;
  Callback changed_,dismiss_,prompt_;
  struct Network {void Cancel(){}} catalog_network_;
  bool guest_=false;
  base::Timer timer_;
  std::shared_ptr<Disk> disk_=std::make_shared<Disk>();
  std::shared_ptr<IO> io_=std::make_shared<IO>();
  std::shared_ptr<std::map<std::string,std::shared_ptr<downloads::Lease>>> leases_=
      std::make_shared<std::map<std::string,std::shared_ptr<downloads::Lease>>>();
  content_mock::Manager manager;
  content_mock::Manager* manager_=&manager;
  int stores=0,starts=0,checkpoints=0,reads=0;
  void StartStore(Job&,std::shared_ptr<downloads::Lease>){++stores;}
  void ResolveConsent(std::string,bool){}
  void Begin(std::string){++starts;}
  void Resume(const std::string&);
  void ReadPartial(Job& current){assert(current.resume_read && current.resume_read->load());++reads;}
  void Checkpoint(std::string){++checkpoints;}
  Job* Find(const std::string&);
  Job* ByGuid(const std::string&);
  void AssignGuid(Job&);
  void ClearGuid(Job&);
  bool AtCapacity()const;
  bool AdmitResume(const Info&);
  void CheckDownloadAllowed(const content::WebContents::Getter&,const GURL&,const std::string&,
      std::optional<url::Origin>,bool,bool,const std::string&,std::optional<ui::PageTransition>,
      content::CheckDownloadAllowedCallback);
  void PrepareDownloadFile(std::unique_ptr<Info>,Ready);
  void FailStart(Job&,std::string);
  void ResumePrepared(std::string,uint64_t,std::shared_ptr<downloads::Lease>,int64_t,std::string);
  void Tick();
  void Notify(bool=false);
  void Pump();
  void Reject(std::string,std::string);
  void Cancel(const std::string&,uint64_t);
  void DiscardPartial(Job&);
  void Pause(const std::string&);
  void SampleItem(Job&);
  void Snapshot(Job&,bool=false);
  void OnDownloadCreated(content_mock::Manager*,Item*);
  void OnDownloadUpdated(Item*);
  void RefreshFiles();
  void ForgetFinished();
  void Stop(base::OnceCallback<void(bool)>);
  bool CanForgetFinished()const;

  Job& Add(std::string id,std::string state){
    auto& job=jobs_[id];job=std::make_unique<Job>();job->row.id=id;job->row.state=state;
    return *job;
  }
  Job& job=Add("owned","starting");
  Downloads(){
    job.accepted=true;job.row.operation=9;job.row.received=100;job.row.total=200;job.file={kPart,1,2,100,0};
    job.resume_read=std::make_shared<std::atomic_bool>(true);
  }
  std::unique_ptr<Info> Response(const std::shared_ptr<downloads::Lease>& lease){
    lease->directory=disk_->directory;
    ResumePrepared("owned",job.row.operation,lease,100,kHash);
    auto& request=*manager.started.back();
    assert(request.method=="GET" && request.range && !request.initiated && request.offset==100 &&
           request.etag=="\"v1\"" && request.path=="/owned/"+kPart && request.file.IsValid());
    auto info=std::make_unique<Info>();
    info->guid=request.guid;info->save_info->file=std::move(request.file);
    info->offset=info->save_info->offset=request.offset;
    info->save_info->file_path.path=request.path;info->save_info->hash_of_partial_file=request.hash;
    return info;
  }
};
} // namespace pen
namespace content {using DownloadManager=pen::content_mock::Manager;}
namespace pen {
#include "download_methods.inc"

using Part=std::shared_ptr<downloads::Lease>;
void Lifetime(const Part& lease) {
  for(const auto* state:{"cancelled","paused","complete","downloading","queued"}) {
    Downloads d;d.job.row.state=state;d.ResumePrepared("owned",9,lease,100,kHash);
    assert(d.manager.started.empty() && d.leases_->empty() && d.stores==0 && !d.changed_.calls);
  }
  for(uint64_t generation:{0,8,10}) {
    Downloads d;d.ResumePrepared("owned",generation,lease,100,kHash);
    assert(d.manager.started.empty() && d.leases_->empty());
  }
  {Downloads d;d.stopping_=true;d.ResumePrepared("owned",9,lease,100,kHash);assert(d.manager.started.empty());}
  {Downloads d;d.manager_=nullptr;d.ResumePrepared("owned",9,lease,100,kHash);assert(d.manager.started.empty());}
  {Downloads d;d.ResumePrepared("other",9,lease,100,kHash);assert(d.manager.started.empty());}
  {Downloads d;d.ResumePrepared("owned",9,{},100,kHash);assert(d.job.row.state=="failed" && d.manager.started.empty());}
  {Downloads d;d.ResumePrepared("owned",9,lease,0,kHash);assert(d.job.row.state=="failed" && d.manager.started.empty());}
  {
    Downloads d;auto invalid=std::make_shared<downloads::Lease>();invalid->directory=d.disk_->directory;
    d.Add("second","downloading");d.Add("third","queued");d.start_queue_.push_back("third");
    d.ResumePrepared("owned",9,invalid,100,kHash);
    assert(d.job.row.error=="download_storage_failed" && d.manager.started.empty() && d.starts==1);
  }
  {Downloads d;d.job.package=true;lease->directory=d.disk_->directory;d.ResumePrepared("owned",9,lease,100,kHash);
    assert(d.stores==1 && d.manager.started.empty());}
  {
    Downloads d;auto info=d.Response(lease);auto guid=info->guid;
    assert(d.job.resume_operation==9 && d.ByGuid(guid)==&d.job);
    d.ResumePrepared("owned",9,lease,100,kHash);assert(d.manager.started.size()==1);
    d.Cancel("owned",8);assert(d.ByGuid(guid)==&d.job && !d.disk_->directory->deletes);
    d.Cancel("owned",9);
    assert(!d.ByGuid(guid) && d.leases_->empty() && d.disk_->directory->deletes==1);
    int result=-1;d.PrepareDownloadFile(std::move(info),{result});
    assert(result==download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED && d.job.row.state=="cancelled");
    Item late;late.guid=guid;d.OnDownloadCreated(d.manager_,&late);d.OnDownloadUpdated(&late);
    assert(!d.job.item && !d.prompt_.calls && d.jobs_.size()==1);
    d.ForgetFinished();assert(d.jobs_.empty() && d.guid_index_.empty());
  }
  {
    Downloads d;auto old=d.Response(lease);auto old_guid=old->guid;
    ++d.job.row.operation;
    assert(!d.AdmitResume(*old) && d.job.row.state=="starting");
    d.job.resume_read=std::make_shared<std::atomic_bool>(true);
    auto current=d.Response(lease);
    d.manager.started[0]->failed(nullptr,download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED);
    assert(!d.ByGuid(old_guid) && !d.AdmitResume(*old) && d.AdmitResume(*current));
    assert(!d.AdmitResume(*current) && d.job.row.state=="starting");
  }
}
void Admission(const Part& lease) {
  for(auto [jobs,pending]:{std::pair{1000,0},{9,8},{1000,8}}) {
    Downloads d;
    for(int i=1;i<jobs;++i)d.Add(std::to_string(i),"paused");
    for(int i=1;i<=pending;++i)d.pending_[std::to_string(i)]=std::make_unique<Downloads::Pending>();
    bool allowed=false;
    d.CheckDownloadAllowed({},GURL(d.job.url),"GET",{},false,false,"",{},{allowed});
    assert(allowed);
    d.CheckDownloadAllowed({false},GURL(d.job.url),"GET",{},false,false,"",{},{allowed});
    assert(!allowed);
    d.CheckDownloadAllowed({},GURL("file:///untrusted"),"GET",{},false,false,"",{},{allowed});
    assert(!allowed);
    int result=-1;
    d.PrepareDownloadFile(std::make_unique<Info>(),{result});
    assert(result==download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED && d.error_=="download_queue_full");
    d.job.row.state="paused";d.job.row.resumable=true;d.Resume("owned");
    assert(d.job.row.state=="starting" && d.reads==1 && d.job.row.operation==10);
    result=-1;auto info=d.Response(lease);d.PrepareDownloadFile(std::move(info),{result});
    assert(result==0 && !d.job.resume_operation && !d.prompt_.calls);
    assert(d.jobs_.size()==size_t(jobs) && d.pending_.size()==size_t(pending));
  }
  {
    Downloads d;d.Add("first","downloading");d.Add("second","starting");
    d.job.row.state="failed";d.job.row.resumable=true;d.Resume("owned");
    assert(d.job.row.state=="queued" && d.start_queue_.size()==1 && !d.reads);
    d.Find("second")->row.state="failed";d.Pump();
    assert(d.job.row.state=="starting" && d.reads==1 && d.start_queue_.empty());
    const auto operation=d.job.row.operation;
    d.Cancel("owned",operation);d.ResumePrepared("owned",operation,lease,100,kHash);
    assert(d.manager.started.empty() && d.job.row.state=="cancelled");
  }
  for(int test=0;test<4;++test) {
    Downloads d;d.job.row.state="paused";d.job.row.resumable=true;
    if(test==0)d.job.accepted=false;
    if(test==1)d.job.method="POST";
    if(test==2)d.job.etag="W/\"v1\"";
    if(test==3)d.job.file.name=".pb-download-someone-else.part";
    d.Resume("owned");assert(!d.reads && d.start_queue_.empty());
  }
  for(int test=0;test<14;++test) {
    Downloads d;auto info=d.Response(lease);
    d.Add("second","downloading");d.Add("third","queued");d.start_queue_.push_back("third");
    switch(test) {
      case 0:info->method="POST";break;
      case 1:info->url_chain.back()=GURL("https://example.test/other");break;
      case 2:info->response_headers->status=200;break;
      case 3:info->etag="\"v2\"";break;
      case 4:info->offset=0;break;
      case 5:info->response_headers->first=99;break;
      case 6:info->response_headers->total=201;break;
      case 7:info->save_info.reset();break;
      case 8:info->save_info->file_path.path="/other";break;
      case 9:info->save_info->file=base::File(dup(lease->fd.get()));break;
      case 10:info->save_info->hash_of_partial_file="wrong";break;
      case 11:info->response_headers.reset();break;
      case 12:info->result=1;break;
      case 13:info->total_bytes=101;break;
    }
    int result=-1;d.PrepareDownloadFile(std::move(info),{result});
    assert(result==download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED && d.job.row.state=="failed");
    assert(d.starts==1 && d.leases_->empty() && d.guid_index_.empty() && !d.CanForgetFinished());
    assert(d.disk_->database.writes.back()=="failed:100");
  }
  {
    Downloads d;auto info=d.Response(lease);d.job.accepted=false;
    assert(!d.AdmitResume(*info));
    d.job.accepted=true;d.manager.started[0]->failed(nullptr,download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED);
    assert(d.job.row.state=="failed" && d.leases_->empty());
  }
}
void RefreshAndConsent() {
  Downloads d;d.Notify();assert(!d.timer_.IsRunning());
  int result=-1;d.PrepareDownloadFile(std::make_unique<Info>(),{result});
  assert(result==-1 && d.prompt_.calls==1 && d.timer_.IsRunning());
  auto notifications=d.changed_.calls;d.timer_.Step();assert(d.changed_.calls==notifications);
  d.pending_.at("fresh")->document.live=false;d.timer_.Step();
  assert(d.dismiss_.calls==1 && d.pending_.empty() && !d.timer_.IsRunning());
  assert(result==download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED);
  assert(d.CanForgetFinished());d.ForgetFinished();d.io_->Drain();
  assert(!d.CanForgetFinished() && d.disk_->database.erased==std::vector<std::string>{"fresh"});
  auto& folder=*d.disk_->directory;
  notifications=d.changed_.calls;
  d.RefreshFiles();folder.entries.push_back({"published",2,3,50,0});
  for(int i=0;i<20;++i)d.RefreshFiles();
  assert(folder.scans==1);d.io_->Drain();assert(folder.scans==2 && d.files_==folder.entries);
  assert(d.changed_.calls==notifications+1);
  d.RefreshFiles();d.io_->Drain();assert(d.changed_.calls==notifications+1);
  folder.valid=false;d.RefreshFiles();d.io_->Drain();assert(d.error_=="download_directory_changed");
  folder.valid=true;d.RefreshFiles();d.io_->Drain();assert(d.error_.empty());
}
void Sampling(const Part& lease) {
  for(auto state:{Item::COMPLETE,Item::INTERRUPTED,Item::CANCELLED,Item::IN_PROGRESS}) {
    Downloads d;auto info=d.Response(lease);assert(d.AdmitResume(*info));
    Item item;item.guid=info->guid;item.updated=[&]{d.OnDownloadUpdated(&item);};
    d.OnDownloadCreated(d.manager_,&item);assert(d.job.row.total==200);
    auto& writes=d.disk_->database.writes;
    assert(d.timer_.IsRunning() && writes.size()==1 && writes.back()=="downloading:100");
    const auto initial=d.changed_.calls;
    for(int i=1;i<=5;i++) {
      ++item.bytes;d.OnDownloadUpdated(&item);assert(d.changed_.calls==initial+i-1);
      d.timer_.Step();assert(d.changed_.calls==initial+i);
      assert(writes.size()==size_t(1+i/5));
    }
    assert(writes.back()=="downloading:105");
    for(int i=0;i<7;++i)d.timer_.Step();
    assert(d.changed_.calls==initial+5 && writes.size()==2);
    item.speed=100;d.timer_.Step();assert(d.changed_.calls==initial+6 && writes.size()==2);
    item.bytes=106;item.state=state;
    if(state==Item::IN_PROGRESS)d.Pause("owned");else d.OnDownloadUpdated(&item);
    assert(!d.timer_.IsRunning() && writes.size()==3 && writes.back()==d.job.row.state+":106");
    assert(d.job.row.speed==0);
    if(state==Item::INTERRUPTED || state==Item::IN_PROGRESS)assert(d.checkpoints==1 && !d.CanForgetFinished());
    else {assert(d.CanForgetFinished());d.ForgetFinished();assert(!d.ByGuid(item.guid));}
  }
}
void Shutdown() {
  for(bool guest:{false,true})for(bool replaced:{false,true}) {
    auto* file=std::tmpfile();assert(file);
    auto lease=std::make_shared<downloads::Lease>();lease->fd.value=fileno(file);
    Downloads d;d.guest_=guest;
    auto info=d.Response(lease);assert(d.AdmitResume(*info));
    Item item;item.guid=info->guid;d.OnDownloadCreated(d.manager_,&item);
    item.bytes=105;d.timer_.Step();
    // IO advanced beyond the last UI sample, before the next DB write.
    lease->bytes=110;
    if(replaced)++d.disk_->directory->part.inode;
    bool finished=false;
    d.Stop({[&](bool ok){finished=true;assert(ok!=replaced);}});
    assert(!d.timer_.IsRunning() && d.guid_index_.empty() && !finished);
    d.io_->Drain();assert(finished);
    assert(d.disk_->directory->deletes==int(guest && !replaced));
    assert(d.disk_->database.writes.back()==(!guest && !replaced?"paused:110":"downloading:100"));
    std::fclose(file);
  }
}
} // namespace pen
int main(){
  auto lease=std::make_shared<pen::downloads::Lease>();
  lease->fd.value=open("/dev/null",O_RDONLY);assert(lease->fd.value>=0);
  pen::Lifetime(lease);pen::Admission(lease);pen::RefreshAndConsent();pen::Sampling(lease);pen::Shutdown();
  close(lease->fd.value);
}

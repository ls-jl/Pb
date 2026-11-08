// Only callback/task/disk boundaries are adapted. Insert the actual consumer.
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#define FROM_HERE 0
#define LOG(level) std::clog
namespace base {
struct OnceClosure { std::function<void()> f;void Run(){auto call=std::move(f);if(call)call();} };
template<class F,class... A> auto BindOnce(F f,A... a) {
  return [f=std::move(f),args=std::make_tuple(std::move(a)...)](auto... remaining) mutable {
    return std::apply([&](auto&&... bound){return std::invoke(f,std::move(bound)...,std::move(remaining)...);},std::move(args));
  };
}
struct Runner {
  template<class F,class R> bool PostTaskAndReplyWithResult(int,F work,R reply) {reply(work());return true;}
};
}
struct Disk {
  uint64_t offset=0;std::string value;
  bool Write(uint64_t at,std::string bytes){offset=at;value=std::move(bytes);return true;}
};
struct Owner {
  using Disk=::Disk;
  bool finishing_=false,trial_full_concurrency_=false;
  std::string reason;
  std::shared_ptr<Disk> disk_=std::make_shared<Disk>();
  std::unique_ptr<base::Runner> io_=std::make_unique<base::Runner>();
  void Finish(bool,std::string why){finishing_=true;reason=std::move(why);}
};
struct Stream {
  explicit Stream(Owner* owner):owner_(owner) {}
  Owner* owner_;
  bool accepted_=true;
  uint64_t received_=0,limit_=0;
  unsigned pending_writes_=0;
  struct {uint64_t offset=32;} request_;
  struct Weak {Stream* value;Stream* GetWeakPtr(){return value;}} weak_factory_{this};
  void WriteComplete(base::OnceClosure resume,bool ok) {
    assert(pending_writes_==1);--pending_writes_;assert(ok);std::move(resume).Run();
  }
  PRODUCTION_BODY
};
int main() {
  for(size_t size:{size_t(512*1024),size_t(2*1024*1024),size_t(4*1024*1024)}) {
    Owner owner;Stream stream{&owner};stream.limit_=size;
    std::string bytes(size,'K');bool resumed=false;
    stream.OnDataReceived(bytes,base::OnceClosure{[&]{resumed=true;}});
    assert(!owner.finishing_ && resumed && stream.received_==size && !stream.pending_writes_);
    assert(owner.disk_->value==bytes && owner.disk_->offset==32);
  }
  for(int fault=0;fault<3;++fault) {
    Owner owner;Stream stream{&owner};stream.limit_=4*1024*1024;
    if(fault==0)stream.accepted_=false;
    if(fault==1)stream.received_=stream.limit_;
    std::string bytes(fault==2?4*1024*1024+1:1,'X');
    stream.OnDataReceived(bytes,{});
    assert(owner.finishing_ && owner.disk_->value.empty() && !stream.pending_writes_);
  }
  std::cout<<"Actual body consumer: complete512KiB and bounded full-file callbacks accepted; overrun/unadmitted windows rejected\n";
}

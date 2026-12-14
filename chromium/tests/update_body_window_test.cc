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

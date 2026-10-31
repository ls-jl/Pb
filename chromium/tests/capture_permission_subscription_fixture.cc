// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Actual delegate methods/grant; Content frames, controller, task runner and IPC mocked.
#include <cassert>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
#include <vector>
#include "pen_capture_grant.h"
#define FROM_HERE 0
static std::ostringstream logging;
#define LOG(level) logging
namespace base {
template<class T> struct WeakPtr {
  T* ptr; std::weak_ptr<int> life;
  T* get() const { return life.expired()?nullptr:ptr; }
  explicit operator bool() const { return get()!=nullptr; }
  T* operator->() const { assert(get());return get(); }
};
template<class T> struct WeakPtrFactory {
  T* ptr;std::shared_ptr<int> life=std::make_shared<int>(1);
  WeakPtr<T> GetWeakPtr() { return {ptr,life}; }
};
template<class Signature> class Callback;
template<class R,class... Args> class Callback<R(Args...)> {
 public:
  Callback()=default;
  template<class F> Callback(F f):function_(std::move(f)) {}
  explicit operator bool() const { return bool(function_); }
  R Run(Args... args) const { return function_(args...); }
 private: std::function<R(Args...)> function_;
};
template<class T> using OnceCallback=Callback<T>;
template<class T> using RepeatingCallback=Callback<T>;
static std::deque<std::function<void()>> tasks;
template<class T> auto BindOnce(void(T::*method)(),WeakPtr<T> owner) {
  return [method,owner] { if(owner)(owner.get()->*method)(); };
}
struct SingleThreadTaskRunner {
  static SingleThreadTaskRunner* GetCurrentDefault() { static SingleThreadTaskRunner runner;return &runner; }
  template<class F> void PostTask(int,F f) { tasks.emplace_back(std::move(f)); }
};
static void Drain() { unsigned limit=0;while(!tasks.empty()){assert(++limit<30);auto f=std::move(tasks.front());tasks.pop_front();f();} }
}
struct GURL { std::string value; };
namespace url {
struct Origin {
  std::string value;
  static Origin Create(const GURL& url) { return {url.value}; }
  bool operator==(const Origin&) const=default;
};
}
namespace blink::mojom {
enum class PermissionStatus { ASK,GRANTED,DENIED };
struct PermissionDescriptor { unsigned mask; };
using PermissionDescriptorPtr=std::shared_ptr<PermissionDescriptor>;
}
using Status=blink::mojom::PermissionStatus;
namespace pen { class CapturePermissions; }
namespace content {
struct PermissionResult {
  Status status;int source=0;
  explicit PermissionResult(Status s):status(s) {}
  bool operator==(const PermissionResult&) const=default;
};
struct PermissionResultSubscription {
  blink::mojom::PermissionDescriptorPtr permission_descriptor;
  GURL requesting_origin;
  int render_frame_id=0,render_process_id=1;
  bool should_include_device_status=false;
  base::RepeatingCallback<void(PermissionResult,bool)> callback;
  std::optional<PermissionResult> permission_result;
};
class RenderFrameHost;
struct PermissionController {
  using SubscriptionId=int;
  struct SubscriptionsMap {
    std::map<int,std::unique_ptr<PermissionResultSubscription>> entries;
    struct iterator {
      SubscriptionsMap* owner;decltype(entries)::iterator position;
      explicit iterator(SubscriptionsMap* p):owner(p),position(p->entries.begin()) {}
      bool IsAtEnd() const { return position==owner->entries.end(); }
      void Advance() { ++position; }
      int GetCurrentKey() const { return position->first; }
    };
    PermissionResultSubscription* Lookup(int id) { auto it=entries.find(id);return it==entries.end()?nullptr:it->second.get(); }
    bool IsEmpty() const { return entries.empty(); }
  };
  pen::CapturePermissions* delegate=nullptr;
  bool policy_denied=false,device_denied=false;
  unsigned normal_calls=0,device_calls=0;
  PermissionResult GetPermissionResultForCurrentDocument(const blink::mojom::PermissionDescriptorPtr&,RenderFrameHost*);
  Status GetCombinedPermissionAndDeviceStatus(const blink::mojom::PermissionDescriptorPtr&,RenderFrameHost*);
};
struct BrowserContext { PermissionController controller;PermissionController* GetPermissionController(){return &controller;} };
class RenderFrameHost {
 public:
  RenderFrameHost(int id,BrowserContext* ctx):id(id),context(ctx) { frames[id]=this; }
  ~RenderFrameHost(){frames.erase(id);}
  static RenderFrameHost* FromID(int process,int id) { auto it=frames.find(id);return process==1&&it!=frames.end()?it->second:nullptr; }
  BrowserContext* GetBrowserContext(){return context;}
  url::Origin GetLastCommittedOrigin() const { return origin; }
  template<class F> void ForEachRenderFrameHost(F f) { f(this);for(auto* child:children)child->ForEachRenderFrameHost(f); }
  static inline std::map<int,RenderFrameHost*> frames;
  int id;BrowserContext* context;bool eligible=true;
  url::Origin origin{"https://owned.test"};
  std::vector<RenderFrameHost*> children;
  pen::CaptureGrant grant;
  std::shared_ptr<int> document=std::make_shared<int>(1);
};
struct WeakDocumentPtr {
  base::WeakPtr<RenderFrameHost> owner;
  RenderFrameHost* AsRenderFrameHostIfValid() { return owner.get(); }
};
}
namespace pen {
static unsigned Mask(const blink::mojom::PermissionDescriptorPtr& descriptor) { return descriptor?descriptor->mask:0; }
static bool Eligible(content::RenderFrameHost* frame) { return frame&&frame->eligible; }
struct DocumentGrant {
  static content::RenderFrameHost* GetForCurrentDocument(content::RenderFrameHost* frame) { return frame; }
  static content::RenderFrameHost* GetOrCreateForCurrentDocument(content::RenderFrameHost* frame) { return frame; }
};
static std::vector<content::PermissionResult> Results(size_t count,Status status) { return std::vector<content::PermissionResult>(count,content::PermissionResult(status)); }
class CapturePermissions {
 public:
  CapturePermissions():weak_factory_{this} {}
  base::WeakPtrFactory<CapturePermissions> weak_factory_;
  base::RepeatingCallback<bool(bool)> admission_;
  base::RepeatingCallback<void(content::RenderFrameHost*)> revoked_;
  unsigned allowed_mask_=3;uint64_t epoch_=1;bool notifications_pending_=false;
  content::PermissionController::SubscriptionsMap* map_=nullptr;
  auto* subscriptions(){return map_;}
  void RevokeAll();void RevokeDocument(content::RenderFrameHost*);
  void Complete(content::WeakDocumentPtr,uint64_t,unsigned,size_t,base::OnceCallback<void(const std::vector<content::PermissionResult>&)>,bool);
  content::PermissionResult GetPermissionResultForCurrentDocument(const blink::mojom::PermissionDescriptorPtr&,content::RenderFrameHost*,bool);
  content::PermissionResult SubscriptionResult(const content::PermissionResultSubscription&);
  void OnPermissionStatusChangeSubscriptionAdded(content::PermissionController::SubscriptionId);
  void ScheduleNotifications();void NotifySubscriptions();void RefreshStatus();
};
PRODUCTION_REVOKE_ALL
PRODUCTION_REVOKE_DOCUMENT
PRODUCTION_COMPLETE
PRODUCTION_CURRENT
PRODUCTION_SUBSCRIPTION_RESULT
PRODUCTION_ADDED
PRODUCTION_SCHEDULE
PRODUCTION_REFRESH
PRODUCTION_NOTIFY
}
content::PermissionResult content::PermissionController::GetPermissionResultForCurrentDocument(
    const blink::mojom::PermissionDescriptorPtr& descriptor,RenderFrameHost* frame) {
  ++normal_calls;
  return policy_denied?PermissionResult(Status::DENIED):delegate->GetPermissionResultForCurrentDocument(descriptor,frame,false);
}
Status content::PermissionController::GetCombinedPermissionAndDeviceStatus(
    const blink::mojom::PermissionDescriptorPtr& descriptor,RenderFrameHost* frame) {
  ++device_calls;return device_denied?Status::DENIED:GetPermissionResultForCurrentDocument(descriptor,frame).status;
}
struct Test {
  std::unique_ptr<pen::CapturePermissions> permission=std::make_unique<pen::CapturePermissions>();
  content::PermissionController::SubscriptionsMap subscriptions;
  content::BrowserContext context;
  content::RenderFrameHost frame{1,&context},child{2,&context},other{3,&context};
  std::vector<std::pair<int,Status>> events;
  Test() { context.controller.delegate=permission.get();permission->map_=&subscriptions;frame.children={&child}; }
  void Subscribe(int id,content::RenderFrameHost* frame,unsigned mask,bool device=false) {
    auto sub=std::make_unique<content::PermissionResultSubscription>();
    sub->permission_descriptor=std::make_shared<blink::mojom::PermissionDescriptor>(blink::mojom::PermissionDescriptor{mask});
    sub->render_frame_id=frame?frame->id:-1;sub->requesting_origin={frame?frame->origin.value:"https://worker.test"};
    sub->should_include_device_status=device;
    sub->callback=[this,id](content::PermissionResult result,bool override){assert(!override);events.emplace_back(id,result.status);};
    subscriptions.entries[id]=std::move(sub);permission->OnPermissionStatusChangeSubscriptionAdded(id);
  }
  void Grant(content::RenderFrameHost& frame,unsigned mask) {
    bool done=false;permission->Complete({{&frame,frame.document}},permission->epoch_,mask,1,
      [&](const auto& results){done=true;assert(results.size()==1&&results[0].status==Status::GRANTED);},true);
    assert(done);
  }
};
int main() {
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Subscribe(2,&t.frame,2);t.Subscribe(3,&t.other,1);t.Subscribe(4,nullptr,1);
    base::Drain();assert(t.events.empty());t.Grant(t.frame,1);base::Drain();
    assert((t.events==std::vector<std::pair<int,Status>>{{1,Status::GRANTED}}));
    t.permission->RevokeAll();t.permission->RevokeAll();base::Drain();
    assert((t.events==std::vector<std::pair<int,Status>>{{1,Status::GRANTED},{1,Status::ASK}}));
    t.Grant(t.frame,3);t.permission->RevokeAll();base::Drain();assert(t.events.size()==2);
    t.Grant(t.child,3);t.Subscribe(5,&t.child,1);assert(t.events.size()==2);
    t.permission->RevokeDocument(&t.frame);base::Drain();assert(t.events.back()==std::make_pair(5,Status::ASK));
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Subscribe(2,&t.frame,2,true);
    t.context.controller.policy_denied=true;t.context.controller.device_denied=true;
    t.Grant(t.frame,3);base::Drain();
    assert(t.events.size()==2 && t.events[0].second==Status::DENIED && t.events[1].second==Status::DENIED);
    assert(t.context.controller.normal_calls&&t.context.controller.device_calls);
    t.context.controller.policy_denied=false;t.context.controller.device_denied=false;
    t.permission->RevokeAll();base::Drain();assert(t.events.size()==4);
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Subscribe(2,&t.frame,2);
    t.subscriptions.Lookup(1)->callback=[&](content::PermissionResult result,bool override) {
      assert(result.status==Status::GRANTED&&!override);t.events.emplace_back(1,result.status);
      t.subscriptions.entries.erase(2);t.subscriptions.entries.erase(1);t.Subscribe(3,&t.frame,1);t.permission->RevokeAll();
    };
    t.Grant(t.frame,3);base::Drain();
    assert((t.events==std::vector<std::pair<int,Status>>{{1,Status::GRANTED},{3,Status::ASK}}));
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Subscribe(2,&t.frame,2);
    t.subscriptions.Lookup(1)->callback=[&](auto,bool){t.permission.reset();};
    t.Grant(t.frame,3);base::Drain();assert(!t.permission&&t.events.empty());
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Grant(t.frame,1);
    t.frame.origin={"https://replacement.test"};t.frame.document=std::make_shared<int>(1);t.frame.grant={};
    base::Drain();assert(t.events.size()==1&&t.events[0].second==Status::DENIED);
  }
  {
    Test t;bool foreground=true;t.permission->admission_=[&](bool){return foreground;};
    t.Subscribe(1,&t.frame,1);t.Grant(t.frame,1);base::Drain();
    foreground=false;t.permission->RevokeAll();base::Drain();assert(t.events.back().second==Status::DENIED);
    foreground=true;t.permission->RefreshStatus();t.permission->RefreshStatus();base::Drain();
    assert((t.events==std::vector<std::pair<int,Status>>{{1,Status::GRANTED},{1,Status::DENIED},{1,Status::ASK}}));
    assert(!t.frame.grant.Allows(1,t.permission->epoch_));
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Grant(t.frame,1);t.permission.reset();base::Drain();assert(t.events.empty());
  }
  assert(base::tasks.empty());
}

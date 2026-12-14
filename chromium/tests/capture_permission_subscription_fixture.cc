// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Actual delegate header/methods/grant; Content, task runner and IPC mocked.
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>
#include "pen_capture_grant.h"
#define FROM_HERE 0
static std::ostringstream logging;
#define LOG(level) logging
namespace base {
template<class T> struct WeakPtr {
  T* ptr=nullptr; std::weak_ptr<int> life;
  T* get() const { return life.expired()?nullptr:ptr; }
  operator T*() const { return get(); }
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
  R Run(Args... args) const { auto function=function_;return function(std::forward<Args>(args)...); }
 private: std::function<R(Args...)> function_;
};
template<class Signature> class OnceCallback;
template<class R,class... Args> class OnceCallback<R(Args...)> {
  struct Function {
    virtual ~Function()=default;
    virtual R Run(Args...)=0;
  };
  template<class F> struct Bound final : Function {
    F function;
    explicit Bound(F f):function(std::move(f)) {}
    R Run(Args... args) override { return function(std::forward<Args>(args)...); }
  };
 public:
  OnceCallback()=default;
  OnceCallback(OnceCallback&&)=default;
  OnceCallback& operator=(OnceCallback&&)=default;
  template<class F> requires (!std::is_same_v<std::decay_t<F>,OnceCallback>)
  OnceCallback(F f):function_(std::make_unique<Bound<F>>(std::move(f))) {}
  explicit operator bool() const { return bool(function_); }
  R Run(Args... args) {
    assert(function_);
    auto function=std::move(function_);
    return function->Run(std::forward<Args>(args)...);
  }
 private: std::unique_ptr<Function> function_;
};
template<class T> using RepeatingCallback=Callback<T>;
using RepeatingClosure=RepeatingCallback<void()>;
using OnceClosure=OnceCallback<void()>;
static std::deque<OnceClosure> tasks;
template<class Method,class T,class... Args>
auto BindOnce(Method method,WeakPtr<T> owner,Args&&... args) {
  return [method,owner,bound=std::make_tuple(std::forward<Args>(args)...)](auto&&... rest) mutable {
    if (!owner) return;
    std::apply([&](auto&... values) {
      (owner.get()->*method)(std::move(values)...,std::forward<decltype(rest)>(rest)...);
    },bound);
  };
}
struct SingleThreadTaskRunner {
  static SingleThreadTaskRunner* GetCurrentDefault() { static SingleThreadTaskRunner runner;return &runner; }
  template<class F> void PostTask(int,F f) { tasks.emplace_back(std::move(f)); }
};
static void Drain() { unsigned limit=0;while(!tasks.empty()){assert(++limit<1000);auto f=std::move(tasks.front());tasks.pop_front();f.Run();} }
}
struct GURL { std::string value;bool is_empty() const { return value.empty(); } };
namespace url {
struct Origin {
  std::string value;
  static Origin Create(const GURL& url) { return {url.value}; }
  bool operator==(const Origin&) const=default;
  bool opaque() const { return value.empty(); }
  GURL GetURL() const { return {value}; }
};
}
namespace network {
namespace mojom { enum class PermissionsPolicyFeature { kMicrophone,kCamera }; }
static bool IsOriginPotentiallyTrustworthy(const url::Origin& origin) {
  return origin.value.starts_with("https://") || origin.value.starts_with("http://localhost");
}
static bool IsUrlPotentiallyTrustworthy(const GURL& url) {
  return IsOriginPotentiallyTrustworthy(url::Origin::Create(url));
}
}
namespace blink { enum class PermissionType { AUDIO_CAPTURE,VIDEO_CAPTURE }; }
namespace blink::mojom {
enum class PermissionStatus { ASK,GRANTED,DENIED };
enum class PermissionName { AUDIO_CAPTURE,VIDEO_CAPTURE,OTHER,SENSORS };
struct CameraDevice { bool panTiltZoom=false; };
struct PermissionDescriptorExtension {
  bool camera=true;CameraDevice device;
  bool is_camera_device() const { return camera; }
  const CameraDevice* get_camera_device() const { return &device; }
};
struct PermissionDescriptor {
  PermissionName name;
  std::shared_ptr<PermissionDescriptorExtension> extension;
  explicit PermissionDescriptor(unsigned mask):name(mask==1?PermissionName::AUDIO_CAPTURE:
      mask==2?PermissionName::VIDEO_CAPTURE:PermissionName::OTHER) {}
};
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
class RenderProcessHost;
struct PermissionRequestDescription {
  std::vector<blink::mojom::PermissionDescriptorPtr> permissions;
  GURL requesting_origin;
  bool user_gesture=false;
};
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
struct WeakDocumentPtr;
enum class Visibility { VISIBLE,HIDDEN };
struct WebContents {
  RenderFrameHost* main=nullptr;Visibility visibility=Visibility::VISIBLE;
  static WebContents* FromRenderFrameHost(RenderFrameHost*);
  Visibility GetVisibility() const { return visibility; }
  RenderFrameHost* GetPrimaryMainFrame() const { return main; }
};
class RenderFrameHost {
 public:
  RenderFrameHost(int id,BrowserContext* ctx):id(id),context(ctx) { frames[id]=this;contents.main=this; }
  ~RenderFrameHost(){frames.erase(id);}
  static RenderFrameHost* FromID(int process,int id) { auto it=frames.find(id);return process==1&&it!=frames.end()?it->second:nullptr; }
  BrowserContext* GetBrowserContext(){return context;}
  url::Origin GetLastCommittedOrigin() const { return origin; }
  bool IsActive() const { return eligible; }
  bool IsRenderFrameLive() const { return live; }
  bool IsFeatureEnabled(network::mojom::PermissionsPolicyFeature feature) const {
    return feature==network::mojom::PermissionsPolicyFeature::kMicrophone?microphone:camera;
  }
  WeakDocumentPtr GetWeakDocumentPtr();
  void Navigate(std::string next="https://owned.test") {
    document=std::make_shared<int>(1);origin={std::move(next)};lease={};has_grant=false;
  }
  template<class F> void ForEachRenderFrameHost(F f) { f(this);for(auto* child:children)child->ForEachRenderFrameHost(f); }
  static inline std::map<int,RenderFrameHost*> frames;
  int id;BrowserContext* context;bool eligible=true,live=true,has_contents=true;
  bool microphone=true,camera=true;
  bool has_grant=false;
  WebContents contents;
  url::Origin origin{"https://owned.test"};
  std::vector<RenderFrameHost*> children;
  pen::CaptureGrant lease;
  std::shared_ptr<int> document=std::make_shared<int>(1);
};
struct WeakDocumentPtr {
  base::WeakPtr<RenderFrameHost> owner;
  RenderFrameHost* AsRenderFrameHostIfValid() const { return owner.get(); }
};
content::WeakDocumentPtr RenderFrameHost::GetWeakDocumentPtr() { return {{this,document}}; }
WebContents* WebContents::FromRenderFrameHost(RenderFrameHost* frame) {
  return frame&&frame->has_contents?&frame->contents:nullptr;
}
struct PermissionControllerDelegate {
  virtual ~PermissionControllerDelegate()=default;
  PermissionController::SubscriptionsMap* map_=nullptr;
  auto* subscriptions() { return map_; }
};
}
namespace pen {
PRODUCTION_HELPERS
struct DocumentGrant {
  static content::RenderFrameHost* GetForCurrentDocument(content::RenderFrameHost* frame) {
    return frame&&frame->has_grant?frame:nullptr;
  }
  static content::RenderFrameHost* GetOrCreateForCurrentDocument(content::RenderFrameHost* frame) {
    assert(frame);frame->has_grant=true;return frame;
  }
};
PRODUCTION_RESULTS
}
PRODUCTION_HEADER
namespace pen {
PRODUCTION_METHODS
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
#ifndef CAPTURE_REQUEST_FIXTURE
struct Test {
  std::unique_ptr<pen::CapturePermissions> permission=std::make_unique<pen::CapturePermissions>();
  content::PermissionController::SubscriptionsMap subscriptions;
  content::BrowserContext context;
  content::RenderFrameHost frame{1,&context},child{2,&context},other{3,&context};
  std::vector<std::pair<int,Status>> events;
  Test() { context.controller.delegate=permission.get();permission->map_=&subscriptions;frame.children={&child}; }
  ~Test() { permission.reset();base::Drain(); }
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
    t.frame.Navigate("https://replacement.test");
    base::Drain();assert(t.events.size()==1&&t.events[0].second==Status::DENIED);
  }
  {
    Test t;bool foreground=true;t.permission->admission_=[&](bool){return foreground;};
    t.Subscribe(1,&t.frame,1);t.Grant(t.frame,1);base::Drain();
    foreground=false;t.permission->RevokeAll();base::Drain();assert(t.events.back().second==Status::DENIED);
    foreground=true;t.permission->RefreshStatus();t.permission->RefreshStatus();base::Drain();
    assert((t.events==std::vector<std::pair<int,Status>>{{1,Status::GRANTED},{1,Status::DENIED},{1,Status::ASK}}));
    assert(!t.frame.lease.Allows(1,t.permission->epoch_));
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Grant(t.frame,1);t.permission.reset();base::Drain();assert(t.events.empty());
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Subscribe(2,&t.frame,2);t.Subscribe(3,&t.child,1);
    t.Grant(t.frame,3);t.Grant(t.child,1);base::Drain();assert(t.events.size()==3);
    t.permission->SetDocumentBlocked(&t.frame,1,true);base::Drain();
    assert(t.events.size()==4&&t.events.back()==std::make_pair(1,Status::DENIED));
    assert(t.permission->Allows(&t.frame,2)&&t.permission->Allows(&t.child,1));
    t.permission->SetDocumentBlocked(&t.frame,1,false);base::Drain();
    assert(t.events.size()==5&&t.events.back()==std::make_pair(1,Status::ASK));
    bool done=false;
    t.permission->Complete(t.frame.GetWeakDocumentPtr(),t.permission->epoch_,1,1,
        [&](const auto& result){assert(result[0].status==Status::DENIED);done=true;},false);
    base::Drain();assert(done&&t.events.size()==5);
    t.frame.camera=false;t.permission->RefreshStatus();base::Drain();
    assert(t.events.size()==6&&t.events.back()==std::make_pair(2,Status::DENIED));
    t.frame.camera=true;t.permission->RefreshStatus();base::Drain();
    assert(t.events.size()==7&&t.events.back()==std::make_pair(2,Status::GRANTED));
  }
  {
    Test t;t.Subscribe(1,&t.frame,1);t.Subscribe(2,&t.frame,2);
    t.subscriptions.Lookup(1)->callback=[&](auto result,bool) {
      assert(result.status==Status::DENIED);t.permission.reset();
    };
    t.permission->SetDocumentBlocked(&t.frame,3,true);base::Drain();
    assert(!t.permission&&t.events.empty());
  }
  assert(base::tasks.empty());
}
#endif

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
// Appended to the shared host boundary mocks and unmodified production methods.
#include <iostream>
#include <initializer_list>

using Reply=base::OnceCallback<void(const std::vector<content::PermissionResult>&)>;
static auto Descriptor(unsigned mask) {
  return std::make_shared<blink::mojom::PermissionDescriptor>(mask);
}
static content::PermissionRequestDescription Request(std::initializer_list<unsigned> masks) {
  content::PermissionRequestDescription request;
  for (auto mask:masks) request.permissions.push_back(Descriptor(mask));
  return request;
}
struct Requests {
  content::BrowserContext context;
  content::RenderFrameHost frame{1,&context},child{2,&context},other{3,&context};
  struct Prompt {
    content::RenderFrameHost* frame;
    unsigned mask;
    base::OnceCallback<void(bool)> callback;
  };
  std::deque<Prompt> prompts;
  std::vector<std::pair<int,unsigned>> shown;
  std::map<int,std::vector<content::PermissionResult>> results;
  std::vector<int> order;
  std::unique_ptr<pen::CapturePermissions> permission=std::make_unique<pen::CapturePermissions>();
  Requests() {
    context.controller.delegate=permission.get();frame.children={&child};child.contents.main=&frame;
    permission->SetPrompt([this](auto* frame,bool microphone,bool camera,auto callback) {
      assert(prompts.empty());
      unsigned mask=(microphone?1u:0u)|(camera?2u:0u);
      shown.emplace_back(frame->id,mask);
      prompts.push_back({frame,mask,std::move(callback)});
    });
  }
  ~Requests() { permission.reset();base::Drain(); }
  Reply Collect(int id) {
    return [this,id](const auto& result) {
      assert(!results.contains(id));results[id]=result;order.push_back(id);
    };
  }
  void Send(int id,content::RenderFrameHost* frame,std::initializer_list<unsigned> masks) {
    permission->RequestPermissionsFromCurrentDocument(frame,Request(masks),Collect(id));
  }
  void Answer(bool accepted) {
    assert(prompts.size()==1);
    auto callback=std::move(prompts.front().callback);prompts.pop_front();callback.Run(accepted);
  }
  void Expect(int id,size_t count,Status status) const {
    auto found=results.find(id);assert(found!=results.end());assert(found->second.size()==count);
    for (auto result:found->second) assert(result.status==status);
  }
  void Reason(content::RenderFrameHost* frame,unsigned mask,const char* reason) {
    assert(std::string_view(permission->Reason(frame,mask))==reason);
  }
  void Last(content::RenderFrameHost* frame,const char* reason) {
    assert(permission->LastRequestFrame()==frame);
    assert(std::string_view(permission->LastReason())==reason);
  }
};

static void NoGesture() {
  Requests t;unsigned activation_checks=0;
  t.permission->SetPolicy([&](bool activation) { activation_checks+=activation;return !activation; },{},3);
  t.Last(nullptr,"capture_not_requested");
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,Request({1,2}),t.Collect(1));
  assert(t.shown.empty()&&t.results.empty());
  base::Drain();assert(t.shown.size()==1&&t.shown[0].second==3&&t.results.empty());
  auto events=t.permission->Events();assert(events.size()==2);
  for (unsigned bit:{1u,2u}) {
    assert(events[bit-1].mask==bit&&events[bit-1].document.AsRenderFrameHostIfValid()==&t.frame);
    assert(std::string_view(events[bit-1].reason)=="capture_waiting");
  }
  t.Last(&t.frame,"capture_waiting");t.Answer(true);
  t.Expect(1,2,Status::GRANTED);t.Last(&t.frame,"capture_allowed_page");
  events=t.permission->Events();assert(events.size()==2);
  for (const auto& event:events) assert(std::string_view(event.reason)=="capture_allowed_page");
  assert(t.permission->Allows(&t.frame,3)&&activation_checks==0);
  t.Send(2,&t.frame,{1});assert(!t.results.contains(2));base::Drain();
  t.Expect(2,1,Status::GRANTED);assert(t.shown.size()==1&&activation_checks==0);
  t.permission->RevokeAll();auto clicked=Request({1});clicked.user_gesture=true;
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,clicked,t.Collect(3));
  base::Drain();assert(t.shown.size()==2&&activation_checks==0);t.Answer(true);
  t.Expect(3,1,Status::GRANTED);
}

static void SerialAndDeduplicated() {
  Requests t;
  t.Send(1,&t.frame,{1});t.Send(2,&t.frame,{1});t.Send(3,&t.frame,{2});
  t.Send(4,&t.frame,{2});t.Send(5,&t.frame,{1,2,1});
  assert(t.results.empty()&&t.shown.empty());base::Drain();
  assert(t.shown.size()==1&&t.prompts.front().mask==1);
  t.Answer(true);base::Drain();
  t.Expect(1,1,Status::GRANTED);t.Expect(2,1,Status::GRANTED);
  assert(t.shown.size()==2&&t.prompts.front().mask==2&&!t.results.contains(3));
  t.Answer(true);base::Drain();
  t.Expect(3,1,Status::GRANTED);t.Expect(4,1,Status::GRANTED);t.Expect(5,3,Status::GRANTED);
  assert(t.shown.size()==2&&t.prompts.empty());
  assert((t.order==std::vector<int>{1,2,3,4,5}));
}

static void CancellationAndExplicitBlock() {
  {
    int stopped=0;
    Requests t;
    t.permission->SetPolicy({},[&](auto* frame){if(frame){assert(frame==&t.frame);++stopped;}},3);
    t.Send(1,&t.frame,{1});base::Drain();t.Answer(true);base::Drain();
    assert(t.permission->Allows(&t.frame,1));
    t.permission->SetDocumentBlocked(&t.frame,2,true);
    assert(stopped==0&&t.permission->Allows(&t.frame,1));
    t.permission->SetDocumentBlocked(&t.frame,2,false);
    assert(stopped==0&&t.permission->Allows(&t.frame,1));
    t.permission->SetDocumentBlocked(&t.frame,1,true);
    assert(stopped==1&&!t.permission->Allows(&t.frame,1));
    base::Drain();
  }
  {
    Requests t;t.Send(1,&t.frame,{1});t.Send(2,&t.frame,{1});base::Drain();
    t.Answer(false);base::Drain();t.Expect(1,1,Status::DENIED);
    assert(t.shown.size()==2&&!t.results.contains(2));
    t.Answer(true);t.Expect(2,1,Status::GRANTED);
  }
  Requests t;t.Send(1,&t.frame,{1});base::Drain();t.Answer(false);
  t.Expect(1,1,Status::DENIED);t.Last(&t.frame,"capture_dismissed");
  t.Reason(&t.frame,1,"capture_ask");assert(!t.frame.lease.Blocked(1,t.permission->epoch_));
  t.Send(2,&t.frame,{1});t.Send(3,&t.frame,{1});base::Drain();
  assert(t.shown.size()==2);
  // The native UI records an explicit refusal separately from dismissing a prompt.
  t.permission->SetDocumentBlocked(&t.frame,1,true);t.Answer(false);base::Drain();
  t.Expect(2,1,Status::DENIED);t.Expect(3,1,Status::DENIED);
  t.Last(&t.frame,"capture_blocked_page");assert(t.shown.size()==2);
  t.Reason(&t.frame,2,"capture_ask");t.Reason(&t.other,1,"capture_ask");
  t.Send(4,&t.frame,{2});base::Drain();t.Answer(true);base::Drain();t.Expect(4,1,Status::GRANTED);
  t.permission->SetDocumentBlocked(&t.frame,1,false);
  t.Reason(&t.frame,1,"capture_ask");assert(t.permission->Allows(&t.frame,2));
  t.Send(5,&t.frame,{1});base::Drain();
  t.permission->SetDocumentBlocked(&t.frame,1,true);t.Answer(true);
  t.Expect(5,1,Status::DENIED);t.Last(&t.frame,"capture_blocked_page");
  assert(!t.permission->Allows(&t.frame,1)&&t.permission->Allows(&t.frame,2));
  t.permission->SetDocumentBlocked(&t.frame,1,false);t.Send(6,&t.frame,{1});base::Drain();t.Answer(true);
  t.Expect(6,1,Status::GRANTED);assert(t.permission->Allows(&t.frame,3));
  t.permission->SetDocumentBlocked(&t.frame,1,true);
  assert(!t.permission->Allows(&t.frame,1)&&t.permission->Allows(&t.frame,2));
}

static void NavigationAndEpoch() {
  {
    Requests t;t.Send(1,&t.frame,{1});t.frame.Navigate();base::Drain();
    t.Expect(1,1,Status::DENIED);t.Last(nullptr,"capture_document_gone");assert(t.shown.empty());
  }
  {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();t.Send(2,&t.frame,{2});
    t.frame.Navigate();assert(t.permission->Events().empty());t.Answer(true);base::Drain();
    assert(t.permission->Events().empty());
    t.Expect(1,1,Status::DENIED);t.Expect(2,1,Status::DENIED);
    t.Last(nullptr,"capture_document_gone");assert(!t.permission->Allows(&t.frame,3));
    t.Send(3,&t.frame,{1});base::Drain();assert(t.shown.size()==2);t.Answer(true);
    t.frame.Navigate();assert(t.permission->LastRequestFrame()==nullptr);
    t.Reason(&t.frame,1,"capture_ask");
  }
  {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();t.Send(2,&t.child,{2});
    t.permission->RevokeAll();t.Answer(true);base::Drain();
    t.Expect(1,1,Status::DENIED);t.Expect(2,1,Status::DENIED);
    t.Last(&t.child,"capture_document_gone");assert(t.shown.size()==1);
    t.permission->SetDocumentBlocked(&t.frame,1,true);t.permission->RevokeAll();
    t.Reason(&t.frame,1,"capture_ask");t.Send(3,&t.frame,{1});base::Drain();t.Answer(true);
    t.Expect(3,1,Status::GRANTED);
  }
  {
    Requests t;auto transient=std::make_unique<content::RenderFrameHost>(4,&t.context);
    t.Send(1,transient.get(),{1});base::Drain();transient.reset();t.Answer(true);
    t.Expect(1,1,Status::DENIED);t.Last(nullptr,"capture_document_gone");
  }
}

static void PromptUnavailable() {
  {
    Requests t;unsigned calls=0;
    t.permission->SetPrompt([&](auto* frame,bool audio,bool video,auto callback) {
      unsigned mask=(audio?1u:0u)|(video?2u:0u);
      if (++calls==1) {
        t.permission->ReportFailure(frame,mask,"capture_prompt_unavailable");
        callback.Run(false);
      } else callback.Run(true);
    });
    t.Send(1,&t.frame,{1});base::Drain();t.Expect(1,1,Status::DENIED);
    t.Last(&t.frame,"capture_prompt_unavailable");t.Reason(&t.frame,1,"capture_ask");
    assert(!t.frame.lease.Blocked(1,t.permission->epoch_));
    t.Send(2,&t.frame,{1});base::Drain();t.Expect(2,1,Status::GRANTED);
    t.Last(&t.frame,"capture_allowed_page");assert(calls==2);
  }
  {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();
    t.permission->ReportFailure(&t.other,1,"capture_prompt_unavailable");t.Answer(false);
    t.Expect(1,1,Status::DENIED);t.Last(&t.frame,"capture_dismissed");
  }
  for (bool navigate:{false,true}) {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();
    t.permission->ReportFailure(&t.frame,1,"capture_prompt_unavailable");
    if (navigate) t.frame.Navigate();else t.permission->RevokeAll();
    t.Answer(false);t.Expect(1,1,Status::DENIED);
    t.Last(navigate?nullptr:&t.frame,"capture_document_gone");
  }
}

static void PolicyDenials() {
  using Mutation=std::function<void(Requests&)>;
  const std::vector<std::pair<const char*,Mutation>> cases={
    {"capture_document_gone",[](auto& t){t.child.eligible=false;}},
    {"capture_document_gone",[](auto& t){t.child.live=false;}},
    {"capture_background",[](auto& t){t.child.has_contents=false;}},
    {"capture_background",[](auto& t){t.child.contents.visibility=content::Visibility::HIDDEN;}},
    {"capture_insecure",[](auto& t){t.child.origin={"http://insecure.test"};}},
    {"capture_insecure",[](auto& t){t.frame.origin={"http://insecure-top.test"};}},
    {"capture_insecure",[](auto& t){t.child.origin={};}},
    {"capture_frame_policy",[](auto& t){t.child.microphone=false;}},
    {"capture_unavailable",[](auto& t){t.permission->SetPolicy({}, {},2);}},
    {"capture_host_blocked",[](auto& t){t.permission->SetPolicy([](bool){return false;},{},3);}},
  };
  for (const auto& [reason,mutate]:cases) {
    Requests t;mutate(t);t.Reason(&t.child,1,reason);t.Send(1,&t.child,{1});
    assert(t.results.empty());base::Drain();t.Expect(1,1,Status::DENIED);
    t.Last(&t.child,reason);assert(t.shown.empty()&&!t.permission->Allows(&t.child,1));
    assert(!t.child.lease.Blocked(1,t.permission->epoch_));
  }
  for (const auto& [reason,mutate]:cases) {
    Requests t;t.Send(1,&t.child,{1});base::Drain();mutate(t);t.Answer(true);
    t.Expect(1,1,Status::DENIED);
    // SetPolicy also advances the epoch; it must not authorize the old prompt.
    const bool epoch_changed=std::string_view(reason)=="capture_unavailable" ||
        std::string_view(reason)=="capture_host_blocked";
    t.Last(&t.child,epoch_changed?"capture_document_gone":reason);
    assert(!t.child.lease.Blocked(1,t.permission->epoch_));
  }
  {
    Requests t;t.child.microphone=false;t.Send(1,&t.child,{2});base::Drain();t.Answer(true);
    t.Expect(1,1,Status::GRANTED);t.child.camera=false;
    t.Reason(&t.child,2,"capture_frame_policy");
    assert(!t.permission->Allows(&t.child,2));
    assert(t.permission->GetPermissionResultForEmbeddedRequester(Descriptor(2),&t.child,t.child.origin).status==Status::DENIED);
  }
  {
    Requests t;t.permission->SetPrompt({});t.Send(1,&t.frame,{1});base::Drain();
    t.Expect(1,1,Status::DENIED);t.Last(&t.frame,"capture_prompt_unavailable");
  }
  {
    Requests t;bool foreground=true;
    t.permission->SetPolicy([&](bool activation){assert(!activation);return foreground;},{},3);
    t.Send(1,&t.frame,{1});base::Drain();foreground=false;t.Answer(true);
    t.Expect(1,1,Status::DENIED);t.Last(&t.frame,"capture_host_blocked");
    foreground=true;t.Reason(&t.frame,1,"capture_ask");
    t.Send(2,&t.frame,{1});base::Drain();t.Answer(true);t.Expect(2,1,Status::GRANTED);
  }
}

static void InvalidDescriptorsAndOrigins() {
  Requests t;
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,
      content::PermissionRequestDescription{{Descriptor(1)},GURL{"https://forged.test"},false},t.Collect(1));
  t.Expect(1,1,Status::DENIED);t.Last(&t.frame,"capture_origin_mismatch");
  t.Send(2,nullptr,{1});t.Expect(2,1,Status::DENIED);t.Last(nullptr,"capture_origin_mismatch");
  t.Send(3,&t.frame,{1,4});t.Expect(3,2,Status::DENIED);t.Last(&t.frame,"capture_unsupported");
  auto request=Request({1});request.permissions[0].reset();
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,request,t.Collect(4));
  t.Expect(4,1,Status::DENIED);
  request=Request({2});request.permissions[0]->extension=std::make_shared<blink::mojom::PermissionDescriptorExtension>();
  request.permissions[0]->extension->device.panTiltZoom=true;
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,request,t.Collect(5));
  t.Expect(5,1,Status::DENIED);
  request.permissions[0]->extension->device.panTiltZoom=false;
  request.permissions[0]->extension->camera=false;
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,request,t.Collect(6));
  t.Expect(6,1,Status::DENIED);
  t.Send(7,&t.frame,{});base::Drain();t.Expect(7,0,Status::DENIED);
  assert(t.shown.empty());
  request.permissions[0]->extension->camera=true;
  t.permission->RequestPermissionsFromCurrentDocument(&t.frame,request,t.Collect(8));
  base::Drain();t.Answer(true);t.Expect(8,1,Status::GRANTED);
  assert(t.permission->GetPermissionResultForWorker(Descriptor(2),nullptr,{"https://owned.test"}).status==Status::DENIED);
  assert(t.permission->GetPermissionResultForEmbeddedRequester(Descriptor(2),&t.frame,{"https://forged.test"}).status==Status::DENIED);
  // The embedded-requester API is deliberately fail-closed, even when the
  // current-document API has granted this exact frame.
  assert(t.permission->GetPermissionResultForEmbeddedRequester(Descriptor(2),&t.frame,t.frame.origin).status==Status::DENIED);
  assert(t.permission->GetPermissionResultForCurrentDocument(Descriptor(2),&t.frame,false).status==Status::GRANTED);
}

static void QueueBound() {
  Requests t;
  for (int id=0;id<32;++id) t.Send(id,&t.frame,{1});
  assert(t.results.empty()&&t.permission->requests_.size()==32);
  t.Send(32,&t.frame,{1});t.Expect(32,1,Status::DENIED);t.Last(&t.frame,"capture_queue_full");
  base::Drain();assert(t.shown.size()==1);t.Answer(true);base::Drain();
  for (int id=0;id<32;++id) t.Expect(id,1,Status::GRANTED);
  assert(t.shown.size()==1&&t.permission->requests_.empty());
  t.Send(33,&t.frame,{2});base::Drain();assert(t.prompts.size()==1);
  for (int id=34;id<66;++id) t.Send(id,&t.frame,{2});
  t.Send(66,&t.frame,{2});t.Expect(66,1,Status::DENIED);
  t.Answer(true);base::Drain();
  for (int id=33;id<66;++id) t.Expect(id,1,Status::GRANTED);
  assert(t.shown.size()==2&&t.prompts.empty());
}

static void FrameIsolation() {
  Requests t;t.Send(1,&t.frame,{1});t.Send(2,&t.child,{1});t.Send(3,&t.other,{1});
  base::Drain();t.Answer(true);base::Drain();
  assert(t.permission->Allows(&t.frame,1)&&!t.permission->Allows(&t.child,1));
  assert(t.prompts.front().frame==&t.child);t.Answer(true);base::Drain();
  assert(t.prompts.front().frame==&t.other);t.Answer(true);base::Drain();
  assert((t.shown==std::vector<std::pair<int,unsigned>>{{1,1},{2,1},{3,1}}));
  t.permission->SetDocumentBlocked(&t.child,1,true);
  t.Reason(&t.child,1,"capture_blocked_page");
  assert(t.permission->Allows(&t.frame,1)&&t.permission->Allows(&t.other,1));
  t.permission->RevokeDocument(&t.frame);
  t.Reason(&t.frame,1,"capture_ask");t.Reason(&t.child,1,"capture_ask");
  assert(t.permission->Allows(&t.other,1));
  content::BrowserContext separate_context;
  content::RenderFrameHost separate_frame{4,&separate_context};
  pen::CapturePermissions separate;
  assert(std::string_view(separate.Reason(&separate_frame,1))=="capture_ask");
}

static void ReentryAndDestruction() {
  {
    Requests t;
    t.permission->RequestPermissionsFromCurrentDocument(&t.frame,Request({1}),[&](const auto& result) {
      assert(result.size()==1&&result[0].status==Status::GRANTED);
      t.permission->RevokeAll();t.Send(3,&t.child,{2});
    });
    t.Send(2,&t.frame,{1});base::Drain();t.Answer(true);base::Drain();
    t.Expect(2,1,Status::DENIED);assert(t.prompts.front().frame==&t.child);
    t.Answer(true);base::Drain();t.Expect(3,1,Status::GRANTED);
    assert(!t.permission->Allows(&t.frame,1));
  }
  {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();t.Answer(true);
    t.permission->RequestPermissionsFromCurrentDocument(&t.frame,Request({1}),[&](const auto&) {t.permission.reset();});
    t.Send(3,&t.child,{2});base::Drain();
    assert(!t.permission&&t.shown.size()==1&&!t.results.contains(3));
  }
  {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();t.Send(2,&t.child,{2});
    t.permission.reset();t.Answer(true);base::Drain();assert(t.results.empty());
  }
  {
    Requests t;t.Send(1,&t.frame,{1});t.permission.reset();base::Drain();
    assert(t.shown.empty()&&t.results.empty());
  }
  {
    Requests t;
    t.permission->RequestPermissionsFromCurrentDocument(&t.frame,Request({1}),[&](const auto& result) {
      assert(result[0].status==Status::DENIED);t.Send(2,&t.child,{2});
    });
    base::Drain();t.Answer(false);base::Drain();
    assert(t.prompts.front().frame==&t.child);t.Answer(true);t.Expect(2,1,Status::GRANTED);
    t.Reason(&t.frame,1,"capture_ask");
  }
  {
    Requests t;
    t.permission->SetPrompt([](auto*,bool,bool,auto callback){callback.Run(true);});
    t.permission->RequestPermissionsFromCurrentDocument(&t.frame,Request({1}),[&](const auto& result) {
      assert(result.size()==1&&result[0].status==Status::GRANTED);t.permission.reset();
    });
    base::Drain();assert(!t.permission);
  }
  {
    Requests t;t.Send(1,&t.frame,{1});base::Drain();
    t.permission->PromptComplete(t.permission->prompt_serial_-1,t.frame.GetWeakDocumentPtr(),
        t.permission->epoch_,1,1,t.Collect(2),true);
    t.Expect(2,1,Status::DENIED);assert(t.permission->prompt_active_&&!t.permission->Allows(&t.frame,1));
    t.Answer(true);base::Drain();t.Expect(1,1,Status::GRANTED);
  }
}

static void GrantHeader() {
  pen::CaptureGrant grant;
  grant.Grant(3,1);grant.Block(1,1);
  assert(!grant.Allows(1,1)&&grant.Allows(2,1)&&grant.Blocked(1,1)&&grant.Blocked(3,1));
  assert(!grant.Blocked(2,1)&&!grant.Blocked(1,2));
  grant.Reset(1,2);assert(grant.Blocked(1,1));
  grant.Reset(1,1);assert(!grant.Blocked(1,1)&&grant.Allows(2,1));
  grant.Block(3,1);grant.Grant(1,1);assert(grant.Allows(1,1)&&grant.Blocked(2,1));
  grant.Grant(2,2);assert(grant.Allows(2,2)&&!grant.Allows(1,2)&&!grant.Blocked(3,2));
  grant.Block(1,3);assert(grant.Blocked(1,3)&&!grant.Allows(2,3));
  for (unsigned invalid:{0u,4u,7u}) {
    grant.Grant(invalid,3);grant.Block(invalid,3);grant.Reset(invalid,3);
    assert(!grant.Allows(invalid,3)&&!grant.Blocked(invalid,3)&&grant.Blocked(1,3));
  }
  grant.Grant(1,0);grant.Block(2,0);assert(grant.Blocked(1,3)&&!grant.Allows(1,0));
}

int main(int argc,char** argv) {
  const std::vector<std::pair<const char*,void(*)()>> cases={
    {"no_gesture",NoGesture},{"serial_dedup",SerialAndDeduplicated},
    {"cancel_block",CancellationAndExplicitBlock},{"navigation_epoch",NavigationAndEpoch},
    {"prompt_unavailable",PromptUnavailable},
    {"policy",PolicyDenials},{"invalid",InvalidDescriptorsAndOrigins},
    {"queue_bound",QueueBound},{"frame_isolation",FrameIsolation},
    {"reentry_destruction",ReentryAndDestruction},{"grant_header",GrantHeader},
  };
  bool ran=false;
  for (const auto& [name,test]:cases) {
    if (argc>1&&std::string_view(argv[1])!=name) continue;
    test();assert(base::tasks.empty());ran=true;std::cout<<name<<" PASS\n";
  }
  assert(ran);
}

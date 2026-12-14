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
// Appended to the shared Content/task boundary mocks and real delegate methods.
#include <iostream>
#include <limits>
#include "pen_capture_leases.h"

namespace pen {
class CaptureSessions {
 public:
  struct Context { content::WeakDocumentPtr document; unsigned mask; };
  CaptureLeases<Context, base::RepeatingClosure> leases_;
  bool HasLease(content::RenderFrameHost*, unsigned, bool) const;
};
PRODUCTION_HAS_LEASE
}

struct EventsTest {
  content::BrowserContext context;
  content::RenderFrameHost frame{1,&context},child{2,&context},other{3,&context};
  std::unique_ptr<pen::CapturePermissions> permission=std::make_unique<pen::CapturePermissions>();
  EventsTest() {
    context.controller.delegate=permission.get();
    frame.children={&child};child.contents.main=&frame;
  }
  ~EventsTest() { permission.reset();base::Drain(); }
  void Grant(content::RenderFrameHost& owner,unsigned mask) {
    bool done=false;
    permission->Complete(owner.GetWeakDocumentPtr(),permission->epoch_,mask,1,
        [&](const auto& results) { assert(results.size()==1&&results[0].status==Status::GRANTED);done=true; },true);
    assert(done);
  }
  void Record(content::RenderFrameHost& owner,unsigned mask,const char* reason="capture_waiting") {
    permission->ReportFailure(&owner,mask,reason);
  }
  static void Expect(const pen::CapturePermissions::Event& event,content::RenderFrameHost* owner,
      unsigned mask,const char* reason) {
    assert(event.document.AsRenderFrameHostIfValid()==owner);
    assert(event.mask==mask&&std::string_view(event.reason)==reason);
  }
};

static void MasksAndLatest() {
  EventsTest t;
  assert(t.permission->Events().empty());
  t.Record(t.frame,3);
  auto events=t.permission->Events();assert(events.size()==2);
  t.Expect(events[0],&t.frame,1,"capture_waiting");
  t.Expect(events[1],&t.frame,2,"capture_waiting");
  t.Record(t.frame,1,"capture_dismissed");
  auto updated=t.permission->Events();assert(updated.size()==2);
  t.Expect(updated[0],&t.frame,2,"capture_waiting");
  t.Expect(updated[1],&t.frame,1,"capture_dismissed");
  t.Expect(events[0],&t.frame,1,"capture_waiting");
  updated.clear();assert(t.permission->Events().size()==2);
  t.Record(t.frame,0,"capture_unsupported");
  t.Record(t.frame,0,"capture_unsupported");
  events=t.permission->Events();assert(events.size()==3);
  t.Expect(events.back(),&t.frame,0,"capture_unsupported");
  t.Record(t.child,3,"capture_no_hardware");
  assert(t.permission->Events().size()==5);
  t.permission->ReportFailure(nullptr,3,"capture_document_gone");
  assert(t.permission->Events().size()==5);
  assert(!t.permission->LastRequestFrame());
  assert(base::tasks.empty());
}

static void BoundedHistory() {
  EventsTest t;
  std::vector<std::unique_ptr<content::RenderFrameHost>> frames;
  for (int i=0;i<17;++i) {
    frames.push_back(std::make_unique<content::RenderFrameHost>(10+i,&t.context));
    t.Record(*frames.back(),3);
    assert(t.permission->Events().size()==std::min(size_t(32),size_t(2*(i+1))));
  }
  auto events=t.permission->Events();assert(events.size()==32);
  t.Expect(events.front(),frames[1].get(),1,"capture_waiting");
  for (size_t i=0;i<events.size();++i) {
    assert(events[i].mask==1||events[i].mask==2);
    for (size_t j=0;j<i;++j)
      assert(events[i].document.AsRenderFrameHostIfValid()!=events[j].document.AsRenderFrameHostIfValid()||
          events[i].mask!=events[j].mask);
  }
  t.Record(*frames[1],3,"capture_device_busy");
  events=t.permission->Events();assert(events.size()==32);
  t.Expect(events[30],frames[1].get(),1,"capture_device_busy");
  t.Expect(events[31],frames[1].get(),2,"capture_device_busy");
  t.Record(*frames[0],1,"capture_dismissed");
  events=t.permission->Events();assert(events.size()==32);
  t.Expect(events.front(),frames[2].get(),2,"capture_waiting");
  t.Expect(events.back(),frames[0].get(),1,"capture_dismissed");
  frames[3].reset();assert(t.permission->Events().size()==30);
  t.Record(*frames[0],2);assert(t.permission->events_.size()==31);
  t.permission->RevokeAll();assert(t.permission->Events().empty()&&t.permission->events_.empty());
}

static void DocumentsAndIframes() {
  EventsTest t;
  t.Record(t.frame,1);t.Record(t.child,3);t.Record(t.other,2);
  auto old=t.permission->Events();assert(old.size()==4);
  // BFCache keeps a document alive; that does not make it the visible page.
  t.other.eligible=false;assert(t.permission->Events().size()==3);
  t.other.eligible=true;t.child.live=false;assert(t.permission->Events().size()==2);
  t.child.live=true;assert(t.permission->Events().size()==4);
  t.child.Navigate();
  assert(!old[1].document.AsRenderFrameHostIfValid()&&!old[2].document.AsRenderFrameHostIfValid());
  assert(t.permission->Events().size()==2);
  t.Record(t.child,1,"capture_dismissed");
  auto events=t.permission->Events();assert(events.size()==3);
  t.Expect(events.back(),&t.child,1,"capture_dismissed");
  t.frame.Navigate("https://replacement.test");
  events=t.permission->Events();assert(events.size()==2);
  t.Expect(events.front(),&t.other,2,"capture_waiting");
  auto old_iframe=std::make_unique<content::RenderFrameHost>(9,&t.context);
  t.Record(*old_iframe,3,"capture_allowed_page");
  auto snapshot=t.permission->Events();old_iframe.reset();
  assert(!snapshot.back().document.AsRenderFrameHostIfValid());
  auto new_iframe=std::make_unique<content::RenderFrameHost>(9,&t.context);
  assert(t.permission->Events().size()==2);
  t.Record(*new_iframe,1,"capture_blocked_page");
  events=t.permission->Events();assert(events.size()==3);
  t.Expect(events.back(),new_iframe.get(),1,"capture_blocked_page");
  t.permission->RevokeDocument(&t.child);
  events=t.permission->Events();assert(events.size()==2);
  t.Expect(events[0],&t.other,2,"capture_waiting");
  t.Expect(events[1],new_iframe.get(),1,"capture_blocked_page");
}

static void RevokeTreeAndMasks() {
  EventsTest t;unsigned revoked=0;
  t.permission->SetPolicy({},[&](auto*){++revoked;},3);
  content::RenderFrameHost grandchild{4,&t.context};t.child.children={&grandchild};
  t.Grant(t.frame,3);t.Grant(t.child,3);t.Grant(grandchild,3);t.Grant(t.other,3);
  t.permission->SetDocumentBlocked(&t.frame,1,true);
  assert(revoked==1&&t.permission->Allows(&t.frame,2));
  t.permission->SetDocumentBlocked(&t.frame,1,true);
  t.permission->SetDocumentBlocked(&t.frame,1,false);
  assert(revoked==1&&t.permission->Allows(&t.frame,2));
  t.permission->SetDocumentBlocked(&t.frame,2,false);assert(revoked==2);
  auto events=t.permission->Events();assert(events.size()==8);
  t.Expect(events.back(),&t.frame,2,"capture_ask");
  t.permission->RevokeDocument(&t.child);assert(revoked==3);
  events=t.permission->Events();assert(events.size()==4);
  for (const auto& event:events)
    assert(event.document.AsRenderFrameHostIfValid()==&t.frame||event.document.AsRenderFrameHostIfValid()==&t.other);
  assert(!t.permission->Allows(&t.child,1)&&!t.permission->Allows(&grandchild,2));
  assert(t.permission->Allows(&t.other,3));
  t.permission->RevokeDocument(&t.frame);assert(revoked==4);
  events=t.permission->Events();assert(events.size()==2);
  assert(t.permission->LastRequestFrame()==nullptr);
  t.permission->RevokeAll();assert(revoked==5&&t.permission->Events().empty());
}

static void ObserverCoalescing() {
  EventsTest t;unsigned changed=0;
  t.permission->SetUiChanged([&]{++changed;});
  t.Record(t.frame,3);t.Record(t.child,1);
  t.permission->SetDocumentBlocked(&t.child,1,true);
  t.permission->RefreshStatus();
  assert(changed==0&&base::tasks.size()==1);
  base::Drain();assert(changed==1&&base::tasks.empty());
  t.permission->RevokeDocument(&t.frame);t.permission->RevokeAll();t.permission->RevokeAll();
  assert(base::tasks.size()==1&&changed==1);
  base::Drain();assert(changed==2&&t.permission->Events().empty());
  for (unsigned invalid:{0u,4u,std::numeric_limits<unsigned>::max()})
    t.permission->SetDocumentBlocked(&t.frame,invalid,true);
  t.permission->SetDocumentBlocked(nullptr,1,true);t.permission->RevokeDocument(nullptr);
  assert(base::tasks.empty()&&changed==2);
  t.Record(t.child,1);t.permission->SetUiChanged({});
  base::Drain();assert(changed==2);
  t.Record(t.frame,2);assert(base::tasks.empty());
}

static void ObserverReentryAndDestruction() {
  {
    EventsTest t;unsigned calls=0;
    t.permission->SetUiChanged([&] {
      ++calls;
      if (calls==1) {
        t.permission->RevokeDocument(&t.frame);
        t.Record(t.other,2,"capture_dismissed");
        assert(base::tasks.size()==1);
      } else {
        assert(calls==2&&t.permission->Events().size()==1);
        t.permission->SetUiChanged({});
      }
    });
    t.Record(t.frame,3);base::Drain();assert(calls==2);
  }
  {
    EventsTest t;unsigned old_calls=0,new_calls=0;
    t.permission->SetUiChanged([&]{++old_calls;});
    t.Record(t.frame,3);t.permission.reset();
    t.permission=std::make_unique<pen::CapturePermissions>();
    t.context.controller.delegate=t.permission.get();
    t.permission->SetUiChanged([&]{++new_calls;});
    t.Record(t.child,1);base::Drain();
    assert(old_calls==0&&new_calls==1);
  }
  {
    EventsTest t;unsigned calls=0;
    t.permission->SetUiChanged([&] {
      ++calls;t.permission->RevokeAll();t.permission.reset();
    });
    t.Record(t.frame,3);base::Drain();assert(calls==1&&!t.permission);
  }
  {
    EventsTest t;unsigned calls=0;
    t.permission->SetUiChanged([&]{++calls;assert(t.permission->Events().empty());});
    auto frame=std::make_unique<content::RenderFrameHost>(9,&t.context);
    t.Record(*frame,3);frame.reset();base::Drain();assert(calls==1);
  }
}

static void SubscriptionAndUi() {
  for (bool destroy:{false,true}) {
    EventsTest t;
    content::PermissionController::SubscriptionsMap subscriptions;
    t.permission->map_=&subscriptions;
    unsigned observer=0,ui=0;
    auto sub=std::make_unique<content::PermissionResultSubscription>();
    sub->render_frame_id=t.frame.id;sub->requesting_origin=t.frame.origin.GetURL();
    sub->permission_descriptor=std::make_shared<blink::mojom::PermissionDescriptor>(1);
    sub->callback=[&](auto result,bool override) {
      assert(!override&&result.status==Status::GRANTED);++observer;
      if (destroy) t.permission.reset();
      else { subscriptions.entries.clear();t.Record(t.child,2); }
    };
    subscriptions.entries[1]=std::move(sub);
    t.permission->OnPermissionStatusChangeSubscriptionAdded(1);
    t.permission->SetUiChanged([&]{++ui;});
    t.Grant(t.frame,1);assert(base::tasks.size()==1);base::Drain();
    assert(observer==1&&ui==(destroy?0u:2u));
  }
}

static void PeekIsReadOnly() {
  EventsTest t;pen::CaptureActivation activation;activation.Mark(100);
  unsigned admission=0,revoked=0,ui=0;
  t.Grant(t.frame,1);
  t.permission->SetDocumentBlocked(&t.child,2,true);
  t.permission->admission_=[&](bool consume) {
    ++admission;if (consume) activation.Consume(101);
    t.permission->RevokeAll();return false;
  };
  t.permission->revoked_=[&](auto*){++revoked;};
  t.permission->SetUiChanged([&]{++ui;});
  const auto& permission=*t.permission;
  auto expect=[&](content::RenderFrameHost* frame,unsigned mask,const char* reason) {
    assert(std::string_view(permission.PeekReason(frame,mask))==reason);
  };
  expect(&t.frame,1,"capture_allowed_page");expect(&t.frame,2,"capture_ask");
  expect(&t.frame,3,"capture_ask");expect(&t.child,2,"capture_blocked_page");
  expect(&t.child,3,"capture_blocked_page");expect(nullptr,1,"capture_document_gone");
  for (unsigned mask:{0u,4u,std::numeric_limits<unsigned>::max()}) expect(&t.frame,mask,"capture_unsupported");
  t.frame.microphone=false;expect(&t.frame,1,"capture_frame_policy");t.frame.microphone=true;
  t.frame.camera=false;expect(&t.frame,2,"capture_frame_policy");t.frame.camera=true;
  t.frame.live=false;expect(&t.frame,1,"capture_document_gone");t.frame.live=true;
  t.frame.eligible=false;expect(&t.frame,1,"capture_document_gone");t.frame.eligible=true;
  t.frame.has_contents=false;expect(&t.frame,1,"capture_background");t.frame.has_contents=true;
  t.frame.contents.visibility=content::Visibility::HIDDEN;expect(&t.frame,1,"capture_background");
  t.frame.contents.visibility=content::Visibility::VISIBLE;
  t.frame.origin={"http://insecure.test"};expect(&t.frame,1,"capture_insecure");
  expect(&t.child,1,"capture_insecure");t.frame.origin={"https://owned.test"};
  t.permission->allowed_mask_=2;expect(&t.frame,1,"capture_unavailable");t.permission->allowed_mask_=3;
  assert(admission==0&&revoked==0&&ui==0&&base::tasks.empty());
  assert(t.permission->Events().size()==2&&activation.Consume(102));
  assert(std::string_view(t.permission->Reason(&t.frame,1))=="capture_host_blocked");
  assert(admission==1&&revoked==1&&t.permission->Events().empty());
  base::Drain();assert(ui==1);
}

static void ActualLeases() {
  EventsTest t;pen::CaptureSessions sessions;
  t.Grant(t.frame,3);
  assert(!sessions.HasLease(&t.frame,1,false));
  const auto audio=sessions.leases_.Reserve({t.frame.GetWeakDocumentPtr(),1});
  const auto video=sessions.leases_.Reserve({t.frame.GetWeakDocumentPtr(),2});
  assert(audio&&video&&sessions.HasLease(&t.frame,3,false));
  assert(!sessions.HasLease(&t.frame,1,true)&&!sessions.HasLease(&t.child,1,false));
  assert(sessions.leases_.Start(audio,[]{}));
  assert(sessions.HasLease(&t.frame,1,true)&&!sessions.HasLease(&t.frame,3,true));
  assert(sessions.leases_.Start(video,[]{}));assert(sessions.HasLease(&t.frame,3,true));
  t.permission->RevokeAll();assert(sessions.HasLease(&t.frame,3,true));
  assert(sessions.leases_.Retire(audio));assert(!sessions.HasLease(&t.frame,3,false));
  assert(sessions.HasLease(&t.frame,2,true));
  t.frame.Navigate();assert(!sessions.HasLease(&t.frame,2,false));
  auto iframe=std::make_unique<content::RenderFrameHost>(9,&t.context);
  auto id=sessions.leases_.Reserve({iframe->GetWeakDocumentPtr(),3});assert(id);
  assert(sessions.HasLease(iframe.get(),3,false));iframe.reset();
  auto replacement=std::make_unique<content::RenderFrameHost>(9,&t.context);
  assert(!sessions.HasLease(replacement.get(),1,false));
  auto replacement_id=sessions.leases_.Reserve({replacement->GetWeakDocumentPtr(),2});assert(replacement_id);
  assert(sessions.HasLease(replacement.get(),2,false)&&!sessions.HasLease(replacement.get(),2,true));
  assert(sessions.leases_.Reserve({t.child.GetWeakDocumentPtr(),1}));
  assert(!sessions.leases_.Reserve({t.child.GetWeakDocumentPtr(),1}));
  for (unsigned invalid:{0u,4u,7u,std::numeric_limits<unsigned>::max()})
    assert(!sessions.HasLease(replacement.get(),invalid,false));
  assert(!sessions.HasLease(nullptr,1,false));
  assert(sessions.leases_.Retire(id)&&sessions.leases_.Retire(video));
  sessions.leases_.Cancel([](const auto&){return true;});
  assert(!sessions.HasLease(replacement.get(),2,false));
}

int main(int argc,char** argv) {
  const std::vector<std::pair<const char*,void(*)()>> cases={
    {"masks_latest",MasksAndLatest},{"bounded",BoundedHistory},
    {"documents_iframes",DocumentsAndIframes},{"revoke_tree_masks",RevokeTreeAndMasks},
    {"observer_coalescing",ObserverCoalescing},{"observer_reentry_destruction",ObserverReentryAndDestruction},
    {"subscription_ui",SubscriptionAndUi},{"peek_read_only",PeekIsReadOnly},{"actual_leases",ActualLeases},
  };
  bool ran=false;
  for (const auto& [name,test]:cases) {
    if (argc>1&&std::string_view(argv[1])!=name) continue;
    test();assert(base::tasks.empty());ran=true;std::cout<<name<<" PASS\n";
  }
  assert(ran);
}

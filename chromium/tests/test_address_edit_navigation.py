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
"""Sanitize actual navigation publication with fake Content/Views boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = r'''
#include <cassert>
#include "pen_capsule.h"
#include "pen_internal_history.h"
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>
namespace base {
struct TimeTicks {static TimeTicks Now(){return {};}};
std::u16string UTF8ToUTF16(const std::string& s) { return {s.begin(),s.end()}; }
std::string UTF16ToUTF8(const std::u16string& s) { return {s.begin(),s.end()}; }
template<class T> struct WeakPtr {
 T* p=nullptr; explicit operator bool() const{return p;}
 T* operator->() const{return p;}
};
template<class F,class... A> int BindOnce(F,A...){return 0;}
}
struct Url { std::string spec()const{return "https://settled.test/";}
 bool SchemeIs(const char*)const{return false;}
 bool has_host()const{return true;} std::string host()const{return "settled.test";}
 bool has_port()const{return false;} std::string port()const{return {};}
 bool SchemeIsHTTPOrHTTPS()const{return true;} };
using GURL=Url;
namespace net {bool IsCertStatusError(int){return false;}}
namespace content { struct NavigationHandle {
 bool primary=true,committed=true,same=false,error=false;
 bool IsInPrimaryMainFrame()const{return primary;} bool HasCommitted()const{return committed;}
 bool IsSameDocument()const{return same;} bool IsErrorPage()const{return error;}
 bool DidReplaceEntry()const{return false;} bool IsHistory()const{return false;}
 bool ShouldUpdateHistory()const{return true;}
 Url GetURL()const{return {};}
}; }
struct Field {std::u16string text=u"draft";int writes=0;bool focused=false;
 bool HasFocus()const{return focused;}
 const std::u16string& GetText()const{return text;}
 void SetText(std::u16string s){text=s;++writes;}
 void SetDisplayTitle(std::u16string){} void SetTooltipText(std::u16string){}
 void SetSecurityWarning(bool){} };
struct Keyboard {std::string id_;bool address_target_=false;
 ACTUAL_OWNERSHIP
};
struct BrowserStore {int RecordVisit(){return 0;}};
struct Tasks {int calls=0;void PostTaskAndReplyWithResult(int,int,int){++calls;}};
struct Entry {struct SSL {int cert_status=0;};SSL GetSSL()const{return {};}};
struct Controller {bool CanGoBack()const{return false;} bool CanGoForward()const{return false;}
 Entry* GetLastCommittedEntry(){return nullptr;}};
struct Contents {std::u16string GetTitle(){return u"Title";}
 Url url;const Url& GetLastCommittedURL()const{return url;}
 Controller controller;Controller& GetController(){return controller;}};
struct Departure {int calls=0;void Cancel(){++calls;}};
struct Timer {int stops=0;void Stop(){++stops;}};
struct Portal {int checks=0;void Check(){++checks;}};
struct LayoutRoot {void InvalidateLayout(){}};
#define FROM_HERE 0
namespace pen {
struct Window {
 bool closing_=false,exiting_=false,recovery_needed_=true,tabs_refresh_pending_=false;
 uint64_t navigation_epoch_=0,tab_document_epoch_=0;
 std::shared_ptr<int> visit_;
 std::optional<std::pair<bool,bool>> navigation_buttons_;
 Timer toolbar_timer_;
 pen::PageHeadPull page_head_pull_;bool page_head_at_down_=false;
 base::TimeTicks page_document_started_;
 pen::CapsuleState capsule_;bool capsule_web_gesture_=true;Timer capsule_animation_;
 pen::CapsuleHorizontalSwipe capsule_direct_swipe_;bool capsule_direct_block_=false;
 Portal portal;Portal* portal_=&portal;
 bool capsule_controls_held_=false;
 LayoutRoot root; LayoutRoot* root_=&root;
 const void* capsule_scroll_widget_=nullptr;
 int capsule_scroll_begin_=0,capsule_scroll_sent_=0,capsule_scroll_ack_=0,capsule_release_=0;
 bool internal_visible=false;
 InternalHistory internal_history_;
 Url internal_route_;std::u16string internal_title_;
 std::optional<int> sent_scroll_tail_=46;
 uint64_t toolbar_visibility_epoch_=9;
 struct Tab {std::string url="https://old.test/",title="old";};
 struct {struct {int id=1;}profile;std::vector<Tab> tabs{Tab{}};}state_;
 size_t active_tab_=0;
 Departure tab_departure_;Field field;Field* address_=&field;
 Keyboard keyboard;Keyboard* keyboard_=&keyboard;
 Tasks tasks;Tasks* io_=&tasks;Contents contents;Contents* contents_=&contents;
 BrowserStore* store_=nullptr;
 struct Factory {base::WeakPtr<Window>GetWeakPtr(){return {};}}weak_factory_;
 int captured=0,persisted=0,toolbar=0,extension_events=0,permission_updates=0,input_widget_refreshes=0;
 void InstallRecoveryView(){}void ApplyPageZoom(){}void PublishGesturePolicy(){}
 void CaptureTab(){++captured;}void Persist(const char*){++persisted;}
 void SchedulePersist(){++persisted;}void QueueVisit(bool){++tasks.calls;}
 void UpdateToolbar(){++toolbar;if(!InternalPageVisible())UpdateCapsuleAddress();}void TitleWasSet(void*){}
 std::u16string Text(const char* name)const{return base::UTF8ToUTF16(name);}
 void NotifyExtensionTabsChanged(){++extension_events;}
 void UpdatePermissionStatus(){++permission_updates;}
 bool InternalPageVisible()const{return internal_visible;}
 void ResetPageTools(){}
 void RefreshToolbarInputWidgets(){++input_widget_refreshes;}
 void DidFinishNavigation(content::NavigationHandle*);
 void UpdateCapsuleAddress();
 void CancelToolbarVisibility();
};
ACTUAL_NAVIGATION
}
int main(){
 for(int mode=0;mode<7;++mode){
  pen::Window w;content::NavigationHandle nav;
  if(mode==0)w.keyboard_=nullptr;
  if(mode==1||mode==2){w.keyboard.id_="local-or-official-session";w.keyboard.address_target_=true;}
  if(mode==3)w.keyboard.id_="web-field-session";
  if(mode==4)w.keyboard.address_target_=true;
  // Focus arrives before the asynchronous keyboard-open timer. Navigation
  // must not reset text/selection in that interval, including an error commit.
  if(mode==5||mode==6){w.field.focused=true;w.keyboard_=nullptr;nav.error=mode==6;}
  w.DidFinishNavigation(&nav);
  assert(w.field.writes==((mode==1||mode==2||mode==5||mode==6)?0:1));
  if(mode==1||mode==2||mode==5||mode==6)assert(w.field.text==u"draft");
  assert(w.captured==0&&w.persisted==1&&w.toolbar==1&&w.tasks.calls==(mode==6?0:1));
  assert(w.extension_events==1);
  assert(w.permission_updates==1);
  assert(w.input_widget_refreshes==1);
  assert(w.portal.checks==(mode==6?1:0));
  assert(!w.capsule_web_gesture_ && w.capsule_animation_.stops==1 && w.toolbar_visibility_epoch_==10 && w.toolbar_timer_.stops==1);
 }
 for(int mode=0;mode<3;++mode){
  pen::Window w;content::NavigationHandle nav;
  if(mode==0)w.closing_=true;
  if(mode==1)nav.primary=false;
  if(mode==2)nav.committed=false;
  w.DidFinishNavigation(&nav);assert(w.field.writes==0&&w.captured==0&&w.tasks.calls==0&&w.extension_events==0);
  assert(w.permission_updates==(mode==1?1:0));
  assert(w.input_widget_refreshes==0);
  assert(w.capsule_web_gesture_ && w.capsule_animation_.stops==0 && w.toolbar_visibility_epoch_==9 && w.toolbar_timer_.stops==0);
 }
 pen::Window same;content::NavigationHandle nav;nav.same=true;
 same.DidFinishNavigation(&nav);
 assert(same.capsule_web_gesture_ && same.capsule_animation_.stops==0 && same.toolbar_visibility_epoch_==9 && same.toolbar_timer_.stops==0);
 assert(same.sent_scroll_tail_==46);
 assert(!same.input_widget_refreshes);
 pen::Window internal;
 internal.internal_visible=true;internal.internal_history_.Push({pen::Panel::kSettings,{},{},false});
 nav.same=false;internal.DidFinishNavigation(&nav);
 assert(internal.field.writes==0 && internal.capsule_web_gesture_ && internal.internal_history_.current());
 assert(!internal.sent_scroll_tail_ && internal.persisted==1);
 pen::Window failed;nav.error=true;failed.DidFinishNavigation(&nav);
 assert(failed.portal.checks==1);
 pen::Window child;nav.primary=false;child.DidFinishNavigation(&nav);
 assert(child.portal.checks==0);
}
'''

with tempfile.TemporaryDirectory(prefix='address-edit-navigation-') as temporary:
    root = Path(temporary)
    window_source = (ROOT/'chromium/embedder/pen_window.cc').read_text()
    navigation = method(window_source, 'void Window::DidFinishNavigation(')
    navigation += '\n' + method(window_source, 'void Window::UpdateCapsuleAddress(')
    navigation = method((ROOT/'chromium/embedder/pen_window_toolbar.cc').read_text(),
                        'void Window::CancelToolbarVisibility(')+'\n'+navigation
    ownership = method((ROOT/'chromium/embedder/pen_native_keyboard.h').read_text(), 'bool IsAddressEditing() const')
    source = root/'test.cc'
    source.write_text(FIXTURE.replace('ACTUAL_NAVIGATION',navigation).replace('ACTUAL_OWNERSHIP',ownership))
    binary = root/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',
        '-I'+str(ROOT/'chromium/embedder'),str(source),str(ROOT/'chromium/embedder/pen_internal_history.cc'),'-o',str(binary)],check=True,timeout=45)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    # Confirm that restoring the unfocused-only publication rule is caught.
    old = navigation.replace('!address_->HasFocus() && ', '')
    assert old != navigation
    source.write_text(FIXTURE.replace('ACTUAL_NAVIGATION',old).replace('ACTUAL_OWNERSHIP',ownership))
    subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror',
        '-I'+str(ROOT/'chromium/embedder'),str(source),str(ROOT/'chromium/embedder/pen_internal_history.cc'),'-o',str(binary)],check=True,timeout=45)
    rejected = subprocess.run([str(binary)],capture_output=True,text=True,timeout=10)
    assert rejected.returncode and 'w.field.writes' in rejected.stderr, 'Missing pre-keyboard focus regression coverage'
print('Actual navigation publication and address ownership: local/system edits preserved, tab/history still updated; Content/Views mocked')

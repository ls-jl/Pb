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
"""Production announcement UI admission and rows; explicit Views/task boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'chromium/embedder'
source = (E / 'pen_window_announcements.cc').read_text()
close = method((E / 'pen_window_menus.cc').read_text(), 'void Window::ClosePanel(')
assert 'window->RestoreContentInputFocus();\n            window->UpdateCapsuleAddress();' in close
assert 'RestoreContentInputFocus();\n    UpdateCapsuleAddress();' in close
fixture = r'''
#include <algorithm>
#include <cassert>
#include <functional>
#include <memory>
#include <set>
#include <string>
#include <vector>
#include "pen_announcement_model.h"
#include "pen_ui_model.h"
#include "pen_strings.h"
#define FROM_HERE 0
namespace base {
template<class T>using WeakPtr=T*;
template<class T>struct WeakPtrFactory {T* owner;T* GetWeakPtr(){return owner;}};
struct RepeatingClosure:std::function<void()> {
  using std::function<void()>::function;
  RepeatingClosure()=default;
  void Run(){(*this)();}
};
template<class F,class... Args>auto BindRepeating(F f,Args... args){return std::bind_front(f,args...);}
template<class F,class... Args>auto BindOnce(F f,Args... args){return std::bind_front(f,args...);}
template<class T>std::u16string NumberToString16(T n){auto s=std::to_string(n);return {s.begin(),s.end()};}
std::u16string UTF8ToUTF16(const std::string& s){return {s.begin(),s.end()};}
struct SequencedTaskRunner {
  std::vector<RepeatingClosure> tasks;
  static auto* GetCurrentDefault(){static SequencedTaskRunner runner;return &runner;}
  void PostTask(int,RepeatingClosure task){tasks.push_back(std::move(task));}
  void Pump(){auto pending=std::move(tasks);tasks.clear();for(auto& task:pending)task.Run();}
};
}
namespace pen {
struct InternalPageRow {
  std::u16string text; base::RepeatingClosure action;
  bool danger=false,enabled=true;
  std::string id={},kind={},action_key={};
  std::u16string detail={},value={};
};
struct Surface {bool visible=false;bool GetVisible()const{return visible;}};
struct Widget {bool active=true;bool IsActive()const{return active;}};
struct Host {bool accepts=true;bool host_accepts_input()const{return accepts;}};
struct Address {bool focus=false;bool HasFocus()const{return focus;}};
struct Keyboard {bool local=false,system=false;bool IsLocalOpen()const{return local;}bool IsSystemOpen()const{return system;}};
struct Departure {bool blocked=false;bool busy()const{return blocked;}};
struct Announcements {
  bool pending=true,busy=false;unsigned refreshes=0;
  size_t index=0;std::string message;
  std::vector<announcements::Entry> data{{"new","2026-12-09T00:00:00Z","Latest","Body"},
      {"old","2026-12-08T00:00:00Z","Older","Old body"}};
  bool auto_pending()const{return pending;}void DismissAutomatic(){pending=false;}
  bool loading()const{return busy;}unsigned attempts()const{return 1;}
  const auto& error()const{return message;}const auto& entries()const{return data;}
  size_t selected()const{return index;}void Select(size_t n){assert(n<data.size());index=n;}
  void Refresh(){++refreshes;}
};
struct Window {
  std::unique_ptr<Announcements> announcements_=std::make_unique<Announcements>();
  bool closing_=false,exiting_=false,updates_stopped_=false,renderer_ready_published_=true;
  bool fullscreen_=false,panel_closing_=false,announcement_show_posted_=false;
  int pending_restart_=0,rebuilds=0,shows=0;
  std::unique_ptr<Widget> widget_=std::make_unique<Widget>();
  Host host;Host* audio_routes_=&host;
  Address address;Address* address_=&address;
  Keyboard keyboard;Keyboard* keyboard_=&keyboard;
  Surface dialogs,capture,file;
  Surface *dialogs_=&dialogs,*capture_prompt_=&capture,*file_chooser_=&file;
  Departure tab_departure_;std::set<int> contacts_;Panel panel_=Panel::kNone;
  base::WeakPtrFactory<Window> weak_factory_{this};
  std::u16string Text(const char* id){return Localized(id,false);}
  void ShowPanel(Panel p){panel_=p;++shows;}
  void RebuildPanel(){++rebuilds;}
  void ClosePanel(){panel_=Panel::kNone;}
  bool CanShowAnnouncements()const;
  void MaybeShowAnnouncements();void OpenAnnouncements();void OnAnnouncementsChanged();
  std::vector<InternalPageRow> BuildAnnouncementRows();
};
PRODUCTION_UI
}
int main(){
  using namespace pen;Window w;
  assert(w.CanShowAnnouncements());
  for(bool* block:{&w.closing_,&w.exiting_,&w.updates_stopped_,&w.fullscreen_,&w.panel_closing_,
      &w.keyboard.local,&w.keyboard.system,&w.dialogs.visible,&w.capture.visible,&w.file.visible,&w.address.focus,
      &w.tab_departure_.blocked}){*block=true;assert(!w.CanShowAnnouncements());*block=false;}
  for(bool* ready:{&w.renderer_ready_published_,&w.widget_->active,&w.host.accepts}){
    *ready=false;assert(!w.CanShowAnnouncements());*ready=true;
  }
  w.contacts_.insert(1);assert(!w.CanShowAnnouncements());w.contacts_.clear();
  w.panel_=Panel::kMenu;assert(!w.CanShowAnnouncements());w.panel_=Panel::kNone;
  w.pending_restart_=72;assert(!w.CanShowAnnouncements());w.pending_restart_=0;
  auto* runner=base::SequencedTaskRunner::GetCurrentDefault();
  w.MaybeShowAnnouncements();w.MaybeShowAnnouncements();assert(runner->tasks.size()==1);
  w.keyboard.local=true;runner->Pump();assert(w.shows==0 && !w.announcement_show_posted_);
  w.keyboard.local=false;w.MaybeShowAnnouncements();runner->Pump();
  assert(w.shows==1 && w.panel_==Panel::kAnnouncements && !w.announcements_->pending);
  auto rows=w.BuildAnnouncementRows();
  auto find=[&](const char* id)->InternalPageRow& {
    auto p=std::ranges::find(rows,std::string(id),&InternalPageRow::id);assert(p!=rows.end());return *p;
  };
  assert(find("announcement-title-new").text==u"Latest");
  assert(std::ranges::find(rows,std::string("announcement_older"),&InternalPageRow::id)<
      std::ranges::find(rows,std::string("announcement-body-new"),&InternalPageRow::id));
  assert(!find("announcement_newer").enabled && find("announcement_older").enabled);
  auto stale=find("announcement_older").action;
  find("announcement_older").action.Run();assert(w.announcements_->index==1);
  w.ClosePanel();stale.Run();assert(w.announcements_->index==1);
  w.panel_=Panel::kAnnouncements;w.announcements_->data.erase(w.announcements_->data.begin()+1);
  w.announcements_->index=0;stale.Run();assert(w.announcements_->index==0);
  w.announcements_->busy=true;rows=w.BuildAnnouncementRows();assert(!find("announcement-refresh").enabled);
  w.announcements_->busy=false;w.announcements_->data.clear();rows=w.BuildAnnouncementRows();
  assert(find("announcement-empty").text==w.Text("announcement_empty"));
  w.announcements_->message="announcement_unreachable";rows=w.BuildAnnouncementRows();
  assert(find("announcement-error").kind=="alert");
  w.updates_stopped_=true;find("announcement-refresh").action.Run();assert(w.announcements_->refreshes==0);
  { // Panel closing updates controls before restoring focus in this same task.
    Window deferred;deferred.panel_=Panel::kRotation;deferred.address.focus=true;
    deferred.MaybeShowAnnouncements();assert(runner->tasks.size()==1);
    deferred.panel_=Panel::kNone;deferred.address.focus=false;runner->Pump();
    assert(deferred.shows==1 && !deferred.announcements_->pending);
  }
  { // A queued attempt must not steal a held contact; final UP wakes it again.
    Window deferred;deferred.contacts_.insert(7);deferred.MaybeShowAnnouncements();runner->Pump();
    assert(deferred.shows==0);
    deferred.contacts_.erase(7);deferred.MaybeShowAnnouncements();runner->Pump();assert(deferred.shows==1);
  }
}
'''
fixture = fixture.replace('PRODUCTION_UI', source[source.index('namespace pen {') + len('namespace pen {'):source.rindex('}  // namespace pen')])
with tempfile.TemporaryDirectory(prefix='pb-announcement-window-') as folder:
    unit = Path(folder) / 'fixture.cc'
    binary = Path(folder) / 'fixture'
    unit.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(E),
                    str(unit), str(E / 'pen_strings.cc'), '-o', str(binary)], check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
                   ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Production announcement UI: deferred admission, recheck on posted task, pager bounds, '
      'loading/empty/error states and stale actions passed under ASan/UBSan; Views/controller boundaries adapted')

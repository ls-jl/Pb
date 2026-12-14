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
// Host boundaries only. Production UI bodies are inserted unchanged below.
#include <algorithm>
#include <cassert>
#include <charconv>
#include <cmath>
#include <codecvt>
#include <cstdio>
#include <cstdarg>
#include <cstdint>
#include <functional>
#include <iostream>
#include <locale>
#include <memory>
#include <optional>
#include "pen_capsule.h"
#include <sstream>
#include <string>
#include <utility>
#include <vector>
#include "pen_update_model.h"
#include "pen_ui_model.h"
#include "pen_strings.h"
#include "pen_preferences.h"
#include "pen_local_keyboard_theme.h"
#define LOG(level) std::clog
#define PEN_UPDATE_TEST_FILE_PATH_H_
struct GURL { GURL()=default;explicit GURL(const std::string&) {} };
namespace base {
struct TimeTicks {
  int64_t value=0;
  inline static int64_t now=1;
  static TimeTicks Now(){return {now};}
};
int64_t operator-(TimeTicks a,TimeTicks b){return a.value-b.value;}
int64_t Seconds(int64_t n){return n;}
using RepeatingClosure = std::function<void()>;
struct CommandLine {
  static CommandLine* ForCurrentProcess() {static CommandLine value; return &value;}
  std::string GetSwitchValueASCII(const char*) const {return {};}
  bool HasSwitch(const char*) const {return false;}
};
class FilePath {
 public:
  explicit FilePath(std::string value = {}):value_(std::move(value)) {}
  bool empty() const {return value_.empty();}
 private:
  std::string value_;
};
std::u16string UTF8ToUTF16(const std::string& value) {
  return std::wstring_convert<std::codecvt_utf8_utf16<char16_t>,char16_t>().from_bytes(value);
}
template<class T> std::u16string NumberToString16(T value) {return UTF8ToUTF16(std::to_string(value));}
template<class T> std::string NumberToString(T value) {return std::to_string(value);}
bool StringToInt(const std::string& text,int* out) {
  const auto result=std::from_chars(text.data(),text.data()+text.size(),*out);
  return result.ec==std::errc{} && result.ptr==text.data()+text.size();
}
std::string StringPrintf(const char* format,...) {
  char buffer[2048];va_list args;va_start(args,format);
  const int size=vsnprintf(buffer,sizeof(buffer),format,args);va_end(args);
  assert(size>=0 && size<static_cast<int>(sizeof(buffer)));return buffer;
}
template<class T> struct WeakPtr {
  T* pointer;std::weak_ptr<int> alive;
  explicit operator bool() const {return !alive.expired();}
  T* get() const {return alive.expired()?nullptr:pointer;}
  T* operator->() const {assert(!alive.expired());return pointer;}
};
template<class T> struct WeakFactory {
  T* owner;std::shared_ptr<int> token=std::make_shared<int>(0);
  WeakPtr<T> GetWeakPtr() {return {owner,token};}
};
template<class M,class T,class... Bound> auto BindRepeating(M method,WeakPtr<T> weak,Bound... bound) {
  return [method,weak,...bound=std::move(bound)](auto&&... args) {
    if(weak)std::invoke(method,weak.get(),bound...,std::forward<decltype(args)>(args)...);
  };
}
template<class M,class T> auto BindOnce(M method,WeakPtr<T> weak) {return BindRepeating(method,weak);}
}
#include "pen_update_archive.h"
using SkColor=unsigned;
constexpr SkColor SK_ColorWHITE=0xffffff;
constexpr SkColor SkColorSetRGB(int r,int g,int b){return (r<<16)|(g<<8)|b;}
namespace gfx {
enum {NO_ELIDE,ALIGN_LEFT};
struct FontList {explicit FontList(std::string){}};
struct Point {int x_=0,y_=0;int x()const{return x_;}int y()const{return y_;}};
struct Rect {
  int x_=0,y_=0,w_=0,h_=0;
  int x()const{return x_;}int y()const{return y_;}int width()const{return w_;}int height()const{return h_;}
  Point origin()const{return {x_,y_};}
  void Offset(int x,int y){x_+=x;y_+=y;}
};
struct Insets {explicit Insets(int) {}};
struct Size {int w,h;Size(int w,int h):w(w),h(h){}};
}
namespace views {
struct BoxLayout {
  enum class Orientation{kVertical,kHorizontal};enum class CrossAxisAlignment{kStretch};
  BoxLayout(Orientation,gfx::Insets=gfx::Insets(0),int=0) {}
  template<class T> void SetFlexForView(T*,int) {}
  void set_cross_axis_alignment(CrossAxisAlignment) {}
};
struct View {
  virtual ~View() = default;
  int width_=936,height_=280,id=0,x=0,y=0;bool visible=true,enabled=true;
  std::vector<std::unique_ptr<View>> children;
  std::unique_ptr<BoxLayout> layout;
  template<class T>T* AddChildView(std::unique_ptr<T> child){auto* raw=child.get();children.push_back(std::move(child));return raw;}
  BoxLayout* SetLayoutManager(std::unique_ptr<BoxLayout> value){layout=std::move(value);return layout.get();}
  int width()const{return width_;}int height()const{return height_;}
  void InvalidateLayout() {}
  void SetPreferredSize(gfx::Size size){width_=size.w;height_=size.h;}
  void SetID(int value){id=value;}
  void SetVisible(bool value){visible=value;}
  void SetEnabled(bool value){enabled=value;}
  void SetBackground(std::unique_ptr<int>) {}
  void SetBounds(int a,int b,int w,int h){x=a;y=b;width_=w;height_=h;}
  bool IsDrawn()const{return visible;}
  bool GetEnabled()const{return enabled;}
  gfx::Rect GetVisibleBounds()const{return {0,0,width_,height_};}
  gfx::Rect GetBoundsInScreen()const{return {x,y,width_,height_};}
  View* GetViewByID(int wanted){if(id==wanted)return this;for(auto& child:children)if(auto* result=child->GetViewByID(wanted))return result;return nullptr;}
};
std::unique_ptr<int> CreateRoundedRectBackground(SkColor,int){return std::make_unique<int>(0);}
struct Label:View {
  explicit Label(std::u16string value):text(std::move(value)) {}
  std::u16string text;bool multiline=false,character_break=false;int max_lines=1,elide=-1;
  void SetText(const std::u16string& value){text=value;}
  void SetMultiLine(bool value){multiline=value;}
  void SetMaxLines(int value){max_lines=value;}
  void SetAllowCharacterBreak(bool value){character_break=value;}
  void SetElideBehavior(int value){elide=value;}
  void SetHorizontalAlignment(int) {}
  void SetEnabledColor(SkColor) {}
  void SetFontList(gfx::FontList) {}
  void SizeToFit(int width){width_=width;height_=20*(1+static_cast<int>(std::count(text.begin(),text.end(),u'\n'))+static_cast<int>(text.size())/std::max(1,width/8));}
};
struct MdTextButton:View {
  MdTextButton(std::function<void()> callback,std::u16string label):callback(std::move(callback)),label(std::move(label)) {}
  std::function<void()> callback;std::u16string label;
  void SetCornerRadius(int){}void SetEnabledTextColors(SkColor){}void SetBgColorOverrideDeprecated(SkColor){}
};
struct ToggleButton:View {
  explicit ToggleButton(std::function<void()> callback):callback(std::move(callback)){}
  std::function<void()> callback;bool on=false;
  void SetIsOn(bool value){on=value;}
  void SetAccessibleName(const std::u16string&){}
};
struct ProgressBar:View {double value=0;void SetValue(double next){value=next;}void SetForegroundColor(SkColor){}void SetPreferredHeight(int h){height_=h;}};
}
namespace pen {
PRODUCTION_STAGES
PRODUCTION_PROGRESS
PRODUCTION_SNAPSHOT
PRODUCTION_DIAGNOSTICS_STATUS
void StyleChromeAction(views::MdTextButton*) {}
enum class ChromeButtonRole { kRow, kPrimary, kDanger, kQuiet };
gfx::FontList ChromeFont(double,int,bool=false) {return gfx::FontList("");}
void StyleChromeButton(views::MdTextButton* button,bool,double,ChromeButtonRole) {StyleChromeAction(button);}
struct ToolButton:views::View {
  std::u16string tooltip,accessible;
  void SetTooltipText(const std::u16string& value){tooltip=value;}
  void SetAccessibleName(const std::u16string& value){accessible=value;}
};
class UpdateController {
 public:
  using Install=std::function<void(base::FilePath,update::ArchiveResult)>;
  uint64_t revision=1;
  uint64_t generation() const { return revision; }
  const char* CatalogRoot() const { return state.test_channel ?
      "https://cdn.ls-jl.cn/chromium-test/" : "https://cdn.ls-jl.cn/chromium/"; }
  UpdateSnapshot state;
  DiagnosticsStatus diagnostic;
  unsigned sends=0,retries=0,clears=0,refreshes=0;
  const DiagnosticsStatus& diagnostics()const{return diagnostic;}
  void RefreshDiagnostics(){++refreshes;}
  void SetLauncherDiagnosticsConsent(bool enabled){diagnostic.enabled=enabled;}
  void CancelManualDiagnostics(){}
  void RetryDiagnostics(){++retries;}
  void SendRuntimeLogs(){++sends;}
  void ClearDiagnostics(){++clears;}
  unsigned checks=0,downloads=0,cancels=0,laters=0,shutdowns=0,ready=0,capabilities=0,verified_installs=0;
  void ToggleTestChannel(){state.test_channel=!state.test_channel;if(changed)changed();}
  std::function<void()> changed;
  std::function<void(base::FilePath,update::ArchiveResult)> install;
  const UpdateSnapshot& snapshot()const{return state;}
  bool PrepareTransportTrial(const GURL&) {return false;}
  bool PrepareInstallTrial(std::string,Install) {return false;}
  void BrowserReady(){++ready;}
  void Check(){++checks;state.stage=UpdateStage::kChecking;if(changed)changed();}
  void RefreshInstallCapability(){++capabilities;}
  void InstallVerified(Install callback){++verified_installs;install=std::move(callback);state.stage=UpdateStage::kVerifying;if(changed)changed();}
  void Download(std::function<void(base::FilePath,update::ArchiveResult)> callback){++downloads;install=std::move(callback);state.stage=UpdateStage::kDownloading;if(changed)changed();}
  void Cancel(){++cancels;install={};state.stage=UpdateStage::kCancelled;if(changed)changed();}
  void Later(){++laters;state.notice=false;if(changed)changed();}
  void Shutdown(){++shutdowns;install={};if(changed)changed();}
  void InstallFailed(std::string message){state.message=std::move(message);state.stage=UpdateStage::kVerified;if(changed)changed();}
};
struct UpdateLifecycleSurface {void Close(){}void Cancel(){}};
struct AnnouncementLifecycle {
  unsigned ready=0,shutdowns=0;
  void BrowserReady(){++ready;}
  void Shutdown(){++shutdowns;}
};
struct UpdateLifecycleTimer {unsigned stops=0;void Stop(){++stops;}};
struct UpdateLifecycleDeparture {bool busy()const{return false;}};
struct UpdateLifecyclePortal {
  void Suspend(){SetEnabled(false);}
  bool enabled=true;unsigned changes=0;
  void SetEnabled(bool value){enabled=value;++changes;}
};
struct BrowserContext {
  struct Permissions {void RevokeAll(){}} permissions;
  struct Extensions {bool suspended=false;void SetSuspended(bool value){suspended=value;}} extension;
  Permissions& capture_permissions(){return permissions;}
  Extensions* extensions(){return &extension;}
};
struct InternalPageRow {
  std::u16string text;
  base::RepeatingClosure action;
  bool danger=false,enabled=true;
  GURL destination={};
  std::string id={},action_key={};
  std::string kind={};std::u16string detail={},value={};bool checked=false;
};
class Window {
 public:
  Window(){
    more_=root_->AddChildView(std::make_unique<ToolButton>());more_->SetID(kUpdateMoreControlId);
    update_notice_dot_=more_->AddChildView(std::make_unique<views::View>());
    update_controller_=std::make_unique<UpdateController>();
    update_controller_->changed=[this]{OnUpdateChanged();};
  }
  bool closing_=false,exiting_=false,updates_stopped_=false,update_ready_notified_=false,update_notice_dismissed_=false,dark_=false;
  int pending_restart_=0;Panel panel_=Panel::kNone;
  std::optional<UpdateStage> update_panel_stage_;
  bool update_panel_install_available_=false;
  std::string update_panel_install_reason_;
  base::TimeTicks update_panel_refresh_,capsule_scroll_begin_;
  base::TimeTicks capsule_scroll_sent_,capsule_scroll_ack_,capsule_release_;
  const void* capsule_scroll_widget_=nullptr;
  bool capsule_controls_held_=false;
  std::string update_ui_geometry_;
  std::unique_ptr<UpdateController> update_controller_;
  std::unique_ptr<AnnouncementLifecycle> announcements_=std::make_unique<AnnouncementLifecycle>();
  PRODUCTION_UPDATE_CONSENT
  std::optional<UpdateConsent> update_consent_;
  uint64_t update_consent_serial_=0,panel_epoch_=0;
  views::View root_storage;views::View* root_=&root_storage;int navigation_height_=40;
  ToolButton* more_=nullptr;views::View* update_notice_dot_=nullptr;
  views::View* panel_view=nullptr;
  unsigned rebuilds=0,shows=0;
  std::u16string status_;
  struct {struct {int id=1;Preferences settings;}profile;}state_;
  std::string confirmation_;
  UpdateLifecycleTimer toolbar_timer_;
  CapsuleState capsule_;bool capsule_web_gesture_=true;UpdateLifecycleTimer capsule_animation_;
  CapsuleHorizontalSwipe capsule_direct_swipe_;bool capsule_direct_block_=false;
  std::unique_ptr<int> proxy_test_,portal_login_;
  std::unique_ptr<UpdateLifecyclePortal> portal_=std::make_unique<UpdateLifecyclePortal>();
  PageHeadPull page_head_pull_;bool page_head_at_down_=false;
  uint64_t toolbar_visibility_epoch_=0;
  UpdateLifecycleDeparture tab_departure_;
  UpdateLifecycleSurface prompt;
  UpdateLifecycleSurface* capture_prompt_=&prompt;
  UpdateLifecycleSurface* file_chooser_=&prompt;
  UpdateLifecycleSurface* extension_surface_=nullptr;
  UpdateLifecycleSurface* extension_permission_prompt_=nullptr;
  struct Effects {int Take(){return 0;}} deferred_preference_effects_;
  std::unique_ptr<BrowserContext> context_=std::make_unique<BrowserContext>();
  bool english=true;
  base::WeakFactory<Window> weak_factory_{this};
  std::u16string Text(const char* id)const{return Localized(id,english);}
  void ShowPanel(Panel panel){++shows;++panel_epoch_;panel_=panel;RebuildPanel();}
  void ClosePanel(){++panel_epoch_;panel_=Panel::kNone;RefreshUpdateNotice();}
  void RebuildPanel(int = -1){
    ++rebuilds;
    if(panel_!=Panel::kUpdate&&panel_!=Panel::kDiagnostics&&panel_!=Panel::kConfirm)return;
    if(root_->children.size()>1)root_->children.pop_back();
    if(panel_==Panel::kConfirm){panel_view=root_->AddChildView(BuildDiagnosticsConfirmation());return;}
    panel_view=root_->AddChildView(std::make_unique<views::View>());
    for(auto& row:panel_==Panel::kUpdate?BuildUpdateRows():BuildDiagnosticsRows()) {
      if(row.action){
        auto* item=panel_view->AddChildView(std::make_unique<views::MdTextButton>(std::move(row.action),row.text));
        item->SetEnabled(row.enabled);
      } else {
        // The page shows the role's second line and value with the text.
        auto text=row.text;
        if(!row.detail.empty())text+=u"\n"+row.detail;
        if(!row.value.empty())text+=u"\n"+row.value;
        panel_view->AddChildView(std::make_unique<views::Label>(std::move(text)));
      }
    }
  }
  void ConfirmAction(std::string action,int64_t){confirmation_=std::move(action);ShowPanel(Panel::kConfirm);}
  void BackPanel(){ShowPanel(Panel::kDiagnostics);}
  void PerformConfirmedAction(){if(confirmation_=="diagnostics_send")update_controller_->SendRuntimeLogs();else update_controller_->ClearDiagnostics();BackPanel();}
  void UpdateToolbar(){RefreshUpdateNotice();}
  void ApplyPreferenceEffects(int){}
  void ApplyNetworkPolicy(){portal_->SetEnabled(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"));}
  unsigned local_install_cancels=0;
  void CancelLocalExtensionInstall(){++local_install_cancels;}
  bool BeginRestart(int);
  void CancelToolbarVisibility();
  void CancelRestart();
  void OpenUpdatePanel();void CheckForUpdate();void PromptUpdateDownload();void CancelUpdate();void LaterUpdate();
  void CancelManualDiagnostics();
  void ResolveUpdateConsent(uint64_t,bool);bool UpdateConsentMatches()const;
  void ToggleUpdateTestChannel();
  void BeginUpdateInstall(base::FilePath,update::ArchiveResult);void StopUpdates();void NotifyUpdateBrowserReady();
  // Native journal/IO preparation is exercised by the bridge tests.
  void PrepareUpdateInstall(base::FilePath,update::ArchiveResult) { update_controller_->InstallFailed("update_install_unavailable"); }
  void OnUpdateChanged();void RefreshUpdateNotice();void LogUpdateUi();
  std::u16string CurrentApplicationVersion()const;
  std::vector<InternalPageRow> BuildUpdateRows();
  std::vector<InternalPageRow> BuildDiagnosticsRows();
  void OpenDiagnosticsPanel();void ToggleDiagnosticsConsent();void RetryDiagnostics();
  std::unique_ptr<views::View> BuildDiagnosticsConfirmation();
};
PRODUCTION_CANCEL_TOOLBAR
PRODUCTION_BEGIN_RESTART
PRODUCTION_CANCEL_RESTART
}
PRODUCTION_UPDATE_SOURCE

std::vector<views::Label*> labels(views::View* view) {
  std::vector<views::Label*> result;
  if(auto* label=dynamic_cast<views::Label*>(view))result.push_back(label);
  for(auto& child:view->children){auto nested=labels(child.get());result.insert(result.end(),nested.begin(),nested.end());}
  return result;
}
views::MdTextButton* button(views::View* view,const std::u16string& text) {
  if(auto* control=dynamic_cast<views::MdTextButton*>(view);control && control->label==text)return control;
  for(auto& child:view->children)if(auto* result=button(child.get(),text))return result;
  return nullptr;
}
bool contains(views::View* view,const std::u16string& text) {
  const auto rows=labels(view);return std::any_of(rows.begin(),rows.end(),[&](auto* row){return row->text.find(text)!=std::u16string::npos;});
}
int main() {
  using namespace pen;
  std::ostringstream logs;auto* previous=std::clog.rdbuf(logs.rdbuf());
  for(int width:{280,936})for(bool dark:{false,true})for(bool english:{false,true}) {
    Window window;window.root_->width_=width;window.dark_=dark;window.english=english;
    auto& state=window.update_controller_->state;
    state.current="2.0.1";state.target="2.0.3";
    state.notes={{{{2,0,3}},"<script>PRIVATE_NOTE</script>\n"+std::string(5000,'X')+"\nEND_NOTE"},{{{2,0,2}},"earlier cumulative note"}};
    for(auto stage:{UpdateStage::kIdle,UpdateStage::kChecking,UpdateStage::kCurrent,UpdateStage::kAvailable,
        UpdateStage::kDownloading,UpdateStage::kVerifying,UpdateStage::kVerified,UpdateStage::kInstalling,
        UpdateStage::kCancelled,UpdateStage::kFailed}) {
      state.stage=stage;state.message=stage==UpdateStage::kVerified?"update_install_unavailable":"";
      window.panel_=Panel::kUpdate;window.RebuildPanel();
      assert(contains(window.panel_view,u"2.0.1") && contains(window.panel_view,u"2.0.3"));
      assert(contains(window.panel_view,u"<script>PRIVATE_NOTE</script>") && contains(window.panel_view,u"END_NOTE"));
      assert(contains(window.panel_view,u"earlier cumulative note"));
      if(stage==UpdateStage::kAvailable){
        assert(!state.install_available);
        assert(button(window.panel_view,window.Text("update_download_verify")));
        assert(!button(window.panel_view,window.Text("update_download_install")));
        assert(!contains(window.panel_view,window.Text("update_auto_install")));
        state.install_available=true;window.RebuildPanel();
        assert(button(window.panel_view,window.Text("update_download_install")));
        assert(contains(window.panel_view,window.Text("update_auto_install")));
        state.install_available=false;
      }
      if(stage==UpdateStage::kChecking || stage==UpdateStage::kDownloading || stage==UpdateStage::kVerifying)assert(button(window.panel_view,window.Text("cancel")));
      if(stage==UpdateStage::kVerified){assert(contains(window.panel_view,window.Text("update_install_unavailable")));assert(button(window.panel_view,window.Text("update_later")));assert(button(window.panel_view,window.Text("retry")));assert(!button(window.panel_view,window.Text("cancel")));}
    }
    state.stage=UpdateStage::kDownloading;window.RebuildPanel();
    auto* cancel=button(window.panel_view,window.Text("cancel"));const auto rebuilds=window.rebuilds;
    state.progress={4096,8192,4,false,2048,2,true};window.OnUpdateChanged();
    assert(window.rebuilds==rebuilds && cancel==button(window.panel_view,window.Text("cancel")));
    ++base::TimeTicks::now;window.OnUpdateChanged();
    assert(window.rebuilds==rebuilds+1 && contains(window.panel_view,u"4.0 KiB"));
    state.progress.total=0;state.progress.bytes_per_second=std::nan("");
    ++base::TimeTicks::now;window.OnUpdateChanged();
    assert(contains(window.panel_view,u"--/s"));
  }
  Window window;auto* controller=window.update_controller_.get();
  {
    Window pending;pending.panel_=Panel::kUpdate;
    auto& state=pending.update_controller_->state;state.stage=UpdateStage::kVerified;state.target="2.0.3";
    pending.RebuildPanel();const auto before=pending.rebuilds;
    state.install_available=true;pending.OnUpdateChanged();
    assert(pending.rebuilds==before+1 && button(pending.panel_view,pending.Text("update_install_verified")));
    state.install_available=false;state.install_reason="update_install_pending";pending.OnUpdateChanged();
    assert(pending.rebuilds==before+2 && contains(pending.panel_view,pending.Text("update_install_pending")));
    assert(!button(pending.panel_view,pending.Text("update_install_verified")));
  }
  for(int width:{280,936})for(bool english:{false,true}) {
    Window diagnostic;diagnostic.root_->width_=width;diagnostic.english=english;
    diagnostic.update_ready_notified_=true;
    auto* service=diagnostic.update_controller_.get();service->diagnostic.loaded=true;
    diagnostic.OpenDiagnosticsPanel();
    assert(contains(diagnostic.panel_view,diagnostic.Text("diagnostics_explanation")));
    assert(contains(diagnostic.panel_view,diagnostic.Text("diagnostics_no_token")));
    assert(!button(diagnostic.panel_view,diagnostic.Text("diagnostics_send"))->enabled);
    service->diagnostic.launcher_loaded=true;service->diagnostic.upload_configured=true;
    diagnostic.OnUpdateChanged();
    assert(!button(diagnostic.panel_view,diagnostic.Text("diagnostics_send"))->enabled);
    service->diagnostic.log_bytes=65536;service->diagnostic.manual_status="1234abcd:uploading:1:0";
    diagnostic.OnUpdateChanged();
    assert(button(diagnostic.panel_view,diagnostic.Text("diagnostics_cancel_manual"))->enabled);
    assert(!button(diagnostic.panel_view,diagnostic.Text("diagnostics_send"))->enabled);
    service->diagnostic.manual_status="1234abcd:success:1:201";diagnostic.OnUpdateChanged();
    assert(button(diagnostic.panel_view,diagnostic.Text("diagnostics_send"))->enabled);
    auto send=button(diagnostic.panel_view,diagnostic.Text("diagnostics_send"))->callback;
    send();assert(diagnostic.panel_==Panel::kConfirm && service->sends==0);
    assert(contains(diagnostic.panel_view,diagnostic.Text("diagnostics_send_confirm")));
    auto confirm=button(diagnostic.panel_view,diagnostic.Text("confirm"))->callback;
    confirm();assert(service->sends==1 && !service->diagnostic.enabled);
    diagnostic.state_.profile.id=0;diagnostic.OpenDiagnosticsPanel();
    assert(contains(diagnostic.panel_view,diagnostic.Text("diagnostics_guest")));
    diagnostic.ToggleDiagnosticsConsent();assert(!service->diagnostic.enabled);
    service->diagnostic.busy=true;diagnostic.OnUpdateChanged();
    assert(!button(diagnostic.panel_view,diagnostic.Text("diagnostics_send"))->enabled);
  }
  controller->state.current="PRIVATE_VERSION";controller->state.stage=UpdateStage::kAvailable;controller->state.target="2.0.3";controller->state.notice=true;
  window.OnUpdateChanged();assert(window.shows==0 && window.update_notice_dot_->visible);
  window.LaterUpdate();assert(controller->laters==1 && !window.update_notice_dot_->visible);
  controller->state.notice=true;window.OnUpdateChanged();assert(!window.update_notice_dot_->visible && window.shows==0);
  window.NotifyUpdateBrowserReady();window.NotifyUpdateBrowserReady();assert(controller->ready==1);
  assert(window.announcements_->ready==1);
  window.OpenUpdatePanel();assert(window.shows==1 && controller->checks==0 && controller->capabilities==1);
  { Window idle;idle.OpenUpdatePanel();
    assert(idle.update_controller_->checks==1 && idle.update_controller_->capabilities==1); }
  assert(std::ranges::any_of(window.BuildUpdateRows(),[&](const auto& row) {
    return row.id=="update_channel_enable" && row.detail==window.Text("update_channel_stable");
  }));
  // The channel is a switch labelled "test channel", off on stable.
  assert(button(window.panel_view,window.Text("update_test_channel")));
  assert(std::ranges::any_of(window.BuildUpdateRows(),[&](const auto& row) {
    return row.id=="update_channel_enable" && row.kind=="toggle" && !row.checked;
  }));
  window.ToggleUpdateTestChannel();
  assert(controller->state.test_channel);
  const auto channel_rows=window.BuildUpdateRows();
  assert(std::ranges::any_of(channel_rows,[&](const auto& row) {
    return row.id=="update_channel_disable" && row.text==window.Text("update_test_channel") &&
        row.kind=="toggle" && row.checked && row.enabled;
  }));
  auto click=[&](const char* id) {
    auto* control=button(window.panel_view,window.Text(id));assert(control && control->enabled);
    return control->callback;
  };
  click("update_download_verify")();
  assert(controller->downloads==0 && contains(window.panel_view,window.Text("update_consent_download_only")));
  assert(contains(window.panel_view,u"https://cdn.ls-jl.cn/chromium-test/") && contains(window.panel_view,u"2.0.3"));
  auto stale=click("update_confirm_download");
  click("cancel")();stale();assert(controller->downloads==0);
  click("update_download_verify")();stale();assert(controller->downloads==0);
  auto old_channel=click("update_confirm_download");
  window.ToggleUpdateTestChannel();old_channel();assert(controller->downloads==0);
  for(int cause=0;cause<5;++cause) {
    click("update_download_verify")();
    auto late=click("update_confirm_download");
    switch(cause) {
      case 0:controller->state.target="2.0.4";break;
      case 1:++controller->revision;break;
      case 2:controller->state.channel_pending=true;break;
      case 3:window.ClosePanel();window.OpenUpdatePanel();break;
      case 4:controller->state.install_available=true;break;
    }
    late();assert(controller->downloads==0);
    window.OnUpdateChanged();
    controller->state.channel_pending=false;controller->state.install_available=false;
    window.RebuildPanel();
  }
  click("update_download_verify")();
  auto verified_only=click("update_confirm_download");verified_only();verified_only();
  assert(controller->downloads==1 && !controller->install);
  controller->state.stage=UpdateStage::kAvailable;controller->state.install_available=true;
  window.RebuildPanel();click("update_download_install")();
  assert(contains(window.panel_view,window.Text("update_consent_falcon")) &&
         contains(window.panel_view,u"https://cdn.ls-jl.cn/chromium/"));
  assert(!button(window.panel_view,window.Text("update_confirm_download")));
  assert(controller->downloads==1);
  auto install=click("update_confirm_install");install();install();
  assert(controller->downloads==2 && controller->install);
  update::ArchiveResult archive;archive.error=update::ArchiveError::kNone;
  auto completed=std::move(controller->install);completed(base::FilePath("/PRIVATE_PATH/package.amr"),archive);
  assert(controller->state.stage==UpdateStage::kVerified && controller->state.message=="update_install_unavailable");
  assert(contains(window.panel_view,window.Text("update_install_unavailable")));
  window.RebuildPanel();click("update_install_verified")();
  auto verified_install=click("update_confirm_install");verified_install();verified_install();
  assert(controller->verified_installs==1 && controller->downloads==2 && controller->install);
  window.CheckForUpdate();assert(controller->checks==1);
  window.CancelUpdate();assert(controller->cancels==1);
  window.StopUpdates();window.StopUpdates();assert(controller->shutdowns==1);
  assert(window.announcements_->shutdowns==1);
  window.CheckForUpdate();window.PromptUpdateDownload();window.CancelUpdate();window.NotifyUpdateBrowserReady();
  assert(controller->checks==1 && controller->downloads==2 && controller->cancels==1 && controller->ready==1);
  Window restarting;
  auto* resumed=restarting.update_controller_.get();resumed->state.stage=UpdateStage::kAvailable;
  resumed->state.target="2.0.4";restarting.OpenUpdatePanel();restarting.PromptUpdateDownload();
  auto begin=button(restarting.panel_view,restarting.Text("update_confirm_download"))->callback;
  begin();assert(resumed->downloads==1);
  restarting.capsule_web_gesture_=true;
  restarting.capsule_scroll_widget_=&restarting;
  restarting.capsule_scroll_begin_=restarting.capsule_scroll_sent_=
      restarting.capsule_scroll_ack_=restarting.capsule_release_=base::TimeTicks::Now();
  restarting.toolbar_visibility_epoch_=4;
  restarting.proxy_test_=std::make_unique<int>(1);
  restarting.portal_login_=std::make_unique<int>(1);
  restarting.capsule_direct_swipe_.Begin(7,100,20,40,true);
  restarting.capsule_direct_block_=true;
  assert(restarting.BeginRestart(72) && restarting.pending_restart_==72);
  assert(!restarting.proxy_test_ && !restarting.portal_login_ && !restarting.portal_->enabled);
  assert(!restarting.capsule_direct_swipe_.active() && !restarting.capsule_direct_block_);
  assert(restarting.local_install_cancels==1);
  assert(!restarting.capsule_web_gesture_ && restarting.capsule_animation_.stops==1 && restarting.toolbar_visibility_epoch_==5);
  assert(restarting.toolbar_timer_.stops==1);
  assert(!restarting.capsule_scroll_widget_ && !restarting.capsule_scroll_begin_.value &&
         !restarting.capsule_scroll_sent_.value && !restarting.capsule_scroll_ack_.value &&
         !restarting.capsule_release_.value);
  assert(resumed->cancels==1 && resumed->shutdowns==0 && !restarting.updates_stopped_);
  assert(restarting.context_->extension.suspended);
  restarting.CancelRestart();
  assert(restarting.pending_restart_==0 && !restarting.context_->extension.suspended);
  assert(restarting.portal_->enabled && restarting.portal_->changes==2);
  restarting.CheckForUpdate();assert(resumed->checks==1 && resumed->state.stage==UpdateStage::kChecking);
  resumed->state.stage=UpdateStage::kInstalling;
  assert(!restarting.BeginRestart(75) && restarting.pending_restart_==0);
  assert(resumed->cancels==1 && resumed->shutdowns==0);
  for(bool enabled:{false,true}) {
    Window portal_case;
    portal_case.state_.profile.settings["captive_portal_detection"]=enabled?"1":"0";
    assert(portal_case.BeginRestart(73) && !portal_case.portal_->enabled);
    portal_case.CancelRestart();
    assert(portal_case.portal_->enabled==enabled && portal_case.portal_->changes==2);
  }
  for(const char* message:{"update_storage_failed","update_check_failed","update_catalog_invalid","update_download_failed","update_invalid_archive","update_cancelled","update_install_unavailable"})
    for(bool english:{false,true})assert(Localized(message,english)!=u"?" && !Localized(message,english).empty());
  assert(Localized("update_current",true).find(u"up to date")==std::u16string::npos);
  std::clog.rdbuf(previous);
  assert(logs.str().find("PRIVATE")==std::string::npos && logs.str().find("http")==std::string::npos);
  std::cout<<"Actual update UI methods passed: stages, untruncated plain notes, stable controls, visible notice, shutdown and retained unavailable install\n";
}

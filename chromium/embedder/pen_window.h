// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// UpdateConsent
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_WINDOW_H_
#define PEN_BROWSER_WINDOW_H_
#include "pen_browser/pen_tab_departure.h"
#include "pen_browser/pen_orientation_client.h"
#include "pen_browser/pen_extensions_tab_api.h"
#include <memory>
#include <optional>
#include <set>
#include <utility>
#include "base/scoped_multi_source_observation.h"
#include "base/scoped_observation.h"
#include "pen_browser/pen_capsule.h"
#include "pen_browser/pen_internal_history.h"
#include "pen_browser/pen_page_canvas.h"
#include "base/functional/callback.h"
#include "base/callback_list.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include "pen_browser/pen_browser_store.h"
#include "pen_browser/pen_extensions.h"
#include "pen_browser/pen_catalog.h"
#include "pen_browser/pen_extensions_api.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_renderer_status.h"
#include "pen_browser/pen_ui_model.h"
#include "pen_browser/pen_update_controller.h"
#include "content/public/browser/browsing_data_remover.h"
#include "content/public/browser/web_contents_delegate.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_observer.h"
#include "content/public/browser/gpu_data_manager_observer.h"
#include "content/public/browser/render_widget_host.h"
#include "content/public/browser/render_widget_host_observer.h"
#include "content/public/browser/render_frame_metadata_provider.h"
#include "ui/views/controls/textfield/textfield_controller.h"
#include "ui/views/widget/widget_observer.h"
#include "ui/views/view_tracker.h"
#include "ui/events/event_handler.h"
#include "ui/gfx/geometry/point.h"

namespace content { class BrowserContext; class WebContents; class PenMemoryActivityObserver; }
#include "pen_browser/pen_ui_geometry.h"

namespace views { class View; class WebView; class Textfield; class Widget; class WidgetDelegate;
class ImageButton; class MdTextButton; class ProgressBar; class ScrollView; class Button; class Label; class LabelButton; }
namespace gfx { class Size; }
namespace blink { class WebGestureEvent; }
namespace pen {
namespace licenses { class Reader; }
struct InternalPageRow;
class AudioRoutes;
struct BluetoothOutput;
class ProxyTest;
class Announcements;
class Portal;
class PortalLogin;
struct CaptureRequestKey;
class NativeKeyboard;
class ExtensionSurface;
class ExtensionPermissionPrompt;
class WebDialogView;
class CapturePrompt;
class CaptureSessions;
class FileChooserView;
class PageCanvasView;
class ToolButton;
class PermissionStatusButton;
class CapsuleAddressField;
class Window final : public content::WebContentsDelegate,
                     public content::WebContentsObserver,
                     public content::GpuDataManagerObserver,
                     public content::RenderWidgetHost::InputEventObserver,
                     public content::RenderWidgetHostObserver,
                     public content::RenderFrameMetadataProvider::Observer,
                     public views::TextfieldController,
                     public views::WidgetObserver,
                     public content::BrowsingDataRemover::Observer,
                     public ui::EventHandler,
                     public PenExtensionActionDelegate {
 public:
  Window(content::BrowserContext*, const gfx::Size&, BrowserSnapshot,
         std::shared_ptr<BrowserStore>, scoped_refptr<base::SequencedTaskRunner>);
  ~Window() override;
  void Load(const GURL&);
  bool PreHandleGestureEvent(content::WebContents*, const blink::WebGestureEvent&) override;
  void SetQuitClosure(base::RepeatingClosure closure);
  void ShutdownFromHost();
  // Parent registers this with SetExtensionTabApiDelegate using our WeakPtr.
  void RunExtensionTabCommand(ExtensionTabCommand, ExtensionTabCallback);
  void NotifyExtensionTabsChanged();
  content::JavaScriptDialogManager* GetJavaScriptDialogManager(content::WebContents*) override;
  void RunFileChooser(content::RenderFrameHost*, scoped_refptr<content::FileSelectListener>,
      const blink::mojom::FileChooserParams&) override;
  void RequestMediaAccessPermission(content::WebContents*, const content::MediaStreamRequest&,
      content::MediaResponseCallback) override;
  bool CheckMediaAccessPermission(content::RenderFrameHost*, const url::Origin&,
      blink::mojom::MediaStreamType) override;
  void CaptureDeviceClosed(const CaptureRequestKey&, unsigned, const url::Origin&);
  using content::WebContentsObserver::BeforeUnloadFired;
  void BeforeUnloadFired(content::WebContents*,bool,bool*) override;
  void CloseContents(content::WebContents*) override;
  void OnGpuInfoUpdate() override;
  void OnGpuExtraInfoUpdate() override;
  void OnGpuProcessCrashed() override;
  bool HandleKeyEvent(views::Textfield*, const ui::KeyEvent&) override;
  void DidFinishNavigation(content::NavigationHandle*) override;
  void RenderFrameCreated(content::RenderFrameHost*) override;
  void RenderWidgetHostDestroyed(content::RenderWidgetHost*) override;
  void OnInputEvent(const content::RenderWidgetHost&, const blink::WebInputEvent&,
      InputEventSource) override;
  void OnInputEventAck(const content::RenderWidgetHost&,
      blink::mojom::InputEventResultSource, blink::mojom::InputEventResultState,
      const blink::WebInputEvent&) override;
  void TitleWasSet(content::NavigationEntry*) override;
  void LoadProgressChanged(double) override;
  void DidChangeVisibleSecurityState() override;
  void DidStartLoading() override;
  void DidStopLoading() override;
  void PrimaryMainFrameRenderProcessGone(base::TerminationStatus) override;
  void OnWidgetClosing(views::Widget*) override;
  void OnWidgetActivationChanged(views::Widget*, bool active) override;
  void OnWidgetBoundsChanged(views::Widget*,const gfx::Rect&) override;
  void PollPerformance();
  void ApplyPerformance(const std::string&);
  void OnBrowsingDataRemoverDone(uint64_t) override;
  bool CanEnterFullscreenModeForTab(content::RenderFrameHost*) override;
  void EnterFullscreenModeForTab(content::RenderFrameHost*, const blink::mojom::FullscreenOptions&) override;
  void ExitFullscreenModeForTab(content::WebContents*) override;
  bool IsFullscreenForTabOrPending(const content::WebContents*) override;
  bool ArmDeferredPopup(content::RenderFrameHost*, const GURL&, bool eligible);
  void DidStartNavigation(content::NavigationHandle*) override;
  content::WebContents* OpenURLFromTab(content::WebContents*,const content::OpenURLParams&,
      base::OnceCallback<void(content::NavigationHandle&)>) override;
  bool IsWebContentsCreationOverridden(content::RenderFrameHost*,content::SiteInstance*,
      content::mojom::WindowContainerType,const GURL&,const std::string&,const GURL&) override;
  content::WebContents* CreateCustomWebContents(content::RenderFrameHost*,content::SiteInstance*,bool,
      const GURL&,const std::string&,const GURL&,WindowOpenDisposition,const blink::mojom::WindowFeatures&,
      const content::StoragePartitionConfig&,content::SessionStorageNamespace*) override;
  content::WebContents* AddNewContents(content::WebContents*,std::unique_ptr<content::WebContents>,
      const GURL&,WindowOpenDisposition,const blink::mojom::WindowFeatures&,bool,bool*) override;
  void OnTouchEvent(ui::TouchEvent*) override;
  void OnMouseEvent(ui::MouseEvent*) override;
  void OnGestureEvent(ui::GestureEvent*) override;
  void OnRenderFrameMetadataChangedBeforeActivation(const cc::RenderFrameMetadata&) override {}
  void OnRenderFrameMetadataChangedAfterActivation(base::TimeTicks) override;
  void OnRenderFrameSubmission() override {}
  void OnLocalSurfaceIdChanged(const cc::RenderFrameMetadata&) override {}
  void OnKeyEvent(ui::KeyEvent*) override;
 private:
  bool ApplyOrientation(const pen_orientation_state&);
  void ToggleOrientationLock();
  void RotateOrientation(int quarter_turn);
  std::unique_ptr<OrientationClient> orientation_;
  std::optional<pen_orientation_geometry> orientation_geometry_;
  bool orientation_calibration_prompted_=false;
  bool geometry_layout_pending_=false;
  void ScheduleGeometryLayout();
  void RelayoutOpenPanel();
  friend class WebDialogView;
  friend class CapturePrompt;
  friend class FileChooserView;
  friend class ExtensionTabChangeCompletion;
  ExtensionTabResult ExtensionTabsSnapshot(const ExtensionTabCaller&,
      std::optional<int> result_tab_id = std::nullopt);
  bool CanApplyExtensionTabCommand(const ExtensionTabCommand&) const;
  void FinishExtensionTabChange(ExtensionTabCommand, ExtensionTabCallback, int64_t);
  void RemoveExtensionTabs(ExtensionTabCommand, ExtensionTabCallback);
  void CreateContents(std::unique_ptr<content::WebContents> replacement = nullptr);
  void RestoreContentInputFocus();
  void TraceGestureRoute(const ui::GestureEvent&);
  bool CanStageDeferredPopup(content::RenderFrameHost*, const GURL&) const;
  void CancelDeferredPopup();
  void PresentDeferredPopup(uint64_t sequence, int entry_id, bool record_visit);
  class DeferredPopupObserver final : public content::WebContentsObserver,
                                      public content::WebContentsDelegate {
   public:
    DeferredPopupObserver(content::WebContents*, base::WeakPtr<Window>, uint64_t);
    ~DeferredPopupObserver() override;
    void DidFinishNavigation(content::NavigationHandle*) override;
    void CloseContents(content::WebContents*) override;
   private:
    base::WeakPtr<Window> window_;
    uint64_t sequence_;
  };
  void OpenUpdatePanel();
  void CheckForUpdate();
  void PromptUpdateDownload();
  bool UpdateConsentMatches() const;
  void ResolveUpdateConsent(uint64_t serial, bool accept);
  void CancelUpdate();
  void ToggleUpdateTestChannel();
  void LaterUpdate();
  void BeginUpdateInstall(base::FilePath, update::ArchiveResult);
  void PrepareUpdateInstall(base::FilePath, update::ArchiveResult);
  void StopUpdates();
  void NotifyUpdateBrowserReady();
  void OpenAnnouncements();
  void OnAnnouncementsChanged();
  void MaybeShowAnnouncements();
  bool CanShowAnnouncements() const;
  std::vector<InternalPageRow> BuildAnnouncementRows();
  void OnUpdateChanged();
  void RefreshUpdateNotice();
  void LogUpdateUi();
  std::u16string CurrentApplicationVersion() const;
  std::vector<InternalPageRow> BuildUpdateRows();
  std::vector<InternalPageRow> BuildDiagnosticsRows();
  void ConfigureDiagnostics();
  void ApplyNetworkPolicy();
  void SyncLauncherNetwork();
  enum class LogAction { kInspect, kEnable, kDisable, kClear };
  void ChangeRunLog(LogAction);
  bool portal_options_open_=false;
  std::optional<bool> launcher_network_;
  bool log_busy_=false;
  bool log_enabled_=true;
  bool log_loaded_=false;
  uint64_t log_bytes_=0;
  void OpenDiagnosticsPanel();
  void ToggleDiagnosticsConsent();
  void RetryDiagnostics();
  void CancelManualDiagnostics();
  std::unique_ptr<views::View> BuildDiagnosticsConfirmation();
  bool OpenExtensionURL(const GURL&);
  void RefreshExtensions();
  void ConfigureDownloads();
  std::vector<InternalPageRow> BuildDownloadRows();
  bool downloads_stopped_=false;
  void OpenExtensionStore(bool reload=false);
  bool OpenStoreAddress(const GURL&);
  void OpenStoreDetail(std::string source,std::string id);
  std::vector<InternalPageRow> BuildStoreRows();
  void EditStoreSource(std::string old_root={});
  void ConfirmStoreSource(std::string);
  void SaveStoreSources(std::vector<catalog::Source>);
  void DownloadStorePackage();
  std::unique_ptr<catalog::Catalog> catalog_;
  std::vector<catalog::Source> catalog_sources_;
  std::string catalog_query_,catalog_edit_root_;
  size_t catalog_page_=0,downloads_page_=0;
  bool catalog_sources_saving_=false;
  void OpenExtensionDetails(std::string);
  void RunExtensionOperation(extensions::Operation);
  void BeginLocalExtensionInstall(std::string update_id = {});
  void BrowseLocalExtensionDirectory(std::string path);
  void PrepareLocalExtensionInstall(std::string path,std::optional<extensions::StorePackageIdentity> store={});
  void CommitLocalExtensionInstall();
  void CancelLocalExtensionInstall();
  bool CanInvokeExtensionAction(const ::extensions::ExtensionId&) const;
  bool IsValidTabId(int) const override;
  std::optional<int> GetActiveTabId(std::optional<int>) const override;
  bool IsActionOnToolbar(const ::extensions::ExtensionId&) const override;
  void OnActionChanged(const ::extensions::ExtensionId&, int) override;
  void OpenPopup(const ::extensions::ExtensionId&, int, const GURL&,
      PenExtensionActionDelegate::PopupCallback) override;
  void UpdateCaptureIndicator(unsigned, bool);
  void OpenPermissions();
  void UpdatePermissionStatus();
  static std::u16string OutputName(const BluetoothOutput&, std::u16string fallback);
  void AudioRoutesChanged(bool refresh_panel);
  void RefreshPageToolsAudio();
  void ShowPageToolsAudio();
  void ClosePageToolsAudio();
  void LayoutPageToolsAudioDevices();
  const char* PermissionState(content::RenderFrameHost*, unsigned, const char*) const;
  bool CaptureWebPoint(gfx::Point) const;
  void RestoreTab(bool load = true);
  void CaptureTab();
  void Persist(const char* reason);
  void SchedulePersist();
  void QueueVisit(bool create);
  void UpdateToolbar();
  void LoadAddress(std::u16string);
  static GURL InternalRoute(Panel, std::string_view choice = {}, std::string_view extension = {});
  bool OpenInternalAddress(const GURL&);
  content::WebContents* DisplayedContents() const;
  bool DisplaysScrollablePage() const;
  void OnInternalPageChanged();
  bool InternalPageVisible() const;
  bool CanNavigateChrome(bool forward) const;
  void NavigateChrome(bool forward);
  void SaveInternalEntry(Panel,bool returning);
  std::vector<InternalPageRow> BuildLicenseRows();
  void SetLicensePage(std::string query, size_t page);
  scoped_refptr<base::SequencedTaskRunner> license_io_;
  std::shared_ptr<licenses::Reader> license_reader_;
  void ClearInternalPage();
  void InstallRecoveryView();
  void ToggleTabs();
  void RebuildTabs(bool position_current = false);
  void UpdateVisibleTabRows();
  void SelectTab(int64_t id);
  void CloseTab(int64_t id);
  void NewTab();
  void RequestTabChange(TabChange);
  void PostTabChange(TabChange);
  void ApplyTabChange(TabChange);
  content::WebContents* OpenURLWithSiteMode(content::WebContents*,
      const content::OpenURLParams&,
      base::OnceCallback<void(content::NavigationHandle&)>, SiteMode);
  void ShowPanel(Panel, bool returning = false);
  void ClosePanel();
  void DismissPanel();
  bool CanOpenPageTools() const;
  void SetPageToolsHandleVisible(bool visible);
  void SetPageCanvasRatio(int ratio);
  void SetPageCanvasFit(bool fit);
  void ResetPageTools();
  void SyncPageScrollTail();
  void SetPageHeadRevealed(bool revealed,bool animate);
  void SelectionHandleChanged();
  int CommittedPageTop() const;
  bool PageCanvasAtTop() const;
  SiteMode EffectiveSiteMode() const;
  void TogglePageSiteMode();
  void BackPanel();
  void RebuildPanel(int scroll_offset = -1);
  void SelectMenu(MenuAction);
  void ShowChoice(std::string key, bool global);
  void ChangePreference(std::string key, std::string value, bool global);
  void TestProxy();
  void CheckPortal();
  void PortalChanged();
  void OpenPortalLogin();
  void SavePreference(std::string key, std::string value, bool global);
  void RememberKeyboardChinese(int layout);
  bool KeyboardLandscapeInPortrait() const;
  void ApplyPreferences(bool reload);
  void ApplyPreferenceEffects(const PreferenceEffects&);
  bool AcceptPanelReply(uint64_t epoch) const;
  bool ApplyPageZoom();
  void RequestPageZoom(int percent);
  void FlushPageZoom();
  void RefreshToolbarInputWidgets();
  void AnimateCapsule(bool expanded);
  void ExpandCapsuleManually();
  void TickCapsule();
  void QueueCapsuleSettle(base::TimeTicks);
  void RefreshCapsule();
  CapsuleGeometry CurrentCapsuleGeometry() const;
  void CancelToolbarVisibility();
  void ResetToolbarTouchTracking();
  bool CanDragCapsule() const;
  void FinishShutdown(int code,bool completed);
  bool ToolbarGestureEnabled() const;
  bool CanSwipeBack() const;
  void PublishGesturePolicy();
  void ApplyTheme();
  void RefreshPages(bool reset_scroll = false);
  void OnInternalRowsVisible(int first, int last);
  void RefreshProfiles();
  void BeginEdit(std::string kind, std::string value, bool activate_custom_search = false);
  void ConfirmEdit(std::string kind, std::u16string value);
  void ConfirmAction(std::string action, int64_t target = 0);
  // What a pending confirmation acts on (page title, profile or extension
  // name), empty when it is not a single named item.
  std::u16string ConfirmationSubject() const;
  void PerformConfirmedAction();
  void SwitchProfile(int64_t id, bool guest);
  void Rotate(std::string mode);
  bool BeginRestart(int code);
  void CancelRestart();
  void Exit(int code);
  void RemoveBrowsingData(uint64_t mask);
  void FinishBrowsingDataRemoval(bool failed, bool shader_pending);
  void SetToolbarVisible(bool visible);
  void SyncToolbarPresentation();
  void ToggleToolbarManually();
  void UpdateCapsuleAddress();
  bool CanToggleToolbar() const;
  std::string Workdir() const;
  std::string Renderer() const;
  uint32_t RendererEvidenceFlags() const;
  void RequestRendererPresentation();
  void PublishRendererEvidence();
  void RendererEvidenceWritten(uint64_t sequence, bool ready, bool evidence_ok, bool ready_ok);
  std::u16string ValueText(const std::string& key, bool global) const;
  std::u16string Text(const char* id) const;
  std::string Home() const;
  BrowserSnapshot state_;
  std::shared_ptr<BrowserStore> store_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  raw_ptr<content::BrowserContext> context_;
  size_t active_tab_ = 0;
  TabSiteModes tab_site_modes_;
  uint64_t close_epoch_ = 0;
  uint64_t navigation_epoch_ = 0;
  size_t pending_popups_ = 0;
  std::optional<content::GlobalRenderFrameHostId> deferred_popup_ticket_;
  std::optional<content::GlobalRenderFrameHostId> deferred_popup_creation_;
  std::unique_ptr<content::WebContents> deferred_popup_;
  std::unique_ptr<DeferredPopupObserver> deferred_popup_observer_;
  // At most one hidden opener, and only while its promoted popup is active.
  std::unique_ptr<content::WebContents> live_popup_opener_;
  base::OneShotTimer deferred_popup_timeout_;
  uint64_t deferred_popup_sequence_ = 0;
  std::shared_ptr<NavigationVisit> visit_;
  std::optional<std::pair<bool, bool>> navigation_buttons_;
  bool session_save_in_flight_ = false;
  bool session_save_pending_ = false;
  bool tabs_refresh_pending_ = false;
  bool tabs_open_ = false;
  Panel panel_ = Panel::kNone;
  std::vector<Panel> panel_stack_;
  std::map<Panel,int> panel_offsets_;
  std::string choice_key_;
  bool choice_global_ = false;
  std::string edit_kind_;
  std::string edit_value_;
  bool activate_custom_search_ = false;
  std::string confirmation_;
  int64_t confirmation_target_ = 0;
  int page_offset_ = 0;
  bool pages_has_next_ = false;
  uint64_t page_load_sequence_ = 0;
  // Rows kept loaded around the visible part of history/bookmarks.
  int page_limit_ = 40;
  bool page_loading_ = false;
  uint64_t panel_epoch_ = 0;
  std::vector<StoredPage> pages_;
  std::vector<extensions::ExtensionInfo> extension_entries_;
  std::string selected_extension_;
  uint64_t extension_request_id_ = 0;
  bool extension_operation_pending_ = false;
  enum class LocalInstallStage { Selecting, Reading, Preparing, Confirming, Committing };
  LocalInstallStage extension_install_stage_=LocalInstallStage::Selecting;
  uint64_t extension_install_epoch_=0,extension_install_request_=0;
  std::string extension_install_token_,extension_update_target_,extension_directory_=extensions::kInstallPickerRoot;
  std::vector<std::pair<std::string,bool>> extension_local_entries_;
  bool extension_directory_installable_=false;
  std::optional<extensions::ExtensionInfo> extension_install_info_;
  extensions::Permissions extension_install_permissions_;
  std::u16string status_;
  bool removing_data_ = false;
  bool marking_shader_clear_ = false;
  bool remove_shader_cache_ = false;
  uint64_t removal_panel_epoch_ = 0;
  uint64_t removal_navigation_epoch_ = 0;
  bool fullscreen_ = false;
  bool recovery_needed_ = false;
  bool exiting_ = false;
  int pending_restart_ = 0;
  PreferenceEffects deferred_preference_effects_;
  bool proxy_saving_ = false;
  std::unique_ptr<ProxyTest> proxy_test_;
  std::unique_ptr<Portal> portal_;
  std::unique_ptr<PortalLogin> portal_login_;
  uint64_t portal_prompt_epoch_=0;
  // Choosing manual mode without a valid server edits the server first; the
  // server and mode are then saved together.
  bool proxy_enable_manual_ = false;
  TabDeparture tab_departure_;
  std::map<int64_t, base::Time> extension_tab_last_accessed_;
  std::optional<ExtensionTabSnapshot> extension_tab_event_snapshot_;
  bool extension_tab_events_ready_ = false;
  uint64_t tab_document_epoch_ = 0;
  bool shutdown_finished_ = false;
  std::set<int> contacts_;
  base::TimeTicks capsule_scroll_begin_, capsule_scroll_sent_, capsule_scroll_ack_, capsule_release_;
  raw_ptr<content::WebContents> toolbar_observed_page_ = nullptr;
  raw_ptr<const content::RenderWidgetHost> capsule_scroll_widget_ = nullptr;
  base::OneShotTimer toolbar_timer_;
  int display_refresh_millihz_=0;
  std::optional<char> gesture_policy_;
  std::optional<gfx::Rect> keyboard_input_region_;
  bool keyboard_input_region_written_=false;
  uint64_t toolbar_visibility_epoch_ = 0;
  CapsuleState capsule_;
  CapsuleHorizontalSwipe capsule_direct_swipe_;
  bool capsule_direct_block_=false;
  PageHeadPull page_head_pull_;
  bool page_head_revealed_=false, page_head_at_down_=false;
  base::TimeTicks page_document_started_;
  ToolbarPresentation toolbar_presentation_;
  bool portrait_navigation_ = false;
  int navigation_height_ = 40;
  bool capsule_forward_ = false;
  bool page_at_top_ = true;
  bool capsule_web_gesture_ = false;
  bool capsule_top_swipe_allowed_ = false;
  bool capsule_controls_held_ = false;
  double capsule_animation_from_ = 1, capsule_animation_to_ = 1;
  base::TimeTicks capsule_animation_started_;
  base::RepeatingTimer capsule_animation_;
  base::RepeatingTimer performance_timer_;
  bool performance_read_pending_=false, performance_seen_foreground_=false;
  bool performance_hidden_=false, performance_frozen_=false;
  bool performance_npu_supported_=false;
  bool performance_saving_=false;
  std::string performance_npu_phase_="waiting";
  base::TimeTicks performance_hidden_since_;
  base::OneShotTimer panel_close_timer_;
  bool panel_closing_ = false;
  raw_ptr<content::RenderWidgetHost> capsule_metadata_widget_ = nullptr;
  base::ScopedObservation<content::RenderFrameMetadataProvider,
      content::RenderFrameMetadataProvider::Observer> capsule_metadata_{this};
  base::ScopedMultiSourceObservation<content::RenderWidgetHost,
      content::RenderWidgetHostObserver> toolbar_widget_lifetime_{this};
  base::ScopedMultiSourceObservation<content::RenderWidgetHost,
      content::RenderWidgetHost::InputEventObserver> toolbar_input_{this};
  bool dark_ = false;
  unsigned inertia_trace_count_ = 0;
  unsigned inertia_route_count_ = 0;
  bool inertia_route_pending_ = false;
  bool inertia_ack_pending_ = false;
  bool restoration_valid_ = true;
  base::OneShotTimer save_timer_;
  base::OneShotTimer shutdown_timer_;
  std::unique_ptr<content::WebContents> contents_;
  std::unique_ptr<content::WebContents> internal_contents_;
  InternalHistory internal_history_;
  GURL internal_route_;
  // Shown in the navigation capsule instead of the pb:// route.
  std::u16string internal_title_;
  std::unique_ptr<content::PenMemoryActivityObserver> memory_activity_;
  std::unique_ptr<NativeKeyboard> keyboard_;
  std::unique_ptr<AudioRoutes> audio_routes_;
  raw_ptr<views::View> page_audio_popup_ = nullptr;
  raw_ptr<views::ScrollView> page_audio_devices_ = nullptr;
  raw_ptr<views::MdTextButton> page_audio_output_ = nullptr;
  raw_ptr<views::ImageButton> page_audio_mute_ = nullptr;
  std::unique_ptr<ExtensionSurface> extension_surface_;
  std::unique_ptr<ExtensionPermissionPrompt> extension_permission_prompt_;
  std::unique_ptr<UpdateController> update_controller_;
  std::unique_ptr<Announcements> announcements_;
  bool announcement_show_posted_ = false;
  struct UpdateConsent {
    uint64_t panel_epoch, generation;
    std::string target;
    bool test_channel, install;
  };
  std::optional<UpdateConsent> update_consent_;
  uint64_t update_consent_serial_ = 0;
  bool updates_stopped_ = false;
  bool update_ready_notified_ = false;
  bool update_notice_dismissed_ = false;
  std::optional<UpdateStage> update_panel_stage_;
  bool update_panel_install_available_=false;
  std::string update_panel_install_reason_;
  base::TimeTicks update_panel_refresh_;
  raw_ptr<views::View> update_notice_dot_ = nullptr;
  std::string update_ui_geometry_;
  base::CallbackListSubscription update_scroll_subscription_;
  base::CallbackListSubscription selection_handle_subscription_;
  uint64_t keyboard_preference_write_ = 0;
  std::unique_ptr<CaptureSessions> capture_sessions_;
  std::unique_ptr<views::WidgetDelegate> delegate_;
  std::unique_ptr<views::Widget> widget_;
  raw_ptr<views::WebView> web_view_ = nullptr;
  raw_ptr<PageCanvasView> page_canvas_ = nullptr;
  int page_ratio_ = 0;
  std::optional<std::pair<int,int>> sent_scroll_tail_;
  bool page_canvas_fit_ = false;
  int temporary_page_zoom_ = 0;
  PageZoomUpdate page_zoom_update_;
  uint64_t page_zoom_epoch_ = 0;
  base::OneShotTimer page_zoom_timer_;
  raw_ptr<views::View> recovery_host_ = nullptr;
  raw_ptr<CapsuleAddressField> address_ = nullptr;
  raw_ptr<views::View> root_ = nullptr;
  raw_ptr<views::WebView> internal_view_ = nullptr;
  raw_ptr<WebDialogView> dialogs_ = nullptr;
  raw_ptr<CapturePrompt> capture_prompt_ = nullptr;
  raw_ptr<FileChooserView> file_chooser_ = nullptr;
  raw_ptr<views::MdTextButton> capture_indicator_ = nullptr;
  raw_ptr<PermissionStatusButton> permission_button_ = nullptr;
  raw_ptr<views::ImageButton> back_ = nullptr;
  raw_ptr<views::ImageButton> forward_ = nullptr;
  raw_ptr<ToolButton> tabs_button_ = nullptr;
  raw_ptr<ToolButton> action_ = nullptr;
  raw_ptr<ToolButton> more_ = nullptr;
  raw_ptr<views::View> toolbar_ = nullptr;
  raw_ptr<views::View> panel_header_ = nullptr;
  raw_ptr<ToolButton> tabs_new_button_ = nullptr;
  raw_ptr<views::Textfield> editor_ = nullptr;
  raw_ptr<views::ProgressBar> progress_ = nullptr;
  raw_ptr<views::Button> dismiss_ = nullptr;
  raw_ptr<views::ScrollView> tabs_scroll_ = nullptr;
  views::ViewTracker tab_list_;
  base::RepeatingClosure quit_;
  bool closing_ = false;
  RendererPresentation renderer_presentation_;
  uint64_t renderer_sequence_ = 0;
  uint32_t renderer_last_flags_ = UINT32_MAX;
  uint32_t renderer_last_epoch_ = 0;
  bool renderer_ready_published_ = false;
  unsigned renderer_publish_retries_ = 0;
  base::OneShotTimer renderer_publish_retry_;
  base::WeakPtrFactory<Window> weak_factory_{this};
};
}  // namespace pen
#endif

// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSIONS_CLIENTS_H_
#define PEN_BROWSER_PEN_EXTENSIONS_CLIENTS_H_

#include <cstdint>
#include <string>

#include "content/public/common/content_client.h"
#include "content/public/renderer/content_renderer_client.h"

namespace pen {

// Integration against Chromium d3091a1912a6669eb7bf4afac17352c9c314b04d:
//
// MainDelegate::BasicStartupComplete (all processes, before parsing extensions):
//   InitializePenExtensionsClient();
// ResourceClient::AddAdditionalSchemes:
//   AddPenExtensionSchemes(schemes);
// RendererClient can derive from PenExtensionsRendererHooks instead of
// ContentRendererClient, or contain one and forward every override below.
// If deriving, an overridden RenderThreadStarted must call this base method
// before installing other renderer services. Do not also create extension frame
// observers or forward V8 context callbacks: ExtensionFrameHelper owns those.
// The hooks must be constructed before RenderThreadStarted and worker startup.
// There is no extension Dispatcher counterpart for ContentRendererClient's
// WillInitializeServiceWorkerContextOnWorkerThread (Chrome only profiles there).
//
// Direct GN deps for these two files:
//   //base, //chrome/common/extensions, //components/version_info,
//   //content/public/common, //content/public/renderer, //extensions/common,
//   //extensions/common:common_constants, //extensions/common:core_api_provider,
//   //extensions/renderer, //services/service_manager/public/cpp,
//   //third_party/blink/public:blink, //url.
// Compile pen_extensions_extra_api.cc as well; its header lists the additional
// public generated Chrome schema/feature targets.
// Require enable_extensions_core=true. No Shell or test_support targets.
// Repack extensions_resources.pak, extensions_renderer_resources.pak,
// extensions_renderer_generated_resources.pak and mojo_bindings_resources.pak
// into the ResourceBundle, plus extensions/browser resources and localized
// extensions_strings and Chrome generated_resources used by permission warnings.
// Linking the resource-generating targets alone does not load their contents.
// Resource targets: //extensions:extensions_resources, //extensions/strings,
// //chrome/app:generated_resources, //mojo/public/js:resources.
// Selected renderer hooks additionally require //chrome/renderer/resources:resources
// and its renderer_resources_resources.pak in the ResourceBundle. No full Chrome
// renderer library/provider is linked. tabs.connect/sendMessage/sendRequest use
// core NativeRendererMessagingService; action.setIcon uses the upstream module.
//
// Common registration uses the filtered core provider (no test namespace) and
// the selected tabs/windows/action/permissions definition provider. The renderer
// uses core natives plus selected tabs messaging/action custom hooks. Extra
// browser handlers/events, managed-storage policy, sync transport, guest views
// and installer UI need separate integration. See pen_extensions_extra_api.h.
// userScripts uses the upstream per-extension allowed-state check, not an
// unconditional grant. Web Store URL command-line overrides are not enabled.
// BrowserContext services, ExtensionSystem, permissions, renderer startup IPC,
// URL loaders and browser/frame/worker Mojo hosts must be supplied by the browser
// adapter; these hooks are not a standalone extension loader.

// Idempotent process-lifetime installation. Must run before any other extension
// client or manifest-handler registration; a conflicting client is fatal.
void InitializePenExtensionsClient();

// Call only from ContentClient::AddAdditionalSchemes, before schemes are locked.
void AddPenExtensionSchemes(content::ContentClient::Schemes* schemes);

class PenExtensionsRendererHooks : public content::ContentRendererClient {
 public:
  // The browser must propagate the actual BrowserContext off-the-record state;
  // never infer it from the extension-process switch. BrowserClient may convey
  // it with --pen-extension-guest-process: pass HasSwitch() as this argument,
  // setting/removing the switch from the target BrowserContext's state, not
  // blindly inheriting it from the browser command line. The value is immutable
  // for this renderer process; conflicting later initialization is fatal.
  // Reserve all isolated world IDs >= 1 for extensions (world 0 remains the
  // page's main world).
  explicit PenExtensionsRendererHooks(bool is_incognito_process = false);
  PenExtensionsRendererHooks(const PenExtensionsRendererHooks&) = delete;
  PenExtensionsRendererHooks& operator=(const PenExtensionsRendererHooks&) =
      delete;
  ~PenExtensionsRendererHooks() override;

  void RenderThreadStarted() override;
  // Also runs document_start scripts for the initial empty document; it may
  // destroy render_frame just like the RunScriptsAtDocument* calls below.
  void RenderFrameCreated(content::RenderFrame* render_frame) override;
  void WebViewCreated(blink::WebView* web_view,
                      bool was_created_by_renderer,
                      const url::Origin* outermost_origin) override;
  bool AllowPopup() override;
  blink::ProtocolHandlerSecurityLevel GetProtocolHandlerSecurityLevel(
      const url::Origin& origin) override;
  v8::Local<v8::Object> GetScriptableObject(
      const blink::WebElement& plugin_element,
      v8::Isolate* isolate) override;
  bool OverrideCreatePlugin(content::RenderFrame* render_frame,
                            const blink::WebPluginParams& params,
                            blink::WebPlugin** plugin) override;
  blink::WebFrame* FindFrame(blink::WebLocalFrame* relative_to_frame,
                             const std::string& name) override;
  void WillSendRequest(blink::WebLocalFrame* frame,
                       ui::PageTransition transition_type,
                       const blink::WebURL& upstream_url,
                       const blink::WebURL& target_url,
                       const net::SiteForCookies& site_for_cookies,
                       const url::Origin* initiator_origin,
                       GURL* new_url) override;

  // These calls can execute extension code and destroy render_frame. The
  // caller must not access the frame afterwards without a liveness check.
  void RunScriptsAtDocumentStart(content::RenderFrame* render_frame) override;
  void RunScriptsAtDocumentEnd(content::RenderFrame* render_frame) override;
  void RunScriptsAtDocumentIdle(content::RenderFrame* render_frame) override;

  bool AllowScriptExtensionForServiceWorker(
      const url::Origin& script_origin) override;
  bool ShouldNotifyServiceWorkerOnWebSocketActivity(
      v8::Local<v8::Context> context) override;
  void DidInitializeServiceWorkerContextOnWorkerThread(
      blink::WebServiceWorkerContextProxy* context_proxy,
      const GURL& service_worker_scope,
      const GURL& script_url) override;
  void WillEvaluateServiceWorkerOnWorkerThread(
      blink::WebServiceWorkerContextProxy* context_proxy,
      v8::Local<v8::Context> v8_context,
      int64_t service_worker_version_id,
      const GURL& service_worker_scope,
      const GURL& script_url,
      const blink::ServiceWorkerToken& service_worker_token) override;
  void DidStartServiceWorkerContextOnWorkerThread(
      int64_t service_worker_version_id,
      const GURL& service_worker_scope,
      const GURL& script_url,
      const blink::ServiceWorkerToken& service_worker_token) override;
  void WillDestroyServiceWorkerContextOnWorkerThread(
      v8::Local<v8::Context> context,
      int64_t service_worker_version_id,
      const GURL& service_worker_scope,
      const GURL& script_url,
      const blink::ServiceWorkerToken& service_worker_token) override;
};

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSIONS_CLIENTS_H_

// Copyright 2017 The Chromium Authors
// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "pen_browser/pen_extensions_clients.h"

#include "pen_browser/pen_extensions_extra_api.h"

#include <algorithm>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "base/check.h"
#include "base/check_op.h"
#include "base/no_destructor.h"
#include "base/memory/raw_ptr.h"
#include "chrome/common/extensions/permissions/chrome_permission_message_provider.h"
#include "chrome/grit/renderer_resources_resources.h"
#include "components/version_info/channel.h"
#include "content/public/common/url_constants.h"
#include "content/public/renderer/render_frame_observer.h"
#include "extensions/common/constants.h"
#include "extensions/common/api/messaging/messaging_util.h"
#include "extensions/common/extension_urls.h"
#include "extensions/common/extensions_client.h"
#include "extensions/common/features/feature_channel.h"
#include "extensions/common/manifest_constants.h"
#include "extensions/common/url_pattern_set.h"
#include "extensions/common/user_scripts_availability.h"
#include "extensions/renderer/api/core_extensions_renderer_api_provider.h"
#include "extensions/renderer/api/messaging/message_target.h"
#include "extensions/renderer/api/messaging/messaging_util.h"
#include "extensions/renderer/api/messaging/native_renderer_messaging_service.h"
#include "extensions/renderer/bindings/api_binding_hooks_delegate.h"
#include "extensions/renderer/bindings/api_bindings_system.h"
#include "extensions/renderer/bindings/api_signature.h"
#include "extensions/renderer/dispatcher.h"
#include "extensions/renderer/extensions_renderer_client.h"
#include "extensions/renderer/get_script_context.h"
#include "extensions/renderer/native_extension_bindings_system.h"
#include "extensions/renderer/resource_bundle_source_map.h"
#include "services/service_manager/public/cpp/binder_registry.h"
#include "url/gurl.h"
#include "url/origin.h"

namespace pen {
namespace {

class PenExtensionsClient final : public ::extensions::ExtensionsClient {
 public:
  PenExtensionsClient() {
    // Set() invokes DoInitialize(): this provider registers core permissions
    // and all common manifest handlers, then finalizes registration exactly once.
    AddAPIProvider(CreatePenExtensionsCoreAPIProvider());
    AddAPIProvider(CreatePenExtensionsExtraAPIProvider());
    SetFeatureDelegatedAvailabilityCheckMap(
        ::extensions::user_scripts_availability::CreateAvailabilityCheckMap());
  }
  ~PenExtensionsClient() override = default;

  void Initialize() override {
    ::extensions::SetCurrentChannel(version_info::Channel::STABLE);
    InitializeWebStoreUrls(nullptr);
  }

  void InitializeWebStoreUrls(base::CommandLine* command_line) override {
    // Retain upstream store-origin restrictions without providing an installer
    // or trusting command-line overrides as a grant of privileged web APIs.
    webstore_base_url_ = GURL(::extension_urls::kChromeWebstoreBaseURL);
    new_webstore_base_url_ = GURL(::extension_urls::kNewChromeWebstoreBaseURL);
    webstore_update_url_ = ::extension_urls::GetDefaultWebstoreUpdateUrl();
  }

  const ::extensions::PermissionMessageProvider& GetPermissionMessageProvider()
      const override {
    return permission_message_provider_;
  }

  const std::string GetProductName() override { return "Pen Browser"; }

  void FilterHostPermissions(
      const ::extensions::URLPatternSet& hosts,
      ::extensions::URLPatternSet* new_hosts,
      ::extensions::PermissionIDSet* permissions) const override {
    for (const auto& pattern : hosts) {
      // Pen exposes no chrome:// host permissions, including favicon.
      if (pattern.scheme() != content::kChromeUIScheme) {
        new_hosts->AddPattern(pattern);
      }
    }
  }

  void SetScriptingAllowlist(const ScriptingAllowlist& allowlist) override {
    scripting_allowlist_ = allowlist;
  }

  const ScriptingAllowlist& GetScriptingAllowlist() const override {
    return scripting_allowlist_;
  }

  ::extensions::URLPatternSet GetPermittedChromeSchemeHosts(
      const ::extensions::Extension* extension,
      const ::extensions::APIPermissionSet& api_permissions) const override {
    return ::extensions::URLPatternSet();
  }

  bool IsScriptableURL(const GURL& url, std::string* error) const override {
    if (::extension_urls::IsWebstoreDomain(url)) {
      if (error) {
        *error = ::extensions::manifest_errors::kCannotScriptGallery;
      }
      return false;
    }
    if (url.SchemeIs(content::kChromeUIScheme)) {
      if (error) {
        *error = ::extensions::manifest_errors::kCannotAccessChromeUrl;
      }
      return false;
    }
    // PermissionsData additionally enforces valid schemes, other-extension
    // isolation, withheld host permissions and per-profile restrictions.
    return true;
  }

  const GURL& GetWebstoreBaseURL() const override { return webstore_base_url_; }
  const GURL& GetNewWebstoreBaseURL() const override {
    return new_webstore_base_url_;
  }
  const GURL& GetWebstoreUpdateURL() const override {
    return webstore_update_url_;
  }

  bool IsBlocklistUpdateURL(const GURL& url) const override {
    // No remote blocklist-update service is integrated in the Pen embedder.
    return false;
  }

 private:
  ::extensions::ChromePermissionMessageProvider permission_message_provider_;
  ScriptingAllowlist scripting_allowlist_;
  GURL webstore_base_url_;
  GURL new_webstore_base_url_;
  GURL webstore_update_url_;
};

// Uses Chromium's actual messaging service and serialization. Adapted from
// chrome/renderer/extensions/api/tabs_hooks_delegate.cc (2017); no whole Chrome
// renderer provider or Chrome-specific native handlers are registered.
class PenTabsHooksDelegate final
    : public ::extensions::APIBindingHooksDelegate {
 public:
  explicit PenTabsHooksDelegate(
      ::extensions::NativeRendererMessagingService* messaging_service)
      : messaging_service_(messaging_service) {}

  ::extensions::APIBindingHooks::RequestResult HandleRequest(
      const std::string& method,
      const ::extensions::APISignature* signature,
      v8::Local<v8::Context> context,
      v8::LocalVector<v8::Value>* arguments,
      const ::extensions::APITypeReferenceMap& refs) override;

 private:
  const raw_ptr<::extensions::NativeRendererMessagingService,
                DanglingUntriaged> messaging_service_;
};

::extensions::APIBindingHooks::RequestResult
PenTabsHooksDelegate::HandleRequest(
    const std::string& method,
    const ::extensions::APISignature* signature,
    v8::Local<v8::Context> context,
    v8::LocalVector<v8::Value>* arguments,
    const ::extensions::APITypeReferenceMap& refs) {
    using Result = ::extensions::APIBindingHooks::RequestResult;
    const bool connect = method == "tabs.connect";
    const bool legacy = method == "tabs.sendRequest";
    if (!connect && !legacy && method != "tabs.sendMessage") {
      return Result(Result::NOT_HANDLED);
    }
    auto parsed = signature->ParseArgumentsToV8(context, *arguments, refs);
    if (!parsed.succeeded()) {
      Result result(Result::INVALID_INVOCATION);
      result.error = std::move(*parsed.error);
      return result;
    }
    auto* script_context =
        ::extensions::GetScriptContextFromV8ContextChecked(context);
    const auto& values = *parsed.arguments;
    const int tab_id = ::extensions::messaging_util::ExtractIntegerId(values[0]);
    ::extensions::messaging_util::MessageOptions options;
    if (connect && !values[1]->IsNull()) {
      options = ::extensions::messaging_util::ParseMessageOptions(
          context, values[1].As<v8::Object>(),
          ::extensions::messaging_util::PARSE_FRAME_ID |
              ::extensions::messaging_util::PARSE_CHANNEL_NAME);
    } else if (!connect && !legacy && !values[2]->IsNull()) {
      options = ::extensions::messaging_util::ParseMessageOptions(
          context, values[2].As<v8::Object>(),
          ::extensions::messaging_util::PARSE_FRAME_ID);
    }
    auto target = legacy
        ? ::extensions::MessageTarget::ForTab(
              tab_id, ::extensions::messaging_util::kNoFrameId)
        : ::extensions::MessageTarget::ForTab(
              tab_id, options.frame_id, options.document_id);
    const auto channel = connect ? ::extensions::mojom::ChannelType::kConnect
        : legacy ? ::extensions::mojom::ChannelType::kSendRequest
                 : ::extensions::mojom::ChannelType::kSendMessage;
    const auto format = ::extensions::messaging_util::GetSerializationFormat(
        script_context->extension(), channel);
    Result result(Result::HANDLED);
    if (connect) {
      auto* port = messaging_service_->Connect(script_context, target,
                                                options.channel_name, format);
      CHECK(port);
      result.return_value =
          port->GetWrapper(script_context->isolate()).ToLocalChecked();
      return result;
    }
    std::string error;
    auto message = ::extensions::messaging_util::MessageFromV8(
        context, values[1], format, &error);
    if (!message) {
      Result invalid(Result::INVALID_INVOCATION);
      invalid.error = std::move(error);
      return invalid;
    }
    v8::Local<v8::Function> callback;
    const size_t callback_index = legacy ? 2 : 3;
    if (!values[callback_index]->IsNull()) {
      callback = values[callback_index].As<v8::Function>();
    }
    auto promise = messaging_service_->SendOneTimeMessage(
        script_context, target, channel, std::move(*message), parsed.async_type,
        callback);
    if (parsed.async_type ==
        ::extensions::binding::AsyncResponseType::kPromise) {
      result.return_value = promise;
    }
    return result;
}

class PenCoreRendererAPIProvider final
    : public ::extensions::CoreExtensionsRendererAPIProvider {
 public:
  void AddBindingsSystemHooks(
      ::extensions::Dispatcher* dispatcher,
      ::extensions::NativeExtensionBindingsSystem* bindings) const override {
    CoreExtensionsRendererAPIProvider::AddBindingsSystemHooks(dispatcher,
                                                             bindings);
    bindings->api_system()->RegisterHooksDelegate(
        "tabs", std::make_unique<PenTabsHooksDelegate>(
                    bindings->messaging_service()));
  }
  void PopulateSourceMap(
      ::extensions::ResourceBundleSourceMap* sources) const override {
    CoreExtensionsRendererAPIProvider::PopulateSourceMap(sources);
    // The official hook uses core setIcon/ImageData natives for real decoding.
    // This is a packaged upstream module, not evaluation of injected JS.
    sources->RegisterSource(
        "action", IDR_RENDERER_RESOURCES_EXTENSIONS_ACTION_CUSTOM_BINDINGS_JS);
  }
};

class PenExtensionsRendererClient final
    : public ::extensions::ExtensionsRendererClient {
 public:
  explicit PenExtensionsRendererClient(bool is_incognito_process)
      : is_incognito_process_(is_incognito_process) {
    AddAPIProvider(
        std::make_unique<PenCoreRendererAPIProvider>());
    ::extensions::ExtensionsRendererClient::Set(this);
  }
  ~PenExtensionsRendererClient() override = default;

  bool IsIncognitoProcess() const override { return is_incognito_process_; }
  int GetLowestIsolatedWorldId() const override { return 1; }

 private:
  const bool is_incognito_process_;
};

::extensions::ExtensionsRendererClient& RendererClient() {
  return *::extensions::ExtensionsRendererClient::Get();
}

::extensions::Dispatcher& Dispatcher() {
  auto* dispatcher = RendererClient().dispatcher();
  CHECK(dispatcher) << "Extension RenderThreadStarted must precede callbacks";
  return *dispatcher;
}

// The upstream frame observer requires a non-null, frame-lifetime registry.
// This observer owns only interface routing; ExtensionFrameHelper (installed
// by ExtensionsRendererClient) owns document and script-context notifications.
class PenExtensionsFrameInterfaces final : public content::RenderFrameObserver {
 public:
  explicit PenExtensionsFrameInterfaces(content::RenderFrame* render_frame)
      : content::RenderFrameObserver(render_frame) {}
  ~PenExtensionsFrameInterfaces() override = default;

  service_manager::BinderRegistry* registry() { return &registry_; }

 private:
  void OnInterfaceRequestForFrame(
      const std::string& interface_name,
      mojo::ScopedMessagePipeHandle* interface_pipe) override {
    registry_.TryBindInterface(interface_name, interface_pipe);
  }

  void OnDestruct() override { delete this; }

  service_manager::BinderRegistry registry_;
};

void AddExtensionScheme(std::vector<std::string>* schemes) {
  if (!std::ranges::contains(*schemes, ::extensions::kExtensionScheme)) {
    schemes->emplace_back(::extensions::kExtensionScheme);
  }
}

}  // namespace

void InitializePenExtensionsClient() {
  static base::NoDestructor<PenExtensionsClient> client;
  ::extensions::ExtensionsClient::Set(client.get());
  // Upstream Set silently ignores subsequent clients. Do not silently run with
  // an unrelated client's API providers or manifest handlers.
  CHECK_EQ(::extensions::ExtensionsClient::Get(), client.get());
}

void AddPenExtensionSchemes(content::ContentClient::Schemes* schemes) {
  CHECK(schemes);
  AddExtensionScheme(&schemes->standard_schemes);
  AddExtensionScheme(&schemes->extension_schemes);
  AddExtensionScheme(&schemes->secure_schemes);
  AddExtensionScheme(&schemes->cors_enabled_schemes);
  AddExtensionScheme(&schemes->service_worker_schemes);
  AddExtensionScheme(&schemes->savable_schemes);
  // Web-accessible-resource and browser URL-loader checks still apply. This
  // matches Chromium's extension-resource exemption from the embedding page's
  // CSP; it does not exempt extension documents from their own MV3 CSP.
  AddExtensionScheme(&schemes->csp_bypassing_schemes);
}

PenExtensionsRendererHooks::PenExtensionsRendererHooks(
    bool is_incognito_process) {
  InitializePenExtensionsClient();
  // Dispatcher and worker callbacks retain process-global state. Never tear it
  // down with an individual ContentRendererClient or while workers are alive.
  static base::NoDestructor<PenExtensionsRendererClient> client(
      is_incognito_process);
  CHECK_EQ(::extensions::ExtensionsRendererClient::Get(), client.get());
  CHECK_EQ(client->IsIncognitoProcess(), is_incognito_process);
}

PenExtensionsRendererHooks::~PenExtensionsRendererHooks() = default;

void PenExtensionsRendererHooks::RenderThreadStarted() {
  CHECK(!RendererClient().dispatcher());
  // Creates the real dispatcher, its native bindings and resource-request
  // policy, and registers its RenderThreadObserver/Mojo interfaces. Dispatcher
  // also installs Blink's extension fetch/service-worker/security policies.
  RendererClient().RenderThreadStarted();
}

void PenExtensionsRendererHooks::RenderFrameCreated(
    content::RenderFrame* render_frame) {
  Dispatcher();
  auto* interfaces = new PenExtensionsFrameInterfaces(render_frame);
  RendererClient().RenderFrameCreated(render_frame, interfaces->registry());
  // The initial empty document's scripts may have destroyed both objects.
}

void PenExtensionsRendererHooks::WebViewCreated(
    blink::WebView* web_view,
    bool was_created_by_renderer,
    const url::Origin* outermost_origin) {
  RendererClient().WebViewCreated(web_view, outermost_origin);
}

bool PenExtensionsRendererHooks::AllowPopup() {
  return RendererClient().AllowPopup();
}

blink::ProtocolHandlerSecurityLevel
PenExtensionsRendererHooks::GetProtocolHandlerSecurityLevel(
    const url::Origin& origin) {
  // The browser client's protocol-handler policy must agree with this gate.
  return RendererClient().GetProtocolHandlerSecurityLevel();
}

v8::Local<v8::Object> PenExtensionsRendererHooks::GetScriptableObject(
    const blink::WebElement& plugin_element,
    v8::Isolate* isolate) {
  return RendererClient().GetScriptableObject(plugin_element, isolate);
}

bool PenExtensionsRendererHooks::OverrideCreatePlugin(
    content::RenderFrame* render_frame,
    const blink::WebPluginParams& params,
    blink::WebPlugin** plugin) {
  if (!RendererClient().OverrideCreatePlugin(render_frame, params)) {
    return false;
  }
  // Pen has no native plugin implementation. As in Chrome, allow Blink's
  // browser-plugin path only when the extensions client explicitly permits it.
  *plugin = nullptr;
  return true;
}

blink::WebFrame* PenExtensionsRendererHooks::FindFrame(
    blink::WebLocalFrame* relative_to_frame,
    const std::string& name) {
  return ::extensions::ExtensionsRendererClient::FindFrame(relative_to_frame,
                                                           name);
}

void PenExtensionsRendererHooks::WillSendRequest(
    blink::WebLocalFrame* frame,
    ui::PageTransition transition_type,
    const blink::WebURL& upstream_url,
    const blink::WebURL& target_url,
    const net::SiteForCookies& site_for_cookies,
    const url::Origin* initiator_origin,
    GURL* new_url) {
  RendererClient().WillSendRequest(frame, transition_type, upstream_url,
                                   target_url, site_for_cookies,
                                   initiator_origin, new_url);
}

void PenExtensionsRendererHooks::RunScriptsAtDocumentStart(
    content::RenderFrame* render_frame) {
  RendererClient().RunScriptsAtDocumentStart(render_frame);
}

void PenExtensionsRendererHooks::RunScriptsAtDocumentEnd(
    content::RenderFrame* render_frame) {
  RendererClient().RunScriptsAtDocumentEnd(render_frame);
}

void PenExtensionsRendererHooks::RunScriptsAtDocumentIdle(
    content::RenderFrame* render_frame) {
  RendererClient().RunScriptsAtDocumentIdle(render_frame);
}

bool PenExtensionsRendererHooks::AllowScriptExtensionForServiceWorker(
    const url::Origin& script_origin) {
  return script_origin.scheme() == ::extensions::kExtensionScheme;
}

bool PenExtensionsRendererHooks::ShouldNotifyServiceWorkerOnWebSocketActivity(
    v8::Local<v8::Context> context) {
  return ::extensions::Dispatcher::ShouldNotifyServiceWorkerOnWebSocketActivity(
      context);
}

void PenExtensionsRendererHooks::
    DidInitializeServiceWorkerContextOnWorkerThread(
        blink::WebServiceWorkerContextProxy* context_proxy,
        const GURL& service_worker_scope,
        const GURL& script_url) {
  // Forward even before the extension's LoadExtensions IPC: upstream pauses
  // evaluation until its manifest and worker activation token have arrived.
  Dispatcher().DidInitializeServiceWorkerContextOnWorkerThread(
      context_proxy, service_worker_scope, script_url);
}

void PenExtensionsRendererHooks::WillEvaluateServiceWorkerOnWorkerThread(
    blink::WebServiceWorkerContextProxy* context_proxy,
    v8::Local<v8::Context> v8_context,
    int64_t service_worker_version_id,
    const GURL& service_worker_scope,
    const GURL& script_url,
    const blink::ServiceWorkerToken& service_worker_token) {
  Dispatcher().WillEvaluateServiceWorkerOnWorkerThread(
      context_proxy, v8_context, service_worker_version_id, service_worker_scope,
      script_url, service_worker_token);
}

void PenExtensionsRendererHooks::DidStartServiceWorkerContextOnWorkerThread(
    int64_t service_worker_version_id,
    const GURL& service_worker_scope,
    const GURL& script_url,
    const blink::ServiceWorkerToken& service_worker_token) {
  Dispatcher().DidStartServiceWorkerContextOnWorkerThread(
      service_worker_version_id, service_worker_scope, script_url,
      service_worker_token);
}

void PenExtensionsRendererHooks::WillDestroyServiceWorkerContextOnWorkerThread(
    v8::Local<v8::Context> context,
    int64_t service_worker_version_id,
    const GURL& service_worker_scope,
    const GURL& script_url,
    const blink::ServiceWorkerToken& service_worker_token) {
  Dispatcher().WillDestroyServiceWorkerContextOnWorkerThread(
      context, service_worker_version_id, service_worker_scope, script_url,
      service_worker_token);
}

}  // namespace pen

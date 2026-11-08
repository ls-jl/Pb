// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSION_MANAGEMENT_DELEGATE_H_
#define PEN_BROWSER_PEN_EXTENSION_MANAGEMENT_DELEGATE_H_

namespace extensions {
class ManagementAPIDelegate;
}

namespace pen {

// In ExtensionsAPIClient::CreateManagementAPIDelegate() const:
//   return CreatePenExtensionManagementDelegate();
// ManagementAPI takes ownership of the returned allocation for its context;
// NEVER return a process-global singleton or the same allocation twice.
// Register this before constructing any BrowserContext's ManagementAPI.
//
// Core management builds metadata from the actual ExtensionRegistry. This
// delegate supplies manifest icon resource URLs and effective policy update
// URLs, and uses ExtensionRegistrar for non-escalating enable/disable and
// already-authorized uninstall. It never grants new permissions on enable.
// Escalation/MV2 re-enable and uninstall-confirmation prompts always decline;
// no native confirmation UI is fabricated. Self-uninstall without a requested
// dialog retains core management's existing authorization/gesture contract.
// management.setEnabled itself remains feature-gated: core cannot report a
// late refusal through its void delegate interface. A future completion-aware
// handler must verify Registrar's resulting state before exposing that API.
// This does not disable the host's separate native enable/disable facade.
//
// Chrome App launch/install/shortcuts/launch-type changes are unsupported and
// explicitly gated unavailable by the Pen common provider. Defensive async
// delegate entry points complete with errors/denials, not null pending work.
// Icon URLs use normal extension-resource access checks, not an unimplemented
// chrome://extension-icon URL loader or a generated/grayscale placeholder.
//
// Parent adds this .h/.cc to GN and overlay. Direct deps: //base,
// //content/public/browser, //extensions/browser,
// //extensions/browser/api/management, //extensions/common,
// //mojo/public/cpp/bindings, //url. No Chrome Profile/UI or test dependencies.
::extensions::ManagementAPIDelegate* CreatePenExtensionManagementDelegate();

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSION_MANAGEMENT_DELEGATE_H_

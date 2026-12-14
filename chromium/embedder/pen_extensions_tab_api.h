// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ExtensionTabCommand
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_EXTENSIONS_TAB_API_H_
#define PEN_BROWSER_EXTENSIONS_TAB_API_H_

#include <cstddef>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "base/functional/callback.h"
#include "base/types/expected.h"
#include "chrome/common/extensions/api/tabs.h"
#include "chrome/common/extensions/api/windows.h"
#include "content/public/browser/weak_document_ptr.h"
#include "extensions/common/extension_id.h"

class ExtensionFunctionRegistry;
namespace content { class BrowserContext; }

namespace pen {

struct ExtensionTabCaller {
  ::extensions::ExtensionId extension_id;
  std::optional<content::WeakDocumentPtr> document;
  bool user_gesture = false;
  // Native bridge predicate, never supplied by extension JS. Recheck it at the
  // actual mutation after any beforeunload delay (permissions/registration).
  base::RepeatingCallback<bool()> still_valid;
};
enum class ExtensionTabOperation { kSnapshot, kCreate, kUpdate, kRemove, kReload };
struct ExtensionTabCommand {
  ExtensionTabCaller caller;
  ExtensionTabOperation operation = ExtensionTabOperation::kSnapshot;
  std::optional<int> tab_id;
  std::optional<int> window_id;
  std::vector<int> tab_ids;
  size_t next_removal = 0;
  std::optional<std::string> url;
  std::optional<bool> active;
  bool bypass_cache = false;
};
struct ExtensionTabSnapshot {
  // The one real native window and ALL its logical tabs, including unloaded
  // tabs. IDs must match RegisterExtensionsWebContents; never narrow int64 IDs.
  ::extensions::api::windows::Window window;
  std::vector<::extensions::api::tabs::Tab> tabs;
  std::optional<int> sender_tab_id;
  std::optional<int> result_tab_id;
  // Indices survive moves of the snapshot. Unknown timestamps for restored
  // or unvisited tabs are omitted on the wire, even when other tabs have one.
  struct TabInfo {
    size_t index;
    bool known_last_accessed;
  };
  std::map<int, TabInfo, std::less<>> by_id;
};
using ExtensionTabResult = base::expected<ExtensionTabSnapshot, std::string>;
using ExtensionTabCallback = base::OnceCallback<void(ExtensionTabResult)>;
using ExtensionTabDelegate = base::RepeatingCallback<void(
    ExtensionTabCommand, ExtensionTabCallback)>;

// UI thread only, stored on this BrowserContext (including independent Guest).
// Root Window binds RunExtensionTabCommand using its WeakPtr; clear before
// Window teardown. Dropped callbacks become errors. Dispatch and API responses
// are posted, and recheck the registration, enabled extension and sender doc.
void SetExtensionTabApiDelegate(content::BrowserContext*, ExtensionTabDelegate);

// BrowserClient's browser API provider calls this once. Do NOT also register
// the overlapping pen_extensions_api.cc provider's tabs/windows functions.
// Carson's action/permissions/schema providers are separate and unchanged.
// Registers tabs.query/get/getCurrent/create/update/remove/reload and window
// reads. Window create/update/remove return explicit unsupported errors.
// Responses use actual native state, with tabs/activeTab/host permission
// redaction, including before sensitive query filtering. Renderer messaging
// hooks remain separate integration work.
void RegisterPenExtensionsTabApiFunctions(ExtensionFunctionRegistry* registry);

// UI-thread native lifecycle hook. Each snapshot describes the same actual
// context/window. A null before means newly observed native logical tabs.
// Emits real EventRouter events separately per enabled extension, with current
// permissions applied to BOTH changeInfo and Tab payloads. Never broadcast raw
// URL/title data. The root delegate must still be registered during delivery.
void DispatchExtensionTabEvents(content::BrowserContext* context,
    const ExtensionTabSnapshot* before, const ExtensionTabSnapshot& after);

}  // namespace pen
#endif  // PEN_BROWSER_EXTENSIONS_TAB_API_H_

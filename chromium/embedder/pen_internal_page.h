// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// InternalPageRow
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_INTERNAL_PAGE_H_
#define PEN_BROWSER_INTERNAL_PAGE_H_

#include <string>
#include <map>
#include <string_view>
#include <vector>

#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/memory/ref_counted_memory.h"
#include "content/public/browser/frame_tree_node_id.h"
#include "content/public/browser/global_routing_id.h"
#include "content/public/browser/navigation_throttle.h"
#include "content/public/browser/render_frame_host_receiver_set.h"
#include "content/public/browser/weak_document_ptr.h"
#include "content/public/browser/web_contents_observer.h"
#include "content/public/browser/web_contents_user_data.h"
#include "services/network/public/mojom/url_loader_factory.mojom-forward.h"
#include "url/gurl.h"
#include "pen_browser/pen_centered_ime.mojom.h"
#include "pen_browser/pen_internal_scheme.h"

namespace pen {

struct InternalPageRow {
  std::u16string text;
  base::RepeatingClosure action;
  bool danger=false;
  bool enabled=true;
  GURL destination={};
  std::string id={};
  std::string action_key={};
  scoped_refptr<base::RefCountedString> image={};
  std::string image_mime={};
  bool gallery=false;
  std::string image_key={};
  int rotation_demo=0;
  bool rotation_landscape=false;
  // Presentation role; empty derives "action" (has a callback) or "info".
  // See kInternalRowKinds. The title is `text`; `detail` is a second line and
  // `value` the trailing value (or a tile's orientation in degrees).
  std::string kind={};
  std::u16string detail={};
  std::u16string value={};
  bool checked=false;
  // Card position, derived by Present() from adjacent grouped rows.
  std::string edge={};
  // Position in a long scrolled list (history, bookmarks), or the number of
  // unloaded rows a "spacer" stands for. -1 when unused.
  int index=-1;
  // Two-column layouts: this row starts the second column. Derived by
  // Present() so whole groups stay together and the columns balance.
  bool column_break=false;
};
inline constexpr const char* kInternalRowKinds[]={"section","link","toggle","choice","info",
    "action","option","primary","danger","hero","note","alert","status","steps","tile",
    "remove","spacer","loading","search","app","pager","shot","task","site","empty"};
// Kinds that join neighbouring rows into one card.
// A "remove" row is the trailing delete control of the row before it and
// shares that row's card position.
inline bool InternalRowGrouped(std::string_view kind) {
  for (const char* grouped:{"link","toggle","choice","info","action","option","app","task","site"})
    if (kind==grouped) return true;
  return false;
}

class InternalPage final : public content::WebContentsUserData<InternalPage>,
                           public content::WebContentsObserver,
                           public mojom::InternalPageHost {
 public:
  ~InternalPage() override;
  void Present(const GURL& route,std::u16string title,std::vector<InternalPageRow> rows,
               bool dark,int top_padding,int edge_padding,std::string entry_key={},
               double scale=1,std::string layout="single");
  void SetInteractive(bool interactive);
  bool IsDino() const {return route_==GURL(kDinoUrl);}
  void SetChangedCallback(base::RepeatingClosure changed);
  // Visible long-list rows of the current document, reported while scrolling.
  void SetVisibleRowsCallback(base::RepeatingCallback<void(int,int)> visible);
  static void BindHost(mojo::PendingAssociatedReceiver<mojom::InternalPageHost> receiver,
                       content::RenderFrameHost* frame);
  void ReportVisibleRows(const std::string& route,const std::string& owner,int32_t first,int32_t last) override;
  void Deactivate();
  content::NavigationThrottle::ThrottleCheckResult Navigate(content::NavigationHandle&);
  static mojo::PendingRemote<network::mojom::URLLoaderFactory> Factory(content::FrameTreeNodeId id,
      bool images_only=false,content::GlobalRenderFrameHostId frame={});

 private:
  friend class content::WebContentsUserData<InternalPage>;
  explicit InternalPage(content::WebContents* contents);
  void Dispatch(content::WeakDocumentPtr document,std::string token);
  void RenderFrameCreated(content::RenderFrameHost*) override;
  void DidFinishNavigation(content::NavigationHandle*) override;
  void LoadProgressChanged(double) override;
  void DidStartLoading() override;
  void DidStopLoading() override;
  void PrimaryMainFrameRenderProcessGone(base::TerminationStatus) override;
  void Changed();
  void UpdateRows();
  std::string ImageUrl(const InternalPageRow&) const;
  GURL route_;
  content::WeakDocumentPtr committed_document_;
  std::string nonce_,html_;
  std::vector<InternalPageRow> rows_;
  std::map<std::string,size_t> actions_by_token_;
  std::map<std::string,std::string> tokens_by_id_;
  struct HistoryEntry {int navigation_id=0;std::string owner;};
  std::map<std::string,HistoryEntry> history_;
  std::string entry_key_;
  std::u16string title_;
  bool dark_=false;
  int top_padding_=-1, edge_padding_=-1;
  double scale_=1;
  std::string layout_="single";
  bool interactive_=false;
  base::RepeatingClosure changed_;
  base::RepeatingCallback<void(int,int)> visible_rows_;
  content::RenderFrameHostReceiverSet<mojom::InternalPageHost> host_receivers_;
  base::WeakPtrFactory<InternalPage> actions_{this};
  base::WeakPtrFactory<InternalPage> weak_{this};
  WEB_CONTENTS_USER_DATA_KEY_DECL();
};

}  // namespace pen
#endif

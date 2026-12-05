// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_INTERNAL_PAGE_H_
#define PEN_BROWSER_INTERNAL_PAGE_H_

#include <string>
#include <map>
#include <vector>

#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/memory/ref_counted_memory.h"
#include "content/public/browser/frame_tree_node_id.h"
#include "content/public/browser/global_routing_id.h"
#include "content/public/browser/navigation_throttle.h"
#include "content/public/browser/weak_document_ptr.h"
#include "content/public/browser/web_contents_observer.h"
#include "content/public/browser/web_contents_user_data.h"
#include "services/network/public/mojom/url_loader_factory.mojom-forward.h"
#include "url/gurl.h"

namespace pen {

inline constexpr char kInternalScheme[]="chromium";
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
};

class InternalPage final : public content::WebContentsUserData<InternalPage>,
                           public content::WebContentsObserver {
 public:
  ~InternalPage() override;
  void Present(const GURL& route,std::u16string title,std::vector<InternalPageRow> rows,
               bool dark,int top_padding,int edge_padding,std::string entry_key={});
  void SetInteractive(bool interactive);
  void SetChangedCallback(base::RepeatingClosure changed);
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
  bool interactive_=false;
  base::RepeatingClosure changed_;
  base::WeakPtrFactory<InternalPage> actions_{this};
  base::WeakPtrFactory<InternalPage> weak_{this};
  WEB_CONTENTS_USER_DATA_KEY_DECL();
};

}  // namespace pen
#endif

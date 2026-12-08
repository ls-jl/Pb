// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_FILE_CHOOSER_H_
#define PEN_BROWSER_FILE_CHOOSER_H_
#include <memory>
#include "base/memory/weak_ptr.h"
#include "content/public/browser/file_select_listener.h"
#include "content/public/browser/weak_document_ptr.h"
#include "content/public/browser/web_contents_observer.h"
#include "pen_browser/pen_upload_files.h"
#include "ui/views/view.h"

namespace views { class Label; class MdTextButton; class ScrollView; }
namespace pen {
class Window;
class FileChooserView final : public views::View, public content::WebContentsObserver {
  METADATA_HEADER(FileChooserView, views::View)
 public:
  explicit FileChooserView(Window*);
  ~FileChooserView() override;
  void Show(content::RenderFrameHost*, scoped_refptr<content::FileSelectListener>,
            const blink::mojom::FileChooserParams&);
  void Cancel();
  void HandleKey(ui::KeyEvent*);
 private:
  void Browse(std::string);
  void Received(uint64_t, uploads::Listing);
  void ReceivedFolder(uint64_t, uploads::Folder);
  void Rebuild();
  bool Matches(const uploads::Entry&) const;
  void Select(uploads::Entry);
  void Accept();
  void Complete(std::vector<uploads::Entry>);
  void Layout(PassKey) override;
  bool OnMousePressed(const ui::MouseEvent&) override;
  void OnGestureEvent(ui::GestureEvent*) override;
  void DidStartNavigation(content::NavigationHandle*) override;
  void RenderFrameDeleted(content::RenderFrameHost*) override;
  void PrimaryMainFrameRenderProcessGone(base::TerminationStatus) override;
  void WebContentsDestroyed() override;
  void OnVisibilityChanged(content::Visibility) override;
  base::WeakPtr<Window> window_;
  content::WeakDocumentPtr document_;
  scoped_refptr<content::FileSelectListener> listener_;
  blink::mojom::FileChooserParams::Mode mode_ = blink::mojom::FileChooserParams::Mode::kOpen;
  std::vector<std::u16string> accepts_;
  std::vector<uploads::Entry> entries_, selected_;
  std::string directory_;
  uint64_t epoch_ = 0;
  size_t page_ = 0;
  bool loading_ = false, failed_ = false, show_all_ = false;
  bool reviewing_folder_ = false;
  uploads::FolderError folder_error_ = uploads::FolderError::kNone;
  std::shared_ptr<std::atomic_bool> scan_cancelled_;
  std::shared_ptr<uploads::Folder> folder_;
  raw_ptr<views::Label> title_ = nullptr;
  raw_ptr<views::Label> location_ = nullptr;
  raw_ptr<views::Label> summary_ = nullptr;
  raw_ptr<views::ScrollView> scroll_ = nullptr;
  raw_ptr<views::View> rows_ = nullptr;
  raw_ptr<views::MdTextButton> up_ = nullptr, cancel_ = nullptr, accept_ = nullptr;
  raw_ptr<views::MdTextButton> previous_ = nullptr, next_ = nullptr, filter_ = nullptr;
  base::WeakPtrFactory<FileChooserView> weak_factory_{this};
};
}  // namespace pen
#endif

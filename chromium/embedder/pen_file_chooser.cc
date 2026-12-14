// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// FileChooserView::ReceivedFolder, FileChooserView::Matches, FileChooserView::Accept
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_file_chooser.h"
#include <algorithm>
#include <utility>
#include "base/functional/bind.h"
#include "base/command_line.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/thread_pool.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/render_frame_host.h"
#include "net/base/mime_util.h"
#include "pen_browser/pen_audio_routes.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_window.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/compositor/layer.h"
#include "ui/events/event.h"
#include "ui/views/background.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/widget/widget.h"

namespace pen {
namespace {
constexpr size_t kPageSize = 48;
using Mode = blink::mojom::FileChooserParams::Mode;
}
FileChooserView::FileChooserView(Window* window) : window_(window->weak_factory_.GetWeakPtr()) {
  SetPaintToLayer(); layer()->SetFillsBoundsOpaquely(true);
  SetVisible(false);
}
FileChooserView::~FileChooserView() { Cancel(); }
void FileChooserView::Show(content::RenderFrameHost* frame,
    scoped_refptr<content::FileSelectListener> listener, const blink::mojom::FileChooserParams& params) {
  if (listener_ || !frame || !frame->IsActive() || !window_ || window_->closing_ || window_->exiting_ ||
      window_->pending_restart_ || !window_->widget_->IsActive() ||
      window_->DisplayedContents() != content::WebContents::FromRenderFrameHost(frame) ||
      window_->dialogs_->GetVisible() || window_->capture_prompt_->GetVisible() ||
      !window_->audio_routes_ || !window_->audio_routes_->host_accepts_input() ||
      (params.mode != Mode::kOpen && params.mode != Mode::kOpenMultiple && params.mode != Mode::kUploadFolder) || params.open_writable) {
    listener->FileSelectionCanceled(); return;
  }
  Observe(content::WebContents::FromRenderFrameHost(frame));
  document_ = frame->GetWeakDocumentPtr();
  listener_ = std::move(listener); mode_ = params.mode; accepts_ = params.accept_types;
  selected_.clear(); show_all_ = false;
  window_->ClosePanel(); window_->CancelToolbarVisibility();
  if (window_->keyboard_) {
    window_->keyboard_->ClearEditor();
    window_->keyboard_->SetWebInputBlocked(true);
  }
  SetVisible(true);
  window_->UpdateToolbar();
  window_->PublishGesturePolicy();
  LOG(INFO) << "Pen upload chooser opened multiple=" << (mode_ == Mode::kOpenMultiple)
            << " folder=" << (mode_ == Mode::kUploadFolder);
  Browse({});
}
void FileChooserView::Browse(std::string path) {
  if (!listener_) return;
  if (scan_cancelled_) *scan_cancelled_ = true;
  folder_.reset(); reviewing_folder_ = false; folder_error_ = uploads::FolderError::kNone;
  directory_ = std::move(path); loading_ = true; failed_ = false; page_ = 0;
  entries_.clear(); Rebuild();
  const auto epoch = ++epoch_;
  base::ThreadPool::PostTaskAndReplyWithResult(FROM_HERE, {base::MayBlock(), base::TaskPriority::USER_VISIBLE},
      base::BindOnce([](std::string path) { return uploads::List(path); }, directory_),
      base::BindOnce(&FileChooserView::Received, weak_factory_.GetWeakPtr(), epoch));
}
void FileChooserView::Received(uint64_t epoch, uploads::Listing listing) {
  if (!listener_ || epoch != epoch_) return;
  if (!document_.AsRenderFrameHostIfValid()) { Cancel(); return; }
  loading_ = false; failed_ = !listing.ok; entries_ = std::move(listing.entries);
  Rebuild();
}
void FileChooserView::ReceivedFolder(uint64_t epoch, uploads::Folder folder) {
  if (!listener_ || epoch != epoch_) return;
  if (!document_.AsRenderFrameHostIfValid()) { Cancel(); return; }
  loading_ = false; failed_ = !folder.ok; folder_error_ = folder.error;
  reviewing_folder_ = folder.ok;
  if (folder.ok) folder_ = std::make_shared<uploads::Folder>(std::move(folder));
  page_ = 0; Rebuild();
}
bool FileChooserView::Matches(const uploads::Entry& entry) const {
  if (mode_ == Mode::kUploadFolder) return entry.directory;
  if (entry.directory || show_all_ || accepts_.empty()) return true;
  const base::FilePath path(entry.path);
  auto extension = base::ToLowerASCII(path.Extension());
  std::string mime;
  if (!extension.empty()) net::GetWellKnownMimeTypeFromExtension(extension.substr(1), &mime);
  for (const auto& value : accepts_) {
    const auto accept = base::ToLowerASCII(base::UTF16ToUTF8(value));
    if ((!accept.empty() && accept.front() == '.' && path.MatchesExtension(accept)) ||
        (!mime.empty() && net::MatchesMimeType(accept, mime))) return true;
  }
  return false;
}
void FileChooserView::Rebuild() {
  if (!window_ || !listener_) return;
  title_ = location_ = summary_ = nullptr; scroll_ = nullptr; rows_ = nullptr;
  up_ = cancel_ = accept_ = previous_ = next_ = filter_ = nullptr;
  RemoveAllChildViews();
  const bool english = Preference(window_->state_.global, "language") == "en-US";
  const bool folder_mode = mode_ == Mode::kUploadFolder;
  const bool dark = window_->dark_;
  const auto foreground = dark ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36);
  const auto surface = dark ? SkColorSetRGB(41,42,45) : SkColorSetRGB(248,249,250);
  SetBackground(views::CreateSolidBackground(surface));
  auto label = [&](std::u16string text) {
    auto* view = AddChildView(std::make_unique<views::Label>(text));
    view->SetEnabledColor(foreground); view->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    view->SetElideBehavior(gfx::ELIDE_MIDDLE); return view;
  };
  title_ = label((folder_mode ? (english ? u"Upload folder - " : u"\u4e0a\u4f20\u6587\u4ef6\u5939 - ") :
      (english ? u"Choose files - " : u"\u9009\u62e9\u6587\u4ef6 - ")) +
      base::UTF8ToUTF16(document_.AsRenderFrameHostIfValid() ?
          document_.AsRenderFrameHostIfValid()->GetLastCommittedOrigin().Serialize() : ""));
  location_ = label(base::UTF8ToUTF16(std::string(uploads::kRoot) + "/" + directory_));
  auto button = [&](std::u16string text, base::RepeatingClosure action) {
    auto* view = AddChildView(std::make_unique<views::MdTextButton>(std::move(action), text));
    StyleChromeAction(view); view->SetEnabledTextColors(foreground);
    view->SetTooltipText(text); return view;
  };
  const auto weak = weak_factory_.GetWeakPtr();
  up_ = button(reviewing_folder_ ? (english ? u"Back" : u"\u8fd4\u56de") :
      (english ? u"Up" : u"\u4e0a\u7ea7"), base::BindRepeating([](base::WeakPtr<FileChooserView> self) {
    if (!self) return;
    if (self->reviewing_folder_) { self->Browse(self->directory_); return; }
    const auto slash = self->directory_.find_last_of('/');
    self->Browse(slash == std::string::npos ? "" : self->directory_.substr(0,slash));
  }, weak));
  up_->SetEnabled((reviewing_folder_ || !directory_.empty()) && !loading_);
  cancel_ = button(window_->Text("cancel"), base::BindRepeating(&FileChooserView::Cancel, weak));
  accept_ = button(folder_mode ? (reviewing_folder_ ? (english ? u"Upload" : u"\u4e0a\u4f20") :
                       (english ? u"Select" : u"\u9009\u62e9")) :
                       (english ? u"Open " : u"\u6253\u5f00 ") + base::NumberToString16(selected_.size()),
                   base::BindRepeating(&FileChooserView::Accept, weak));
  accept_->SetEnabled(!loading_ && !failed_ && (folder_mode ?
      (!reviewing_folder_ || (folder_ && !folder_->files.empty())) : !selected_.empty()));
  if (folder_mode) {
    summary_ = label(reviewing_folder_ && folder_ ? base::NumberToString16(folder_->files.size()) +
        (english ? u" files; skipped links/special files: " : u" \u4e2a\u6587\u4ef6\uff1b\u8df3\u8fc7\u94fe\u63a5\u6216\u7279\u6b8a\u6587\u4ef6\uff1a") +
        base::NumberToString16(folder_->skipped) : (english ? u"Including subfolders" : u"\u5305\u542b\u5b50\u6587\u4ef6\u5939"));
    summary_->SetTooltipText(std::u16string(summary_->GetText()));
  } else {
    filter_ = button(show_all_ ? (english ? u"All files" : u"\u5168\u90e8\u6587\u4ef6") :
                   (english ? u"Requested types" : u"\u6307\u5b9a\u7c7b\u578b"),
      base::BindRepeating([](base::WeakPtr<FileChooserView> self) {
        if (self) { self->show_all_ = !self->show_all_; self->page_ = 0; self->Rebuild(); }
      }, weak));
    filter_->SetEnabled(!accepts_.empty() && !loading_);
  }
  std::vector<const uploads::Entry*> visible;
  if (reviewing_folder_ && folder_) for (const auto& entry : folder_->files) visible.push_back(&entry);
  else for (const auto& entry : entries_) if (Matches(entry)) visible.push_back(&entry);
  const auto pages = std::max<size_t>(1, (visible.size()+kPageSize-1)/kPageSize);
  page_ = std::min(page_, pages-1);
  previous_ = button(english ? u"Previous" : u"\u4e0a\u9875", base::BindRepeating([](base::WeakPtr<FileChooserView> self) {
    if (self && self->page_) { --self->page_; self->Rebuild(); }
  }, weak));
  next_ = button(english ? u"Next" : u"\u4e0b\u9875", base::BindRepeating([](base::WeakPtr<FileChooserView> self) {
    if (self) { ++self->page_; self->Rebuild(); }
  }, weak));
  previous_->SetEnabled(page_ > 0 && !loading_); next_->SetEnabled(page_+1 < pages && !loading_);
  scroll_ = AddChildView(std::make_unique<views::ScrollView>(views::ScrollView::ScrollWithLayers::kEnabled));
  scroll_->SetBackgroundColor(surface);
  scroll_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  scroll_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  scroll_->SetUseContentsPreferredSize(true);
  auto rows = std::make_unique<views::View>(); rows_ = rows.get();
  rows->SetLayoutManager(std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kVertical,
                                                         gfx::Insets(), 4));
  if (loading_ || failed_ || visible.empty()) {
    const auto text = loading_ ? window_->Text("busy") : folder_error_ == uploads::FolderError::kLimit ?
        (english ? u"Folder exceeds the file or depth limit. Choose a smaller subfolder." :
            u"\u6587\u4ef6\u5939\u9879\u76ee\u8fc7\u591a\u6216\u5c42\u7ea7\u8fc7\u6df1\uff0c\u8bf7\u9009\u62e9\u66f4\u5c0f\u7684\u5b50\u6587\u4ef6\u5939\u3002") :
        folder_error_ == uploads::FolderError::kChanged ?
        (english ? u"Folder changed. Go back and select it again." :
            u"\u6587\u4ef6\u5939\u5df2\u53d8\u5316\uff0c\u8bf7\u8fd4\u56de\u91cd\u65b0\u9009\u62e9\u3002") : failed_ ?
        (english ? u"Folder unavailable. Try Up or cancel." : u"\u76ee\u5f55\u4e0d\u53ef\u8bfb\uff0c\u8bf7\u8fd4\u56de\u4e0a\u7ea7\u6216\u53d6\u6d88\u3002") :
        (english ? u"No matching files" : u"\u6ca1\u6709\u5339\u914d\u7684\u6587\u4ef6");
    auto* empty = rows->AddChildView(std::make_unique<views::Label>(text));
    empty->SetEnabledColor(foreground); empty->SetMultiLine(true); empty->SetAllowCharacterBreak(true);
    empty->SetPreferredSize(gfx::Size(0,44));
  }
  for (size_t i=page_*kPageSize; i<std::min(visible.size(),(page_+1)*kPageSize); ++i) {
    const auto& entry = *visible[i];
    if (reviewing_folder_) {
      auto path = entry.path;
      if (!directory_.empty()) path.erase(0, directory_.size() + 1);
      const auto name = base::UTF8ToUTF16(path);
      auto* row = rows->AddChildView(std::make_unique<views::Label>(name));
      row->SetEnabledColor(foreground); row->SetHorizontalAlignment(gfx::ALIGN_LEFT);
      row->SetElideBehavior(gfx::ELIDE_MIDDLE); row->SetTooltipText(name); row->SetPreferredSize(gfx::Size(0,44));
      continue;
    }
    const bool selected = std::ranges::any_of(selected_, [&](const auto& other) { return other.path == entry.path; });
    auto name = base::UTF8ToUTF16(base::FilePath(entry.path).BaseName().value());
    if (entry.directory) name += u"/";
    else if (mode_ == Mode::kOpenMultiple) name = (selected ? u"[x] " : u"[ ] ") + name;
    auto* row = rows->AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating(&FileChooserView::Select, weak, entry), name));
    StyleChromeAction(row); row->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    row->SetEnabledTextColors(foreground); row->SetTooltipText(name); row->SetPreferredSize(gfx::Size(0,44));
  }
  scroll_->SetContents(std::move(rows));
  InvalidateLayout();
  window_->root_->InvalidateLayout(); window_->widget_->LayoutRootViewIfNecessary();
  cancel_->RequestFocus();
}
void FileChooserView::Select(uploads::Entry entry) {
  if (!listener_ || loading_) return;
  if (entry.directory) { Browse(entry.path); return; }
  if (mode_ == Mode::kUploadFolder) return;
  if (mode_ == Mode::kOpen) selected_ = {entry};
  else {
    const auto found = std::ranges::find(selected_,entry.path,&uploads::Entry::path);
    if (found != selected_.end()) selected_.erase(found);
    else if (selected_.size() < uploads::kMaxSelection) selected_.push_back(std::move(entry));
  }
  Rebuild();
}
void FileChooserView::Accept() {
  if (!listener_ || loading_ || failed_) return;
  if (mode_ == Mode::kUploadFolder) {
    if (reviewing_folder_ && (!folder_ || folder_->files.empty())) return;
    loading_ = true; Rebuild();
    scan_cancelled_ = std::make_shared<std::atomic_bool>(false);
    const auto cancelled = scan_cancelled_;
    const auto epoch = ++epoch_;
    if (!reviewing_folder_) {
      base::ThreadPool::PostTaskAndReplyWithResult(FROM_HERE, {base::MayBlock(), base::TaskPriority::USER_VISIBLE},
          base::BindOnce([](std::string path, std::shared_ptr<std::atomic_bool> cancelled) {
            return uploads::ScanFolder(path, cancelled.get());
          }, directory_, cancelled), base::BindOnce(&FileChooserView::ReceivedFolder, weak_factory_.GetWeakPtr(), epoch));
    } else {
      const auto folder = folder_;
      base::ThreadPool::PostTaskAndReplyWithResult(FROM_HERE, {base::MayBlock(), base::TaskPriority::USER_VISIBLE},
          base::BindOnce([](std::shared_ptr<uploads::Folder> folder, std::shared_ptr<std::atomic_bool> cancelled) {
            return uploads::RevalidateFolder(*folder, cancelled.get());
          }, folder, cancelled), base::BindOnce([](base::WeakPtr<FileChooserView> self, uint64_t epoch,
                                                std::shared_ptr<uploads::Folder> folder, bool ok) {
            if (!self || !self->listener_ || self->epoch_ != epoch || self->folder_ != folder) return;
            if (ok) self->Complete(folder->files);
            else { self->loading_ = false; self->failed_ = true;
              self->folder_error_ = uploads::FolderError::kChanged; self->Rebuild(); }
          }, weak_factory_.GetWeakPtr(), epoch, folder));
    }
    return;
  }
  if (selected_.empty()) return;
  loading_ = true; Rebuild();
  const auto epoch = ++epoch_;
  base::ThreadPool::PostTaskAndReplyWithResult(FROM_HERE, {base::MayBlock(), base::TaskPriority::USER_VISIBLE},
      base::BindOnce([](std::vector<uploads::Entry> selected) {
        for (const auto& entry : selected) if (!uploads::Revalidate(entry)) return std::vector<uploads::Entry>();
        return selected;
      }, selected_), base::BindOnce([](base::WeakPtr<FileChooserView> self,uint64_t epoch,std::vector<uploads::Entry> selected) {
        if (self && self->listener_ && self->epoch_ == epoch) self->Complete(std::move(selected));
      },weak_factory_.GetWeakPtr(),epoch));
}
void FileChooserView::Complete(std::vector<uploads::Entry> selected) {
  if (!listener_) return;
  auto listener = std::move(listener_);
  const auto mode = mode_;
  const auto base_dir = mode == Mode::kUploadFolder && folder_ ?
      base::FilePath(uploads::kRoot).Append(folder_->directory.path) : base::FilePath();
  const bool allowed = window_ && !window_->closing_ && !window_->exiting_ && !window_->pending_restart_ &&
      document_.AsRenderFrameHostIfValid() && web_contents() == window_->DisplayedContents() &&
      window_->widget_->IsActive() && window_->audio_routes_ && window_->audio_routes_->host_accepts_input();
  if (scan_cancelled_) *scan_cancelled_ = true;
  ++epoch_; Observe(nullptr); document_ = {}; selected_.clear(); entries_.clear(); folder_.reset();
  SetVisible(false);
  // Do not destroy a pressed Views button in its callback stack.
  if (window_ && !window_->closing_ && !window_->exiting_) {
    if (window_->keyboard_) window_->keyboard_->SetWebInputBlocked(window_->panel_ != Panel::kNone);
    window_->UpdateToolbar(); window_->RestoreContentInputFocus();
  }
  if (!allowed || selected.empty()) { listener->FileSelectionCanceled(); return; }
  std::vector<blink::mojom::FileChooserFileInfoPtr> files;
  for (const auto& entry : selected) {
    auto info = blink::mojom::NativeFileInfo::New();
    info->file_path = base::FilePath(uploads::kRoot).Append(entry.path);
    info->display_name = base::UTF8ToUTF16(info->file_path.BaseName().value());
    files.push_back(blink::mojom::FileChooserFileInfo::NewNativeFile(std::move(info)));
  }
  LOG(INFO) << "Pen upload chooser selected count=" << files.size();
  listener->FileSelected(std::move(files), base_dir, mode);
}
void FileChooserView::Cancel() { Complete({}); }
void FileChooserView::Layout(PassKey) {
  if (!listener_ || !title_) return;
  const auto safe = ScreenSafety{width(),height(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")}.Fit(UiRect{8,8,width()-16,height()-16});
  const int x=safe.x, y=safe.y, w=safe.width, h=safe.height;
  title_->SetBounds(x,y,w,24); location_->SetBounds(x,y+26,w,24);
  const int slot=(w-12)/4, bottom=y+h-42;
  up_->SetBounds(x,y+52,64,36);
  if (filter_) filter_->SetBounds(x+68,y+52,std::max(0,w-68),36);
  if (summary_) summary_->SetBounds(x+68,y+52,std::max(0,w-68),36);
  scroll_->SetBounds(x,y+92,w,std::max(0,h-142));
  rows_->SetPreferredSize(gfx::Size(w,static_cast<int>(rows_->children().size())*48));
  previous_->SetBounds(x,bottom,slot,40); next_->SetBounds(x+slot+4,bottom,slot,40);
  cancel_->SetBounds(x+2*(slot+4),bottom,slot,40); accept_->SetBounds(x+3*(slot+4),bottom,w-3*(slot+4),40);
}
void FileChooserView::HandleKey(ui::KeyEvent* event) {
  if (event->key_code() == ui::VKEY_ESCAPE || event->key_code() == ui::VKEY_BROWSER_BACK) {
    event->StopPropagation();
    if (event->type() == ui::EventType::kKeyPressed) Cancel();
  } else if (event->key_code() == ui::VKEY_F8 || event->key_code() == ui::VKEY_F9 || event->key_code() == ui::VKEY_F10) event->StopPropagation();
}
bool FileChooserView::OnMousePressed(const ui::MouseEvent&) { return true; }
void FileChooserView::OnGestureEvent(ui::GestureEvent* event) { event->SetHandled(); }
void FileChooserView::DidStartNavigation(content::NavigationHandle* navigation) {
  auto* frame = document_.AsRenderFrameHostIfValid();
  if (!navigation->IsSameDocument() && (navigation->IsInPrimaryMainFrame() || !frame ||
      navigation->GetFrameTreeNodeId() == frame->GetFrameTreeNodeId())) Cancel();
}
void FileChooserView::RenderFrameDeleted(content::RenderFrameHost* frame) {
  if (!document_.AsRenderFrameHostIfValid() || frame == document_.AsRenderFrameHostIfValid()) Cancel();
}
void FileChooserView::PrimaryMainFrameRenderProcessGone(base::TerminationStatus) { Cancel(); }
void FileChooserView::WebContentsDestroyed() { Cancel(); }
void FileChooserView::OnVisibilityChanged(content::Visibility visibility) {
  if (visibility != content::Visibility::VISIBLE) Cancel();
}
BEGIN_METADATA(FileChooserView)
END_METADATA

void Window::RunFileChooser(content::RenderFrameHost* frame,scoped_refptr<content::FileSelectListener> listener,
    const blink::mojom::FileChooserParams& params) {
  file_chooser_->Show(frame,std::move(listener),params);
}
}  // namespace pen

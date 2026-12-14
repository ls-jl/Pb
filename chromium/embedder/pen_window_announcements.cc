// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_announcements.h"
#include "pen_browser/pen_audio_routes.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_file_chooser.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_web_dialog.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "ui/views/widget/widget.h"

namespace pen {
bool Window::CanShowAnnouncements() const {
  return announcements_ && announcements_->auto_pending() && renderer_ready_published_ &&
      !closing_ && !exiting_ && !pending_restart_ && !updates_stopped_ &&
      widget_ && widget_->IsActive() && audio_routes_ && audio_routes_->host_accepts_input() &&
      panel_ == Panel::kNone && !panel_closing_ && !tab_departure_.busy() &&
      !fullscreen_ && contacts_.empty() && !address_->HasFocus() &&
      !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen())) &&
      !(dialogs_ && dialogs_->GetVisible()) && !(capture_prompt_ && capture_prompt_->GetVisible()) &&
      !(file_chooser_ && file_chooser_->GetVisible());
}
void Window::MaybeShowAnnouncements() {
  if (announcement_show_posted_ || !announcements_ || !announcements_->auto_pending() ||
      closing_ || exiting_ || pending_restart_ || updates_stopped_) return;
  // ClosePanel restores input focus after updating controls. Decide on the
  // posted task, not halfway through that transition or a touch release.
  announcement_show_posted_ = true;
  base::SequencedTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE, base::BindOnce(
      [](base::WeakPtr<Window> window) {
        if (!window) return;
        window->announcement_show_posted_ = false;
        if (window->CanShowAnnouncements()) window->OpenAnnouncements();
      }, weak_factory_.GetWeakPtr()));
}
void Window::OpenAnnouncements() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !announcements_) return;
  announcements_->DismissAutomatic();
  ShowPanel(Panel::kAnnouncements);
}
void Window::OnAnnouncementsChanged() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_) return;
  if (panel_ == Panel::kAnnouncements) {
    announcements_->DismissAutomatic();
    RebuildPanel();
  } else {
    MaybeShowAnnouncements();
  }
}
std::vector<InternalPageRow> Window::BuildAnnouncementRows() {
  std::vector<InternalPageRow> rows;
  if (!announcements_) return rows;
  const auto& entries = announcements_->entries();
  auto text = [&](std::string id, std::u16string label, std::string kind,
                  std::u16string detail = {}) {
    InternalPageRow row{std::move(label), {}};
    row.id = std::move(id);
    row.kind = std::move(kind);
    row.detail = std::move(detail);
    rows.push_back(std::move(row));
  };
  if (announcements_->loading()) {
    text("announcement-loading", Text("announcement_loading"), "loading",
         base::NumberToString16(announcements_->attempts()) + u" / 3");
  } else if (!announcements_->error().empty()) {
    text("announcement-error", Text(announcements_->error().c_str()), "alert");
  }
  if (entries.empty() && !announcements_->loading() && announcements_->error().empty())
    text("announcement-empty", Text("announcement_empty"), "empty");
  if (!entries.empty()) {
    const size_t selected = announcements_->selected();
    const auto& entry = entries[selected];
    // Server text remains structured text: no Markdown, HTML or remote assets.
    text("announcement-title-" + entry.id, base::UTF8ToUTF16(entry.title), "section");
    std::string date = entry.published_at;
    date[10] = ' ';
    date.replace(19, 1, " UTC");
    text("announcement-date-" + entry.id, base::UTF8ToUTF16(date), "note");
    text("announcement-position", base::NumberToString16(selected + 1) + u" / " +
         base::NumberToString16(entries.size()), "pager");
    rows.back().value = u"position";
    auto page = [&](const char* label, size_t index, bool enabled) {
      InternalPageRow row{Text(label), {}};
      row.id = label;
      row.kind = "pager";
      row.enabled = enabled;
      if (enabled) {
        const std::string id = entries[index].id;
        row.action_key = id;
        row.action = base::BindRepeating([](base::WeakPtr<Window> window, std::string id) {
          if (!window || window->panel_ != Panel::kAnnouncements || window->updates_stopped_) return;
          const auto& current = window->announcements_->entries();
          for (size_t i = 0; i < current.size(); ++i)
            if (current[i].id == id) { window->announcements_->Select(i); return; }
        }, weak_factory_.GetWeakPtr(), id);
      }
      rows.push_back(std::move(row));
    };
    page("announcement_newer", selected ? selected - 1 : 0, selected > 0);
    page("announcement_older", selected + 1, selected + 1 < entries.size());
    text("announcement-body-" + entry.id, base::UTF8ToUTF16(entry.body), "note");
    rows.back().value = u"body";
  }
  InternalPageRow refresh{Text("announcement_refresh"), base::BindRepeating(
      [](base::WeakPtr<Window> window) {
        if (window && window->panel_ == Panel::kAnnouncements && !window->updates_stopped_)
          window->announcements_->Refresh();
      }, weak_factory_.GetWeakPtr())};
  refresh.id = "announcement-refresh";
  refresh.kind = "action";
  refresh.enabled = !announcements_->loading();
  rows.push_back(std::move(refresh));
  InternalPageRow dismiss{Text("announcement_dismiss"),
      base::BindRepeating(&Window::ClosePanel, weak_factory_.GetWeakPtr())};
  dismiss.id = "announcement-dismiss";
  dismiss.kind = "action";
  rows.push_back(std::move(dismiss));
  return rows;
}
}  // namespace pen

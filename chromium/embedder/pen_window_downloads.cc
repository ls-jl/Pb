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
#include <algorithm>
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_downloads.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_web_dialog.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"

namespace pen {
namespace {
std::u16string Bytes(int64_t bytes) {
  if(bytes<1024)return base::NumberToString16(bytes)+u" B";
  if(bytes<1024*1024)return base::NumberToString16(bytes/1024)+u" KiB";
  return base::NumberToString16(bytes/(1024*1024))+u" MiB";
}
} // namespace
void Window::ConfigureDownloads() {
  auto* downloads=static_cast<BrowserContext*>(context_.get())->downloads();
  downloads->Attach(base::BindRepeating([](base::WeakPtr<Window> window,const DownloadRow& row,
                                         base::OnceCallback<void(bool)> done) {
    if(!window || window->closing_ || window->exiting_ || window->pending_restart_ ||
        (window->keyboard_ && (window->keyboard_->IsLocalOpen() || window->keyboard_->IsSystemOpen()))) {
      std::move(done).Run(false);return;
    }
    auto message=base::UTF8ToUTF16(row.name)+u"\n"+base::UTF8ToUTF16(row.origin)+u"\n"+
        (row.total>0?Bytes(row.total):window->Text("download_unknown_size"))+u"\n"+
        base::UTF8ToUTF16(std::string_view(downloads::kDirectory));
    if(window->context_->IsOffTheRecord())message+=u"\n"+window->Text("download_guest_notice");
    window->dialogs_->ShowNative(window->Text("download_confirm"),message,std::move(done));
  },weak_factory_.GetWeakPtr()),base::BindRepeating([](base::WeakPtr<Window> window){
    if(window && !window->closing_ && !window->exiting_ && window->panel_==Panel::kDownloads)window->RebuildPanel();
  },weak_factory_.GetWeakPtr()),base::BindRepeating([](base::WeakPtr<Window> window){
    if(window && window->dialogs_)window->dialogs_->DismissNative();
  },weak_factory_.GetWeakPtr()));
}
std::vector<InternalPageRow> Window::BuildDownloadRows() {
  // Problems first, then tasks and files (the reason to open the page); the
  // folder and reload sit at the bottom. Actions and guards are unchanged.
  std::vector<InternalPageRow> rows;
  auto* service=static_cast<BrowserContext*>(context_.get())->downloads();
  const auto weak=weak_factory_.GetWeakPtr();
  auto row=[&](std::string id,std::u16string text,base::RepeatingClosure action={},bool danger=false,std::string key={},bool enabled=true) {
    rows.push_back({std::move(text),std::move(action),danger,enabled,{},std::move(id),std::move(key)});
  };
  auto style=[&](const char* kind,std::u16string detail={},std::u16string value={},bool checked=false) {
    auto& last=rows.back();last.kind=kind;last.detail=std::move(detail);last.value=std::move(value);last.checked=checked;
  };
  auto section=[&](const char* label){row(std::string("section:")+label,Text(label));style("section");};
  if(!service->ready()) {
    if(service->error().empty()){row("initializing",Text("loading"));style("loading");}
    else {row("initializing",Text(service->error().c_str()));style("alert");}
  } else if(!service->error().empty()){row("error",Text(service->error().c_str()));style("alert");}
  const size_t task_count=std::count_if(service->rows().begin(),service->rows().end(),[](const auto& item){return item.state!="complete";});
  const size_t pages=std::max<size_t>(1,(std::max(task_count,service->files().size())+49)/50);
  downloads_page_=std::min(downloads_page_,pages-1);
  const bool finished=service->CanForgetFinished();
  if(task_count>0 || finished)section("download_tasks");
  size_t count=0;
  for(const auto& item:service->rows()) {
    if(item.state=="complete")continue;
    const auto index=count++;if(index<downloads_page_*50 || index>=(downloads_page_+1)*50)continue;
    const auto id=item.id;
    // Status line: state, bytes, speed; an error gets its own line. The
    // value is the progress percentage the card's bar draws (empty: unknown).
    auto status=Text(("download_"+item.state).c_str())+u" · "+Bytes(item.received);
    if(item.total>0)status+=u" / "+Bytes(item.total);
    if(item.speed>0)status+=u" · "+Bytes(item.speed)+u"/s";
    if(!item.error.empty())status+=u"\n"+Text(item.error.c_str());
    const auto percent=item.total>0?base::NumberToString16(std::clamp<int64_t>(item.received*100/item.total,0,100)):std::u16string();
    // Tapping the card pauses a running task or resumes a paused/failed one.
    base::RepeatingClosure toggle;bool enabled=true;
    if(item.state=="downloading")toggle=base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
      if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->Pause(id);
    },weak,id);
    else if(item.state=="paused" || item.state=="failed"){toggle=base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
      if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->Resume(id);
    },weak,id);enabled=item.resumable;}
    row("task:"+id,base::UTF8ToUTF16(item.name),std::move(toggle),false,item.state,enabled);
    style("task",std::move(status),percent,item.state!="downloading");
    if(item.state!="cancelled"){row("cancel:"+id,Text("cancel"),base::BindRepeating([](base::WeakPtr<Window> w,std::string id,uint64_t operation){
      if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->Cancel(id,operation);
    },weak,id,item.operation),false,base::NumberToString(item.operation));style("remove");}
  }
  if(finished){row("forget",Text("download_forget_finished"),base::BindRepeating([](base::WeakPtr<Window> w){
    if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->ForgetFinished();
  },weak));style("action");}
  section("download_files");
  count=0;
  for(const auto& file:service->files()) {
    const auto index=count++;if(index<downloads_page_*50 || index>=(downloads_page_+1)*50)continue;
    const auto identity=base::NumberToString(file.device)+":"+base::NumberToString(file.inode)+":"+file.name;
    row("file:"+identity,base::UTF8ToUTF16(file.name));style("action",Bytes(file.size));
    row("delete:"+identity,Text("download_delete"),base::BindRepeating([](base::WeakPtr<Window> w,downloads::FileIdentity file){
      if(!w || w->panel_!=Panel::kDownloads || w->closing_ || w->exiting_)return;
      w->dialogs_->ShowNative(w->Text("download_delete"),w->Text("download_delete_confirm")+u"\n"+base::UTF8ToUTF16(file.name),
          base::BindOnce([](base::WeakPtr<Window> owner,downloads::FileIdentity target,bool yes){
            if(owner && yes && !owner->closing_ && !owner->exiting_)static_cast<BrowserContext*>(owner->context_.get())->downloads()->DeleteFile(std::move(target));
          },w,file));
    },weak,file),true,identity);
    style("remove");
  }
  if(service->files().empty()){row("empty",Text("download_no_files"));style("note");}
  if(pages>1) {
    auto page=[&](int direction) {
      row(direction<0?"previous":"next",Text(direction<0?"previous":"next"),
          base::BindRepeating([](base::WeakPtr<Window> w,int direction){if(w){w->downloads_page_+=direction;w->RebuildPanel();}},weak,direction),
          false,{},direction<0?downloads_page_>0:downloads_page_+1<pages);
      style("pager");
    };
    // Page number first: beside the x buttons it takes its own line and
    // previous/next share the next one.
    row("page",base::NumberToString16(downloads_page_+1)+u" / "+base::NumberToString16(pages));style("pager");
    page(-1);page(1);
  }
  section("download_location");
  row("directory",base::UTF8ToUTF16(std::string_view(downloads::kDirectory)));style("info");
  row("refresh",Text("reload"),base::BindRepeating([](base::WeakPtr<Window> w){
    if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->RefreshFiles();
  },weak));
  style("action");
  return rows;
}
} // namespace pen

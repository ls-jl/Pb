// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_window.h"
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
  std::vector<InternalPageRow> rows;
  auto* service=static_cast<BrowserContext*>(context_.get())->downloads();
  const auto weak=weak_factory_.GetWeakPtr();
  auto row=[&](std::string id,std::u16string text,base::RepeatingClosure action={},bool danger=false,std::string key={},bool enabled=true) {
    rows.push_back({std::move(text),std::move(action),danger,enabled,{},std::move(id),std::move(key)});
  };
  row("directory",base::UTF8ToUTF16(std::string_view(downloads::kDirectory)));
  row("refresh",Text("reload"),base::BindRepeating([](base::WeakPtr<Window> w){
    if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->RefreshFiles();
  },weak));
  if(!service->ready())row("initializing",Text(service->error().empty()?"busy":service->error().c_str()));
  else if(!service->error().empty())row("error",Text(service->error().c_str()));
  row("tasks",Text("download_tasks"));
  row("forget",Text("download_forget_finished"),base::BindRepeating([](base::WeakPtr<Window> w){
    if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->ForgetFinished();
  },weak));
  const size_t task_count=std::count_if(service->rows().begin(),service->rows().end(),[](const auto& item){return item.state!="complete";});
  const size_t pages=std::max<size_t>(1,(std::max(task_count,service->files().size())+49)/50);
  downloads_page_=std::min(downloads_page_,pages-1);
  size_t count=0;
  for(const auto& item:service->rows()) {
    if(item.state=="complete")continue;
    const auto index=count++;if(index<downloads_page_*50 || index>=(downloads_page_+1)*50)continue;
    const auto id=item.id;
    const auto status=Text(("download_"+item.state).c_str());
    auto label=base::UTF8ToUTF16(item.name)+u"\n"+status+u"  "+Bytes(item.received);
    if(item.total>0)label+=u" / "+Bytes(item.total);
    if(item.speed>0)label+=u"  "+Bytes(item.speed)+u"/s";
    if(!item.error.empty())label+=u"\n"+Text(item.error.c_str());
    row("task:"+id,std::move(label));
    if(item.state=="downloading")row("pause:"+id,Text("download_pause"),base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
      if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->Pause(id);
    },weak,id));
    if(item.state=="paused" || item.state=="failed")row("resume:"+id,Text("download_resume"),base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
      if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->Resume(id);
    },weak,id),false,{},item.resumable);
    if(item.state!="cancelled")row("cancel:"+id,Text("cancel"),base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
      if(w && w->panel_==Panel::kDownloads)static_cast<BrowserContext*>(w->context_.get())->downloads()->Cancel(id);
    },weak,id));
  }
  row("files",Text("download_files"));
  count=0;
  for(const auto& file:service->files()) {
    const auto index=count++;if(index<downloads_page_*50 || index>=(downloads_page_+1)*50)continue;
    const auto identity=base::NumberToString(file.device)+":"+base::NumberToString(file.inode)+":"+file.name;
    row("file:"+identity,base::UTF8ToUTF16(file.name)+u"\n"+Bytes(file.size));
    row("delete:"+identity,Text("download_delete"),base::BindRepeating([](base::WeakPtr<Window> w,downloads::FileIdentity file){
      if(!w || w->panel_!=Panel::kDownloads || w->closing_ || w->exiting_)return;
      w->dialogs_->ShowNative(w->Text("download_delete"),w->Text("download_delete_confirm")+u"\n"+base::UTF8ToUTF16(file.name),
          base::BindOnce([](base::WeakPtr<Window> owner,downloads::FileIdentity target,bool yes){
            if(owner && yes && !owner->closing_ && !owner->exiting_)static_cast<BrowserContext*>(owner->context_.get())->downloads()->DeleteFile(std::move(target));
          },w,file));
    },weak,file),true,identity);
  }
  if(service->files().empty())row("empty",Text("empty"));
  row("page",base::NumberToString16(downloads_page_+1)+u" / "+base::NumberToString16(pages));
  for(int direction:{-1,1})row(direction<0?"previous":"next",Text(direction<0?"back":"forward"),
      base::BindRepeating([](base::WeakPtr<Window> w,int direction){if(w){w->downloads_page_+=direction;w->RebuildPanel();}},weak,direction),
      false,{},direction<0?downloads_page_>0:downloads_page_+1<pages);
  return rows;
}
} // namespace pen

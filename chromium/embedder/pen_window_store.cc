// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_window.h"
#include <algorithm>
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_downloads.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_web_dialog.h"
#include "base/functional/bind.h"
#include "base/strings/string_util.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "base/version.h"
#include "content/public/browser/render_frame_host.h"

namespace pen {
namespace {
bool StorePanel(Panel panel){return panel==Panel::kExtensionStore || panel==Panel::kStoreDetail || panel==Panel::kStoreSources;}
}
void Window::OpenExtensionStore(bool reload) {
  if(closing_ || exiting_ || pending_restart_)return;
  if(!catalog_) {
    const auto value=state_.profile.settings.find("extension_store_sources_v1");
    catalog_sources_=catalog::Sources(value==state_.profile.settings.end()?std::string():value->second);
    catalog_=std::make_unique<catalog::Catalog>(base::BindRepeating([](base::WeakPtr<Window> w){
      if(w && !w->closing_ && !w->exiting_ && StorePanel(w->panel_))w->RebuildPanel();
    },weak_factory_.GetWeakPtr()),static_cast<BrowserContext*>(context_.get())->proxy_config());
  }
  if(!catalog_sources_.empty())catalog_->Select(catalog_->source().root.is_valid()?catalog_->source():catalog_sources_.front(),reload);
  ShowPanel(Panel::kExtensionStore);
  RefreshExtensions();
}
bool Window::OpenStoreAddress(const GURL& url) {
  if(url==GURL("chromium://extensions/store/")){OpenExtensionStore();return true;}
  if(url==GURL("chromium://extensions/store/sources")) {
    if(!catalog_)OpenExtensionStore();ShowPanel(Panel::kStoreSources);return true;
  }
  if(url.host()!="extensions" || !url.path().starts_with("/store/"))return false;
  const std::string tail(url.path().substr(7));
  if(url.has_query() || url.has_ref() || url.has_username() || url.has_password() || url.has_port() ||
      tail.size()!=97 || tail[64]!='/' || tail.substr(0,64).find_first_not_of("0123456789abcdef")!=std::string::npos ||
      tail.substr(65).find_first_not_of("abcdefghijklmnop")!=std::string::npos)return false;
  OpenStoreDetail(tail.substr(0,64),tail.substr(65));return true;
}
void Window::OpenStoreDetail(std::string source,std::string id) {
  if(!catalog_)OpenExtensionStore();
  const auto found=std::find_if(catalog_sources_.begin(),catalog_sources_.end(),[&](const auto& item){return item.id==source;});
  if(found==catalog_sources_.end()){ShowPanel(Panel::kInternalError);return;}
  catalog_->Select(*found);selected_extension_=source+"/"+id;
  ShowPanel(Panel::kStoreDetail);catalog_->Open(std::move(id));
}
void Window::EditStoreSource(std::string old) {
  if(catalog_sources_saving_)return;
  catalog_edit_root_=old;BeginEdit("store_source",std::move(old));
}
void Window::ConfirmStoreSource(std::string text) {
  const auto root=catalog::SourceRoot(text);
  if(!root.is_valid()){status_=Text("store_invalid_source");RebuildPanel();return;}
  auto sources=catalog_sources_;
  std::erase_if(sources,[&](const auto& entry){return entry.root.spec()==catalog_edit_root_;});
  if(sources.size()>=32 || std::ranges::any_of(sources,[&](const auto& entry){return entry.root==root;})) {
    status_=Text("store_invalid_source");RebuildPanel();return;
  }
  sources.push_back(catalog::MakeSource(root));BackPanel();
  if(root.SchemeIs("http")) {
    const auto epoch=panel_epoch_;
    dialogs_->ShowNative(Text("store_http_title"),Text("store_http_warning")+u"\n"+base::UTF8ToUTF16(root.spec()),
        base::BindOnce([](base::WeakPtr<Window> w,uint64_t epoch,std::vector<catalog::Source> sources,bool yes){
          if(w && yes && w->AcceptPanelReply(epoch))w->SaveStoreSources(std::move(sources));
        },weak_factory_.GetWeakPtr(),epoch,std::move(sources)));
  } else SaveStoreSources(std::move(sources));
}
void Window::SaveStoreSources(std::vector<catalog::Source> sources) {
  if(closing_ || exiting_ || catalog_sources_saving_)return;
  const auto encoded=catalog::EncodeSources(sources);if(encoded.empty())return;
  catalog_sources_saving_=true;RebuildPanel();
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,std::string value){
    return store->SetSetting(profile,"extension_store_sources_v1",value);
  },store_,state_.profile.id,encoded),base::BindOnce([](base::WeakPtr<Window> w,std::vector<catalog::Source> sources,std::string encoded,bool ok){
    if(!w || w->closing_ || w->exiting_)return;w->catalog_sources_saving_=false;
    if(!ok){w->status_=w->Text("failed");w->RebuildPanel();return;}
    w->catalog_sources_=std::move(sources);w->state_.profile.settings["extension_store_sources_v1"]=encoded;
    if(w->catalog_ && !std::ranges::any_of(w->catalog_sources_,[&](const auto& entry){return entry.id==w->catalog_->source().id;})) {
      if(!w->catalog_sources_.empty())w->catalog_->Select(w->catalog_sources_.front());
      else {w->catalog_->Stop();w->catalog_.reset();}
    }
    if(StorePanel(w->panel_))w->RebuildPanel();
  },weak_factory_.GetWeakPtr(),std::move(sources),encoded));
}
std::vector<InternalPageRow> Window::BuildStoreRows() {
  std::vector<InternalPageRow> rows;
  const auto weak=weak_factory_.GetWeakPtr();
  auto row=[&](std::string id,std::u16string label,base::RepeatingClosure action={},GURL destination={},bool enabled=true){
    rows.push_back({std::move(label),std::move(action),false,enabled,std::move(destination),std::move(id)});
  };
  auto link=[&](std::string id,std::u16string label,GURL url) {
    row(std::move(id),std::move(label),base::BindRepeating([](base::WeakPtr<Window> w,GURL url){if(w)w->OpenInternalAddress(url);},weak,url),url);
  };
  if(panel_==Panel::kStoreSources) {
    row("add",Text("store_add_source"),base::BindRepeating(&Window::EditStoreSource,weak,std::string()),{},!catalog_sources_saving_);
    for(const auto& source:catalog_sources_) {
      row(source.id,base::UTF8ToUTF16(source.root.spec()),base::BindRepeating([](base::WeakPtr<Window> w,catalog::Source source){
        if(!w || w->catalog_sources_saving_)return;
        if(!w->catalog_)w->OpenExtensionStore();
        w->catalog_page_=0;w->catalog_->Select(std::move(source));w->OpenExtensionStore();
      },weak,source),{},!catalog_sources_saving_);
      row(source.id+":edit",Text("edit"),base::BindRepeating(&Window::EditStoreSource,weak,source.root.spec()),{},!catalog_sources_saving_);
      row(source.id+":delete",Text("delete"),base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
        if(!w || w->catalog_sources_saving_)return;const auto epoch=w->panel_epoch_;
        w->dialogs_->ShowNative(w->Text("store_remove_source"),w->Text("store_remove_notice"),
            base::BindOnce([](base::WeakPtr<Window> owner,uint64_t epoch,std::string id,bool yes){
              if(!owner || !yes || !owner->AcceptPanelReply(epoch))return;
              auto next=owner->catalog_sources_;std::erase_if(next,[&](const auto& item){return item.id==id;});owner->SaveStoreSources(std::move(next));
            },w,epoch,id));
      },weak,source.id),{},!catalog_sources_saving_);
    }
    if(catalog_sources_.empty())row("empty",Text("store_no_sources"));
    return rows;
  }
  link("sources",Text("store_sources"),GURL("chromium://extensions/store/sources"));
  if(!catalog_){row("empty",Text("store_no_sources"));return rows;}
  if(panel_==Panel::kStoreDetail && selected_extension_.size()==97 &&
      (catalog_->source().id!=selected_extension_.substr(0,64) || catalog_->selected()!=selected_extension_.substr(65))) {
    const auto source=std::find_if(catalog_sources_.begin(),catalog_sources_.end(),[&](const auto& entry){return entry.id==selected_extension_.substr(0,64);});
    if(source==catalog_sources_.end()){row("missing",Text("store_not_found"));return rows;}
    catalog_->Select(*source);catalog_->Open(selected_extension_.substr(65));
  }
  row("source",base::UTF8ToUTF16(catalog_->source().root.spec()));
  row("refresh",Text("reload"),base::BindRepeating([](base::WeakPtr<Window> w){
    if(!w || !w->catalog_)return;
    if(w->panel_==Panel::kStoreDetail)w->catalog_->Select(w->catalog_->source(),true);else w->OpenExtensionStore(true);
  },weak),{},!catalog_->busy());
  if(catalog_->busy())row("loading",Text("busy"));
  if(!catalog_->error().empty())row("error",Text(catalog_->error().c_str()));
  std::vector<GURL> pictures;
  auto art=[&](const GURL& url,bool gallery){
    pictures.push_back(url);auto image=catalog_->Image(url);
    rows.back().image=std::move(image.bytes);rows.back().image_mime=std::move(image.mime);rows.back().gallery=gallery;
    rows.back().image_key=std::move(image.key);
  };
  if(panel_==Panel::kStoreDetail) {
    if(!catalog_->detail())return rows;
    const auto& detail=*catalog_->detail();
    auto entry=catalog_->index()?std::find_if(catalog_->index()->entries.begin(),catalog_->index()->entries.end(),[&](const auto& e){return e.id==detail.id;}):std::vector<catalog::Entry>::const_iterator();
    if(catalog_->index() && entry!=catalog_->index()->entries.end()) {row("name",base::UTF8ToUTF16(entry->name)+u"  "+base::UTF8ToUTF16(detail.version));art(entry->icon,false);}
    row("description",base::UTF8ToUTF16(detail.description));
    const auto installed=std::find_if(extension_entries_.begin(),extension_entries_.end(),[&](const auto& e){return e.id==detail.id;});
    const bool exists=installed!=extension_entries_.end();
    const bool bound=!exists || installed->store_source==catalog_->source().root.spec();
    const bool newer=!exists || base::Version(detail.version)>base::Version(installed->version);
    row("install",Text(!bound?"store_source_conflict":!newer?"store_installed":exists?"store_update":"store_install"),
        base::BindRepeating(&Window::DownloadStorePackage,weak),{},bound && newer && !extension_operation_pending_ &&
        !catalog_->busy() && catalog_->error().empty());
    rows.back().action_key=catalog_->source().id+":"+detail.id+":"+detail.version+":"+detail.sha256;
    row("size",base::NumberToString16(detail.size)+u" B");
    size_t index=0;for(const auto& image:detail.screenshots) {row("screenshot:"+base::NumberToString(index++),base::UTF8ToUTF16(image.description));art(image.url,true);}
  } else {
    row("search",Text("store_search")+(catalog_query_.empty()?std::u16string():u": "+base::UTF8ToUTF16(catalog_query_)),
        base::BindRepeating([](base::WeakPtr<Window> w){if(w)w->BeginEdit("store_search",w->catalog_query_);},weak));
    if(catalog_->index()) {
      std::vector<const catalog::Entry*> filtered;const auto query=base::ToLowerASCII(catalog_query_);
      for(const auto& entry:catalog_->index()->entries)if(query.empty() || base::ToLowerASCII(entry.name).find(query)!=std::string::npos)filtered.push_back(&entry);
      const size_t pages=std::max<size_t>(1,(filtered.size()+7)/8);catalog_page_=std::min(catalog_page_,pages-1);
      for(size_t i=catalog_page_*8;i<std::min(filtered.size(),(catalog_page_+1)*8);++i) {
        const auto& entry=*filtered[i];
        const auto installed=std::find_if(extension_entries_.begin(),extension_entries_.end(),[&](const auto& e){return e.id==entry.id;});
        auto label=base::UTF8ToUTF16(entry.name)+u"  "+base::UTF8ToUTF16(entry.version)+u"\n"+base::UTF8ToUTF16(entry.summary);
        if(installed!=extension_entries_.end())label+=u"\n"+Text(installed->store_source!=catalog_->source().root.spec()?"store_source_conflict":
            base::Version(entry.version)>base::Version(installed->version)?"store_update_available":"store_installed");
        link(entry.id,std::move(label),GURL("chromium://extensions/store/"+catalog_->source().id+"/"+entry.id));art(entry.icon,false);
      }
      row("pagination",base::NumberToString16(catalog_page_+1)+u" / "+base::NumberToString16(pages));
      for(int direction:{-1,1})row(direction<0?"previous":"next",Text(direction<0?"back":"forward"),
          base::BindRepeating([](base::WeakPtr<Window> w,int direction){if(w){w->catalog_page_+=direction;w->RebuildPanel();}},weak,direction),{},
          direction<0?catalog_page_>0:catalog_page_+1<pages);
      if(filtered.empty())row("empty",Text("empty"));
    }
  }
  if(!pictures.empty()) {
    row("retry-images",Text("store_retry_images"),base::BindRepeating([](base::WeakPtr<Window> w,std::vector<GURL> urls){
      if(w && w->catalog_)w->catalog_->Images(urls,true);
    },weak,pictures));
    catalog_->Images(pictures);
  }
  return rows;
}
void Window::DownloadStorePackage() {
  if(!catalog_ || !catalog_->detail() || catalog_->busy() || !catalog_->error().empty() ||
      panel_!=Panel::kStoreDetail || closing_ || exiting_ || extension_operation_pending_)return;
  const auto package=*catalog_->detail();const auto root=catalog_->source().root;
  const auto epoch=panel_epoch_;const auto document=internal_contents_->GetPrimaryMainFrame()->GetWeakDocumentPtr();
  auto* downloads=static_cast<BrowserContext*>(context_.get())->downloads();
  downloads->DownloadStore(document,root,package,base::BindOnce([](base::WeakPtr<Window> w,uint64_t epoch,
      content::WeakDocumentPtr document,GURL root,catalog::Detail package,std::string path,std::string error){
    if(!w || !w->AcceptPanelReply(epoch) || !document.AsRenderFrameHostIfValid() || w->panel_!=Panel::kStoreDetail)return;
    if(path.empty()){w->status_=w->Text(error.empty()?"failed":error.c_str());w->RebuildPanel();return;}
    const auto installed=std::find_if(w->extension_entries_.begin(),w->extension_entries_.end(),[&](const auto& e){return e.id==package.id;});
    w->extension_update_target_=installed==w->extension_entries_.end()?std::string():package.id;
    w->ShowPanel(Panel::kExtensionInstall);
    w->PrepareLocalExtensionInstall(std::move(path),extensions::StorePackageIdentity{root.spec(),package.id,package.version,package.sha256,package.size});
  },weak_factory_.GetWeakPtr(),epoch,document,root,package));
}
} // namespace pen

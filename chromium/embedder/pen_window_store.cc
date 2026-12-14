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
  if(url==GURL("pb://extensions/store/")){OpenExtensionStore();return true;}
  if(url==GURL("pb://extensions/store/sources")) {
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
  // Store pages put what the user came for first: search and the catalogue
  // (or the package and its install button); source, reload and retries
  // follow at the bottom. Actions and their guards are unchanged.
  std::vector<InternalPageRow> rows;
  const auto weak=weak_factory_.GetWeakPtr();
  auto row=[&](std::string id,std::u16string label,base::RepeatingClosure action={},GURL destination={},bool enabled=true){
    rows.push_back({std::move(label),std::move(action),false,enabled,std::move(destination),std::move(id)});
  };
  auto style=[&](const char* kind,std::u16string detail={},std::u16string value={},bool checked=false) {
    auto& last=rows.back();last.kind=kind;last.detail=std::move(detail);last.value=std::move(value);last.checked=checked;
  };
  auto section=[&](const char* label) {
    row(std::string("section:")+label,Text(label));style("section");
  };
  auto link=[&](std::string id,std::u16string label,GURL url) {
    row(std::move(id),std::move(label),base::BindRepeating([](base::WeakPtr<Window> w,GURL url){if(w)w->OpenInternalAddress(url);},weak,url),url);
  };
  auto host=[](const GURL& root) {
    auto label = std::string(root.host());
    if (root.has_port()) { label += ':'; label += root.port(); }
    return base::UTF8ToUTF16(label);
  };
  if(panel_==Panel::kStoreSources) {
    // What a source is, then one site card per source (letter tile, full
    // root, "in use" / "unencrypted" marks; tap edits, x removes), then add.
    // Switching happens in the store. Ids and actions are unchanged.
    row("about",Text("store_sources_hint"));style("note");
    if(catalog_sources_saving_){row("saving",Text("busy"));style("loading");}
    if(!catalog_sources_.empty()) {
      row("section:list",Text("store_sources_section_list")+u" · "+
          base::NumberToString16(catalog_sources_.size())+u" / 32");
      style("section");
    }
    for(const auto& source:catalog_sources_) {
      const auto name=host(source.root);
      row(source.id,name,base::BindRepeating(&Window::EditStoreSource,weak,source.root.spec()),{},!catalog_sources_saving_);
      std::u16string detail=base::UTF8ToUTF16(source.root.spec());
      if(source.root.SchemeIs("http")) detail=Text("store_source_plain")+u" · "+detail;
      if(catalog_ && catalog_->source().id==source.id) detail=Text("store_source_current")+u" · "+detail;
      style("site",std::move(detail),SiteMark(name,source.root.host()),source.root.SchemeIs("http"));
      // The list position draws the site card with its tile (as bookmarks).
      rows.back().index=static_cast<int>(&source-catalog_sources_.data());
      row(source.id+":delete",Text("delete"),base::BindRepeating([](base::WeakPtr<Window> w,std::string id){
        if(!w || w->catalog_sources_saving_)return;const auto epoch=w->panel_epoch_;
        w->dialogs_->ShowNative(w->Text("store_remove_source"),w->Text("store_remove_notice"),
            base::BindOnce([](base::WeakPtr<Window> owner,uint64_t epoch,std::string id,bool yes){
              if(!owner || !yes || !owner->AcceptPanelReply(epoch))return;
              auto next=owner->catalog_sources_;std::erase_if(next,[&](const auto& item){return item.id==id;});owner->SaveStoreSources(std::move(next));
            },w,epoch,id));
      },weak,source.id),{},!catalog_sources_saving_);
      style("remove");
    }
    if(catalog_sources_.empty()){row("empty",Text("store_no_sources"));style("empty",Text("store_sources_empty_hint"));}
    const bool full=catalog_sources_.size()>=32;
    row("add",Text("store_add_source"),base::BindRepeating(&Window::EditStoreSource,weak,std::string()),{},
        !catalog_sources_saving_ && !full);
    style("primary",{},{},catalog_sources_saving_);
    if(full){row("full",Text("store_sources_full"));style("note");}
    return rows;
  }
  if(!catalog_) {
    row("empty",Text("store_no_sources"));style("note");
    link("sources",Text("store_add_source"),GURL("pb://extensions/store/sources"));style("link");
    return rows;
  }
  if(panel_==Panel::kStoreDetail && selected_extension_.size()==97 &&
      (catalog_->source().id!=selected_extension_.substr(0,64) || catalog_->selected()!=selected_extension_.substr(65))) {
    const auto source=std::find_if(catalog_sources_.begin(),catalog_sources_.end(),[&](const auto& entry){return entry.id==selected_extension_.substr(0,64);});
    if(source==catalog_sources_.end()){row("missing",Text("store_not_found"));style("alert");return rows;}
    catalog_->Select(*source);catalog_->Open(selected_extension_.substr(65));
  }
  std::vector<GURL> pictures;
  bool failed_pictures=false;
  auto art=[&](const GURL& url,bool gallery){
    pictures.push_back(url);auto image=catalog_->Image(url);
    failed_pictures|=catalog_->ImageFailed(url);
    rows.back().image=std::move(image.bytes);rows.back().image_mime=std::move(image.mime);rows.back().gallery=gallery;
    rows.back().image_key=std::move(image.key);
  };
  auto installed_state=[&](const std::string& id,const std::string& version) -> const char* {
    const auto installed=std::find_if(extension_entries_.begin(),extension_entries_.end(),[&](const auto& e){return e.id==id;});
    if(installed==extension_entries_.end())return nullptr;
    return installed->store_source!=catalog_->source().root.spec()?"store_source_conflict":
        base::Version(version)>base::Version(installed->version)?"store_update_available":"store_installed";
  };
  auto progress=[&]() {
    if(catalog_->busy()){row("loading",Text("loading"));style("loading");}
    if(!catalog_->error().empty()){row("error",Text(catalog_->error().c_str()));style("alert");}
  };
  if(panel_==Panel::kStoreDetail) {
    progress();
    if(catalog_->detail()) {
      const auto& detail=*catalog_->detail();
      auto entry=catalog_->index()?std::find_if(catalog_->index()->entries.begin(),catalog_->index()->entries.end(),[&](const auto& e){return e.id==detail.id;}):std::vector<catalog::Entry>::const_iterator();
      const bool listed=catalog_->index() && entry!=catalog_->index()->entries.end();
      // Size in the units people read: B, KB, or MB with one decimal.
      const int64_t bytes=std::max<int64_t>(0,detail.size);
      const int64_t tenths=(bytes*10+524288)/1048576;
      const auto size=bytes<1024?base::NumberToString16(bytes)+u" B":bytes<1048576?
          base::NumberToString16((bytes+512)/1024)+u" KB":
          base::NumberToString16(tenths/10)+u"."+base::NumberToString16(tenths%10)+u" MB";
      row("name",listed?base::UTF8ToUTF16(entry->name):base::UTF8ToUTF16(detail.id));
      style("app",Text("version")+u" "+base::UTF8ToUTF16(detail.version)+u" · "+size);
      if(listed)art(entry->icon,false);
      const auto installed=std::find_if(extension_entries_.begin(),extension_entries_.end(),[&](const auto& e){return e.id==detail.id;});
      const bool exists=installed!=extension_entries_.end();
      const bool bound=!exists || installed->store_source==catalog_->source().root.spec();
      const bool newer=!exists || base::Version(detail.version)>base::Version(installed->version);
      row("install",Text(!bound?"store_source_conflict":!newer?"store_installed":exists?"store_update":"store_install"),
          base::BindRepeating(&Window::DownloadStorePackage,weak),{},bound && newer && !extension_operation_pending_ &&
          !catalog_->busy() && catalog_->error().empty());
      style("primary",{},{},extension_operation_pending_);
      rows.back().action_key=catalog_->source().id+":"+detail.id+":"+detail.version+":"+detail.sha256;
      if(!detail.description.empty()){row("description",base::UTF8ToUTF16(detail.description));style("note");}
      if(!detail.screenshots.empty())section("store_screenshots");
      size_t index=0;
      for(const auto& image:detail.screenshots) {
        row("screenshot:"+base::NumberToString(index++),base::UTF8ToUTF16(image.description));style("shot");art(image.url,true);
      }
    }
  } else {
    row("search",catalog_query_.empty()?Text("store_search"):base::UTF8ToUTF16(catalog_query_),
        base::BindRepeating([](base::WeakPtr<Window> w){if(w)w->BeginEdit("store_search",w->catalog_query_);},weak));
    style("search",{},{},!catalog_query_.empty());
    progress();
    if(catalog_->index()) {
      std::vector<const catalog::Entry*> filtered;const auto query=base::ToLowerASCII(catalog_query_);
      for(const auto& entry:catalog_->index()->entries)if(query.empty() || base::ToLowerASCII(entry.name).find(query)!=std::string::npos)filtered.push_back(&entry);
      const size_t pages=std::max<size_t>(1,(filtered.size()+7)/8);catalog_page_=std::min(catalog_page_,pages-1);
      for(size_t i=catalog_page_*8;i<std::min(filtered.size(),(catalog_page_+1)*8);++i) {
        const auto& entry=*filtered[i];
        link(entry.id,base::UTF8ToUTF16(entry.name),GURL("pb://extensions/store/"+catalog_->source().id+"/"+entry.id));
        // Trailing badge: the install state when there is one, else the version.
        const char* state=installed_state(entry.id,entry.version);
        style("app",base::UTF8ToUTF16(entry.summary),state?Text(state):base::UTF8ToUTF16(entry.version),state!=nullptr);
        art(entry.icon,false);
      }
      if(filtered.empty()){row("empty",Text(query.empty()?"empty":"store_no_results"));style("note");}
      if(pages>1) {
        auto page=[&](int direction,bool enabled) {
          row(direction<0?"previous":"next",Text(direction<0?"previous":"next"),
              base::BindRepeating([](base::WeakPtr<Window> w,int direction){if(w){w->catalog_page_+=direction;w->RebuildPanel();}},weak,direction),{},enabled);
          style("pager");
        };
        page(-1,catalog_page_>0);
        row("pagination",base::NumberToString16(catalog_page_+1)+u" / "+base::NumberToString16(pages));style("pager");
        page(1,catalog_page_+1<pages);
      }
    }
  }
  if(failed_pictures) {
    row("retry-images",Text("store_retry_images"),base::BindRepeating([](base::WeakPtr<Window> w,std::vector<GURL> urls){
      if(w && w->catalog_)w->catalog_->Images(urls,true);
    },weak,pictures));
    style("action");
  }
  if(!pictures.empty())catalog_->Images(pictures);
  // Source: switch between sources (the catalogue) or name the one this
  // package comes from (detail), manage them, reload.
  section("store_source_section");
  if(panel_==Panel::kStoreDetail){row("source",host(catalog_->source().root));style("info");}
  else for(const auto& source:catalog_sources_) {
    row("use:"+source.id,host(source.root),base::BindRepeating([](base::WeakPtr<Window> w,catalog::Source source){
      if(!w || w->catalog_sources_saving_)return;
      if(!w->catalog_)w->OpenExtensionStore();
      w->catalog_page_=0;w->catalog_->Select(std::move(source));w->OpenExtensionStore();
    },weak,source),{},!catalog_sources_saving_);
    style("option",{},{},source.id==catalog_->source().id);
  }
  link("sources",Text("store_sources"),GURL("pb://extensions/store/sources"));style("link");
  row("refresh",Text("reload"),base::BindRepeating([](base::WeakPtr<Window> w){
    if(!w || !w->catalog_)return;
    if(w->panel_==Panel::kStoreDetail)w->catalog_->Select(w->catalog_->source(),true);else w->OpenExtensionStore(true);
  },weak),{},!catalog_->busy());
  style("action");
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

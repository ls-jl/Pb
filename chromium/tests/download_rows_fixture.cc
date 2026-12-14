// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Host fixture for the production Window::BuildDownloadRows (and its Bytes
// helper): the download service, Views and Content are mocked.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace base {
template<class T>struct WeakPtr {
  T* p=nullptr;explicit operator bool()const{return p!=nullptr;}
  T* operator->()const{return p;}T& operator*()const{return *p;}
};
template<class T>struct WeakPtrFactory {T* owner;WeakPtr<T> GetWeakPtr(){return {owner};}};
using RepeatingClosure=std::function<void()>;
template<class F,class... A>RepeatingClosure BindRepeating(F f,A... a){
  return [=]() mutable {std::invoke(f,a...);};
}
template<class F,class... A>auto BindOnce(F f,A... a){
  return [=](auto... rest) mutable {std::invoke(f,a...,rest...);};
}
inline std::u16string UTF8ToUTF16(std::string_view s){return {s.begin(),s.end()};}
inline std::string NumberToString(uint64_t v){return std::to_string(v);}
inline std::u16string NumberToString16(long long v){return UTF8ToUTF16(std::to_string(v));}
}  // namespace base

struct GURL {};
struct InternalPageRow {
  std::u16string text;base::RepeatingClosure action;bool danger=false;bool enabled=true;
  GURL destination={};std::string id={};std::string action_key={};
  std::string kind={};std::u16string detail={};std::u16string value={};bool checked=false;
};
namespace downloads {
inline constexpr char kDirectory[]="/mnt/UDISK/Download";
struct FileIdentity {std::string name;uint64_t device=0,inode=0;int64_t size=0,modified=0;};
}
struct DownloadRow {
  std::string id,name,origin,state,error;
  int64_t received=0,total=0,speed=0;
  bool resumable=false;
  uint64_t operation=0;
};
struct Downloads {
  std::vector<DownloadRow> rows_;std::vector<downloads::FileIdentity> files_;
  bool ready_=true;std::string error_;
  bool can_forget=false;
  std::vector<std::string> calls;
  const std::vector<DownloadRow>& rows()const{return rows_;}
  const std::vector<downloads::FileIdentity>& files()const{return files_;}
  bool ready()const{return ready_;}
  const std::string& error()const{return error_;}
  void Pause(const std::string& id){calls.push_back("pause:"+id);}
  void Resume(const std::string& id){calls.push_back("resume:"+id);}
  void Cancel(const std::string& id,uint64_t operation){calls.push_back("cancel:"+id+":"+std::to_string(operation));}
  bool CanForgetFinished()const{return can_forget;}
  void ForgetFinished(){calls.push_back("forget");}
  void RefreshFiles(){calls.push_back("refresh");}
  void DeleteFile(downloads::FileIdentity file){calls.push_back("delete:"+file.name);}
};
struct BrowserContext {Downloads service;Downloads* downloads(){return &service;}};
enum class Panel {kNone,kDownloads};
struct Dialogs {
  std::function<void(bool)> reply;
  template<class C>void ShowNative(std::u16string,std::u16string,C callback){reply=callback;}
};
struct Window {
  Panel panel_=Panel::kDownloads;
  std::unique_ptr<BrowserContext> context_=std::make_unique<BrowserContext>();
  size_t downloads_page_=0;
  bool closing_=false,exiting_=false;
  Dialogs dialog;Dialogs* dialogs_=&dialog;
  unsigned rebuilds=0;
  base::WeakPtrFactory<Window> weak_factory_{this};
  std::u16string Text(const char* key)const{return base::UTF8ToUTF16(key);}
  void RebuildPanel(){++rebuilds;}
  std::vector<InternalPageRow> BuildDownloadRows();
};
#include "download_rows_method.inc"

namespace {
std::vector<std::string> Kinds(const std::vector<InternalPageRow>& rows){
  std::vector<std::string> out;for(const auto& r:rows)out.push_back(r.kind);return out;
}
const InternalPageRow* Find(const std::vector<InternalPageRow>& rows,const std::string& id){
  for(const auto& r:rows)
    if(r.id==id)return &r;
  return nullptr;
}
}  // namespace

int main(){
  {
    // Tasks then files then the folder; each task a card with its status,
    // progress percentage and tap action, each file a card with a delete x.
    Window w;auto& s=w.context_->service;s.can_forget=true;
    s.rows_={{"a","dict.pdf","","downloading","",40<<20,100<<20,1<<20,true,9},
             {"b","unit.mp3","","paused","",1<<20,4<<20,0,true},
             {"c","cet6.zip","","failed","download_interrupted",2048,0,0,false},
             {"d","readme.txt","","queued","",0,0,0,false},
             {"e","old.apk","","complete","",5,5,0,false},
             {"f","gone.bin","","cancelled","",0,0,0,false}};
    s.files_={{"one.pdf",1,2,3<<20,0},{"two.md",1,3,4200,0}};
    auto rows=w.BuildDownloadRows();
    const std::vector<std::string> expected{"section","task","remove","task","remove","task","remove","task","remove",
        "task","action","section","action","remove","action","remove","section","info","action"};
    assert(Kinds(rows)==expected);
    const auto* a=Find(rows,"task:a");
    assert(a->text==u"dict.pdf" && a->detail==u"download_downloading · 40 MiB / 100 MiB · 1 MiB/s");
    assert(a->value==u"40" && !a->checked && a->enabled && a->action_key=="downloading");
    const auto* b=Find(rows,"task:b");assert(b->value==u"25" && b->checked && b->enabled);
    const auto* c=Find(rows,"task:c");
    assert(c->value.empty() && c->checked && !c->enabled && c->detail==u"download_failed · 2 KiB\ndownload_interrupted");
    const auto* d=Find(rows,"task:d");assert(!d->action && d->enabled);
    assert(!Find(rows,"task:e") && Find(rows,"task:f") && !Find(rows,"cancel:f"));
    assert(Find(rows,"file:1:2:one.pdf")->detail==u"3 MiB" && Find(rows,"delete:1:2:one.pdf")->danger);
    assert(!Find(rows,"previous") && !Find(rows,"page"));
    a->action();b->action();Find(rows,"cancel:a")->action();Find(rows,"forget")->action();Find(rows,"refresh")->action();
    assert(Find(rows,"cancel:a")->action_key=="9");
    assert((s.calls==std::vector<std::string>{"pause:a","resume:b","cancel:a:9","forget","refresh"}));
    // Delete asks first; only a yes deletes.
    Find(rows,"delete:1:3:two.md")->action();w.dialog.reply(false);assert(s.calls.size()==5);
    Find(rows,"delete:1:3:two.md")->action();w.dialog.reply(true);assert(s.calls.back()=="delete:two.md");
    // Actions are ignored once the page is gone.
    w.panel_=Panel::kNone;a->action();assert(s.calls.size()==6);
  }
  {
    // Nothing yet: no task section or clear row, an empty note, the folder.
    Window w;auto rows=w.BuildDownloadRows();
    assert(Kinds(rows)==(std::vector<std::string>{"section","note","section","info","action"}));
    assert(rows[1].text==u"download_no_files");
    // Starting up shows a spinner; a startup or later error an alert.
    w.context_->service.ready_=false;rows=w.BuildDownloadRows();assert(rows[0].kind=="loading");
    w.context_->service.error_="download_directory_changed";rows=w.BuildDownloadRows();
    assert(rows[0].kind=="alert" && rows[0].text==u"download_directory_changed");
    w.context_->service.ready_=true;rows=w.BuildDownloadRows();assert(rows[0].kind=="alert");
  }
  {
    // Only a completed record: the clear row without task cards.
    Window w;w.context_->service.rows_={{"e","old.apk","","complete","",5,5,0,false}};
    w.context_->service.can_forget=true;
    auto rows=w.BuildDownloadRows();
    assert(rows[0].kind=="section" && rows[1].id=="forget" && rows[2].kind=="section");
  }
  {
    // A failed task retaining its partial file cannot be forgotten.
    Window w;auto& s=w.context_->service;
    s.rows_={{"f","dict.zip","","failed","download_interrupted",10,100,0,true}};
    auto rows=w.BuildDownloadRows();
    assert(Find(rows,"task:f")->enabled && !Find(rows,"forget"));
    s.can_forget=true;rows=w.BuildDownloadRows();assert(Find(rows,"forget"));
  }
  {
    // Over 50 files: the page number, then previous and next.
    Window w;for(int i=0;i<120;++i)w.context_->service.files_.push_back({"f"+std::to_string(i),1,uint64_t(i),10,0});
    auto rows=w.BuildDownloadRows();
    assert(std::count_if(rows.begin(),rows.end(),[](const auto& r){return r.id.starts_with("file:");})==50);
    const auto page=std::find_if(rows.begin(),rows.end(),[](const auto& r){return r.id=="page";});
    assert(page!=rows.end() && page->text==u"1 / 3" && page[1].id=="previous" && page[2].id=="next");
    assert(!page[1].enabled && page[2].enabled);
    page[2].action();assert(w.downloads_page_==1 && w.rebuilds==1);
    rows=w.BuildDownloadRows();assert(Find(rows,"file:1:50:f50") && Find(rows,"page")->text==u"2 / 3");
    w.downloads_page_=9;rows=w.BuildDownloadRows();assert(w.downloads_page_==2 && !Find(rows,"next")->enabled);
  }
  std::cout<<"Download rows: tasks, files, paging, errors and confirmations use the production builder\n";
  return 0;
}

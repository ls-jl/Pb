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
// Host fixture for the production Window::BuildStoreRows: Views, Content and
// the network catalogue are mocked; row order, kinds, guards and actions are
// the real method's.
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <vector>
#include "pen_ui_model.h"
using pen::SiteMark;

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
inline std::u16string UTF8ToUTF16(const std::string& s){return {s.begin(),s.end()};}
inline std::string ToLowerASCII(std::string s){for(auto& c:s)if(c>='A'&&c<='Z')c=c-'A'+'a';return s;}
inline std::string NumberToString(size_t v){return std::to_string(v);}
inline std::u16string NumberToString16(long long v){return UTF8ToUTF16(std::to_string(v));}
struct Version {
  std::vector<int> parts;
  explicit Version(const std::string& s){size_t i=0;while(i<=s.size()){size_t j=s.find('.',i);if(j==std::string::npos)j=s.size();
    parts.push_back(std::stoi(s.substr(i,j-i)));i=j+1;}}
  bool operator>(const Version& o)const{return parts>o.parts;}
};
}  // namespace base

struct GURL {
  std::string value;
  GURL()=default;explicit GURL(std::string v):value(std::move(v)){}
  const std::string& spec()const{return value;}
  bool is_valid()const{return !value.empty();}
  bool SchemeIs(std::string_view scheme)const{return value.starts_with(std::string(scheme)+"://");}
  std::string_view authority()const{auto s=std::string_view(value).substr(value.find("://")+3);return s.substr(0,s.find('/'));}
  std::string_view host()const{auto s=authority();return s.substr(0,s.find(':'));}
  bool has_port()const{return authority().find(':')!=std::string_view::npos;}
  std::string_view port()const{auto s=authority();return has_port()?s.substr(s.find(':')+1):std::string_view();}
  bool operator==(const GURL&)const=default;
};

struct InternalPageRow {
  std::u16string text;base::RepeatingClosure action;bool danger=false;bool enabled=true;
  GURL destination={};std::string id={};std::string action_key={};
  std::shared_ptr<std::string> image={};std::string image_mime={};bool gallery=false;std::string image_key={};
  std::string kind={};std::u16string detail={};std::u16string value={};bool checked=false;int index=-1;
};

namespace catalog {
struct Entry {std::string id,name,summary,version;GURL icon,detail;};
struct Index {std::string name;std::vector<Entry> entries;};
struct Image {GURL url;std::string description;};
struct Detail {std::string id,version,description,format,sha256;std::vector<Image> screenshots;GURL package;int64_t size=0;};
struct Source {std::string id;GURL root;};
struct Artwork {std::shared_ptr<std::string> bytes;std::string mime,key;};
struct Catalog {
  Source source_;std::optional<Index> index_;std::optional<Detail> detail_;std::string selected_,error_;
  bool busy_=false;std::set<std::string> failed;unsigned image_requests=0,retries=0,selects=0;
  const Source& source()const{return source_;}
  const std::optional<Index>& index()const{return index_;}
  const std::optional<Detail>& detail()const{return detail_;}
  const std::string& selected()const{return selected_;}
  const std::string& error()const{return error_;}
  bool busy()const{return busy_;}
  Artwork Image(const GURL& url)const{
    if(failed.contains(url.spec()))return {};
    return {std::make_shared<std::string>("png"),"image/png",std::string(64,'a')};
  }
  bool ImageFailed(const GURL& url)const{return failed.contains(url.spec());}
  void Images(const std::vector<GURL>&,bool retry=false){++image_requests;retries+=retry;}
  void Select(Source source,bool=false){source_=std::move(source);++selects;}
  void Open(std::string id){selected_=std::move(id);}
};
}  // namespace catalog

enum class Panel {kExtensionStore,kStoreDetail,kStoreSources};
struct Dialogs {unsigned shown=0;template<class C>void ShowNative(std::u16string,std::u16string,C){++shown;}};
struct ExtensionEntry {std::string id,version,store_source;};

struct Window {
  Panel panel_=Panel::kExtensionStore;
  std::unique_ptr<catalog::Catalog> catalog_;
  std::vector<catalog::Source> catalog_sources_;
  bool catalog_sources_saving_=false,extension_operation_pending_=false;
  std::string catalog_query_,selected_extension_,edited,opened_store;
  size_t catalog_page_=0;
  uint64_t panel_epoch_=1;
  std::vector<ExtensionEntry> extension_entries_;
  Dialogs dialog;Dialogs* dialogs_=&dialog;
  unsigned rebuilds=0,downloads=0,stores=0;
  GURL opened;
  base::WeakPtrFactory<Window> weak_factory_{this};
  std::u16string Text(const char* key)const{return base::UTF8ToUTF16(key);}
  void EditStoreSource(std::string old){edited="source:"+old;}
  void BeginEdit(std::string key,std::string value){edited=key+":"+value;}
  bool OpenInternalAddress(const GURL& url){opened=url;return true;}
  void RebuildPanel(){++rebuilds;}
  void OpenExtensionStore(bool=false){++stores;}
  void DownloadStorePackage(){++downloads;}
  void SaveStoreSources(std::vector<catalog::Source>){}
  bool AcceptPanelReply(uint64_t epoch){return epoch==panel_epoch_;}
  std::vector<InternalPageRow> BuildStoreRows();
};
using base::UTF8ToUTF16;
#include "store_rows_method.inc"

namespace {
std::vector<std::string> Kinds(const std::vector<InternalPageRow>& rows){
  std::vector<std::string> out;for(const auto& r:rows)out.push_back(r.kind);return out;
}
const InternalPageRow* Find(const std::vector<InternalPageRow>& rows,const std::string& id){
  for(const auto& r:rows)
    if(r.id==id)return &r;
  return nullptr;
}
Window Store(size_t entries){
  Window w;
  w.catalog_sources_={{"one",GURL("https://ext.example.org/pen/")},{"two",GURL("https://mirror.example.cn:8443/store/")}};
  w.catalog_=std::make_unique<catalog::Catalog>();w.catalog_->source_=w.catalog_sources_[0];
  w.catalog_->index_=catalog::Index{};
  for(size_t i=0;i<entries;++i)w.catalog_->index_->entries.push_back({"e"+std::to_string(i),i==0?"Dict":"Item "+std::to_string(i),
      "summary","1.2.0",GURL("https://ext.example.org/pen/icon"+std::to_string(i)+".png"),{}});
  return w;
}
}  // namespace

int main(){
  {
    // Catalogue: search first, entries as app cards with state badges, the
    // pager only across pages, then the source group at the bottom.
    auto w=Store(11);
    w.extension_entries_={{"e0","1.2.0","https://ext.example.org/pen/"},{"e1","1.0.0","https://ext.example.org/pen/"},
                          {"e2","1.2.0","https://elsewhere.example/"}};
    const auto rows=w.BuildStoreRows();
    const std::vector<std::string> expected{"search","app","app","app","app","app","app","app","app",
        "pager","pager","pager","section","option","option","link","action"};
    assert(Kinds(rows)==expected);
    assert(rows[0].text==u"store_search" && !rows[0].checked);
    assert(rows[1].value==u"store_installed" && rows[1].checked && rows[1].detail==u"summary" && rows[1].image);
    assert(rows[2].value==u"store_update_available" && rows[2].checked);
    assert(rows[3].value==u"store_source_conflict" && rows[3].checked);
    assert(rows[4].value==u"1.2.0" && !rows[4].checked);
    assert(rows[1].destination.spec()=="pb://extensions/store/one/e0");
    assert(!Find(rows,"previous")->enabled && Find(rows,"next")->enabled && Find(rows,"pagination")->text==u"1 / 2");
    assert(!Find(rows,"retry-images") && w.catalog_->image_requests==1);
    assert(Find(rows,"use:one")->checked && !Find(rows,"use:two")->checked && Find(rows,"use:two")->text==u"mirror.example.cn:8443");
    Find(rows,"next")->action();assert(w.catalog_page_==1 && w.rebuilds==1);
    const auto second=w.BuildStoreRows();
    assert(Find(second,"pagination")->text==u"2 / 2" && !Find(second,"next")->enabled);
    Find(second,"search")->action();assert(w.edited=="store_search:");
    Find(second,"use:two")->action();assert(w.catalog_page_==0 && w.catalog_->source().id=="two" && w.stores==1);
  }
  {
    // One page: no pager. A failed icon offers a retry; busy and errors
    // lead the list (after search).
    auto w=Store(3);
    w.catalog_->failed.insert("https://ext.example.org/pen/icon1.png");
    w.catalog_->busy_=true;w.catalog_->error_="store_network_error";
    const auto rows=w.BuildStoreRows();
    assert(!Find(rows,"previous") && !Find(rows,"pagination"));
    assert(rows[1].kind=="loading" && rows[2].kind=="alert" && rows[2].text==u"store_network_error");
    assert(!Find(rows,"e1")->image && Find(rows,"retry-images"));
    Find(rows,"retry-images")->action();assert(w.catalog_->retries==1);
    assert(!Find(rows,"refresh")->enabled);
  }
  {
    // A query filters by name; no match says so and has no pager.
    auto w=Store(11);w.catalog_query_="DICT";
    auto rows=w.BuildStoreRows();
    assert(rows[0].text==u"DICT" && rows[0].checked && Find(rows,"e0") && !Find(rows,"e1") && !Find(rows,"pagination"));
    w.catalog_query_="zzz";rows=w.BuildStoreRows();
    assert(Find(rows,"empty")->kind=="note" && Find(rows,"empty")->text==u"store_no_results");
  }
  {
    // Package page: header card (no action), install button, description,
    // screenshots, and only the package's own source.
    auto w=Store(2);w.panel_=Panel::kStoreDetail;
    w.selected_extension_=std::string(64,'a');w.catalog_->source_.id=std::string(64,'a');
    w.catalog_sources_[0].id=std::string(64,'a');
    w.catalog_->detail_=catalog::Detail{"e0","1.3.0","Long description","crx","sha",
        {{GURL("https://ext.example.org/pen/s0.png"),"first"},{GURL("https://ext.example.org/pen/s1.png"),"second"}},{},1258291};
    auto rows=w.BuildStoreRows();
    const std::vector<std::string> expected{"app","primary","note","section","shot","shot","section","info","link","action"};
    assert(Kinds(rows)==expected);
    assert(!rows[0].action && rows[0].text==u"Dict" && rows[0].detail==u"version 1.3.0 · 1.2 MB" && rows[0].image);
    assert(rows[1].text==u"store_install" && rows[1].enabled && rows[1].action_key==std::string(64,'a')+":e0:1.3.0:sha");
    assert(rows[4].gallery && rows[4].text==u"first" && rows[7].text==u"ext.example.org");
    rows[1].action();assert(w.downloads==1);
    w.extension_entries_={{"e0","1.3.0","https://ext.example.org/pen/"}};
    rows=w.BuildStoreRows();assert(rows[1].text==u"store_installed" && !rows[1].enabled);
    w.extension_entries_={{"e0","1.0.0","https://ext.example.org/pen/"}};
    rows=w.BuildStoreRows();assert(rows[1].text==u"store_update" && rows[1].enabled);
    w.extension_operation_pending_=true;
    rows=w.BuildStoreRows();assert(!rows[1].enabled && rows[1].checked);
    w.catalog_->detail_->size=900;rows=w.BuildStoreRows();assert(rows[0].detail==u"version 1.3.0 · 900 B");
    w.catalog_->detail_->size=4000;rows=w.BuildStoreRows();assert(rows[0].detail==u"version 1.3.0 · 4 KB");
  }
  {
    // Sources: what a source is, the count, a site card per source (tile,
    // in-use / unencrypted marks; tap edits, x confirms removal), add last.
    auto w=Store(0);w.panel_=Panel::kStoreSources;
    w.catalog_sources_.push_back({"three",GURL("http://192.168.1.20:8080/pen/")});
    auto rows=w.BuildStoreRows();
    const std::vector<std::string> expected{"note","section","site","remove","site","remove","site","remove","primary"};
    assert(Kinds(rows)==expected);
    assert(rows[0].text==u"store_sources_hint" && rows[1].text==u"store_sources_section_list · 3 / 32");
    assert(rows[2].text==u"ext.example.org" && rows[2].value==u"E" && rows[2].index==0 && !rows[2].checked);
    assert(rows[2].detail==u"store_source_current · https://ext.example.org/pen/");
    assert(rows[4].text==u"mirror.example.cn:8443" && rows[4].detail==u"https://mirror.example.cn:8443/store/");
    assert(rows[6].checked && rows[6].index==2 && rows[6].detail==u"store_source_plain · http://192.168.1.20:8080/pen/");
    rows[2].action();assert(w.edited=="source:https://ext.example.org/pen/");
    rows[3].action();assert(w.dialog.shown==1);
    rows[8].action();assert(w.edited=="source:");
    w.catalog_sources_saving_=true;rows=w.BuildStoreRows();
    assert(rows[1].kind=="loading" && !rows[3].enabled && !rows[9].enabled && rows[9].checked);
    // The 32nd source disables add and says why.
    w.catalog_sources_saving_=false;
    while(w.catalog_sources_.size()<32)w.catalog_sources_.push_back({"n"+std::to_string(w.catalog_sources_.size()),GURL("https://s"+std::to_string(w.catalog_sources_.size())+".example/")});
    rows=w.BuildStoreRows();assert(rows[rows.size()-2].id=="add" && !rows[rows.size()-2].enabled && rows.back().id=="full");
    w.catalog_sources_.clear();rows=w.BuildStoreRows();
    assert(Kinds(rows)==(std::vector<std::string>{"note","empty","primary"}) && rows[1].detail==u"store_sources_empty_hint");
  }
  {
    // No catalogue yet: say so and offer to add a source.
    Window w;const auto rows=w.BuildStoreRows();
    assert(Kinds(rows)==(std::vector<std::string>{"note","link"}));
    rows[1].action();assert(w.opened.spec()=="pb://extensions/store/sources");
  }
  std::cout<<"Store rows: catalogue, paging, retry, detail, sources and empty states use the production builder\n";
  return 0;
}

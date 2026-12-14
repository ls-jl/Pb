// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/reloads
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production presentation/dispatch/receiver; navigation, DOM and crypto boundaries.
#include <algorithm>
#include <cassert>
#include <functional>
#include <fstream>
#include <map>
#include <set>
#include <memory>
#include <string>
#include <utility>
#include <vector>
#include <iterator>
#include <string_view>
#include "pen_capsule.h"
#include "pen_local_keyboard_theme.h"
#include "pen_strings.h"
#include "pen_internal_scheme.h"
#include <tuple>
using namespace pen;
template<class T>using scoped_refptr=std::shared_ptr<T>;
struct GURL {
  std::string value;
  GURL()=default;GURL(std::string text):value(std::move(text)){}
  bool operator==(const GURL&)const=default;
  bool is_valid()const{return !value.empty();}
  const std::string& spec()const{return value;}
  bool SchemeIs(const char* scheme)const{return value.starts_with(std::string(scheme)+"://");}
  GURL Resolve(const std::string& path)const{return GURL(value.substr(0,value.find('/',value.find("://")+3))+path);}
};
namespace base {
struct RefCountedString {std::string data;size_t size()const{return data.size();}const auto& as_string()const{return data;}};
struct RepeatingClosure:std::function<void()> {using std::function<void()>::function;void Run(){(*this)();}};
std::string UTF16ToUTF8(const std::u16string& value){
  std::string out;
  for(char16_t c:value){
    if(c<0x80)out+=static_cast<char>(c);
    else if(c<0x800){out+=static_cast<char>(0xc0|(c>>6));out+=static_cast<char>(0x80|(c&63));}
    else{out+=static_cast<char>(0xe0|(c>>12));out+=static_cast<char>(0x80|((c>>6)&63));out+=static_cast<char>(0x80|(c&63));}
  }
  return out;
}
std::string EscapeForHTML(const std::string& value){return value;}
template<class T>std::string NumberToString(T value){return std::to_string(value);}
std::string HexEncodeLower(const std::string& value){return value;}
struct Uuid {static Uuid GenerateRandomV4(){return {};}std::string AsLowercaseString(){static int next=0;return std::to_string(++next);}};
}
namespace crypto::hash {std::string Sha256(const std::string& s){return std::to_string(std::hash<std::string>{}(s));}}
namespace mojom {
struct InternalPageHost {
  std::vector<std::tuple<std::string,std::string,int,int>> reports;
  void ReportVisibleRows(std::string route,std::string owner,int first,int last){
    reports.emplace_back(route,owner,first,last);
  }
};
struct InternalRow {
  std::string id,label,href;bool command,enabled,danger;std::string image;bool gallery;uint8_t rotation_demo=0;bool rotation_landscape=false;
  std::string kind,detail,value;bool checked=false;std::string edge;int32_t index=-1;bool column_break=false;
  static std::unique_ptr<InternalRow> New(std::string id,std::string label,std::string href,bool command,bool enabled,bool danger,std::string image={},bool gallery=false,uint8_t demo=0,bool landscape=false,
      std::string kind={},std::string detail={},std::string value={},bool checked=false,std::string edge={},int32_t index=-1,bool column_break=false){
    return std::make_unique<InternalRow>(InternalRow{std::move(id),std::move(label),std::move(href),command,enabled,danger,std::move(image),gallery,demo,landscape,
        std::move(kind),std::move(detail),std::move(value),checked,std::move(edge),index,column_break});
  }
};
using InternalRowPtr=std::unique_ptr<InternalRow>;
}
namespace blink {
struct WebString {
  std::string value;
  WebString()=default;WebString(const char* s):value(s){}WebString(std::string s):value(std::move(s)){}
  static WebString FromUtf8(const std::string& s){return WebString(s);}
  std::string Utf8()const{return value;}
};
struct WebPenInternalRow {WebString id,label,href;bool command,enabled,danger;WebString image;bool gallery;int rotation_demo=0;bool rotation_landscape=false;WebString kind,detail,value;bool checked=false;WebString edge;int index=-1;bool column_break=false;};
struct Node {std::map<std::string,std::string> attributes;};
struct WebElement {
  std::shared_ptr<Node> node;
  bool IsNull()const{return !node;}
  WebString GetAttribute(const char* name)const{return WebString(node->attributes[name]);}
  void SetAttribute(const char* name,const WebString& value){node->attributes[name]=value.Utf8();}
};
struct WebDocument {GURL url;WebElement main;GURL Url()const{return url;}WebElement QuerySelector(const char*)const{return main;}};
struct WebLocalFrame {
  WebDocument document;WebLocalFrame* parent=nullptr;
  WebLocalFrame* Parent(){return parent;}WebDocument GetDocument(){return document;}
};
unsigned dom_calls=0;std::vector<WebPenInternalRow> dom_rows;double dom_scale=0;std::string dom_layout;
bool PresentPenInternalPage(const WebElement&,const WebString&,const WebString&,const std::vector<WebPenInternalRow>& rows,bool,int,int,double scale,const WebString& layout){
  ++dom_calls;dom_rows=rows;dom_scale=scale;dom_layout=layout.value;return true;}
}
namespace blink {
int first_visible=2;
bool PenInternalPageVisibleRows(const WebElement&,int* first,int* last){
  *first=first_visible;*last=first_visible+5;return true;
}
}
namespace base {
int Milliseconds(int ms){return ms;}
struct OneShotTimer {
  std::function<void()> task;
  unsigned starts=0;
  bool IsRunning()const{return bool(task);}
  void Stop(){task={};}
  template<class T>void Start(int,int delay,T* receiver,void (T::*report)()){
    assert(delay==100);++starts;task=[=]{(receiver->*report)();};
  }
  void Fire(){auto run=std::exchange(task,{});assert(run);run();}
};
}
namespace mojo {
template<class T>struct AssociatedRemote {
  T* remote=nullptr;
  T* operator->(){return remote;}
  explicit operator bool()const{return remote;}
  void reset(){remote=nullptr;}
};
}
struct RendererBoundary {
  blink::WebLocalFrame* frame=nullptr;
  mojom::InternalPageHost host;
  unsigned bindings=0;
  auto* GetWebFrame(){return frame;}
  auto* GetRemoteAssociatedInterfaces(){return this;}
  void GetInterface(mojo::AssociatedRemote<mojom::InternalPageHost>* out){++bindings;out->remote=&host;}
};
struct Receiver {
  RendererBoundary renderer;auto* render_frame(){return &renderer;}
  unsigned resets=0;
  void SetScrollMargins(int top,int bottom){assert(!top&&!bottom);++resets;}
  virtual void DidCreateNewDocument()=0;
  virtual void DidChangeScrollOffset()=0;
  virtual void UpdateInternalPage(const std::string&,const std::string&,const std::string&,std::vector<mojom::InternalRowPtr>,bool,int32_t,int32_t,float,const std::string&)=0;
};
#define FROM_HERE 0
struct CenteredImeFrame:Receiver {PRODUCTION_RECEIVER};
#undef FROM_HERE
struct Presentation {
  unsigned calls=0;std::vector<mojom::InternalRowPtr> rows;float scale=0;std::string layout;
  void UpdateInternalPage(const std::string&,const std::string&,const std::string&,std::vector<mojom::InternalRowPtr> value,bool,int32_t,int32_t,float s,const std::string& l){
    ++calls;rows=std::move(value);scale=s;layout=l;}
};
namespace mojom {using CenteredIme=Presentation;}
struct Provider {Presentation presentation;template<class T>void GetInterface(mojo::AssociatedRemote<T>* out){out->remote=&presentation;}};
struct Frame;
namespace content {
struct WeakDocumentPtr {Frame* frame=nullptr;Frame* AsRenderFrameHostIfValid()const{return frame;}};
enum class ReloadType {NORMAL};
struct NavigationEntry {int id=0;GURL url;int GetUniqueID()const{return id;}};
struct NavigationController {
  struct LoadURLParams {GURL url;explicit LoadURLParams(const GURL& value):url(value){}};
  unsigned loads=0,reloads=0,restores=0;int current=-1;
  std::vector<NavigationEntry> entries;
  void LoadURLWithParams(const LoadURLParams& params){
    entries.resize(static_cast<size_t>(current+1));entries.push_back({static_cast<int>(++loads),params.url});++current;
  }
  void Reload(ReloadType,bool){++reloads;}
  int GetEntryCount(){return static_cast<int>(entries.size());}
  int GetCurrentEntryIndex(){return current;}
  auto* GetEntryAtIndex(int i){return &entries.at(i);}
  auto* GetLastCommittedEntry(){return current<0?nullptr:&entries[current];}
  void GoToIndex(int i){current=i;++restores;}
};
}
struct Frame {
  Provider provider;GURL url;
  auto* GetRemoteAssociatedInterfaces(){return &provider;}
  const GURL& GetLastCommittedURL()const{return url;}
  content::WeakDocumentPtr GetWeakDocumentPtr(){return {this};}
};
namespace content {
struct NavigationHandle {
  Frame* frame;
  bool IsInPrimaryMainFrame()const{return true;}bool HasCommitted()const{return true;}
  bool IsErrorPage()const{return false;}GURL GetURL()const{return frame->url;}Frame* GetRenderFrameHost(){return frame;}
};
}
struct Contents {
  Frame frame;bool loading=false,crashed=false;content::NavigationController controller;
  Frame* GetPrimaryMainFrame(){return &frame;}bool IsLoading()const{return loading;}bool IsCrashed()const{return crashed;}
  const GURL& GetLastCommittedURL()const{return frame.url;}
  auto& GetController(){return controller;}
  unsigned preference_updates=0;void NotifyPreferencesChanged(){++preference_updates;}
};
std::string DinoPage(bool,bool,int,int,std::string_view){return "<!doctype html><title>fixture dino boundary</title>";}
PRODUCTION_ROW;
struct InternalPage {
  Contents contents;auto& GetWebContents(){return contents;}
  GURL route_;content::WeakDocumentPtr committed_document_;
  std::string nonce_,html_,entry_key_;
  std::vector<InternalPageRow> rows_;
  std::map<std::string,size_t> actions_by_token_;
  std::map<std::string,std::string> tokens_by_id_;
  struct HistoryEntry {int navigation_id=0;std::string owner;};
  std::map<std::string,HistoryEntry> history_;
  std::u16string title_;bool dark_=false,interactive_=true;int top_padding_=-1,edge_padding_=-1;
  double scale_=1;std::string layout_="single";
  struct Actions {unsigned invalidations=0;void InvalidateWeakPtrs(){++invalidations;}} actions_;
  void Changed(){}
  void Present(const GURL&,std::u16string,std::vector<InternalPageRow>,bool,int,int,std::string={},double=1,std::string="single");
  void UpdateRows();void DidStopLoading();void DidFinishNavigation(content::NavigationHandle*);
  void Dispatch(content::WeakDocumentPtr,std::string);
  std::string ImageUrl(const InternalPageRow&) const;
};
PRODUCTION_PRESENT
PRODUCTION_UPDATE
PRODUCTION_LOADED
PRODUCTION_COMMITTED
PRODUCTION_DISPATCH
PRODUCTION_IMAGE
void commit(InternalPage& page){
  page.contents.frame.url=page.route_;page.contents.loading=false;
  content::NavigationHandle nav{&page.contents.frame};page.DidFinishNavigation(&nav);page.DidStopLoading();
}
int main(int argc,char** argv){
  InternalPage page;const GURL route("pb://settings/update");unsigned invoked=0;
  std::vector<InternalPageRow> rows{{u"0%",{},false,true,{},"progress"},{u"Cancel",[&]{invoked=1;},false,true,{},"cancel","one"}};
  auto present=[&]{page.Present(route,u"Updates",rows,false,60,8,"entry-one");};
  present();assert(page.contents.controller.loads==1);page.contents.loading=true;
  for(int i=0;i<40;++i){rows[0].text=u"loading";present();}
  assert(page.contents.controller.loads==1&&!page.contents.controller.reloads);commit(page);
  auto& sent=page.contents.frame.provider.presentation;
  assert(sent.calls==1&&sent.rows[0]->label=="loading");
  const auto nonce=page.nonce_;const auto token=page.tokens_by_id_.at(page.rows_[1].id);
  const auto calls=sent.calls;present();assert(sent.calls==calls);
  rows[0].image=std::make_shared<base::RefCountedString>();rows[0].image->data="decoded fixture";
  rows[0].image_mime="image/png";rows[0].image_key=std::string(64,'a');rows[0].gallery=true;
  present();assert(sent.rows[0]->image.starts_with("pb://settings/.image/"+nonce+"/") && sent.rows[0]->gallery);
  assert(!page.contents.controller.reloads);
  rows[0].image_mime="image/svg+xml";present();assert(sent.rows[0]->image.empty());
  rows[0].image_mime="image/png";rows[0].image_key="../outside";present();assert(sent.rows[0]->image.empty());
  rows[0].image.reset();rows[0].image_key.clear();rows[0].gallery=false;present();
  rows[0].rotation_demo=2;rows[0].rotation_landscape=true;present();
  assert(sent.rows[0]->rotation_demo==2 && sent.rows[0]->rotation_landscape && !page.contents.controller.reloads);
  assert(page.html_.find("pen-calibrate-turn")!=std::string::npos && page.html_.find("prefers-reduced-motion")!=std::string::npos);
  rows[0].rotation_demo=0;present();assert(!sent.rows[0]->rotation_demo);
  for(int i=0;i<100;++i){rows[0].text=std::u16string(i+1,u'x');present();}
  assert(!page.contents.controller.reloads&&page.nonce_==nonce);
  assert(page.tokens_by_id_.at(page.rows_[1].id)==token);
  page.Dispatch(page.committed_document_,token);assert(invoked==1);
  rows[1].enabled=false;present();invoked=0;
  page.Dispatch(page.committed_document_,token);assert(!invoked&&!page.contents.controller.reloads);
  rows[1].enabled=true;rows[1].action_key="two";rows[1].action=[&]{invoked=2;};present();
  page.Dispatch(page.committed_document_,token);assert(!invoked);
  const auto current=page.tokens_by_id_.at(page.rows_[1].id);
  page.Dispatch(page.committed_document_,current);assert(invoked==2);
  rows.insert(rows.begin(),{u"New status",{},false,true,{},"new"});present();
  assert(sent.rows.size()==3&&!page.contents.controller.reloads);
  rows.erase(rows.begin());present();assert(sent.rows.size()==2);
  rows={{u"Enabled",[&]{invoked=3;},false,true,{},"preference","0"}};present();
  const auto stable=page.rows_[0].id;const auto old_action=page.tokens_by_id_.at(stable);
  rows[0].text=u"Disabled";rows[0].action_key="1";present();
  assert(page.rows_[0].id==stable && !page.contents.controller.reloads);
  page.Dispatch(page.committed_document_,old_action);assert(invoked==2);
  page.Dispatch(page.committed_document_,page.tokens_by_id_.at(stable));assert(invoked==3);
  page.Present(GURL("pb://settings"),u"Settings",{},true,60,8,"entry-two");commit(page);
  assert(page.contents.controller.loads==2);
  present();assert(page.contents.controller.restores==1);commit(page);
  assert(page.nonce_==nonce&&page.contents.controller.loads==2);
  page.Dispatch(content::WeakDocumentPtr{},current);assert(invoked==3);
  CenteredImeFrame receiver;blink::WebLocalFrame frame;receiver.renderer.frame=&frame;
  frame.document.url=route;frame.document.main.node=std::make_shared<blink::Node>();
  frame.document.main.node->attributes["data-pen-owner"]="current";
  auto send=[&](const std::string& url,const std::string& owner){
    std::vector<mojom::InternalRowPtr> value;value.push_back(mojom::InternalRow::New("id","label","",false,true,false));
    receiver.UpdateInternalPage(url,owner,"title",std::move(value),false,0,0,1.f,"single");
  };
  auto& timer=receiver.visible_rows_timer_;
  auto& reports=receiver.renderer.host.reports;
  auto scroll=[&]{for(int i=0;i<500;++i)receiver.DidChangeScrollOffset();};
  frame.document.url=GURL("https://example.test/");receiver.DidCreateNewDocument();
  send(frame.document.url.spec(),"current");scroll();
  assert(!timer.starts&&!blink::dom_calls);
  frame.document.url=route;frame.parent=&frame;receiver.DidCreateNewDocument();
  send(route.spec(),"current");scroll();assert(!timer.starts&&!blink::dom_calls);
  frame.parent=nullptr;receiver.DidCreateNewDocument();
  send(route.spec(),"old");scroll();assert(!timer.starts&&!blink::dom_calls);
  send(route.spec(),"current");scroll();assert(blink::dom_calls==1&&timer.starts==1);
  timer.Fire();assert(reports.size()==1&&reports.back()==std::make_tuple(route.spec(),"current",2,7));
  scroll();timer.Fire();assert(reports.size()==1);
  blink::first_visible=5;scroll();timer.Fire();assert(reports.size()==2&&receiver.renderer.bindings==1);
  scroll();assert(timer.IsRunning());
  receiver.DidCreateNewDocument();scroll();
  assert(!timer.IsRunning()&&!receiver.host_&&receiver.resets==4);
  assert(receiver.reported_route_.empty()&&receiver.reported_owner_.empty()&&
         receiver.reported_first_==-1&&receiver.reported_last_==-1);
  // A replacement document can have exactly the same route, owner and range.
  send(route.spec(),"current");timer.Fire();
  assert(reports.size()==3&&reports.back()==reports[1]&&receiver.renderer.bindings==2);
  receiver.DidCreateNewDocument();
  const auto calls_before_rejected=blink::dom_calls;
  send(route.spec(),"old");frame.parent=&frame;send(route.spec(),"current");
  frame.parent=nullptr;send("https://example.test/","current");
  assert(blink::dom_calls==calls_before_rejected);
  // An old scheme, even with a matching document URL, has no presentation authority.
  frame.document.url=GURL("chromium://settings/update");send(frame.document.url.spec(),"current");
  assert(blink::dom_calls==calls_before_rejected);
  frame.document.url=GURL(kDinoUrl);send(kDinoUrl,"current");
  scroll();assert(!timer.IsRunning());
  assert(blink::dom_calls==calls_before_rejected && frame.document.main.node->attributes["style"].find("--pb-top:0px")!=std::string::npos);
  frame.document.main.node->attributes["style"]="unchanged";send(kDinoUrl,"old");
  assert(frame.document.main.node->attributes["style"]=="unchanged");
  {
    InternalPage game;
    game.Present(GURL(kDinoUrl),u"小恐龙",{},false,48,14);commit(game);
    assert(game.contents.preference_updates==1 && game.contents.controller.loads==1);
    game.Present(GURL(kDinoUrl),u"小恐龙",{},true,64,14);
    assert(game.contents.preference_updates==1 && !game.contents.controller.reloads);
    game.Present(GURL("pb://settings/"),u"设置",{},true,64,14);
    assert(game.contents.preference_updates==2);
  }
  frame.document.url=route;
  // Same-title history entries must keep independent actions after sorting,
  // and a removed entry's old delete token must not address its replacement.
  {
    InternalPage history;
    int selected=-1;
    std::vector<InternalPageRow> entries;
    for(int id=0;id<1024;++id)
      entries.push_back({u"Delete · Example",[&,id]{selected=id;},true,true,{},"delete:"+std::to_string(id)});
    auto refresh=[&]{history.Present(GURL("pb://history/"),u"History",entries,false,60,8);};
    refresh();commit(history);
    auto token_for=[&](size_t i){return history.tokens_by_id_.at(history.rows_[i].id);};
    const auto first=token_for(0),last=token_for(entries.size()-1);
    std::reverse(entries.begin(),entries.end());entries.pop_back();refresh();
    assert(token_for(0)==last && !history.contents.controller.reloads);
    history.Dispatch(history.committed_document_,last);assert(selected==1023);
    history.Dispatch(history.committed_document_,first);assert(selected==1023);
  }
  // Roles are normalized, grouped rows form cards, and scale/layout reach
  // both the first document and the in-place renderer update.
  {
    InternalPage cards;
    std::vector<InternalPageRow> model{
      {u"Browse",{},false,true},{u"Web",[]{},false,true},{u"Startup",[]{},false,true},
      {u"Proxy",[]{},false,true},{u"Device",{},false,true},{u"Sound",[]{},false,true},
      {u"Status",{},false,true},{u"Go",[]{},false,true}};
    model[0].kind="section";model[1].kind="link";model[2].kind="toggle";model[2].checked=true;
    model[3].kind="choice";model[3].value=u"Off";model[4].kind="section";model[5].kind="link";
    model[6].kind="bogus";model[7].kind="primary";
    cards.Present(GURL("pb://settings/"),u"Settings",model,false,60,8,{},1.5,"wide");
    assert(cards.rows_[1].edge=="first"&&cards.rows_[2].edge=="middle"&&cards.rows_[3].edge=="last");
    assert(cards.rows_[0].edge.empty()&&cards.rows_[5].edge=="first"&&cards.rows_[6].kind=="info");
    assert(cards.rows_[6].edge=="last"&&cards.rows_[7].edge.empty());
    // A remove control shares its row's card position; it does not split cards.
    std::vector<InternalPageRow> list{{u"spacer",{},false,true}};
    list[0].kind="spacer";list[0].index=40;
    for(int i=0;i<3;++i){
      list.push_back({u"Page",[]{},false,true});list.back().kind="action";list.back().index=40+i;
      list.push_back({u"Delete",[]{},true,true});list.back().kind="remove";
    }
    // Two-column lists break between groups, balancing the columns; a single
    // group splits into two cards; single layout and special pages never break.
    {
      auto grouped=[](const char* kind,bool detail=false){
        InternalPageRow row{u"Row",[]{}};row.kind=kind;if(detail)row.detail=u"Detail";return row;};
      auto heading=[](){InternalPageRow row{u"Group",{}};row.kind="section";return row;};
      std::vector<InternalPageRow> groups{heading(),grouped("link",true),grouped("link"),grouped("link",true),
          grouped("link"),grouped("choice"),heading(),grouped("link",true),grouped("link"),grouped("link",true),
          heading(),grouped("link",true)};
      InternalPage wide;wide.Present(GURL("pb://settings/"),u"Settings",groups,false,60,8,{},1,"wide");
      std::vector<size_t> breaks;
      for(size_t i=0;i<wide.rows_.size();++i) if(wide.rows_[i].column_break) breaks.push_back(i);
      assert(breaks==std::vector<size_t>{6}&&wide.html_.find("data-break=true")!=std::string::npos);
      InternalPage narrow;narrow.Present(GURL("pb://settings/"),u"Settings",groups,false,60,8,{},1,"single");
      assert(std::none_of(narrow.rows_.begin(),narrow.rows_.end(),[](const auto& r){return r.column_break;}));
      std::vector<InternalPageRow> single;
      for(int i=0;i<5;++i) single.push_back(grouped("toggle"));
      InternalPage split;split.Present(GURL("pb://settings/web"),u"Web",single,false,60,8,{},1,"compact");
      assert(split.rows_[3].column_break&&split.rows_[2].edge=="last"&&split.rows_[3].edge=="first");
      assert(split.rows_[0].edge=="first"&&split.rows_[4].edge=="last");
      // A long explanation after the card balances against the whole card.
      std::vector<InternalPageRow> options{heading(),grouped("option"),grouped("option"),grouped("option")};
      InternalPageRow note{std::u16string(180,u'x'),{}};note.kind="note";options.push_back(note);
      InternalPage choice;choice.Present(GURL("pb://settings/proxy"),u"Proxy",options,false,60,8,{},1,"wide");
      assert(choice.rows_[4].column_break&&choice.rows_[3].edge=="last");
      auto tiles=single;tiles[0].kind="tile";
      InternalPage special;special.Present(GURL("pb://settings/rotation"),u"Rotation",tiles,false,60,8,{},1,"wide");
      assert(std::none_of(special.rows_.begin(),special.rows_.end(),[](const auto& r){return r.column_break;}));
    }
    InternalPage listing;
    listing.Present(GURL("pb://history/"),u"History",list,false,60,8);
    assert(listing.rows_[0].edge.empty()&&listing.rows_[1].edge=="first"&&listing.rows_[2].edge=="first");
    assert(listing.rows_[3].edge=="middle"&&listing.rows_[4].edge=="middle");
    assert(listing.rows_[5].edge=="last"&&listing.rows_[6].edge=="last");
    assert(listing.html_.find("data-kind=spacer")!=std::string::npos&&listing.html_.find("data-index=40")!=std::string::npos);
    assert(cards.html_.find("font-size:24")!=std::string::npos&&cards.html_.find("data-layout=wide")!=std::string::npos);
    assert(cards.html_.find("data-kind=toggle data-edge=middle data-checked=true")!=std::string::npos);
    commit(cards);
    auto& update=cards.contents.frame.provider.presentation;
    assert(update.scale==1.5f&&update.layout=="wide"&&update.rows[3]->kind=="choice"&&update.rows[3]->value=="Off");
    const auto loads=cards.contents.controller.loads;
    cards.Present(GURL("pb://settings/"),u"Settings",model,false,60,8,{},1.2,"bogus");
    assert(update.scale==1.2f&&update.layout=="single"&&cards.contents.controller.loads==loads);
    cards.Present(GURL("pb://settings/"),u"Settings",model,false,60,8,{},9,"compact");
    assert(update.scale==1.f&&update.layout=="compact");
    // The capsule shows the title: the heading stays in the document but
    // takes no line of its own.
    assert(cards.html_.find("<h1 id=pen-heading>")!=std::string::npos&&
           cards.html_.find("h1{position:absolute;width:1px;height:1px;")!=std::string::npos);
    std::vector<mojom::InternalRowPtr> value;
    value.push_back(mojom::InternalRow::New("id","label","",false,true,false,{},false,0,false,"toggle","d","v",true,"single"));
    receiver.UpdateInternalPage(route.spec(),"current","title",std::move(value),false,0,0,1.25f,"compact");
    assert(blink::dom_calls==calls_before_rejected+1&&blink::dom_scale==1.25&&blink::dom_layout=="compact");
    assert(blink::dom_rows[0].kind.value=="toggle"&&blink::dom_rows[0].checked&&blink::dom_rows[0].edge.value=="single");
    for(const auto& [scale,layout]:std::vector<std::pair<float,std::string>>{{.2f,"single"},{1.f,"<b>"}}) {
      std::vector<mojom::InternalRowPtr> rejected;
      receiver.UpdateInternalPage(route.spec(),"current","title",std::move(rejected),false,0,0,scale,layout);
    }
    assert(blink::dom_calls==calls_before_rejected+1);
  }
  if(argc!=2) return 0;
  // Production HTML for host screenshots: three panels x three densities.
  struct Screen {int width,height;};
  std::ofstream manifest(std::string(argv[1])+"/manifest.tsv");
  auto row=[](const char* kind,std::u16string text,std::u16string detail={},std::u16string value={},
              bool action=true,bool checked=false) {
    InternalPageRow result{std::move(text),{}};
    if(action)result.action=[]{};
    result.kind=kind;result.detail=std::move(detail);result.value=std::move(value);result.checked=checked;
    return result;
  };
  using Rows=std::vector<InternalPageRow>;
  std::vector<std::tuple<std::string,std::u16string,std::string,std::function<Rows(bool)>>> pages{
    {"announcements",u"公告","announcements/",[&](bool){
      Rows result{row("section",u"1.2.1 公告",{},{},false),
        row("note",u"2026-12-09 00:00:00 UTC",{},{},false),
        row("pager",u"1 / 3",{},u"position",false),row("pager",u"较新"),row("pager",u"较旧"),
        row("note",u"欢迎使用 Pb。\n这里显示来自服务器的纯文本公告。\n\n较早的公告可使用上方按钮切换查看。",{},u"body",false),
        row("action",u"重新获取"),row("action",u"关闭公告")};
      const char* ids[]={"announcement-title-preview","announcement-date-preview",
        "announcement-position","announcement_newer","announcement_older","announcement-body-preview","announcement-refresh","announcement-dismiss"};
      for(size_t i=0;i<result.size();++i)result[i].id=ids[i];
      result[3].enabled=false;
      return result;}},
    {"settings",u"设置","settings/",[&](bool){return Rows{
      row("section",u"浏览",{},{},false),
      row("link",u"网页",u"JavaScript、弹窗、站点模式"),row("link",u"启动与主页",u"搜索引擎、主页、恢复标签页"),
      row("choice",u"代理",{},u"不使用"),row("choice",u"语言",{},u"简体中文"),
      row("section",u"设备",{},{},false),
      row("link",u"外观与显示",u"主题、缩放、刷新率"),row("link",u"声音",u"扬声器 · 80%"),
      row("link",u"屏幕旋转",u"自动旋转 · 竖屏"),
      row("section",u"关于",{},{},false),row("link",u"关于与更新",u"版本 1.1.0 · 已是最新")};}},
    {"appearance",u"外观与显示","settings/appearance",[&](bool){return Rows{
      row("section",u"主题",{},{},false),row("choice",u"主题",{},u"跟随系统"),
      row("section",u"工具栏",{},{},false),
      row("toggle",u"自动隐藏工具栏",{},{},true,true),row("toggle",u"沉浸模式手势",u"在全屏页面下拉显示工具栏"),
      row("toggle",u"全屏时显示页面工具",{},{},true,true),
      row("section",u"显示",{},{},false),
      row("toggle",u"GPU 加速",u"渲染器：GPU 合成（Mali-G52）",{},true,true),
      row("choice",u"页面缩放",{},u"100%"),row("choice",u"默认字号",{},u"16"),
      row("toggle",u"优先 60Hz",u"当前刷新率 60.00 Hz",{},true,true),
      row("info",u"显示",{},u"936×280  native",false)};}},
    {"proxy",u"网络与代理","settings/proxy",[&](bool){return Rows{
      row("status",u"手动代理",u"经由代理服务器连接",{},false),
      row("section",u"连接方式",{},{},false),
      row("option",u"跟随系统"),row("option",u"直接连接"),row("option",u"手动代理",{},{},true,true),
      row("section",u"代理服务器",{},{},false),
      row("link",u"http://192.168.1.2:7890",u"例如 http://127.0.0.1:7890 或 socks5://主机:1080"),
      row("alert",u"连接未加密，同一网络中的人可能看到或篡改明文流量",{},{},false,true),
      row("action",pen::Localized("proxy_test",false)),
      row("note",pen::Localized("proxy_test_success",false)+u"\n203.0.113.8",{},{},false),
      row("note",pen::Localized("proxy_test_notice",false),{},{},false),
      row("note",u"生效范围：仅当前 Profile：网页、下载、浏览器内扩展商店、更新及反馈。保存后用于新请求，不重载页面；代理失败不自动直连。",{},{},false)};}},
    {"proxy-saving",u"网络与代理","settings/proxy",[&](bool){
      Rows result{row("status",u"直接连接",u"正在保存代理设置…",{},false),
        row("section",u"连接方式",{},{},false)};
      for(auto [label,checked]:std::vector<std::pair<std::u16string,bool>>{{u"跟随系统",false},{u"直接连接",true},{u"手动代理",false}}) {
        result.push_back(row("option",label,{},{},true,checked));result.back().enabled=false;
      }
      result.push_back(row("note",u"生效范围：仅当前 Profile。",{},{},false));
      return result;}},
    {"proxy-invalid",u"网络与代理","settings/proxy",[&](bool){return Rows{
      row("status",u"手动代理",u"请先填写有效的 HTTP、HTTPS 或 SOCKS5 服务器与端口。此次修改未保存。",{},false,true),
      row("section",u"连接方式",{},{},false),
      row("option",u"跟随系统"),row("option",u"直接连接"),row("option",u"手动代理",{},{},true,true),
      row("section",u"代理服务器",{},{},false),
      row("link",u"proxy.example",u"例如 http://127.0.0.1:7890 或 socks5://主机:1080"),
      row("alert",u"地址无效：需要 HTTP、HTTPS 或 SOCKS5 地址和端口，不能含账号、密码或路径",{},{},false)};}},
    {"history",u"历史记录","history/",[&](bool){
      Rows result;
      const std::vector<std::pair<std::u16string,std::u16string>> samples{
          {u"Example Domain",u"example.com"},{u"维基百科，自由的百科全书 — 一个很长很长很长很长的页面标题会被截断",u"zh.wikipedia.org"},
          {u"Chromium Blog",u"blog.chromium.org"},{u"百度一下，你就知道",u"www.baidu.com"},
          {u"GitHub",u"github.com"},{u"有道词典",u"dict.youdao.com"}};
      for(int i=0;i<18;++i) {
        result.push_back(row("action",samples[i%6].first,samples[i%6].second));result.back().index=i;
        auto remove=row("remove",u"删除");remove.danger=true;result.push_back(remove);
      }
      result.push_back(row("loading",u"正在加载…",{},{},false));
      return result;}},
    {"history-scrolled",u"历史记录","history/",[&](bool){
      Rows result{row("spacer",u"",{},{},false)};result[0].index=25;
      for(int i=25;i<35;++i) {
        result.push_back(row("action",u"第 "+std::u16string(1,u'0'+i/10)+std::u16string(1,u'0'+i%10)+u" 条记录",u"example.com"));
        result.back().index=i;result.push_back(row("remove",u"删除"));result.back().danger=true;
      }
      return result;}},
    {"confirm",u"确认","settings/confirm",[&](bool){return Rows{
      row("status",u"删除这条历史记录？",u"Example Domain · example.com",{},false),
      row("danger",u"删除"),row("action",u"取消")};}},
    {"rotation",u"屏幕旋转","settings/rotation",[&](bool){return Rows{
      row("status",u"竖屏",u"自动旋转已开启",{},false),
      row("toggle",u"自动旋转",{},{},true,true),row("link",u"重新校准",u"让自动旋转判断更准确"),
      row("section",u"固定方向",{},{},false),
      row("tile",u"竖屏",{},u"0",true,true),row("tile",u"横屏",{},u"90"),
      row("tile",u"倒置",{},u"180"),row("tile",u"反向横屏",{},u"270")};}},
    {"rotation-error",u"屏幕旋转","settings/rotation",[&](bool){return Rows{
      row("status",u"横屏",u"传感器读取失败，已固定当前方向",{},false,true),
      row("toggle",u"自动旋转",{},{},true,false),row("link",u"重新校准",u"让自动旋转判断更准确"),
      row("section",u"固定方向",{},{},false),
      row("tile",u"竖屏",{},u"0"),row("tile",u"横屏",{},u"90",true,true),
      row("tile",u"倒置",{},u"180"),row("tile",u"反向横屏",{},u"270")};}},
  };
  for(bool native_landscape:{true,false})for(int step:{1,2,3,4}) {
    pages.emplace_back("calibration-"+std::to_string(step)+(native_landscape?"":"-native-portrait"),u"校准自动旋转","settings/rotation",[step,row,native_landscape](bool){
      Rows result{row("steps",step==1||step==3?u"第 1 步，共 2 步":u"第 2 步，共 2 步",{},step==1||step==3?u"1/2":u"2/2",false)};
      auto hero=row("hero",step==1||step==3?u"把词典笔拿正":u"跟随动画转动",{},{},false);
      hero.rotation_demo=step==1||step==3?1:2;hero.rotation_landscape=native_landscape;
      result.push_back(hero);
      result.push_back(row("note",pen::Localized(step==1||step==3?
          (native_landscape?"rotation_calibration_first_hint":"rotation_calibration_portrait_hint"):
          "rotation_calibration_second_hint",false),{},{},false));
      if(step==4)result.push_back(row("alert",pen::Localized("rotation_calibration_invalid",false),{},{},false));
      auto primary=row("primary",step==3?u"正在确认姿态…":step==1?u"准备好了":u"完成");
      if(step==3){primary.checked=true;primary.enabled=false;}
      result.push_back(primary);
      result.push_back(row("action",u"取消"));
      return result;});
  }
  for(const auto& screen:{Screen{936,280},Screen{568,1210},Screen{280,936}})
    for(int dpi:{0,244,400}) {
      const bool large=pen::UsesLargeNavigation(screen.width,screen.height,false);
      const int navigation=pen::NavigationHeightForDpi(dpi,large);
      const double scale=pen::UiScale(navigation,screen.width,screen.height);
      const std::string layout=pen::InternalPageLayout(screen.width,screen.height,scale);
      for(const auto& [name,title,path,build]:pages)
        for(bool dark:{false,true}) {
          InternalPage preview;
          preview.Present(GURL("pb://"+path),title,build(screen.width>screen.height),dark,
                          navigation+12,14,{},scale,name=="announcements"?"single":layout);
          const auto file=name+"-"+std::to_string(screen.width)+"x"+std::to_string(screen.height)+
              "-dpi"+std::to_string(dpi)+(dark?"-dark":"-light")+".html";
          std::ofstream(std::string(argv[1])+"/"+file)<<preview.html_;
          manifest<<file<<'\t'<<screen.width<<'\t'<<screen.height<<'\t'<<scale<<'\t'<<layout<<'\n';
        }
    }
}

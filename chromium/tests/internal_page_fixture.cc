// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
std::string UTF16ToUTF8(const std::u16string& value){return {value.begin(),value.end()};}
std::string EscapeForHTML(const std::string& value){return value;}
template<class T>std::string NumberToString(T value){return std::to_string(value);}
std::string HexEncodeLower(const std::string& value){return value;}
struct Uuid {static Uuid GenerateRandomV4(){return {};}std::string AsLowercaseString(){static int next=0;return std::to_string(++next);}};
}
namespace crypto::hash {std::string Sha256(const std::string& s){return std::to_string(std::hash<std::string>{}(s));}}
namespace mojom {
struct InternalRow {
  std::string id,label,href;bool command,enabled,danger;std::string image;bool gallery;uint8_t rotation_demo=0;bool rotation_landscape=false;
  static std::unique_ptr<InternalRow> New(std::string id,std::string label,std::string href,bool command,bool enabled,bool danger,std::string image={},bool gallery=false,uint8_t demo=0,bool landscape=false){
    return std::make_unique<InternalRow>(InternalRow{std::move(id),std::move(label),std::move(href),command,enabled,danger,std::move(image),gallery,demo,landscape});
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
struct WebPenInternalRow {WebString id,label,href;bool command,enabled,danger;WebString image;bool gallery;int rotation_demo=0;bool rotation_landscape=false;};
struct Node {std::map<std::string,std::string> attributes;};
struct WebElement {
  std::shared_ptr<Node> node;
  bool IsNull()const{return !node;}
  WebString GetAttribute(const char* name)const{return WebString(node->attributes[name]);}
};
struct WebDocument {GURL url;WebElement main;GURL Url()const{return url;}WebElement QuerySelector(const char*)const{return main;}};
struct WebLocalFrame {
  WebDocument document;WebLocalFrame* parent=nullptr;
  WebLocalFrame* Parent(){return parent;}WebDocument GetDocument(){return document;}
};
unsigned dom_calls=0;
bool PresentPenInternalPage(const WebElement&,const WebString&,const WebString&,const std::vector<WebPenInternalRow>&,bool,int,int){++dom_calls;return true;}
}
struct RendererBoundary {blink::WebLocalFrame* frame=nullptr;auto* GetWebFrame(){return frame;}};
struct Receiver {
  RendererBoundary renderer;auto* render_frame(){return &renderer;}
  virtual void UpdateInternalPage(const std::string&,const std::string&,const std::string&,std::vector<mojom::InternalRowPtr>,bool,int32_t,int32_t)=0;
};
struct RowReceiver:Receiver {PRODUCTION_RECEIVER};
struct Presentation {
  unsigned calls=0;std::vector<mojom::InternalRowPtr> rows;
  void UpdateInternalPage(const std::string&,const std::string&,const std::string&,std::vector<mojom::InternalRowPtr> value,bool,int32_t,int32_t){++calls;rows=std::move(value);}
};
namespace mojom {using CenteredIme=Presentation;}
namespace mojo {template<class T>struct AssociatedRemote {T* remote=nullptr;T* operator->(){return remote;}};}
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
};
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
  struct Actions {unsigned invalidations=0;void InvalidateWeakPtrs(){++invalidations;}} actions_;
  void Changed(){}
  void Present(const GURL&,std::u16string,std::vector<InternalPageRow>,bool,int,int,std::string={});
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
  InternalPage page;const GURL route("chromium://settings/update");unsigned invoked=0;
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
  present();assert(sent.rows[0]->image.starts_with("chromium://settings/.image/"+nonce+"/") && sent.rows[0]->gallery);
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
  page.Present(GURL("chromium://settings"),u"Settings",{},true,60,8,"entry-two");commit(page);
  assert(page.contents.controller.loads==2);
  present();assert(page.contents.controller.restores==1);commit(page);
  assert(page.nonce_==nonce&&page.contents.controller.loads==2);
  page.Dispatch(content::WeakDocumentPtr{},current);assert(invoked==3);
  RowReceiver receiver;blink::WebLocalFrame frame;receiver.renderer.frame=&frame;
  frame.document.url=route;frame.document.main.node=std::make_shared<blink::Node>();
  frame.document.main.node->attributes["data-pen-owner"]="current";
  auto send=[&](const std::string& url,const std::string& owner){
    std::vector<mojom::InternalRowPtr> value;value.push_back(mojom::InternalRow::New("id","label","",false,true,false));
    receiver.UpdateInternalPage(url,owner,"title",std::move(value),false,0,0);
  };
  send(route.spec(),"current");assert(blink::dom_calls==1);
  send(route.spec(),"old");frame.parent=&frame;send(route.spec(),"current");
  frame.parent=nullptr;send("https://example.test/","current");
  assert(blink::dom_calls==1);
  // Same-title history entries must keep independent actions after sorting,
  // and a removed entry's old delete token must not address its replacement.
  {
    InternalPage history;
    int selected=-1;
    std::vector<InternalPageRow> entries;
    for(int id=0;id<1024;++id)
      entries.push_back({u"Delete · Example",[&,id]{selected=id;},true,true,{},"delete:"+std::to_string(id)});
    auto refresh=[&]{history.Present(GURL("chromium://history/"),u"History",entries,false,60,8);};
    refresh();commit(history);
    auto token_for=[&](size_t i){return history.tokens_by_id_.at(history.rows_[i].id);};
    const auto first=token_for(0),last=token_for(entries.size()-1);
    std::reverse(entries.begin(),entries.end());entries.pop_back();refresh();
    assert(token_for(0)==last && !history.contents.controller.reloads);
    history.Dispatch(history.committed_document_,last);assert(selected==1023);
    history.Dispatch(history.committed_document_,first);assert(selected==1023);
  }
  if(argc==2)for(bool landscape:{false,true})for(bool dark:{false,true})for(int step:{1,2}) {
    InternalPage preview;
    std::vector<InternalPageRow> model{
      {step==1?u"Hold the display upright":u"Follow the animation",{},false,false},
      {landscape?u"Current orientation: Landscape":u"Current orientation: Portrait",{},false,false},
      {step==1?u"Ready":u"Done",[]{},false,true},{u"Cancel",[]{},false,true}};
    model[0].rotation_demo=step;model[0].rotation_landscape=landscape;
    preview.Present(GURL("chromium://settings/rotation"),u"Orientation",std::move(model),dark,60,12);
    const auto name=std::string(argv[1])+"/calibration-"+(landscape?"wide":"tall")+
        (dark?"-dark-":"-light-")+std::to_string(step)+".html";
    std::ofstream(name)<<preview.html_;
  }
}

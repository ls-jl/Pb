// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// Production presentation/receiver methods; explicit DOM/navigation boundaries.
#include <cassert>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct GURL {
  std::string value;
  GURL()=default;
  GURL(std::string text):value(std::move(text)){}
  bool operator==(const GURL&) const=default;
  bool is_valid()const{return !value.empty();}
  const std::string& spec()const{return value;}
  bool SchemeIs(const char* scheme)const{return value.starts_with(std::string(scheme)+"://");}
};
namespace base {
std::string UTF16ToUTF8(const std::u16string& value){return {value.begin(),value.end()};}
std::string EscapeForHTML(const std::string& value){return value;}
std::string NumberToString(int value){return std::to_string(value);}
struct Uuid {
  static Uuid GenerateRandomV4(){return {};}
  std::string AsLowercaseString(){static int next=0;return std::to_string(++next);}
};
}
namespace blink {
struct WebString {
  std::string value;
  WebString()=default;
  WebString(const char* text):value(text){}
  WebString(std::string text):value(std::move(text)){}
  static WebString FromUtf8(const std::string& text){return WebString(text);}
  std::string Utf8()const{return value;}
  bool Equals(const WebString& other)const{return value==other.value;}
};
struct Node {
  std::map<std::string,std::string> attributes;
  std::vector<std::shared_ptr<Node>> children;
  unsigned writes=0;
};
struct WebElement {
  std::shared_ptr<Node> node;
  bool IsNull()const{return !node;}
  WebString GetAttribute(const WebString& key)const{
    const auto at=node->attributes.find(key.value);
    return at==node->attributes.end()?WebString():WebString(at->second);
  }
  void SetAttribute(const WebString& key,const WebString& value){node->attributes[key.value]=value.value;++node->writes;}
  std::vector<WebElement> QuerySelectorAll(const char*)const{
    std::vector<WebElement> result;for(auto& child:node->children)result.push_back({child});return result;
  }
};
struct WebDocument {
  GURL url;
  WebElement main;
  GURL Url()const{return url;}
  WebElement QuerySelector(const char*)const{return main;}
};
struct WebLocalFrame {
  WebDocument document;
  WebLocalFrame* parent=nullptr;
  WebLocalFrame* Parent(){return parent;}
  WebDocument GetDocument(){return document;}
};
}
struct RendererBoundary {
  blink::WebLocalFrame* frame=nullptr;
  blink::WebLocalFrame* GetWebFrame(){return frame;}
};
struct Receiver {
  RendererBoundary renderer;
  RendererBoundary* render_frame(){return &renderer;}
  virtual void UpdateInternalRows(const std::string&,const std::string&,const std::vector<std::string>&)=0;
};
struct RowReceiver:Receiver {
  PRODUCTION_RECEIVER
};
struct Presentation {
  unsigned calls=0;
  std::string route,owner;
  std::vector<std::string> labels;
  void UpdateInternalRows(const std::string& url,const std::string& token,const std::vector<std::string>& rows){
    ++calls;route=url;owner=token;labels=rows;
  }
};
namespace mojom { using CenteredIme=Presentation; }
namespace mojo {
template<class T> struct AssociatedRemote {T* remote=nullptr;T* operator->(){return remote;}};
}
struct Provider {
  Presentation presentation;
  template<class T>void GetInterface(mojo::AssociatedRemote<T>* result){result->remote=&presentation;}
};
struct Frame {
  Provider provider;
  Provider* GetRemoteAssociatedInterfaces(){return &provider;}
};
struct WeakDocument {
  Frame* frame=nullptr;
  Frame* AsRenderFrameHostIfValid()const{return frame;}
};
namespace content {
enum class ReloadType {NORMAL};
struct NavigationController {
  struct LoadURLParams {explicit LoadURLParams(const GURL&) {}};
  unsigned loads=0,reloads=0;
  void LoadURLWithParams(const LoadURLParams&){++loads;}
  void Reload(ReloadType,bool){++reloads;}
};
}
struct Contents {
  Frame frame;
  GURL committed;
  bool loading=false;
  content::NavigationController controller;
  Frame* GetPrimaryMainFrame(){return &frame;}
  bool IsLoading()const{return loading;}
  const GURL& GetLastCommittedURL()const{return committed;}
  content::NavigationController& GetController(){return controller;}
};
struct InternalPageRow {
  std::u16string text;
  std::function<void()> action;
  bool danger=false,enabled=true;
  GURL destination={};
};
struct InternalPage {
  Contents contents;
  Contents& GetWebContents(){return contents;}
  GURL route_;
  WeakDocument committed_document_;
  std::string nonce_,html_;
  std::vector<InternalPageRow> rows_;
  std::u16string title_;
  bool dark_=false;
  int top_padding_=-1,edge_padding_=-1;
  struct Actions {unsigned invalidations=0;void InvalidateWeakPtrs(){++invalidations;}} actions_;
  void Changed(){}
  void Present(const GURL&,std::u16string,std::vector<InternalPageRow>,bool,int,int);
  void UpdateRows();
  void DidStopLoading();
};
PRODUCTION_PRESENT
PRODUCTION_UPDATE
PRODUCTION_LOADED

int main(){
  InternalPage page;const GURL route("chromium://settings/update");
  unsigned invoked=0;
  std::vector<InternalPageRow> rows{{u"0%",{}},{u"Cancel",[&]{invoked=1;}}};
  auto present=[&]{page.Present(route,u"Updates",rows,false,60,8);};
  present();assert(page.contents.controller.loads==1);
  page.contents.loading=true;
  for(unsigned i=0;i<40;++i){rows[0].text=u"loading";present();}
  assert(page.contents.controller.loads==1 && page.contents.controller.reloads==0);
  page.contents.loading=false;page.contents.committed=route;
  page.committed_document_.frame=&page.contents.frame;page.DidStopLoading();
  auto& sent=page.contents.frame.provider.presentation;
  assert(sent.calls==1 && sent.labels[0]=="loading");
  const auto nonce=page.nonce_;const auto invalidations=page.actions_.invalidations;
  present();assert(sent.calls==1);
  for(unsigned i=0;i<100;++i){rows[0].text=std::u16string(i+1,u'x');present();}
  assert(page.contents.controller.reloads==0 && sent.calls==101 && page.nonce_==nonce);
  assert(page.actions_.invalidations==invalidations);
  rows[1].action=[&]{invoked=2;};present();page.rows_[1].action();assert(invoked==2);
  rows[1].enabled=false;present();assert(page.contents.controller.reloads==1 && page.nonce_!=nonce);
  page.committed_document_={};present();assert(page.contents.controller.reloads==2);

  RowReceiver receiver;blink::WebLocalFrame frame;receiver.renderer.frame=&frame;
  frame.document.url=route;frame.document.main.node=std::make_shared<blink::Node>();
  frame.document.main.node->attributes["data-pen-owner"]="current";
  auto label=std::make_shared<blink::Node>();frame.document.main.node->children.push_back(label);
  auto send=[&](const std::string& text){receiver.UpdateInternalRows(route.spec(),"current",{text});};
  send("50%");assert(label->attributes["data-label"]=="50%" && label->writes==2);
  send("50%");assert(label->writes==2);
  send("<script>text only</script>");assert(label->writes==4);
  receiver.UpdateInternalRows(route.spec(),"old",{"stale"});assert(label->writes==4);
  receiver.UpdateInternalRows(route.spec(),"current",{"wrong","count"});assert(label->writes==4);
  frame.parent=&frame;send("subframe");assert(label->writes==4);frame.parent=nullptr;
  frame.document.url=GURL("https://example.test/");send("web");assert(label->writes==4);
  frame.document.url=GURL("chromium://settings/privacy");send("old page");assert(label->writes==4);
  frame.document.url=route;send(std::string(512*1024+1,'x'));assert(label->writes==4);
  send("100%");assert(label->attributes["data-label"]=="100%" && label->writes==6);
}

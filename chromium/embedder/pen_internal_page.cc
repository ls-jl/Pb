// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_internal_page.h"

#include <optional>
#include <algorithm>
#include <set>
#include <string_view>
#include <utility>

#include "base/containers/span.h"
#include "base/functional/bind.h"
#include "base/strings/escape.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/single_thread_task_runner.h"
#include "base/uuid.h"
#include "pen_browser/pen_centered_ime.mojom.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_entry.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/render_process_host.h"
#include "content/public/browser/web_contents.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "mojo/public/cpp/bindings/associated_remote.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_provider.h"
#include "mojo/public/cpp/system/data_pipe.h"
#include "net/base/net_errors.h"
#include "net/http/http_response_headers.h"
#include "crypto/hash.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/cpp/self_deleting_url_loader_factory.h"
#include "services/network/public/cpp/url_loader_completion_status.h"
#include "services/network/public/mojom/url_loader.mojom.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace pen {
namespace {
class InternalLoaderFactory final : public network::SelfDeletingURLLoaderFactory {
 public:
  using Handler=base::RepeatingCallback<void(const network::ResourceRequest&,
      mojo::PendingReceiver<network::mojom::URLLoader>,mojo::PendingRemote<network::mojom::URLLoaderClient>)>;
  InternalLoaderFactory(mojo::PendingReceiver<network::mojom::URLLoaderFactory>,Handler);
  ~InternalLoaderFactory() override;
  void CreateLoaderAndStart(mojo::PendingReceiver<network::mojom::URLLoader>,int32_t,uint32_t,
      const network::ResourceRequest&,mojo::PendingRemote<network::mojom::URLLoaderClient>,
      const net::MutableNetworkTrafficAnnotationTag&) override;
 private:
  Handler handler_;
};
InternalLoaderFactory::InternalLoaderFactory(mojo::PendingReceiver<network::mojom::URLLoaderFactory> receiver,Handler handler)
    :SelfDeletingURLLoaderFactory(std::move(receiver)),handler_(std::move(handler)){}
InternalLoaderFactory::~InternalLoaderFactory()=default;
void InternalLoaderFactory::CreateLoaderAndStart(mojo::PendingReceiver<network::mojom::URLLoader> receiver,int32_t,uint32_t,
    const network::ResourceRequest& request,mojo::PendingRemote<network::mojom::URLLoaderClient> client,
    const net::MutableNetworkTrafficAnnotationTag&) {
  handler_.Run(request,std::move(receiver),std::move(client));
}
} // namespace
WEB_CONTENTS_USER_DATA_KEY_IMPL(InternalPage);

InternalPage::InternalPage(content::WebContents* contents)
    :content::WebContentsUserData<InternalPage>(*contents),content::WebContentsObserver(contents) {}
InternalPage::~InternalPage()=default;

void InternalPage::Present(const GURL& route,std::u16string title,std::vector<InternalPageRow> rows,
                           bool dark,int top_padding,int edge_padding,std::string entry_key) {
  if (rows.size()>4096) return;
  if (entry_key.empty()) entry_key=route.spec();
  const bool same_page=route==route_ && entry_key==entry_key_;
  std::map<std::string,size_t> occurrences;
  std::map<std::string,std::string> next_tokens;
  std::map<std::string,size_t> next_actions;
  for (size_t i=0;i<rows.size();++i) {
    auto& row=rows[i];
    const auto identity=row.id.empty()?(row.destination.is_valid()?row.destination.spec():base::UTF16ToUTF8(row.text)):row.id;
    const auto serial=occurrences[identity]++;
    row.id=base::HexEncodeLower(crypto::hash::Sha256(route.spec()+"\n"+identity+"\n"+base::NumberToString(serial)));
    if (!row.action || !row.enabled) continue;
    std::string token;
    if (same_page) {
      const auto previous=tokens_by_id_.find(row.id);
      if (previous!=tokens_by_id_.end()) {
        // These two indexes were published together with rows_. Look up the
        // previous action by token, even if it moved within the document.
        const auto& old=rows_[actions_by_token_.at(previous->second)];
        if (old.destination==row.destination && old.action_key==row.action_key)
          token=previous->second;
      }
    }
    if (token.empty()) token=base::Uuid::GenerateRandomV4().AsLowercaseString();

    next_tokens[row.id]=token;next_actions[token]=i;
  }
  auto* frame=GetWebContents().GetPrimaryMainFrame();
  const bool update=same_page && (GetWebContents().IsLoading() ||
      (frame && committed_document_.AsRenderFrameHostIfValid()==frame));
  const bool changed=!same_page || title!=title_ || dark!=dark_ || top_padding!=top_padding_ ||
      edge_padding!=edge_padding_ || rows.size()!=rows_.size() ||
      !std::equal(rows.begin(),rows.end(),rows_.begin(),rows_.end(),[](const auto& a,const auto& b){
        return a.id==b.id && a.text==b.text && a.enabled==b.enabled && a.danger==b.danger &&
            bool(a.action)==bool(b.action) && a.action_key==b.action_key && a.destination==b.destination &&
            a.image==b.image && a.image_mime==b.image_mime && a.gallery==b.gallery && a.image_key==b.image_key &&
            a.rotation_demo==b.rotation_demo && a.rotation_landscape==b.rotation_landscape;
      });
  rows_=std::move(rows);tokens_by_id_=std::move(next_tokens);actions_by_token_=std::move(next_actions);
  title_=title;dark_=dark;top_padding_=top_padding;edge_padding_=edge_padding;
  if (update) {
    if (changed && !GetWebContents().IsLoading()) UpdateRows();
    return;
  }
  actions_.InvalidateWeakPtrs();
  committed_document_={};
  route_=route;
  entry_key_=std::move(entry_key);
  nonce_=base::Uuid::GenerateRandomV4().AsLowercaseString();
  auto& controller=GetWebContents().GetController();
  int restore=-1;
  if (const auto old=history_.find(entry_key_);old!=history_.end()) {
    for (int i=0;i<controller.GetEntryCount();++i)
      if (controller.GetEntryAtIndex(i)->GetUniqueID()==old->second.navigation_id) {
        restore=i;nonce_=old->second.owner;break;
      }
  }
  const auto heading=base::EscapeForHTML(base::UTF16ToUTF8(title));
  html_="<!doctype html><html data-theme="+std::string(dark?"dark":"light")+"><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>"+heading+"</title><style>"
        "html{font:16px sans-serif}body{margin:0;overflow-wrap:anywhere;padding:"+
        base::NumberToString(top_padding)+"px "+base::NumberToString(edge_padding)+"px "+
        base::NumberToString(edge_padding+12)+"px}"
        "main{max-width:680px;margin:auto}h1{font-size:22px;margin:6px 0 14px}"
        "a{display:block;margin:0 0 5px;padding:12px;min-height:24px;line-height:24px;"
        "border-radius:8px;white-space:pre-wrap}a{text-decoration:none;color:inherit;background:var(--row)}"
        "a[data-command=false]{background:transparent;cursor:default}"
        "a img{width:40px;height:40px;object-fit:contain;float:left;margin:0 12px 0 0}"
        "a[data-gallery=true] img{float:none;display:block;width:100%;height:180px;margin:0 0 8px}"
        "a:has(img){min-height:40px}a{overflow:hidden}"
        "a[href]:active,a[href]:focus-visible{outline:2px solid #4285f4;outline-offset:-2px}"
        "@keyframes pen-enter{from{opacity:0}to{opacity:1}}main{animation:pen-enter 120ms ease-out}"
        "@media(prefers-reduced-motion:reduce){main{animation:none}}"
        "#pen-rows:has(a[data-rotation-demo='1'],a[data-rotation-demo='2']) a[data-command=false]{opacity:1}"
        "a[data-rotation-demo]:not([data-rotation-demo='0']){position:relative;min-height:174px;"
        "padding-top:156px;text-align:center;box-sizing:border-box;overflow:visible;opacity:1}"
        "a[data-rotation-demo]:not([data-rotation-demo='0'])::before{content:'Aa';position:absolute;"
        "box-sizing:border-box;left:calc(50% - 26px);top:14px;width:52px;height:128px;"
        "border:3px solid currentColor;border-radius:7px;text-align:center;line-height:44px;"
        "font-size:18px;background:var(--row);transform-origin:center}"
        "a[data-rotation-landscape=true]:not([data-rotation-demo='0'])::before{"
        "left:calc(50% - 64px);top:52px;width:128px;height:52px}"
        "@keyframes pen-calibrate-turn{0%{transform:rotate(0);opacity:0}10%,18%{transform:rotate(0);opacity:1}"
        "68%,86%{transform:rotate(90deg);opacity:1}96%,100%{transform:rotate(90deg);opacity:0}}"
        "a[data-rotation-demo='2']::before{animation:pen-calibrate-turn 2600ms cubic-bezier(.16,1,.3,1) infinite}"
        "@media(max-height:360px){main:has(a[data-rotation-demo='1'],a[data-rotation-demo='2']) h1{font-size:20px;margin:0 0 6px}"
        "#pen-rows:has(a[data-rotation-demo='1'],a[data-rotation-demo='2']){display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 10px;align-items:start}"
        "a[data-rotation-demo]:not([data-rotation-demo='0']){grid-row:span 4;min-height:140px;padding-top:112px}"
        "a[data-rotation-demo]:not([data-rotation-demo='0'])::before{left:calc(50% - 20px);top:10px;width:40px;height:96px;line-height:32px}"
        "a[data-rotation-landscape=true]:not([data-rotation-demo='0'])::before{left:calc(50% - 48px);top:38px;width:96px;height:40px}}"
        "@media(prefers-reduced-motion:reduce){a[data-rotation-demo='2']::before{animation:none;transform:rotate(90deg)}}"
        "[aria-disabled=true]{opacity:.6}.danger{color:var(--danger)}";
  html_+="html[data-theme=dark]{color-scheme:dark;background:#292a2d;color:#e8eaed;--row:#3c4043;--danger:#f28b82}"
         "html[data-theme=light]{color-scheme:light;background:#f1f3f4;color:#202124;--row:#fff;--danger:#a52119}";
  html_+="</style><main data-pen-owner='"+nonce_+"'><h1 id=pen-heading>"+heading+"</h1><section id=pen-rows>";
  for (size_t i=0;i<rows_.size();++i) {
    const auto& row=rows_[i];
    auto label=base::EscapeForHTML(base::UTF16ToUTF8(row.text));
    if(const auto url=ImageUrl(row);!url.empty())label="<img loading=lazy decoding=async alt=\"\" src=\""+
        base::EscapeForHTML(url)+"\">"+label;
    const std::string attrs=(row.danger?std::string(" class='danger'"):std::string())+
        " id=pen-row-"+row.id+" data-command="+(row.action?"true":"false")+
        " aria-disabled="+(row.enabled?"false":"true")+" data-gallery="+(row.gallery?"true":"false")+
        " data-rotation-demo="+base::NumberToString(std::clamp(row.rotation_demo,0,3))+
        " data-rotation-landscape="+(row.rotation_landscape?"true":"false");
    if (row.action && row.enabled) {
      const auto href=row.destination.is_valid()?row.destination.spec():("/.action/"+nonce_+"/"+tokens_by_id_.at(row.id));
      html_+="<a"+attrs+" href=\""+base::EscapeForHTML(href)+"\">"+label+"</a>";
    }
    else
      html_+="<a"+attrs+">"+label+"</a>";
  }
  html_+="</section></main>";
  if (restore==controller.GetCurrentEntryIndex() && restore>=0 && frame &&
      !GetWebContents().IsCrashed() && frame->GetLastCommittedURL()==route_) {
    committed_document_=frame->GetWeakDocumentPtr();UpdateRows();
  } else if (restore>=0) controller.GoToIndex(restore);
  else if (GetWebContents().GetLastCommittedURL()==route_ && same_page)
    controller.Reload(content::ReloadType::NORMAL,false);
  else
    controller.LoadURLWithParams(content::NavigationController::LoadURLParams(route_));
}

void InternalPage::Deactivate() {
  SetInteractive(false);
  committed_document_={};
  route_={};nonce_.clear();rows_.clear();html_.clear();
}

void InternalPage::SetInteractive(bool interactive) {
  if (interactive_==interactive) return;
  interactive_=interactive;
  actions_.InvalidateWeakPtrs();
}

void InternalPage::SetChangedCallback(base::RepeatingClosure changed) { changed_=std::move(changed); }
void InternalPage::Changed() { if (!changed_.is_null()) changed_.Run(); }
void InternalPage::RenderFrameCreated(content::RenderFrameHost*) { Changed(); }
void InternalPage::DidFinishNavigation(content::NavigationHandle* nav) {
  if (nav->IsInPrimaryMainFrame() && nav->HasCommitted()) {
    actions_.InvalidateWeakPtrs();
    committed_document_=!nav->IsErrorPage() && nav->GetURL()==route_ ?
        nav->GetRenderFrameHost()->GetWeakDocumentPtr() : content::WeakDocumentPtr();
    if (auto* entry=GetWebContents().GetController().GetLastCommittedEntry();
        committed_document_.AsRenderFrameHostIfValid() && entry) {
      std::set<int> retained;
      auto& controller=GetWebContents().GetController();
      for (int i=0;i<controller.GetEntryCount();++i)retained.insert(controller.GetEntryAtIndex(i)->GetUniqueID());
      std::erase_if(history_,[&](const auto& item){return !retained.contains(item.second.navigation_id);});
      history_[entry_key_]={entry->GetUniqueID(),nonce_};
    }
  }
  Changed();
}
void InternalPage::LoadProgressChanged(double) { Changed(); }
void InternalPage::DidStartLoading() { Changed(); }
void InternalPage::UpdateRows() {
  auto* frame=GetWebContents().GetPrimaryMainFrame();
  if (!frame || committed_document_.AsRenderFrameHostIfValid()!=frame) return;
  std::vector<mojom::InternalRowPtr> rows;
  for (const auto& row:rows_) {
    const bool command=bool(row.action);
    const auto href=command && row.enabled?(row.destination.is_valid()?row.destination.spec():
        route_.Resolve("/.action/"+nonce_+"/"+tokens_by_id_.at(row.id)).spec()):std::string();
    rows.push_back(mojom::InternalRow::New(row.id,base::UTF16ToUTF8(row.text),href,command,row.enabled,row.danger,
        ImageUrl(row),row.gallery,static_cast<uint8_t>(std::clamp(row.rotation_demo,0,3)),row.rotation_landscape));
  }
  mojo::AssociatedRemote<mojom::CenteredIme> presentation;
  frame->GetRemoteAssociatedInterfaces()->GetInterface(&presentation);
  presentation->UpdateInternalPage(route_.spec(),nonce_,base::UTF16ToUTF8(title_),std::move(rows),dark_,top_padding_,edge_padding_);
}
void InternalPage::DidStopLoading() { UpdateRows(); Changed(); }
void InternalPage::PrimaryMainFrameRenderProcessGone(base::TerminationStatus) {
  actions_.InvalidateWeakPtrs();
  committed_document_={};
  Changed();
}

content::NavigationThrottle::ThrottleCheckResult InternalPage::Navigate(content::NavigationHandle& nav) {
  using Throttle=content::NavigationThrottle;
  if (!route_.is_valid() || !nav.IsInPrimaryMainFrame()) return Throttle::CANCEL_AND_IGNORE;
  const auto& url=nav.GetURL();
  if (!nav.IsRendererInitiated()) return url==route_?Throttle::PROCEED:Throttle::CANCEL_AND_IGNORE;
  auto* frame=GetWebContents().GetPrimaryMainFrame();
  if (!interactive_ || !nav.HasUserGesture() || !url.SchemeIs(kInternalScheme) ||
      url.has_query() || url.has_ref() || url.has_username() || url.has_password() || url.has_port() ||
      !frame || committed_document_.AsRenderFrameHostIfValid()!=frame ||
      frame->GetLastCommittedURL()!=route_ ||
      nav.GetInitiatorFrameToken()!=frame->GetFrameToken() ||
      nav.GetInitiatorProcessId()!=frame->GetProcess()->GetDeprecatedID()) return Throttle::CANCEL_AND_IGNORE;
  auto path=url.path();
  const std::string prefix="/.action/"+nonce_+"/";
  size_t index=rows_.size();
  if (url.host()==route_.host() && path.starts_with(prefix)) {
    const auto action=actions_by_token_.find(std::string(path.substr(prefix.size())));
    if (action!=actions_by_token_.end() && !rows_[action->second].destination.is_valid())index=action->second;
  } else {
    for (size_t i=0;i<rows_.size();++i)
      if (rows_[i].destination==url && rows_[i].enabled) { index=i; break; }
  }
  if (index<rows_.size() && rows_[index].action && rows_[index].enabled) {
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
        base::BindOnce(&InternalPage::Dispatch,actions_.GetWeakPtr(),frame->GetWeakDocumentPtr(),tokens_by_id_.at(rows_[index].id)));
  }
  return Throttle::CANCEL_AND_IGNORE;
}

void InternalPage::Dispatch(content::WeakDocumentPtr document,std::string token) {
  auto* host=GetWebContents().GetPrimaryMainFrame();
  const auto action=actions_by_token_.find(token);
  if (action==actions_by_token_.end())return;
  const auto index=action->second;
  if (!interactive_ || !host || document.AsRenderFrameHostIfValid()!=host || host->GetLastCommittedURL()!=route_ ||
      index>=rows_.size() || !rows_[index].enabled) return;
  auto callback=rows_[index].action;
  if (callback) callback.Run();
}

std::string InternalPage::ImageUrl(const InternalPageRow& row) const {
  if(!row.image || row.image->size()>2*1024*1024 || row.image_key.size()!=64 ||
      row.image_key.find_first_not_of("0123456789abcdef")!=std::string::npos ||
      (row.image_mime!="image/png" && row.image_mime!="image/jpeg" && row.image_mime!="image/webp"))return {};
  return route_.Resolve("/.image/"+nonce_+"/"+row.id+"/"+row.image_key).spec();
}
mojo::PendingRemote<network::mojom::URLLoaderFactory> InternalPage::Factory(content::FrameTreeNodeId id,
    bool images_only,content::GlobalRenderFrameHostId expected_frame) {
  auto* contents=content::WebContents::FromFrameTreeNodeId(id);
  auto* page=contents?FromWebContents(contents):nullptr;
  if (!page || contents->GetPrimaryMainFrame()->GetFrameTreeNodeId()!=id) return {};
  auto handler=base::BindRepeating([](base::WeakPtr<InternalPage> internal,std::string nonce,
                         bool images_only,content::GlobalRenderFrameHostId expected_frame,const network::ResourceRequest& request,
                         mojo::PendingReceiver<network::mojom::URLLoader>,
                         mojo::PendingRemote<network::mojom::URLLoaderClient> client) {
        mojo::Remote<network::mojom::URLLoaderClient> remote(std::move(client));
        if (!internal || !internal->route_.is_valid() || internal->nonce_!=nonce || request.method!="GET") {
          remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_ACCESS_DENIED));return;
        }
        std::string_view body=internal->html_;
        std::string mime="text/html";
        if(images_only) {
          auto* frame=internal->GetWebContents().GetPrimaryMainFrame();
          if(!frame || frame->GetGlobalId()!=expected_frame || internal->committed_document_.AsRenderFrameHostIfValid()!=frame ||
              request.destination!=network::mojom::RequestDestination::kImage) {
            remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_ACCESS_DENIED));return;
          }
          const auto found=std::find_if(internal->rows_.begin(),internal->rows_.end(),[&](const auto& row){return internal->ImageUrl(row)==request.url.spec();});
          if(found==internal->rows_.end() || !found->image) {
            remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_ACCESS_DENIED));return;
          }
          body=found->image->as_string();mime=found->image_mime;
        } else if(request.url!=internal->route_ || body.size()>512*1024) {
          remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_ACCESS_DENIED));return;
        }
        auto response=network::mojom::URLResponseHead::New();
        response->headers=net::HttpResponseHeaders::TryToCreate(
            "HTTP/1.1 200 OK\r\nContent-Type: "+mime+"\r\nCache-Control: no-store\r\n"
            "Content-Security-Policy: default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'; sandbox allow-same-origin\r\n"
            "X-Content-Type-Options: nosniff\r\n\r\n");
        response->mime_type=mime;response->charset="utf-8";
        response->content_length=static_cast<int64_t>(body.size());
        mojo::ScopedDataPipeProducerHandle producer;
        mojo::ScopedDataPipeConsumerHandle consumer;
        if (mojo::CreateDataPipe(static_cast<uint32_t>(body.size()),producer,consumer)!=MOJO_RESULT_OK ||
            producer->WriteAllData(base::as_byte_span(body))!=MOJO_RESULT_OK) {
          remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_INSUFFICIENT_RESOURCES));return;
        }
        producer.reset();
        remote->OnReceiveResponse(std::move(response),std::move(consumer),std::nullopt);
        remote->OnComplete(network::URLLoaderCompletionStatus(net::OK));
      },page->weak_.GetWeakPtr(),page->nonce_,images_only,expected_frame);
  mojo::PendingRemote<network::mojom::URLLoaderFactory> result;
  new InternalLoaderFactory(result.InitWithNewPipeAndPassReceiver(),std::move(handler));
  return result;
}

}  // namespace pen

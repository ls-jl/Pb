// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_internal_page.h"

#include <optional>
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
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/cpp/single_request_url_loader_factory.h"
#include "services/network/public/cpp/url_loader_completion_status.h"
#include "services/network/public/mojom/url_loader.mojom.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace pen {
WEB_CONTENTS_USER_DATA_KEY_IMPL(InternalPage);

InternalPage::InternalPage(content::WebContents* contents)
    :content::WebContentsUserData<InternalPage>(*contents),content::WebContentsObserver(contents) {}
InternalPage::~InternalPage()=default;

void InternalPage::Present(const GURL& route,std::u16string title,std::vector<InternalPageRow> rows,
                           bool dark,int top_padding,int edge_padding) {
  const bool same_style=route==route_ && title==title_ && dark==dark_ &&
      top_padding==top_padding_ && edge_padding==edge_padding_;
  bool same_structure=same_style && rows.size()==rows_.size();
  bool same_text=same_structure;
  for (size_t i=0;same_structure && i<rows.size();++i) {
    const auto& a=rows[i];const auto& b=rows_[i];
    same_structure=bool(a.action)==bool(b.action) && a.destination==b.destination &&
        a.enabled==b.enabled && a.danger==b.danger;
    same_text= same_text && a.text==b.text;
  }
  auto* frame=GetWebContents().GetPrimaryMainFrame();
  if (same_structure && (GetWebContents().IsLoading() ||
      (frame && committed_document_.AsRenderFrameHostIfValid()==frame))) {
    rows_=std::move(rows);
    if (!same_text && !GetWebContents().IsLoading()) UpdateRows();
    return;
  }
  actions_.InvalidateWeakPtrs();
  committed_document_={};
  route_=route;
  title_=title;dark_=dark;top_padding_=top_padding;edge_padding_=edge_padding;
  rows_=std::move(rows);
  nonce_=base::Uuid::GenerateRandomV4().AsLowercaseString();
  const auto heading=base::EscapeForHTML(base::UTF16ToUTF8(title));
  html_="<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>"+heading+"</title><style>"
        "html{font:16px sans-serif}body{margin:0;overflow-wrap:anywhere;padding:"+
        base::NumberToString(top_padding)+"px "+base::NumberToString(edge_padding)+"px "+
        base::NumberToString(edge_padding+12)+"px}"
        "main{max-width:680px;margin:auto}h1{font-size:22px;margin:6px 0 14px}"
        "a,p{display:block;margin:0 0 5px;padding:12px;min-height:24px;line-height:24px;"
        "border-radius:8px;white-space:pre-wrap}a{text-decoration:none;color:inherit;background:var(--row)}"
        "a:active,a:focus-visible{outline:2px solid #4285f4;outline-offset:-2px}p{margin-bottom:6px}"
        "[data-pen-row]::before{content:attr(data-label)}"
        "[aria-disabled=true]{opacity:.6}.danger{color:var(--danger)}";
  html_+=dark?"html{color-scheme:dark;background:#292a2d;color:#e8eaed;--row:#3c4043;--danger:#f28b82}":
              "html{color-scheme:light;background:#f1f3f4;color:#202124;--row:#fff;--danger:#a52119}";
  html_+="</style><main data-pen-owner='"+nonce_+"'><h1>"+heading+"</h1>";
  for (size_t i=0;i<rows_.size();++i) {
    const auto& row=rows_[i];
    const auto label=base::EscapeForHTML(base::UTF16ToUTF8(row.text));
    const std::string attrs=(row.danger?std::string(" class='danger'"):std::string())+
        " data-pen-row data-label=\""+label+"\" aria-label=\""+label+"\"";
    if (row.action && row.enabled) {
      const auto href=row.destination.is_valid()?row.destination.spec():("/.action/"+nonce_+"/"+base::NumberToString(i));
      html_+="<a"+attrs+" href=\""+base::EscapeForHTML(href)+"\"></a>";
    }
    else
      html_+="<p"+attrs+(row.enabled?"":" aria-disabled='true'")+"></p>";
  }
  html_+="</main>";
  auto& controller=GetWebContents().GetController();
  if (GetWebContents().GetLastCommittedURL()==route_)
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
  }
  Changed();
}
void InternalPage::LoadProgressChanged(double) { Changed(); }
void InternalPage::DidStartLoading() { Changed(); }
void InternalPage::UpdateRows() {
  auto* frame=GetWebContents().GetPrimaryMainFrame();
  if (!frame || committed_document_.AsRenderFrameHostIfValid()!=frame) return;
  std::vector<std::string> labels;
  for (const auto& row:rows_) labels.push_back(base::UTF16ToUTF8(row.text));
  mojo::AssociatedRemote<mojom::CenteredIme> presentation;
  frame->GetRemoteAssociatedInterfaces()->GetInterface(&presentation);
  presentation->UpdateInternalRows(route_.spec(),nonce_,labels);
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
    size_t action_index;
    if (base::StringToSizeT(path.substr(prefix.size()),&action_index) &&
        action_index<rows_.size() && !rows_[action_index].destination.is_valid())
      index=action_index;
  } else {
    for (size_t i=0;i<rows_.size();++i)
      if (rows_[i].destination==url && rows_[i].enabled) { index=i; break; }
  }
  if (index<rows_.size() && rows_[index].action && rows_[index].enabled) {
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
        base::BindOnce(&InternalPage::Dispatch,actions_.GetWeakPtr(),frame->GetWeakDocumentPtr(),index));
  }
  return Throttle::CANCEL_AND_IGNORE;
}

void InternalPage::Dispatch(content::WeakDocumentPtr document,size_t index) {
  auto* host=GetWebContents().GetPrimaryMainFrame();
  if (!interactive_ || !host || document.AsRenderFrameHostIfValid()!=host || host->GetLastCommittedURL()!=route_ ||
      index>=rows_.size() || !rows_[index].enabled) return;
  auto action=rows_[index].action;
  if (action) action.Run();
}

mojo::PendingRemote<network::mojom::URLLoaderFactory> InternalPage::Factory(content::FrameTreeNodeId id) {
  auto* contents=content::WebContents::FromFrameTreeNodeId(id);
  auto* page=contents?FromWebContents(contents):nullptr;
  if (!page || contents->GetPrimaryMainFrame()->GetFrameTreeNodeId()!=id) return {};
  auto factory=base::MakeRefCounted<network::SingleRequestURLLoaderFactory>(
      base::BindOnce([](base::WeakPtr<InternalPage> internal,const network::ResourceRequest& request,
                         mojo::PendingReceiver<network::mojom::URLLoader>,
                         mojo::PendingRemote<network::mojom::URLLoaderClient> client) {
        mojo::Remote<network::mojom::URLLoaderClient> remote(std::move(client));
        if (!internal || !internal->route_.is_valid() || request.url!=internal->route_ ||
            request.method!="GET" || internal->html_.size()>512*1024) {
          remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_ACCESS_DENIED));return;
        }
        auto response=network::mojom::URLResponseHead::New();
        response->headers=net::HttpResponseHeaders::TryToCreate(
            "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n"
            "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'; sandbox allow-same-origin\r\n"
            "X-Content-Type-Options: nosniff\r\n\r\n");
        response->mime_type="text/html";response->charset="utf-8";
        response->content_length=static_cast<int64_t>(internal->html_.size());
        mojo::ScopedDataPipeProducerHandle producer;
        mojo::ScopedDataPipeConsumerHandle consumer;
        if (mojo::CreateDataPipe(static_cast<uint32_t>(internal->html_.size()),producer,consumer)!=MOJO_RESULT_OK ||
            producer->WriteAllData(base::as_byte_span(internal->html_))!=MOJO_RESULT_OK) {
          remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_INSUFFICIENT_RESOURCES));return;
        }
        producer.reset();
        remote->OnReceiveResponse(std::move(response),std::move(consumer),std::nullopt);
        remote->OnComplete(network::URLLoaderCompletionStatus(net::OK));
      },page->weak_.GetWeakPtr()));
  mojo::PendingRemote<network::mojom::URLLoaderFactory> result;
  factory->Clone(result.InitWithNewPipeAndPassReceiver());
  return result;
}

}  // namespace pen

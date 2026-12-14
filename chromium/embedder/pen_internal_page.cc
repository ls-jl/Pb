// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// InternalPage::ReportVisibleRows, InternalPage::UpdateRows, InternalPage::Dispatch
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_dino.h"
#include "pen_browser/pen_strings.h"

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
#include "pen_browser/pen_local_keyboard_theme.h"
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
    :content::WebContentsUserData<InternalPage>(*contents),content::WebContentsObserver(contents),
     host_receivers_(contents,this) {}
InternalPage::~InternalPage()=default;

void InternalPage::Present(const GURL& route,std::u16string title,std::vector<InternalPageRow> rows,
                           bool dark,int top_padding,int edge_padding,std::string entry_key,
                           double scale,std::string layout) {
  if (rows.size()>4096) return;
  if (entry_key.empty()) entry_key=route.spec();
  if (!(scale>=.5 && scale<=3)) scale=1;
  if (layout!="wide" && layout!="compact") layout="single";
  // Normalize roles, then join consecutive grouped rows into cards.
  for (auto& row:rows) {
    if (std::find(std::begin(kInternalRowKinds),std::end(kInternalRowKinds),row.kind)==
        std::end(kInternalRowKinds)) row.kind=row.action?"action":"info";
  }
  const auto neighbour=[&](size_t i,int step) -> const InternalPageRow* {
    for (auto j=static_cast<std::ptrdiff_t>(i)+step;j>=0 && j<static_cast<std::ptrdiff_t>(rows.size());j+=step)
      if (rows[j].kind!="remove") return &rows[j];
    return nullptr;
  };
  const InternalPageRow* owner=nullptr;
  for (size_t i=0;i<rows.size();++i) {
    auto& row=rows[i];
    if (row.kind=="remove") {
      row.edge=owner && !owner->edge.empty() ? owner->edge : "single";
      continue;
    }
    const auto* previous=neighbour(i,-1);
    const auto* next=neighbour(i,1);
    const bool before=previous && InternalRowGrouped(previous->kind);
    const bool after=next && InternalRowGrouped(next->kind);
    row.edge=!InternalRowGrouped(row.kind)?"":before&&after?"middle":
        before?"last":after?"first":"single";
    owner=&row;
  }
  // Wide and compact layouts flow plain settings lists into two columns. The
  // break goes between groups where the columns come out most even; a page
  // with a single group is split between rows, as two cards.
  for (auto& row:rows) row.column_break=false;
  const bool listing=layout!="single" && std::none_of(rows.begin(),rows.end(),[](const auto& row) {
    for (const char* kind:{"hero","tile","remove","spacer","loading","primary","danger","search","app","pager","shot","task","empty"})
      if (row.kind==kind) return true;
    return !row.image_key.empty() || row.image!=nullptr;
  });
  if (listing) {
    // Compact pages hide link hints (see the stylesheet).
    const bool hints=layout!="compact";
    const auto weight=[hints](const InternalPageRow& row) {
      if (row.kind=="section") return .6;
      if (row.kind=="note") return .5+row.text.size()/60.;
      if (row.kind=="status" || row.kind=="steps") return 0.;
      const bool detail=!row.detail.empty() && (hints || row.kind!="link");
      return 1.+(detail?.45:0.)+(row.kind=="alert"?.3:0.);
    };
    size_t begin=0;
    while (begin<rows.size() && (rows[begin].kind=="status" || rows[begin].kind=="steps")) ++begin;
    const bool sections=std::count_if(rows.begin()+begin,rows.end(),
        [](const auto& row){return row.kind=="section";})>1;
    double total=0;
    for (size_t i=begin;i<rows.size();++i) total+=weight(rows[i]);
    double before=0,best=total;size_t split=0;
    for (size_t i=begin;i<rows.size();before+=weight(rows[i]),++i) {
      if (i==begin) continue;
      const auto& row=rows[i];
      // Between groups only; on a single-group page also between its rows,
      // or after the card when explanations follow it.
      const bool after_card=InternalRowGrouped(rows[i-1].kind);
      const bool candidate=sections ? row.kind=="section" :
          after_card && (InternalRowGrouped(row.kind) || row.kind=="note" || row.kind=="alert");
      // Ties keep the longer column first.
      if (candidate && std::max(before,total-before)<=best) {best=std::max(before,total-before);split=i;}
    }
    if (split) {
      rows[split].column_break=true;
      // A card cut in two becomes two cards.
      auto& last=rows[split-1];
      if (last.edge=="first") last.edge="single"; else if (last.edge=="middle") last.edge="last";
      auto& first=rows[split];
      if (first.edge=="last") first.edge="single"; else if (first.edge=="middle") first.edge="first";
    }
  }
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
      edge_padding!=edge_padding_ || scale!=scale_ || layout!=layout_ || rows.size()!=rows_.size() ||
      !std::equal(rows.begin(),rows.end(),rows_.begin(),rows_.end(),[](const auto& a,const auto& b){
        return a.id==b.id && a.text==b.text && a.enabled==b.enabled && a.danger==b.danger &&
            bool(a.action)==bool(b.action) && a.action_key==b.action_key && a.destination==b.destination &&
            a.image==b.image && a.image_mime==b.image_mime && a.gallery==b.gallery && a.image_key==b.image_key &&
            a.rotation_demo==b.rotation_demo && a.rotation_landscape==b.rotation_landscape &&
            a.kind==b.kind && a.detail==b.detail && a.value==b.value && a.checked==b.checked &&
            a.edge==b.edge && a.index==b.index && a.column_break==b.column_break;
      });
  rows_=std::move(rows);tokens_by_id_=std::move(next_tokens);actions_by_token_=std::move(next_actions);
  title_=title;dark_=dark;top_padding_=top_padding;edge_padding_=edge_padding;
  scale_=scale;layout_=layout;
  if (update) {
    if (changed && !GetWebContents().IsLoading()) UpdateRows();
    return;
  }
  actions_.InvalidateWeakPtrs();
  committed_document_={};
  const bool scripts_changed=(route_==GURL(kDinoUrl))!=(route==GURL(kDinoUrl));
  route_=route;
  if(scripts_changed)GetWebContents().NotifyPreferencesChanged();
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
  const auto hex=[](uint32_t color) {
    static constexpr char digits[]="0123456789abcdef";
    std::string text="#";
    for (int shift=20;shift>=0;shift-=4) text+=digits[(color>>shift)&15];
    return text;
  };
  const auto variables=[&](bool theme_dark) {
    const auto c=ChromePalette(theme_dark);
    return std::string("color-scheme:")+(theme_dark?"dark":"light")+";--page:"+hex(c.page)+
        ";--card:"+hex(c.card)+";--text:"+hex(c.text)+";--muted:"+hex(c.muted)+
        ";--hairline:"+hex(c.hairline)+";--pressed:"+hex(c.pressed)+";--accent:"+hex(c.accent)+
        ";--accent-text:"+hex(c.accent_text)+";--accent-soft:"+hex(c.accent_soft)+
        ";--accent-pressed:"+hex(KeyboardBlend(c.accent,0xff000000,48))+
        ";--on-accent:"+hex(c.on_accent)+";--danger:"+hex(c.danger)+";--danger-soft:"+hex(c.danger_soft)+
        ";--switch-off:"+hex(KeyboardBlend(c.card,c.muted,theme_dark?120:110))+
        // Caution (not failure): amber, mixed onto the card like danger-soft.
        ";--warning:"+hex(theme_dark?0xfffdd663:0xff8a5300)+
        ";--warning-soft:"+hex(KeyboardBlend(c.card,theme_dark?0xfffdd663:0xfff9ab00,theme_dark?36:40));
  };
  // Every length is in rem: the root size carries the Pen UI scale, so pages
  // follow the panel's physical density while Chromium's DSF stays 1x.
  html_="<!doctype html><html data-theme="+std::string(dark?"dark":"light")+" data-layout="+layout+
        " data-announcements="+(route==GURL(kAnnouncementsUrl)?"true":"false")+
        " style=\"font-size:"+base::NumberToString(16*scale)+"px\"><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>"+heading+"</title><style>"
        "html{font-family:'Noto Sans SC',sans-serif;line-height:1.4;background:var(--page);color:var(--text);"
        "-webkit-tap-highlight-color:transparent}"
        "html[data-theme=dark]{"+variables(true)+"}html[data-theme=light]{"+variables(false)+"}"
        "body{margin:0;overflow-wrap:anywhere;padding:"+
        base::NumberToString(top_padding)+"px "+base::NumberToString(edge_padding)+"px "+
        base::NumberToString(edge_padding+12)+"px}"
        "main{max-width:42.5rem;margin:auto;animation:pen-enter 140ms ease-out}"
        "html:not([data-layout=single]) main{max-width:none}"
        "@keyframes pen-enter{from{opacity:0;transform:translateY(.25rem)}to{opacity:1;transform:none}}"
        "@keyframes pen-spin{to{transform:rotate(1turn)}}"
        // The browser shows the page title in the navigation capsule, so the
        // heading is kept only for the document outline: content starts
        // right under the capsule instead of after a title line.
        "h1{position:absolute;width:1px;height:1px;margin:0;overflow:hidden;clip-path:inset(50%);"
        "white-space:nowrap}"
        // Wizard buttons share one line in the short strip: Cancel, then the
        // primary action at the trailing edge.
        "html[data-layout=compact] #pen-rows:has(>a[data-kind=hero]){grid-auto-flow:row dense}"
        "html[data-layout=compact] #pen-rows:has(>a[data-kind=hero])>a[data-kind=primary]{grid-column:4}"
        "html[data-layout=compact] #pen-rows:has(>a[data-kind=hero])>a[data-kind=action]{grid-column:3}"
        // Four tracks: ordinary rows span all (single) or half (two columns);
        // orientation tiles take two or one track.
        "#pen-rows{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));column-gap:.75rem;align-items:start}"
        "#pen-rows>a{grid-column:1/-1}"
        "html:not([data-layout=single]) #pen-rows>a{grid-column:span 2}"
        "html #pen-rows>a[data-kind=section],html #pen-rows>a[data-kind=steps],html #pen-rows>a[data-kind=note],"
        "html #pen-rows>a[data-kind=status],html #pen-rows>a[data-kind=alert]{grid-column:1/-1}"
        "html:not([data-layout=single]) #pen-rows>a[data-kind=tile]{grid-column:span 1}"
        "#pen-rows>a[data-kind=tile]{grid-column:span 2}"
        "html[data-layout=compact] #pen-rows>a[data-kind=hero]{grid-column:1/span 2;grid-row:span 8}"
        "html[data-layout=compact] #pen-rows:has(>a[data-kind=hero])>a[data-kind=steps],"
        "html[data-layout=compact] #pen-rows:has(>a[data-kind=hero])>a[data-kind=note],"
        "html[data-layout=compact] #pen-rows:has(>a[data-kind=hero])>a[data-kind=alert]{grid-column:3/-1}"
        // Row anatomy: title (text), trailing control (::before), detail (::after).
        "a{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:.75rem;align-items:center;align-content:center;"
        "box-sizing:border-box;min-height:3rem;padding:.625rem 1rem;color:inherit;text-decoration:none;"
        "font-size:1.125rem;white-space:pre-wrap;background:var(--card);position:relative;"
        "transition:background-color 80ms,opacity 80ms}"
        "a::before{grid-column:2;grid-row:1/span 2;color:var(--muted);font-size:1.0625rem;text-align:right}"
        "a::after{content:attr(data-detail);grid-column:1;grid-row:2;font-size:.875rem;line-height:1.35;"
        "color:var(--muted);white-space:pre-wrap}"
        "a[data-detail='']::after{display:none}"
        // Short landscape strips: a link's hint only previews the page it
        // opens, so drop it and fit more destinations without scrolling.
        "html[data-layout=compact] a[data-kind=link]::after{display:none}"
        "a[data-edge=first]{border-radius:.875rem .875rem 0 0}"
        "a[data-edge=last]{border-radius:0 0 .875rem .875rem}"
        "a[data-edge=single]{border-radius:.875rem}"
        "a[data-edge=middle],a[data-edge=last]{background:linear-gradient(var(--hairline),var(--hairline))"
        " no-repeat 1rem 0/calc(100% - 1rem) 1px,var(--card)}"
        "a[data-edge=last],a[data-edge=single]{margin-bottom:.5rem}"
        "html:not([data-layout=single]) a[data-edge]{border-radius:.75rem;background:var(--card);margin-bottom:.375rem}"
        // Two-column lists: whole cards flow top to bottom in each column, so
        // odd-sized groups and taller rows leave no holes. The browser picks
        // the break (data-break); cards keep the single-column look.
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break]){display:block;columns:2;column-gap:.75rem}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a{break-inside:avoid}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-edge]{border-radius:0;margin-bottom:0;background:var(--card)}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-edge=first]{border-radius:.875rem .875rem 0 0}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-edge=last]{border-radius:0 0 .875rem .875rem;margin-bottom:.5rem}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-edge=single]{border-radius:.875rem;margin-bottom:.5rem}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-edge=middle],html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-edge=last]{"
        "background:linear-gradient(var(--hairline),var(--hairline)) no-repeat 1rem 0/calc(100% - 1rem) 1px,var(--card)}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-kind=section]{break-after:avoid}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-break]{break-before:column}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-kind=section][data-break]{padding-top:.25rem}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-kind=section][data-break]:empty{padding:0;height:0}"
        "html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-kind=status],html:not([data-layout=single]) #pen-rows:has(>a[data-break])>a[data-kind=steps]{column-span:all}"
        "a[data-kind=link]::before{content:'\\203a';font-size:1.375rem;line-height:1}"
        "a[data-kind=choice]::before{content:attr(data-value) '\\a0\\a0\\203a'}"
        "a[data-kind=info]{grid-template-columns:auto minmax(0,1fr)}"
        "a[data-kind=info]::before{content:attr(data-value)}"
        "a[data-kind=toggle]::before{content:'';width:2.5rem;height:1.5rem;border-radius:.75rem;"
        "background:radial-gradient(circle at .75rem 50%,#fff .5625rem,transparent .625rem),var(--switch-off);"
        "transition:background 120ms}"
        "a[data-kind=toggle][data-checked=true]::before{background:"
        "radial-gradient(circle at 1.75rem 50%,#fff .5625rem,transparent .625rem),var(--accent)}"
        "a[data-kind=option][data-checked=true]{color:var(--accent-text);font-weight:600}"
        "a[data-kind=option][data-checked=true]::before{content:'\\2713';color:var(--accent-text)}"
        "a[data-kind=section],a[data-kind=note],a[data-kind=steps],a[data-kind=hero]{background:none;min-height:0}"
        "a[data-kind=section]{padding:1rem 1rem .375rem;font-size:.8125rem;font-weight:600;"
        "letter-spacing:.04em;color:var(--muted)}"
        "#pen-rows>a[data-kind=section]:first-child{padding-top:.25rem}"
        // An unlabeled section is only space between groups.
        "a[data-kind=section]:empty{padding:0;height:.5rem}"
        "#pen-rows>a[data-kind=section]:empty:first-child{height:0}"
        "a[data-kind=note]{display:block;padding:.25rem 1rem .75rem;font-size:.875rem;color:var(--muted)}"
        "a[data-kind=alert]{background:var(--danger-soft);color:var(--danger);border-radius:.75rem;"
        "font-size:1rem;margin:.25rem 0 .5rem}"
        // A checked alert is a caution rather than an error.
        "a[data-kind=alert][data-checked=true]{background:var(--warning-soft);color:var(--warning)}"
        "a[data-kind=alert]::after{color:inherit;opacity:.85;font-size:.875rem}"
        "a[data-kind=status]{border-radius:.875rem;padding:1rem;font-size:1.375rem;font-weight:600;margin-bottom:.5rem}"
        "a[data-kind=status]::after{font-size:.9375rem;font-weight:400;margin-top:.25rem}"
        "a[data-kind=status][data-checked=true]::after{color:var(--danger)}"
        "a[data-kind=primary],a[data-kind=danger]{display:flex;align-items:center;justify-content:center;gap:.625rem;"
        "text-align:center;border-radius:1.5rem;margin:.5rem 0}"
        "a[data-kind=primary]{background:var(--accent);color:var(--on-accent);font-weight:600}"
        // Unavailable (installed, waiting for a sensor): a neutral button
        // rather than a faded accent one. Sampling keeps its spinner look.
        "a[data-kind=primary][aria-disabled=true]:not([data-checked=true]){background:var(--card);color:var(--muted);opacity:1}"
        "a[data-kind=primary][href]:active{background:var(--accent-pressed)}"
        "a[data-kind=primary][data-checked=true]::before{content:'';width:1rem;height:1rem;border-radius:50%;"
        "border:2px solid currentColor;border-right-color:transparent;animation:pen-spin .8s linear infinite}"
        "a[data-kind=danger]{color:var(--danger);background:var(--danger-soft);font-weight:600}"
        // Right after a primary/danger button, up to two plain actions read
        // as quiet text buttons ("later", "cancel"); actions elsewhere on
        // the page stay rows in their cards. Red (danger) text stays red.
        // Two columns: a main button starts its own row on the left, so its
        // quiet companion ("cancel", "later") sits beside it.
        // (Not beside the calibration illustration, which places its own.)
        "html:not([data-layout=single]) #pen-rows:not(:has(>a[data-kind=hero]))>a:is([data-kind=primary],[data-kind=danger])"
        "{grid-column:1/span 2}"
        "#pen-rows>:is(a[data-kind=primary],a[data-kind=danger])+a[data-kind=action],"
        "#pen-rows>:is(a[data-kind=primary],a[data-kind=danger])+a[data-kind=action]+a[data-kind=action]"
        "{background:none;justify-content:center;grid-template-columns:auto;color:var(--muted);border-radius:1.5rem}"
        "#pen-rows>:is(a[data-kind=primary],a[data-kind=danger])+a[data-kind=action].danger,"
        "#pen-rows>:is(a[data-kind=primary],a[data-kind=danger])+a[data-kind=action]+a[data-kind=action].danger"
        "{color:var(--danger)}"
        "#pen-rows>:is(a[data-kind=primary],a[data-kind=danger])+a[data-kind=action][aria-disabled=true],"
        "#pen-rows>:is(a[data-kind=primary],a[data-kind=danger])+a[data-kind=action]+a[data-kind=action][aria-disabled=true]"
        "{opacity:.45}"
        "#pen-rows:has(>a[data-kind=hero])>a[data-kind=note]{text-align:center}"
        "a[data-kind=primary]::after,a[data-kind=danger]::after{display:none}"
        "a[data-kind=steps]{grid-template-columns:auto minmax(0,1fr);padding:.25rem .25rem .75rem;"
        "font-size:.875rem;color:var(--muted)}"
        "a[data-kind=steps]::before{content:'';grid-row:1;height:.375rem;border-radius:.1875rem;"
        "background:linear-gradient(90deg,var(--accent) 50%,var(--hairline) 0)}"
        "a[data-kind=steps][data-value='2/2']::before{background:var(--accent)}"
        "a[data-kind=tile]{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:.5rem;"
        "min-height:6.25rem;border-radius:.875rem;margin-bottom:.75rem;font-size:1rem;text-align:center}"
        "a[data-kind=tile]::before{content:'';width:1.375rem;height:2.25rem;box-sizing:border-box;"
        "border:2px solid currentColor;border-top-width:.4375rem;border-radius:.375rem;color:var(--text)}"
        "a[data-kind=tile][data-value='90']::before{transform:rotate(90deg)}"
        "a[data-kind=tile][data-value='180']::before{transform:rotate(180deg)}"
        "a[data-kind=tile][data-value='270']::before{transform:rotate(270deg)}"
        "a[data-kind=tile][data-checked=true]{background:var(--accent-soft);color:var(--accent-text);"
        "box-shadow:inset 0 0 0 2px var(--accent);font-weight:600}"
        "a[data-kind=tile][data-checked=true]::before{color:var(--accent-text)}"
        // Short strips: icon beside the label, one row tall.
        "html[data-layout=compact] a[data-kind=tile]{flex-direction:row;min-height:3rem;gap:.75rem;margin-bottom:.5rem}"
        "html[data-layout=compact] a[data-kind=tile]::before{width:1rem;height:1.625rem;border-top-width:.3125rem;"
        "border-radius:.25rem}"
        // Calibration illustration: a pen body with its display, turned 90deg
        // in step two. Script-free; reduced motion shows the final pose.
        "a[data-kind=hero]{display:flex;flex-direction:column;align-items:center;text-align:center;"
        "padding:.75rem 1rem .25rem;font-size:1.25rem;font-weight:600;gap:1rem}"
        "a[data-kind=hero]::before{content:'';box-sizing:border-box;width:3rem;height:6.5rem;margin:1.5rem 0;"
        "border:3px solid currentColor;border-bottom-width:.5rem;border-radius:.5rem;transform-origin:center;"
        "background:linear-gradient(var(--accent-soft),var(--accent-soft)) 50% 50%/calc(100% - .375rem) calc(100% - .375rem) no-repeat,var(--card)}"
        "a[data-kind=hero][data-rotation-landscape=true]::before{width:8.5rem;height:3rem;margin:3.25rem 0;"
        "border-bottom-width:3px;border-left-width:.75rem;"
        "background-position:right .25rem center;background-size:calc(100% - .75rem) calc(100% - .5rem)}"
        "a[data-kind=hero]::after{display:none}"
        "a[data-kind=hero][data-rotation-demo='2']::after{content:'';display:block;position:absolute;"
        "top:.25rem;left:calc(50% - 5rem);width:10rem;height:10rem;box-sizing:border-box;border-radius:50%;"
        "border:3px solid transparent;border-top-color:var(--accent);border-left-color:var(--accent);"
        "animation:pen-calibrate-arc 2600ms ease-in-out infinite}"
        "@keyframes pen-calibrate-turn{0%{transform:rotate(0);opacity:0}10%,18%{transform:rotate(0);opacity:1}"
        "68%,86%{transform:rotate(-90deg);opacity:1}96%,100%{transform:rotate(-90deg);opacity:0}}"
        "@keyframes pen-calibrate-arc{0%,12%{opacity:0}30%,70%{opacity:1}90%,100%{opacity:0}}"
        "a[data-kind=hero][data-rotation-demo='2']::before{animation:pen-calibrate-turn 2600ms cubic-bezier(.16,1,.3,1) infinite}"
        "html[data-layout=compact] a[data-kind=hero]{font-size:1.125rem;gap:.5rem;padding-top:.25rem}"
        "html[data-layout=compact] a[data-kind=hero]::before{width:2.25rem;height:5rem;margin:1rem 0;"
        "background-position:center;background-size:calc(100% - .375rem) calc(100% - .375rem)}"
        "html[data-layout=compact] a[data-kind=hero][data-rotation-landscape=true]::before{width:6rem;height:2.25rem;"
        "margin:2.375rem 0;background-position:right .25rem center;background-size:calc(100% - .75rem) calc(100% - .5rem)}"
        "html[data-layout=compact] a[data-kind=hero][data-rotation-demo='2']::after{top:-.25rem;"
        "left:calc(50% - 3.75rem);width:7.5rem;height:7.5rem}"
        "a img{width:2.5rem;height:2.5rem;object-fit:contain;float:left;margin:0 .75rem 0 0}"
        "a:has(img){display:block;min-height:3.5rem}a:has(img)::before{display:none}"
        "a:has(img)::after{display:block}"
        "a[data-gallery=true] img{float:none;display:block;width:100%;height:11.25rem;margin:0 0 .5rem}"
        ".danger{color:var(--danger)}"
        // A destructive row in a card is a full row with red text (lists
        // use a trailing x "remove" row instead).
        "a[data-command=false]{cursor:default}"
        "html a[href]:active{background:var(--pressed)}"
        "a[href]:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}"
        "[aria-disabled=true]{opacity:.45}"
        // Card rows keep their card: only the content fades, so a disabled
        // row does not show the page through as a gray block.
        "a[data-edge][aria-disabled=true]{opacity:1;color:var(--muted)}"
        "a[data-edge][aria-disabled=true]::before,a[data-edge][aria-disabled=true]::after{opacity:.45}"
        // Long lists (history, bookmarks): one column on every screen, fixed
        // two-line rows so an unloaded stretch is an exact spacer height, and
        // a trailing x control in each row's card.
        "main:has(>#pen-rows>a[data-kind=remove]),main:has(>#pen-rows>a[data-kind=spacer]){max-width:42.5rem}"
        "#pen-rows:has(>a[data-kind=remove]){grid-template-columns:minmax(0,1fr) auto;column-gap:0}"
        "html #pen-rows:has(>a[data-kind=remove])>a{grid-column:1/-1}"
        "html #pen-rows:has(>a[data-kind=remove])>a:has(+a[data-kind=remove]){grid-column:1}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=remove]{grid-column:2}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge]{height:4rem;min-height:0;margin-bottom:0;"
        "border-radius:0;background:var(--card)}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=last],"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=single]{margin-bottom:.5rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=middle]:not([data-kind=remove]),"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=last]:not([data-kind=remove]){"
        "background:linear-gradient(var(--hairline),var(--hairline)) no-repeat 1rem 0/calc(100% - 1rem) 1px,var(--card)}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=remove][data-edge=middle],html #pen-rows:has(>a[data-kind=remove])>a[data-kind=remove][data-edge=last]{"
        "background:linear-gradient(var(--hairline),var(--hairline)) no-repeat 0 0/100% 1px,var(--card)}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=first]{border-top-left-radius:.875rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=last]{border-bottom-left-radius:.875rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=single]{border-radius:.875rem 0 0 .875rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=remove][data-edge=first]{border-radius:0 .875rem 0 0}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=remove][data-edge=last]{border-radius:0 0 .875rem 0}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=remove][data-edge=single]{border-radius:0 .875rem .875rem 0}"
        // Card rows without an x (a download page's "clear" or folder rows)
        // span both tracks, so they round both of their outer corners.
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=first]:not([data-kind=remove]):not(:has(+a[data-kind=remove]))"
        "{border-top-right-radius:.875rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=last]:not([data-kind=remove]):not(:has(+a[data-kind=remove]))"
        "{border-bottom-right-radius:.875rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-edge=single]:not([data-kind=remove]):not(:has(+a[data-kind=remove]))"
        "{border-radius:.875rem}"
        "#pen-rows:has(>a[data-kind=remove])>a[data-index]:not([data-index='-1']){display:block;"
        "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.5rem;padding:.5rem 1rem}"
        "#pen-rows:has(>a[data-kind=remove])>a[data-index]:not([data-index='-1'])::after{display:block;"
        "overflow:hidden;text-overflow:ellipsis;line-height:1.25rem}"
        "#pen-rows:has(>a[data-kind=remove])>a[data-index]:not([data-index='-1'])::before{display:none}"
        "a[data-kind=remove]{display:flex;align-items:center;justify-content:center;width:3.5rem;"
        "padding:0;font-size:0;color:var(--muted)}"
        "a[data-kind=remove]::before{content:'\\00d7';font-size:1.625rem;line-height:1;color:var(--muted)}"
        "a[data-kind=remove]::after{display:none}"
        "html #pen-rows>a[data-kind=spacer],html #pen-rows>a[data-kind=loading]{grid-column:1/-1}"
        // Unloaded rows above the window read as the same card: blank rows
        // with their hairlines, continuing into the first loaded entry.
        "html #pen-rows>a[data-kind=spacer]{display:block;padding:0;min-height:0;margin:0;"
        "height:calc(attr(data-index type(<number>),0)*4rem);border-radius:.875rem .875rem 0 0;"
        "background:repeating-linear-gradient(transparent 0 calc(4rem - 1px),var(--hairline) calc(4rem - 1px) 4rem) "
        "no-repeat 1rem 0/calc(100% - 1rem) 100%,var(--card)}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=spacer]+a[data-edge],"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=spacer]+a+a[data-kind=remove][data-edge]"
        "{border-top-left-radius:0;border-top-right-radius:0}"
        "a[data-kind=spacer]::before,a[data-kind=spacer]::after{display:none}"
        "a[data-kind=loading]{display:flex;justify-content:center;gap:.5rem;background:none;min-height:3rem;"
        "font-size:.875rem;color:var(--muted)}"
        "a[data-kind=loading]::before{content:'';width:1rem;height:1rem;border-radius:50%;"
        "border:2px solid currentColor;border-right-color:transparent;animation:pen-spin .8s linear infinite}"
        // Extension store. Search: a pill field with a magnifier; the query
        // (data-checked) reads as text, the placeholder as muted.
        "html #pen-rows>a[data-kind=search]{grid-column:1/-1}"
        "a[data-kind=search]{display:flex;align-items:center;gap:.625rem;min-height:2.75rem;border-radius:1.375rem;"
        "padding:.5rem 1rem;margin-bottom:.75rem;color:var(--muted);font-size:1rem}"
        "a[data-kind=search][data-checked=true]{color:var(--text)}"
        // Magnifier from two gradients (no image resources under the CSP):
        // a ring at the top left and a diagonal handle at the bottom right.
        "a[data-kind=search]::before{content:'';flex:none;width:1.125rem;height:1.125rem;background:"
        "radial-gradient(circle at 42% 42%,transparent .3rem,var(--muted) calc(.3rem + .5px),var(--muted) .42rem,"
        "transparent calc(.42rem + .5px)),linear-gradient(45deg,transparent 40%,var(--muted) 40%,var(--muted) 62%,"
        "transparent 62%) no-repeat 100% 100%/.5rem .5rem}"
        "a[data-kind=search]::after{display:none}"
        // Catalogue entry: icon, name over a two-line summary, trailing badge
        // (install state as an accent pill, else the version).
        "a[data-kind=app]{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:.875rem;row-gap:.125rem;"
        "min-height:4.5rem;font-size:1.0625rem;font-weight:600}"
        "a[data-kind=app]:has(img){grid-template-columns:auto minmax(0,1fr) auto}"
        "a[data-kind=app] img{grid-column:1;grid-row:1/span 2;float:none;margin:0;width:2.75rem;height:2.75rem;"
        "border-radius:.625rem;object-fit:cover;background:var(--page)}"
        "a[data-kind=app]::before{display:block;content:attr(data-value);grid-column:2;grid-row:1/span 2;"
        "font-size:.8125rem;font-weight:400;color:var(--muted)}"
        "a[data-kind=app]:has(img)::before{grid-column:3}"
        "a[data-kind=app][data-checked=true]::before{background:var(--accent-soft);color:var(--accent-text);"
        "border-radius:.75rem;padding:.125rem .625rem;font-weight:600}"
        "a[data-kind=app]::after{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;"
        "grid-column:1;grid-row:2;font-weight:400}"
        "a[data-kind=app]:has(img)::after{grid-column:2}"
        "a[data-kind=app][data-edge=middle],a[data-kind=app][data-edge=last]{background:linear-gradient(var(--hairline),"
        "var(--hairline)) no-repeat 4.625rem 0/calc(100% - 4.625rem) 1px,var(--card)}"
        "html:not([data-layout=single]) a[data-kind=app][data-edge]{background:var(--card)}"
        // A package page's header: larger icon and name, no badge; the
        // description below it is body text, not a footnote.
        "a[data-kind=app]:not([data-command=true]){font-size:1.375rem;min-height:5rem}"
        "a[data-kind=app]:not([data-command=true]) img{width:3.5rem;height:3.5rem;border-radius:.875rem}"
        "a[data-kind=app]:not([data-command=true])::after{font-size:.9375rem;-webkit-line-clamp:1}"
        "#pen-rows:has(>a[data-kind=app]:not([data-command=true]))>a[data-kind=primary]{align-self:center}"
        "#pen-rows:has(>a[data-kind=app]:not([data-command=true]))>a[data-kind=note]{color:var(--text);"
        "font-size:1rem;line-height:1.6;padding:.75rem .25rem}"
        // Pager: previous, "1 / 3", next on one line in every layout.
        "html #pen-rows>a[data-kind=pager]{grid-column:span 1;justify-content:center;text-align:center}"
        "html #pen-rows>a[data-kind=pager]:not([data-command=true]){grid-column:span 2;background:none;color:var(--muted)}"
        "a[data-kind=pager]{display:flex;align-items:center;border-radius:.75rem;margin:.25rem 0 .75rem;font-size:1rem}"
        "a[data-kind=pager]::before,a[data-kind=pager]::after{display:none}"
        "a[data-kind=section][data-value=license]{font-size:1.125rem;letter-spacing:0;color:var(--text)}"
        "a[data-kind=note][data-value=license]{font-size:1rem;line-height:1.6;color:var(--text);"
        "padding:.5rem .25rem;white-space:pre-wrap;tab-size:4;unicode-bidi:plaintext}"
        "a[data-kind=pager][data-value=license]{padding:.5rem .125rem;min-width:0}"
        "html #pen-rows:has(>a[data-kind=pager][data-value=license]){column-gap:.25rem;"
        "grid-template-columns:minmax(0,3fr) repeat(2,minmax(0,2fr)) minmax(0,3fr)}"
        // Screenshot: the picture with its caption, as a card.
        "a[data-kind=shot]{display:block;border-radius:.875rem;padding:.5rem;margin-bottom:.75rem;font-size:.875rem;"
        "color:var(--muted)}"
        "a[data-kind=shot] img{border-radius:.5rem;object-fit:contain;background:var(--page)}"
        "a[data-kind=shot]::before{display:none}"
        // Saved page (bookmarks): a rounded letter tile from data-value
        // before the title and host/path; hairlines start after the tile.
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=site][data-index]{padding-left:4.25rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=site][data-index]::before{display:flex;position:absolute;"
        "left:1rem;top:50%;transform:translateY(-50%);width:2.5rem;height:2.5rem;border-radius:.75rem;"
        "align-items:center;justify-content:center;content:attr(data-value);background:var(--accent-soft);"
        "color:var(--accent-text);font-size:1.125rem;font-weight:600;line-height:1}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=site][data-index]::after{white-space:nowrap}"
        // A checked site is unencrypted (store sources): a warning-colored tile.
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=site][data-index][data-checked=true]::before{"
        "background:var(--danger-soft);color:var(--danger)}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=site][data-edge=middle],"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=site][data-edge=last]{"
        "background:linear-gradient(var(--hairline),var(--hairline)) no-repeat 4.25rem 0/calc(100% - 4.25rem) 1px,var(--card)}"
        "html #pen-rows>a[data-kind=spacer]:has(+a[data-kind=site]){background-position:4.25rem 0,0 0;"
        "background-size:calc(100% - 4.25rem) 100%,auto}"
        // Empty state: a centered mark, the message and a hint.
        "a[data-kind=empty]{display:flex;flex-direction:column;align-items:center;justify-content:center;"
        "gap:.5rem;text-align:center;padding:2.5rem 1.5rem;background:none;white-space:normal}"
        "a[data-kind=empty][aria-disabled=true]{opacity:1}"
        "html #pen-rows>a[data-kind=empty]{grid-column:1/-1}"
        "html[data-layout=compact] a[data-kind=empty]{padding:1rem 1.5rem}"
        "a[data-kind=empty]::before{content:'\\2606';display:flex;align-items:center;justify-content:center;"
        "width:3.5rem;height:3.5rem;border-radius:50%;background:var(--accent-soft);color:var(--accent-text);"
        "font-size:1.75rem;line-height:1}"
        "a[data-kind=empty]::after{content:attr(data-detail);display:block;font-size:.875rem;color:var(--muted)}"
        // A value replaces the star (the error page uses "!").
        "a[data-kind=empty]:not([data-value=''])::before{content:attr(data-value);font-weight:700}"
        // Download task: name, status line and a progress bar drawn under
        // the status from data-value (percent; empty when the size is
        // unknown). The trailing mark is the tap action: pause while
        // running, resume (play) when paused or failed.
        "a[data-kind=task]{--progress:attr(data-value type(<number>),0)}"
        "a[data-kind=task]::after{padding-bottom:.625rem;background:linear-gradient(var(--accent),var(--accent))"
        " no-repeat 0 100%/calc(var(--progress)*1%) .1875rem,linear-gradient(var(--hairline),var(--hairline))"
        " no-repeat 0 100%/100% .1875rem}"
        "a[data-kind=task][data-value='']::after{padding-bottom:0;background:none}"
        "a[data-kind=task][href]::before{content:'';width:2rem;height:2rem;border-radius:50%;background:"
        "linear-gradient(90deg,transparent 37%,var(--accent-text) 37% 45%,transparent 45% 55%,var(--accent-text) 55% 63%,"
        "transparent 63%) center/100% 38% no-repeat,var(--accent-soft)}"
        "a[data-kind=task][href][data-checked=true]::before{content:'\\25b6\\fe0e';display:flex;align-items:center;"
        "justify-content:center;font-size:.75rem;color:var(--accent-text);background:var(--accent-soft);text-indent:.125rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=task][data-edge]{height:auto;min-height:4.5rem;"
        "padding-top:.625rem;padding-bottom:.625rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=task]+a[data-kind=remove][data-edge]{height:auto;align-self:stretch}"
        // Pager inside a list with trailing x buttons (two tracks): the page
        // number on its own line, then previous at the start and next at the end.
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=pager]{grid-column:1;justify-self:start;padding:0 1.25rem}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=pager]:not([data-command=true]){grid-column:1/-1;"
        "justify-self:stretch;margin-bottom:0}"
        "html #pen-rows:has(>a[data-kind=remove])>a[data-kind=pager][data-command=true]+a[data-kind=pager]{grid-column:2}"
        "html[data-announcements=true] #pen-rows>a[data-kind=section]{font-size:1.25rem;color:var(--text)}"
        "html[data-announcements=true] #pen-rows>a[data-kind=note][data-value=body]{font-size:1.125rem;line-height:1.6;color:var(--text)}"
        "html[data-announcements=true] #pen-rows>a[data-kind=pager]{grid-column:span 2;padding:.5rem .25rem}"
        "html[data-announcements=true] #pen-rows>a[data-kind=pager][data-value=position]{grid-column:1/-1;margin-bottom:0;background:none;color:var(--muted)}"
        "@media(prefers-reduced-motion:reduce){main,a::before,a::after{animation:none!important;transition:none}"
        "a[data-kind=hero][data-rotation-demo='2']::before{transform:rotate(-90deg)}}";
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
        " data-rotation-landscape="+(row.rotation_landscape?"true":"false")+
        " data-kind="+row.kind+(row.edge.empty()?std::string():" data-edge="+row.edge)+
        " data-checked="+(row.checked?"true":"false")+
        " data-detail=\""+base::EscapeForHTML(base::UTF16ToUTF8(row.detail))+"\""+
        " data-value=\""+base::EscapeForHTML(base::UTF16ToUTF8(row.value))+"\""+
        " data-index="+base::NumberToString(std::clamp(row.index,-1,1<<24))+
        (row.column_break?" data-break=true":"");
    if (row.action && row.enabled) {
      const auto href=row.destination.is_valid()?row.destination.spec():("/.action/"+nonce_+"/"+tokens_by_id_.at(row.id));
      html_+="<a"+attrs+" href=\""+base::EscapeForHTML(href)+"\">"+label+"</a>";
    }
    else
      html_+="<a"+attrs+">"+label+"</a>";
  }
  html_+="</section></main>";
  if(route_==GURL(kDinoUrl))html_=DinoPage(title==Localized("dino",true),false,top_padding,edge_padding,nonce_);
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
void InternalPage::SetVisibleRowsCallback(base::RepeatingCallback<void(int,int)> visible) {
  visible_rows_=std::move(visible);
}
void InternalPage::BindHost(mojo::PendingAssociatedReceiver<mojom::InternalPageHost> receiver,
                            content::RenderFrameHost* frame) {
  auto* contents=frame?content::WebContents::FromRenderFrameHost(frame):nullptr;
  auto* page=contents?FromWebContents(contents):nullptr;
  if (page && frame->IsInPrimaryMainFrame()) page->host_receivers_.Bind(frame,std::move(receiver));
}
void InternalPage::ReportVisibleRows(const std::string& route,const std::string& owner,int32_t first,int32_t last) {
  // Only the committed, current owner document may steer list loading.
  auto* sender=host_receivers_.GetCurrentTargetFrame();
  auto* frame=GetWebContents().GetPrimaryMainFrame();
  if (!sender || sender!=frame || committed_document_.AsRenderFrameHostIfValid()!=frame ||
      route!=route_.spec() || owner!=nonce_ || first<0 || last<first || last>(1<<24) ||
      visible_rows_.is_null()) return;
  visible_rows_.Run(first,last);
}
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
        ImageUrl(row),row.gallery,static_cast<uint8_t>(std::clamp(row.rotation_demo,0,3)),row.rotation_landscape,
        row.kind,base::UTF16ToUTF8(row.detail),base::UTF16ToUTF8(row.value),row.checked,row.edge,
        std::clamp(row.index,-1,1<<24),row.column_break));
  }
  mojo::AssociatedRemote<mojom::CenteredIme> presentation;
  frame->GetRemoteAssociatedInterfaces()->GetInterface(&presentation);
  presentation->UpdateInternalPage(route_.spec(),nonce_,base::UTF16ToUTF8(title_),std::move(rows),dark_,top_padding_,edge_padding_,
      static_cast<float>(scale_),layout_);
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
        const bool game=!images_only && internal->route_==GURL(kDinoUrl);
        const std::string csp=game?std::string(kDinoCsp)+"; frame-ancestors 'none'; sandbox allow-scripts":
            "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'; sandbox allow-same-origin";
        response->headers=net::HttpResponseHeaders::TryToCreate(
            "HTTP/1.1 200 OK\r\nContent-Type: "+mime+"\r\nCache-Control: no-store\r\n"
            "Content-Security-Policy: "+csp+"\r\n"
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

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute production binders/registrations with Mojo and RFH boundary doubles."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
client=(ROOT/'chromium/embedder/pen_browser_client_extensions.cc').read_text()
stub=r'''
#pragma once
#include <cassert>
#include <cerrno>
#include <functional>
#include <type_traits>
#include <utility>
#include <fcntl.h>
#include <unistd.h>
namespace blink::mojom {struct BadgeService{};enum class AncestorFrameType{kNormalFrame,kFencedFrame};}
namespace mojo {
inline int bad_messages=0;
inline void ReportBadMessage(const char*){++bad_messages;}
template<class T>class PendingReceiver {
 public:
  explicit PendingReceiver(int fd):fd_(fd){}
  PendingReceiver(PendingReceiver&& other):fd_(std::exchange(other.fd_,-1)){}
  ~PendingReceiver(){reset();}
  void reset(){if(fd_>=0)close(std::exchange(fd_,-1));}
 private:int fd_;
};
template<class C>struct BinderMapWithContext {
  bool extensions=false;
  std::function<void(C,PendingReceiver<blink::mojom::BadgeService>)> badge;
  template<class I,class F>void Add(F handler){static_assert(std::is_same_v<I,blink::mojom::BadgeService>);badge=handler;}
};
}
namespace content {
struct BrowserContext{};
struct RenderFrameHost{bool fenced=false;bool IsNestedWithinFencedFrame()const{return fenced;}};
struct ServiceWorkerVersionBaseInfo{blink::mojom::AncestorFrameType ancestor_frame_type;};
}
namespace base {template<class F>F BindRepeating(F handler){return handler;}}
'''
fixture=r'''
#include "stubs.h"
#include "pen_browser/pen_badging.h"
namespace pen {
namespace extensions_content {
void RegisterBrowserInterfaceBindersForFrame(content::RenderFrameHost*,mojo::BinderMapWithContext<content::RenderFrameHost*>* map){map->extensions=true;}
void RegisterBrowserInterfaceBindersForServiceWorker(content::BrowserContext*,const content::ServiceWorkerVersionBaseInfo&,
    mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&>* map){map->extensions=true;}
}
class BrowserClient {
 public:
  void RegisterBrowserInterfaceBindersForFrame(content::RenderFrameHost*,mojo::BinderMapWithContext<content::RenderFrameHost*>*);
  void RegisterBrowserInterfaceBindersForServiceWorker(content::BrowserContext*,const content::ServiceWorkerVersionBaseInfo&,
      mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&>*);
};
FRAME
WORKER
}
int main(){
 pen::BrowserClient browser;content::RenderFrameHost frame;content::BrowserContext context;
 content::ServiceWorkerVersionBaseInfo worker{blink::mojom::AncestorFrameType::kNormalFrame};
 mojo::BinderMapWithContext<content::RenderFrameHost*> frames;
 mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&> workers;
 browser.RegisterBrowserInterfaceBindersForFrame(&frame,&frames);
 browser.RegisterBrowserInterfaceBindersForServiceWorker(&context,worker,&workers);
 assert(frames.extensions && frames.badge && workers.extensions && workers.badge);
 for(bool fenced:{false,true})for(int i=0;i<64;++i) {
  frame.fenced=fenced;worker.ancestor_frame_type=fenced?blink::mojom::AncestorFrameType::kFencedFrame:blink::mojom::AncestorFrameType::kNormalFrame;
  for(bool service_worker:{false,true}) {
   int fds[2];assert(pipe(fds)==0);int before=mojo::bad_messages;
   if(service_worker)workers.badge(worker,mojo::PendingReceiver<blink::mojom::BadgeService>(fds[0]));
   else frames.badge(&frame,mojo::PendingReceiver<blink::mojom::BadgeService>(fds[0]));
   assert(fcntl(fds[0],F_GETFD)==-1 && errno==EBADF);close(fds[1]);
   assert(mojo::bad_messages==before+(fenced?1:0));
  }
 }
}
'''
with tempfile.TemporaryDirectory(prefix='pb-badging-') as folder:
    root=Path(folder);(root/'stubs.h').write_text(stub)
    for name in ('mojo/public/cpp/bindings/pending_receiver.h',
                 'third_party/blink/public/mojom/badging/badging.mojom.h',
                 'content/public/browser/render_frame_host.h',
                 'content/public/browser/service_worker_version_base_info.h',
                 'mojo/public/cpp/bindings/message.h'):
        upstream=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
        declaration=name[:-2] if name.endswith('.mojom.h') else name
        assert (upstream/declaration).is_file(), 'Missing real Chromium declaration: '+declaration
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('#include "stubs.h"\n')
    (root/'pen_browser').mkdir();(root/'pen_browser/pen_badging.h').symlink_to(ROOT/'chromium/embedder/pen_badging.h')
    cpp=root/'test.cc';binary=root/'test'
    cpp.write_text(fixture.replace('FRAME',method(client,'void BrowserClient::RegisterBrowserInterfaceBindersForFrame('))
                         .replace('WORKER',method(client,'void BrowserClient::RegisterBrowserInterfaceBindersForServiceWorker(')))
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),str(cpp),
        str(ROOT/'chromium/embedder/pen_badging.cc'),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production badging registration/binders: frame/worker covered, fenced rejection retained, receivers closed; Mojo boundary mocked')

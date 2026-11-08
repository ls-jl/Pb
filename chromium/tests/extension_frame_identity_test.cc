// Actual production helper; Content/extension IPC boundaries are explicit mocks.
#include <cassert>
#include <compare>
#include <functional>
#include <iostream>
#include <map>
#include <vector>
#define WEB_CONTENTS_USER_DATA_KEY_DECL()
namespace base {using ProcessId=int;}
namespace content {
struct GlobalRenderFrameHostId {int value=1;auto operator<=>(const GlobalRenderFrameHostId&)const=default;};
struct Process {base::ProcessId pid=50;int Pid()const{return pid;}};
struct RenderProcessHost {Process process;const Process& GetProcess(){return process;}};
struct RenderFrameHost {
  bool live=true;GlobalRenderFrameHostId id;RenderProcessHost process;
  bool IsRenderFrameLive()const{return live;}
  auto GetGlobalId()const{return id;}
  RenderProcessHost* GetProcess(){return &process;}
};
struct WebContents {
  std::vector<RenderFrameHost*> frames;
  template<class F> void ForEachRenderFrameHost(F callback){for(auto* frame:frames)callback(frame);}
};
struct WebContentsObserver {
  explicit WebContentsObserver(WebContents* contents):contents(contents){}
  virtual ~WebContentsObserver()=default;
  virtual void WebContentsDestroyed(){}
  virtual void RenderFrameCreated(RenderFrameHost*){}
  virtual void RenderFrameDeleted(RenderFrameHost*){}
  WebContents* web_contents(){return contents;}
  WebContents* contents;
};
template<class T> struct WebContentsUserData {explicit WebContentsUserData(WebContents&) {}};
}
namespace ext {struct ScriptExecutor {explicit ScriptExecutor(content::WebContents*){}};}
struct Receiver {
  int assigned=-1,tab_calls=0,window_calls=0,window=-1;
  void SetTabId(int id){assert(assigned==-1 && id>=0);assigned=id;++tab_calls;}
  void UpdateBrowserWindowId(int id){assert(id>=0);window=id;++window_calls;}
};
namespace extensions_content {
struct Observer {
  std::map<content::GlobalRenderFrameHostId,Receiver> receivers;
  Receiver* GetLocalFrame(content::RenderFrameHost* frame){return &receivers[frame->id];}
};
Observer observer;
Observer* GetForWebContents(content::WebContents*){return &observer;}
}
namespace pen {
int unregisters=0;
void UnregisterExtensionsWebContents(content::WebContents*){++unregisters;}
PRODUCTION_HELPER
}
int main() {
  content::RenderFrameHost root,child;child.id.value=2;
  content::WebContents contents;contents.frames={&root,&child};
  pen::PenExtensionTabHelper helper(&contents);
  helper.RenderFrameCreated(&root);  // No positive identity yet.
  assert(extensions_content::observer.receivers.empty());
  helper.SetIdentity(1,1);
  auto& first=extensions_content::observer.receivers[root.id];
  auto& sub=extensions_content::observer.receivers[child.id];
  assert(first.tab_calls==1 && sub.tab_calls==1);
  helper.RenderFrameCreated(&root);helper.SetIdentity(1,2);
  assert(first.tab_calls==1 && sub.tab_calls==1 && first.window==2);
  const auto windows=first.window_calls;
  helper.SetIdentity(-1,-1);helper.RenderFrameCreated(&root);
  assert(first.tab_calls==1 && first.window_calls==windows);
  helper.SetIdentity(1,3);assert(first.tab_calls==1 && first.window==3);
  root.process.process.pid=51;first.assigned=-1;  // Actual new renderer receiver.
  helper.RenderFrameCreated(&root);assert(first.tab_calls==2 && first.assigned==1);
  helper.RenderFrameDeleted(&child);sub.assigned=-1;
  helper.RenderFrameCreated(&child);assert(sub.tab_calls==2);
  helper.WebContentsDestroyed();assert(pen::unregisters==1);
  auto calls=first.window_calls;helper.SetIdentity(1,4);helper.RenderFrameCreated(&root);
  assert(first.window_calls==calls);
  std::cout<<"Actual extension frame helper: invalid/unregister suppressed, duplicate single assignment, new renderer/frame and destroy passed\n";
}

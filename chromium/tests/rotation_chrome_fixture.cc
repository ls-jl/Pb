// Fresh test setup: ordinary UI cases start empty; explicit lifecycle mode seeds
// offline tabs/stacks for repeated native restore/exit, not tab-creation evidence.
#include "pen_browser_store.h"
#include "pen_web_dialog_state.h"
#include <cerrno>
#include <iostream>
#include <sys/stat.h>

int main(int argc,char** argv) {
  const bool departure=argc==4 && std::string(argv[3])=="departure";
  const bool send_software=argc==4 && std::string(argv[3])=="capture-send-software";
  const bool shader_cache=argc==4 && std::string(argv[3])=="shader-cache";
  const bool send_gpu_soak=argc==4 && std::string(argv[3])=="capture-send-y07-gpu-soak";
  const bool send_gpu_loss=argc==4 && (send_gpu_soak || std::string(argv[3])=="capture-send-y07-gpu-loss" || std::string(argv[3])=="capture-send-y07-gpu-loss-rotated");
  const bool y07_send=argc==4 && (send_gpu_loss || std::string(argv[3])=="capture-send-y07" || std::string(argv[3])=="capture-send-y07-rotated");
  const bool y07=argc==4 && (y07_send || std::string(argv[3])=="capture-frame-y07" || std::string(argv[3])=="capture-frame-y07-rotated");
  const bool portrait=argc==4 && (send_gpu_soak || std::string(argv[3])=="capture-send-y07-gpu-loss" || std::string(argv[3])=="capture-send-y07" || std::string(argv[3])=="capture-portrait" || std::string(argv[3])=="capture-frame-portrait" || std::string(argv[3])=="capture-frame-y07");
  const bool capture_frame=(y07 && !y07_send) || (argc==4 && (std::string(argv[3])=="capture-frame" || std::string(argv[3])=="capture-frame-portrait"));
  const bool capture_send=send_software || y07_send || (argc==4 && std::string(argv[3])=="capture-send");
  const bool ime_long=argc==4 && std::string(argv[3])=="ime-long";
  const bool capture=portrait || capture_frame || capture_send || (argc==4 && std::string(argv[3])=="capture");
  if(argc!=3 && !departure && !capture && !ime_long && !shader_cache)return 2;
  const std::string directory=argv[1],url=argv[2];
  const bool lifecycle=argc==3 && url=="--lifecycle";
  const bool ordinary=argc==3 && url=="--ordinary-ui";
  if(capture || ime_long) {
    const std::string prefix=ime_long?"http://127.0.0.1:49153/ime-controls.html?long=1&ordinary=1&session=":capture_send?
        "http://127.0.0.1:49153/remote-rtc-seat.html?role=sender&producer=pen&source=capture&session=":
        std::string("http://127.0.0.1:49153/")+(capture_frame?"capture-frame.html":"capture-ordinary.html")+"?session=";
    const std::string suffix=capture_frame?"&ordinary=1":send_gpu_soak?"&gpu_loss=1&soak=900":send_gpu_loss?"&gpu_loss=1":send_software?"&encoder=software":"";
    if(url.compare(0,prefix.size(),prefix) || url.size()!=prefix.size()+32+suffix.size() ||
        url.substr(prefix.size(),32).find_first_not_of("0123456789abcdef")!=std::string::npos ||
        url.substr(prefix.size()+32)!=suffix)return 2;
  }
  if(!capture && !ime_long && !lifecycle && !ordinary && (url.find("http://")!=0 || url.find("/rotation-seat.html")==std::string::npos ||
      url.find_first_of("\r\n")!=std::string::npos))return 2;
  struct stat info;
  if(!lstat((directory+"/browser.sqlite3").c_str(),&info) || errno!=ENOENT)return 3;
  pen::BrowserStore store;pen::BrowserSnapshot state;
  if(!store.Open(directory,"") || !store.Load(false,&state) || state.profile.id!=1 || !state.tabs.empty())return 4;
  if(lifecycle) {
    std::vector<pen::StoredTab> tabs;
    for(int id=1;id<=8;++id) {
      const std::string marker=std::to_string(id);
      pen::StoredTab tab;tab.id=id;tab.url="about:blank#lifecycle-"+marker;
      tab.title="Lifecycle "+marker;tab.active=id==4;
      tab.back={"about:blank#back-"+marker+"-0","about:blank#back-"+marker+"-1"};
      tab.forward={"about:blank#forward-"+marker+"-0","about:blank#forward-"+marker+"-1"};
      tabs.push_back(std::move(tab));
    }
    int64_t spare=0;
    if(!store.SetSettings(1,{{"home_url","about:blank"},{"restore_tabs","1"},{"language","zh-CN"}}) ||
        !store.SetGlobal("toolbar_auto_hide","0") || !store.SaveSession(1,tabs,9,0) ||
        !store.CreateProfile("Lifecycle spare",&spare) || spare!=2 ||
        !store.ToggleBookmark(1,"https://lifecycle.invalid/bookmark","Lifecycle bookmark") ||
        store.RecordVisit(1,"https://lifecycle.invalid/history","Lifecycle history")<=0)return 5;
    std::cout<<"LIFECYCLE_FIXTURE_READY\n";
    return 0;
  }
  const std::string home=ordinary ? "about:blank" : departure ? url.substr(0,url.find("/rotation-seat.html"))+"/dialog-seat.html?leave=1" : url;
  if(!store.SetSetting(1,"home_url",home) || !store.SetGlobal("toolbar_auto_hide","0"))return 5;
  if(shader_cache) {
    int64_t second=0;
    if(!store.CreateProfile("CACHE SECOND",&second) || second!=2 || !store.SetSetting(second,"home_url",home))return 5;
    std::cout<<"SHADER_CACHE_FIXTURE_READY\n";return 0;
  }
  if(ime_long){std::cout<<"IME_LONG_FIXTURE_READY\n";return 0;}
  if(capture) {
    const int width=y07?(portrait?568:1210):(portrait?266:960),height=y07?(portrait?1210:568):(portrait?960:266);
    const auto bounds=pen::WebDialogBounds(width,height,false,true);
    std::cout<<"CAPTURE_UI_FIXTURE_READY\n{\"panel\":["<<width<<','<<height<<"],\"toolbar\":"<<(portrait?80:44)<<",\"allow\":["<<bounds.accept.x<<','<<bounds.accept.y<<','<<bounds.accept.width<<','<<bounds.accept.height
        <<"],\"deny\":["<<bounds.cancel.x<<','<<bounds.cancel.y<<','<<bounds.cancel.width<<','<<bounds.cancel.height<<"]}\n";
    return 0;
  }
  std::cout<<(ordinary ? "ORDINARY_UI_FIXTURE_READY\n" : "ROTATION_CHROME_FIXTURE_READY\n");
}

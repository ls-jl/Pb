// Test-only startup data. Uses the production store and refuses an existing DB.
#include "pen_browser_store.h"
#include <cerrno>
#include <iostream>
#include <sys/stat.h>

int main(int argc,char** argv) {
  bool library=argc==4 && std::string(argv[3])=="library";
  bool departure=argc==4 && std::string(argv[3])=="departure";
  bool crash=argc==4 && std::string(argv[3])=="crash";
  if(argc!=3 && !library && !departure && !crash) return 2;
  std::string directory=argv[1],url=argv[2];
  if(url.find("http://")!=0 || url.find(crash?"/ime-controls.html?crash=1":departure?"/dialog-seat.html?leave=1":library?"/library-seat.html":"/settings-seat.html") == std::string::npos ||
      url.find_first_of("\r\n")!=std::string::npos) return 2;
  struct stat info;
  if(!lstat((directory+"/browser.sqlite3").c_str(),&info) || errno!=ENOENT) return 3;
  pen::BrowserStore store;
  pen::BrowserSnapshot state;
  if(!store.Open(directory,"") || !store.Load(false,&state) || state.profile.id!=1 || !state.tabs.empty()) return 4;
  if(!store.SetSetting(1,"home_url",url+(crash?"&home=1":departure?"":library?"?page=home":"?home=initial"))) return 5;
  if(library || departure || crash) {std::cout<<"STARTUP_FIXTURE_CREATED\n";return 0;}
  std::vector<pen::StoredTab> tabs(2);
  for(size_t i=0;i<tabs.size();++i) {
    tabs[i].id=i+1;tabs[i].url=url+"?tab="+std::to_string(i+1);
    tabs[i].title="Owned startup fixture";tabs[i].active=i==1;
  }
  if(!store.SaveSession(1,tabs,3,0)) return 6;
  std::cout<<"STARTUP_FIXTURE_CREATED\n";
}

// Fresh, synthetic data for full-engine storage-error tests; never opens an
// existing directory. Uses the production BrowserStore and its actual schema.
#include "pen_browser_store.h"
#include <cerrno>
#include <sys/stat.h>

int main(int argc,char** argv) {
  if(argc!=2 || argv[1][0]!='/')return 2;
  struct stat info;
  if(!lstat(argv[1],&info) || errno!=ENOENT)return 3;
  umask(0077);
  pen::BrowserStore store;pen::BrowserSnapshot state;
  if(!store.Open(argv[1],"") || !store.Load(false,&state) || state.profile.id!=1 || !state.tabs.empty())return 4;
  pen::StoredTab first,second;
  first.id=1;first.url="about:blank#first";first.active=true;
  first.title="Retained first";first.back={"about:blank#back"};first.forward={"about:blank#forward"};
  second.id=2;second.url="about:blank#second";second.title="Retained second";
  int64_t spare=0;
  if(!store.SetGlobal("session_profile_mode","persistent") ||
      !store.SetSetting(1,"home_url","about:blank") || !store.SetGlobal("toolbar_auto_hide","0") ||
      !store.CreateProfile("Retained spare",&spare) || spare!=2 ||
      !store.SaveSession(1,{first,second},3,0) ||
      !store.ToggleBookmark(1,"https://storage.invalid/bookmark","Retained bookmark") ||
      store.RecordVisit(1,"https://storage.invalid/visit","Retained visit")<=0)return 5;
  return 0;
}

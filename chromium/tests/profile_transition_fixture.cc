// Diagnostic-only fresh data/short writer lock; never part of the runtime.
#include "pen_browser_store.h"
#include <cerrno>
#include <fcntl.h>
#include <iostream>
#include <sqlite3.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

int main(int argc,char** argv) {
  if((argc==4 || (argc==5 && std::string(argv[4])=="legacy")) && std::string(argv[1])=="seed") {
    const std::string directory=argv[2],url=argv[3];
    if(url.find("http://")!=0 || url.find("/data-seat.html?marker=base")==std::string::npos ||
        url.find_first_of("\r\n")!=std::string::npos)return 2;
    struct stat info;
    if(!lstat((directory+"/browser.sqlite3").c_str(),&info) || errno!=ENOENT)return 3;
    pen::BrowserStore store;pen::BrowserSnapshot state;
    if(!store.Open(directory,"") || !store.Load(false,&state) || state.profile.id!=1 || !state.tabs.empty())return 4;
    if(!store.SetSetting(1,"home_url",url))return 5;
    for(const auto* name:{"LEFT","RIGHT"}) {
      int64_t id=0;
      if(!store.CreateProfile(name,&id) || !store.SetSetting(id,"home_url",url))return 6;
    }
    if(argc==5 && !store.SetGlobal("pen_delete_profile","2"))return 6;
    std::cout<<"PROFILE_TRANSITION_FIXTURE_READY\n";return 0;
  }
  if(argc==5 && std::string(argv[1])=="lock") {
    sqlite3* database=nullptr;
    if(sqlite3_open_v2(argv[2],&database,SQLITE_OPEN_READWRITE|SQLITE_OPEN_NOMUTEX,nullptr)!=SQLITE_OK){sqlite3_close(database);return 7;}
    sqlite3_busy_timeout(database,1000);
    if(sqlite3_exec(database,"BEGIN IMMEDIATE",nullptr,nullptr,nullptr)!=SQLITE_OK){sqlite3_close(database);return 8;}
    // Only a writer lock, no INSERT/UPDATE or schema/data modification.
    const std::string temporary=std::string(argv[3])+".pending";
    const std::string payload="{\"pid\":"+std::to_string(getpid())+"}";
    struct stat existing;
    if(!lstat(argv[3],&existing) || errno!=ENOENT){sqlite3_close(database);return 9;}
    int ready=open(temporary.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(ready<0 || write(ready,payload.data(),payload.size())!=static_cast<ssize_t>(payload.size())){
      if(ready>=0)close(ready);
      sqlite3_exec(database,"ROLLBACK",nullptr,nullptr,nullptr);sqlite3_close(database);return 9;
    }
    close(ready);
    if(rename(temporary.c_str(),argv[3])){sqlite3_close(database);return 9;}
    alarm(10);
    const timespec pause={0,1000000};
    while(access(argv[4],F_OK))nanosleep(&pause,nullptr);
    const bool ok=sqlite3_exec(database,"ROLLBACK",nullptr,nullptr,nullptr)==SQLITE_OK;
    sqlite3_close(database);return ok?0:10;
  }
  return 2;
}

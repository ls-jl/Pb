// Actual context filesystem prologue/factory and key helper. Base filesystem,
// entropy and the constructed network/crypto context are explicit boundaries.
#include "pen_cookie_key.h"
#include "pen_guest_directory.h"
#include "pen_profile_path.h"
#include <cassert>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <utility>

struct CheckFailure {};
#define CHECK(value) do { if(!(value))throw CheckFailure{}; } while(false)
namespace base {
struct FilePath {
  std::string path;
  explicit FilePath(std::string value):path(std::move(value)){}
  bool empty() const{return path.empty();}
  const std::string& value() const{return path;}
  FilePath AppendASCII(const char* name)const{return FilePath(path+"/"+name);}
};
bool CreateDirectory(const FilePath& p){return std::filesystem::is_directory(p.path)||std::filesystem::create_directories(p.path);}
bool SetPosixFilePermissions(const FilePath& p,int mode){return chmod(p.path.c_str(),mode)==0;}
unsigned entropy=37;
void RandBytes(pen::CookieKey& value){value.fill(static_cast<uint8_t>(entropy));}
}
namespace pen {
using Preferences=int;
struct BrowserContext {
  static std::unique_ptr<BrowserContext> Create(base::FilePath,bool,Preferences);
  BrowserContext(base::FilePath,bool,Preferences);
  BrowserContext(base::FilePath p,bool guest,Preferences preferences,const CookieKey& key)
      :path_(std::move(p)),guest_(guest),preferences_(preferences),key_(key){}
  base::FilePath path_;bool guest_;Preferences preferences_;CookieKey key_{};
  std::unique_ptr<GuestDirectory> guest_directory_;
};
PRODUCTION_STORAGE_ENTRY
}

int main(int argc,char** argv){
  assert(argc==2);umask(0077);
  namespace fs=std::filesystem;
  const fs::path root=argv[1],profile=root/"profile",victim=root/"foreign";
  assert(fs::create_directory(profile)&&fs::create_directory(victim));
  assert(chmod(victim.c_str(),0755)==0);
  const auto site=profile/"site-data";
  assert(symlink(victim.c_str(),site.c_str())==0);
  std::unique_ptr<pen::BrowserContext> context;
  try{context=pen::BrowserContext::Create(base::FilePath(site),false,0);}catch(CheckFailure&){}
  struct stat info;assert(stat(victim.c_str(),&info)==0);
  if((info.st_mode&0777)!=0755||fs::exists(victim/"CookieKey")){
    std::puts("EXTERNAL_SITE_DIRECTORY_MUTATED: permissions/key changed through symlink");return 5;
  }
  assert(!context&&fs::is_symlink(site));
  assert(unlink(site.c_str())==0);
  context=pen::BrowserContext::Create(base::FilePath(site),false,0);
  assert(context&&fs::is_directory(site));
  assert(stat(site.c_str(),&info)==0&&(info.st_mode&0777)==0700);
  assert(stat((site/"CookieKey").c_str(),&info)==0&&(info.st_mode&0777)==0600&&info.st_size==32);
  pen::CookieKey expected;expected.fill(37);assert(context->key_==expected);
  base::entropy=91;
  context=pen::BrowserContext::Create(base::FilePath(site),false,0);
  assert(context&&context->key_==expected);
  assert(truncate((site/"CookieKey").c_str(),3)==0);
  context=pen::BrowserContext::Create(base::FilePath(site),false,0);
  assert(!context&&fs::file_size(site/"CookieKey")==3);
  assert(unlink((site/"CookieKey").c_str())==0&&mkfifo((site/"CookieKey").c_str(),0600)==0);
  context=pen::BrowserContext::Create(base::FilePath(site),false,0);
  assert(!context&&lstat((site/"CookieKey").c_str(),&info)==0&&S_ISFIFO(info.st_mode));
  const auto guest=root/"absent-guest"/"site-data";
  context=pen::BrowserContext::Create(base::FilePath(guest),true,0);
  assert(context&&context->guest_&&!fs::exists(guest.parent_path()));
  assert(context->guest_directory_ && context->path_.value()==context->guest_directory_->path());
  const auto previous_guest=context->path_.value();
  assert(stat(previous_guest.c_str(),&info)==0 && (info.st_mode&0777)==0700);
  assert(!pen::GuestDirectory::CreateIn("/proc"));
  expected.fill(91);assert(context->key_==expected);
  base::entropy=92;
  context=pen::BrowserContext::Create(base::FilePath(guest),true,0);
  expected.fill(92);assert(context&&context->key_==expected&&!fs::exists(guest.parent_path()));
  assert(context->path_.value()!=previous_guest && !fs::exists(previous_guest));
  const auto final_guest=context->path_.value();
  context.reset();assert(!fs::exists(final_guest));
  std::puts("Actual profile-storage factory/key: no symlink mutation, durable key, malformed/FIFO rejection and diskless Guest passed");
}

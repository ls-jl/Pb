#include "pen_download_database.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <sys/stat.h>
#include <unistd.h>

int main() {
  namespace fs=std::filesystem;
  using pen::downloads::Database;
  char path[]="/tmp/pb-download-db-XXXXXX";assert(mkdtemp(path));
  fs::path root(path);const std::string id(32,'a');
  {
    Database a,b;assert(a.Open(root.string(),false));assert(!b.Open(root.string(),false));
    assert(a.Put(id,"{\"version\":1}"));assert(!a.Put("../bad","{}"));
    assert(!a.Put(id,std::string(65537,'x')));
    std::map<std::string,std::string> records;assert(a.Read(&records));
    assert(records.at(id)=="{\"version\":1}");
    assert(!a.EraseMany({id,"bad"}));assert(a.Read(&records) && records.size()==1);
  }
  {
    Database a;assert(a.Open(root.string(),false));
    std::map<std::string,std::string> records;assert(a.Read(&records) && records.size()==1);
    assert(a.Erase(id));assert(a.Read(&records) && records.empty());
  }
  {
    Database a;assert(a.Open(root.string(),true));assert(a.Put(id,"{}"));
  }
  {
    Database a;assert(a.Open(root.string(),true));std::map<std::string,std::string> records;
    assert(a.Read(&records) && records.empty());
  }
  const auto db=root/"downloads.sqlite3";
  fs::rename(db,root/"outside.sqlite3");fs::create_symlink(root/"outside.sqlite3",db);
  {Database a;assert(!a.Open(root.string(),false));}
  fs::remove(db);fs::create_hard_link(root/"outside.sqlite3",db);
  {Database a;assert(!a.Open(root.string(),false));}
  fs::remove(db);std::ofstream(db)<<"not a database";chmod(db.c_str(),0600);
  {Database a;assert(!a.Open(root.string(),false));}
  assert(fs::file_size(db)==14);
  fs::remove_all(root);
}

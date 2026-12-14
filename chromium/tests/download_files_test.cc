// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#include "pen_download_files.h"
#include "pen_download_policy.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <fcntl.h>
#include <unistd.h>

int main() {
  namespace fs=std::filesystem;using namespace pen::downloads;
  assert(StrongEtag("\"\"") && StrongEtag("\"v1\""));
  for(const auto* tag:{"","v1","W/\"v1\"","\"a b\"","\"a\r\n\"","\"a\"b\""})assert(!StrongEtag(tag));
  assert(ResumeEntity("\"v1\"","\"v1\"",206,50,50,99,100,100));
  assert(ResumeEntity("\"v1\"","\"v1\"",206,50,50,99,100,0));
  assert(!ResumeEntity("\"v1\"","\"v2\"",206,50,50,99,100,100));
  assert(!ResumeEntity("\"v1\"","\"v1\"",200,50,50,99,100,100));
  assert(!ResumeEntity("\"v1\"","\"v1\"",206,50,49,99,100,100));
  assert(!ResumeEntity("\"v1\"","\"v1\"",206,50,50,98,100,100));
  assert(!ResumeEntity("\"v1\"","\"v1\"",206,50,50,100,101,100));
  assert(!ResumeEntity("W/\"v1\"","W/\"v1\"",206,50,50,99,100,100));
  char pattern[]="/tmp/pb-download-files-XXXXXX";const char* temp=mkdtemp(pattern);assert(temp);
  const fs::path base(temp),root=base/"downloads";
  Directory directory(root.string());assert(directory.Open());
  assert(SafeFilename("../../outside.txt")=="outside.txt");
  assert(SafeFilename(".hidden")=="hidden" && SafeFilename("..")=="download");
  assert(!Leaf("../outside") && !Leaf("/tmp/a") && !Leaf(std::string("a\0b",3)));
  FileIdentity a,b,published;int fd=directory.CreatePartial(std::string(32,'a'),&a);assert(fd>=0);
  assert(write(fd,"abc",3)==3);
  assert(directory.ReopenPartial(a)<0);
  assert(directory.CreatePartial(std::string(32,'a'),&b)<0);
  std::ofstream(root/"name.zip")<<"original";
  assert(directory.Publish(a,fd,"../name.zip",&published));
  assert(published.name=="name (1).zip" && published.inode==a.inode);close(fd);
  assert(fs::file_size(root/"name.zip")==8);
  int reader=directory.OpenRead(published);assert(reader>=0);
  char bytes[3];assert(read(reader,bytes,3)==3 && std::string(bytes,3)=="abc");close(reader);
  fs::create_symlink(base/"outside",root/"escape.zip");
  fs::create_directory(root/"folder");std::ofstream(base/"outside")<<"keep";
  std::vector<FileIdentity> files;assert(directory.List(&files) && files.size()==2);
  FileIdentity bad;assert(!directory.Inspect("escape.zip",&bad));assert(!directory.Inspect("folder",&bad));
  bad=published;bad.name="../outside";assert(!directory.Delete(bad));
  bad=published;++bad.inode;assert(!directory.Delete(bad));
  assert(directory.Delete(published));assert(!directory.Delete(published));
  fd=directory.CreatePartial(std::string(32,'b'),&b);assert(fd>=0);close(fd);
  fd=directory.ReopenPartial(b);assert(fd>=0);close(fd);
  fs::rename(root,base/"moved");fs::create_directory(root);
  assert(!directory.Valid() && !directory.Delete(b) && directory.ReopenPartial(b)<0);
  Directory replacement(root.string());assert(replacement.Open());
  fs::create_symlink(base/"moved",base/"linked");
  Directory linked((base/"linked"/"downloads").string());assert(!linked.Open());
  assert(fs::file_size(base/"outside")==4);
  fs::remove_all(base);
}

// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Fingerprints, CopyBounded, VerifyLocalExtensionPackage, CleanupLocalExtensionPackages
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_extension_package.h"

#include <array>
#include <algorithm>
#include <set>
#include <string_view>
#include <sys/stat.h>
#include "base/files/file.h"
#include "base/files/file_enumerator.h"
#include "base/files/file_util.h"
#include "base/strings/string_number_conversions.h"
#include "base/uuid.h"
#include "components/crx_file/crx_verifier.h"
#include "crypto/hash.h"
#include "base/task/sequenced_task_runner.h"
#include "third_party/zlib/google/zip_reader.h"

namespace pen {
namespace {
constexpr size_t kFiles=4096;
constexpr int64_t kBytes=64*1024*1024;

bool SafePath(const std::string& path) {
  if(path.empty() || path.size()>4096 || path.front()=='/' ||
      path.find('\\')!=std::string::npos || path.find('\0')!=std::string::npos)return false;
  size_t begin=0;
  while(begin<path.size()) {
    auto end=path.find('/',begin);
    const auto component=path.substr(begin,end==std::string::npos?end:end-begin);
    if(component.empty() || component=="." || component=="..")return false;
    if(end==std::string::npos)return true;
    begin=end+1;
  }
  return true;
}

bool Fingerprints(const base::FilePath& root,std::map<base::FilePath,std::string>& result) {
  base::FileEnumerator tree(root,true,base::FileEnumerator::FILES |
      base::FileEnumerator::DIRECTORIES | base::FileEnumerator::SHOW_SYM_LINKS);
  size_t count=0;int64_t bytes=0;
  for(auto path=tree.Next();!path.empty();path=tree.Next()) {
    struct stat st{};base::FilePath relative;
    if(++count>kFiles || lstat(path.value().c_str(),&st) ||
        !root.AppendRelativePath(path,&relative) || !SafePath(relative.value()))return false;
    if(S_ISDIR(st.st_mode))continue;
    if(!S_ISREG(st.st_mode) || st.st_nlink!=1 || st.st_size<0 || st.st_size>kBytes-bytes)return false;
    bytes+=st.st_size;
    base::File file(path,base::File::FLAG_OPEN|base::File::FLAG_READ);
    std::array<uint8_t,crypto::hash::kSha256Size> hash;
    if(!file.IsValid() || !crypto::hash::HashFile(crypto::hash::kSha256,&file,hash))return false;
    result.emplace(relative,base::HexEncode(hash));
  }
  return tree.GetError()==base::File::FILE_OK && result.contains(base::FilePath("manifest.json"));
}

bool CopyBounded(const base::FilePath& source,const base::FilePath& target) {
  base::File from(source,base::File::FLAG_OPEN|base::File::FLAG_READ);
  base::File to(target,base::File::FLAG_CREATE|base::File::FLAG_WRITE);
  if(!from.IsValid() || !to.IsValid())return false;
  std::array<uint8_t,65536> buffer;
  int64_t total=0;
  for(;;) {
    const auto count=from.ReadAtCurrentPos(buffer);
    if(!count || *count>static_cast<uint64_t>(kBytes-total))return false;
    if(!*count)return to.Flush();
    total+=*count;
    if(!to.WriteAtCurrentPosAndCheck(base::span(buffer).first(*count)))return false;
  }
}

class BoundedWriter final : public zip::FileWriterDelegate {
 public:
  BoundedWriter(base::File file,int64_t limit):zip::FileWriterDelegate(std::move(file)),limit_(limit){}
  bool WriteBytes(base::span<const uint8_t> bytes) override {
    if(bytes.size()>static_cast<uint64_t>(limit_-file_length_))return false;
    return zip::FileWriterDelegate::WriteBytes(bytes);
  }
  void SetPosixFilePermissions(int) override {}
 private:
  const int64_t limit_;
};

bool Extract(const base::FilePath& archive,const base::FilePath& destination) {
  zip::ZipReader zip;
  if(!zip.Open(archive) || zip.num_entries()>static_cast<int>(kFiles))return false;
  std::set<base::FilePath> entries;
  size_t count=0;int64_t total=0;
  while(const auto* entry=zip.Next()) {
    if(++count>kFiles || entry->is_unsafe || entry->is_encrypted || entry->is_symbolic_link ||
        !SafePath(entry->path_in_original_encoding) ||
        ((entry->posix_mode&S_IFMT) && !S_ISREG(entry->posix_mode) && !S_ISDIR(entry->posix_mode)) ||
        !entries.insert(entry->path).second || entry->original_size<0 || entry->original_size>kBytes-total)return false;
    const auto path=destination.Append(entry->path);
    if(entry->is_directory) {
      if(!base::CreateDirectory(path))return false;
    } else {
      if(!base::CreateDirectory(path.DirName()))return false;
      base::File file(path,base::File::FLAG_CREATE|base::File::FLAG_WRITE);
      if(!file.IsValid())return false;
      BoundedWriter writer(std::move(file),kBytes-total);
      if(!zip.ExtractCurrentEntry(&writer))return false;
      total+=writer.file_length();
    }
  }
  return zip.ok();
}
} // namespace

LocalExtensionPackage::LocalExtensionPackage():directory(new base::ScopedTempDir,
    base::OnTaskRunnerDeleter(base::SequencedTaskRunner::GetCurrentDefault())){}
LocalExtensionPackage::~LocalExtensionPackage()=default;
LocalExtensionPackage::LocalExtensionPackage(LocalExtensionPackage&&)=default;
LocalExtensionPackage& LocalExtensionPackage::operator=(LocalExtensionPackage&&)=default;

base::expected<LocalExtensionPackage,std::string> PrepareLocalExtensionPackage(
    const base::FilePath& source,const base::FilePath& profile) {
  base::FilePath canonical;
  if(!source.IsAbsolute() || !base::NormalizeFilePath(source,&canonical) || canonical!=source ||
      base::IsLink(source) || source==profile || source.IsParent(profile) || profile.IsParent(source))
    return base::unexpected("Invalid local extension path");
  const auto parent=profile.AppendASCII("ExtensionStaging");
  if(!base::CreateDirectory(parent) || base::IsLink(parent) ||
      !base::NormalizeFilePath(parent,&canonical) || canonical!=parent)
    return base::unexpected("Extension staging unavailable");
  LocalExtensionPackage result;
  if(!result.directory->CreateUniqueTempDirUnderPath(parent))return base::unexpected("Extension staging unavailable");
  const auto content=result.directory->GetPath().AppendASCII("content");
  if(!base::CreateDirectory(content))return base::unexpected("Extension staging unavailable");
  if(base::DirectoryExists(source)) {
    std::map<base::FilePath,std::string> before,after,copied;
    if(!Fingerprints(source,before))return base::unexpected("Unsafe extension directory");
    for(const auto& [path,hash]:before) {
      const auto target=content.Append(path);
      if(!base::CreateDirectory(target.DirName()) || !CopyBounded(source.Append(path),target))
        return base::unexpected("Cannot copy extension directory");
    }
    if(!Fingerprints(source,after) || !Fingerprints(content,copied) || before!=after || before!=copied)
      return base::unexpected("Changing extension directory");
  } else {
    struct stat st{};
    if(lstat(source.value().c_str(),&st) || !S_ISREG(st.st_mode) || st.st_size<0 || st.st_size>kBytes)
      return base::unexpected("Invalid extension archive");
    const bool crx=source.MatchesExtension(FILE_PATH_LITERAL(".crx"));
    if(!crx && !source.MatchesExtension(FILE_PATH_LITERAL(".zip")))return base::unexpected("Use a CRX3 or ZIP package");
    const auto snapshot=result.directory->GetPath().AppendASCII("package");
    if(!CopyBounded(source,snapshot))return base::unexpected("Cannot copy extension archive");
    base::File archive(snapshot,base::File::FLAG_OPEN|base::File::FLAG_READ);
    std::array<uint8_t,crypto::hash::kSha256Size> digest{};
    if(!archive.IsValid() || !crypto::hash::HashFile(crypto::hash::kSha256,&archive,digest))
      return base::unexpected("Cannot verify extension archive");
    result.archive_sha256=base::HexEncodeLower(digest);result.archive_size=archive.GetLength();
    archive.Close();
    if(crx) {
      std::string key;
      if(crx_file::Verify(snapshot,crx_file::VerifierFormat::CRX3,{}, {},&key,&result.signed_id,nullptr)
          !=crx_file::VerifierResult::OK_FULL)return base::unexpected("CRX3 signature verification failed");
    }
    if(!Extract(snapshot,content))return base::unexpected("Invalid, oversized or unsafe extension archive");
    if(!base::DeleteFile(snapshot))return base::unexpected("Cannot finish extension staging");
  }
  if(!Fingerprints(content,result.fingerprints))return base::unexpected("Invalid extension file tree");
  return result;
}

bool VerifyLocalExtensionPackage(const LocalExtensionPackage& package) {
  std::map<base::FilePath,std::string> current;
  return package.directory && package.directory->IsValid() && Fingerprints(package.directory->GetPath().AppendASCII("content"),current) &&
      current==package.fingerprints;
}

bool CleanupLocalExtensionPackages(const base::FilePath& profile,
    const std::vector<base::FilePath>& registered) {
  bool ok=true;
  for(const auto* name:{"ExtensionStaging","ManagedExtensions"}) {
    const auto root=profile.AppendASCII(name);
    if(!base::PathExists(root))continue;
    base::FilePath canonical;
    if(base::IsLink(root) || !base::NormalizeFilePath(root,&canonical) || canonical!=root)return false;
    base::FileEnumerator directories(root,false,base::FileEnumerator::DIRECTORIES |
        base::FileEnumerator::SHOW_SYM_LINKS);
    for(auto directory=directories.Next();!directory.empty();directory=directories.Next()) {
      if(base::IsLink(directory)){ok=false;continue;}
      if(std::string_view(name)=="ExtensionStaging") {
        if(directory.BaseName().value().starts_with("scoped_dir"))
          ok=base::DeletePathRecursively(directory) && ok;
        continue;
      }
      const auto id=directory.BaseName().value();
      if(id.size()!=32 || id.find_first_not_of("abcdefghijklmnop")!=std::string::npos)continue;
      base::FileEnumerator versions(directory,false,base::FileEnumerator::DIRECTORIES |
          base::FileEnumerator::SHOW_SYM_LINKS);
      for(auto version=versions.Next();!version.empty();version=versions.Next()) {
        if(base::IsLink(version)){ok=false;continue;}
        if(!base::Uuid::ParseLowercase(version.BaseName().value()).is_valid())continue;
        if(std::ranges::any_of(registered,[&](const auto& keep) {return version==keep || version.IsParent(keep);}))continue;
        ok=base::DeletePathRecursively(version) && ok;
      }
      ok=versions.GetError()==base::File::FILE_OK && ok;
    }
    ok=directories.GetError()==base::File::FILE_OK && ok;
  }
  return ok;
}
} // namespace pen

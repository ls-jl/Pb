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
#include "pen_update_resume.h"

#include <algorithm>
#include <cerrno>
#include <filesystem>
#include <fcntl.h>
#include <limits>
#include <linux/fs.h>
#include <span>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace pen::update {
namespace {
constexpr uint64_t kMaximum = 1024ULL * 1024 * 1024;
constexpr size_t kMaximumState = 128 * 1024;
constexpr std::array<uint8_t, 8> kMagic{'P','E','N','R','S','M',0,1};
bool Tag(std::string_view tag) {
  if (tag.size() < 2 || tag.size() > 1024 || tag.front() != '"' || tag.back() != '"') return false;
  return std::all_of(tag.begin()+1, tag.end()-1, [](unsigned char c) {
    return c >= 0x21 && c <= 0x7e && c != '"';
  });
}
void Number(std::vector<uint8_t>& bytes, uint64_t n) {
  for (unsigned i=0;i<8;++i) { bytes.push_back(n & 255); n >>= 8; }
}
bool Transfer(int fd, std::span<uint8_t> bytes, bool write) {
  while (!bytes.empty()) {
    auto n = write ? ::write(fd, bytes.data(), bytes.size()) : ::read(fd, bytes.data(), bytes.size());
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return false;
    bytes = bytes.subspan(static_cast<size_t>(n));
  }
  return true;
}
}  // namespace
ResumeFile::ResumeFile(std::string destination, std::string url, Hasher hash)
    : destination_(std::move(destination)), url_(std::move(url)), hash_(std::move(hash)) {}
ResumeFile::~ResumeFile() {
  if (fd_ >= 0) close(fd_);
  if (lock_fd_ >= 0) close(lock_fd_);
  if (directory_ >= 0) close(directory_);
}
bool ResumeFile::Owned(int fd) const {
  struct stat s{};
  return fd >= 0 && !fstat(fd, &s) && S_ISREG(s.st_mode) &&
      s.st_uid == geteuid() && (s.st_mode & 0777) == 0600 && s.st_nlink == 1;
}
bool ResumeFile::SameFile(const std::string& name, int fd) const {
  struct stat a{}, b{};
  return !fstat(fd,&a) && !fstatat(directory_,name.c_str(),&b,AT_SYMLINK_NOFOLLOW) &&
      S_ISREG(b.st_mode) && a.st_dev == b.st_dev && a.st_ino == b.st_ino;
}
bool ResumeFile::Open() {
  const std::filesystem::path path(destination_);
  name_ = path.filename().string();
  if (directory_ >= 0 || name_.empty() || name_ == "." || name_ == ".." ||
      url_.empty() || url_.size() > 2048 || !hash_) return false;
  directory_ = open(path.parent_path().c_str(), O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
  struct stat parent{};
  if (directory_ < 0 || fstat(directory_,&parent) || !S_ISDIR(parent.st_mode) ||
      parent.st_uid != geteuid() || (parent.st_mode & 0777) != 0700) return false;
  part_ = name_ + ".part"; state_ = name_ + ".resume"; lock_ = name_ + ".lock";
  lock_fd_ = openat(directory_,lock_.c_str(),O_CREAT|O_RDWR|O_CLOEXEC|O_NOFOLLOW,0600);
  if (!Owned(lock_fd_) || flock(lock_fd_,LOCK_EX|LOCK_NB)) return false;
  // A crash after rename but before verification can leave a complete candidate.
  // It is rehashed and revalidated against the server, never trusted as installed.
  fd_ = openat(directory_,name_.c_str(),O_RDWR|O_CLOEXEC|O_NOFOLLOW);
  if (fd_ >= 0) final_ = true;
  else if (errno == ENOENT)
    fd_ = openat(directory_,part_.c_str(),O_CREAT|O_RDWR|O_CLOEXEC|O_NOFOLLOW,0600);
  if (!Owned(fd_)) return false;
  if (!Load()) { snapshot_ = {}; hashes_.clear(); }
  return true;
}
bool ResumeFile::Load() {
  int state = openat(directory_,state_.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
  if (state < 0) return false;
  struct stat s{}, data{};
  bool valid = Owned(state) && !fstat(state,&s) && s.st_size >= 40 &&
      s.st_size <= static_cast<off_t>(kMaximumState);
  std::vector<uint8_t> bytes(valid ? static_cast<size_t>(s.st_size) : 0);
  valid = valid && Transfer(state,bytes,false);
  close(state);
  if (!valid || !std::equal(kMagic.begin(),kMagic.end(),bytes.begin())) return false;
  auto view = std::span(bytes).subspan(kMagic.size());
  auto number = [&](uint64_t& value) {
    if (view.size() < 8) return false;
    value=0; for (unsigned i=0;i<8;++i) value |= uint64_t(view[i]) << (8*i);
    view=view.subspan(8); return true;
  };
  uint64_t total=0, chunk=0, url_length=0, tag_length=0;
  if (!number(total) || !number(chunk) || !number(url_length) || !number(tag_length) ||
      !total || total > kMaximum || chunk != kDownloadChunkBytes ||
      url_length != url_.size() || tag_length > 1024 ||
      url_length+tag_length > view.size()) return false;
  std::string url(view.begin(),view.begin()+url_length);
  view=view.subspan(url_length);
  std::string tag(view.begin(),view.begin()+tag_length);
  view=view.subspan(tag_length);
  const size_t count = (total+kDownloadChunkBytes-1)/kDownloadChunkBytes;
  if (url != url_ || !Tag(tag) || view.size() != count*33 ||
      fstat(fd_,&data) || data.st_size != static_cast<off_t>(total)) return false;
  snapshot_.total=total; snapshot_.etag=std::move(tag); hashes_.resize(count);
  for (size_t i=0;i<count;++i) {
    const uint8_t done = view[0];
    if (done > 1) return false;
    if (done) {
      Digest expected{};
      std::copy_n(view.begin()+1,32,expected.begin());
      const uint64_t offset=i*kDownloadChunkBytes;
      auto actual=hash_(fd_,offset,std::min(kDownloadChunkBytes,total-offset));
      if (actual && *actual == expected) {
        hashes_[i]=expected; snapshot_.complete_offsets.push_back(offset);
      }
    }
    view=view.subspan(33);
  }
  return true;
}
bool ResumeFile::Prepare(uint64_t total, std::string etag) {
  if (fd_ < 0 || !total || total > kMaximum) return false;
  if (!Tag(etag)) etag.clear();  // Full-file/weak-ETag transfers cannot resume.
  if (final_) {
    // Never overwrite a different/replaced candidate or an existing .part.
    struct stat occupied{};
    if (!SameFile(name_,fd_) || !fstatat(directory_,part_.c_str(),&occupied,AT_SYMLINK_NOFOLLOW) ||
        errno != ENOENT || renameat(directory_,name_.c_str(),directory_,part_.c_str())) return false;
    final_=false;
  }
  struct statvfs space{};
  const bool continuing=snapshot_.total == total && snapshot_.etag == etag && !etag.empty();
  uint64_t reusable=0;
  if (continuing) for (size_t i=0;i<hashes_.size();++i)
    if (hashes_[i]) reusable+=std::min(kDownloadChunkBytes,total-i*kDownloadChunkBytes);
  const uint64_t required=total-reusable+64*1024*1024;
  if (fstatvfs(fd_,&space) || !space.f_frsize ||
      space.f_bavail < required/space.f_frsize + (required%space.f_frsize != 0)) return false;
  if (continuing) return true;
  Invalidate();
  if (ftruncate(fd_,0) || ftruncate(fd_,static_cast<off_t>(total))) return false;
  snapshot_={total,std::move(etag),{}};
  hashes_.resize((total+kDownloadChunkBytes-1)/kDownloadChunkBytes);
  return snapshot_.etag.empty() || Save();
}
bool ResumeFile::Checkpoint(uint64_t offset, uint64_t length) {
  if (snapshot_.etag.empty()) return true;
  if (offset >= snapshot_.total || offset%kDownloadChunkBytes ||
      length != std::min(kDownloadChunkBytes,snapshot_.total-offset)) return false;
  auto hash=hash_(fd_,offset,length);
  if (!hash || fsync(fd_)) return false;
  const size_t index=offset/kDownloadChunkBytes;
  const auto previous=hashes_[index];
  hashes_[index]=*hash;
  if (!Save()) { hashes_[index]=previous; return false; }
  if (!previous) snapshot_.complete_offsets.push_back(offset);
  return true;
}
bool ResumeFile::Save() {
  std::vector<uint8_t> bytes(kMagic.begin(),kMagic.end());
  Number(bytes,snapshot_.total); Number(bytes,kDownloadChunkBytes);
  Number(bytes,url_.size()); Number(bytes,snapshot_.etag.size());
  bytes.insert(bytes.end(),url_.begin(),url_.end());
  bytes.insert(bytes.end(),snapshot_.etag.begin(),snapshot_.etag.end());
  for (const auto& hash:hashes_) {
    bytes.push_back(hash.has_value());
    Digest empty{}; const auto& digest=hash ? *hash : empty;
    bytes.insert(bytes.end(),digest.begin(),digest.end());
  }
  const auto temporary=state_+".tmp";
  int stale=openat(directory_,temporary.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
  if (stale >= 0) {
    const bool ours=Owned(stale) && SameFile(temporary,stale);
    close(stale);
    if (!ours || unlinkat(directory_,temporary.c_str(),0)) return false;
  } else if (errno != ENOENT) return false;
  int file=openat(directory_,temporary.c_str(),O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC|O_NOFOLLOW,0600);
  if (!Owned(file)) { if (file>=0) close(file); return false; }
  bool ok=Transfer(file,bytes,true) && !fsync(file);
  if (close(file)) ok=false;
  if (ok) ok=!renameat(directory_,temporary.c_str(),directory_,state_.c_str()) && !fsync(directory_);
  return ok;
}
bool ResumeFile::Commit() {
  if (fd_ < 0 || fsync(fd_)) return false;
  if (!snapshot_.etag.empty() && std::any_of(hashes_.begin(),hashes_.end(),
          [](const auto& hash) { return !hash.has_value(); })) return false;
  if (final_) return SameFile(name_,fd_);
  // Atomic no-replace publication: no crash window with two hard links and no
  // chance to overwrite a foreign destination. No unsafe fallback on ENOSYS.
  if (!SameFile(part_,fd_) || syscall(SYS_renameat2,directory_,part_.c_str(),
          directory_,name_.c_str(),RENAME_NOREPLACE) || fsync(directory_)) return false;
  final_=true;
  return true;
}
void ResumeFile::Invalidate() {
  snapshot_={}; hashes_.clear();
  if (directory_>=0) { unlinkat(directory_,state_.c_str(),0); fsync(directory_); }
}
bool ResumeFile::DiscardPartial() {
  if (fd_ < 0 || final_ || !Owned(fd_) || !SameFile(part_, fd_)) return false;
  if (unlinkat(directory_, part_.c_str(), 0)) return false;
  snapshot_ = {};
  hashes_.clear();
  if (unlinkat(directory_, state_.c_str(), 0) && errno != ENOENT) return false;
  return fsync(directory_) == 0;
}
}  // namespace pen::update

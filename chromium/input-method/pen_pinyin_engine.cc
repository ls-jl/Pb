// Copyright 2026 The Chromium Authors
// SPDX-License-Identifier: Apache-2.0
// Learning policy adapted from PenChat PinyinService, Copyright 2026 ls-jl
// and PenChat contributors (Apache-2.0). See licenses/PenChat-{LICENSE,NOTICE}.
#include "pen_pinyin_engine.h"

#include "pinyin_ime.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <chrono>
#include <cstdint>
#include <fcntl.h>
#include <map>
#include <set>
#include <string_view>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>

namespace pen {
namespace {
constexpr size_t kInputLimit = 128;
constexpr size_t kRecordLimit = 10000;
constexpr size_t kByteLimit = 2 * 1024 * 1024;
constexpr char kHeader[] = "pen-pinyin\t1\n";
constexpr char kFile[] = "user.tsv";

struct Record {
  std::string spelling;
  std::string text;
  uint32_t count = 1;
  uint64_t last = 0;
};
using Records = std::vector<Record>;
using Decoder = std::unique_ptr<pinyin_ime_t, decltype(&pinyin_ime_destroy)>;

Result Failure(const char* error) noexcept {
  Result result;
  // Even formatting an error may allocate; never let that escape a worker call.
  try {
    result.error = error;
  } catch (...) {
  }
  return result;
}

std::string Digits(const std::string& spelling) {
  static constexpr std::string_view kKeys = "22233344455566677778889999";
  std::string result;
  for (char c : spelling)
    if (c >= 'a' && c <= 'z') result += kKeys[c - 'a'];
  return result;
}

class Fd {
 public:
  explicit Fd(int fd = -1) : fd_(fd) {}
  ~Fd() { if (fd_ >= 0) close(fd_); }
  int get() const { return fd_; }
  int release() { int fd = fd_; fd_ = -1; return fd; }
 private:
  int fd_;
};

bool Number(std::string_view text, uint64_t max, uint64_t* value) {
  if (text.empty() || text.size() > 20) return false;
  uint64_t result = 0;
  for (char c : text) {
    if (c < '0' || c > '9' || result > (max - (c - '0')) / 10)
      return false;
    result = result * 10 + (c - '0');
  }
  *value = result;
  return true;
}

// Strict canonical UTF-8, restricted to PenChat's Chinese learning ranges.
bool ValidWord(const std::string& py, const std::string& word) {
  if (py.empty() || py.size() > kInputLimit || py.front() == '\'' ||
      py.back() == '\'' || py.find("''") != std::string::npos ||
      py.find_first_not_of("abcdefghijklmnopqrstuvwxyz'") != std::string::npos ||
      word.empty() || word.size() > 128)
    return false;
  size_t syllables = 1, length = 0;
  for (char c : py) {
    if (c == '\'') { ++syllables; length = 0; }
    else if (++length > 6) return false;
  }
  size_t count = 0;
  for (size_t at = 0; at < word.size();) {
    const auto lead = static_cast<unsigned char>(word[at++]);
    const unsigned bytes = lead >= 0xe0 && lead <= 0xef ? 3 :
                           lead >= 0xf0 && lead <= 0xf4 ? 4 : 0;
    if (!bytes || at + bytes - 1 > word.size()) return false;
    uint32_t cp = lead & (bytes == 3 ? 0x0f : 0x07);
    for (unsigned i = 1; i < bytes; ++i) {
      const auto c = static_cast<unsigned char>(word[at++]);
      if ((c & 0xc0) != 0x80) return false;
      cp = (cp << 6) | (c & 0x3f);
    }
    if ((bytes == 3 && cp < 0x800) || (bytes == 4 && cp < 0x10000) ||
        !((cp >= 0x3400 && cp <= 0x9fff) ||
          (cp >= 0x20000 && cp <= 0x323af))) return false;
    if (++count > 32) return false;
  }
  return count == syllables;
}

std::string Key(const Record& r) { return r.spelling + ":" + r.text; }
std::string Line(const Record& r) {
  return r.spelling + "\t" + r.text + "\t" + std::to_string(r.count) +
         "\t" + std::to_string(r.last) + "\n";
}

bool Parse(const std::string& text, Records* records) {
  if (text.compare(0, sizeof(kHeader) - 1, kHeader) != 0) return false;
  Records parsed;
  std::set<std::string> keys;
  size_t at = sizeof(kHeader) - 1;
  while (at < text.size()) {
    const auto end = text.find('\n', at);
    if (end == std::string::npos || end - at > 300 ||
        parsed.size() >= kRecordLimit) return false;
    std::string_view row = std::string_view(text).substr(at, end - at);
    std::array<std::string_view, 4> fields{};
    for (size_t i = 0; i < 3; ++i) {
      const auto tab = row.find('\t');
      if (tab == std::string_view::npos) return false;
      fields[i] = row.substr(0, tab);
      row.remove_prefix(tab + 1);
    }
    fields[3] = row;
    uint64_t count = 0, last = 0;
    Record r{std::string(fields[0]), std::string(fields[1]), 1, 0};
    if (!ValidWord(r.spelling, r.text) ||
        !Number(fields[2], 1000000, &count) || count == 0 ||
        !Number(fields[3], INT64_MAX, &last) ||
        !keys.insert(Key(r)).second) return false;
    r.count = static_cast<uint32_t>(count);
    r.last = last;
    parsed.push_back(std::move(r));
    at = end + 1;
  }
  *records = std::move(parsed);
  return true;
}

bool PrivateFile(const struct stat& st) {
  return S_ISREG(st.st_mode) && st.st_uid == geteuid() &&
         st.st_nlink == 1 && (st.st_mode & 07777) == 0600;
}

// Open each component relative to its already-open parent: O_NOFOLLOW on the
// final component alone would not protect a symlinked ancestor.
int OpenDirectory(const std::string& path, bool create) {
  if (path.size() < 2 || path.front() != '/' ||
      path.find('\0') != std::string::npos) { errno = EINVAL; return -1; }
  Fd root(open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC));
  int current = root.release();
  size_t at = 1;
  while (at < path.size()) {
    auto end = path.find('/', at);
    if (end == std::string::npos) end = path.size();
    const auto part = path.substr(at, end - at);
    if (part.empty() || part == "." || part == "..") {
      close(current); errno = EINVAL; return -1;
    }
    const bool final = end == path.size() || end == path.size() - 1;
    int next = openat(current, part.c_str(),
                      O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (next < 0 && errno == ENOENT && final && create) {
      if (mkdirat(current, part.c_str(), 0700) == 0 || errno == EEXIST)
        next = openat(current, part.c_str(),
                      O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    }
    const int saved = errno;
    close(current);
    if (next < 0) { errno = saved; return -1; }
    current = next;
    at = end + 1;
  }
  struct stat st{};
  if (fstat(current, &st) || st.st_uid != geteuid() ||
      (st.st_mode & 07777) != 0700 || flock(current, LOCK_EX | LOCK_NB)) {
    close(current); errno = EACCES; return -1;
  }
  return current;
}

bool ReadProfile(int dir, Records* records) {
  Fd fd(openat(dir, kFile, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC));
  if (fd.get() < 0) return errno == ENOENT;
  struct stat st{};
  if (fstat(fd.get(), &st) || !PrivateFile(st) || st.st_size <= 0 ||
      st.st_size > static_cast<off_t>(kByteLimit)) return false;
  const size_t expected = static_cast<size_t>(st.st_size);
  std::string text;
  text.reserve(expected);
  std::array<char, 4096> chunk{};
  while (text.size() < expected) {
    const auto size = std::min(chunk.size(), expected - text.size());
    const auto n = read(fd.get(), chunk.data(), size);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0 || static_cast<size_t>(n) > size) return false;
    text.append(chunk.data(), static_cast<size_t>(n));
  }
  char extra;
  if (read(fd.get(), &extra, 1) != 0) return false;
  return Parse(text, records);
}

bool Publish(int dir, const std::string& text) {
  // Refuse to replace non-private files, including hardlinks and symlinks.
  struct stat st{};
  if (fstatat(dir, kFile, &st, AT_SYMLINK_NOFOLLOW) == 0) {
    if (!PrivateFile(st)) return false;
  } else if (errno != ENOENT) return false;
  std::string name;
  int raw = -1;
  for (unsigned i = 0; i < 100; ++i) {
    name = ".user.tsv." + std::to_string(getpid()) + "." +
           std::to_string(i) + ".part";
    raw = openat(dir, name.c_str(), O_WRONLY | O_CREAT | O_EXCL |
                 O_NOFOLLOW | O_CLOEXEC, 0600);
    if (raw >= 0 || errno != EEXIST) break;
  }
  if (raw < 0) return false;
  Fd fd(raw);
  bool ok = fchmod(fd.get(), 0600) == 0;
  std::string_view remaining(text);
  while (ok && !remaining.empty()) {
    const auto n = write(fd.get(), remaining.data(), remaining.size());
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0 || static_cast<size_t>(n) > remaining.size()) { ok = false; break; }
    remaining.remove_prefix(static_cast<size_t>(n));
  }
  ok = ok && fsync(fd.get()) == 0;
  if (ok) ok = renameat(dir, name.c_str(), dir, kFile) == 0;
  if (ok) ok = fsync(dir) == 0;
  unlinkat(dir, name.c_str(), 0);
  return ok;
}
}  // namespace

struct PinyinEngine::Impl {
  std::string resources;
  std::string directory;
  Decoder engine{nullptr, pinyin_ime_destroy};
  Records profile;
  int dir = -1;
  bool profile_failed = false;

  Impl(std::string r, std::string d)
      : resources(std::move(r)), directory(std::move(d)) {}
  ~Impl() { if (dir >= 0) close(dir); }

  bool Load(bool create) {
    if (directory.empty() || profile_failed) return false;
    if (dir >= 0) return true;
    dir = OpenDirectory(directory, create);
    if (dir < 0) {
      if (!create && errno == ENOENT) return true;
      profile_failed = true;
      return false;
    }
    if (!ReadProfile(dir, &profile)) {
      profile_failed = true;
      profile.clear();
      return false;
    }
    engine.reset();
    return true;
  }

  Decoder Open(const Records& records) const {
    if (resources.empty() || resources.find('\0') != std::string::npos)
      return Decoder(nullptr, pinyin_ime_destroy);
    Decoder result(pinyin_ime_init((resources + "/pinyin.txt").c_str(),
                                   (resources + "/dictionary.data").c_str()),
                   pinyin_ime_destroy);
    if (!result) return result;
    for (const auto& r : records) {
      const uint32_t frequency = 1000000u + r.count * 1000u;
      if (pinyin_ime_user_word(result.get(), r.spelling.c_str(),
                             r.text.c_str(), frequency) != PINYIN_IME_OK) {
        result.reset();
        break;
      }
    }
    return result;
  }

  Result Query(const std::string& raw, bool nine_key, bool correction,
               const std::string& fixed) {
    if (raw.size() > kInputLimit) return {false, "input-too-long", {}, {}};
    if (raw.find_first_not_of(nine_key ? "23456789" :
                             "abcdefghijklmnopqrstuvwxyz'") != std::string::npos)
      return {false, "invalid-input", {}, {}};
    std::string input = raw;
    if (nine_key && !fixed.empty()) {
      if (fixed.size() > kInputLimit ||
          fixed.find_first_not_of("abcdefghijklmnopqrstuvwxyz'") != std::string::npos)
        return Failure("invalid-filter");
      const auto prefix = Digits(fixed);
      if (prefix.empty() || raw.compare(0, prefix.size(), prefix) != 0)
        return Failure("invalid-filter");
      input = fixed + (prefix.size() < raw.size() ? "'" + raw.substr(prefix.size()) : "");
      if (input.size() > kInputLimit) return Failure("filter-too-long");
    }
    Result result{true, {}, {}, {}};
    if (raw.empty()) return result;
    Load(false);
    if (!engine) {
      engine = Open(profile);
      if (!engine && !profile.empty()) {
        profile_failed = true;
        profile.clear();
        engine = Open(profile);
      }
    }
    if (!engine) return {false, "resources-unavailable", {}, {}};
    pinyin_ime_set_correction(engine.get(), !nine_key && correction);
    if (pinyin_ime_input(engine.get(), input.c_str()) != PINYIN_IME_OK)
      return {false, "decoder-failed", {}, {}};
    const int count = std::min(48, pinyin_ime_get_candidate_count(engine.get()));
    for (int i = 0; i < count; ++i) {
      const char* word = pinyin_ime_get_candidate(engine.get(), i);
      const char* py = pinyin_ime_candidate_pinyin(engine.get(), i);
      int consumed = pinyin_ime_candidate_consumed(engine.get(), i);
      // A fully fixed filter has no digits left, so the decoder treats it as
      // 26-key input. Convert its apostrophe-inclusive offsets back to digits.
      if (nine_key && input.find_first_of("23456789") == std::string::npos &&
          consumed > 0 && static_cast<size_t>(consumed) <= input.size()) {
        consumed -= static_cast<int>(std::count(input.begin(), input.begin() + consumed, '\''));
      }
      if (word && py && consumed > 0 && static_cast<size_t>(consumed) <= raw.size())
        result.candidates.push_back({word, py, static_cast<size_t>(consumed),
            pinyin_ime_candidate_corrected(engine.get(), i) != 0});
    }
    const int exact = std::min(64, pinyin_ime_get_k9_exact_count(engine.get()));
    for (int i = 0; i < exact; ++i) {
      const char* value = pinyin_ime_get_k9_exact(engine.get(), i);
      if (value) result.exact.emplace_back(value);
    }
    return result;
  }

  bool Learn(const std::vector<Candidate>& candidates, const std::string& text) {
    if (directory.empty() || candidates.size() > kRecordLimit ||
        text.size() > kByteLimit) return false;
    Records accepted;
    for (const auto& c : candidates) {
      if (ValidWord(c.spelling, c.text) && text.find(c.text) != std::string::npos)
        accepted.push_back({c.spelling, c.text, 1, 0});
    }
    if (accepted.empty()) return true;
    if (!Load(true)) return false;
    Records next = profile;
    std::map<std::string, size_t> indices;
    uint64_t last = 0;
    for (size_t i = 0; i < next.size(); ++i) {
      indices[Key(next[i])] = i;
      last = std::max(last, next[i].last);
    }
    const auto now = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
    // A logical tie-break preserves recency even during a backward clock step.
    last = std::max(last, static_cast<uint64_t>(std::max<int64_t>(0, now)));
    if (last >= static_cast<uint64_t>(INT64_MAX) - accepted.size()) return false;
    for (auto& r : accepted) {
      r.last = ++last;
      auto found = indices.find(Key(r));
      if (found == indices.end()) {
        indices[Key(r)] = next.size();
        next.push_back(std::move(r));
      } else {
        r.count = std::min(1000000u, next[found->second].count + 1);
        next[found->second] = std::move(r);
      }
    }
    std::stable_sort(next.begin(), next.end(), [](const Record& a, const Record& b) {
      return a.last > b.last;
    });
    if (next.size() > kRecordLimit) next.resize(kRecordLimit);
    size_t bytes = sizeof(kHeader) - 1;
    size_t keep = 0;
    for (const auto& r : next) {
      const auto size = Line(r).size();
      if (bytes + size > kByteLimit) break;
      bytes += size;
      ++keep;
    }
    next.resize(keep);
    auto replacement = Open(next);
    if (!replacement) return false;
    std::string saved = kHeader;
    saved.reserve(bytes);
    for (const auto& r : next) saved += Line(r);
    if (!Publish(dir, saved)) {
      // Publication may have succeeded before directory fsync failed. Require a
      // reopen rather than allowing another increment of an uncertain commit.
      profile_failed = true;
      return false;
    }
    profile = std::move(next);
    engine = std::move(replacement);
    return true;
  }
};

PinyinEngine::PinyinEngine(const std::string& resources_path,
                         const std::string& private_profile_directory) noexcept {
  try {
    impl_.reset(new Impl(resources_path, private_profile_directory));
  } catch (...) {
    initialization_failed_ = true;
  }
}
PinyinEngine::~PinyinEngine() = default;

PinyinEngine::Result PinyinEngine::Query(const std::string& raw, bool nine_key,
                                       bool correction,
                                       const std::string& fixed) noexcept {
  if (initialization_failed_ || !impl_) return Failure("init-failed");
  try {
    return impl_->Query(raw, nine_key, correction, fixed);
  } catch (...) {
    return Failure("engine-failed");
  }
}

bool PinyinEngine::Learn(const std::vector<Candidate>& records,
                         const std::string& confirmed_text) noexcept {
  if (initialization_failed_ || !impl_) return false;
  try {
    return impl_->Learn(records, confirmed_text);
  } catch (...) {
    return false;
  }
}
}  // namespace pen

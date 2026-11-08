// Copyright 2026 The Chromium Authors
// SPDX-License-Identifier: Apache-2.0
#include "pen_browser/input_method/pen_pinyin_engine.h"

#include <algorithm>
#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <new>
#include <string>
#include <sys/stat.h>
#include <type_traits>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
using pen::Candidate;
using pen::PinyinEngine;
using pen::Result;

namespace {
int allocations_before_failure = -1;
}
// Test-only one-shot allocation failure, including Impl allocation/string copies.
void* operator new(std::size_t size) {
  if (allocations_before_failure >= 0 && allocations_before_failure-- == 0) {
    allocations_before_failure = -1;
    throw std::bad_alloc();
  }
  if (void* memory = std::malloc(size ? size : 1)) return memory;
  throw std::bad_alloc();
}
void* operator new[](std::size_t size) { return ::operator new(size); }
void* operator new(std::size_t size, const std::nothrow_t&) noexcept {
  try { return ::operator new(size); } catch (...) { return nullptr; }
}
void* operator new[](std::size_t size, const std::nothrow_t&) noexcept {
  try { return ::operator new(size); } catch (...) { return nullptr; }
}
void operator delete(void* memory) noexcept { std::free(memory); }
void operator delete[](void* memory) noexcept { std::free(memory); }
void operator delete(void* memory, std::size_t) noexcept { std::free(memory); }
void operator delete[](void* memory, std::size_t) noexcept { std::free(memory); }
void operator delete(void* memory, const std::nothrow_t&) noexcept { std::free(memory); }
void operator delete[](void* memory, const std::nothrow_t&) noexcept { std::free(memory); }

static_assert(std::is_same<PinyinEngine::Result, Result>::value);
static_assert(std::is_same<PinyinEngine::Candidate, Candidate>::value);
static_assert(std::is_nothrow_constructible<PinyinEngine,
              const std::string&, const std::string&>::value);
static_assert(noexcept(std::declval<PinyinEngine&>().Query(
    std::declval<const std::string&>(), true, true, std::declval<const std::string&>())));
static_assert(noexcept(std::declval<PinyinEngine&>().Learn(
    std::declval<const std::vector<Candidate>&>(), std::declval<const std::string&>())));
namespace {
const std::string kHello = u8"\u4f60\u597d";
const std::string kNew = u8"\u6d4b\u5624";
const Candidate kLearn{kNew, "ce'ying", 6, false};

std::string Read(const fs::path& path) {
  std::ifstream file(path, std::ios::binary);
  return {std::istreambuf_iterator<char>(file), {}};
}
void Write(const fs::path& path, const std::string& text, mode_t mode = 0600) {
  std::ofstream file(path, std::ios::binary);
  file << text;
  file.close();
  assert(file && chmod(path.c_str(), mode) == 0);
}
void Private(const fs::path& path) {
  assert(fs::create_directory(path));
  assert(chmod(path.c_str(), 0700) == 0);
}
bool Has(const Result& result, const std::string& word) {
  assert(result.ok && result.error.empty());
  return std::any_of(result.candidates.begin(), result.candidates.end(),
                     [&](const Candidate& c) { return c.text == word; });
}
Candidate Find(const Result& result, const std::string& word) {
  assert(Has(result, word));
  for (const auto& c : result.candidates) if (c.text == word) return c;
  std::abort();
}
void Bounds(const Result& r, size_t raw) {
  assert(r.ok && r.candidates.size() <= 48 && r.exact.size() <= 64);
  for (const auto& c : r.candidates) {
    assert(!c.text.empty() && !c.spelling.empty());
    assert(c.consumed > 0 && c.consumed <= raw);
  }
}
std::string Scalar(unsigned cp) {
  assert(cp >= 0x3400 && cp <= 0x9fff);
  std::string out;
  out += static_cast<char>(0xe0 | (cp >> 12));
  out += static_cast<char>(0x80 | ((cp >> 6) & 63));
  out += static_cast<char>(0x80 | (cp & 63));
  return out;
}
size_t Records(const fs::path& file) {
  auto text = Read(file);
  assert(text.find("pen-pinyin\t1\n") == 0);
  assert(text.size() <= 2 * 1024 * 1024);
  return std::count(text.begin(), text.end(), '\n') - 1;
}

void Queries(const std::string& resources, const fs::path& root) {
  const auto profile = root / "query-only";
  Result retained;
  {
    PinyinEngine e(resources, profile.string());
    auto empty = e.Query("", false);
    assert(empty.ok && empty.candidates.empty() && empty.exact.empty());
    const auto hello = Find(e.Query("nihao", false), kHello);
    assert(hello.spelling == "ni'hao" && hello.consumed == 5 && !hello.corrected);
    assert(Find(e.Query("ni'hao", false), kHello).consumed == 6);
    assert(Find(e.Query("nh", false), kHello).consumed == 2);
    assert(Find(e.Query("nihaoq", false, false), kHello).consumed == 5);
    for (const auto& sample : std::vector<std::pair<std::string, std::string>>{
         {"shurufa", u8"\u8f93\u5165\u6cd5"},
         {"nihaoshijie", u8"\u4f60\u597d\u4e16\u754c"},
         {"womenxuexizhongwen", u8"\u6211\u4eec\u5b66\u4e60\u4e2d\u6587"}}) {
      auto result = e.Query(sample.first, false);
      Bounds(result, sample.first.size());
      assert(!result.candidates.empty() && result.candidates[0].text == sample.second);
      assert(result.candidates[0].consumed == sample.first.size());
    }
    for (const auto& py : {"lve", "lue"})
      assert(Has(e.Query(py, false), u8"\u7565"));
    for (const auto& py : {"nve", "nue"})
      assert(Has(e.Query(py, false), u8"\u8650"));

    for (const auto& sample : std::vector<std::pair<std::string, size_t>>{
         {"nihoa", 5}, {"nihxao", 6}, {"nihqo", 5}, {"nihoaq", 5}, {"niao", 4}}) {
      const auto c = Find(e.Query(sample.first, false), kHello);
      assert(c.corrected && c.spelling == "ni'hao" && c.consumed == sample.second);
      const auto off = e.Query(sample.first, false, false);
      for (const auto& item : off.candidates) assert(!item.corrected);
    }
    const auto off = e.Query("niao", false, false);
    const auto on = e.Query("niao", false);
    assert(on.candidates[0].text == off.candidates[0].text);
    assert(on.candidates[1].text == off.candidates[1].text);
    auto t9 = e.Query("64426", true);
    assert(Find(t9, kHello).consumed == 5);
    assert(std::find(t9.exact.begin(), t9.exact.end(), "ni") != t9.exact.end());
    auto t9off = e.Query("64426", true, false);
    assert(t9.candidates.size() == t9off.candidates.size());
    for (size_t i = 0; i < t9.candidates.size(); ++i) {
      assert(!t9.candidates[i].corrected);
      assert(t9.candidates[i].text == t9off.candidates[i].text);
    }
    assert(Find(e.Query("6442664", true), kHello).consumed == 5);
    const auto filtered = e.Query("64426", true, true, "ni");
    assert(Find(filtered, kHello).consumed == 5);
    assert(Find(filtered, u8"\u4f60").consumed == 2);
    assert(std::find(filtered.exact.begin(), filtered.exact.end(), "hao") != filtered.exact.end());
    for (const auto& c : filtered.candidates)
      assert(c.spelling == "ni" || c.spelling.find("ni'") == 0);
    assert(Find(e.Query("6442664", true, true, "ni'hao"), kHello).consumed == 5);
    assert(Find(e.Query("64426", true, true, "ni'hao"), kHello).consumed == 5);
    assert(Find(e.Query("64426", true, true, "nihao"), kHello).consumed == 5);
    assert(Find(e.Query("64426", true, true, "ni'hao'"), kHello).consumed == 5);
    const auto refreshed = e.Query("64426", true);
    assert(refreshed.candidates.size() == t9.candidates.size());
    for (size_t i = 0; i < t9.candidates.size(); ++i)
      assert(refreshed.candidates[i].text == t9.candidates[i].text);
    for (const auto& bad : std::vector<std::string>{"'", "hao", "nihaoni", "Ni",
         "ni2", "ni hao", std::string("ni\0", 3), std::string(129, 'n')}) {
      const auto invalid = e.Query("64426", true, true, bad);
      assert(!invalid.ok && invalid.error == "invalid-filter");
      assert(invalid.candidates.empty() && invalid.exact.empty());
    }
    assert(!e.Query("", true, true, "ni").ok);
    assert(e.Query(std::string(128, '6'), true, true, "n").error == "filter-too-long");
    assert(Find(e.Query("nihao", false, true, "ignored"), kHello).consumed == 5);
    for (const auto& bad : {"Nihao", "ni hao", "ni1", "ni\nhao", "ni\thao"})
      assert(!e.Query(bad, false).ok);
    assert(!e.Query(std::string("ni\0hao", 6), false).ok);
    for (const auto& bad : {"10", "nihao", "64'426", "640"})
      assert(!e.Query(bad, true).ok);
    assert(e.Query(std::string(129, 'a'), false).error == "input-too-long");
    assert(!e.Query(std::string(129, '6'), true).ok);
    Bounds(e.Query(std::string(128, 'a'), false), 128);
    Bounds(e.Query(std::string(128, '6'), true), 128);
    for (const auto& raw : {"'", "''", "ni''hao", "zzzz", "shi", "2", "99999"})
      Bounds(e.Query(raw, raw[0] >= '2' && raw[0] <= '9'), std::string(raw).size());
    uint32_t seed = 28;
    for (size_t n = 0; n < 96; ++n) {
      std::string raw;
      for (size_t i = 0; i < 4 + n % 29; ++i) {
        seed = seed * 1664525u + 1013904223u;
        raw += static_cast<char>('a' + seed % 26);
      }
      Bounds(e.Query(raw, false), raw.size());
    }
    retained = e.Query("nihao", false);
    e.Query("zhongwen", false);
    assert(Find(retained, kHello).spelling == "ni'hao");
  }
  assert(Find(retained, kHello).consumed == 5);
  assert(!fs::exists(profile));
  std::cout << "queries: Chinese26/sentence/T9/correction/empty/limits/value lifetime passed\n";
}

void WorkerFailures(const std::string& resources, const fs::path& root) {
  const std::string directory = (root / "constructor-failure").string();
  for (int failure : {0, 1, 2}) {
    allocations_before_failure = failure;
    PinyinEngine failed(resources, directory);
    assert(allocations_before_failure == -1);
    const auto result = failed.Query("nihao", false, true, "");
    assert(!result.ok && result.error == "init-failed");
    assert(!failed.Learn({kLearn}, kNew));
    assert(!fs::exists(directory));
  }
  PinyinEngine e(resources, directory);
  const std::string raw(128, 'a');
  allocations_before_failure = 0;
  const auto result = e.Query(raw, false);
  assert(allocations_before_failure == -1);
  assert(!result.ok && result.error == "engine-failed");
  const std::vector<Candidate> records{kLearn};
  allocations_before_failure = 0;
  assert(!e.Learn(records, kNew));
  assert(allocations_before_failure == -1);
  assert(!fs::exists(directory));
  assert(Has(e.Query("nihao", false), kHello));
  std::cout << "worker failures: constructor/Query/Learn allocation exceptions contained\n";
}

void Learning(const std::string& resources, const fs::path& root) {
  const auto profile = root / "learn";
  std::string target;
  {
    PinyinEngine e(resources, profile.string());
    auto shi = e.Query("shi", false, false);
    assert(shi.candidates.size() > 2);
    auto selected = shi.candidates[1];
    target = selected.text;
    // Model the caller contract: a cancelled/stale query is discarded, not learned.
    unsigned current_generation = 1;
    const auto request_generation = current_generation;
    auto cancelled = e.Query("ceying", false);
    ++current_generation;
    bool confirmed = false;
    if (confirmed && request_generation == current_generation)
      assert(e.Learn(cancelled.candidates, kNew));
    assert(!fs::exists(profile));
    assert(!Has(e.Query("ceying", false), kNew));
    // Raw Enter/paste/OCR/secret/guest similarly never call Learn.
    assert(e.Learn({kLearn}, "not confirmed"));
    assert(!fs::exists(profile));
    assert(e.Learn({selected, kLearn}, target + kNew));
    assert(e.Query("shi", false).candidates[0].text == target);
    assert(Has(e.Query("ceying", false), kNew));
    assert(Has(e.Query("239464", true), kNew));
    assert(Records(profile / "user.tsv") == 2);
    struct stat st{};
    assert(stat(profile.c_str(), &st) == 0 && (st.st_mode & 0777) == 0700);
    assert(stat((profile / "user.tsv").c_str(), &st) == 0 &&
           (st.st_mode & 0777) == 0600 && st.st_nlink == 1);
    assert(e.Learn({kLearn}, kNew));
    assert(Read(profile / "user.tsv").find(kNew + "\t2\t") != std::string::npos);
    PinyinEngine other(resources, (root / "other").string());
    assert(!Has(other.Query("ceying", false), kNew));
    PinyinEngine disabled(resources, "");
    assert(!disabled.Learn({kLearn}, kNew));
    assert(!Has(disabled.Query("ceying", false), kNew));
    PinyinEngine overlap(resources, profile.string());
    assert(Has(overlap.Query("nihao", false), kHello));
    assert(!overlap.Learn({kLearn}, kNew));
  }
  {
    PinyinEngine e(resources, profile.string());
    assert(Has(e.Query("ceying", false), kNew));
    assert(e.Query("shi", false).candidates[0].text == target);
    auto corrected = Find(e.Query("nihoa", false), kHello);
    assert(e.Learn({corrected}, kHello));
    assert(Read(profile / "user.tsv").find("ni'hao\t" + kHello) != std::string::npos);
    assert(Read(profile / "user.tsv").find("nihoa") == std::string::npos);
    const auto before = Read(profile / "user.tsv");
    assert(e.Learn({{"secret", "ce'ying", 1, false},
                    {kNew, "ce''ying", 1, false},
                    {std::string("\xe0\x80\x80", 3), "a", 1, false},
                    {kNew, "ce", 1, false}}, kNew + "secret"));
    assert(Read(profile / "user.tsv") == before);
    assert(!e.Learn({{kNew, "abc'abc", 1, false}}, kNew));
    assert(Read(profile / "user.tsv") == before);
    assert(!e.Learn(std::vector<Candidate>(10001, kLearn), kNew));
    assert(!e.Learn({kLearn}, std::string(2 * 1024 * 1024 + 1, 'x')));
  }
  // Saturation is loaded from disk and still obeys the original ranking policy.
  const auto cap = root / "saturation";
  Private(cap);
  Write(cap / "user.tsv", "pen-pinyin\t1\nce'ying\t" + kNew + "\t1000000\t0\n");
  PinyinEngine saturated(resources, cap.string());
  assert(saturated.Learn({kLearn}, kNew));
  assert(Read(cap / "user.tsv").find("\t1000000\t") != std::string::npos);
  std::cout << "learning: confirmation/cancel contract/private/ranking/restart/frequency passed\n";
}

void Storage(const std::string& resources, const fs::path& root) {
  unsigned id = 0;
  const auto sentinel = root / "sentinel";
  Write(sentinel, "untouched");
  auto reject = [&](const fs::path& path) {
    PinyinEngine e(resources, path.string());
    assert(Has(e.Query("nihao", false), kHello));
    assert(!e.Learn({kLearn}, kNew));
    assert(Read(sentinel) == "untouched");
  };
  for (const auto& text : std::vector<std::string>{
       "", "bad", "pen-pinyin\t2\n", "pen-pinyin\t1\nmissing-newline",
       "pen-pinyin\t1\nce'ying\t" + kNew + "\t0\t1\n",
       "pen-pinyin\t1\nce'ying\t" + kNew + "\t1000001\t1\n",
       "pen-pinyin\t1\nce'ying\t" + kNew + "\t1\t-1\n",
       "pen-pinyin\t1\nce'ying\t" + kNew + "\t1\t9223372036854775808\n",
       "pen-pinyin\t1\nce'ying\t" + kNew + "\t1\t1\textra\n",
       "pen-pinyin\t1\nabc'abc\t" + kNew + "\t1\t1\n",
       "pen-pinyin\t1\na\t\xed\xa0\x80\t1\t1\n",
       "pen-pinyin\t1\nce'ying\t" + kNew + "\t1\t1\nce'ying\t" + kNew + "\t1\t2\n",
       std::string(2 * 1024 * 1024 + 1, 'x')}) {
    const auto path = root / ("bad-" + std::to_string(id++));
    Private(path);
    Write(path / "user.tsv", text);
    reject(path);
    assert(Read(path / "user.tsv") == text);
  }
  const auto unsafe = root / "unsafe";
  Private(unsafe);
  fs::create_symlink(sentinel, unsafe / "user.tsv");
  reject(unsafe);
  fs::remove(unsafe / "user.tsv");
  fs::create_hard_link(sentinel, unsafe / "user.tsv");
  reject(unsafe);
  fs::remove(unsafe / "user.tsv");
  assert(mkfifo((unsafe / "user.tsv").c_str(), 0600) == 0);
  reject(unsafe);
  fs::remove(unsafe / "user.tsv");
  Write(unsafe / "user.tsv", "pen-pinyin\t1\n", 0644);
  reject(unsafe);
  assert(chmod((unsafe / "user.tsv").c_str(), 01600) == 0);
  reject(unsafe);
  fs::remove(unsafe / "user.tsv");
  assert(chmod(unsafe.c_str(), 0755) == 0);
  reject(unsafe);
  assert(chmod(unsafe.c_str(), 0700) == 0);
  const auto link = root / "link";
  fs::create_directory_symlink(unsafe, link);
  reject(link);
  reject(link / "child");
  assert(!fs::exists(unsafe / "child"));
  reject(unsafe / ".." / "unsafe");
  assert(!fs::exists(unsafe / "user.tsv"));
  {
    const auto path = root / "failed-publish";
    PinyinEngine e(resources, path.string());
    assert(e.Learn({kLearn}, kNew));
    const auto before = Read(path / "user.tsv");
    for (unsigned i = 0; i < 100; ++i)
      fs::create_symlink(sentinel, path / (".user.tsv." + std::to_string(getpid()) +
                                          "." + std::to_string(i) + ".part"));
    assert(!e.Learn({kLearn}, kNew));
    assert(Read(path / "user.tsv") == before);
    assert(Read(sentinel) == "untouched");
    assert(Has(e.Query("nihao", false), kHello));
    assert(!e.Learn({kLearn}, kNew));
  }
  {
    const auto path = root / "replace-attack";
    PinyinEngine e(resources, path.string());
    assert(e.Learn({kLearn}, kNew));
    fs::remove(path / "user.tsv");
    fs::create_symlink(sentinel, path / "user.tsv");
    assert(!e.Learn({kLearn}, kNew));
    assert(Read(sentinel) == "untouched");
  }
  {
    const auto path = root / "bad-resources";
    PinyinEngine e((root / "not-installed").string(), path.string());
    assert(e.Query("", false).ok);
    auto result = e.Query("nihao", false);
    assert(!result.ok && result.error == "resources-unavailable");
    assert(result.candidates.empty());
    assert(!e.Learn({kLearn}, kNew));
    assert(!fs::exists(path / "user.tsv"));
    PinyinEngine empty("", "");
    assert(empty.Query("nihao", false).error == "resources-unavailable");
    PinyinEngine nul(resources + std::string(1, '\0') + "/ignored", "");
    assert(nul.Query("nihao", false).error == "resources-unavailable");
  }
  std::cout << "storage: corruption/bounds/symlinks/hardlinks/FIFO/permissions/atomic failure passed\n";
}

void Eviction(const std::string& resources, const fs::path& root) {
  const auto path = root / "bounded";
  PinyinEngine e(resources, path.string());
  std::vector<Candidate> records;
  std::string text;
  for (unsigned i = 0; i < 10000; ++i) {
    const auto word = Scalar(0x4e00 + i);
    records.push_back({word, "a", 1, false});
    text += word;
  }
  assert(e.Learn(records, text));
  assert(Records(path / "user.tsv") == 10000);
  records.clear(); text.clear();
  for (unsigned i = 0; i < 10; ++i) {
    const auto word = Scalar(0x4e00 + 10000 + i);
    records.push_back({word, "a", 1, false});
    text += word;
  }
  assert(e.Learn(records, text));
  assert(Records(path / "user.tsv") == 10000);
  assert(Read(path / "user.tsv").find("a\t" + Scalar(0x4e00) + "\t") == std::string::npos);
  // Evicted additions must not linger in the live decoder.
  assert(!Has(e.Query("a", false, false), Scalar(0x4e00)));
  records.clear(); text.clear();
  std::string py;
  for (unsigned i = 0; i < 31; ++i) py += "ang'";
  py += "ang";
  for (unsigned i = 0; i < 10000; ++i) {
    std::string word = Scalar(0x4e00 + i);
    for (unsigned j = 0; j < 31; ++j) word += u8"\u5b89";
    records.push_back({word, py, 127, false});
    text += word;
  }
  assert(e.Learn(records, text));
  const auto count = Records(path / "user.tsv");
  assert(count > 0 && count < 10000);
  assert(Read(path / "user.tsv").find("ang'ang'ang'") != std::string::npos);
  std::cout << "eviction: 10000 records/2MiB/oldest-first/live-decoder reset passed\n";
}
}  // namespace

int main(int argc, char** argv) {
  assert(argc == 3);
  const std::string resources = argv[1];
  const fs::path root = argv[2];
  assert(fs::is_directory(root));
  Queries(resources, root);
  WorkerFailures(resources, root);
  Learning(resources, root);
  Storage(resources, root);
  Eviction(resources, root);
  std::cout << "Independent pen::PinyinEngine host acceptance passed\n";
}

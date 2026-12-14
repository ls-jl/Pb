// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// BoundSources, Arm64Module, ForbiddenRuntime
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_update_archive.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <map>
#include <set>
#include <sys/stat.h>

#if defined(PEN_UPDATE_ARCHIVE_HOST_TEST)
#include "pen_update_archive_host_support.h"
#else
#include "base/files/file.h"
#include "base/json/json_reader.h"
#include "base/memory/raw_ptr.h"
#include "base/strings/string_number_conversions.h"
#include "base/values.h"
#include "crypto/hash.h"
#include "third_party/zlib/google/zip_reader.h"
#include "third_party/zlib/zlib.h"
#endif

namespace pen::update {
namespace {
constexpr char kRuntime[] = "assets/browser-runtime/";
constexpr char kRuntimeManifest[] = "assets/browser-runtime/runtime-manifest.json";
constexpr char kContract[] = "assets/browser-launch-contract.json";
constexpr char kJsapi[] = "libs/libjsapi_browser_12345.so";
constexpr char kJsapiBuild[] = "assets/browser-jsapi-build.json";
constexpr char kApp[] = "assets/browser-app.json";
constexpr char kUpload[] = "assets/browser-log-upload.json";

bool Cancelled(const std::atomic_bool* cancel) {
  return cancel && cancel->load(std::memory_order_relaxed);
}
bool SafePath(std::string_view path, bool directory = false) {
  if (path.empty() || path.size() > 512 || path.front() == '/') return false;
  if (directory && path.back() == '/') path.remove_suffix(1);
  if (path.empty()) return false;
  while (!path.empty()) {
    size_t slash = path.find('/');
    auto part = path.substr(0, slash);
    if (part.empty() || part == "." || part == "..") return false;
    for (unsigned char c : part) {
      if (c < 0x20 || c >= 0x7f || c == '\\' || c == ':' || c == '%') return false;
    }
    if (slash == std::string_view::npos) return true;
    path.remove_prefix(slash + 1);
    if (path.empty()) return false;
  }
  return false;
}
bool HexHash(std::string_view hash) {
  return hash.size() == 64 && std::all_of(hash.begin(), hash.end(), [](char c) {
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
  });
}
std::string Digest(crypto::hash::Hasher& hasher) {
  std::array<uint8_t, 32> bytes;
  hasher.Finish(bytes);
  return base::HexEncodeLower(bytes);
}
bool Read(base::File& file, uint64_t offset, base::span<uint8_t> bytes) {
  auto read = file.Read(static_cast<int64_t>(offset), bytes);
  return read && *read == bytes.size();
}
std::optional<std::string> HashArchive(base::File& file, uint64_t length,
                                     const std::atomic_bool* cancel) {
  crypto::hash::Hasher hash(crypto::hash::kSha256);
  std::array<uint8_t, 64 * 1024> buffer;
  for (uint64_t offset = 0; offset < length; ) {
    if (Cancelled(cancel)) return std::nullopt;
    auto bytes = base::span(buffer).first(static_cast<size_t>(
        std::min<uint64_t>(buffer.size(), length - offset)));
    if (!Read(file, offset, bytes)) return std::nullopt;
    hash.Update(bytes);
    offset += bytes.size();
  }
  return Digest(hash);
}
uint32_t U16(base::span<const uint8_t> b, size_t p) {
  return b[p] | (uint32_t{b[p + 1]} << 8);
}
uint32_t U32(base::span<const uint8_t> b, size_t p) {
  return U16(b, p) | (U16(b, p + 2) << 16);
}
struct CentralEntry {
  std::string path;
  uint64_t size;
  uint32_t crc;
  bool directory;
  uint32_t mode;
};

// Validate raw names before ZipReader normalizes them (including embedded NULs
// and Unicode-path extra fields). ZIP64/multidisk/SFX are intentionally refused.
ArchiveError CentralDirectory(base::File& file, uint64_t size,
                              const ArchiveLimits& limits,
                              std::vector<CentralEntry>* entries,
                              const std::atomic_bool* cancel) {
  if (size < 22) return ArchiveError::kZip;
  std::vector<uint8_t> tail(std::min<uint64_t>(size, 65557));
  if (!Read(file, size - tail.size(), tail)) return ArchiveError::kFile;
  size_t eocd = tail.size() - 22;
  while (U32(tail, eocd) != 0x06054b50 || eocd + 22 + U16(tail, eocd + 20) != tail.size()) {
    if (!eocd) return ArchiveError::kZip;
    --eocd;
  }
  uint64_t count = U16(tail, eocd + 10);
  uint64_t start = U32(tail, eocd + 16), length = U32(tail, eocd + 12);
  if (U16(tail, eocd + 4) || U16(tail, eocd + 6) ||
      U16(tail, eocd + 8) != count || !count || count == 65535 ||
      start == 0xffffffff || length == 0xffffffff ||
      start + length != size - tail.size() + eocd) return ArchiveError::kZip;
  if (count > limits.entries) return ArchiveError::kLimit;
  uint64_t offset = start, total = 0;
  std::set<std::string> names;
  std::set<std::string> file_names;
  std::vector<std::pair<uint64_t, uint64_t>> local_extents;
  for (uint64_t i = 0; i < count; ++i) {
    if (Cancelled(cancel)) return ArchiveError::kCancelled;
    std::array<uint8_t, 46> h;
    if (offset + h.size() > start + length || !Read(file, offset, h) || U32(h, 0) != 0x02014b50)
      return ArchiveError::kZip;
    uint32_t flags = U16(h, 8), method = U16(h, 10), n = U16(h, 28);
    uint64_t unpacked = U32(h, 24), compressed = U32(h, 20), local = U32(h, 42);
    uint64_t next = offset + 46 + n + U16(h, 30) + U16(h, 32);
    if (flags & (1 | 0x40 | 0x2000) || (method != 0 && method != 8) ||
        U16(h, 34) || unpacked == 0xffffffff || compressed == 0xffffffff ||
        !n || n > 512 || next > start + length || local >= start)
      return ArchiveError::kZip;
    std::vector<uint8_t> raw(n);
    if (!Read(file, offset + 46, raw)) return ArchiveError::kFile;
    std::string path(raw.begin(), raw.end());
    uint32_t mode = U32(h, 38) >> 16;
    bool directory = path.back() == '/';
    uint32_t type = mode & S_IFMT;
    if (!SafePath(path, directory) || (mode & 07000) || (type && type != S_IFREG && type != S_IFDIR) ||
        (type == S_IFREG && directory) || (type == S_IFDIR && !directory))
      return ArchiveError::kPath;
    auto key = directory ? path.substr(0, path.size() - 1) : path;
    if (!names.insert(key).second) return ArchiveError::kDuplicate;
    if (!directory) file_names.insert(key);
    if ((directory && unpacked) || unpacked > limits.entry_bytes ||
        unpacked > limits.total_bytes - total) return ArchiveError::kLimit;
    total += unpacked;
    // Bind local names/sizes to central metadata; never let another parser
    // interpret a different path or compression method at the local offset.
    std::array<uint8_t, 30> lh;
    if (!Read(file, local, lh) || U32(lh, 0) != 0x04034b50 ||
        U16(lh, 6) != flags || U16(lh, 8) != method || U16(lh, 26) != n ||
        local + 30 + n + U16(lh, 28) + compressed > start)
      return ArchiveError::kZip;
    std::vector<uint8_t> local_name(n);
    if (!Read(file, local + 30, local_name) || local_name != raw) return ArchiveError::kPath;
    if (!(flags & 8) && (U32(lh, 14) != U32(h, 16) ||
        U32(lh, 18) != compressed || U32(lh, 22) != unpacked)) return ArchiveError::kZip;
    uint64_t local_end = local + 30 + n + U16(lh, 28) + compressed;
    if (flags & 8) {
      std::array<uint8_t, 16> descriptor;
      if (local_end + 12 > start ||
          !Read(file, local_end, base::span(descriptor).first(12u))) return ArchiveError::kZip;
      size_t prefix = U32(descriptor, 0) == 0x08074b50 ? 4 : 0;
      if (prefix && (local_end + 16 > start || !Read(file, local_end, descriptor)))
        return ArchiveError::kZip;
      if (U32(descriptor, prefix) != U32(h, 16) || U32(descriptor, prefix + 4) != compressed ||
          U32(descriptor, prefix + 8) != unpacked) return ArchiveError::kZip;
      local_end += 12 + prefix;
    }
    local_extents.emplace_back(local, local_end);
    entries->push_back({std::move(path), unpacked, U32(h, 16), directory, mode});
    offset = next;
  }
  if (offset != start + length) return ArchiveError::kZip;
  std::sort(local_extents.begin(), local_extents.end());
  uint64_t end = 0;
  if (local_extents.front().first != 0) return ArchiveError::kZip;
  for (auto extent : local_extents) {
    if (extent.first < end) return ArchiveError::kZip;
    end = extent.second;
  }
  for (const auto& entry : *entries) {
    for (size_t slash = entry.path.find('/'); slash != std::string::npos;
         slash = entry.path.find('/', slash + 1)) {
      auto prefix = entry.path.substr(0, slash);
      if (file_names.contains(prefix))
        return ArchiveError::kPath;
    }
  }
  return ArchiveError::kNone;
}

// JSONReader accepts duplicate object keys. This structural preflight operates
// only on already-parsed RFC JSON and decodes keys with JSONReader itself.
bool UniqueKeys(std::string_view text) {
  struct Frame { bool object; bool key; std::set<std::string> keys; };
  std::vector<Frame> stack;
  for (size_t i = 0; i < text.size(); ++i) {
    char c = text[i];
    if (c == '{' || c == '[') stack.push_back({c == '{', c == '{', {}});
    else if (c == '}' || c == ']') { if (stack.empty()) return false; stack.pop_back(); }
    else if (c == ',' && !stack.empty() && stack.back().object) stack.back().key = true;
    else if (c == '"') {
      size_t start = i++;
      while (i < text.size() && text[i] != '"') {
        if (text[i] == '\\') ++i;
        ++i;
      }
      if (i >= text.size()) return false;
      if (!stack.empty() && stack.back().object && stack.back().key) {
        auto key = base::JSONReader::Read(text.substr(start, i - start + 1), base::JSON_PARSE_RFC);
        if (!key || !key->GetIfString() || !stack.back().keys.insert(*key->GetIfString()).second)
          return false;
        stack.back().key = false;
      }
    }
  }
  return stack.empty();
}
std::optional<base::DictValue> Metadata(std::string_view text) {
  auto value = base::JSONReader::Read(text, base::JSON_PARSE_RFC, 64);
  if (!value || !value->GetIfDict() || !UniqueKeys(text)) return std::nullopt;
  return std::move(*value).TakeDict();
}
bool StringIs(const base::DictValue& dict, std::string_view key, std::string_view expected) {
  auto* value = dict.FindString(key);
  return value && *value == expected;
}
bool BoundSources(const base::DictValue& inputs, const base::DictValue& sources) {
  if (inputs.empty()) return false;
  for (const auto item : inputs) {
    const auto* hash = item.second.GetIfString();
    if (!SafePath(item.first) || !hash || !HexHash(*hash) ||
        !StringIs(sources, item.first, *hash)) return false;
  }
  return true;
}
bool Obsolete(const base::Value& value) {
  if (const auto* dict = value.GetIfDict()) {
    for (const auto item : *dict) {
      if (item.first == "importWpeData" || item.first == "browser_import_wpe_data" ||
          item.first == "import_wpe_data" || item.first == "CHROMIUM_WPE_IMPORT_MODE" ||
          item.first == "WPE_IMPORT_MODE" || Obsolete(item.second)) return true;
    }
  } else if (const auto* list = value.GetIfList()) {
    for (const auto& child : *list) if (Obsolete(child)) return true;
  }
  return false;
}
bool CredentialKeys(const base::Value& value) {
  if (const auto* dict = value.GetIfDict()) {
    for (const auto item : *dict) {
      std::string key(item.first);
      std::transform(key.begin(), key.end(), key.begin(), [](unsigned char c) {
        return c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c;
      });
      if (key == "token" || key == "authorization" || key == "log_upload_token" ||
          key == "bearer_token" || CredentialKeys(item.second)) return true;
    }
  } else if (const auto* list = value.GetIfList()) {
    for (const auto& child : *list) if (CredentialKeys(child)) return true;
  }
  return false;
}
bool UploadToken(std::string_view token) {
  if (token.size() < 32 || token.size() > 4096) return false;
  size_t padding = 0;
  std::set<char> distinct;
  for (char c : token) {
    if (c == '=') { if (++padding > 2) return false; continue; }
    if (padding || !((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
        (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '~' ||
        c == '+' || c == '/' || c == '-')) return false;
    distinct.insert(c);
  }
  return distinct.size() >= 8;
}
bool Arm64(std::string_view head) {
  return head.size() >= 64 && head.substr(0, 4) == std::string_view("\x7f" "ELF", 4) &&
         head[4] == 2 && head[5] == 1 && head[6] == 1 &&
         (head[16] == 2 || head[16] == 3) && head[17] == 0 &&
         static_cast<unsigned char>(head[18]) == 183 && head[19] == 0;
}
bool Arm64Module(std::string_view path, std::string_view head) {
  constexpr std::string_view prefix = "gpu/modules/";
  if (!path.starts_with(prefix) || !path.ends_with(".ko")) return false;
  auto suffix = path.substr(prefix.size());
  const auto slash = suffix.find('/');
  if (slash == std::string_view::npos || !slash || suffix.find('/', slash + 1) != suffix.npos ||
      suffix.size() - slash <= 4) return false;
  // Kernel objects are ET_REL, not ET_EXEC/ET_DYN. They remain bound to the
  // runtime inventory; this validates packaging, not module ABI/load admission.
  return head.size() >= 64 && head.substr(0, 4) == std::string_view("\x7f" "ELF", 4) &&
      head[4] == 2 && head[5] == 1 && head[6] == 1 && head[16] == 1 && head[17] == 0 &&
      static_cast<unsigned char>(head[18]) == 183 && head[19] == 0;
}
bool ForbiddenRuntime(std::string path) {
  std::transform(path.begin(), path.end(), path.begin(), [](unsigned char c) {
    return c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c;
  });
  auto slash = path.rfind('/');
  auto name = path.substr(slash == std::string::npos ? 0 : slash + 1);
  return name == "generated-code-cache-policy" || name == "gpu-upload-reclaim-policy" ||
         name.find("content_shell") != std::string::npos || name.starts_with("libwpe") ||
         name.starts_with("libwebkit") || path.starts_with("wpe/") ||
         path.find("/wpe/") != std::string::npos || path.find("wpe-runtime") != std::string::npos;
}
class EntryWriter final : public zip::WriterDelegate {
 public:
  EntryWriter(uint64_t expected, bool metadata, const std::atomic_bool* cancel)
      : expected_(expected), metadata_(metadata), cancel_(cancel) {}
  bool WriteBytes(base::span<const uint8_t> bytes) override {
    if (Cancelled(cancel_) || bytes.size() > expected_ - size) return false;
    hash.Update(bytes);
    crc = crc32(crc, bytes.data(), static_cast<unsigned>(bytes.size()));
    size += bytes.size();
    if (head.size() < 64) head.append(reinterpret_cast<const char*>(bytes.data()),
                                    std::min<size_t>(64 - head.size(), bytes.size()));
    if (metadata_) text.append(reinterpret_cast<const char*>(bytes.data()), bytes.size());
    return true;
  }
  uint64_t size = 0;
  uint32_t crc = 0;
  std::string text;
  std::string head;
  crypto::hash::Hasher hash{crypto::hash::kSha256};
 private:
  uint64_t expected_;
  bool metadata_;
  raw_ptr<const std::atomic_bool> cancel_;
};
}  // namespace

ArchiveResult VerifyUpdateArchive(const base::FilePath& path, Version expected_version,
                                  const std::atomic_bool* cancel,
                                  const ArchiveLimits& limits) {
  ArchiveResult result;
  result.target_version = expected_version;
  auto fail = [&](ArchiveError error) {
    result.error = Cancelled(cancel) ? ArchiveError::kCancelled : error;
    result.files.clear();
    return result;
  };
  if (Cancelled(cancel)) return fail(ArchiveError::kCancelled);
  base::File file(path, base::File::FLAG_OPEN | base::File::FLAG_READ);
  if (!file.IsValid() || file.GetLength() < 0) return fail(ArchiveError::kFile);
  uint64_t length = static_cast<uint64_t>(file.GetLength());
  if (length > limits.archive_bytes || length > 0xffffffffULL) return fail(ArchiveError::kLimit);
  std::vector<CentralEntry> central;
  auto error = CentralDirectory(file, length, limits, &central, cancel);
  if (error != ArchiveError::kNone) return fail(error);
  auto archive_hash = HashArchive(file, length, cancel);
  if (!archive_hash) return fail(ArchiveError::kFile);
  result.archive_sha256 = *archive_hash;
  result.archive_size = length;
  zip::ZipReader reader;
  if (!reader.OpenFromPlatformFile(file.GetPlatformFile())) return fail(ArchiveError::kZip);
  std::map<std::string, ArchiveFileFact> facts;
  std::map<std::string, std::string> heads;
  std::map<std::string, base::DictValue> metadata;
  const std::set<std::string> metadata_names = {"manifest.json", kContract, kRuntimeManifest, kJsapiBuild, kApp};
  size_t index = 0;
  while (const auto* entry = reader.Next()) {
    if (Cancelled(cancel)) return fail(ArchiveError::kCancelled);
    if (index >= central.size()) return fail(ArchiveError::kZip);
    const auto& raw = central[index++];
    if (entry->path_in_original_encoding != raw.path || entry->is_unsafe ||
        entry->path.AsUTF8Unsafe() != raw.path || entry->is_symbolic_link || entry->is_encrypted ||
        entry->is_directory != raw.directory || entry->original_size < 0 ||
        static_cast<uint64_t>(entry->original_size) != raw.size) return fail(ArchiveError::kPath);
    if (raw.directory) continue;
    bool is_metadata = metadata_names.contains(raw.path) || raw.path == kUpload;
    if (is_metadata && raw.size > limits.metadata_bytes) return fail(ArchiveError::kLimit);
    if ((raw.path == kApp || raw.path == kUpload) && raw.size > 8192)
      return fail(ArchiveError::kLimit);
    if (raw.path == kUpload && (raw.mode & 07777) != 0600) return fail(ArchiveError::kMetadata);
    EntryWriter writer(raw.size, is_metadata, cancel);
    if (!reader.ExtractCurrentEntry(&writer) || writer.size != raw.size || writer.crc != raw.crc)
      return fail(ArchiveError::kCrc);
    ArchiveFileFact fact{raw.path, writer.size, Digest(writer.hash)};
    facts.emplace(raw.path, fact);
    heads.emplace(raw.path, std::move(writer.head));
    if (is_metadata) {
      auto dict = Metadata(writer.text);
      if (!dict) return fail(ArchiveError::kMetadata);
      metadata.emplace(raw.path, std::move(*dict));
    }
  }
  if (!reader.ok() || index != central.size()) return fail(ArchiveError::kZip);
  for (const auto& name : metadata_names) if (!metadata.contains(name)) return fail(ArchiveError::kMetadata);
  const auto& manifest = metadata.at("manifest.json");
  // Falcon propagates package.json's app version to manifest.json.
  auto* version = manifest.FindString("version");
  if (!StringIs(manifest, "appid", kUpdateAppId) || !version ||
      Version::Parse(*version) != std::optional<Version>(expected_version))
    return fail(ArchiveError::kAppIdentity);
  const auto& app = metadata.at(kApp);
  if (app.size() != 3 || app.FindInt("schema_version") != 1 || !StringIs(app, "appid", kUpdateAppId) ||
      !StringIs(app, "version", *version)) return fail(ArchiveError::kAppIdentity);
  const auto* props = manifest.FindDict("props");
  if (props && props->Find("browser_update_install_trial")) return fail(ArchiveError::kStartup);
  if (!props || !StringIs(*props, "browser_engine", "chromium") ||
      !StringIs(*props, "browser_keyboard_renderer", "chromium") ||
      props->FindBool("browser_input_enabled") != true ||
      props->FindBool("browser_diagnostics") != false ||
      props->FindBool("browser_diagnostic_capture") != false ||
      props->FindInt("browser_diagnostic_timeout_seconds") != 0 ||
      !StringIs(*props, "browser_test_url", "") ||
      !StringIs(*props, "browser_gpu_startup_override", "")) return fail(ArchiveError::kStartup);
  // Recursively reject removed WPE import switches, even if set to false.
  for (const auto& name : metadata_names) {
    auto wrapped = base::Value(metadata.at(name).Clone());
    if (Obsolete(wrapped) || CredentialKeys(wrapped)) return fail(ArchiveError::kMetadata);
  }
  const auto& contract = metadata.at(kContract);
  if (contract.size() != 6 || !StringIs(contract, "version", "chromium-standalone-v3"))
    return fail(ArchiveError::kBinding);
  const auto* assets = contract.FindDict("package_assets");
  bool has_upload = facts.contains(kUpload);
  if (!assets || assets->size() != (has_upload ? 2u : 1u) ||
      !StringIs(*assets, kApp, facts.at(kApp).sha256) ||
      (has_upload && !StringIs(*assets, kUpload, facts.at(kUpload).sha256)))
    return fail(ArchiveError::kBinding);
  if (has_upload) {
    const auto& upload = metadata.at(kUpload);
    auto* token = upload.FindString("token");
    if (upload.size() != 2 || !StringIs(upload, "endpoint", "https://cdn.ls-jl.cn/api/logs") ||
        !token || !UploadToken(*token)) return fail(ArchiveError::kMetadata);
  }
  const auto* sources = contract.FindDict("source_inputs");
  if (!sources || sources->empty()) return fail(ArchiveError::kBinding);
  for (const auto item : *sources) {
    auto* sha = item.second.GetIfString();
    if (!SafePath(item.first) || !sha || !HexHash(*sha)) return fail(ArchiveError::kBinding);
  }
  for (auto pair : {std::pair{kJsapi, "jsapi_sha256"},
                    std::pair{kJsapiBuild, "jsapi_build_sha256"},
                    std::pair{kRuntimeManifest, "runtime_manifest_sha256"}}) {
    auto it = facts.find(pair.first);
    if (it == facts.end() || !StringIs(contract, pair.second, it->second.sha256))
      return fail(ArchiveError::kBinding);
  }
  const auto& jsapi = metadata.at(kJsapiBuild);
  if (jsapi.FindInt("schema") != 2 || !StringIs(jsapi, "sha256", facts.at(kJsapi).sha256) ||
      !jsapi.FindDict("source_inputs") || !BoundSources(*jsapi.FindDict("source_inputs"), *sources) ||
      !Arm64(heads.at(kJsapi))) return fail(ArchiveError::kBinding);
  const auto& runtime = metadata.at(kRuntimeManifest);
  const auto* code_cache_trial = runtime.Find("generated_code_cache_trial");
  if (code_cache_trial && !code_cache_trial->is_none()) return fail(ArchiveError::kRuntime);
  const auto* upload_reclaim_trial = runtime.Find("gpu_upload_reclaim_trial");
  if (upload_reclaim_trial && !upload_reclaim_trial->is_none()) return fail(ArchiveError::kRuntime);
  if (!StringIs(runtime, "engine", "pen_browser") ||
      !StringIs(runtime, "launcher", "native_supervisor")) return fail(ArchiveError::kRuntime);
  const auto* rows = runtime.FindList("files");
  if (!rows || rows->size() > limits.entries) return fail(ArchiveError::kRuntime);
  std::set<std::string> inventory;
  for (const auto& row : *rows) {
    const auto* dict = row.GetIfDict();
    const auto* name = dict ? dict->FindString("path") : nullptr;
    auto bytes = dict ? dict->FindDouble("bytes") : std::nullopt;
    if (!name || !SafePath(*name) || !inventory.insert(*name).second || !bytes ||
        !std::isfinite(*bytes) || *bytes < 0 || *bytes > static_cast<double>(limits.entry_bytes) ||
        std::floor(*bytes) != *bytes) return fail(ArchiveError::kRuntime);
    auto it = facts.find(std::string(kRuntime) + *name);
    if (it == facts.end() || it->second.size != static_cast<uint64_t>(*bytes) ||
        !StringIs(*dict, "sha256", it->second.sha256)) return fail(ArchiveError::kBinding);
  }
  size_t engines = 0;
  for (const auto& [name, fact] : facts) {
    if (ForbiddenRuntime(name)) return fail(ArchiveError::kRuntime);
    auto basename = name.substr(name.rfind('/') == std::string::npos ? 0 : name.rfind('/') + 1);
    if (basename == "pen_browser") {
      ++engines;
      if (name != std::string(kRuntime) + "pen_browser") return fail(ArchiveError::kRuntime);
    }
    if (!name.starts_with(kRuntime)) continue;
    auto relative = name.substr(sizeof(kRuntime) - 1);
    if (relative == "runtime-manifest.json") continue;
    if (!inventory.contains(relative) || ForbiddenRuntime(relative)) return fail(ArchiveError::kRuntime);
    if (relative.ends_with(".ko") ? !Arm64Module(relative, heads.at(name)) :
        heads.at(name).starts_with(std::string_view("\x7f" "ELF", 4)) && !Arm64(heads.at(name)))
      return fail(ArchiveError::kRuntime);
  }
  if (engines != 1) return fail(ArchiveError::kRuntime);
  for (auto required : {"pen_browser", "pen_state", "pen-update-verify", "browser-supervisor", "libexec/browser-spawn"}) {
    auto it = heads.find(std::string(kRuntime) + required);
    if (it == heads.end() || !inventory.contains(required) || !Arm64(it->second))
      return fail(ArchiveError::kRuntime);
  }
  const auto* engine_build = runtime.FindDict("engine_build");
  const auto* outputs = engine_build ? engine_build->FindDict("outputs") : nullptr;
  if (!engine_build || !StringIs(*engine_build, "kind", "completed_engine_build_v1") ||
      !StringIs(*engine_build, "engine", "pen_browser") || !outputs)
    return fail(ArchiveError::kBinding);
  // Assembly strips the shipped binaries: build outputs describe unstripped
  // files, while the runtime inventory binds the actual shipped bytes.
  for (auto name : {"pen_browser", "pen_state", "pen-update-verify"}) {
    auto* hash = outputs->FindString(name);
    if (!hash || !HexHash(*hash))
      return fail(ArchiveError::kBinding);
  }
  if (!StringIs(runtime, "unstripped_content_sha256", *outputs->FindString("pen_browser")))
    return fail(ArchiveError::kBinding);
  for (const auto* inputs : {runtime.FindDict("helper_inputs"), engine_build->FindDict("producer_inputs")}) {
    if (inputs && !BoundSources(*inputs, *sources)) return fail(ArchiveError::kBinding);
  }
  if (file.GetLength() != static_cast<int64_t>(length) || Cancelled(cancel))
    return fail(ArchiveError::kFile);
  // Detect an ordinary concurrent rewrite, even if it preserved file length.
  if (HashArchive(file, length, cancel) != archive_hash) return fail(ArchiveError::kFile);
  result.app_id = kUpdateAppId;
  result.launch_contract_sha256 = facts.at(kContract).sha256;
  for (auto& [name, fact] : facts) result.files.push_back(std::move(fact));
  result.error = ArchiveError::kNone;
  if (Cancelled(cancel)) return fail(ArchiveError::kCancelled);
  return result;
}
}  // namespace pen::update

// Host-only adapters for running the unchanged verifier policy under sanitizers.
// ZIP decoding uses pinned Chromium minizip, JSON uses pinned JsonCpp, hashing
// uses host OpenSSL. This is not a runtime test of Chromium base/ZipReader.
#ifndef PEN_UPDATE_ARCHIVE_HOST_SUPPORT_H_
#define PEN_UPDATE_ARCHIVE_HOST_SUPPORT_H_
#include <array>
#include <fcntl.h>
#include <map>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <variant>
#include <vector>
#include <openssl/evp.h>
#include <json/json.h>
#include <zlib.h>
#include "third_party/zlib/contrib/minizip/unzip.h"

template<class T> using raw_ptr = T*;
namespace base {
using std::span;
class File {
 public:
  static constexpr int FLAG_OPEN = 1, FLAG_READ = 2;
  File(const FilePath& path, int) : fd_(open(path.AsUTF8Unsafe().c_str(), O_RDONLY)) {}
  ~File() { if (fd_ >= 0) close(fd_); }
  bool IsValid() const { return fd_ >= 0; }
  int GetPlatformFile() const { return fd_; }
  int64_t GetLength() const { struct stat s; return fstat(fd_, &s) ? -1 : s.st_size; }
  std::optional<size_t> Read(int64_t offset, span<uint8_t> data) {
    ssize_t count = pread(fd_, data.data(), data.size(), offset);
    if (count < 0) return std::nullopt;
    return static_cast<size_t>(count);
  }
 private:
  int fd_;
};
inline std::string HexEncodeLower(span<const uint8_t> bytes) {
  std::string out;
  for (auto b : bytes) { out += "0123456789abcdef"[b >> 4]; out += "0123456789abcdef"[b & 15]; }
  return out;
}
struct DictValue;
struct ListValue;
class Value {
 public:
  Value() = default;
  bool is_none() const { return std::holds_alternative<std::monostate>(data_); }
  explicit Value(bool v) : data_(v) {}
  explicit Value(int v) : data_(v) {}
  explicit Value(double v) : data_(v) {}
  explicit Value(std::string v) : data_(std::move(v)) {}
  explicit Value(DictValue v);
  explicit Value(ListValue v);
  const std::string* GetIfString() const { return std::get_if<std::string>(&data_); }
  const DictValue* GetIfDict() const {
    const auto* v = std::get_if<std::shared_ptr<DictValue>>(&data_); return v ? v->get() : nullptr;
  }
  const ListValue* GetIfList() const {
    const auto* v = std::get_if<std::shared_ptr<ListValue>>(&data_); return v ? v->get() : nullptr;
  }
  std::optional<bool> GetIfBool() const {
    const auto* v = std::get_if<bool>(&data_); return v ? std::optional(*v) : std::nullopt;
  }
  std::optional<int> GetIfInt() const {
    const auto* v = std::get_if<int>(&data_); return v ? std::optional(*v) : std::nullopt;
  }
  std::optional<double> GetIfDouble() const {
    if (const auto* v = std::get_if<double>(&data_)) return *v;
    if (const auto* v = std::get_if<int>(&data_)) return *v;
    return std::nullopt;
  }
  DictValue TakeDict();
 private:
  std::variant<std::monostate, bool, int, double, std::string,
               std::shared_ptr<DictValue>, std::shared_ptr<ListValue>> data_;
};
struct ListValue : std::vector<Value> {};
struct DictValue : std::map<std::string, Value> {
  const Value* Find(std::string_view key) const {
    auto it = find(std::string(key)); return it == end() ? nullptr : &it->second;
  }
  const std::string* FindString(std::string_view k) const { auto* v = Find(k); return v ? v->GetIfString() : nullptr; }
  const DictValue* FindDict(std::string_view k) const { auto* v = Find(k); return v ? v->GetIfDict() : nullptr; }
  const ListValue* FindList(std::string_view k) const { auto* v = Find(k); return v ? v->GetIfList() : nullptr; }
  std::optional<bool> FindBool(std::string_view k) const { auto* v = Find(k); return v ? v->GetIfBool() : std::nullopt; }
  std::optional<int> FindInt(std::string_view k) const { auto* v = Find(k); return v ? v->GetIfInt() : std::nullopt; }
  std::optional<double> FindDouble(std::string_view k) const { auto* v = Find(k); return v ? v->GetIfDouble() : std::nullopt; }
  DictValue Clone() const { return *this; }
};
inline Value::Value(DictValue v) : data_(std::make_shared<DictValue>(std::move(v))) {}
inline Value::Value(ListValue v) : data_(std::make_shared<ListValue>(std::move(v))) {}
inline DictValue Value::TakeDict() { return *GetIfDict(); }
inline Value Convert(const Json::Value& value) {
  if (value.isObject()) {
    DictValue out;
    for (const auto& name : value.getMemberNames()) out.emplace(name, Convert(value[name]));
    return Value(std::move(out));
  }
  if (value.isArray()) { ListValue out; for (const auto& v : value) out.push_back(Convert(v)); return Value(std::move(out)); }
  if (value.isBool()) return Value(value.asBool());
  if (value.isString()) return Value(value.asString());
  if (value.isInt()) return Value(value.asInt());
  if (value.isNumeric()) return Value(value.asDouble());
  return Value();
}
constexpr int JSON_PARSE_RFC = 0;
struct JSONReader {
  static std::optional<Value> Read(std::string_view text, int, size_t depth = 64) {
    Json::CharReaderBuilder builder;
    builder["allowComments"] = false;
    builder["collectComments"] = false;
    builder["allowTrailingCommas"] = false;
    builder["failIfExtra"] = true;
    builder["stackLimit"] = static_cast<unsigned>(depth);
    auto reader = std::unique_ptr<Json::CharReader>(builder.newCharReader());
    Json::Value value;
    std::string errors;
    if (!reader->parse(text.data(), text.data() + text.size(), &value, &errors)) return std::nullopt;
    return Convert(value);
  }
};
}  // namespace base
namespace crypto::hash {
constexpr int kSha256 = 0;
class Hasher {
 public:
  explicit Hasher(int) : context_(EVP_MD_CTX_new()) { EVP_DigestInit_ex(context_, EVP_sha256(), nullptr); }
  ~Hasher() { EVP_MD_CTX_free(context_); }
  void Update(base::span<const uint8_t> bytes) { EVP_DigestUpdate(context_, bytes.data(), bytes.size()); }
  void Finish(base::span<uint8_t> out) { unsigned length; EVP_DigestFinal_ex(context_, out.data(), &length); }
 private:
  EVP_MD_CTX* context_;
};
}
namespace zip {
class WriterDelegate {
 public:
  virtual ~WriterDelegate() = default;
  virtual bool WriteBytes(base::span<const uint8_t>) { return true; }
};
class ZipReader {
 public:
  struct Entry {
    std::string path_in_original_encoding;
    base::FilePath path;
    bool is_unsafe = false, is_symbolic_link = false, is_encrypted = false, is_directory = false;
    int64_t original_size = 0;
  };
  ~ZipReader() { if (zip_) unzClose(zip_); }
  bool OpenFromPlatformFile(int fd) {
    zip_ = unzOpen64(("/proc/self/fd/" + std::to_string(fd)).c_str());
    return zip_ != nullptr;
  }
  const Entry* Next() {
    int code = first_ ? unzGoToFirstFile(zip_) : unzGoToNextFile(zip_);
    first_ = false;
    if (code == UNZ_END_OF_LIST_OF_FILE) return nullptr;
    if (code != UNZ_OK) { ok_ = false; return nullptr; }
    unz_file_info64 info{};
    std::array<char, 1024> name{};
    if (unzGetCurrentFileInfo64(zip_, &info, name.data(), name.size(), nullptr, 0, nullptr, 0) != UNZ_OK) {
      ok_ = false; return nullptr;
    }
    entry_.path_in_original_encoding = name.data();
    entry_.path = base::FilePath(name.data());
    entry_.is_directory = entry_.path_in_original_encoding.ends_with('/');
    entry_.is_symbolic_link = ((info.external_fa >> 16) & S_IFMT) == S_IFLNK;
    entry_.is_encrypted = info.flag & 1;
    entry_.original_size = info.uncompressed_size;
    return &entry_;
  }
  bool ok() const { return ok_; }
  bool ExtractCurrentEntry(WriterDelegate* writer) {
    if (unzOpenCurrentFile(zip_) != UNZ_OK) return false;
    std::array<uint8_t, 65536> bytes;
    int count;
    bool good = true;
    while ((count = unzReadCurrentFile(zip_, bytes.data(), bytes.size())) > 0) {
      if (!writer->WriteBytes(base::span(bytes).first(count))) { good = false; break; }
    }
    int close = unzCloseCurrentFile(zip_);
    return good && count == 0 && close == UNZ_OK;
  }
 private:
  unzFile zip_ = nullptr;
  bool first_ = true, ok_ = true;
  Entry entry_;
};
}  // namespace zip
#endif

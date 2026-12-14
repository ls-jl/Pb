// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// BuildDeviceReport, BuildServerIssueReport, DiagnosticsQueue::ClearGuestReports
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_diagnostics.h"
#include "pen_browser/pen-launch-budget.h"
#include "pen_browser/pen-device-consent.h"
#include "pen_browser/pen-run-log.h"

#include <dirent.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/klog.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <optional>
#include <utility>

#include "base/check.h"
#include "base/containers/span.h"
#include "base/hash/sha1.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_split.h"
#include "base/strings/string_util.h"
#include "base/threading/thread_restrictions.h"
#include "base/uuid.h"
#include "crypto/hash.h"
#include "third_party/zlib/google/compression_utils.h"
#include "third_party/zlib/zlib.h"

namespace pen {
namespace {
constexpr size_t kRawLimit = 512 * 1024;
constexpr size_t kFileLimit = 4 * 1024 * 1024;
constexpr size_t kQueueLimit = 12 * 1024 * 1024;
constexpr size_t kStateLimit = 64 * 1024;
constexpr int kDay = 86400;
constexpr int kLifetime = 7 * kDay;
constexpr size_t kMaxIssues = 16;
constexpr size_t kMaxHistory = 128;
constexpr char kState[] = "state.json";

void AssertIO() { base::AssertBlockingAllowed(); }

bool OneOf(std::string_view s, std::initializer_list<std::string_view> values) {
  return std::find(values.begin(), values.end(), s) != values.end();
}

std::string Json(const base::DictValue& value) {
  std::string out;
  if (!base::JSONWriter::Write(value, &out)) return {};
  return out;
}

std::optional<base::DictValue> Parse(std::string_view input) {
  auto value = base::JSONReader::Read(input, base::JSON_PARSE_RFC, 16);
  if (!value || !value->is_dict()) return std::nullopt;
  return std::move(*value).TakeDict();
}

std::string Id() { return base::Uuid::GenerateRandomV4().AsLowercaseString(); }
bool ValidId(std::string_view id) {
  const auto uuid = base::Uuid::ParseLowercase(id);
  return uuid.is_valid() && id.size() == 36 && id[14] == '4';
}
std::string Hash(std::string_view data) {
  const auto digest = base::SHA1HashString(data);
  return base::HexEncode(digest);
}
bool ValidHash(std::string_view s) {
  return s.size() == 40 && std::all_of(s.begin(), s.end(), [](char c) {
    return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'F');
  });
}
bool ValidReceiptHash(std::string_view s) {
  return s.size() == 64 && std::all_of(s.begin(), s.end(), [](char c) {
    return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'F');
  });
}

bool Digits(std::string_view s, size_t max = 4) {
  return !s.empty() && s.size() <= max &&
         std::all_of(s.begin(), s.end(), base::IsAsciiDigit<char>);
}

bool Version(std::string_view s) {
  auto parts = base::SplitStringPiece(s, ".", base::KEEP_WHITESPACE,
                                    base::SPLIT_WANT_ALL);
  return parts.size() >= 2 && parts.size() <= 4 &&
         std::all_of(parts.begin(), parts.end(), [](auto p) { return Digits(p); });
}

bool Build(std::string_view s) {
  return Version(s) || ((s.size() == 40 || s.size() == 64) &&
      std::all_of(s.begin(), s.end(), [](char c) { return base::IsHexDigit(c); }));
}

// A negative filter is only defense in depth. Output always comes from a
// finite vocabulary/typed numeric fields, never from arbitrary residual text.
bool Sensitive(std::string_view line) {
  if (line.size() > 1024) return true;
  std::string lower = base::ToLowerASCII(line);
  for (auto needle : {"console", "://", "www.", "http", "url", "token",
                      "secret", "password", "passwd", "authorization",
                      "cookie", "bearer", "session=", "input", "query",
                      "serial", "ssid", "email", "phone", "hostname"}) {
    if (lower.find(needle) != std::string::npos) return true;
  }
  if (line.find_first_of("@?&%\\") != std::string_view::npos) return true;
  int digits = 0;
  int colons = 0;
  for (char c : line) {
    if ((static_cast<unsigned char>(c) < 32 && c != '\t') ||
        static_cast<unsigned char>(c) > 126) return true;
    digits = base::IsAsciiDigit(c) ? digits + 1 : 0;
    if (digits >= 7) return true;
    if (c == ':' && ++colons >= 5) return true;
  }
  return false;
}

std::string SafeUserText(std::string_view text, size_t limit) {
  if (text.empty() || text.size() > limit || Sensitive(text)) return {};
  size_t word = 0, digits = 0;
  for (size_t i = 0; i < text.size(); ++i) {
    char c = text[i];
    if (!base::IsAsciiAlpha(c) && !base::IsAsciiDigit(c) &&
        std::string_view(" ,.!'-()\n").find(c) == std::string_view::npos) return {};
    if (base::IsAsciiDigit(c) && ++digits > 6) return {};
    word = base::IsAsciiAlpha(c) || base::IsAsciiDigit(c) ? word + 1 : 0;
    if (word > 24) return {};
    // Reject bare domains/IPs, even without a scheme; sentence punctuation is
    // allowed only at the end of a word followed by whitespace/end-of-text.
    if (c == '.' && i + 1 < text.size() && text[i + 1] != ' ' && text[i + 1] != '\n')
      return {};
  }
  std::string out;
  base::TrimWhitespaceASCII(text, base::TRIM_ALL, &out);
  return out;
}

void CopyInt(const base::DictValue& from, base::DictValue* to,
             std::string_view key, int low, int high) {
  auto n = from.FindInt(key);
  if (n && *n >= low && *n <= high) to->Set(key, *n);
}

void CopyEnum(const base::DictValue& from, base::DictValue* to,
              std::string_view key,
              std::initializer_list<std::string_view> values) {
  const auto* s = from.FindString(key);
  if (s && OneOf(*s, values)) to->Set(key, *s);
}

base::DictValue Screen(const base::DictValue& in) {
  base::DictValue out;
  CopyInt(in, &out, "width", 64, 4096);
  CopyInt(in, &out, "height", 64, 4096);
  for (auto key : {"direction", "video_direction", "tp_direction", "rotation"}) {
    auto v = in.FindInt(key);
    if (v && (*v == 0 || *v == 90 || *v == 180 || *v == 270)) out.Set(key, *v);
  }
  for (auto key : {"tp_xoffset", "tp_yoffset", "xoffset", "yoffset"})
    CopyInt(in, &out, key, -4096, 4096);
  CopyInt(in, &out, "fps_max", 1, 240);
  return out;
}

base::DictValue RuntimeGeometry(const base::DictValue& in) {
  base::DictValue out;
  for (auto key : {"width", "height", "panel_width", "panel_height", "viewport_width",
                   "viewport_height", "output_width", "output_height"})
    CopyInt(in, &out, key, 1, 16384);
  for (auto key : {"output_x", "output_y"}) CopyInt(in, &out, key, -16384, 16384);
  for (auto key : {"rotation", "touch_rotation"}) {
    auto n = in.FindInt(key);
    if (n && (*n == 0 || *n == 90 || *n == 180 || *n == 270)) out.Set(key, *n);
  }
  CopyEnum(in, &out, "browser_mode", {"native", "rotate90", "rotate180", "rotate270"});
  if (const auto* mode = in.FindString("drm_mode")) {
    bool valid = OneOf(*mode, {"native", "current", "preferred"});
    auto pieces = base::SplitStringPiece(*mode, "x@", base::KEEP_WHITESPACE, base::SPLIT_WANT_ALL);
    if (pieces.size() == 2 || pieces.size() == 3) {
      valid = true;
      for (auto piece : pieces) {
        int n;
        valid = valid && Digits(piece, 5) && base::StringToInt(piece, &n) && n > 0 && n <= 16384;
      }
    }
    if (valid) out.Set("drm_mode", *mode);
  }
  return out;
}

base::DictValue PreviousExit(const base::DictValue& in) {
  base::DictValue out;
  CopyEnum(in, &out, "reason", {"user_shutdown", "rotation_change", "host_stop",
                                 "diagnostic_timeout", "start_failed", "crash"});
  CopyInt(in, &out, "code", 0, 255);
  CopyEnum(in, &out, "browserMode", {"native", "rotate90", "rotate180", "rotate270"});
  CopyEnum(in, &out, "shutdown", {"orderly", "exited_with_error", "forced", "incomplete"});
  if (auto ready = in.FindBool("everReady")) out.Set("everReady", *ready);
  return out;
}

bool TouchNode(std::string_view path) {
  return path.starts_with("/dev/input/event") && Digits(path.substr(16), 2);
}

std::string Board(std::string_view input) {
  if (Sensitive(input)) return {};
  // Do not preserve firmware-specific suffixes, model descriptions, or IDs.
  auto lower = base::ToLowerASCII(input);
  for (auto chip : {"rk3562", "rk3566", "rk3568", "rv1106", "rk3399"}) {
    if (lower.find(chip) != std::string::npos) return chip;
  }
  return {};
}

base::ListValue EventList(const base::ListValue& in) {
  base::ListValue out;
  for (const auto& v : in) {
    if (out.size() >= 128) break;
    if (v.is_string() && OneOf(v.GetString(), {
        "pen_shutdown_complete", "pen_shutdown_incomplete", "pen_mpp_init_failed",
        "pen_egl_failed", "pen_plane_disable_failed", "pen_gpu_context_failed",
        "pen_keyboard_save_failed", "pen_gesture_publish_failed", "pen_kms_failure",
        "pen_gpu_startup_failed",
        "gpu_timeout", "gpu_reset", "drm_error", "rga_error", "mpp_error",
        "camera_error", "audio_error", "oom", "egl_error", "alsa_error"})) {
      out.Append(v.GetString());
    }
  }
  return out;
}

base::DictValue Snapshot(const base::DictValue& in) {
  base::DictValue out;
  if (const auto* dict = in.FindDict("screen")) out.Set("screen", Screen(*dict));
  if (const auto* dict = in.FindDict("runtime_geometry")) out.Set("runtime_geometry", RuntimeGeometry(*dict));
  if (const auto* dict = in.FindDict("previous_exit")) out.Set("previous_exit", PreviousExit(*dict));
  if (const auto* tp = in.FindString("touch_node"); tp && TouchNode(*tp))
    out.Set("touch_node", *tp);
  for (auto key : {"app_build", "engine_build"}) {
    if (const auto* s = in.FindString(key); s && Build(*s)) out.Set(key, *s);
  }
  CopyEnum(in, &out, "machine", {"aarch64", "armv7l", "x86_64"});
  if (const auto* s = in.FindString("kernel_release")) {
    // Preserve numeric kernel version only, not a vendor/user build suffix.
    auto numeric = s->substr(0, s->find('-'));
    if (Version(numeric)) out.Set("kernel_release", numeric);
  }
  for (auto key : {"board_model", "board_compatible"}) {
    if (const auto* s = in.FindString(key)) {
      auto board = Board(*s);
      if (!board.empty()) out.Set(key, board);
    }
  }
  CopyEnum(in, &out, "gpu_renderer",
           {"mali", "panfrost", "llvmpipe", "softpipe", "swiftshader"});
  CopyEnum(in, &out, "gpu_vendor", {"arm", "mesa", "google"});
  if (const auto* text = in.FindString("description")) {
    auto safe = SafeUserText(*text, 1000);
    if (!safe.empty()) out.Set("description", safe);
  }
  if (const auto* model = in.FindDict("user_model")) {
    if (const auto* label = model->FindString("label")) {
      auto safe = SafeUserText(*label, 80);
      if (!safe.empty()) {
        base::DictValue copy;
        copy.Set("source", "user");
        copy.Set("verified", false);
        copy.Set("identity", "unknown");
        copy.Set("label", safe);
        out.Set("user_model", std::move(copy));
      }
    }
  }
  if (const auto* mem = in.FindDict("memory_kib")) {
    base::DictValue copy;
    for (auto key : {"MemTotal", "MemAvailable", "MemFree", "SwapTotal", "SwapFree"})
      CopyInt(*mem, &copy, key, 0, 1024 * 1024 * 1024);
    out.Set("memory_kib", std::move(copy));
  }
  for (auto key : {"app_events", "weston_events", "kernel_events"}) {
    if (const auto* list = in.FindList(key)) out.Set(key, EventList(*list));
  }
  if (const auto* cameras = in.FindList("cameras")) {
    base::ListValue copy;
    for (const auto& v : *cameras) {
      if (copy.size() >= 8) break;
      if (!v.is_dict()) continue;
      const auto& camera = v.GetDict();
      base::DictValue item;
      CopyInt(camera, &item, "node", 0, 63);
      if (!item.FindInt("node")) continue;
      // Numeric capability/FOURCC only: never bus_info/card/driver strings.
      for (auto key : {"capabilities", "device_caps", "pixel_format"}) {
        auto number = camera.FindDouble(key);
        if (number && std::isfinite(*number) && *number >= 0 &&
            *number <= UINT32_MAX && std::floor(*number) == *number)
          item.Set(key, *number);
      }
      CopyInt(camera, &item, "width", 1, 16384);
      CopyInt(camera, &item, "height", 1, 16384);
      if (const auto* formats = camera.FindList("formats")) {
        base::ListValue numbers;
        for (const auto& f : *formats) {
          if (numbers.size() == 16) break;
          if (f.is_double() || f.is_int()) {
            double n = f.GetDouble();
            if (std::isfinite(n) && n >= 0 && n <= UINT32_MAX && std::floor(n) == n)
              numbers.Append(n);
          }
        }
        item.Set("formats", std::move(numbers));
      }
      copy.Append(std::move(item));
    }
    out.Set("cameras", std::move(copy));
  }
  if (const auto* audio = in.FindList("audio_nodes")) {
    base::ListValue copy;
    for (const auto& v : *audio) {
      if (copy.size() >= 32) break;
      if (!v.is_dict()) continue;
      base::DictValue item;
      CopyInt(v.GetDict(), &item, "card", 0, 7);
      CopyInt(v.GetDict(), &item, "device", 0, 7);
      CopyEnum(v.GetDict(), &item, "direction", {"capture", "playback"});
      if (item.size() == 3) copy.Append(std::move(item));
    }
    out.Set("audio_nodes", std::move(copy));
  }
  return out;
}

// Metadata reads are bounded regular/proc/sysfs files only, not FIFOs/devices.
std::string ReadMetadata(const base::FilePath& path, size_t limit) {
  base::ScopedFD fd(open(path.value().c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW));
  struct stat st{};
  if (!fd.is_valid() || fstat(fd.get(), &st) || !S_ISREG(st.st_mode)) return {};
  std::string out(limit + 1, '\0');
  size_t used = 0;
  while (used < out.size()) {
    const auto remaining = base::span(out).subspan(used);
    ssize_t n = read(fd.get(), remaining.data(), remaining.size());
    if (n < 0 && errno == EINTR) continue;
    if (n < 0) return {};
    if (!n) break;
    used += static_cast<size_t>(n);
  }
  if (used > limit) return {};
  out.resize(used);
  return out;
}

base::ScopedFD PrivateDirectory(const base::FilePath& path, bool create = true);
std::string ReadLogTail(const base::FilePath& path) {
  constexpr size_t kLimit = 64 * 1024;
  auto parent = PrivateDirectory(path.DirName(), false);
  if (!parent.is_valid()) return {};
  base::ScopedFD fd(openat(parent.get(), path.BaseName().value().c_str(),
      O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC));
  struct stat st{};
  if (!fd.is_valid() || fstat(fd.get(), &st) || !S_ISREG(st.st_mode) || st.st_size < 0)
    return {};
  if (st.st_uid != geteuid() || st.st_nlink != 1 || (st.st_mode & 0777) != 0600) return {};
  off_t offset = st.st_size > static_cast<off_t>(kLimit) ? st.st_size - static_cast<off_t>(kLimit) : 0;
  if (lseek(fd.get(), offset, SEEK_SET) < 0) return {};
  std::string data(kLimit, '\0');
  ssize_t n;
  do { n = read(fd.get(), data.data(), data.size()); } while (n < 0 && errno == EINTR);
  if (n < 0) return {};
  data.resize(static_cast<size_t>(n));
  if (offset) {
    auto first = data.find('\n');
    if (first == std::string::npos) return {};
    data.erase(0, first + 1);
  }
  // Ignore a partial final record (including concurrent writes).
  auto last = data.rfind('\n');
  return last == std::string::npos ? std::string() : data.substr(0, last + 1);
}

base::ListValue Cameras(const base::FilePath& root) {
  base::ListValue out;
  for (int node = 0; node < 64 && out.size() < 8; ++node) {
    auto path = root.Append("dev/video" + base::NumberToString(node));
    base::ScopedFD fd(open(path.value().c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW));
    struct stat st{};
    if (!fd.is_valid() || fstat(fd.get(), &st) || !S_ISCHR(st.st_mode)) continue;
    v4l2_capability cap{};
    if (ioctl(fd.get(), VIDIOC_QUERYCAP, &cap)) continue;
    uint32_t caps = cap.capabilities & V4L2_CAP_DEVICE_CAPS ? cap.device_caps : cap.capabilities;
    if (!(caps & (V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_VIDEO_CAPTURE_MPLANE))) continue;
    uint32_t type = caps & V4L2_CAP_VIDEO_CAPTURE_MPLANE
                        ? V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE : V4L2_BUF_TYPE_VIDEO_CAPTURE;
    base::DictValue camera;
    camera.Set("node", node);
    camera.Set("capabilities", static_cast<double>(cap.capabilities));
    camera.Set("device_caps", static_cast<double>(cap.device_caps));
    v4l2_format format{};
    format.type = type;
    if (!ioctl(fd.get(), VIDIOC_G_FMT, &format)) {
      bool multi = type == V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
      camera.Set("width", static_cast<int>(multi ? format.fmt.pix_mp.width : format.fmt.pix.width));
      camera.Set("height", static_cast<int>(multi ? format.fmt.pix_mp.height : format.fmt.pix.height));
      camera.Set("pixel_format", static_cast<double>(multi ? format.fmt.pix_mp.pixelformat : format.fmt.pix.pixelformat));
    }
    base::ListValue formats;
    for (uint32_t i = 0; i < 16; ++i) {
      v4l2_fmtdesc desc{};
      desc.index = i;
      desc.type = type;
      if (ioctl(fd.get(), VIDIOC_ENUM_FMT, &desc)) break;
      formats.Append(static_cast<double>(desc.pixelformat));
    }
    camera.Set("formats", std::move(formats));
    out.Append(std::move(camera));
  }
  return out;
}

base::DictValue Issue(const ServerIssue& issue) {
  base::DictValue out;
  if (!OneOf(issue.reason, {
      "manifest_invalid", "manifest_unavailable", "no_amr", "multiple_amr",
      "version_invalid", "http_error", "download_failed", "release_note_missing",
      "release_note_empty", "release_note_failed", "invalid_amr"}) ||
      issue.amr_count < 0 || issue.amr_count > 10000 ||
      (issue.http_status != 0 && (issue.http_status < 100 || issue.http_status > 599)))
    return out;
  // A malformed manifest version may itself contain a URL or credential.
  out.Set("version", Version(issue.version) ? issue.version : "unknown");
  out.Set("reason", issue.reason);
  out.Set("amr_count", issue.amr_count);
  out.Set("http_status", issue.http_status);
  return out;
}

base::DictValue Envelope(const char* kind, base::Time now) {
  base::DictValue out;
  out.Set("event_id", Id());
  out.Set("time", std::floor(now.InSecondsFSinceUnixEpoch()));
  out.Set("kind", kind);
  return out;
}

// Root traversal and every private leaf use descriptor-relative no-follow IO.
base::ScopedFD PrivateDirectory(const base::FilePath& path, bool create) {
  if (!path.IsAbsolute() || path.ReferencesParent()) return {};
  std::vector<base::FilePath::StringType> parts = path.GetComponents();
  if (parts.size() < 2) return {};
  base::ScopedFD dir(open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC));
  for (size_t i = 1; i < parts.size(); ++i) {
    if (create && i + 1 == parts.size() && mkdirat(dir.get(), parts[i].c_str(), 0700) && errno != EEXIST)
      return {};
    base::ScopedFD next(openat(dir.get(), parts[i].c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC));
    if (!next.is_valid()) return {};
    dir = std::move(next);
  }
  struct stat st{};
  if (fstat(dir.get(), &st) || st.st_uid != geteuid() || (st.st_mode & 07777) != 0700)
    return {};
  return dir;
}

bool PrivateStat(int fd, size_t limit, struct stat* st) {
  return fstat(fd, st) == 0 && S_ISREG(st->st_mode) && st->st_uid == geteuid() &&
         st->st_nlink == 1 && (st->st_mode & 07777) == 0600 &&
         st->st_size >= 0 && static_cast<uint64_t>(st->st_size) <= limit;
}

bool PrivateDirectoryStat(int fd) {
  struct stat st{};
  return fstat(fd, &st) == 0 && S_ISDIR(st.st_mode) && st.st_uid == geteuid() &&
         (st.st_mode & 07777) == 0700;
}

bool ReadPrivate(int dir, const std::string& name, size_t limit, std::string* out) {
  out->clear();
  base::ScopedFD fd(openat(dir, name.c_str(), O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC));
  struct stat st{};
  if (!fd.is_valid() || !PrivateStat(fd.get(), limit, &st)) return false;
  out->resize(static_cast<size_t>(st.st_size));
  size_t used = 0;
  while (used < out->size()) {
    const auto remaining = base::span(*out).subspan(used);
    ssize_t n = read(fd.get(), remaining.data(), remaining.size());
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) { out->clear(); return false; }
    used += static_cast<size_t>(n);
  }
  char extra;
  if (read(fd.get(), &extra, 1) != 0) { out->clear(); return false; }
  return true;
}

struct PreviousRun {
  std::string receipt, app, weston;
  double time = 0;
};
PreviousRun ReadPreviousRun(const base::FilePath& path, const char* name = "browser.previous-run.json") {
  PreviousRun result;
  auto directory = PrivateDirectory(path, false);
  std::string raw;
  if (!directory.is_valid() || !ReadPrivate(directory.get(), name, 272 * 1024, &raw)) return result;
  auto bundle = Parse(raw);
  if (!bundle || bundle->size() != 5 || bundle->FindInt("schema") != 1) return result;
  const auto* receipt = bundle->FindString("receipt");
  const auto* app = bundle->FindString("app");
  const auto* weston = bundle->FindString("weston");
  const auto time = bundle->FindDouble("receipt_time");
  auto decode = [](const std::string& value, std::string* out) {
    return value.empty() || base::HexStringToString(value, out);
  };
  if (!receipt || receipt->size() > 8192 || !app || app->size() > 128 * 1024 ||
      !weston || weston->size() > 128 * 1024 || !time || *time < 0 || !std::isfinite(*time) ||
      !decode(*receipt, &result.receipt) || !decode(*app, &result.app) || !decode(*weston, &result.weston)) return {};
  result.time = *time;
  return result;
}

bool AtomicWrite(int dir, const std::string& name, std::string_view data) {
  if (!PrivateDirectoryStat(dir)) return false;
  std::string temp = ".tmp-" + Id();
  base::ScopedFD fd(openat(dir, temp.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600));
  if (!fd.is_valid()) return false;
  bool ok = fchmod(fd.get(), 0600) == 0;
  size_t used = 0;
  while (ok && used < data.size()) {
    const auto remaining = base::span(data).subspan(used);
    ssize_t n = write(fd.get(), remaining.data(), remaining.size());
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) { ok = false; break; }
    used += static_cast<size_t>(n);
  }
  if (ok) ok = fsync(fd.get()) == 0;
  if (ok) ok = renameat(dir, temp.c_str(), dir, name.c_str()) == 0;
  if (!ok) unlinkat(dir, temp.c_str(), 0);
  return ok && fsync(dir) == 0;
}

class Lock {
 public:
  explicit Lock(int fd) : fd_(fd) {
    struct stat st{};
    held_ = fd >= 0 && PrivateStat(fd, 0, &st) && flock(fd, LOCK_EX | LOCK_NB) == 0;
  }
  ~Lock() { if (held_) flock(fd_, LOCK_UN); }
  explicit operator bool() const { return held_; }
 private:
  int fd_;
  bool held_ = false;
};

std::string Filename(std::string_view id) { return std::string(id) + ".json.gz"; }

bool ReadConsent(int dir, DiagnosticsConsent* consent) {
  *consent = {};
  if (!PrivateDirectoryStat(dir)) return false;
  device_consent::State state;
  if (!device_consent::Load(dir, state)) return false;
  consent->enabled = state.enabled();
  consent->epoch = state.epoch;
  return true;
}

bool WriteConsent(int dir, bool enabled) {
  device_consent::State state;
  return device_consent::Set(dir, enabled, state);
}

double Seconds(base::Time now) { return std::floor(now.InSecondsFSinceUnixEpoch()); }
bool ValidTime(double t) { return std::isfinite(t) && t >= 1 && t <= 253402300799.0 && std::floor(t) == t; }
bool Recent(double t, double now, int age) { return ValidTime(t) && t <= now && now - t < age; }

bool Inflate(std::string_view gzip, std::string* raw) {
  if (gzip.empty() || gzip.size() > kFileLimit) return false;
  z_stream stream{};
  if (inflateInit2(&stream, 15 + 16) != Z_OK) return false;
  raw->assign(kRawLimit + 1, '\0');
  stream.next_in = reinterpret_cast<Bytef*>(const_cast<char*>(gzip.data()));
  stream.avail_in = static_cast<uInt>(gzip.size());
  stream.next_out = reinterpret_cast<Bytef*>(raw->data());
  stream.avail_out = static_cast<uInt>(raw->size());
  int result = inflate(&stream, Z_FINISH);
  bool ok = result == Z_STREAM_END && stream.avail_in == 0 && stream.total_out <= kRawLimit;
  size_t size = stream.total_out;
  inflateEnd(&stream);
  if (!ok) { raw->clear(); return false; }
  raw->resize(size);
  return true;
}

bool ValidReport(const base::DictValue& report) {
  const auto* id = report.FindString("event_id");
  auto time = report.FindDouble("time");
  const auto* kind = report.FindString("kind");
  if (!id || !ValidId(*id) || !time || !ValidTime(*time) || !kind) return false;
  base::DictValue canonical;
  if (*kind == "server_issue") {
    const auto* issues = report.FindList("issues");
    if (!issues || issues->empty() || issues->size() > kMaxIssues) return false;
    std::vector<ServerIssue> typed;
    for (const auto& v : *issues) {
      if (!v.is_dict()) return false;
      const auto& d = v.GetDict();
      const auto* version = d.FindString("version");
      const auto* reason = d.FindString("reason");
      auto count = d.FindInt("amr_count"), status = d.FindInt("http_status");
      if (!version || !reason || !count || !status) return false;
      typed.push_back({*version, *reason, *count, *status});
    }
    canonical = BuildServerIssueReport(typed, base::Time::FromSecondsSinceUnixEpoch(*time));
  } else if (*kind == "device") {
    const auto* snapshot = report.FindDict("device");
    const auto* trigger = report.FindString("trigger");
    auto guest = report.FindBool("guest_ephemeral");
    if (!snapshot || !trigger || !guest || !OneOf(*trigger, {"manual", "automatic"}) ||
        (*guest && *trigger == "automatic")) return false;
    canonical = BuildDeviceReport(*snapshot,
        {*trigger == "manual" ? DeviceReportTrigger::kManual : DeviceReportTrigger::kAutomatic, *guest},
        base::Time::FromSecondsSinceUnixEpoch(*time));
  } else {
    return false;
  }
  canonical.Set("event_id", *id);
  return canonical == report;
}

bool ValidRecord(const base::DictValue& r) {
  const auto* id = r.FindString("event_id");
  const auto* kind = r.FindString("kind");
  const auto* epoch = r.FindString("epoch");
  auto created = r.FindDouble("created"), retry = r.FindDouble("retry_after");
  auto attempts = r.FindInt("attempts"), status = r.FindInt("last_http_status");
  auto guest = r.FindBool("guest_ephemeral");
  auto automatic_retry = r.FindBool("automatic_retry");
  return r.size() == 9 && id && ValidId(*id) && kind &&
      OneOf(*kind, {"device", "server_issue"}) && epoch &&
      (*kind == "device" ? (private_state::IsId(*epoch) || ValidId(*epoch)) : epoch->empty()) &&
      created && ValidTime(*created) && retry && ValidTime(*retry) && *retry >= *created &&
      attempts && *attempts >= 0 && *attempts <= 1000 && status &&
      (*status == 0 || (*status >= 100 && *status <= 599)) && guest &&
      (*kind == "device" || !*guest) && automatic_retry &&
      (!OneOf(base::NumberToString(*status), {"401", "404", "413"}) || !*automatic_retry);
}

bool ReadReport(int dir, const base::DictValue& record, std::string* gzip,
                bool* manual = nullptr) {
  if (!ValidRecord(record)) return false;
  const auto& id = *record.FindString("event_id");
  std::string raw;
  if (!ReadPrivate(dir, Filename(id), kFileLimit, gzip) || !Inflate(*gzip, &raw)) return false;
  auto report = Parse(raw);
  if (!report || !ValidReport(*report) || Json(*report) != raw ||
      *report->FindString("event_id") != id ||
      report->FindDouble("time") != record.FindDouble("created") ||
      *report->FindString("kind") != *record.FindString("kind")) return false;
  if (manual) *manual = report->FindString("trigger") && *report->FindString("trigger") == "manual";
  return *record.FindString("kind") == "server_issue" ||
      report->FindBool("guest_ephemeral") == record.FindBool("guest_ephemeral");
}

base::DictValue EmptyState() {
  base::DictValue state;
  state.Set("schema", 1);
  state.Set("records", base::ListValue());
  state.Set("device_history", base::ListValue());
  state.Set("server_history", base::ListValue());
  state.Set("previous_receipts", base::ListValue());
  return state;
}

bool Exists(int dir, const char* name) {
  struct stat st{};
  return fstatat(dir, name, &st, AT_SYMLINK_NOFOLLOW) == 0 || errno != ENOENT;
}

bool Remove(int dir, std::string_view id) {
  return unlinkat(dir, Filename(id).c_str(), 0) == 0 || errno == ENOENT;
}

bool Seen(const base::ListValue& history, const std::string& fingerprint,
          double now, int age) {
  for (const auto& item : history) {
    const auto& d = item.GetDict();
    if (*d.FindString("fingerprint") == fingerprint &&
        Recent(*d.FindDouble("time"), now, age)) return true;
  }
  return false;
}

void Remember(base::ListValue* history, const std::string& fingerprint, double now) {
  base::DictValue item;
  item.Set("fingerprint", fingerprint);
  item.Set("time", now);
  history->Append(std::move(item));
}

std::string DeviceFingerprint(const base::DictValue& snapshot) {
  base::DictValue stable;
  // Volatile memory, camera dimensions and runtime counters must not let the
  // same failure evade the hourly throttle.
  for (auto key : {"app_build", "engine_build", "app_events",
                   "weston_events", "kernel_events"}) {
    if (const auto* v = snapshot.Find(key)) stable.Set(key, v->Clone());
  }
  return Hash(Json(stable));
}

}  // namespace

base::ListValue SanitizeDiagnosticsLog(std::string_view input,
                                       DiagnosticsLogSource source) {
  AssertIO();
  base::ListValue out;
  if (input.size() > 64 * 1024) input = input.substr(input.size() - 64 * 1024);
  for (auto line : base::SplitStringPiece(input, "\n", base::TRIM_WHITESPACE, base::SPLIT_WANT_NONEMPTY)) {
    if (out.size() >= 128) break;
    auto stamp=line.find(' ');
    auto timestamp=line.substr(0,stamp);
    if(stamp!=std::string_view::npos && stamp>0 && stamp<=20 &&
        std::all_of(timestamp.begin(),timestamp.end(),[](char c){return c>='0' && c<='9';}))line.remove_prefix(stamp+1);
    if (line.size() > 1024 || base::ToLowerASCII(line).find("console") != std::string::npos) continue;
    if (source == DiagnosticsLogSource::kKernel && line.starts_with("<")) {
      auto end = line.find('>');
      if (end == std::string_view::npos || !Digits(line.substr(1, end - 1), 2)) continue;
      line.remove_prefix(end + 1);
    }
    // Strip logging prefixes, but leave the kernel's [drm:...] fault marker.
    if (line.starts_with("[") && !line.starts_with("[drm:")) {
      auto end = line.find("] ");
      if (end == std::string_view::npos || end > 160) continue;
      auto prefix = line.substr(1, end - 1);
      if (Sensitive(prefix) || !std::all_of(prefix.begin(), prefix.end(), [](char c) {
            return base::IsAsciiDigit(c) || c == ':' || c == '.' || c == '/' ||
                   c == ' ' || c == '-' || c == '(' || c == ')' || c == '_' ||
                   base::IsAsciiAlpha(c);
          })) continue;
      line.remove_prefix(end + 2);
    }
    if (Sensitive(line)) continue;
    const char* event = nullptr;
    if (source != DiagnosticsLogSource::kKernel) {
      for (const auto& pair : std::initializer_list<std::pair<std::string_view, const char*>>{
          {"Pen shutdown: browser database barrier and storage callbacks completed", "pen_shutdown_complete"},
          {"Pen shutdown: storage save/flush incomplete; bounded failure", "pen_shutdown_incomplete"},
          {"Pen MPP native decoder initialization failed", "pen_mpp_init_failed"},
          {"Pen EGL output creation failed", "pen_egl_failed"},
          {"Pen GPU visibility context preparation failed", "pen_gpu_context_failed"},
          {"Pen plane disable failed; retaining live buffers until process exit", "pen_plane_disable_failed"},
          {"Pen Chinese keyboard preference persistence failed", "pen_keyboard_save_failed"},
          {"Pen gesture policy publication failed", "pen_gesture_publish_failed"},
          {"EGL_NOT_INITIALIZED", "egl_error"},
          {"ALSA lib: underrun occurred", "alsa_error"}}) {
        if (line == pair.first) { event = pair.second; break; }
      }
      if(line=="Pen audio output: prepare_failed" || line=="Pen audio output: drop_failed" ||
          line=="Pen audio output: write_failed")event="alsa_error";
      if (!event && line.starts_with("Pen KMS failure: ")) {
        auto fields = base::SplitStringPiece(line.substr(17), " ", base::KEEP_WHITESPACE, base::SPLIT_WANT_ALL);
        constexpr std::array<std::string_view, 9> keys = {"op", "stage", "errno", "plane", "expected_fb",
            "expected_crtc", "observed", "observed_fb", "observed_crtc"};
        bool valid = fields.size() == keys.size();
        for (size_t i = 0; valid && i < fields.size(); ++i) {
          auto equal = fields[i].find('=');
          if (equal == std::string_view::npos || fields[i].substr(0, equal) != keys[i]) { valid = false; break; }
          auto value = fields[i].substr(equal + 1);
          if (i == 0) valid = OneOf(value, {"present", "disable"});
          else if (i == 1) valid = OneOf(value, {"plane-read", "plane-properties", "plane-ownership",
              "crtc-read", "crtc-mode", "framebuffer", "request-allocate", "request-properties",
              "atomic-test", "atomic-present", "atomic-disable", "unknown"});
          else valid = Digits(value, 6);
        }
        if (valid) event = "pen_kms_failure";
      }
      constexpr std::string_view startup = "Pen native supervisor: GPU startup failed code=";
      constexpr std::string_view retry = "; retrying CPU once";
      if (!event && line.starts_with(startup) && line.ends_with(retry) &&
          Digits(line.substr(startup.size(), line.size() - startup.size() - retry.size()), 3))
        event = "pen_gpu_startup_failed";
    } else {
      // Kernel free text (task names, addresses, filenames) is never retained.
      // Relevant known fault signatures map to a finite diagnostic vocabulary.
      auto lower = base::ToLowerASCII(line);
      bool failure = lower.find("error") != std::string::npos ||
                     lower.find("failed") != std::string::npos ||
                     lower.find("timeout") != std::string::npos;
      if ((lower.starts_with("mali ") || lower.starts_with("gpu ")) && failure)
        event = "gpu_timeout";
      else if (lower.starts_with("mali ") && lower.find("reset") != std::string::npos)
        event = "gpu_reset";
      else if ((lower.starts_with("[drm:") || lower.starts_with("drm ")) && failure)
        event = "drm_error";
      else if (lower.starts_with("rga ") && failure) event = "rga_error";
      else if (lower.starts_with("mpp ") && failure) event = "mpp_error";
      else if ((lower.starts_with("rkcif ") || lower.starts_with("rkisp ") ||
                lower.starts_with("uvcvideo ")) && failure) event = "camera_error";
      else if ((lower.starts_with("alsa ") || lower.starts_with("snd ")) && failure)
        event = "audio_error";
      else if (lower.starts_with("out of memory:") || lower.starts_with("oom-kill:"))
        event = "oom";
    }
    if (event) out.Append(event);
  }
  return out;
}

base::DictValue CollectDeviceDiagnostics(const DiagnosticsInputs& inputs) {
  AssertIO();
  base::DictValue snapshot;
  if (auto cfg = Parse(ReadMetadata(inputs.cfg_path, 64 * 1024))) {
    if (const auto* screen = cfg->FindDict("screen")) snapshot.Set("screen", Screen(*screen));
    if (const auto* device = cfg->FindDict("device")) {
      if (const auto* tp = device->FindString("tp"); tp && TouchNode(*tp))
        snapshot.Set("touch_node", *tp);
    }
  }
  base::DictValue geometry;
  geometry.Set("width", inputs.geometry.width);
  geometry.Set("height", inputs.geometry.height);
  geometry.Set("rotation", inputs.geometry.rotation);
  geometry.Set("panel_width", inputs.geometry.panel_width);
  geometry.Set("panel_height", inputs.geometry.panel_height);
  geometry.Set("viewport_width", inputs.geometry.viewport_width);
  geometry.Set("viewport_height", inputs.geometry.viewport_height);
  geometry.Set("output_x", inputs.geometry.output_x);
  geometry.Set("output_y", inputs.geometry.output_y);
  geometry.Set("output_width", inputs.geometry.output_width);
  geometry.Set("output_height", inputs.geometry.output_height);
  geometry.Set("touch_rotation", inputs.geometry.touch_rotation);
  geometry.Set("drm_mode", inputs.geometry.drm_mode);
  geometry.Set("browser_mode", inputs.geometry.browser_mode);
  snapshot.Set("runtime_geometry", RuntimeGeometry(geometry));
  snapshot.Set("app_build", inputs.app_build);
  snapshot.Set("engine_build", inputs.engine_build);
  snapshot.Set("description", inputs.description);
  base::DictValue model;
  model.Set("label", inputs.user_model_label);
  snapshot.Set("user_model", std::move(model));
  struct utsname info{};
  if (uname(&info) == 0) {
    snapshot.Set("machine", info.machine);
    snapshot.Set("kernel_release", info.release);
  }
  for (auto key : {"model", "compatible"}) {
    auto data = ReadMetadata(inputs.system_root.Append("proc/device-tree").Append(key), 1024);
    std::replace(data.begin(), data.end(), '\0', ' ');
    snapshot.Set(std::string("board_") + key, Board(data));
  }
  auto renderer = base::ToLowerASCII(inputs.gpu_renderer);
  if (!Sensitive(renderer)) {
    for (auto name : {"mali", "panfrost", "llvmpipe", "softpipe", "swiftshader"}) {
      if (renderer.find(name) != std::string::npos) { snapshot.Set("gpu_renderer", name); break; }
    }
  }
  auto vendor = base::ToLowerASCII(inputs.gpu_vendor);
  if (!Sensitive(vendor)) {
    for (auto name : {"arm", "mesa", "google"}) {
      if (vendor.find(name) != std::string::npos) { snapshot.Set("gpu_vendor", name); break; }
    }
  }
  base::DictValue memory;
  const auto meminfo = ReadMetadata(inputs.system_root.Append("proc/meminfo"), 16384);
  for (auto line : base::SplitStringPiece(meminfo,
                                         "\n", base::TRIM_WHITESPACE, base::SPLIT_WANT_NONEMPTY)) {
    auto fields = base::SplitStringPiece(line, ": \t", base::TRIM_WHITESPACE, base::SPLIT_WANT_NONEMPTY);
    int n;
    if (fields.size() == 3 && fields[2] == "kB" && base::StringToInt(fields[1], &n) && n >= 0)
      memory.Set(fields[0], n);
  }
  snapshot.Set("memory_kib", std::move(memory));
  snapshot.Set("cameras", Cameras(inputs.system_root));
  base::ListValue audio;
  for (int card = 0; card < 8 && audio.size() < 32; ++card) {
    for (int device = 0; device < 8 && audio.size() < 32; ++device) {
      for (bool capture : {true, false}) {
        auto name = "dev/snd/pcmC" + base::NumberToString(card) + "D" +
                    base::NumberToString(device) + (capture ? "c" : "p");
        struct stat st{};
        if (lstat(inputs.system_root.Append(name).value().c_str(), &st) || !S_ISCHR(st.st_mode)) continue;
        base::DictValue item;
        item.Set("card", card);
        item.Set("device", device);
        item.Set("direction", capture ? "capture" : "playback");
        audio.Append(std::move(item));
        if (audio.size() == 32) break;
      }
    }
  }
  snapshot.Set("audio_nodes", std::move(audio));
  if (!inputs.log_directory.empty()) {
    base::ListValue app;
    auto append = [&](const std::string& text) {
      auto events = SanitizeDiagnosticsLog(text, DiagnosticsLogSource::kApp);
      for (auto& event : events) { if (app.size() < 128) app.Append(std::move(event)); }
    };
    run_log::Journal(inputs.log_directory.value()).WithEvidence(64*1024,
        [&](const std::string& current, bool legacy) {
      const auto previous = ReadPreviousRun(inputs.log_directory);
      if (legacy) append(previous.app);
      if (!inputs.previous_run_only) {
        append(legacy && current.empty() ? ReadLogTail(inputs.log_directory.Append("chromium.log")) : current);
        if (legacy) append(ReadPreviousRun(inputs.log_directory, "browser.unreceipted-run.json").app);
      }
      std::string weston;
      if (legacy) weston = inputs.previous_run_only ? previous.weston :
          ReadLogTail(inputs.log_directory.Append("weston.log"));
      snapshot.Set("weston_events", SanitizeDiagnosticsLog(weston, DiagnosticsLogSource::kWeston));
      if (auto exit = Parse(previous.receipt)) snapshot.Set("previous_exit", PreviousExit(*exit));
    });
    snapshot.Set("app_events", std::move(app));
  }
  if (inputs.read_kernel_log && inputs.system_root == base::FilePath("/")) {
    std::string kernel(64 * 1024, '\0');
    int n = klogctl(3 /* SYSLOG_ACTION_READ_ALL, does not clear */, kernel.data(), static_cast<int>(kernel.size()));
    if (n > 0) {
      kernel.resize(static_cast<size_t>(n));
      snapshot.Set("kernel_events", SanitizeDiagnosticsLog(kernel, DiagnosticsLogSource::kKernel));
    }
  }
  return Snapshot(snapshot);
}

bool ReadPreviousFailure(const base::FilePath& log_directory, std::string* receipt_key) {
  AssertIO();
  receipt_key->clear();
  const auto previous = ReadPreviousRun(log_directory);
  auto receipt = Parse(previous.receipt);
  if (!receipt) return false;
  const auto* reason = receipt->FindString("reason");
  const auto code = receipt->FindInt("code");
  const auto* session = receipt->FindString("session");
  if (!reason || !OneOf(*reason, {"crash", "start_failed"}) || !code || *code < 0 || *code > 255 ||
      (*code == 0 && (*reason != "start_failed" || receipt->FindBool("everReady") != false)) ||
      (*code >= 71 && *code <= 75) || *code == 124 || *code == 143 || !session ||
      session->size() != 32 || session->find_first_not_of("0123456789abcdef") != std::string::npos) return false;
  if (!Recent(previous.time, Seconds(base::Time::Now()), kLifetime)) return false;
  *receipt_key = base::HexEncode(crypto::hash::Sha256(previous.receipt));
  return true;
}

base::DictValue BuildDeviceReport(const base::DictValue& snapshot,
                                  DeviceReportOptions options, base::Time now) {
  AssertIO();
  if (options.guest && options.trigger == DeviceReportTrigger::kAutomatic) return {};
  auto report = Envelope("device", now);
  report.Set("trigger", options.trigger == DeviceReportTrigger::kAutomatic ? "automatic" : "manual");
  report.Set("guest_ephemeral", options.guest);
  report.Set("device", Snapshot(snapshot));
  return report;
}

base::DictValue BuildServerIssueReport(const std::vector<ServerIssue>& issues, base::Time now) {
  AssertIO();
  if (issues.empty() || issues.size() > kMaxIssues) return {};
  base::ListValue list;
  for (const auto& issue : issues) {
    auto value = Issue(issue);
    if (value.empty()) return {};
    if (std::find(list.begin(), list.end(), base::Value(value.Clone())) == list.end())
      list.Append(std::move(value));
  }
  auto report = Envelope("server_issue", now);
  report.Set("issues", std::move(list));
  return report;
}

DiagnosticsQueue::DiagnosticsQueue() { AssertIO(); }
DiagnosticsQueue::~DiagnosticsQueue() { DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_); AssertIO(); }

bool DiagnosticsQueue::Open(const base::FilePath& path) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  if (directory_.is_valid()) return false;
  directory_ = PrivateDirectory(path);
  if (!directory_.is_valid()) return false;
  lock_.reset(openat(directory_.get(), "lock", O_RDWR | O_CREAT | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, 0600));
  struct stat st{};
  if (!lock_.is_valid() || !PrivateStat(lock_.get(), 0, &st)) return false;
  Lock guard(lock_.get());
  if (!guard) return false;
  if (!Exists(directory_.get(), kState) && !Save(EmptyState())) return false;
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!Load(base::Time::Now(), &state, &consent) || !RemoveRecords(&state, "device", true)) return false;
  return Save(state);
}

bool DiagnosticsQueue::GetConsent(DiagnosticsConsent* consent) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  *consent = {};
  Lock guard(lock_.get());
  return guard && ReadConsent(directory_.get(), consent);
}

bool DiagnosticsQueue::SetDeviceConsent(bool enabled, base::Time now) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  Lock guard(lock_.get());
  if (!guard || !ValidTime(Seconds(now))) return false;
  // Publish the new epoch first: even a crash/cleanup failure invalidates old
  // entries. Re-enabling never resurrects reports from a former consent epoch.
  if (!WriteConsent(directory_.get(), enabled)) return false;
  if (!pen_launch::clearGroups(directory_.get())) {
    if(enabled) WriteConsent(directory_.get(), false);
    return false;
  }
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!Load(now, &state, &consent)) {
    if (enabled) WriteConsent(directory_.get(), false);
    return false;
  }
  return RemoveRecords(&state, "device", false) && Save(state);
}

bool DiagnosticsQueue::Revoke(base::Time now) { return SetDeviceConsent(false, now); }

bool DiagnosticsQueue::Save(const base::DictValue& state) {
  std::string bytes = Json(state);
  return !bytes.empty() && bytes.size() <= kStateLimit && AtomicWrite(directory_.get(), kState, bytes);
}

bool DiagnosticsQueue::RemoveRecords(base::DictValue* state, std::string_view kind, bool guest_only) {
  auto* records = state->FindList("records");
  for (size_t i = 0; i < records->size();) {
    const auto& r = (*records)[i].GetDict();
    if (*r.FindString("kind") == kind && (!guest_only || *r.FindBool("guest_ephemeral"))) {
      if (!Remove(directory_.get(), *r.FindString("event_id"))) return false;
      records->erase(records->begin() + static_cast<ptrdiff_t>(i));
    } else { ++i; }
  }
  return true;
}

bool DiagnosticsQueue::Load(base::Time now, base::DictValue* state, DiagnosticsConsent* consent) {
  if (!ValidTime(Seconds(now)) || !ReadConsent(directory_.get(), consent)) return false;
  std::string bytes;
  if (!ReadPrivate(directory_.get(), kState, kStateLimit, &bytes)) return false;
  auto parsed = Parse(bytes);
  if (!parsed || (parsed->size() != 4 && parsed->size() != 5) ||
      parsed->FindInt("schema") != 1 || Json(*parsed) != bytes) return false;
  if (parsed->size() == 5 && !parsed->contains("previous_receipts")) return false;
  // Backward-compatible private index extension, not an upload-envelope change.
  if (!parsed->contains("previous_receipts")) parsed->Set("previous_receipts", base::ListValue());
  auto* records = parsed->FindList("records");
  if (!records || records->size() > 3) return false;
  for (auto key : {"device_history", "server_history", "previous_receipts"}) {
    auto* list = parsed->FindList(key);
    if (!list || list->size() > kMaxHistory) return false;
    for (const auto& item : *list) {
      if (!item.is_dict() || item.GetDict().size() != 2) return false;
      const auto& d = item.GetDict();
      auto t = d.FindDouble("time");
      const auto* hash = d.FindString("fingerprint");
      if (!t || !ValidTime(*t) || !hash ||
          !(std::string_view(key) == "previous_receipts" ? ValidReceiptHash(*hash) : ValidHash(*hash))) return false;
    }
    // On clock rollback, retain future entries (fail closed for throttling).
    list->EraseIf([&](const base::Value& v) {
      return Seconds(now) - *v.GetDict().FindDouble("time") >=
          (std::string_view(key) == "previous_receipts" ? kLifetime : kDay);
    });
  }
  size_t total = 0;
  std::vector<std::string> ids;
  for (size_t i = 0; i < records->size();) {
    const auto& v = (*records)[i];
    if (!v.is_dict() || !ValidRecord(v.GetDict())) return false;
    const auto& r = v.GetDict();
    const auto& id = *r.FindString("event_id");
    if (std::find(ids.begin(), ids.end(), id) != ids.end()) return false;
    ids.push_back(id);
    std::string gzip;
    bool manual = false;
    const bool readable = ReadReport(directory_.get(), r, &gzip, &manual);
    bool permitted = *r.FindString("kind") != "device" ||
        ((consent->enabled || manual) && *r.FindString("epoch") == consent->epoch);
    if (!permitted || !Recent(*r.FindDouble("created"), Seconds(now), kLifetime) ||
        !readable) {
      if (!Remove(directory_.get(), id)) return false;
      records->erase(records->begin() + static_cast<ptrdiff_t>(i));
      continue;
    }
    total += gzip.size();
    if (total > kQueueLimit) return false;
    ++i;
  }
  // Clean crash-left .tmp/unindexed report files, without following links or
  // touching unrelated files. Bound directory scans against hostile growth.
  base::ScopedFD scan(openat(directory_.get(), ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC));
  DIR* dir = scan.is_valid() ? fdopendir(scan.get()) : nullptr;
  if (!dir) return false;
  (void)scan.release();
  size_t scanned = 0;
  bool ok = true;
  while (auto* entry = readdir(dir)) {
    if (++scanned > 256) { ok = false; break; }
    std::string name(entry->d_name);
    bool temp = name.starts_with(".tmp-") && ValidId(std::string_view(name).substr(5));
    bool report = name.ends_with(".json.gz") && ValidId(std::string_view(name).substr(0, name.size() - 8));
    if (!temp && !report) continue;
    bool indexed = false;
    for (const auto& r : *records) {
      if (Filename(*r.GetDict().FindString("event_id")) == name) indexed = true;
    }
    if (!indexed && unlinkat(directory_.get(), name.c_str(), 0) != 0 && errno != ENOENT) { ok = false; break; }
  }
  closedir(dir);
  if (!ok) return false;
  *state = std::move(*parsed);
  return Save(*state);
}

DiagnosticsEnqueueResult DiagnosticsQueue::EnqueueDevice(
    const base::DictValue& snapshot, DeviceReportOptions options,
    const std::string& expected_epoch, base::Time now, std::string* event_id) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  event_id->clear();
  if (!private_state::IsId(expected_epoch)) return DiagnosticsEnqueueResult::kInvalid;
  if (options.guest && options.trigger == DeviceReportTrigger::kAutomatic)
    return DiagnosticsEnqueueResult::kGuestAutomaticDenied;
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return DiagnosticsEnqueueResult::kStorageError;
  if (!consent.enabled && !(options.trigger == DeviceReportTrigger::kManual && options.confirmed))
    return DiagnosticsEnqueueResult::kConsentRequired;
  if (expected_epoch != consent.epoch) return DiagnosticsEnqueueResult::kConsentChanged;
  auto report = BuildDeviceReport(snapshot, options, now);
  if (options.trigger == DeviceReportTrigger::kAutomatic) {
    if (!options.previous_receipt.empty()) {
      if (!ValidReceiptHash(options.previous_receipt)) return DiagnosticsEnqueueResult::kInvalid;
      auto* receipts = state.FindList("previous_receipts");
      if (Seen(*receipts, options.previous_receipt, Seconds(now), kLifetime))
        return DiagnosticsEnqueueResult::kThrottled;
      if (receipts->size() >= kMaxHistory) return DiagnosticsEnqueueResult::kThrottled;
      Remember(receipts, options.previous_receipt, Seconds(now));
    }
    auto* history = state.FindList("device_history");
    std::string hash = DeviceFingerprint(*report.FindDict("device"));
    int daily = 0;
    for (const auto& v : *history) {
      double t = *v.GetDict().FindDouble("time");
      if (t > Seconds(now) || std::floor(t / kDay) == std::floor(Seconds(now) / kDay)) ++daily;
    }
    if (daily >= 3 || Seen(*history, hash, Seconds(now), 3600))
      return DiagnosticsEnqueueResult::kThrottled;
    Remember(history, hash, Seconds(now));
  }
  return Store(std::move(report), options, now, std::move(state), consent, event_id);
}

DiagnosticsEnqueueResult DiagnosticsQueue::EnqueueServerIssues(
    const std::vector<ServerIssue>& issues, base::Time now, std::string* event_id) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  event_id->clear();
  auto report = BuildServerIssueReport(issues, now);
  if (report.empty()) return DiagnosticsEnqueueResult::kInvalid;
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return DiagnosticsEnqueueResult::kStorageError;
  auto* history = state.FindList("server_history");
  base::ListValue fresh;
  for (const auto& issue : *report.FindList("issues")) {
    auto hash = Hash(Json(issue.GetDict()));
    bool seen = Seen(*history, hash, Seconds(now), kDay);
    for (const auto& item : *history) {
      if (*item.GetDict().FindDouble("time") > Seconds(now)) seen = true;
    }
    if (!seen) {
      if (history->size() >= kMaxHistory) return DiagnosticsEnqueueResult::kThrottled;
      fresh.Append(issue.Clone());
      Remember(history, hash, Seconds(now));
    }
  }
  if (fresh.empty()) return DiagnosticsEnqueueResult::kThrottled;
  report.Set("issues", std::move(fresh));
  return Store(std::move(report), {}, now, std::move(state), consent, event_id);
}

DiagnosticsEnqueueResult DiagnosticsQueue::Store(
    base::DictValue report, DeviceReportOptions options, base::Time now,
    base::DictValue state, const DiagnosticsConsent& consent, std::string* event_id) {
  std::string raw = Json(report), gzip;
  if (!ValidReport(report) || raw.empty() || raw.size() > kRawLimit)
    return DiagnosticsEnqueueResult::kInvalid;
  if (!compression::GzipCompress(raw, &gzip) || gzip.size() > kFileLimit)
    return DiagnosticsEnqueueResult::kStorageError;
  auto* records = state.FindList("records");
  std::vector<std::string> launches;
  size_t legacy_files = 0;
  if (!pen_launch::groups(directory_.get(), launches, legacy_files))
    return DiagnosticsEnqueueResult::kStorageError;
  if (records->empty() && launches.size() >= 3) {
    if (!pen_launch::removeGroup(directory_.get(), launches.front()))
      return DiagnosticsEnqueueResult::kStorageError;
    launches.erase(launches.begin());
  }
  if (!records->empty() && records->size() + launches.size() >= 3) {
    auto oldest = std::min_element(records->begin(), records->end(), [](const auto& a, const auto& b) {
      return *a.GetDict().FindDouble("created") < *b.GetDict().FindDouble("created");
    });
    if (!Remove(directory_.get(), *oldest->GetDict().FindString("event_id")))
      return DiagnosticsEnqueueResult::kStorageError;
    records->erase(oldest);
  }
  const auto id = *report.FindString("event_id");
  const auto kind = *report.FindString("kind");
  base::DictValue record;
  record.Set("event_id", id);
  record.Set("kind", kind);
  record.Set("created", Seconds(now));
  record.Set("retry_after", Seconds(now));
  record.Set("attempts", 0);
  record.Set("last_http_status", 0);
  record.Set("epoch", kind == "device" ? consent.epoch : "");
  record.Set("guest_ephemeral", kind == "device" && options.guest);
  record.Set("automatic_retry", true);
  records->Append(std::move(record));
  if (!AtomicWrite(directory_.get(), Filename(id), gzip)) return DiagnosticsEnqueueResult::kStorageError;
  if (!Save(state)) { Remove(directory_.get(), id); return DiagnosticsEnqueueResult::kStorageError; }
  *event_id = id;
  return DiagnosticsEnqueueResult::kQueued;
}

bool DiagnosticsQueue::List(base::Time now, std::vector<PendingDiagnostics>* pending) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  pending->clear();
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return false;
  for (const auto& v : *state.FindList("records")) {
    const auto& r = v.GetDict();
    pending->push_back({*r.FindString("event_id"), *r.FindString("kind"),
        base::Time::FromSecondsSinceUnixEpoch(*r.FindDouble("created")),
        base::Time::FromSecondsSinceUnixEpoch(*r.FindDouble("retry_after")),
        *r.FindInt("attempts"), *r.FindInt("last_http_status"), *r.FindBool("guest_ephemeral"),
        *r.FindBool("automatic_retry")});
  }
  return true;
}

bool DiagnosticsQueue::ReadGzip(const std::string& id, base::Time now, std::string* gzip) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  gzip->clear();
  if (!ValidId(id)) return false;
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return false;
  for (const auto& v : *state.FindList("records")) {
    if (*v.GetDict().FindString("event_id") == id) {
      std::string bytes;
      if (!ReadReport(directory_.get(), v.GetDict(), &bytes)) return false;
      *gzip = std::move(bytes);
      return true;
    }
  }
  return false;
}

bool DiagnosticsQueue::Success(const std::string& id, base::Time now) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  if (!ValidId(id)) return false;
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return false;
  auto* records = state.FindList("records");
  for (auto it = records->begin(); it != records->end(); ++it) {
    if (*it->GetDict().FindString("event_id") == id) {
      if (!Remove(directory_.get(), id)) return false;
      records->erase(it);
      return Save(state);
    }
  }
  return false;
}

bool DiagnosticsQueue::Failure(const std::string& id, int status, base::Time now,
                               std::optional<base::Time> server_retry_after) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  if (!ValidId(id) || (status != 0 && (status < 100 || status > 599))) return false;
  if (server_retry_after && !ValidTime(Seconds(*server_retry_after))) return false;
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return false;
  for (auto& v : *state.FindList("records")) {
    auto& r = v.GetDict();
    if (*r.FindString("event_id") != id) continue;
    int attempts = std::min(1000, *r.FindInt("attempts") + 1);
    int delay = std::min(3600, 60 << std::min(attempts - 1, 6));
    r.Set("attempts", attempts);
    r.Set("last_http_status", status);
    r.Set("retry_after", std::max(Seconds(now) + delay,
        server_retry_after ? Seconds(*server_retry_after) : 0));
    r.Set("automatic_retry", status != 401 && status != 404 && status != 413);
    return Save(state);
  }
  return false;
}

bool DiagnosticsQueue::ClearGuestReports(base::Time now) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  return guard && Load(now, &state, &consent) && RemoveRecords(&state, "device", true) && Save(state);
}

bool DiagnosticsQueue::ClearServerIssues(base::Time now) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  return guard && Load(now, &state, &consent) &&
      RemoveRecords(&state, "server_issue", false) && Save(state);
}

bool DiagnosticsQueue::ClearPending(base::Time now) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return false;
  for (const auto& item : *state.FindList("records")) {
    if (!Remove(directory_.get(), *item.GetDict().FindString("event_id"))) return false;
  }
  state.Set("records", base::ListValue());
  return pen_launch::clearGroups(directory_.get()) && Save(state);
}

bool DiagnosticsQueue::RetryPending(base::Time now) {
  DCHECK_CALLED_ON_VALID_SEQUENCE(sequence_checker_);
  AssertIO();
  Lock guard(lock_.get());
  base::DictValue state;
  DiagnosticsConsent consent;
  if (!guard || !Load(now, &state, &consent)) return false;
  for (auto& value : *state.FindList("records")) {
    auto& record = value.GetDict();
    // Parked authorization/route/payload failures need configuration correction
    // and a new submission, not an immediate replay of a known-invalid body.
    if (record.FindBool("automatic_retry").value_or(false))
      record.Set("retry_after", std::max(Seconds(now), *record.FindDouble("created")));
  }
  return Save(state);
}

}  // namespace pen

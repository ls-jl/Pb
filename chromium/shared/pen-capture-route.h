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
#ifndef PEN_CAPTURE_ROUTE_H_
#define PEN_CAPTURE_ROUTE_H_
#include <cstdint>
#include <cerrno>
#include <algorithm>
#include <iterator>
#include <cstdio>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <string>
#include <string_view>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sound/asound.h>
#include <unistd.h>
#include <utility>

namespace pen {
inline constexpr char kCaptureRouteMagic[] = "PENMIC1";
inline std::string CaptureRouteRead(const std::string& path) {
  int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  char text[8192];
  ssize_t size = fd < 0 ? -1 : read(fd, text, sizeof(text));
  if (fd >= 0) close(fd);
  return size >= 0 && size < static_cast<ssize_t>(sizeof(text)) ? std::string(text, size) : std::string();
}
inline bool CaptureRouteNumber(std::string_view name, unsigned& value) {
  if (name.empty() || name.size() > 5) return false;
  // The supervisor's older Buildroot libstdc++ has no charconv. At most five
  // decimal digits cannot overflow unsigned; reject signs and leading zeros.
  unsigned parsed = 0;
  for (char byte : name) {
    if (byte < '0' || byte > '9') return false;
    parsed = parsed * 10 + static_cast<unsigned>(byte - '0');
  }
  if (parsed > 65535 || name != std::to_string(parsed)) return false;
  value = parsed; return true;
}
inline bool CaptureRouteDevice(std::string_view name, unsigned& card, unsigned& device) {
  unsigned c = 0, d = 0;
  auto comma = name.find(',');
  if (name.substr(0, 7) != "plughw:" || comma == std::string_view::npos || comma < 8 ||
      !CaptureRouteNumber(name.substr(7, comma - 7), c) || !CaptureRouteNumber(name.substr(comma + 1), d) ||
      c > 15 || d > 15) return false;
  card = c; device = d; return true;
}
inline bool CaptureRoutePDM(std::string_view pcm, unsigned card, unsigned device) {
  if (card > 15 || device > 15) return false;
  char prefix[16]; snprintf(prefix, sizeof(prefix), "%02u-%02u: ", card, device);
  unsigned matches = 0;
  for (size_t offset = 0; offset < pcm.size();) {
    auto end = pcm.find('\n', offset);
    if (end == std::string_view::npos) end = pcm.size();
    auto line = pcm.substr(offset, end - offset);
    if (line.substr(0, strlen(prefix)) == prefix) {
      // The suffix is an ALSA link instance, not the card or PCM number.
      // Admit only the two measured RK817/PDM identities, never dummy/amp PCMs.
      bool known = false;
      for (const char* instance : {"0", "1"}) {
        std::string name = std::string("ff830000.pdm-rk817-hifi rk817-hifi-") + instance;
        known |= line == std::string(prefix) + name + " : " + name + " : capture 1";
      }
      if (!known || ++matches != 1) return false;
    }
    offset = end + 1;
  }
  return matches == 1;
}
inline std::string CapturePDMController(std::string_view pcm, unsigned card, unsigned device) {
  if (card > 15 || device > 15) return {};
  char prefix[16];
  snprintf(prefix, sizeof(prefix), "%02u-%02u: ", card, device);
  std::string address;
  unsigned matches = 0;
  while (!pcm.empty()) {
    const size_t end = pcm.find('\n');
    const auto line = pcm.substr(0, end);
    pcm = end == std::string_view::npos ? std::string_view() : pcm.substr(end + 1);
    if (line.substr(0, strlen(prefix)) != prefix) continue;
    constexpr std::string_view capture = " : capture 1";
    if (++matches > 1 || line.find(" : playback ") != std::string_view::npos ||
        line.size() < capture.size() || line.substr(line.size() - capture.size()) != capture) return {};
    const auto dai = line.substr(strlen(prefix));
    const auto dot = dai.find('.');
    if (dot == 0 || dot > 16 || dai.substr(dot, 5) != ".pdm-" ||
        dai.substr(0, dot).find_first_not_of("0123456789abcdef") != std::string_view::npos)
      return {};
    address = dai.substr(0, dot);
  }
  return address;
}
inline bool CaptureRoutePhysicalPDM(std::string_view pcm, unsigned card, unsigned device) {
  const auto controller = CapturePDMController(pcm, card, device);
  if (controller.empty()) return false;
  const auto node = "/sys/firmware/devicetree/base/pdm@" + controller;
  const auto compatible = CaptureRouteRead(node + "/compatible");
  const auto status = CaptureRouteRead(node + "/status");
  if (!status.empty() && status != std::string("okay\0", 5) && status != std::string("ok\0", 3)) return false;
  bool pdm = false;
  for (std::string_view entries = compatible; !entries.empty();) {
    const auto end = entries.find('\0');
    if (end == std::string_view::npos) return false;
    const auto entry = entries.substr(0, end);
    pdm |= entry.size() > 13 && entry.substr(0, 9) == "rockchip," &&
        entry.substr(entry.size() - 4) == "-pdm";
    entries.remove_prefix(end + 1);
  }
  if (!pdm) return false;
  const auto path = "/dev/snd/controlC" + std::to_string(card);
  const int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  if (fd < 0) return false;
  struct stat info{};
  snd_pcm_info endpoint{};
  endpoint.device = device;
  endpoint.stream = SNDRV_PCM_STREAM_CAPTURE;
  const bool valid = !fstat(fd, &info) && S_ISCHR(info.st_mode) &&
      !ioctl(fd, SNDRV_CTL_IOCTL_PCM_INFO, &endpoint) && endpoint.card == static_cast<int>(card) &&
      endpoint.device == device && endpoint.stream == SNDRV_PCM_STREAM_CAPTURE && endpoint.subdevices_count > 0;
  close(fd);
  return valid;
}
// Only the measured RK817/PDM topology is currently admitted. Device/card
// numbers come from metadata, never a product/model name or a guessed event.
class CaptureRouteHardware {
 public:
  ~CaptureRouteHardware() { if (control_ >= 0) close(control_); }
  CaptureRouteHardware() = default;
  CaptureRouteHardware(const CaptureRouteHardware&) = delete;
  CaptureRouteHardware& operator=(const CaptureRouteHardware&) = delete;
  bool Probe(unsigned card, unsigned device) {
    if (control_ >= 0) { close(control_); control_ = -1; }
    if (card > 15 || device > 15) return false;
    card_ = card;
    const auto pcm = CaptureRouteRead("/proc/asound/pcm");
    if (!CaptureRoutePDM(pcm, card, device) && !CaptureRoutePhysicalPDM(pcm, card, device)) return false;
    std::string path = "/dev/snd/controlC" + std::to_string(card);
    control_ = open(path.c_str(), O_RDWR | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    struct stat info{};
    if (control_ < 0 || fstat(control_, &info) || !S_ISCHR(info.st_mode)) return false;
    identity_ = static_cast<uint64_t>(info.st_rdev);
    inode_ = static_cast<uint64_t>(info.st_ino);
    snd_ctl_elem_info element{};
    element.id.iface = SNDRV_CTL_ELEM_IFACE_MIXER;
    constexpr char controlName[] = "Capture MIC Path";
    std::copy(std::begin(controlName), std::end(controlName), std::begin(element.id.name));
    if (ioctl(control_, SNDRV_CTL_IOCTL_ELEM_INFO, &element) ||
        element.type != SNDRV_CTL_ELEM_TYPE_ENUMERATED || element.count != 1 ||
        !(element.access & SNDRV_CTL_ELEM_ACCESS_READ) || !(element.access & SNDRV_CTL_ELEM_ACCESS_WRITE) ||
        (element.access & (SNDRV_CTL_ELEM_ACCESS_INACTIVE | SNDRV_CTL_ELEM_ACCESS_LOCK)) ||
        element.value.enumerated.items < 2 || element.value.enumerated.items > 16) return false;
    element_ = element.id;
    off_ = on_ = 0xffffffff;
    const unsigned count = element.value.enumerated.items;
    for (unsigned index = 0; index < count; ++index) {
      element.value.enumerated.item = index;
      if (ioctl(control_, SNDRV_CTL_IOCTL_ELEM_INFO, &element)) return false;
      const auto& name = element.value.enumerated.name;
      const auto terminator = std::find(std::begin(name), std::end(name), '\0');
      if (terminator == std::end(name)) return false;
      const std::string label(std::begin(name), terminator);
      if (label == "MIC OFF") off_ = index;
      if (label == "Main Mic") on_ = index;
    }
    return off_ != 0xffffffff && on_ != 0xffffffff && off_ != on_;
  }
  bool Closed() const {
    std::string root = "/proc/asound/card" + std::to_string(card_);
    DIR* dir = opendir(root.c_str());
    if (!dir) return false;
    unsigned captures = 0; bool closed = true;
    while (auto* entry = readdir(dir)) {
      unsigned device = 0;
      std::string name(entry->d_name);
      if (name.size() < 5 || name.substr(0, 3) != "pcm" || name.back() != 'c' ||
          !CaptureRouteNumber(std::string_view(name).substr(3, name.size() - 4), device)) continue;
      DIR* pcm = opendir((root + "/" + name).c_str());
      if (!pcm) { closed = false; break; }
      unsigned substreams = 0;
      while (auto* sub = readdir(pcm)) {
        unsigned index = 0;
        std::string part(sub->d_name);
        if (part.size() < 4 || part.substr(0, 3) != "sub" ||
            !CaptureRouteNumber(std::string_view(part).substr(3), index)) continue;
        ++substreams;
        closed &= CaptureRouteRead(root + "/" + name + "/" + part + "/status") == "closed\n";
      }
      closedir(pcm);
      closed &= substreams != 0;
      ++captures;
    }
    closedir(dir);
    return captures && closed;
  }
  bool Read(unsigned& value) const {
    snd_ctl_elem_value element{}; element.id = element_;
    if (control_ < 0 || ioctl(control_, SNDRV_CTL_IOCTL_ELEM_READ, &element)) return false;
    value = element.value.enumerated.item[0]; return true;
  }
  bool Write(unsigned value) const {
    if (value != off_ && value != on_) return false;
    snd_ctl_elem_value element{}; element.id = element_;
    element.value.enumerated.item[0] = value;
    unsigned observed = 0;
    return ioctl(control_, SNDRV_CTL_IOCTL_ELEM_WRITE, &element) >= 0 && Read(observed) && observed == value;
  }
  unsigned Off() const { return off_; }
  unsigned On() const { return on_; }
  uint64_t Identity() const { return identity_; }
  uint64_t Inode() const { return inode_; }
  unsigned Element() const { return element_.numid; }
 private:
  int control_ = -1;
  unsigned card_ = 0, off_ = 0xffffffff, on_ = 0xffffffff;
  uint64_t identity_ = 0, inode_ = 0;
  snd_ctl_elem_id element_{};
};

struct CaptureRouteJournal {
  char magic[8]{};
  char session[32]{};
  uint32_t generation = 0, card = 0, device = 0, off = 0, on = 0, element = 0;
  uint64_t identity = 0, inode = 0;
};
static_assert(sizeof(CaptureRouteJournal) == 80);

// All methods execute on one worker sequence. The supervisor uses the same
// implementation only after the browser process group is completely gone.
template<class Hardware = CaptureRouteHardware> class CaptureRouteOwner {
 public:
  CaptureRouteOwner(std::string directory, std::string session, unsigned generation,
      std::string device) : directory_(std::move(directory)), session_(std::move(session)),
      generation_(generation), device_(std::move(device)) {}
  ~CaptureRouteOwner() { Unlock(); }
  Hardware& hardware() { return hardware_; }
  bool Acquire() { return Acquire([] { return true; }); }
  template<class Admission> bool Acquire(Admission allowed) {
    if (!allowed()) return false;
    if (references_) { if (references_ == 4) return false; ++references_; return true; }
    if (owned_ && !Poll()) return false;
    if (!Lock()) return false;
    unsigned card = 0, device = 0, value = 0;
    struct stat present{};
    if (fstatat(root_, "capture-route.journal", &present, AT_SYMLINK_NOFOLLOW) == 0 || errno != ENOENT ||
        !CaptureRouteDevice(device_, card, device) || !hardware_.Probe(card, device) ||
        !hardware_.Closed() || !hardware_.Read(value) || value != hardware_.Off()) { Unlock(); return false; }
    journal_ = {};
    std::copy(std::begin(kCaptureRouteMagic), std::end(kCaptureRouteMagic), std::begin(journal_.magic));
    std::copy(session_.begin(), session_.end(), std::begin(journal_.session));
    journal_.generation = generation_; journal_.card = card; journal_.device = device;
    journal_.off = hardware_.Off(); journal_.on = hardware_.On(); journal_.element = hardware_.Element();
    journal_.identity = hardware_.Identity(); journal_.inode = hardware_.Inode();
    // Durable intent precedes the mixer write, including the crash window
    // between write and verification. No volume or gain control is touched.
    if (!Publish()) { Unlock(); return false; }
    owned_ = true;
    if (!allowed() || !hardware_.Closed() || !hardware_.Read(value) || value != journal_.off || !hardware_.Write(journal_.on)) {
      Poll(); return false;
    }
    references_ = 1;
    return true;
  }
  void Release() { if (references_) --references_; Poll(); }
  bool Poll() {
    if (!owned_) return true;
    if (references_ || !hardware_.Closed()) return false;
    unsigned value = 0;
    if (!hardware_.Read(value)) return false;
    // A different actor's route is not ours to restore. Keep the journal and
    // report failure instead of overwriting it or pretending cleanup passed.
    if (value != journal_.off && value != journal_.on) return false;
    if (value == journal_.on && !hardware_.Write(journal_.off)) return false;
    if (unlinkat(root_, "capture-route.journal", 0) || fsync(root_)) return false;
    owned_ = false; Unlock(); return true;
  }
  bool Recover() {
    if (!Lock()) return false;
    int fd = openat(root_, "capture-route.journal", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) { bool absent = errno == ENOENT; Unlock(); return absent; }
    bool valid = Private(fd, sizeof(journal_)) && read(fd, &journal_, sizeof(journal_)) == static_cast<ssize_t>(sizeof(journal_));
    close(fd);
    unsigned card = 0, device = 0;
    valid = valid && std::equal(std::begin(kCaptureRouteMagic), std::end(kCaptureRouteMagic), std::begin(journal_.magic)) &&
        std::equal(session_.begin(), session_.end(), std::begin(journal_.session)) && journal_.generation == generation_ &&
        CaptureRouteDevice(device_, card, device) && card == journal_.card && device == journal_.device &&
        hardware_.Probe(card, device) && journal_.off == hardware_.Off() && journal_.on == hardware_.On() &&
        journal_.element == hardware_.Element() && journal_.identity == hardware_.Identity() && journal_.inode == hardware_.Inode();
    if (!valid) { Unlock(); return false; }
    owned_ = true;
    return Poll();
  }
 private:
  static bool Private(int fd, off_t size) {
    struct stat info{};
    return !fstat(fd, &info) && S_ISREG(info.st_mode) && info.st_uid == geteuid() &&
        (info.st_mode & 0777) == 0600 && info.st_nlink == 1 && (size < 0 || info.st_size == size);
  }
  bool Lock() {
    if (root_ >= 0) return true;
    if (session_.size() != 32 || !generation_) return false;
    for (char byte : session_) if (!((byte >= '0' && byte <= '9') || (byte >= 'a' && byte <= 'f'))) return false;
    root_ = open(directory_.c_str(), O_RDONLY | O_CLOEXEC | O_DIRECTORY | O_NOFOLLOW);
    struct stat info{};
    if (root_ < 0 || fstat(root_, &info) || info.st_uid != geteuid() || (info.st_mode & 0777) != 0700) { Unlock(); return false; }
    lock_ = openat(root_, "capture-route.lock", O_CREAT | O_RDWR | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK, 0600);
    if (lock_ < 0 || !Private(lock_, -1) || flock(lock_, LOCK_EX | LOCK_NB)) { Unlock(); return false; }
    return true;
  }
  void Unlock() {
    if (lock_ >= 0) close(lock_);
    if (root_ >= 0) close(root_);
    lock_ = root_ = -1;
  }
  bool Publish() {
    const std::string temporary = "capture-route.intent-" + std::to_string(getpid());
    int fd = openat(root_, temporary.c_str(), O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) return false;
    bool result = write(fd, &journal_, sizeof(journal_)) == static_cast<ssize_t>(sizeof(journal_)) && !fsync(fd);
    close(fd);
    if (result) result = !renameat(root_, temporary.c_str(), root_, "capture-route.journal");
    if (!result) unlinkat(root_, temporary.c_str(), 0);
    return result && !fsync(root_);
  }
  std::string directory_, session_;
  unsigned generation_;
  std::string device_;
  Hardware hardware_;
  CaptureRouteJournal journal_{};
  int root_ = -1, lock_ = -1;
  unsigned references_ = 0;
  bool owned_ = false;
};
}  // namespace pen
#endif

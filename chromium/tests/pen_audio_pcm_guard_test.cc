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
#include <algorithm>
#include <array>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <functional>
#include <memory>
#include <set>
#include <span>
#include <string>
#include <utility>
#include <vector>

#define DCHECK_CALLED_ON_VALID_SEQUENCE(...) ((void)0)
#define TRACE_EVENT(...) ((void)0)
#define DCHECK_EQ(a, b) assert((a) == (b))
#define DCHECK(a) assert(a)
#define CHECK_EQ(a, b) assert((a) == (b))
#define LOG(...) assert(false); NullLog()
struct NullLog { template <class T> NullLog& operator<<(const T&) { return *this; } };
constexpr int kPcmRecoverIsSilent = 1;
constexpr int SND_PCM_STATE_PREPARED = 1;
constexpr int kDefaultSampleRate = 48000;
constexpr int SND_PCM_FORMAT_S16 = 2;
using snd_pcm_sframes_t = long;
using snd_pcm_t = int;

namespace base {
template <class T> struct RepeatingCallback;
template <class R, class... Args>
struct RepeatingCallback<R(Args...)> : std::function<R(Args...)> {
  using std::function<R(Args...)>::function;
  using std::function<R(Args...)>::operator=;
  R Run(Args... args) { return (*this)(std::forward<Args>(args)...); }
};
template <class T> using span = std::span<T>;
}  // namespace base

struct Pcm {
  std::vector<int> writes;
  unsigned dropped = 0, closed = 0;
  bool fail = false;

  int PcmDrop(snd_pcm_t*) { ++dropped; return 0; }
  int PcmClose(snd_pcm_t*) { ++closed; return 0; }
  int PcmWritei(snd_pcm_t* device, const void* data, long frames) {
    assert(device && *static_cast<const uint8_t*>(data) == 0x25);
    if (fail)
      return -ENODEV;
    writes.push_back(*device);
    return frames;
  }
  int PcmRecover(snd_pcm_t*, int code, int) { return code; }
  int PcmState(snd_pcm_t*) { return SND_PCM_STATE_PREPARED; }
  int PcmStart(snd_pcm_t*) { return 0; }
  const char* StrError(int) { return "fixture"; }
};

struct Handle {
  snd_pcm_t* ptr = nullptr;
  operator snd_pcm_t*() const { return ptr; }
  snd_pcm_t* ExtractAsDangling() { return std::exchange(ptr, nullptr); }
};

struct Buffer {
  std::array<uint8_t, 4> data{0x25, 0, 0, 0};
  unsigned size = 0;
  unsigned forward_bytes() const { return size; }
  void Clear() { size = 0; }
  base::span<const uint8_t> GetCurrentChunk() const { return {data.data(), size}; }
  void Seek(unsigned count) { assert(size >= count); size -= count; }
};

struct AudioOutputStream {};
class AlsaPcmOutputStream : public AudioOutputStream {
 public:
  explicit AlsaPcmOutputStream(Pcm* pcm) : wrapper_(pcm) {}
  bool SetPenDevice(const std::string& device, bool muted);
  void SetPenGain(float gain);
  bool DropPenDevice();
  void WritePacket();

  void PlaySample() { buffer_->size = 4; WritePacket(); }
  bool OpenPenDevice() {
    assert(!playback_handle_);
    if (pen_device_.empty()) return true;
    if (reject_bluetooth && pen_device_ != "default") return false;
    device_ = pen_device_ == "default" ? 1 : 2;
    playback_handle_.ptr = &device_;
    return true;
  }
  int state() { return kIsPlaying; }
  snd_pcm_sframes_t GetAvailableFrames() { return 1; }
  int GetCurrentDelay() { return 0; }
  void RunErrorCallback(int) { assert(false); }

  const int kIsPlaying = 1;
  const unsigned bytes_per_output_frame_ = 4;
  int device_ = 0;
  Pcm* wrapper_;
  Handle playback_handle_;
  std::unique_ptr<Buffer> buffer_ = std::make_unique<Buffer>();
  base::RepeatingCallback<void()> pen_failure_;
  std::string pen_device_;
  float pen_gain_ = 1.f;
  bool stop_stream_ = false, pen_muted_ = true, reject_bluetooth = false;
};

struct AudioRunner {
  bool BelongsToCurrentThread() const { return true; }
};
namespace alsa_util {
snd_pcm_t* OpenPenPlaybackDevice(Pcm*, const char*, int, int, int, int) {
  static snd_pcm_t pcm = 1;
  return &pcm;
}
}  // namespace alsa_util

bool UsesPenOutputControl() { return true; }
bool pen_audio_service = true;
bool UsesPenAudioService() { return pen_audio_service; }
class AudioManagerAlsa {
 public:
  bool ConfigurePenOutput(uint64_t generation, const std::string& address,
                          bool muted, base::RepeatingCallback<void(uint64_t)> failed);
  void PenOutputFailed();
  void SetPenOutputGain(uint32_t percent);
  AudioRunner* GetTaskRunner() { return &runner; }

  AudioRunner runner;
  std::unique_ptr<Pcm> wrapper_ = std::make_unique<Pcm>();
  std::set<AudioOutputStream*> pen_streams_;
  std::string pen_pcm_;
  float pen_gain_ = 0.5f;
  bool pen_muted_ = true;
  uint64_t pen_generation_ = 0;
  base::RepeatingCallback<void(uint64_t)> pen_failed_;
};

#include "pen_audio_pcm_guard.inc"

int main() {
  AudioManagerAlsa manager;
  auto& pcm = *manager.wrapper_;
  AlsaPcmOutputStream first(&pcm), second(&pcm);
  manager.pen_streams_ = {&first, &second};
  for (auto* stream : {&first, &second})
    stream->pen_failure_ = [&manager] { manager.PenOutputFailed(); };
  uint64_t failed = 0;
  auto apply = [&](uint64_t generation, std::string address, bool muted) {
    return manager.ConfigurePenOutput(generation, address, muted,
                                      [&](uint64_t gen) { failed = gen; });
  };

  first.PlaySample();
  second.PlaySample();
  assert(pcm.writes.empty());  // New service with no browser authorization.
  assert(apply(1, "AA:00:11:22:33:44", false));
  const auto drops_before_gain=pcm.dropped;
  for (const unsigned gain : {25u,50u,100u,200u}) {
    manager.SetPenOutputGain(gain);
    assert(first.pen_gain_==gain/200.f && second.pen_gain_==first.pen_gain_);
    assert(pcm.dropped==drops_before_gain && manager.pen_generation_==1 && !first.pen_muted_);
  }
  manager.SetPenOutputGain(24);
  manager.SetPenOutputGain(201);
  pen_audio_service=false;
  manager.SetPenOutputGain(25);
  pen_audio_service=true;
  assert(first.pen_gain_==1.f && second.pen_gain_==1.f);
  first.PlaySample();
  assert((pcm.writes == std::vector{2}));
  pcm.fail = true;
  first.PlaySample();
  assert(failed == 1 && !first.playback_handle_ && !second.playback_handle_);
  assert(pcm.dropped == 2 && pcm.closed == 2);
  second.PlaySample();
  assert((pcm.writes == std::vector{2}));
  pcm.fail = false;
  assert(apply(2, {}, true));
  manager.SetPenOutputGain(100);
  assert(first.pen_gain_==.5f && first.pen_muted_ && second.pen_muted_);
  first.PlaySample();
  second.PlaySample();
  assert((pcm.writes == std::vector{2}));  // Reopened speaker, no frames written.
  assert(apply(3, {}, false));
  assert(first.buffer_->forward_bytes() == 0 && second.buffer_->forward_bytes() == 0);
  first.PlaySample();
  second.PlaySample();
  assert((pcm.writes == std::vector{2, 1, 1}));
  second.reject_bluetooth = true;
  assert(!apply(4, "AA:00:11:22:33:44", false));
  assert(!first.playback_handle_ && !second.playback_handle_);
  first.PlaySample();
  assert((pcm.writes == std::vector{2, 1, 1}));
}

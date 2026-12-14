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
// Execute production mixer methods; time, graph/track and PCM boundaries are fake.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <set>
#include <string>
#include <utility>
#include <vector>

#define DCHECK_CALLED_ON_VALID_SEQUENCE(...) ((void)0)
#define DCHECK_IS_ON() 1
#define DCHECK(value) assert(value)
#define DCHECK_EQ(a, b) assert((a) == (b))
#define DCHECK_NE(a, b) assert((a) != (b))
#define CHECK(value) assert(value)
#ifndef AUDIT_REENTRANCY_CHECKS
#define AUDIT_REENTRANCY_CHECKS 1
#endif
struct ReentrancyGuard {
  bool& held;
  explicit ReentrancyGuard(bool& value) : held(value) { assert(!held); held = true; }
  ~ReentrancyGuard() { held = false; }
};
#if AUDIT_REENTRANCY_CHECKS
#define NON_REENTRANT_SCOPE(name) ReentrancyGuard name##scope(name)
#else
#define NON_REENTRANT_SCOPE(...) ((void)0)
#endif
#define GUARDED_BY_CONTEXT(...)
#define TRACE_EVENT1(...) ((void)0)
#define TRACE_EVENT2(...) ((void)0)
#define TRACE_EVENT_BEGIN(...) ((void)0)
#define TRACE_EVENT_END(...) ((void)0)
#define TS_UNCHECKED_READ(value) (value)
#define FROM_HERE 0
#define NOTREACHED() std::abort()
struct Log { template <typename T> Log& operator<<(const T&) { return *this; } };
#define LOG(...) Log()
#define DVLOG(...) Log()

namespace base {
struct TimeDelta { int64_t milliseconds; };
constexpr TimeDelta Milliseconds(int64_t value) { return {value}; }
constexpr TimeDelta Seconds(int64_t value) { return Milliseconds(1000 * value); }
struct Task { int64_t due; uint64_t order; std::function<void()> callback; };
int64_t now = 0;
uint64_t order = 0;
std::vector<Task> tasks;
void Advance(int64_t milliseconds) {
  const int64_t target = now + milliseconds;
  for (;;) {
    auto first = std::min_element(tasks.begin(), tasks.end(), [](const Task& a, const Task& b) {
      return std::pair(a.due, a.order) < std::pair(b.due, b.order);
    });
    if (first == tasks.end() || first->due > target) break;
    auto task = std::move(*first);
    tasks.erase(first);
    now = task.due;
    task.callback();
  }
  now = target;
}
class OneShotTimer {
 public:
  struct State { uint64_t generation = 0; bool running = false; };
  ~OneShotTimer() { Stop(); }
  bool IsRunning() const { return state_->running; }
  void Stop() { state_->running = false; ++state_->generation; }
  template <typename T>
  void Start(int, TimeDelta delay, T* object, void (T::*method)()) {
    Stop();
    state_->running = true;
    const auto generation = state_->generation;
    std::weak_ptr<State> weak = state_;
    tasks.push_back({now + delay.milliseconds, ++order, [weak, generation, object, method] {
      auto state = weak.lock();
      if (!state || !state->running || state->generation != generation) return;
      state->running = false;
      (object->*method)();
    }});
  }
 private:
  std::shared_ptr<State> state_ = std::make_shared<State>();
};
struct Lock {};
struct AutoLock { explicit AutoLock(Lock&) {} };
template <typename T> void UmaHistogramEnumeration(const char*, T) {}
template <typename T> class WeakPtr {
 public:
  WeakPtr(T* pointer, const std::shared_ptr<int>& epoch) : pointer_(pointer), epoch_(epoch) {}
  T* get() const { return epoch_.expired() ? nullptr : pointer_; }
  explicit operator bool() const { return get(); }
  T* operator->() const { assert(get()); return get(); }
 private:
  T* pointer_;
  std::weak_ptr<int> epoch_;
};
template <typename T> class WeakPtrFactory {
 public:
  explicit WeakPtrFactory(T* pointer) : pointer_(pointer) {}
  WeakPtr<T> GetWeakPtr() { return {pointer_, epoch_}; }
  void InvalidateWeakPtrs() { epoch_ = std::make_shared<int>(0); }
 private:
  T* pointer_;
  std::shared_ptr<int> epoch_ = std::make_shared<int>(0);
};
}  // namespace base

namespace media {
struct AudioParameters {
  enum Format { AUDIO_PCM_LOW_LATENCY };
  bool IsValid() const { return true; }
  Format format() const { return AUDIO_PCM_LOW_LATENCY; }
};
class AudioOutputStream {
 public:
  struct AudioSourceCallback {
    enum class ErrorType { kUnknown };
    int errors = 0;
    std::function<void()> on_error;
    void OnError(ErrorType) { ++errors; if (on_error) on_error(); }
  };
  virtual ~AudioOutputStream() = default;
  virtual bool Open() = 0;
  virtual void Start(AudioSourceCallback*) = 0;
  virtual void Stop() = 0;
  virtual void Close() = 0;
};
}  // namespace media

namespace audio {
using Source = media::AudioOutputStream::AudioSourceCallback;
#include "mixer_retry_constants.inc"
const char* TrackErrorToString(TrackError) { return "injected error"; }
struct Stats {
  bool available = false;
  bool null_factory = false;
  int attempts = 0, live = 0, maximum_live = 0;
  int opens = 0, closes = 0, starts = 0, stops = 0;
  std::vector<int64_t> attempted_at;
};
class PhysicalStream final : public media::AudioOutputStream {
 public:
  explicit PhysicalStream(Stats& stats) : stats_(stats) {
    ++stats_.live;
    stats_.maximum_live = std::max(stats_.maximum_live, stats_.live);
    assert(stats_.live == 1);
  }
  bool Open() final { ++stats_.opens; return stats_.available; }
  void Start(Source*) final { ++stats_.starts; }
  void Stop() final { ++stats_.stops; }
  void Close() final { ++stats_.closes; --stats_.live; delete this; }
 private:
  Stats& stats_;
};
struct Graph : Source {};
struct Listener {};
class OutputDeviceMixerImpl {
 public:
  using ErrorType = Source::ErrorType;
  struct MixTrack {
    Source* audio_source_callback_ = nullptr;
    TrackError error_ = TrackError::kNone;
    uint64_t source_generation_ = 0;
    base::WeakPtrFactory<MixTrack> weak_factory_{this};
    bool in_graph = false;
    int graph_starts = 0, graph_stops = 0, independent_starts = 0;
    int independent_opens = 0, device_changes = 0;
#include "mixer_retry_track_methods.inc"
    bool OpenIndependentRenderingStream() { ++independent_opens; return true; }
    void StartIndependentRenderingStream() { assert(audio_source_callback_); ++independent_starts; }
    void StopIndependentRenderingStream() {}
    void CloseIndependentRenderingStream() { assert(!audio_source_callback_); }
    void StartProvidingAudioToMixingGraph() {
      assert(audio_source_callback_ && !in_graph); in_graph = true; ++graph_starts;
    }
    void StopProvidingAudioToMixingGraph() {
      assert(audio_source_callback_ && in_graph); in_graph = false; ++graph_stops;
    }
    void OnDeviceChange() { ++device_changes; }
  };
  struct StreamAutoClose {
    void operator()(media::AudioOutputStream* stream) const { if (stream) stream->Close(); }
  };
  struct Factory {
    Stats* stats;
    media::AudioOutputStream* Run(const std::string&, const media::AudioParameters&) const {
      ++stats->attempts;
      stats->attempted_at.push_back(base::now);
      if (stats->null_factory) return nullptr;
      return new PhysicalStream(*stats);
    }
  };
  explicit OutputDeviceMixerImpl(Stats& stats, bool single = true)
      : single_output_(single), create_stream_callback_{&stats} {}
  ~OutputDeviceMixerImpl();
  bool OpenStream(MixTrack*);
  void StartStream(MixTrack*, Source*);
  void StopStream(MixTrack*);
  void CloseStream(MixTrack*);
  void ProcessDeviceChange();
  void StartListening(Listener*);
  void StopListening(Listener*);
  bool HasListeners() const;
  bool MixingInProgress() const { return mixing_in_progress_; }
  media::AudioOutputStream* CreateAndOpenDeviceStream(const media::AudioParameters&);
  void EnsureMixingGraphOutputStreamOpen();
  void StartMixingGraphPlayback();
  void StopMixingGraphPlayback(MixingError);
  void OnMixingGraphError(ErrorType);
  void RetrySingleOutputOpen();
  void CancelSingleOutputOpenRetry();
  void ReportSingleOutputJoin();
  void SwitchToUnmixedPlaybackTimerHelper();
  static const char* ErrorToString(MixingError);
  std::string device_id() const { return "default"; }

  bool single_output_;
  bool single_join_reported_ = false;
  Factory create_stream_callback_;
  std::set<MixTrack*> mix_tracks_, active_tracks_;
  base::Lock listener_lock_;
  std::set<Listener*> listeners_;
  media::AudioParameters mixing_graph_output_params_;
  std::unique_ptr<Graph> mixing_graph_ = std::make_unique<Graph>();
  std::unique_ptr<media::AudioOutputStream, StreamAutoClose> mixing_graph_output_stream_;
  base::OneShotTimer switch_to_unmixed_playback_delay_timer_;
#include "mixer_retry_members.inc"
  bool device_changed_ = false;
  bool mixing_in_progress_ = false;
  base::WeakPtrFactory<OutputDeviceMixerImpl> weak_factory_{this};
  bool reentrancy_checker_ = false;
  static constexpr base::TimeDelta kSwitchToUnmixedPlaybackDelay = base::Seconds(1);
};
#include "mixer_retry_methods.inc"

struct Fixture {
  Stats stats;
  std::vector<std::unique_ptr<OutputDeviceMixerImpl::MixTrack>> tracks;
  std::unique_ptr<OutputDeviceMixerImpl> mixer;
  explicit Fixture(bool single = true) : mixer(std::make_unique<OutputDeviceMixerImpl>(stats, single)) {}
  OutputDeviceMixerImpl::MixTrack* Track() {
    auto track = std::make_unique<OutputDeviceMixerImpl::MixTrack>();
    auto* result = track.get();
    tracks.push_back(std::move(track));
    mixer->mix_tracks_.insert(result);
    assert(mixer->OpenStream(result));
    return result;
  }
  void DeleteTrack(OutputDeviceMixerImpl::MixTrack* track) {
    assert(!mixer || !mixer->mix_tracks_.contains(track));
    auto found = std::find_if(tracks.begin(), tracks.end(), [track](const auto& owned) {
      return owned.get() == track;
    });
    assert(found != tracks.end());
    tracks.erase(found);
  }
  ~Fixture() {
    if (mixer && !mixer->device_changed_) {
      while (!mixer->active_tracks_.empty()) mixer->StopStream(*mixer->active_tracks_.begin());
      while (!mixer->listeners_.empty()) mixer->StopListening(*mixer->listeners_.begin());
      while (!mixer->mix_tracks_.empty()) mixer->CloseStream(*mixer->mix_tracks_.begin());
    }
    mixer.reset();
    assert(stats.live == 0 && stats.opens == stats.closes);
    base::Advance(10000);
    assert(base::tasks.empty());
  }
};
}  // namespace audio

int main(int argc, char** argv) {
  assert(argc == 2);
  const bool fixed = std::string(argv[1]) == "fixed";
  int cases = 0;
#if MIXER_RETRY_FIXED
  if (std::string(argv[1]) == "reentrant-stop" || std::string(argv[1]) == "reentrant-close") {
    audio::Fixture f;
    audio::Source source;
    auto* track = f.Track();
    source.on_error = [&] {
      f.mixer->StopStream(track);
      if (std::string(argv[1]) == "reentrant-close") f.mixer->CloseStream(track);
    };
    f.mixer->StartStream(track, &source);
    base::Advance(1550);
    return 0;
  }
#endif
  {
    audio::Fixture f;
    audio::Source source;
    auto* track = f.Track();
    f.mixer->StartStream(track, &source);
    assert(f.stats.attempts == 1);
    assert(source.errors == (fixed ? 0 : 1));
    if (!fixed) {
      base::Advance(10000);
      assert(f.stats.attempts == 1 && source.errors == 1);
      std::cout << "Control: actual single-output mixer fails immediately; no retries\n";
      return 0;
    }
    ++cases;
  }
#if MIXER_RETRY_FIXED
  {
    audio::Fixture f;
    audio::Source a, b;
    auto* first = f.Track();
    auto* second = f.Track();
    auto cleanup = [&] {
      f.mixer->StopStream(first);
      f.mixer->CloseStream(first);
      f.mixer->StopStream(second);
      f.mixer->CloseStream(second);
      f.DeleteTrack(first);
      f.DeleteTrack(second);
      f.mixer.reset();
    };
    // OutputStream::OnError posts its deleter instead of destroying in callback.
    a.on_error = [&] { base::tasks.push_back({base::now, ++base::order, cleanup}); };
    f.mixer->StartStream(first, &a);
    f.mixer->StartStream(second, &b);
    base::Advance(1550);
    assert(a.errors == 1 && b.errors == 1 && !f.mixer);
    base::Advance(10000);
    assert(f.stats.attempts == 5);
    ++cases;
  }
#if !AUDIT_REENTRANCY_CHECKS
  // Release builds omit the upstream reentrancy check. Exercise hostile direct
  // callbacks too, with actual SetSource/ReportError and weak epoch selection.
  for (bool destroy_mixer : {false, true}) {
    audio::Fixture f;
    audio::Source a, b;
    auto* first = f.Track();
    auto* second = f.Track();
    auto cleanup = [&] {
      f.mixer->StopStream(first);
      f.mixer->CloseStream(first);
      f.mixer->StopStream(second);
      f.mixer->CloseStream(second);
      f.DeleteTrack(first);
      f.DeleteTrack(second);
      if (destroy_mixer) f.mixer.reset();
    };
    a.on_error = cleanup;
    b.on_error = cleanup;
    f.mixer->StartStream(first, &a);
    f.mixer->StartStream(second, &b);
    base::Advance(1550);
    assert(a.errors + b.errors == 1);
    base::Advance(10000);
    assert(f.stats.attempts == 5);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source a, b, replacement;
    auto* first = f.Track();
    auto* second = f.Track();
    auto restart = [&] {
      f.mixer->StopStream(first);
      f.mixer->StopStream(second);
      f.stats.available = true;
      f.mixer->StartStream(first, &replacement);
      f.mixer->StartStream(second, &replacement);
    };
    a.on_error = restart;
    b.on_error = restart;
    f.mixer->StartStream(first, &a);
    f.mixer->StartStream(second, &b);
    base::Advance(1550);
    assert(a.errors + b.errors == 1 && !replacement.errors);
    assert(first->in_graph && second->in_graph && f.stats.attempts == 6);
    base::Advance(10000);
    assert(f.stats.attempts == 6);
    ++cases;
  }
#endif
  // Recover at every allowed attempt, preserving both sources and one PCM.
  for (int success = 0; success <= 4; ++success) {
    audio::Fixture f;
    audio::Source a, b;
    auto* first = f.Track();
    auto* second = f.Track();
    f.stats.available = success == 0;
    f.mixer->StartStream(first, &a);
    f.mixer->StartStream(second, &b);
    assert(f.stats.attempts == 1);
    constexpr int delays[] = {50, 150, 450, 900};
    for (int retry = 0; retry < success; ++retry) {
      base::Advance(delays[retry] - 1);
      assert(f.stats.attempts == retry + 1);
      f.stats.available = retry + 1 == success;
      base::Advance(1);
    }
    assert(f.stats.attempts == success + 1 && f.stats.starts == 1);
    assert(first->in_graph && second->in_graph);
    assert(!first->independent_starts && !second->independent_starts);
    assert(!a.errors && !b.errors && f.stats.maximum_live == 1);
    assert(f.mixer->single_join_reported_);
    assert(f.mixer->single_output_open_retry_count_ == 0);
    base::Advance(10000);
    assert(f.stats.attempts == success + 1);
    ++cases;
  }
  for (bool null_factory : {false, true}) {
    audio::Fixture f;
    audio::Source a, b, late;
    audio::Listener listener;
    auto* first = f.Track();
    auto* second = f.Track();
    f.stats.null_factory = null_factory;
    const int64_t start = base::now;
    f.mixer->StartStream(first, &a);
    f.mixer->StartStream(second, &b);
    f.mixer->StartListening(&listener);
    assert(f.stats.attempts == 1 && !a.errors && !b.errors);
    base::Advance(1549);
    assert(f.stats.attempts == 4 && !a.errors && !b.errors);
    base::Advance(1);
    assert(f.stats.attempts == 5 && a.errors == 1 && b.errors == 1);
    assert(f.stats.attempted_at == std::vector<int64_t>({start, start+50, start+200, start+650, start+1550}));
    base::Advance(10000);
    assert(f.stats.attempts == 5 && a.errors == 1 && b.errors == 1);
    auto* third = f.Track();
    f.mixer->StartStream(third, &late);
    assert(f.stats.attempts == 5 && late.errors == 1 && a.errors == 1 && b.errors == 1);
    f.mixer->StopListening(&listener);
    f.mixer->StartListening(&listener);
    assert(f.stats.attempts == 5 && a.errors == 1 && b.errors == 1 && late.errors == 1);
    assert(!f.stats.starts && !first->independent_starts && !second->independent_starts);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source a, b;
    auto* first = f.Track();
    auto* second = f.Track();
    f.mixer->StartStream(first, &a);
    f.mixer->StartStream(second, &b);
    f.mixer->StopStream(first);
    f.mixer->CloseStream(first);
    f.stats.available = true;
    base::Advance(50);
    assert(f.stats.attempts == 2 && second->in_graph && !first->in_graph && !a.errors && !b.errors);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source a, b;
    auto* first = f.Track();
    f.mixer->StartStream(first, &a);
    base::Advance(25);
    f.mixer->StopStream(first);
    f.mixer->CloseStream(first);
    auto* second = f.Track();
    f.mixer->StartStream(second, &b);
    assert(f.stats.attempts == 2);
    f.stats.available = true;
    base::Advance(25);  // The old epoch's task must not reopen the PCM.
    assert(f.stats.attempts == 2);
    base::Advance(25);
    assert(f.stats.attempts == 3 && second->in_graph && !a.errors && !b.errors);
    ++cases;
  }
  for (bool destroy : {false, true}) {
    audio::Fixture f;
    audio::Source source;
    auto* track = f.Track();
    f.mixer->StartStream(track, &source);
    base::Advance(25);
    f.mixer->ProcessDeviceChange();
    f.stats.available = true;
    if (destroy) f.mixer.reset();
    base::Advance(10000);
    assert(f.stats.attempts == 1 && !source.errors && track->device_changes == 1);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source source;
    audio::Listener listener;
    auto* track = f.Track();
    f.mixer->StartStream(track, &source);
    f.mixer->StartListening(&listener);
    f.mixer->StopListening(&listener);
    f.stats.available = true;
    base::Advance(50);
    assert(f.stats.attempts == 2 && track->in_graph && !source.errors);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source source;
    audio::Listener listener;
    auto* track = f.Track();
    f.mixer->StartStream(track, &source);
    f.mixer->StartListening(&listener);
    f.mixer->StopStream(track);
    f.mixer->CloseStream(track);
    f.stats.available = true;
    base::Advance(10000);
    assert(f.stats.attempts == 1 && !source.errors);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source source;
    auto* track = f.Track();
    auto* idle = f.Track();
    f.mixer->StartStream(track, &source);
    f.mixer->CloseStream(idle);
    f.stats.available = true;
    base::Advance(50);
    assert(f.stats.attempts == 2 && track->in_graph && !source.errors);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source source;
    auto* track = f.Track();
    f.mixer->StartStream(track, &source);
    base::Advance(1550);
    assert(source.errors == 1 && f.stats.attempts == 5);
    f.mixer->StopStream(track);
    f.mixer->StartStream(track, &source);
    assert(f.stats.attempts == 6);
    f.stats.available = true;
    base::Advance(50);
    assert(f.stats.attempts == 7 && source.errors == 1 && track->in_graph);
    assert(f.mixer->single_output_open_retry_count_ == 0);
    ++cases;
  }
  {
    audio::Fixture f;
    audio::Source source;
    auto* track = f.Track();
    f.stats.available = true;
    f.mixer->StartStream(track, &source);
    f.mixer->OnMixingGraphError(audio::Source::ErrorType::kUnknown);
    base::Advance(10000);
    assert(source.errors == 1 && f.stats.attempts == 1 && !track->in_graph);
    ++cases;
  }
  {
    audio::Fixture f(false);
    audio::Source source;
    auto* track = f.Track();
    f.mixer->StartStream(track, &source);
    base::Advance(10000);
    assert(track->independent_opens == 1 && track->independent_starts == 1);
    assert(!source.errors && !f.stats.attempts);
    ++cases;
  }
  {
    audio::Fixture f(false);
    audio::Source source;
    audio::Listener listener;
    auto* track = f.Track();
    f.mixer->StartListening(&listener);
    assert(f.stats.attempts == 1);
    f.mixer->StartStream(track, &source);
    base::Advance(10000);
    assert(source.errors == 1 && f.stats.attempts == 2);
    ++cases;
  }
  {
    audio::Fixture f(false);
    audio::Source source;
    audio::Listener listener;
    auto* track = f.Track();
    f.stats.available = true;
    f.mixer->StartListening(&listener);
    f.mixer->StartStream(track, &source);
    f.mixer->StopListening(&listener);
    base::Advance(1000);
    assert(!track->in_graph && track->independent_starts == 1 && !source.errors);
    ++cases;
  }
#endif
  std::cout << "Actual mixer methods: " << cases << " cases; mode=" << argv[1]
            << "; PCM/graph/timer boundaries mocked; no device IO\n";
}

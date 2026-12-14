// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Execute Chromium's actual Start/Stop/WritePacket/error bodies with PCM boundaries
// instrumented. This is not an acoustic or real-device playback test.
#include <algorithm>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <span>
#include <string>
#include <vector>

#define DCHECK_CALLED_ON_VALID_SEQUENCE(...) ((void)0)
#define CHECK(value) assert(value)
#define DCHECK_EQ(a, b) assert((a) == (b))
#define CHECK_EQ(a, b) assert((a) == (b))
#define TRACE_EVENT(...) ((void)0)
struct Log { template <typename T> Log& operator<<(const T&) { return *this; } };
#define LOG(...) Log()
namespace base {
struct DataBuffer {
  size_t size;
  explicit DataBuffer(size_t capacity) : size(capacity) {}
  void set_size(size_t value) { size = value; }
  void FillWithZeroes() {}
};
template <typename T, typename... Args>
auto MakeRefCounted(Args... args) { return std::make_shared<T>(args...); }
template <typename T> using span = std::span<T>;
}
namespace media {
using DataBuffer = base::DataBuffer;
using snd_pcm_sframes_t = long;
constexpr int kPcmRecoverIsSilent = 1, SND_PCM_STATE_PREPARED = 1;
struct AudioSourceCallback {
  enum class ErrorType { kUnknown };
  int errors = 0;
  std::function<void()> on_error;
  void OnError(ErrorType) { ++errors; if (on_error) on_error(); }
};
struct Wrapper {
  int drop_error = 0, prepare_error = 0, drops = 0, prepares = 0;
  int write_error = 0, recover_result = -EIO, writes = 0;
  int PcmDrop(int) { ++drops; return drop_error; }
  int PcmPrepare(int) { ++prepares; return prepare_error; }
  snd_pcm_sframes_t PcmWritei(int, const uint8_t*, snd_pcm_sframes_t frames) {
    ++writes;
    return write_error ? write_error : frames;
  }
  int PcmRecover(int, snd_pcm_sframes_t, int) { return recover_result; }
  int PcmState(int) { return 2; }
  void PcmStart(int) {}
  const char* PcmName(int) { return "default"; }
  const char* StrError(int) { return "injected PCM failure"; }
};
struct Buffer {
  std::vector<uint8_t> bytes;
  void Clear() { bytes.clear(); }
  void Append(const std::shared_ptr<DataBuffer>& data) { bytes.resize(bytes.size() + data->size); }
  size_t forward_bytes() const { return bytes.size(); }
  std::span<const uint8_t> GetCurrentChunk() const { return bytes; }
  void Seek(size_t count) { assert(count <= bytes.size()); bytes.erase(bytes.begin(), bytes.begin() + count); }
};
class AlsaPcmOutputStream {
 public:
  enum InternalState { kIsOpened, kIsPlaying, kIsStopped, kInError };
  Wrapper device;
  Wrapper* wrapper_ = &device;
  int playback_handle_ = 1;
  bool stop_stream_ = false;
  int write_tasks = 0, invalid_transitions = 0;
  size_t bytes_per_output_frame_ = 4;
  Buffer storage;
  Buffer* buffer_ = &storage;
  AudioSourceCallback* source_callback_ = nullptr;
  InternalState current = kIsOpened;
  struct WeakFactory { void InvalidateWeakPtrs() {} } weak_factory_;
  InternalState state() const { return current; }
  InternalState TransitionTo(InternalState next) {
    if (current == kInError) {
      ++invalid_transitions;
      return current;
    }
    return current = next;
  }
  void set_source_callback(AudioSourceCallback* callback) { source_callback_ = callback; }
  snd_pcm_sframes_t GetAvailableFrames() { return 960; }
  int GetCurrentDelay() { return 0; }
  void WritePacket();
  void WriteTask() { ++write_tasks; }
  void Start(AudioSourceCallback*);
  void Stop();
  void RunErrorCallback(int);
};
#include "alsa_output_start.inc"
}

int main(int argc, char** argv) {
  assert(argc == 2);
  const bool fixed = std::string(argv[1]) == "fixed";
  int cases = 0;
  {
    media::AlsaPcmOutputStream stream;
    media::AudioSourceCallback callback;
    stream.current = media::AlsaPcmOutputStream::kInError;
    callback.on_error = [&] { stream.Stop(); };
    stream.Start(&callback);
    assert(callback.errors == (fixed ? 1 : 0));
    assert(stream.invalid_transitions == (fixed ? 0 : 1));
    assert(stream.device.drops == 0 && stream.write_tasks == 0);
    ++cases;
  }
  for (bool prepare : {false, true}) {
    for (int error : {-EIO, -EBUSY, -ENODEV}) {
      media::AlsaPcmOutputStream stream;
      media::AudioSourceCallback callback;
      if (prepare) stream.device.prepare_error = error;
      else stream.device.drop_error = error;
      stream.Start(&callback);
      assert(callback.errors == (fixed ? 1 : 0));
      assert(stream.stop_stream_ && stream.device.writes == 0 && stream.write_tasks == 0);
      assert(stream.device.prepares == (prepare ? 1 : 0));
      stream.Stop();
      stream.Start(&callback);
      assert(callback.errors == (fixed ? 2 : 0));
      assert(stream.device.drops == 1);
      stream.Stop();
      ++cases;
    }
  }
  {
    media::AlsaPcmOutputStream stream;
    media::AudioSourceCallback callback;
    stream.device.write_error = -EIO;
    callback.on_error = [&] { stream.Stop(); };
    stream.Start(&callback);
    assert(callback.errors == (fixed ? 1 : 0));
    assert(stream.write_tasks == (fixed ? 0 : 1));
    stream.Stop();
    assert(stream.source_callback_ == nullptr);
    ++cases;
  }
  for (int recovered : {0, -EAGAIN}) {
    media::AlsaPcmOutputStream stream;
    media::AudioSourceCallback callback;
    stream.device.write_error = -EPIPE;
    stream.device.recover_result = recovered;
    stream.Start(&callback);
    assert(callback.errors == 0 && stream.write_tasks == 1 && !stream.stop_stream_);
    stream.Stop();
    ++cases;
  }
  for (int tolerated : {0, -EAGAIN}) {
    media::AlsaPcmOutputStream stream;
    media::AudioSourceCallback callback;
    stream.device.drop_error = stream.device.prepare_error = tolerated;
    stream.Start(&callback);
    assert(callback.errors == 0 && stream.write_tasks == 1);
    stream.Stop();
    stream.Start(&callback);
    assert(callback.errors == 0 && stream.write_tasks == 2);
    stream.Stop();
    stream.device.prepare_error = -EIO;
    stream.Start(&callback);
    assert(callback.errors == (fixed ? 1 : 0));
    assert(stream.write_tasks == 2);
    stream.Stop();
    ++cases;
  }
  std::cout << "ALSA actual Start/Stop: " << cases
            << " cases; mode=" << argv[1] << "; hardware_mocked=true\n";
}

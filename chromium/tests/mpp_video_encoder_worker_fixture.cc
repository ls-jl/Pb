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
// Actual Worker is injected. Native library, VideoFrame and libyuv are boundaries.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <memory>
#include <mutex>
#include <span>
#include <string>
#include <utility>
#include <vector>
#include "pen_mpp_encoder.h"

struct PenMppEncoder {};
static size_t advertised_capacity=256*1024,reported_bytes=256;
static unsigned capacity_calls,created,destroyed,native_calls,copies;
static bool load_ok=true,create_ok=true;
static uint32_t output_size=sizeof(PenEncodeOutput),output_keyframe=1;
static PenEncodeStatus native_status=PEN_ENCODE_OK;
static PenEncodeConfig requested_rates{};
static PenEncodeStatus rate_status=PEN_ENCODE_OK;
namespace base {
struct FilePath {};
using std::span;
}
template<class T> using scoped_refptr=std::shared_ptr<T>;
namespace gfx {
struct Size { uint32_t width,height;bool operator==(const Size&) const=default; };
struct Rect { Size size() const { return {64,64}; } };
struct ColorSpace {
  enum class RangeID {INVALID,FULL,LIMITED};
};
}
namespace media {
enum {PIXEL_FORMAT_I420,PIXEL_FORMAT_NV12};
struct VideoColorSpace {
  enum class PrimaryID {INVALID,UNSPECIFIED};
  enum class TransferID {INVALID,UNSPECIFIED};
  enum class MatrixID {INVALID,UNSPECIFIED};
  static VideoColorSpace FromGfxColorSpace(gfx::ColorSpace) {return {};}
  PrimaryID primaries() const {return PrimaryID::INVALID;}
  TransferID transfer() const {return TransferID::INVALID;}
  MatrixID matrix() const {return MatrixID::INVALID;}
  gfx::ColorSpace::RangeID range() const {return gfx::ColorSpace::RangeID::LIMITED;}
};
struct VideoFrame {
  int pixel_format=PIXEL_FORMAT_NV12;
  gfx::ColorSpace ColorSpace() const {return {};}
  bool HasDirectCpuAccess() const {return true;}
  gfx::Rect visible_rect() const {return {};}
  int format() const {return pixel_format;}
  int stride(unsigned) const {return 64;}
  const uint8_t* visible_data(unsigned) const {static uint8_t pixel;return &pixel;}
  struct Time {int64_t InMicroseconds() const {return -123456;}};
  Time timestamp() const {return {};}
};
}
static std::weak_ptr<media::VideoFrame> input_owner;
namespace libyuv {
int I420ToNV12(const uint8_t*,int,const uint8_t*,int,const uint8_t*,int,
    uint8_t* y,int ys,uint8_t* uv,int uvs,int w,int h) {
  assert(w==64 && h==64 && ys==w && uvs==w);++copies;
  std::fill_n(y,w*h,35);std::fill_n(uv,w*h/2,128);return 0;
}
int NV12Copy(const uint8_t* y,int ys,const uint8_t* uv,int uvs,
    uint8_t* out,int stride,uint8_t* out_uv,int uv_stride,int w,int h) {
  return I420ToNV12(y,ys,uv,uvs,uv,uvs,out,stride,out_uv,uv_stride,w,h);
}
}
namespace media {
struct Library {
  struct Handle {bool valid=false;bool is_valid() const {return valid;}} handle;
  bool Open(const base::FilePath&) {handle.valid=load_ok;return load_ok;}
  static PenMppEncoder* Create(const PenEncodeConfig*) {
    if(!create_ok)return nullptr;
    ++created;return new PenMppEncoder;
  }
  static size_t Capacity(const PenMppEncoder*) {++capacity_calls;return advertised_capacity;}
  static void Destroy(PenMppEncoder* p) {assert(p);++destroyed;delete p;}
  static PenEncodeStatus Encode(PenMppEncoder*,const PenEncodeInput* input,void* output,
      size_t capacity,PenEncodeOutput* result) {
    assert(input_owner.expired());++native_calls;
    assert(input->size==sizeof(*input) && input->y_bytes==64*64 && input->uv_bytes==64*64/2);
    assert(input->y[0]==35 && input->uv[0]==128 && input->force_keyframe==1);
    assert(input->color_range==1 && capacity==advertised_capacity);
    // A faulty library reports an invalid length but writes only its valid span.
    std::fill_n(static_cast<uint8_t*>(output),std::min(capacity,reported_bytes),0x42);
    *result={output_size,reported_bytes,input->pts_us,output_keyframe};return native_status;
  }
  static PenEncodeStatus Rates(PenMppEncoder*,const PenEncodeConfig* next) {
    requested_rates=*next;return rate_status;
  }
  static const char* Error(PenMppEncoder*) {return "native-failure";}
  decltype(&Create) create=Create;
  decltype(&Capacity) capacity=Capacity;
  decltype(&Destroy) destroy=Destroy;
  decltype(&Encode) encode=Encode;
  decltype(&Rates) rates=Rates;
  decltype(&Error) error=Error;
};
class PenMppVideoEncoder {
 public:
  struct Gate {std::mutex mutex;bool live=true;};
  struct Buffer {int id;std::vector<uint8_t> backing;};
  struct Result {
    Buffer buffer;std::vector<uint8_t> bytes;
    PenEncodeOutput output{sizeof(PenEncodeOutput),0,0,0};
    gfx::ColorSpace color;std::string error;
  };
  struct Initialization {size_t capacity;std::string error;};
  class Worker;
};
// Access only is relaxed so tests can inspect allocation and native ownership.
#define private public
PRODUCTION_WORKER
#undef private
}

static PenEncodeConfig config() {return {sizeof(PenEncodeConfig),64,64,200000,30,30,31,0};}
static void reset() {
  assert(created==destroyed);
  created=destroyed=capacity_calls=native_calls=copies=0;
  advertised_capacity=256*1024;reported_bytes=256;load_ok=create_ok=true;
  output_size=sizeof(PenEncodeOutput);output_keyframe=1;native_status=PEN_ENCODE_OK;
}
static media::PenMppVideoEncoder::Result encode(media::PenMppVideoEncoder::Worker& worker,int format=media::PIXEL_FORMAT_NV12) {
  auto frame=std::make_shared<media::VideoFrame>();frame->pixel_format=format;input_owner=frame;
  return worker.Encode(std::move(frame),true,{9,{11,12,13}});
}
int main(int argc,char** argv) {
  assert(argc==2);
  const std::string which=argv[1];
  if(which=="capacity") {
    for(size_t bad:{size_t{0},size_t{256*1024-1},size_t{4*1024*1024+1},std::numeric_limits<size_t>::max()}) {
      reset();advertised_capacity=bad;
      media::PenMppVideoEncoder::Worker worker({},std::make_shared<media::PenMppVideoEncoder::Gate>());
      const auto result=worker.Initialize(config());
      assert(result.capacity==0 && result.error=="capacity");
      assert(capacity_calls==1 && worker.encoded_.empty() && !worker.encoder_);
      assert(created==1 && destroyed==1 && !native_calls && !copies);
    }
  } else if(which=="rates") {
    media::PenMppVideoEncoder::Worker worker({},std::make_shared<media::PenMppVideoEncoder::Gate>());
    auto initial=config();initial.framerate=15;initial.level=22;
    assert(worker.Initialize(initial).error.empty());
    auto next=initial;next.bitrate=500000;next.peak_bitrate=600000;
    next.framerate=30;next.gop=60;next.level=30;
    assert(worker.Rates(next));
    assert(requested_rates.level==30 && requested_rates.framerate==30 && requested_rates.gop==60);
    assert(worker.config_.level==30 && worker.config_.framerate==30 && worker.config_.gop==60 &&
        worker.config_.bitrate==500000 && worker.config_.peak_bitrate==600000);
    next.level=31;next.framerate=45;rate_status=PEN_ENCODE_FAILED;
    assert(!worker.Rates(next));
    assert(worker.config_.level==30 && worker.config_.framerate==30);
  } else if(which=="output") {
    for(unsigned fault=0;fault<7;++fault) {
      reset();
      {
        media::PenMppVideoEncoder::Worker worker({},std::make_shared<media::PenMppVideoEncoder::Gate>());
        const auto initialized=worker.Initialize(config());assert(initialized.error.empty());
        if(fault==0)reported_bytes=advertised_capacity+1;
        if(fault==1)reported_bytes=std::numeric_limits<size_t>::max();
        if(fault==2)output_size=sizeof(PenEncodeOutput)-1;
        if(fault==3)output_keyframe=2;
        if(fault==4)reported_bytes=0;
        if(fault==5){native_status=PEN_ENCODE_INVALID;reported_bytes=std::numeric_limits<size_t>::max();}
        if(fault==6){native_status=PEN_ENCODE_FAILED;reported_bytes=std::numeric_limits<size_t>::max();}
        const auto result=encode(worker);
        assert(!result.error.empty() && result.bytes.empty());
        assert(result.buffer.id==9 && result.buffer.backing==std::vector<uint8_t>({11,12,13}));
        assert(native_calls==1 && copies==1);
        assert(result.error==(fault<4?"output-bounds":fault==4?"empty-output":fault==5?"invalid-native-input":"native-failure"));
      }
      assert(created==destroyed);
    }
  } else {
    assert(which=="valid");
    for(size_t capacity:{size_t{256*1024},size_t{4*1024*1024}})
      for(size_t bytes:{size_t{1},capacity-1,capacity})
        for(int format:{media::PIXEL_FORMAT_I420,media::PIXEL_FORMAT_NV12}) {
          reset();advertised_capacity=capacity;reported_bytes=bytes;
          {
            auto gate=std::make_shared<media::PenMppVideoEncoder::Gate>();
            media::PenMppVideoEncoder::Worker worker({},gate);
            const auto initialized=worker.Initialize(config());
            assert(initialized.error.empty() && initialized.capacity==capacity && capacity_calls>=1 && capacity_calls<=2);
            const auto result=encode(worker,format);
            assert(result.error.empty() && result.bytes==std::vector<uint8_t>(bytes,0x42));
            assert(result.output.pts_us==-123456 && result.output.keyframe==1);
            assert(native_calls==1 && copies==1);
            gate->live=false;
            const auto cancelled=encode(worker,format);
            assert(cancelled.error=="cancelled" && cancelled.bytes.empty() && native_calls==1 && copies==1);
          }
          assert(created==destroyed);
        }
    for(unsigned fault=0;fault<2;++fault) {
      reset();load_ok=fault!=0;create_ok=fault!=1;
      media::PenMppVideoEncoder::Worker worker({},std::make_shared<media::PenMppVideoEncoder::Gate>());
      const auto result=worker.Initialize(config());
      assert(result.capacity==0 && result.error==(fault==0?"load":"create"));
      assert(!capacity_calls && worker.encoded_.empty());
    }
  }
  assert(created==destroyed);
  std::printf("Actual MPP encoder Worker %s: native/Chromium/libyuv boundaries mocked; passed\n",argv[1]);
}

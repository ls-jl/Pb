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
// Fault injection links the real production encoder against the pinned MPP ABI.
#include "../encoder/pen_mpp_encoder_limits.h"
#include <mpp_buffer.h>
#include <mpp_frame.h>
#include <mpp_packet.h>
#include <mpp_meta.h>
#include <rk_mpi.h>
#include <rk_venc_cfg.h>
#include <cassert>
#include <cstring>
#include <map>
#include <string>
#include <vector>

namespace {
enum Fault { None,Init,Config,Buffer,Frame,Packet,Meta,ColorConfig,SyncInStart,SyncInEnd,
  Submit,Receive,OutputTimeout,Owner,Range,Pts,Partition,Nal,Headers,Idr,SyncOutStart,SyncOutEnd,Rates,Level,LevelIdr };
Fault fault=None;
struct BufferState { std::vector<uint8_t> bytes; bool synced=false; };
struct PacketState { BufferState* buffer; void* pos=nullptr; size_t size=0; int64_t pts=0; };
struct FrameState { BufferState* buffer=nullptr; PacketState* packet=nullptr; int64_t pts=0; };
struct Context { FrameState* frame=nullptr; PacketState* packet=nullptr; bool idr=false; unsigned count=0; };
int contexts=0,groups=0,buffers=0,frames=0,packets=0,configs=0,submissions=0,gets=0;
std::map<std::string,int> settings;
std::map<std::string,int> applied;
unsigned applies=0;
MPP_RET Put(MppCtx context,MppFrame frame) {
  ++submissions; auto& c=*static_cast<Context*>(context); c.frame=static_cast<FrameState*>(frame);
  assert(c.frame->buffer && c.frame->packet);
  c.packet=c.frame->packet; c.frame->packet=nullptr;
  assert(!c.frame->buffer->synced);
  return fault==Submit ? MPP_ERR_TIMEOUT : MPP_OK;
}
MPP_RET Get(MppCtx context,MppPacket* output) {
  ++gets; auto& c=*static_cast<Context*>(context); auto* frame=c.frame; assert(frame);
  if (fault==Receive) return MPP_ERR_VPUHW;
  if (fault==OutputTimeout) { *output=nullptr; return MPP_OK; }
  auto* packet=c.packet;
  if (fault==Owner) { packet=new PacketState{packet->buffer}; ++packets; }
  const bool key=(c.count++==0 || c.idr) && fault!=Idr; c.idr=false;
  const uint8_t p[]={0,0,0,1,0x41,0x80};
  const uint8_t idr[]={0,0,0,1,0x67,0x42,0,0,1,0x68,0x12,0,0,1,0x65,0x80};
  const auto* bytes=key ? idr : p; const auto size=key ? sizeof(idr) : sizeof(p);
  std::memcpy(packet->buffer->bytes.data(),bytes,size);
  packet->pos=packet->buffer->bytes.data(); packet->size=size; packet->pts=frame->pts;
  if (fault==Range) packet->size=packet->buffer->bytes.size()+1;
  if (fault==Pts) ++packet->pts;
  if (fault==Nal) packet->buffer->bytes[4]=0xe7;
  if (fault==Headers) packet->buffer->bytes[4]=0x65;
  *output=packet;
  return MPP_OK;
}
MPP_RET Control(MppCtx context,MpiCmd cmd,MppParam param) {
  if (cmd==MPP_SET_INPUT_TIMEOUT) assert(*static_cast<RK_S64*>(param)>0);
  if (cmd==MPP_SET_OUTPUT_TIMEOUT) assert(*static_cast<RK_S64*>(param)==0);
  if (cmd==MPP_ENC_SET_IDR_FRAME) {
    if(fault==LevelIdr)return MPP_ERR_VALUE;
    static_cast<Context*>(context)->idr=true;
  }
  if(cmd==MPP_ENC_SET_CFG) {
    ++applies;
    if(fault==Rates)return MPP_ERR_VALUE;
    applied=settings;
  }
  return MPP_OK;
}
MppApi api{};
void Empty() { assert(!contexts&&!groups&&!buffers&&!frames&&!packets&&!configs); }
PenEncodeConfig Configuration() { return {sizeof(PenEncodeConfig),64,64,200000,30,30,31,0}; }
}
extern "C" {
MPP_RET mpp_create(MppCtx* c,MppApi** a) {
  api.control=Control; api.encode_put_frame=Put; api.encode_get_packet=Get;
  *c=new Context; *a=&api; ++contexts; return MPP_OK;
}
MPP_RET mpp_init(MppCtx,MppCtxType type,MppCodingType codec) {
  assert(type==MPP_CTX_ENC && codec==MPP_VIDEO_CodingAVC);
  return fault==Init ? MPP_ERR_INIT : MPP_OK;
}
MPP_RET mpp_destroy(MppCtx c) {
  auto* ctx=static_cast<Context*>(c);
  // Even rejected post-enqueue submissions must retain their complete job.
  if (ctx->frame) assert(frames && packets && buffers==2 && ctx->frame->buffer && ctx->packet);
  delete ctx; --contexts; return MPP_OK;
}
MPP_RET mpp_enc_cfg_init(MppEncCfg* c) { *c=new int(1); ++configs; return MPP_OK; }
MPP_RET mpp_enc_cfg_deinit(MppEncCfg c) { delete static_cast<int*>(c); --configs; return MPP_OK; }
MPP_RET mpp_enc_cfg_set_s32(MppEncCfg,const char* name,RK_S32 value) {
  settings[name]=value;
  return fault==Config || (fault==ColorConfig && !std::strcmp(name,"prep:range")) ||
      (fault==Level && !std::strcmp(name,"h264:level")) ? MPP_ERR_VALUE : MPP_OK;
}
MPP_RET mpp_buffer_group_get(MppBufferGroup* g,MppBufferType type,MppBufferMode mode,const char*,const char*) {
  assert(type==MPP_BUFFER_TYPE_DRM && mode==MPP_BUFFER_INTERNAL); *g=new int(1); ++groups; return MPP_OK;
}
MPP_RET mpp_buffer_group_put(MppBufferGroup g) { assert(!contexts); delete static_cast<int*>(g); --groups; return MPP_OK; }
MPP_RET mpp_buffer_get_with_tag(MppBufferGroup,MppBuffer* b,size_t size,const char*,const char*) {
  *b=new BufferState{std::vector<uint8_t>(size),false}; ++buffers;
  return fault==Buffer ? MPP_ERR_MALLOC : MPP_OK;
}
MPP_RET mpp_buffer_put_with_caller(MppBuffer b,const char*) { assert(!contexts); delete static_cast<BufferState*>(b); --buffers; return MPP_OK; }
void* mpp_buffer_get_ptr_with_caller(MppBuffer b,const char*) { return static_cast<BufferState*>(b)->bytes.data(); }
size_t mpp_buffer_get_size_with_caller(MppBuffer b,const char*) { return static_cast<BufferState*>(b)->bytes.size(); }
MPP_RET mpp_buffer_sync_begin_f(MppBuffer b,RK_S32 ro,const char*) {
  auto& buffer=*static_cast<BufferState*>(b); assert(!buffer.synced);
  if (fault==(ro ? SyncOutStart : SyncInStart)) return MPP_ERR_VPUHW;
  buffer.synced=true; return MPP_OK;
}
MPP_RET mpp_buffer_sync_end_f(MppBuffer b,RK_S32 ro,const char*) {
  auto& buffer=*static_cast<BufferState*>(b); assert(buffer.synced); buffer.synced=false;
  return fault==(ro ? SyncOutEnd : SyncInEnd) ? MPP_ERR_VPUHW : MPP_OK;
}
MPP_RET mpp_frame_init(MppFrame* f) { *f=new FrameState; ++frames; return fault==Frame ? MPP_ERR_MALLOC : MPP_OK; }
MPP_RET mpp_frame_deinit(MppFrame* f) { assert(!contexts); delete static_cast<FrameState*>(*f); *f=nullptr; --frames; return MPP_OK; }
void mpp_frame_set_width(MppFrame,RK_U32) {}
void mpp_frame_set_height(MppFrame,RK_U32) {}
void mpp_frame_set_hor_stride(MppFrame,RK_U32) {}
void mpp_frame_set_ver_stride(MppFrame,RK_U32) {}
void mpp_frame_set_fmt(MppFrame,MppFrameFormat format) { assert(format==MPP_FMT_YUV420SP); }
void mpp_frame_set_buffer(MppFrame f,MppBuffer b) { static_cast<FrameState*>(f)->buffer=static_cast<BufferState*>(b); }
void mpp_frame_set_pts(MppFrame f,RK_S64 pts) { static_cast<FrameState*>(f)->pts=pts; }
void mpp_frame_set_eos(MppFrame,RK_U32 eos) { assert(!eos); }
MppMeta mpp_frame_get_meta(const MppFrame f) { return f; }
MPP_RET mpp_meta_set_packet(MppMeta f,MppMetaKey key,MppPacket p) {
  assert(key==KEY_OUTPUT_PACKET); static_cast<FrameState*>(f)->packet=static_cast<PacketState*>(p);
  return fault==Meta ? MPP_ERR_VALUE : MPP_OK;
}
MPP_RET mpp_packet_init_with_buffer(MppPacket* p,MppBuffer b) {
  *p=new PacketState{static_cast<BufferState*>(b)}; ++packets;
  return fault==Packet ? MPP_ERR_MALLOC : MPP_OK;
}
MPP_RET mpp_packet_deinit(MppPacket* p) { assert(!contexts); delete static_cast<PacketState*>(*p); *p=nullptr; --packets; return MPP_OK; }
void mpp_packet_set_pos(MppPacket p,void* pos) { static_cast<PacketState*>(p)->pos=pos; }
void mpp_packet_set_length(MppPacket p,size_t size) { static_cast<PacketState*>(p)->size=size; }
void mpp_packet_set_flag(MppPacket,RK_U32) {}
void* mpp_packet_get_pos(const MppPacket p) { return static_cast<PacketState*>(p)->pos; }
size_t mpp_packet_get_length(const MppPacket p) { return static_cast<PacketState*>(p)->size; }
RK_S64 mpp_packet_get_pts(const MppPacket p) { return static_cast<PacketState*>(p)->pts; }
RK_U32 mpp_packet_is_partition(const MppPacket) { return fault==Partition; }
}

int main() {
  auto config=Configuration();
  auto long_gop=config;long_gop.gop=10000;assert(pen::EncoderConfig(&long_gop));
  long_gop.gop=65536;assert(!pen::EncoderConfig(&long_gop));
  assert(pen_mpp_encoder_abi_version()==2);
  assert(!pen_mpp_encoder_create(nullptr));
  for (auto invalid : {PenEncodeConfig{},PenEncodeConfig{sizeof(config),0,64,200000,30,30,31,0},
      PenEncodeConfig{sizeof(config),65,64,200000,30,30,31,0},
      PenEncodeConfig{sizeof(config),64,64,0,30,30,31,0},
      PenEncodeConfig{sizeof(config),64,64,200000,30,30,99,0},
      PenEncodeConfig{sizeof(config),64,64,200000,30,30,31,100000}}) assert(!pen_mpp_encoder_create(&invalid));
  std::vector<uint8_t> y(64*64,88),uv(64*32,128),out(pen::EncoderCapacity(config));
  PenEncodeInput input{sizeof(input),y.data(),y.size(),64,uv.data(),uv.size(),64,123456,0,1,6,6,6};
  for (auto item : {None,Init,Config,Buffer,Frame,Packet,Meta,ColorConfig,SyncInStart,SyncInEnd,
      Submit,Receive,OutputTimeout,Owner,Range,Pts,Partition,Nal,Headers,Idr,SyncOutStart,SyncOutEnd}) {
    fault=item; const auto old_puts=submissions; auto* encoder=pen_mpp_encoder_create(&config);
    if (item>=Init && item<=Packet) { assert(!encoder); Empty(); continue; }
    assert(encoder); assert(pen_mpp_encoder_capacity(encoder)==out.size());
    input.force_keyframe=1;
    PenEncodeOutput result{sizeof(result),0,0,0};
    auto status=pen_mpp_encoder_encode(encoder,&input,out.data(),out.size(),&result);
    if (item==None) {
      assert(status==PEN_ENCODE_OK && result.keyframe && result.pts_us==input.pts_us && result.bytes);
      input.force_keyframe=0; input.pts_us+=33333;
      assert(pen_mpp_encoder_encode(encoder,&input,out.data(),out.size(),&result)==PEN_ENCODE_OK && !result.keyframe);
      assert(settings["prep:range"]==1 && settings["prep:colorprim"]==6 && settings["prep:colorspace"]==6);
      input.color_range=2; input.color_primaries=1; input.color_transfer=1; input.color_matrix=1;
      assert(pen_mpp_encoder_encode(encoder,&input,out.data(),out.size(),&result)==PEN_ENCODE_OK && result.keyframe);
      assert(settings["prep:range"]==2 && settings["prep:colorprim"]==1 && settings["prep:colorspace"]==1);
      auto next=config;next.bitrate=400000;next.framerate=20;
      assert(pen_mpp_encoder_rates(encoder,&next)==PEN_ENCODE_OK && applied["rc:fps_in_num"]==20);
      next.bitrate=0;assert(pen_mpp_encoder_rates(encoder,&next)==PEN_ENCODE_INVALID);
      next.bitrate=400000;next.peak_bitrate=800000;
      assert(pen_mpp_encoder_rates(encoder,&next)==PEN_ENCODE_INVALID);
      auto invalid=input; invalid.y_bytes=0;
      auto calls=submissions;
      assert(pen_mpp_encoder_encode(encoder,&invalid,out.data(),out.size(),&result)==PEN_ENCODE_INVALID && submissions==calls);
      assert(pen_mpp_encoder_encode(encoder,&input,out.data(),1,&result)==PEN_ENCODE_INVALID && submissions==calls);
      fault=Rates;
      next=config;next.bitrate=500000;next.framerate=25;
      assert(pen_mpp_encoder_rates(encoder,&next)==PEN_ENCODE_FAILED);
      assert(pen_mpp_encoder_encode(encoder,&input,out.data(),out.size(),&result)==PEN_ENCODE_FAILED && submissions==calls);
    } else {
      assert(status==PEN_ENCODE_FAILED && !result.bytes);
      auto calls=submissions;
      assert(pen_mpp_encoder_encode(encoder,&input,out.data(),out.size(),&result)==PEN_ENCODE_FAILED && submissions==calls);
      assert(std::strlen(pen_mpp_encoder_error(encoder))>0);
      assert(submissions<=old_puts+1);
    }
    pen_mpp_encoder_destroy(encoder); Empty();
  }
  assert(gets);
  // Actual adapter: MPP's size-only SPS promotion cannot fix 15 -> 30 fps.
  for(auto injected:{None,Level,Rates,LevelIdr}) {
    fault=None;
    PenEncodeConfig initial{sizeof(initial),640,480,500000,15,30,22,0};
    auto* encoder=pen_mpp_encoder_create(&initial);assert(encoder);
    assert(applied["h264:level"]==22 && applied["rc:fps_out_num"]==15);
    auto next=initial;next.framerate=30;next.gop=60;
    const auto before=applies;
    assert(pen_mpp_encoder_rates(encoder,&next)==PEN_ENCODE_INVALID && applies==before);
    assert(applied["h264:level"]==22 && applied["rc:fps_out_num"]==15);
    next.level=30;fault=injected;
    const auto status=pen_mpp_encoder_rates(encoder,&next);
    if(injected==None) {
      assert(status==PEN_ENCODE_OK && applied["h264:level"]==30 &&
          applied["rc:fps_in_num"]==30 && applied["rc:fps_out_num"]==30 &&
          applied["rc:gop"]==60 && applied["rc:bps_target"]==500000);
    } else {
      assert(status==PEN_ENCODE_FAILED);
      fault=None;assert(pen_mpp_encoder_rates(encoder,&next)==PEN_ENCODE_FAILED);
    }
    pen_mpp_encoder_destroy(encoder);Empty();
  }
}

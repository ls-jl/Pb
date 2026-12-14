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
// Original adapter using only Rockchip's public Apache/MIT MPP API.
#include "pen_mpp_encoder_limits.h"
#include "pen_mpp_encoder_annexb.h"
#include <mpp_buffer.h>
#include <mpp_frame.h>
#include <mpp_packet.h>
#include <mpp_meta.h>
#include <rk_mpi.h>
#include <rk_venc_cfg.h>
#include <rk_venc_rc.h>
#include <chrono>
#include <cstring>
#include <new>
#include <thread>

struct PenMppEncoder {
  PenEncodeConfig config{};
  MppCtx context=nullptr;
  MppApi* api=nullptr;
  MppEncCfg cfg=nullptr;
  MppBufferGroup group=nullptr;
  MppBuffer input=nullptr, output=nullptr;
  MppFrame frame=nullptr;
  MppPacket packet=nullptr, unexpected=nullptr;
  uint32_t stride=0, rows=0;
  size_t capacity=0;
  bool failed=false;
  uint32_t range=~0u,primaries=~0u,transfer=~0u,matrix=~0u;
  const char* error="";
  ~PenMppEncoder() {
    // Even after an ambiguous timeout, no source/output is freed before MPP
    // has stopped all users. Retaining one poisoned job is bounded.
    if (context) mpp_destroy(context);
    if (frame) mpp_frame_deinit(&frame);
    if (unexpected && unexpected!=packet) mpp_packet_deinit(&unexpected);
    if (packet) mpp_packet_deinit(&packet);
    if (input) mpp_buffer_put(input);
    if (output) mpp_buffer_put(output);
    if (group) mpp_buffer_group_put(group);
    if (cfg) mpp_enc_cfg_deinit(cfg);
  }
  bool Check(MPP_RET result,const char* reason) {
    if (result==MPP_OK) return true;
    failed=true; error=reason; return false;
  }
  bool Set(const char* key,RK_S32 value) {
    return Check(mpp_enc_cfg_set_s32(cfg,key,value),key);
  }
  bool Rates(const PenEncodeConfig& next) {
    const auto bitrate=next.bitrate,fps=next.framerate,peak=next.peak_bitrate;
    return Set("h264:level",next.level) && Set("rc:gop",next.gop) &&
        Set("rc:fps_in_num",fps) && Set("rc:fps_out_num",fps) &&
        Set("rc:bps_target",bitrate) && Set("rc:bps_min",peak ? bitrate/16 : bitrate*3/4) &&
        Set("rc:bps_max",peak ? peak : bitrate*5/4) &&
        Check(api->control(context,MPP_ENC_SET_CFG,cfg),"apply-rates");
  }
};

extern "C" uint32_t pen_mpp_encoder_abi_version(void) { return 2; }
extern "C" PenMppEncoder* pen_mpp_encoder_create(const PenEncodeConfig* config) {
  if (!pen::EncoderConfig(config)) return nullptr;
  auto* e=new(std::nothrow) PenMppEncoder;
  if (!e) return nullptr;
  e->config=*config;
  e->stride=(config->width+15)&~15u; e->rows=(config->height+15)&~15u;
  e->capacity=pen::EncoderCapacity(*config);
  auto initialize=[&] {
    if (!e->Check(mpp_create(&e->context,&e->api),"create") || !e->api ||
        !e->api->control || !e->api->encode_put_frame || !e->api->encode_get_packet ||
        !e->Check(mpp_init(e->context,MPP_CTX_ENC,MPP_VIDEO_CodingAVC),"init")) return false;
    // A positive timeout uses the normal task API. Zero selects another API;
    // do not resubmit a frame after a post-enqueue timeout.
    RK_S64 input_timeout=1000,output_timeout=0;
    if (!e->Check(e->api->control(e->context,MPP_SET_INPUT_TIMEOUT,&input_timeout),"input-timeout") ||
        !e->Check(e->api->control(e->context,MPP_SET_OUTPUT_TIMEOUT,&output_timeout),"output-timeout") ||
        !e->Check(mpp_enc_cfg_init(&e->cfg),"config-create") ||
        !e->Check(e->api->control(e->context,MPP_ENC_GET_CFG,e->cfg),"config-get")) return false;
    if (!e->Set("prep:width",config->width) || !e->Set("prep:height",config->height) ||
        !e->Set("prep:hor_stride",e->stride) || !e->Set("prep:ver_stride",e->rows) ||
        !e->Set("prep:format",MPP_FMT_YUV420SP) || !e->Set("codec:type",MPP_VIDEO_CodingAVC) ||
        !e->Set("h264:profile",66) || !e->Set("h264:level",config->level) ||
        !e->Set("h264:cabac_en",0) || !e->Set("h264:trans8x8",0) ||
        !e->Set("rc:mode",config->peak_bitrate ? MPP_ENC_RC_MODE_VBR : MPP_ENC_RC_MODE_CBR) || !e->Set("rc:gop",config->gop) ||
        !e->Set("rc:fps_in_denom",1) || !e->Set("rc:fps_out_denom",1) ||
        !e->Set("rc:fps_in_flex",0) || !e->Set("rc:fps_out_flex",0) ||
        !e->Set("rc:qp_init",26) || !e->Set("rc:qp_min",10) || !e->Set("rc:qp_max",48) ||
        !e->Set("rc:qp_min_i",10) || !e->Set("rc:qp_max_i",48) ||
        !e->Set("split:mode",0) || !e->Rates(*config)) return false;
    MppEncHeaderMode header=MPP_ENC_HEADER_MODE_EACH_IDR;
    if (!e->Check(e->api->control(e->context,MPP_ENC_SET_HEADER_MODE,&header),"header-mode") ||
        !e->Check(mpp_buffer_group_get_internal(&e->group,MPP_BUFFER_TYPE_DRM),"buffer-group") ||
        !e->Check(mpp_buffer_get(e->group,&e->input,size_t{e->stride}*e->rows*3/2),"input-buffer") ||
        !e->Check(mpp_buffer_get(e->group,&e->output,e->capacity),"output-buffer") ||
        !e->Check(mpp_frame_init(&e->frame),"frame") ||
        !e->Check(mpp_packet_init_with_buffer(&e->packet,e->output),"packet")) return false;
    mpp_frame_set_width(e->frame,config->width); mpp_frame_set_height(e->frame,config->height);
    mpp_frame_set_hor_stride(e->frame,e->stride); mpp_frame_set_ver_stride(e->frame,e->rows);
    mpp_frame_set_fmt(e->frame,MPP_FMT_YUV420SP); mpp_frame_set_buffer(e->frame,e->input);
    return true;
  };
  if (!initialize()) { delete e; return nullptr; }
  return e;
}
extern "C" size_t pen_mpp_encoder_capacity(const PenMppEncoder* e) {
  return e ? e->capacity : 0;
}
extern "C" PenEncodeStatus pen_mpp_encoder_rates(PenMppEncoder* e,const PenEncodeConfig* next) {
  if (!e || e->failed) return PEN_ENCODE_FAILED;
  if (!pen::EncoderConfig(next) || next->width!=e->config.width || next->height!=e->config.height ||
      bool(next->peak_bitrate)!=bool(e->config.peak_bitrate)) return PEN_ENCODE_INVALID;
  const bool level_changed=next->level!=e->config.level;
  if (!e->Rates(*next) || (level_changed &&
      !e->Check(e->api->control(e->context,MPP_ENC_SET_IDR_FRAME,nullptr),"level-idr"))) return PEN_ENCODE_FAILED;
  e->config=*next;
  return PEN_ENCODE_OK;
}
extern "C" PenEncodeStatus pen_mpp_encoder_encode(PenMppEncoder* e,
    const PenEncodeInput* in,void* output,size_t capacity,PenEncodeOutput* result) {
  if (!e || e->failed) return PEN_ENCODE_FAILED;
  if (!pen::EncoderInput(e->config,in) || !output || capacity<e->capacity ||
      !result || result->size!=sizeof(*result)) return PEN_ENCODE_INVALID;
  *result={sizeof(*result),0,0,0};
  auto fail=[&](const char* reason) { e->failed=true; e->error=reason; return PEN_ENCODE_FAILED; };
  if (in->color_range!=e->range || in->color_primaries!=e->primaries ||
      in->color_transfer!=e->transfer || in->color_matrix!=e->matrix) {
    if (!e->Set("prep:range",in->color_range) || !e->Set("prep:range_out",in->color_range) ||
        !e->Set("prep:colorprim",in->color_primaries) ||
        !e->Set("prep:colortrc",in->color_transfer) || !e->Set("prep:colorspace",in->color_matrix) ||
        !e->Check(e->api->control(e->context,MPP_ENC_SET_CFG,e->cfg),"apply-color") ||
        !e->Check(e->api->control(e->context,MPP_ENC_SET_IDR_FRAME,nullptr),"color-idr")) return PEN_ENCODE_FAILED;
    e->range=in->color_range; e->primaries=in->color_primaries;
    e->transfer=in->color_transfer; e->matrix=in->color_matrix;
  }
  auto* base=static_cast<uint8_t*>(mpp_buffer_get_ptr(e->input));
  const size_t plane=size_t{e->stride}*e->rows;
  if (!base || mpp_buffer_get_size(e->input)<plane+plane/2) return fail("input-map");
  if (!e->Check(mpp_buffer_sync_begin(e->input),"input-sync-start")) return PEN_ENCODE_FAILED;
  std::memset(base,16,plane); std::memset(base+plane,128,plane/2);
  for (uint32_t y=0;y<e->config.height;++y)
    std::memcpy(base+size_t{y}*e->stride,in->y+size_t{y}*in->y_stride,e->config.width);
  for (uint32_t y=0;y<e->config.height/2;++y)
    std::memcpy(base+plane+size_t{y}*e->stride,in->uv+size_t{y}*in->uv_stride,e->config.width);
  if (!e->Check(mpp_buffer_sync_end(e->input),"input-sync-end")) return PEN_ENCODE_FAILED;
  if (in->force_keyframe && !e->Check(e->api->control(e->context,MPP_ENC_SET_IDR_FRAME,nullptr),"force-idr"))
    return PEN_ENCODE_FAILED;
  mpp_frame_set_pts(e->frame,in->pts_us); mpp_frame_set_eos(e->frame,0);
  mpp_packet_set_pos(e->packet,mpp_buffer_get_ptr(e->output));
  mpp_packet_set_length(e->packet,0); mpp_packet_set_flag(e->packet,0);
  // MPP consumes metadata when retrieving it; a reused frame must publish its
  // caller-owned output packet again for every submission.
  if (!e->Check(mpp_meta_set_packet(mpp_frame_get_meta(e->frame),KEY_OUTPUT_PACKET,e->packet),"packet-meta"))
    return PEN_ENCODE_FAILED;
  if (!e->Check(e->api->encode_put_frame(e->context,e->frame),"submit")) return PEN_ENCODE_FAILED;
  MppPacket packet=nullptr;
  const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(2);
  while (!packet) {
    if (!e->Check(e->api->encode_get_packet(e->context,&packet),"receive")) {
      e->unexpected=packet; return PEN_ENCODE_FAILED;
    }
    if (!packet) {
      if (std::chrono::steady_clock::now()>=deadline) return fail("output-timeout");
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
  }
  if (packet!=e->packet) { e->unexpected=packet; return fail("packet-owner"); }
  const auto length=mpp_packet_get_length(packet);
  auto* bytes=static_cast<const uint8_t*>(mpp_packet_get_pos(packet));
  const auto origin=reinterpret_cast<uintptr_t>(mpp_buffer_get_ptr(e->output));
  const auto start=reinterpret_cast<uintptr_t>(bytes);
  const auto available=mpp_buffer_get_size(e->output);
  if (!origin || !bytes || start<origin || start-origin>available || !length ||
      length>available-(start-origin) || length>capacity || mpp_packet_is_partition(packet) ||
      mpp_packet_get_pts(packet)!=in->pts_us) return fail("packet-range-or-metadata");
  if (!e->Check(mpp_buffer_sync_ro_begin(e->output),"output-sync-start")) return PEN_ENCODE_FAILED;
  const auto nals=pen::EncoderAnnexB(bytes,length);
  const bool complete=nals.valid && (!nals.idr || nals.headers==3) && (!in->force_keyframe || nals.idr);
  if (complete) std::memcpy(output,bytes,length);
  const bool synchronized=e->Check(mpp_buffer_sync_ro_end(e->output),"output-sync-end");
  if (!synchronized) return PEN_ENCODE_FAILED;
  if (!complete) return fail("packet-incomplete-or-keyframe");
  *result={sizeof(*result),length,in->pts_us,nals.idr ? 1u : 0u};
  return PEN_ENCODE_OK;
}
extern "C" const char* pen_mpp_encoder_error(const PenMppEncoder* e) {
  return e ? e->error : "no encoder";
}
extern "C" void pen_mpp_encoder_destroy(PenMppEncoder* e) { delete e; }

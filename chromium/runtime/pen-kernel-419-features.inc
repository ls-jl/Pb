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
// Measured field/callback accesses for the legacy allocator, not board identities.
static constexpr Check legacyHeap[]={
  {"__mutex_init",0x1c,0xf800841f},{"__mutex_init",0x28,0x9100a260},
  {"__mutex_init",0x2c,0xf9001660},{"__mutex_init",0x30,0xf9001a60},
  {"__mutex_init",0x34,0xb900227f},
  {"arch_setup_dma_ops",0x24,0xf9416c00},{"arch_setup_dma_ops",0x3c,0xf9016e60},
  {"arch_setup_dma_ops",0x48,0x390ce264},{"get_device",0x8,0x91004000},
  {"dma_buf_export",0x1c,0xf9401417},{"dma_buf_export",0x2c,0xf9401aa0},
  {"dma_buf_export",0x34,0xf9400aa0},{"dma_buf_export",0x3c,0xf9400801},
  {"dma_buf_export",0x44,0xf9400c01},{"dma_buf_export",0x4c,0xf9401001},
  {"dma_buf_export",0x54,0xf9402c01},{"dma_buf_export",0x5c,0xf9403400},
  {"dma_buf_export",0xac,0xf9005e60},{"dma_buf_export",0xbc,0xf9001260},
  {"dma_buf_export",0xcc,0xf9000260},{"dma_buf_export",0xdc,0xf9005260},
  {"dma_buf_export",0x138,0xf9006277},
  {"dma_buf_mmap_internal",0x1c,0xf9404c23},{"dma_buf_mmap_internal",0x3c,0xf9401002},
  {"dma_buf_mmap_internal",0x40,0xf9403442},
  {"dma_buf_begin_cpu_access",0x30,0xf9401002},{"dma_buf_begin_cpu_access",0x3c,0xf9401442},
  {"dma_buf_begin_cpu_access",0x4c,0xf9406260},
  {"dma_buf_begin_cpu_access_partial",0x30,0xf9401004},{"dma_buf_begin_cpu_access_partial",0x3c,0xf9401c84},
  {"dma_buf_end_cpu_access",0x28,0xf9401260},{"dma_buf_end_cpu_access",0x2c,0xf9402002},
  {"dma_buf_end_cpu_access_partial",0x34,0xf9401260},{"dma_buf_end_cpu_access_partial",0x38,0xf9402804},
  {"dma_buf_map_attachment",0x44,0xf9401000},{"dma_buf_map_attachment",0x4c,0xf9400802},
  {"dma_buf_unmap_attachment",0x50,0xf9401000},{"dma_buf_unmap_attachment",0x5c,0xf9400c03},
  {"dma_buf_vmap",0x38,0xf9401280},{"dma_buf_vmap",0x3c,0xf9403801},
  {"dma_buf_vmap",0x80,0xf9003693},{"dma_buf_vmap",0x84,0xb9006280},
  {"dma_buf_vunmap",0x70,0xf9401260},{"dma_buf_vunmap",0x74,0xf9403c02},
  {"dma_buf_release",0x94,0xf9401260},{"dma_buf_release",0x98,0xf9401001},
  {"misc_register",0x28,0xf9000c14},{"misc_register",0x2c,0xf9001014},
  {"misc_register",0xb4,0xf9400666},{"misc_register",0xc0,0xf9401661},
  {"misc_register",0xc4,0xf9401e64},{"misc_register",0xd8,0xf9001a60}
};
for(const auto& c:legacyHeap)if(!Word(c.function,c.offset,c.instruction,why))return false;

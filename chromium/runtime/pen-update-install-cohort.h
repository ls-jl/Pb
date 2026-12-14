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
#ifndef PEN_UPDATE_INSTALL_COHORT_H_
#define PEN_UPDATE_INSTALL_COHORT_H_
#include "pen-update-install.h"

namespace pen_update {
// Intentionally no accepted hardware cohort yet. Replace ONLY with reviewed,
// source-qualified acceptance binding framework/CLI/hardware SHA-256, exact
// package root, owned module names and the four proven A/B/reader properties.
// Never obtain these fields from job JSON, JS, environment or a device marker.
inline Cohort CompiledCohort() { return {}; }
// Deliberately independent from the retained-framework A/B contract. This can
// qualify only after its reader, data-preservation and serialization evidence
// is reviewed. Every /proc reference, including MiniApp and self, still blocks.
inline NoReferencesCohort CompiledNoReferencesCohort() { return {}; }
}
#endif

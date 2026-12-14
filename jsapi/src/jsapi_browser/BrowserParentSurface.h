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
#pragma once
#include <string>
namespace browser { namespace parent_surface {
// Private experimental transport. No public JSAPI or cross-application surface.
bool start(const std::string& workdir,const std::string& runtime,const std::string& session,const std::string& drmDevice,
           int nativeWidth,int nativeHeight,int nativeRotation,std::string& socket,std::string& error);
void stop(const std::string& session);
} }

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
#include "pen-launch-ui.h"
#include <cassert>
int main() {
  pen::launch_ui::Request request{std::string(32,'a'),std::string(32,'b'),"manualUpload"},decoded;
  assert(pen::launch_ui::Decode(pen::launch_ui::Encode(request),decoded));
  assert(decoded.session==request.session && decoded.id==request.id && decoded.action==request.action);
  for(const auto& bytes:{"", "bad\nrequest\nenable", "file:///etc/passwd", "a\nb\nmanualUpload"})
    assert(!pen::launch_ui::Decode(bytes,decoded));
  assert(!pen::launch_ui::Decode(request.session+"\n"+request.id+"\nmanualUpload\n",decoded));
  assert(!pen::launch_ui::Action("arbitrary-operation"));
  const auto bytes=pen::launch_ui::Encode(request);
  assert(pen::launch_ui::Accept(bytes,request.session,"","",decoded));
  assert(!pen::launch_ui::Accept(bytes,request.session,"",request.id,decoded));
  assert(!pen::launch_ui::Accept(bytes,request.session,request.session,"",decoded));
  assert(!pen::launch_ui::Accept(bytes,std::string(32,'c'),"","",decoded));
}

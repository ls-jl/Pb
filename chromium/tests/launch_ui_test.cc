// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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

// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_PLATFORM_DISPLAY_PROFILE_H
#define PEN_PLATFORM_DISPLAY_PROFILE_H
#include <cerrno>
#include <fcntl.h>
#include <string>
#include <unistd.h>

namespace pen { namespace platform {
struct DisplayUiProfile {
  bool rounded = false;
  bool tall_display = false;
};
// Same reviewed Y07 optical calibration as PenChat. This selects only native
// UI safety; never use it to grant input, GPU, module or capture permissions.
inline bool RoundedDisplayModel(const std::string& model) {
  return model.size()<=4096 && model.find("RK3562 Y07 ")!=std::string::npos;
}
inline DisplayUiProfile ReadDisplayUiProfile(const char* path="/proc/device-tree/model") {
  int fd=open(path,O_RDONLY|O_CLOEXEC|O_NONBLOCK|O_NOFOLLOW);
  if(fd<0)return {};
  char buffer[4097];size_t used=0;bool good=true;
  while(used<sizeof(buffer)) {
    ssize_t n=read(fd,buffer+used,sizeof(buffer)-used);
    if(n<0 && errno==EINTR)continue;
    if(n<0){good=false;break;}
    if(!n)break;
    used+=static_cast<size_t>(n);
  }
  close(fd);
  const bool y07=good && used && used<=4096 && RoundedDisplayModel(std::string(buffer,used));
  return {y07,y07};
}
inline bool ReadRoundedDisplay(const char* path="/proc/device-tree/model") {
  return ReadDisplayUiProfile(path).rounded;
}
} }  // namespace pen::platform
#endif

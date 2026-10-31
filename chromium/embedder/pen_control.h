// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_CONTROL_H_
#define PEN_BROWSER_CONTROL_H_
#include <array>
#include <cstdint>
#include <string>
#include <string_view>

namespace pen {
inline constexpr int kControlDescriptor = 512;
inline constexpr size_t kControlBytes = 41;
using ControlMessage = std::array<char,kControlBytes>;
inline bool ControlSession(std::string_view session) {
  if(session.size()!=32) return false;
  for(char byte:session) if(!((byte>='0'&&byte<='9')||(byte>='a'&&byte<='f'))) return false;
  return true;
}
inline ControlMessage StopMessage(std::string_view session,uint32_t generation) {
  ControlMessage message{};
  if(!ControlSession(session) || !generation) return message;
  message[0]='P';message[1]='E';message[2]='N';message[3]=1;message[4]=1;
  for(size_t index=0;index<32;++index) message[5+index]=session[index];
  for(size_t index=0;index<4;++index) message[37+index]=static_cast<char>(generation>>(index*8));
  return message;
}
class ControlDecoder {
 public:
  enum class Result { kPending,kRejected,kStop };
  ControlDecoder(std::string_view session,uint32_t generation);
  ~ControlDecoder();
  Result Feed(char byte) {
    if(stopped_) return Result::kPending;
    message_[offset_++]=byte;
    if(offset_<message_.size()) return Result::kPending;
    offset_=0;
    if(!valid_ || message_!=expected_) return Result::kRejected;
    stopped_=true;return Result::kStop;
  }
 private:
  ControlMessage expected_,message_{};
  size_t offset_=0;
  bool stopped_=false;
  bool valid_=false;
};
}  // namespace pen
#endif

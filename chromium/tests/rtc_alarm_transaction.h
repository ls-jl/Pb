// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_RTC_ALARM_TRANSACTION_H_
#define PEN_RTC_ALARM_TRANSACTION_H_
#include <cstdint>
#include <limits>

namespace pen::diagnostic {
struct RtcAlarm {int64_t at=0;bool enabled=false,pending=false;};
inline bool SameAlarm(const RtcAlarm& a,const RtcAlarm& b) {
  return a.at==b.at && a.enabled==b.enabled && a.pending==b.pending;
}
struct RtcOperations {
  virtual ~RtcOperations()=default;
  virtual bool ReadAlarm(RtcAlarm&)=0;
  virtual bool Now(int64_t&)=0;
  virtual bool SetAlarm(const RtcAlarm&)=0;
  virtual bool WaitAlarm(unsigned milliseconds)=0;
};
class RtcLease {
 public:
  explicit RtcLease(RtcOperations& io):io_(io) {}
  bool Begin() {
    admitted_=io_.ReadAlarm(original_) && !original_.enabled && !original_.pending;
    return admitted_;
  }
  bool Arm(unsigned seconds) {
    if(!admitted_ || dirty_ || (seconds!=3 && seconds!=15))return false;
    RtcAlarm current;int64_t now;
    if(!io_.ReadAlarm(current) || !SameAlarm(current,original_) || !io_.Now(now) ||
        now<946684800 || now>std::numeric_limits<int64_t>::max()-seconds)return false;
    owned_={now+seconds,true,false};dirty_=true;
    return io_.SetAlarm(owned_) && io_.ReadAlarm(current) && SameAlarm(current,owned_);
  }
  bool Wait(unsigned milliseconds) {
    if(!dirty_ || !io_.WaitAlarm(milliseconds))return false;
    RtcAlarm current;int64_t now;
    return io_.ReadAlarm(current) && current.at==owned_.at && !current.enabled &&
        io_.Now(now) && now>=owned_.at;
  }
  bool Restore() {
    if(!admitted_)return false;
    if(!dirty_)return true;
    RtcAlarm current;
    if(!io_.ReadAlarm(current) ||
        (current.at!=owned_.at && !SameAlarm(current,original_)))return false;
    if(!io_.SetAlarm(original_) || !io_.ReadAlarm(current) || !SameAlarm(current,original_))return false;
    dirty_=false;return true;
  }
 private:
  RtcOperations& io_;RtcAlarm original_,owned_;
  bool admitted_=false,dirty_=false;
};
struct RtcProbeResult {
  bool fired=false,restored=false;
  bool success() const {return fired && restored;}
};
inline RtcProbeResult RunRtcProbe(RtcOperations& io) {
  RtcProbeResult result;RtcLease lease(io);
  if(!lease.Begin())return result;
  if(lease.Arm(3))result.fired=lease.Wait(8000);
  result.restored=lease.Restore();return result;
}
}  // namespace pen::diagnostic
#endif

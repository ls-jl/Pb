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
#ifndef PEN_RTC_ALARM_LINUX_H_
#define PEN_RTC_ALARM_LINUX_H_
#include "rtc_alarm_transaction.h"
#include <cerrno>
#include <ctime>
#include <fcntl.h>
#include <linux/rtc.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace pen::diagnostic {
inline bool RtcToEpoch(const rtc_time& rtc,int64_t& value) {
  tm parts{};parts.tm_year=rtc.tm_year;parts.tm_mon=rtc.tm_mon;parts.tm_mday=rtc.tm_mday;
  parts.tm_hour=rtc.tm_hour;parts.tm_min=rtc.tm_min;parts.tm_sec=rtc.tm_sec;
  const auto time=timegm(&parts);tm check{};
  if(!gmtime_r(&time,&check) || check.tm_year!=rtc.tm_year || check.tm_mon!=rtc.tm_mon ||
      check.tm_mday!=rtc.tm_mday || check.tm_hour!=rtc.tm_hour || check.tm_min!=rtc.tm_min || check.tm_sec!=rtc.tm_sec)return false;
  value=time;return true;
}
inline bool EpochToRtc(int64_t value,rtc_time& rtc) {
  const time_t time=value;tm parts{};
  if(static_cast<int64_t>(time)!=value || !gmtime_r(&time,&parts))return false;
  rtc={};rtc.tm_year=parts.tm_year;rtc.tm_mon=parts.tm_mon;rtc.tm_mday=parts.tm_mday;
  rtc.tm_hour=parts.tm_hour;rtc.tm_min=parts.tm_min;rtc.tm_sec=parts.tm_sec;
  return true;
}
class LinuxRtc final : public RtcOperations {
 public:
  LinuxRtc() {
    fd_=open("/dev/rtc0",O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    if(fd_>=0 && (fstat(fd_,&st) || !S_ISCHR(st.st_mode))) {close(fd_);fd_=-1;}
  }
  ~LinuxRtc() override {if(fd_>=0)close(fd_);}
  LinuxRtc(const LinuxRtc&)=delete;
  LinuxRtc& operator=(const LinuxRtc&)=delete;
  bool ReadAlarm(RtcAlarm& out) override {
    rtc_wkalrm alarm{};
    if(fd_<0 || ioctl(fd_,RTC_WKALM_RD,&alarm) || !RtcToEpoch(alarm.time,out.at))return false;
    out.enabled=alarm.enabled;out.pending=alarm.pending;return true;
  }
  bool Now(int64_t& out) override {
    rtc_time now{};return fd_>=0 && !ioctl(fd_,RTC_RD_TIME,&now) && RtcToEpoch(now,out);
  }
  bool SetAlarm(const RtcAlarm& value) override {
    rtc_wkalrm alarm{};alarm.enabled=value.enabled;
    return fd_>=0 && !value.pending && EpochToRtc(value.at,alarm.time) && !ioctl(fd_,RTC_WKALM_SET,&alarm);
  }
  bool WaitAlarm(unsigned milliseconds) override {
    timespec begin{};if(clock_gettime(CLOCK_MONOTONIC,&begin))return false;
    const int64_t deadline=begin.tv_sec*1000LL+begin.tv_nsec/1000000+milliseconds;
    for(;;) {
      timespec now{};if(clock_gettime(CLOCK_MONOTONIC,&now))return false;
      const int64_t left=deadline-(now.tv_sec*1000LL+now.tv_nsec/1000000);
      if(left<0)return false;
      pollfd event{fd_,POLLIN,0};int ready=poll(&event,1,static_cast<int>(left));
      if(ready<0 && errno==EINTR)continue;
      if(ready<=0 || (event.revents&(POLLERR|POLLHUP|POLLNVAL)))return false;
      unsigned long bits=0;
      if(::read(fd_,&bits,sizeof(bits))!=sizeof(bits))return false;
      return (bits&(RTC_AF|RTC_IRQF))==(RTC_AF|RTC_IRQF) && !(bits&(RTC_UF|RTC_PF));
    }
  }
 private:
  int fd_=-1;
};
}  // namespace pen::diagnostic
#endif

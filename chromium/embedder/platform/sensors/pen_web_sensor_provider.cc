// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/platform/sensors/pen_web_sensor_provider.h"
#include <array>
#include <bit>
#include <cmath>
#include <cstdlib>
#include <ctime>
#include <fcntl.h>
#include <optional>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>
#include "base/containers/span.h"
#include "base/files/file.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/task/bind_post_task.h"
#include "base/task/thread_pool.h"
#include "base/timer/timer.h"
#include "pen_browser/pen-web-sensor.h"
#include "services/device/generic_sensor/platform_sensor.h"
#include "services/device/public/cpp/generic_sensor/platform_sensor_configuration.h"

namespace device {
namespace {
uint64_t Now() {
  struct timespec now{};
  return clock_gettime(CLOCK_MONOTONIC,&now)?0:uint64_t(now.tv_sec)*1000000000+now.tv_nsec;
}
base::ScopedFD OpenDirectory(const std::string& directory) {
  base::ScopedFD fd(open(directory.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC));
  struct stat st;
  if(!fd.is_valid() || fstat(fd.get(),&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700)return {};
  return fd;
}
bool WriteDemand(int directory,const pen_web_sensor_request& value) {
  const auto temporary=".web-sensor-demand.v1."+base::NumberToString(getpid())+".tmp";
  base::File file(openat(directory,temporary.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600));
  if(!file.IsValid())return false;
  const bool written=file.WriteAtCurrentPosAndCheck(base::byte_span_from_ref(value));
  file.Close();
  const bool ok=written && !renameat(directory,temporary.c_str(),directory,"web-sensor-demand.v1");
  if(!ok)unlinkat(directory,temporary.c_str(),0);
  return ok;
}
std::optional<pen_web_sensor_snapshot> ReadSample(int directory) {
  base::File file(openat(directory,"web-sensor-sample.v1",O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK));
  struct stat st;
  if(!file.IsValid() || fstat(file.GetPlatformFile(),&st) || !S_ISREG(st.st_mode) ||
     st.st_uid!=geteuid() || st.st_nlink!=1 || (st.st_mode&0777)!=0600 || st.st_size!=sizeof(pen_web_sensor_snapshot))return {};
  std::array<uint8_t,sizeof(pen_web_sensor_snapshot)> bytes{};
  if(!file.ReadAtCurrentPosAndCheck(bytes))return {};
  return std::bit_cast<pen_web_sensor_snapshot>(bytes);
}

// One bounded reader in the device service; the platform retains the sysfs lease.
class Reader {
 public:
  using Reply=base::RepeatingCallback<void(std::optional<pen_web_sensor_snapshot>)>;
  Reader(std::string directory,std::string session,uint32_t generation,Reply reply);
  ~Reader();
  void Start() {
    fd_=OpenDirectory(directory_);
    timer_.Start(FROM_HERE,base::Milliseconds(200),this,&Reader::Poll);Poll();
  }
 private:
  void Poll() {
    const uint64_t ns=Now();
    if(!ns){Fail();return;}
    pen_web_sensor_request demand{};demand.magic=PEN_WEB_SENSOR_MAGIC;demand.version=1;
    demand.generation=generation_;demand.observed_ns=ns;
    base::span(demand.session).copy_from(session_);
    if(!fd_.is_valid() || !WriteDemand(fd_.get(),demand)){Miss();return;}
    auto sample=ReadSample(fd_.get());
    if(!sample || sample->magic!=PEN_WEB_SENSOR_MAGIC || sample->version!=1 || sample->generation!=generation_ ||
       !std::ranges::equal(std::span(sample->session),session_)){Miss();return;}
    if(sample->status==PEN_WEB_SENSOR_BLOCKED){misses_=0;return;}
    if(sample->status==PEN_WEB_SENSOR_UNAVAILABLE || sample->status==PEN_WEB_SENSOR_UNCALIBRATED){Fail();return;}
    double values[3];
    if(!pen_web_sensor_acceleration(&*sample,session_.c_str(),generation_,ns,values)){Miss();return;}
    misses_=0;
    if(sample->sample.observed_ns==last_)return;
    last_=sample->sample.observed_ns;reply_.Run(sample);
  }
  void Miss() {if(++misses_>=8)Fail();}
  void Fail() {timer_.Stop();reply_.Run(std::nullopt);}
  std::string directory_,session_;
  uint32_t generation_;
  Reply reply_;
  base::ScopedFD fd_;
  unsigned misses_=0;
  uint64_t last_=0;
  base::RepeatingTimer timer_;
};
Reader::Reader(std::string directory,std::string session,uint32_t generation,Reply reply)
    :directory_(std::move(directory)),session_(std::move(session)),generation_(generation),reply_(std::move(reply)) {}
Reader::~Reader()=default;

class Accelerometer final : public PlatformSensor {
 public:
  Accelerometer(SensorReadingSharedBuffer* buffer,base::WeakPtr<PlatformSensorProvider> provider,
      std::string directory,std::string session,uint32_t generation);
  mojom::ReportingMode GetReportingMode() override;
  PlatformSensorConfiguration GetDefaultConfiguration() override;
  double GetMaximumSupportedFrequency() override;
  bool CheckSensorConfiguration(const PlatformSensorConfiguration& config) override;
 protected:
  ~Accelerometer() override;
  bool StartSensor(const PlatformSensorConfiguration&) override;
  void StopSensor() override;
 private:
  void Reading(std::optional<pen_web_sensor_snapshot> sample);
  std::string directory_,session_;
  uint32_t generation_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::unique_ptr<Reader,base::OnTaskRunnerDeleter> reader_;
  base::WeakPtrFactory<Accelerometer> weak_{this};
};
Accelerometer::Accelerometer(SensorReadingSharedBuffer* buffer,base::WeakPtr<PlatformSensorProvider> provider,
    std::string directory,std::string session,uint32_t generation)
    :PlatformSensor(mojom::SensorType::ACCELEROMETER,buffer,std::move(provider)),
     directory_(std::move(directory)),session_(std::move(session)),generation_(generation),
     io_(base::ThreadPool::CreateSequencedTaskRunner({base::MayBlock(),base::TaskPriority::USER_VISIBLE})),
     reader_(nullptr,base::OnTaskRunnerDeleter(io_)) {}
Accelerometer::~Accelerometer() {StopSensor();}
mojom::ReportingMode Accelerometer::GetReportingMode() {return mojom::ReportingMode::ON_CHANGE;}
PlatformSensorConfiguration Accelerometer::GetDefaultConfiguration() {return PlatformSensorConfiguration(5.);}
double Accelerometer::GetMaximumSupportedFrequency() {return 5.;}
bool Accelerometer::CheckSensorConfiguration(const PlatformSensorConfiguration& config) {
  return std::isfinite(config.frequency()) && config.frequency()>0 && config.frequency()<=5.;
}
bool Accelerometer::StartSensor(const PlatformSensorConfiguration&) {
  StopSensor();
  reader_.reset(new Reader(directory_,session_,generation_,base::BindPostTaskToCurrentDefault(
      base::BindRepeating(&Accelerometer::Reading,weak_.GetWeakPtr()))));
  io_->PostTask(FROM_HERE,base::BindOnce(&Reader::Start,base::Unretained(reader_.get())));
  return true;
}
void Accelerometer::StopSensor() {
  weak_.InvalidateWeakPtrs();reader_.reset();
  // Old services must not write a tombstone over a new service's request.
  // The platform expires the final actual heartbeat after at most 750 ms.
}
void Accelerometer::Reading(std::optional<pen_web_sensor_snapshot> sample) {
  if(!sample){NotifySensorError();return;}
  double values[3];
  if(!pen_web_sensor_acceleration(&*sample,session_.c_str(),generation_,Now(),values))return;
  SensorReading reading;
  reading.accel.timestamp=sample->sample.observed_ns/1e9;
  reading.accel.x=values[0];reading.accel.y=values[1];reading.accel.z=values[2];
  UpdateSharedBufferAndNotifyClients(reading);
}
}  // namespace

std::unique_ptr<PlatformSensorProvider> PenWebSensorProvider::FromEnvironment() {
  const char* directory=std::getenv("XDG_RUNTIME_DIR");
  const char* session=std::getenv("CHROMIUM_SESSION_ID");
  const char* text=std::getenv("CHROMIUM_PLATFORM_GENERATION");
  unsigned generation=0;
  if(!directory || !session || std::string_view(session).size()!=32 || !text ||
     !base::StringToUint(text,&generation) || !generation)return {};
  return std::make_unique<PenWebSensorProvider>(directory,session,generation);
}
PenWebSensorProvider::PenWebSensorProvider(std::string directory,std::string session,uint32_t generation)
    :directory_(std::move(directory)),session_(std::move(session)),generation_(generation) {}
PenWebSensorProvider::~PenWebSensorProvider()=default;
base::WeakPtr<PlatformSensorProvider> PenWebSensorProvider::AsWeakPtr() {return weak_.GetWeakPtr();}
void PenWebSensorProvider::CreateSensorInternal(mojom::SensorType type,CreateSensorCallback callback) {
  if(IsFusionSensorType(type)){CreateFusionSensor(type,std::move(callback));return;}
  if(type!=mojom::SensorType::ACCELEROMETER){std::move(callback).Run(nullptr);return;}
  std::move(callback).Run(base::MakeRefCounted<Accelerometer>(
      GetSensorReadingSharedBufferForType(type),AsWeakPtr(),directory_,session_,generation_));
}
void PenWebSensorProvider::FreeResources() {}
bool PenWebSensorProvider::IsSensorTypeAvailable(mojom::SensorType type) const {return type==mojom::SensorType::ACCELEROMETER;}
}  // namespace device

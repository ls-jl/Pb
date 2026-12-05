// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PLATFORM_SENSORS_PEN_WEB_SENSOR_PROVIDER_H_
#define PEN_BROWSER_PLATFORM_SENSORS_PEN_WEB_SENSOR_PROVIDER_H_
#include <memory>
#include <string>
#include "base/memory/weak_ptr.h"
#include "services/device/generic_sensor/platform_sensor_provider_linux_base.h"

namespace device {
class PenWebSensorProvider final : public PlatformSensorProviderLinuxBase {
 public:
  static std::unique_ptr<PlatformSensorProvider> FromEnvironment();
  PenWebSensorProvider(std::string directory,std::string session,uint32_t generation);
  ~PenWebSensorProvider() override;
  base::WeakPtr<PlatformSensorProvider> AsWeakPtr() override;
 protected:
  void CreateSensorInternal(mojom::SensorType type,CreateSensorCallback callback) override;
  void FreeResources() override;
  bool IsSensorTypeAvailable(mojom::SensorType type) const override;
 private:
  std::string directory_,session_;
  uint32_t generation_;
  base::WeakPtrFactory<PenWebSensorProvider> weak_{this};
};
}  // namespace device
#endif

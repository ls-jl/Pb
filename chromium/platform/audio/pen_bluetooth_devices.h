// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_PLATFORM_PEN_BLUETOOTH_DEVICES_H_
#define PEN_BROWSER_PLATFORM_PEN_BLUETOOTH_DEVICES_H_

#include <memory>
#include <string>
#include <vector>

namespace pen {

struct BluetoothOutput {
  std::string address;
  std::string label;
  bool operator==(const BluetoothOutput&) const = default;
};

struct BluetoothSnapshot {
  // A heartbeat can change host focus without publishing an endpoint list.
  bool endpoints_changed = false;
  std::vector<BluetoothOutput> outputs;
  std::vector<std::string> removed;
  bool host_accepts_input = false;
};

// Run entirely on a blocking sequence. Only addresses of qualified output
// endpoints and local display labels cross back to the browser UI.
class BluetoothDevices {
 public:
  explicit BluetoothDevices(std::string workdir);
  ~BluetoothDevices();
  BluetoothSnapshot Poll();

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
  std::string workdir_;
};

}  // namespace pen
#endif

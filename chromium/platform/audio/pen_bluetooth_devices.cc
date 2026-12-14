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
#include "pen_browser/platform/audio/pen_bluetooth_devices.h"
#include "pen_browser/pen-capture-host.h"

#include <gio/gio.h>

#include <algorithm>
#include <chrono>
#include <map>
#include <set>
#include <string_view>
#include <utility>

namespace pen {
namespace {
using Variant = std::unique_ptr<GVariant, decltype(&g_variant_unref)>;
using Clock = std::chrono::steady_clock;
constexpr char kBlueAlsa[] = "org.bluealsa";
constexpr char kBluez[] = "org.bluez";
constexpr char kDevice[] = "org.bluez.Device1";

bool ValidAddress(std::string_view address) {
  if (address.size() != 17)
    return false;
  for (size_t i = 0; i < address.size(); ++i) {
    const auto c = address[i];
    if (i % 3 == 2 ? c != ':' :
        !((c >= 'A' && c <= 'F') || (c >= '0' && c <= '9')))
      return false;
  }
  return true;
}

Variant Call(GDBusConnection* bus, const char* service, const char* path,
             const char* iface, const char* method, const char* type) {
  return {g_dbus_connection_call_sync(bus, service, path, iface, method, nullptr,
                                    G_VARIANT_TYPE(type),
                                    G_DBUS_CALL_FLAGS_NO_AUTO_START, 650,
                                    nullptr, nullptr), g_variant_unref};
}

struct MatchedOutput {
  BluetoothOutput output;
  std::string device;
  std::string pcm;
  bool operator==(const MatchedOutput&) const = default;
};

std::vector<MatchedOutput> ReadOutputs(GDBusConnection* bus) {
  auto pcms = Call(bus, kBlueAlsa, "/org/bluealsa", "org.bluealsa.Manager1",
                   "GetPCMs", "(a{oa{sv}})");
  if (!pcms)
    return {};
  Variant entries(g_variant_get_child_value(pcms.get(), 0), g_variant_unref);
  if (!g_variant_n_children(entries.get()))
    return {};
  auto bluez = Call(bus, kBluez, "/", "org.freedesktop.DBus.ObjectManager",
                    "GetManagedObjects", "(a{oa{sa{sv}}})");
  if (!bluez)
    return {};
  Variant devices(g_variant_get_child_value(bluez.get(), 0), g_variant_unref);
  GVariantIter iter;
  g_variant_iter_init(&iter, entries.get());
  std::map<std::string, MatchedOutput> unique;
  std::set<std::string> ambiguous;
  const char* path;
  GVariant* properties;
  while (g_variant_iter_next(&iter, "{&o@a{sv}}", &path, &properties)) {
    Variant pcm(properties, g_variant_unref);
    const char *transport = nullptr, *mode = nullptr, *device = nullptr;
    guint32 rate = 0;
    guchar channels = 0;
    if (!g_variant_lookup(pcm.get(), "Transport", "&s", &transport) ||
        std::string_view(transport) != "A2DP-source" ||
        !g_variant_lookup(pcm.get(), "Mode", "&s", &mode) ||
        std::string_view(mode) != "sink" ||
        !g_variant_lookup(pcm.get(), "Device", "&o", &device) ||
        !g_variant_lookup(pcm.get(), "Sampling", "u", &rate) || !rate ||
        !g_variant_lookup(pcm.get(), "Channels", "y", &channels) || !channels)
      continue;
    Variant interfaces(
        g_variant_lookup_value(devices.get(), device, G_VARIANT_TYPE("a{sa{sv}}")),
        g_variant_unref);
    if (!interfaces)
      continue;
    Variant info(g_variant_lookup_value(interfaces.get(), kDevice,
                                        G_VARIANT_TYPE_VARDICT),
                 g_variant_unref);
    gboolean connected = FALSE;
    const char *address = nullptr, *alias = nullptr;
    if (!info || !g_variant_lookup(info.get(), "Connected", "b", &connected) ||
        !connected || !g_variant_lookup(info.get(), "Address", "&s", &address) ||
        !ValidAddress(address))
      continue;
    g_variant_lookup(info.get(), "Alias", "&s", &alias);
    if (!unique.try_emplace(address,
          MatchedOutput{{address, alias ? alias : ""}, device, path}).second)
      ambiguous.insert(address);
  }
  std::vector<MatchedOutput> result;
  for (auto& [address, output] : unique) {
    if (!ambiguous.contains(address))
      result.push_back(std::move(output));
  }
  return result;
}
}  // namespace

struct BluetoothDevices::Impl {
  ~Impl() { Disconnect(); }

  bool Connect() {
    g_main_context_push_thread_default(context.get());
    bus.reset(g_bus_get_sync(G_BUS_TYPE_SYSTEM, nullptr, nullptr));
    if (bus) {
      Subscribe(kBlueAlsa, "org.bluealsa.Manager1", nullptr, "/org/bluealsa", nullptr);
      Subscribe(kBluez, "org.freedesktop.DBus.Properties", "PropertiesChanged",
                nullptr, kDevice);
      Subscribe(kBluez, "org.freedesktop.DBus.ObjectManager", nullptr, "/", nullptr);
      for (const auto* name : {kBluez, kBlueAlsa})
        Subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged",
                  "/org/freedesktop/DBus", name);
    }
    g_main_context_pop_thread_default(context.get());
    return bus != nullptr;
  }

  void Subscribe(const char* sender, const char* iface, const char* member,
                 const char* path, const char* arg) {
    subscriptions.push_back(g_dbus_connection_signal_subscribe(
        bus.get(), sender, iface, member, path, arg, G_DBUS_SIGNAL_FLAGS_NONE,
        [](GDBusConnection*, const gchar*, const gchar* path, const gchar*,
           const gchar* signal, GVariant* parameters, gpointer data) {
          static_cast<Impl*>(data)->Event(path, signal, parameters);
        }, this, nullptr));
  }

  void Event(std::string_view path, std::string_view signal, GVariant* parameters) {
    dirty = true;
    if (signal == "NameOwnerChanged") {
      for (const auto& item : current)
        removed.insert(item.output.address);
      return;
    }
    if (signal == "PCMRemoved" &&
        g_variant_is_of_type(parameters, G_VARIANT_TYPE("(o)"))) {
      const char* pcm;
      g_variant_get(parameters, "(&o)", &pcm);
      for (const auto& item : current) {
        if (item.pcm == pcm)
          removed.insert(item.output.address);
      }
    } else if (signal == "PropertiesChanged" &&
               g_variant_is_of_type(parameters, G_VARIANT_TYPE("(sa{sv}as)"))) {
      Variant props(g_variant_get_child_value(parameters, 1), g_variant_unref);
      gboolean connected = TRUE;
      if (g_variant_lookup(props.get(), "Connected", "b", &connected) && !connected) {
        for (const auto& item : current) {
          if (item.device == path)
            removed.insert(item.output.address);
        }
      }
    }
  }

  void Disconnect() {
    if (!bus)
      return;
    for (auto subscription : subscriptions)
      g_dbus_connection_signal_unsubscribe(bus.get(), subscription);
    subscriptions.clear();
    bus.reset();
  }

  BluetoothSnapshot Poll() {
    const auto now = Clock::now();
    BluetoothSnapshot result;
    if (bus && g_dbus_connection_is_closed(bus.get())) {
      Disconnect();
      for (const auto& item : current)
        removed.insert(item.output.address);
      current.clear();
      next_scan = now;
    }
    if (!bus && now >= next_scan) {
      next_scan = now + std::chrono::seconds(5);
      dirty = Connect();
    }
    for (int i = 0; i < 64 && g_main_context_iteration(context.get(), FALSE); ++i) {}
    if (bus && (dirty || now >= next_scan)) {
      next_scan = now + std::chrono::seconds(5);
      dirty = false;
      auto next = ReadOutputs(bus.get());
      result.endpoints_changed = next != current;
      current = std::move(next);
    }
    // A quick reconnect may restore the identical list within one tick.
    result.endpoints_changed |= !published || !removed.empty();
    published = true;
    if (!result.endpoints_changed)
      return result;
    for (const auto& item : current)
      result.outputs.push_back(item.output);
    result.removed.assign(removed.begin(), removed.end());
    removed.clear();
    return result;
  }

  std::unique_ptr<GMainContext, decltype(&g_main_context_unref)> context{
      g_main_context_new(), g_main_context_unref};
  std::unique_ptr<GDBusConnection, decltype(&g_object_unref)> bus{
      nullptr, g_object_unref};
  std::vector<guint> subscriptions;
  std::vector<MatchedOutput> current;
  std::set<std::string> removed;
  Clock::time_point next_scan{};
  bool dirty = true;
  bool published = false;
};

BluetoothDevices::BluetoothDevices(std::string workdir)
    : impl_(std::make_unique<Impl>()), workdir_(std::move(workdir)) {}
BluetoothDevices::~BluetoothDevices() = default;
BluetoothSnapshot BluetoothDevices::Poll() {
  auto snapshot = impl_->Poll();
  const int dir = open(workdir_.c_str(), O_DIRECTORY | O_RDONLY | O_CLOEXEC |
                       O_NOFOLLOW);
  if (dir >= 0) {
    const int gate = openat(dir, "input-enabled",
                           O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    char visible = 0;
    snapshot.host_accepts_input = CapturePrivateFile(gate, 1) &&
                                  read(gate, &visible, 1) == 1 && visible == '1';
    if (gate >= 0)
      close(gate);
    close(dir);
  }
  return snapshot;
}

}  // namespace pen

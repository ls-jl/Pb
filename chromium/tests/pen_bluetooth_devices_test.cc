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
#include "pen_bluetooth_devices.h"

#include <gio/gio.h>

#include <atomic>
#include <cassert>
#include <chrono>
#include <future>
#include <thread>

namespace {
constexpr auto kDevice = "/org/bluez/hci3/dev_AA_BB_CC_DD_EE_FF";
constexpr auto kPcm = "/org/bluealsa/hci3/dev_AA_BB_CC_DD_EE_FF/a2dp/sink";
constexpr auto kRing = "/org/bluealsa/hci3/dev_AA_BB_CC_DD_EE_FF/hfp/sink";
constexpr auto kAddress = "AA:BB:CC:DD:EE:FF";

struct Firmware {
  GMainLoop* loop = nullptr;
  GDBusConnection* bus = nullptr;
  std::atomic<bool> connected = true;
  std::atomic<bool> exposes_a2dp = true;

  void Reply(GDBusMethodInvocation* request, std::string_view method) const {
    if (method == "GetPCMs") {
      GVariantBuilder entries;
      g_variant_builder_init(&entries, G_VARIANT_TYPE("a{oa{sv}}"));
      for (bool media : {true, false}) {
        if (media && !exposes_a2dp)
          continue;
        GVariantBuilder properties;
        g_variant_builder_init(&properties, G_VARIANT_TYPE_VARDICT);
        g_variant_builder_add(&properties, "{sv}", "Transport",
                              g_variant_new_string(media ? "A2DP-source" : "HFP-AG"));
        g_variant_builder_add(&properties, "{sv}", "Mode", g_variant_new_string("sink"));
        g_variant_builder_add(&properties, "{sv}", "Sampling", g_variant_new_uint32(48000));
        g_variant_builder_add(&properties, "{sv}", "Channels", g_variant_new_byte(2));
        g_variant_builder_add(&properties, "{sv}", "Device", g_variant_new_object_path(kDevice));
        g_variant_builder_add(&entries, "{oa{sv}}", media ? kPcm : kRing, &properties);
      }
      g_dbus_method_invocation_return_value(request, g_variant_new("(a{oa{sv}})", &entries));
    } else {
      assert(method == "GetManagedObjects");
      GVariantBuilder properties, interfaces, devices;
      g_variant_builder_init(&properties, G_VARIANT_TYPE_VARDICT);
      g_variant_builder_add(&properties, "{sv}", "Connected", g_variant_new_boolean(connected));
      g_variant_builder_add(&properties, "{sv}", "Address", g_variant_new_string(kAddress));
      g_variant_builder_add(&properties, "{sv}", "Alias", g_variant_new_string("Test headphones"));
      g_variant_builder_init(&interfaces, G_VARIANT_TYPE("a{sa{sv}}"));
      g_variant_builder_add(&interfaces, "{sa{sv}}", "org.bluez.Device1", &properties);
      g_variant_builder_init(&devices, G_VARIANT_TYPE("a{oa{sa{sv}}}"));
      g_variant_builder_add(&devices, "{oa{sa{sv}}}", kDevice, &interfaces);
      g_dbus_method_invocation_return_value(request, g_variant_new("(a{oa{sa{sv}}})", &devices));
    }
  }

  void Serve(const char* address, std::promise<void> started) {
    auto* context = g_main_context_new();
    g_main_context_push_thread_default(context);
    loop = g_main_loop_new(context, FALSE);
    bus = g_dbus_connection_new_for_address_sync(address,
        static_cast<GDBusConnectionFlags>(G_DBUS_CONNECTION_FLAGS_AUTHENTICATION_CLIENT |
                                         G_DBUS_CONNECTION_FLAGS_MESSAGE_BUS_CONNECTION),
        nullptr, nullptr, nullptr);
    assert(bus);
    for (auto name : {"org.bluez", "org.bluealsa"}) {
      auto* result = g_dbus_connection_call_sync(bus, "org.freedesktop.DBus",
          "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName",
          g_variant_new("(su)", name, 0u), G_VARIANT_TYPE("(u)"),
          G_DBUS_CALL_FLAGS_NONE, 1000, nullptr, nullptr);
      assert(result);
      g_variant_unref(result);
    }
    static const GDBusInterfaceVTable vtable = {
      [](GDBusConnection*, const gchar*, const gchar*, const gchar*, const gchar* method,
         GVariant*, GDBusMethodInvocation* request, gpointer self) {
        static_cast<Firmware*>(self)->Reply(request, method);
      }, nullptr, nullptr, {nullptr}};
    auto* xml = g_dbus_node_info_new_for_xml(
        "<node><interface name='org.bluealsa.Manager1'><method name='GetPCMs'>"
        "<arg type='a{oa{sv}}' direction='out'/></method></interface>"
        "<interface name='org.freedesktop.DBus.ObjectManager'><method name='GetManagedObjects'>"
        "<arg type='a{oa{sa{sv}}}' direction='out'/></method></interface></node>", nullptr);
    assert(xml);
    const auto pcm = g_dbus_connection_register_object(bus, "/org/bluealsa",
        xml->interfaces[0], &vtable, this, nullptr, nullptr);
    const auto devices = g_dbus_connection_register_object(bus, "/",
        xml->interfaces[1], &vtable, this, nullptr, nullptr);
    assert(pcm && devices);
    started.set_value();
    g_main_loop_run(loop);
    g_dbus_connection_unregister_object(bus, pcm);
    g_dbus_connection_unregister_object(bus, devices);
    g_dbus_node_info_unref(xml);
    g_dbus_connection_close_sync(bus, nullptr, nullptr);
    g_clear_object(&bus);
    g_main_loop_unref(loop);
    g_main_context_pop_thread_default(context);
    g_main_context_unref(context);
  }
};
}  // namespace

int main() {
  auto* dbus = g_test_dbus_new(G_TEST_DBUS_NONE);
  g_test_dbus_up(dbus);
  const char* bus_address = g_test_dbus_get_bus_address(dbus);
  assert(g_setenv("DBUS_SYSTEM_BUS_ADDRESS", bus_address, TRUE));
  Firmware fw;
  std::promise<void> started;
  auto ready = started.get_future();
  std::thread server(&Firmware::Serve, &fw, bus_address, std::move(started));
  ready.get();
  {
    pen::BluetoothDevices monitor("/no-session");
    auto snapshot = monitor.Poll();
    assert(snapshot.endpoints_changed);
    assert(snapshot.outputs.size() == 1);
    assert(snapshot.outputs.front().address == kAddress);
    assert(snapshot.outputs.front().label == "Test headphones");
    assert(!snapshot.host_accepts_input);
    auto idle = monitor.Poll();
    assert(!idle.endpoints_changed && idle.outputs.empty() && idle.removed.empty());
    fw.exposes_a2dp = false;
    assert(g_dbus_connection_emit_signal(fw.bus, nullptr, "/org/bluealsa",
        "org.bluealsa.Manager1", "PCMRemoved", g_variant_new("(o)", kPcm), nullptr));
    for (int i = 0; i < 50 && snapshot.removed.empty(); ++i) {
      std::this_thread::sleep_for(std::chrono::milliseconds(20));
      snapshot = monitor.Poll();
    }
    assert(snapshot.outputs.empty() && snapshot.removed.size() == 1);
    assert(snapshot.endpoints_changed);
    assert(snapshot.removed.front() == kAddress);
    fw.exposes_a2dp = true;
    fw.connected = false;
    assert(g_dbus_connection_emit_signal(fw.bus, nullptr, "/org/bluealsa",
        "org.bluealsa.Manager1", "PCMAdded",
        g_variant_new("(o@a{sv})", kPcm,
          g_variant_new_array(G_VARIANT_TYPE("{sv}"), nullptr, 0)), nullptr));
    std::this_thread::sleep_for(std::chrono::milliseconds(80));
    assert(monitor.Poll().outputs.empty());
  }
  g_main_loop_quit(fw.loop);
  server.join();
  g_test_dbus_down(dbus);
  g_object_unref(dbus);
}

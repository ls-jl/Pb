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
#include "pen_capture_leases.h"
#include "pen_capture_audio_config.h"
#include "pen_capture_host_cache.h"
#include "pen_capture_device_state.h"
#include "pen-capture-host.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <functional>
#include <string>
#include <future>
#include <thread>

int main() {
  pen::CaptureActivation activation;
  assert(!activation.Consume(1));
  activation.Mark(100); assert(activation.Consume(101)); assert(!activation.Consume(102));
  activation.Mark(100); assert(!activation.Consume(99)); assert(!activation.Consume(101));
  activation.Mark(100); assert(!activation.Consume(5000101));
  activation.Mark(100); activation.Clear(); assert(!activation.Consume(101));
  for (auto device : {"plughw:0,1", "plughw:15,15", "plughw:1,0"}) assert(pen::CaptureAudioDevice(device));
  for (auto device : {"hw:0,1", "plughw:+0,1", "plughw:00,1", "plughw:0,16", "plughw:16,0", "plughw:0,1\n", "plughw:0,1;junk", "plughw:,1"})
    assert(!pen::CaptureAudioDevice(device));
  for (auto device : {"/dev/video0", "/dev/video30", "/dev/video255"}) assert(pen::CaptureCameraDevice(device));
  for (auto device : {"/dev/video", "/dev/video00", "/dev/video256", "/dev/video-1", "/dev/video30\n",
      "/dev/video30/../1", "/dev/video30;junk"}) assert(!pen::CaptureCameraDevice(device));
  pen::CaptureLeases<int, std::function<void()>> leases;
  unsigned stopped = 0;
  auto first = leases.Reserve(1);
  assert(leases.Start(first, [&] { ++stopped; assert(!leases.Find(first)); assert(leases.Reserve(9)); }));
  assert(!leases.Start(first, [] {}));
  assert(leases.Reserve(2) && leases.Reserve(3) && leases.Reserve(4) && !leases.Reserve(5));
  auto stops = leases.Cancel([](int id) { return id == 1; });
  assert(stops.size() == 1 && !stopped && !leases.Start(first, [] {}));
  for (auto& stop : stops) stop();
  assert(stopped == 1 && leases.entries().size() == 4);
  auto pending = leases.Reserve(7); assert(!pending);
  stops = leases.Cancel([](int) { return true; });
  assert(stops.empty() && leases.entries().empty());
  assert(!leases.Retire(first));

  pen::CaptureRequestSequence request_ids;
  assert(request_ids.Accept({1,2,0}));assert(!request_ids.Accept({1,2,0}));
  assert(request_ids.Accept({1,2,3}));assert(!request_ids.Accept({1,2,2}));
  assert(request_ids.Accept({1,3,1})); // Independent frame consent can finish earlier.
  assert(!request_ids.Accept({0,2,4}) && !request_ids.Accept({1,-1,4}) && !request_ids.Accept({1,2,-1}));
  request_ids.ForgetFrame(1,2);assert(request_ids.Accept({1,2,0}));
  request_ids.Clear();assert(request_ids.Accept({1,3,0}));
  struct DeviceContext { unsigned mask; std::shared_ptr<int> route; };
  pen::CaptureLeases<DeviceContext,std::function<void()>> devices;
  auto route=std::make_shared<int>(1);std::weak_ptr<int> released=route;
  auto combined=devices.Reserve({3,std::move(route)});
  assert(devices.Start(combined,[]{}));
  auto* entry=devices.Find(combined);assert(entry);
  assert(pen::CaptureDropDevice(entry->context.mask,1));entry->context.route.reset();
  assert(released.expired() && entry->context.mask==2 && entry->started && devices.Find(combined));
  assert(!pen::CaptureDropDevice(entry->context.mask,1));
  assert(!pen::CaptureDropDevice(entry->context.mask,3));
  assert(pen::CaptureDropDevice(entry->context.mask,2));assert(!entry->context.mask);
  assert(devices.Retire(combined));assert(!devices.Find(combined));
  combined=devices.Reserve({3,std::make_shared<int>(2)});entry=devices.Find(combined);
  assert(pen::CaptureDropDevice(entry->context.mask,2));
  assert(entry->context.mask==1 && entry->context.route); // Video stop must not release the mic route.
  assert(devices.Retire(combined));

  // This is the actual production cache, not a separate state model. Native
  // evidence advances while a UI consumer is delayed; reading it cannot wait
  // behind the audio-route queue or an unprocessed UI reply.
  pen::CaptureHostCache cache;
  assert(cache.Sample([] { return pen::CaptureHostState{pen::CaptureNowUs(), true}; }));
  const auto old=cache.Load();
  auto worker=std::async(std::launch::async,[&] {
    for (unsigned index=0;index<8;++index) {
      std::this_thread::sleep_for(std::chrono::milliseconds(100));
      assert(cache.Sample([] { return pen::CaptureHostState{pen::CaptureNowUs(), true}; }));
    }
  });
  std::this_thread::sleep_for(std::chrono::milliseconds(650));
  assert(!pen::CaptureHostFresh(old.state,pen::CaptureNowUs()));
  const auto latest=cache.Load();
  assert(latest.sequence>old.sequence && pen::CaptureHostFresh(latest.state,pen::CaptureNowUs()));
  worker.get();
  const auto clear=cache.Load();
  assert(!clear.revocations);
  assert(cache.Sample([] { return pen::CaptureHostState{}; }));
  assert(cache.Sample([] { return pen::CaptureHostState{pen::CaptureNowUs(),true}; }));
  assert(cache.Load().state.allowed && cache.Load().revocations==clear.revocations+1);
  // A delayed UI consumer cannot miss a transient BLOCKED -> CLEAR transition.
  const auto revoked=cache.Load().revocations;
  assert(cache.Sample([] { return pen::CaptureHostState{}; }));
  assert(cache.Sample([] { return pen::CaptureHostState{}; }));
  assert(cache.Load().revocations==revoked+1); // One transition, not repeated denial spam.
  const auto expired=pen::CaptureHostState{pen::CaptureNowUs()-500001,true};
  assert(cache.Sample([&] { return expired; }));
  assert(!pen::CaptureHostFresh(cache.Load().state,pen::CaptureNowUs()));
  assert(cache.Load().state.observed_us==expired.observed_us); // No receipt-time rejuvenation.
  const auto before_refresh=cache.Load().revocations;
  assert(cache.Sample([] { return pen::CaptureHostState{pen::CaptureNowUs(),true}; }));
  assert(cache.Load().revocations==before_refresh); // Never invent BLOCKED from the previous cached age.
  std::promise<void> entered,release;
  auto resume=release.get_future();
  auto pending_read=std::async(std::launch::async,[&] {
    return cache.Sample([&] { entered.set_value();resume.wait();return pen::CaptureHostState{pen::CaptureNowUs(),true}; });
  });
  entered.get_future().wait();
  assert(!cache.Sample([] { assert(false);return pen::CaptureHostState{}; }));
  cache.Cancel();assert(!cache.Active());
  release.set_value();assert(!pending_read.get());
  assert(!cache.Load().state.allowed && !cache.Sample([] { assert(false);return pen::CaptureHostState{}; }));

  char temporary[] = "/tmp/pen-capture-host-XXXXXX";
  char* root = mkdtemp(temporary); assert(root);
  const std::filesystem::path directory(root);
  auto write = [&](const char* name, const void* data, size_t size) {
    auto path = directory / name;
    std::ofstream file(path, std::ios::binary); file.write(static_cast<const char*>(data), size); file.close();
    assert(!chmod(path.c_str(), 0600));
  };
  std::string session(32, 'a');
  pen_host_scene scene{};
  scene.magic = PEN_HOST_SCENE_MAGIC; scene.version = 1;
  scene.observed_us = pen::CaptureNowUs();
  std::copy(session.begin(), session.end(), scene.session);
  scene.state = PEN_HOST_CLEAR; scene.width = 480; scene.height = 960;
  write("input-enabled", "1", 1); write("host-scene", &scene, sizeof(scene));
  auto read = [&] { return pen::ReadCaptureHost(root, session.c_str()); };
  auto state = read(); assert(state.allowed && pen::CaptureHostFresh(state, pen::CaptureNowUs()));
  pen::CaptureHostCache files;
  assert(files.Sample(read));assert(files.Load().state.allowed);
  assert(!pen::CaptureHostFresh(state, state.observed_us + 500001));
  assert(!pen::CaptureHostFresh(state, state.observed_us - 1));
  assert(!pen::ReadCaptureHost(root, std::string(32,'b').c_str()).allowed);
  for (auto blocked : {PEN_HOST_BLOCKED, PEN_HOST_UNSUPPORTED}) {
    scene.state = blocked; write("host-scene", &scene, sizeof(scene)); assert(!read().allowed);
    assert(files.Sample(read));assert(!files.Load().state.allowed);
  }
  scene.state = PEN_HOST_CLEAR; scene.observed_us = pen::CaptureNowUs() - 500001;
  write("host-scene", &scene, sizeof(scene)); assert(!read().allowed);
  scene.observed_us = pen::CaptureNowUs(); write("host-scene", &scene, sizeof(scene));
  write("input-enabled", "0", 1); assert(!read().allowed);
  write("input-enabled", "1", 1); assert(!chmod((directory/"host-scene").c_str(),0644)); assert(!read().allowed);
  assert(!chmod((directory/"host-scene").c_str(),0600));
  std::filesystem::rename(directory/"host-scene", directory/"source");
  std::filesystem::create_symlink(directory/"source", directory/"host-scene"); assert(!read().allowed);
  std::filesystem::remove_all(directory);
}

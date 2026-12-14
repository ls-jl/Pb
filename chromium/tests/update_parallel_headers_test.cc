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
#include "pen_update_model.h"

#include <cassert>
#include <iostream>

using namespace pen::update;
namespace {
DownloadHeaders Range(uint64_t first, uint64_t last, uint64_t total = 10) {
  return {206, last - first + 1, "bytes " + std::to_string(first) + "-" +
          std::to_string(last) + "/" + std::to_string(total), "\"stable\"", true};
}
void Complete(DownloadSchedule& schedule, uint64_t id, uint64_t size) {
  assert(schedule.OnNetworkComplete(id, true, size));
  assert(schedule.OnWriterComplete(id, true));
}
}
int main() {
  DownloadSchedule schedule(4, 100);
  const DownloadSchedule& view = schedule;
  auto initial = schedule.Poll(0).at(0);
  assert(!view.ValidateParallelHeaders(initial.id, Range(0, 3)));
  assert(schedule.state() == DownloadState::kRunning);
  assert(schedule.OnHeaders(initial.id, Range(0, 3)) == HeaderAction::kAccept);
  Complete(schedule, initial.id, 4);
  auto requests = schedule.Poll(2000);
  assert(requests.size() == 2);
  auto secondary = requests[0];
  auto other = requests[1];
  auto good = Range(4, 7);
  for (int fault = 0; fault < 14; ++fault) {
    auto bad = good;
    if (fault == 0) bad.status = 404;
    if (fault == 1) bad.status = 200;
    if (fault == 2) bad.etag = "\"changed\"";
    if (fault == 3) bad.etag = "W/\"stable\"";
    if (fault == 4) bad.etag.clear();
    if (fault == 5) bad.content_length.reset();
    if (fault == 6) bad.content_length = 0;
    if (fault == 7) bad.content_length = 3;
    if (fault == 8) bad.identity_encoding = false;
    if (fault == 9) bad.content_range = "bytes 5-8/10";
    if (fault == 10) bad.content_range = "bytes 4-7/11";
    if (fault == 11) bad.content_range = "bytes 4-7/*";
    if (fault == 12) bad.content_range = "bytes 4-7/18446744073709551616";
    if (fault == 13) bad.content_range = "bytes 4-6/10";
    assert(!view.ValidateParallelHeaders(secondary.id, bad));
    assert(schedule.state() == DownloadState::kRunning && schedule.total_bytes() == 10);
    assert(schedule.completed_bytes() == 4 && schedule.chunk_state(secondary.id) == ChunkState::kNetwork);
    assert(schedule.chunk_state(other.id) == ChunkState::kNetwork);
    assert(view.ValidateParallelHeaders(secondary.id, good));
  }
  assert(!view.ValidateParallelHeaders(0, good));
  assert(!view.ValidateParallelHeaders(99999, good));
  // A rejected secondary never reaches OnHeaders. It consumes its normal retry
  // budget and only its own attempt is abandoned; no writer was ever started.
  assert(schedule.OnNetworkComplete(secondary.id, false, 0));
  assert(schedule.state() == DownloadState::kRunning && schedule.writers_drained());
  auto retry = schedule.Poll(2000);
  assert(retry.size() == 1 && retry[0].id != secondary.id && retry[0].offset == secondary.offset);
  assert(!view.ValidateParallelHeaders(secondary.id, good));
  assert(view.ValidateParallelHeaders(retry[0].id, good));
  assert(schedule.OnHeaders(retry[0].id, good) == HeaderAction::kAccept);
  assert(!view.ValidateParallelHeaders(retry[0].id, good));  // Already accepted.
  Complete(schedule, retry[0].id, 4);
  auto tail = Range(8, 9);
  assert(view.ValidateParallelHeaders(other.id, tail));
  assert(schedule.OnHeaders(other.id, tail) == HeaderAction::kAccept);
  Complete(schedule, other.id, 2);
  assert(schedule.state() == DownloadState::kReadyToVerify && schedule.completed_bytes() == 10);
  assert(!view.ValidateParallelHeaders(other.id, tail));
  schedule.Cancel();
  assert(!view.ValidateParallelHeaders(other.id, tail));

  DownloadSchedule fallback(4, 100);
  initial = fallback.Poll(0).at(0);
  assert(fallback.OnHeaders(initial.id, {200, 10, "", "", true}) == HeaderAction::kAccept);
  assert(!fallback.ValidateParallelHeaders(initial.id, Range(0, 3)));
  assert(fallback.state() == DownloadState::kRunning);
  Complete(fallback, initial.id, 10);
  assert(fallback.state() == DownloadState::kReadyToVerify);
  std::cout << "Actual schedule: const secondary preflight, invalid headers isolated, primary retry, writer drain and fallback passed\n";
}

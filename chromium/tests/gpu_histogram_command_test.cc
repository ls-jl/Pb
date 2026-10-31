// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#include "third_party/inspector_protocol/crdtp/dispatch.h"
#include "third_party/inspector_protocol/crdtp/cbor.h"
#include <cassert>
#include <vector>
#include "gpu_histogram_command.inc"

static std::vector<uint8_t> Command(const char* method, bool id = true, bool invalid_id = false) {
  std::vector<uint8_t> bytes;
  crdtp::Status status;
  auto encoder = crdtp::cbor::NewCBOREncoder(&bytes, &status);
  encoder->HandleMapBegin();
  if (id) {
    encoder->HandleString8(crdtp::SpanFrom("id"));
    if (invalid_id) encoder->HandleString8(crdtp::SpanFrom("wrong"));
    else encoder->HandleInt32(7);
  }
  encoder->HandleString8(crdtp::SpanFrom("method"));
  encoder->HandleString8(crdtp::SpanFrom(method));
  encoder->HandleMapEnd();
  assert(status.ok());
  return bytes;
}
int main() {
  const auto valid = Command("Browser.getHistograms");
  assert(ShouldFetchGpuHistograms(true, valid));
  assert(!ShouldFetchGpuHistograms(false, valid));
  for (const char* method : {"Browser.getHistogram", "Browser.getHistogramsExtra", "Runtime.evaluate", ""})
    assert(!ShouldFetchGpuHistograms(true, Command(method)));
  assert(!ShouldFetchGpuHistograms(true, Command("Browser.getHistograms", false)));
  assert(!ShouldFetchGpuHistograms(true, Command("Browser.getHistograms", true, true)));
  for (size_t length = 0; length < valid.size(); ++length)
    assert(!ShouldFetchGpuHistograms(true, crdtp::span<uint8_t>(valid.data(), length)));
}

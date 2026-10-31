// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#include "src/core/SkTraceEvent.h"
#include <cassert>
#include <iostream>
#include <string>

class Collector final : public SkEventTracer {
 public:
  const uint8_t* getCategoryGroupEnabled(const char* value) override {
    category = value;
    return &enabled;
  }
  const char* getCategoryGroupName(const uint8_t*) override { return category.c_str(); }
  Handle addTraceEvent(char, const uint8_t*, const char* name, uint64_t, int32_t count,
      const char**, const uint8_t*, const uint64_t*, uint8_t) override {
    assert(count == 0 && std::string(name) == "driver_link_program");
    ++begins;
    return 7;
  }
  void updateTraceEventDuration(const uint8_t*, const char* name, Handle handle) override {
    assert(std::string(name) == "driver_link_program" && handle == 7);
    ++ends;
  }
  std::string category;
  uint8_t enabled = kEnabledForRecording_CategoryGroupEnabledFlags;
  unsigned begins = 0, ends = 0;
};

static void DriverScope() {
  TRACE_EVENT0_ALWAYS("skia.shaders", "driver_link_program");
}

int main() {
  auto* tracer = new Collector;
  assert(SkEventTracer::SetInstance(tracer));
  DriverScope();
  assert(tracer->begins == 1 && tracer->ends == 1);
  tracer->enabled = 0;
  DriverScope();
  assert(tracer->begins == 1 && tracer->ends == 1);
  std::cout << tracer->category << '\n';
}

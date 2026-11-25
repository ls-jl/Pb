// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Read-only source discovery. Never opens capture streams or changes routing.
#include "../platform/media/pen-capture-discovery.h"
#include <cstdio>
int main() {
  auto sources=pen::SystemCaptureSources();
  // Paths are built from validated numeric node/card identifiers, not labels.
  std::printf("{\"query_only\":true,\"supported\":%s,\"audio\":\"%s\",\"camera\":\"%s\",\"ambiguous_audio\":%s,\"ambiguous_camera\":%s}\n",
      sources.supported?"true":"false",sources.audio.c_str(),sources.camera.c_str(),
      sources.ambiguous_audio?"true":"false",sources.ambiguous_camera?"true":"false");
  return 0;
}

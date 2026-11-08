// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_UPDATE_CATALOG_PARSER_H_
#define PEN_BROWSER_PEN_UPDATE_CATALOG_PARSER_H_

#include <cstddef>
#include <string>
#include <vector>

#include "base/functional/callback.h"

namespace pen::update {

inline constexpr size_t kCatalogHtmlBytes = 1024 * 1024;
inline constexpr size_t kCatalogHrefLimit = 256;

struct CatalogLinks {
  bool ok = false;
  std::vector<std::string> hrefs;
};

using CatalogLinksCallback = base::OnceCallback<void(CatalogLinks)>;

// Parse a root OR release directory through the utility-process HTML parser
// installed by patch 0550. Requires the embedder's DataDecoder ServiceProvider
// and a current SequencedTaskRunner. No WebContents, scripts, resource loading,
// browser-process libxml dependency, filesystem access, or synchronous wait.
//
// The callback is always posted to the calling sequence, including rejection.
// Each request owns its decoder until reply/disconnect. Controllers should bind
// a WeakPtr and request generation to discard replies after cancel/shutdown.
//
// Reject empty, non-UTF8, NUL-containing or >1 MiB inputs, parser/service errors,
// invalid replies, and >256 anchors with href (duplicates/empty hrefs count).
// Never return a partial list on failure. The existing backend additionally
// bounds each href to 4096 bytes and document complexity.
//
// Hrefs are HTML attribute strings, with HTML character references decoded by
// libxml, but NO URL resolution, percent decoding, trimming, deduplication or
// path normalization. Preserve ../, ./, escapes, slashes, whitespace, query and
// fragment evidence for Catalog. Ignore <base>; order is backend-defined.
// Catalog alone classifies origin, traversal, version and AMR/note eligibility.
void ExtractUpdateHrefs(std::string html, CatalogLinksCallback callback);

}  // namespace pen::update

#endif  // PEN_BROWSER_PEN_UPDATE_CATALOG_PARSER_H_

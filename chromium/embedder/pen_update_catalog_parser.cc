// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "pen_update_catalog_parser.h"

#include <memory>
#include <string>
#include <utility>

#include "base/check.h"
#include "base/functional/bind.h"
#include "base/strings/string_util.h"
#include "base/task/bind_post_task.h"
#include "base/task/sequenced_task_runner.h"
#include "base/values.h"
#include "services/data_decoder/public/cpp/data_decoder.h"

namespace pen::update {
namespace {

void OnHtmlDecoded(CatalogLinksCallback callback,
                   data_decoder::DataDecoder::ValueOrError decoded) {
  CatalogLinks result;
  if (decoded.has_value() && decoded->is_list() &&
      decoded->GetList().size() <= kCatalogHrefLimit) {
    for (const auto& value : decoded->GetList()) {
      if (!value.is_string() || value.GetString().size() > 4096 ||
          value.GetString().find('\0') != std::string::npos ||
          !base::IsStringUTF8(value.GetString())) {
        std::move(callback).Run(CatalogLinks());
        return;
      }
      result.hrefs.push_back(value.GetString());
    }
    result.ok = true;
  }
  std::move(callback).Run(std::move(result));
}

void DecodeHtml(std::unique_ptr<data_decoder::DataDecoder> decoder,
                const std::string& html,
                data_decoder::DataDecoder::ValueParseCallback callback) {
  auto* service = decoder.get();
  // Follow DataDecoder's isolated-parser ownership pattern: no raw controller
  // or decoder is captured across the asynchronous service reply.
  service->ParseHtmlDirectory(
      html, base::BindOnce(
                [](std::unique_ptr<data_decoder::DataDecoder>,
                   data_decoder::DataDecoder::ValueParseCallback callback,
                   data_decoder::DataDecoder::ValueOrError decoded) {
                  std::move(callback).Run(std::move(decoded));
                },
                std::move(decoder), std::move(callback)));
}

}  // namespace

namespace internal {

// Transport seam for native tests: tests bind the real XmlParser implementation
// through its official mojom interface. Production always binds DataDecoder.
// No alternate HTML tokenizer or test-only production protocol exists here.
void ExtractUpdateHrefsWithDecoder(
    std::string html,
    base::OnceCallback<void(
        const std::string&,
        data_decoder::DataDecoder::ValueParseCallback)> decode,
    CatalogLinksCallback callback) {
  CHECK(callback);
  CHECK(base::SequencedTaskRunner::HasCurrentDefault());
  auto posted = base::BindPostTask(
      base::SequencedTaskRunner::GetCurrentDefault(), std::move(callback));
  if (html.empty() || html.size() > kCatalogHtmlBytes ||
      html.find('\0') != std::string::npos || !base::IsStringUTF8(html)) {
    std::move(posted).Run(CatalogLinks());
    return;
  }
  std::move(decode).Run(
      html, base::BindOnce(&OnHtmlDecoded, std::move(posted)));
}

}  // namespace internal

void ExtractUpdateHrefs(std::string html, CatalogLinksCallback callback) {
  internal::ExtractUpdateHrefsWithDecoder(
      std::move(html),
      base::BindOnce(&DecodeHtml, std::make_unique<data_decoder::DataDecoder>()),
      std::move(callback));
}

}  // namespace pen::update

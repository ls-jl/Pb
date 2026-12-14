// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// LinkLimitCountsDuplicatesAndEmptyHrefs, RootAndReleaseResultsFeedStrictCatalogUnchanged, CancelledControllerCanDropPostedReplySafely
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

#include "../embedder/pen_update_catalog_parser.h"
#include "../embedder/pen_update_model.h"

#include <memory>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "base/functional/bind.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/types/expected.h"
#include "base/values.h"
#include "services/data_decoder/public/cpp/data_decoder.h"
#include "services/data_decoder/xml_parser.h"
#include "testing/gtest/include/gtest/gtest.h"
#include "third_party/libxml/src/include/libxml/parser.h"

namespace pen::update {
namespace internal {
// Same production boundary and callback policy, with transport directed to the
// REAL utility XmlParser via its public mojom interface, not a shim tokenizer.
void ExtractUpdateHrefsWithDecoder(
    std::string html,
    base::OnceCallback<void(
        const std::string&,
        data_decoder::DataDecoder::ValueParseCallback)> decode,
    CatalogLinksCallback callback);
}  // namespace internal

namespace {

using DecodeCallback = data_decoder::DataDecoder::ValueParseCallback;
using Decoded = data_decoder::DataDecoder::ValueOrError;

void DecodeRealHtml(const std::string& html, DecodeCallback callback) {
  data_decoder::XmlParser parser;
  static_cast<data_decoder::mojom::XmlParser&>(parser).ParseHtmlDirectory(
      html, base::BindOnce(
                [](DecodeCallback callback, std::optional<base::Value> value,
                   const std::optional<std::string>& error) {
                  if (value) {
                    std::move(callback).Run(std::move(*value));
                  } else {
                    std::move(callback).Run(
                        base::unexpected(error.value_or("parse_failed")));
                  }
                }, std::move(callback)));
}

std::multiset<std::string> Hrefs(const CatalogLinks& result) {
  return {result.hrefs.begin(), result.hrefs.end()};
}

class UpdateCatalogParserTest : public testing::Test {
 protected:
  CatalogLinks Parse(std::string html) {
    CatalogLinks result;
    int callbacks = 0;
    base::RunLoop loop;
    internal::ExtractUpdateHrefsWithDecoder(
        std::move(html),
        base::BindOnce(
            [](int* calls, const std::string& html, DecodeCallback callback) {
              ++*calls;
              DecodeRealHtml(html, std::move(callback));
            }, &backend_calls_),
        base::BindOnce(
            [](CatalogLinks* result, int* calls, base::RunLoop* loop,
               CatalogLinks parsed) {
              ++*calls;
              *result = std::move(parsed);
              loop->Quit();
            }, &result, &callbacks, &loop));
    EXPECT_EQ(0, callbacks);  // Including invalid input and synchronous backend.
    loop.Run();
    base::RunLoop().RunUntilIdle();
    EXPECT_EQ(1, callbacks);
    return result;
  }

  base::SingleThreadTaskExecutor executor_;
  int backend_calls_ = 0;
};

TEST_F(UpdateCatalogParserTest, ToleratesDirectoryHtmlAndMixedCaseAttributes) {
  auto result = Parse(
      "<!doctype html><html><body><table><tr><td>"
      "<A HREF='1.2.3/'>release</A><tr><td><a href=2.0.0/>next"
      "<a title=missing>not a link</table>");
  ASSERT_TRUE(result.ok);
  EXPECT_EQ((std::multiset<std::string>{"1.2.3/", "2.0.0/"}), Hrefs(result));
}

TEST_F(UpdateCatalogParserTest, NoResolutionDecodingTrimmingOrDeduplication) {
  const std::vector<std::string> hrefs = {
      "../escape.amr", "./file.amr", "x/../file.amr", "%2e%2e/file.amr",
      "a%2fb.amr", "a%252fb.amr", "a\\b.amr", "//other/chromium/1.2.3/",
      "https://other/chromium/1.2.3/a.amr", " file.amr ",
      "file.amr?x=1#part", "", "same.amr", "same.amr"};
  std::string html = "<base href='https://not-the-server/rewritten/'>";
  for (const auto& href : hrefs) {
    html += "<a href='" + href + "'>link</a>";
  }
  auto result = Parse(html);
  ASSERT_TRUE(result.ok);
  EXPECT_EQ(std::multiset<std::string>(hrefs.begin(), hrefs.end()), Hrefs(result));
}

TEST_F(UpdateCatalogParserTest, CharacterReferencesRetainTraversalEvidence) {
  auto result = Parse(
      "<a href='&#46;&#46;/hidden.amr'>up</a>"
      "<a href='x?one=1&amp;two=2'>query</a>"
      "<a href='a&#x2f;..&#x2f;b.amr'>path</a>");
  ASSERT_TRUE(result.ok);
  EXPECT_EQ((std::multiset<std::string>{"../hidden.amr", "x?one=1&two=2",
                                       "a/../b.amr"}), Hrefs(result));
}

TEST_F(UpdateCatalogParserTest, NeverExecutesPageScriptsOrReadsNonAnchorHrefs) {
  auto result = Parse(
      "<script>throw new Error('must not run');"
      "const link = '<a href=script.amr>';</script>"
      "<style>/* <a href=style.amr> */</style>"
      "<!-- <a href=comment.amr> -->"
      "<link href=stylesheet.amr><img src=image.amr>"
      "<a data-href=not-an-href.amr>none</a><a href=actual.amr>real</a>");
  ASSERT_TRUE(result.ok);
  EXPECT_EQ((std::vector<std::string>{"actual.amr"}), result.hrefs);
}

TEST_F(UpdateCatalogParserTest, ValidEmptyDirectoryIsNotAParseFailure) {
  auto result = Parse("<!doctype html><html><body>No releases</body></html>");
  EXPECT_TRUE(result.ok);
  EXPECT_TRUE(result.hrefs.empty());
}

TEST_F(UpdateCatalogParserTest, ExactlyOneMiBIsAcceptedAndOversizeNeverDecoded) {
  std::string html = "<a href='1.2.3/'>release</a>";
  html.resize(kCatalogHtmlBytes, ' ');
  auto result = Parse(html);
  ASSERT_TRUE(result.ok);
  EXPECT_EQ((std::vector<std::string>{"1.2.3/"}), result.hrefs);
  const int before = backend_calls_;
  html += ' ';
  result = Parse(html);
  EXPECT_FALSE(result.ok);
  EXPECT_TRUE(result.hrefs.empty());
  EXPECT_EQ(before, backend_calls_);
}

TEST_F(UpdateCatalogParserTest, RejectsEmptyNulAndNonUtf8BeforeTransport) {
  for (auto html : {std::string(), std::string("<a href=x>") + '\0' + "<a href=y>",
                    std::string("<a href='") + '\xff' + "'>x</a>"}) {
    auto result = Parse(std::move(html));
    EXPECT_FALSE(result.ok);
    EXPECT_TRUE(result.hrefs.empty());
  }
  EXPECT_EQ(0, backend_calls_);
}

TEST_F(UpdateCatalogParserTest, LinkLimitCountsDuplicatesAndEmptyHrefs) {
  std::string html;
  for (size_t i = 0; i < kCatalogHrefLimit; ++i) {
    html += i % 2 ? "<a href=''>empty</a>" : "<a href='same.amr'>same</a>";
  }
  auto result = Parse(html);
  ASSERT_TRUE(result.ok);
  EXPECT_EQ(kCatalogHrefLimit, result.hrefs.size());
  result = Parse(html + "<a href='257.amr'>overflow</a>");
  EXPECT_FALSE(result.ok);
  EXPECT_TRUE(result.hrefs.empty());
}

TEST_F(UpdateCatalogParserTest, MissingHrefAnchorsDoNotConsumeLinkBudget) {
  std::string html = "<html><body>";
  for (int i = 0; i < 1000; ++i) {
    html += "<a title='not a link'>x</a>";
  }
  auto result = Parse(html + "<a href='release_note.md'>note</a></body></html>");
  ASSERT_TRUE(result.ok);
  EXPECT_EQ((std::vector<std::string>{"release_note.md"}), result.hrefs);
}

TEST_F(UpdateCatalogParserTest, BackendHrefLimitFailsClosedWithoutPartialList) {
  const std::string prefix = "<a href=good.amr>good</a><a href='";
  auto result = Parse(prefix + std::string(4096, 'x') + "'>long</a>");
  ASSERT_TRUE(result.ok);
  EXPECT_EQ(2u, result.hrefs.size());
  result = Parse(prefix + std::string(4097, 'x') + "'>too long</a>");
  EXPECT_FALSE(result.ok);
  EXPECT_TRUE(result.hrefs.empty());
}

TEST_F(UpdateCatalogParserTest, EntityDeclarationsAreRejectedByRealBackend) {
  auto result = Parse(
      "<!DOCTYPE html [<!ENTITY payload SYSTEM 'file:///etc/passwd'>]>"
      "<a href='&payload;'>must not expand</a>");
  EXPECT_FALSE(result.ok);
  EXPECT_TRUE(result.hrefs.empty());
  EXPECT_EQ(1, backend_calls_);
}

int external_loads = 0;
xmlParserInputPtr RejectExternalResource(const char*, const char*,
                                         xmlParserCtxtPtr) {
  ++external_loads;
  return nullptr;
}

TEST_F(UpdateCatalogParserTest, HtmlDoctypeDoesNotLoadExternalResources) {
  auto previous = xmlGetExternalEntityLoader();
  external_loads = 0;
  xmlSetExternalEntityLoader(&RejectExternalResource);
  auto result = Parse(
      "<!DOCTYPE html SYSTEM 'https://must-not-fetch.invalid/external.dtd'>"
      "<a href=browser.amr>package</a>");
  xmlSetExternalEntityLoader(previous);
  ASSERT_TRUE(result.ok);
  EXPECT_EQ(0, external_loads);
  EXPECT_EQ((std::vector<std::string>{"browser.amr"}), result.hrefs);
}

TEST_F(UpdateCatalogParserTest, InvalidServiceRepliesNeverReturnPartialLinks) {
  std::vector<Decoded> replies;
  replies.emplace_back(base::unexpected(std::string("service disconnected")));
  replies.emplace_back(base::Value("not a list"));
  base::ListValue mixed;
  mixed.Append("good.amr");
  mixed.Append(42);
  replies.emplace_back(base::Value(std::move(mixed)));
  base::ListValue nul;
  nul.Append(std::string("a\0.amr", 6));
  replies.emplace_back(base::Value(std::move(nul)));
  base::ListValue invalid_utf8;
  invalid_utf8.Append(std::string(1, '\xff'));
  replies.emplace_back(base::Value(std::move(invalid_utf8)));
  for (auto& reply : replies) {
    CatalogLinks result;
    int callbacks = 0;
    base::RunLoop loop;
    internal::ExtractUpdateHrefsWithDecoder(
        "<html></html>",
        base::BindOnce([](Decoded reply, const std::string&, DecodeCallback cb) {
          std::move(cb).Run(std::move(reply));
        }, std::move(reply)),
        base::BindOnce([](CatalogLinks* out, int* calls, base::RunLoop* loop,
                          CatalogLinks links) {
          ++*calls;
          *out = std::move(links);
          loop->Quit();
        }, &result, &callbacks, &loop));
    EXPECT_EQ(0, callbacks);
    loop.Run();
    EXPECT_EQ(1, callbacks);
    EXPECT_FALSE(result.ok);
    EXPECT_TRUE(result.hrefs.empty());
  }
}

TEST_F(UpdateCatalogParserTest, RootAndReleaseResultsFeedStrictCatalogUnchanged) {
  const std::string root = "https://updates.example/chromium/";
  const auto current = *Version::Parse("1.0.0");
  const auto release = *Version::Parse("1.2.3");
  Catalog catalog(root, current);
  auto roots = Parse(
      "<a href=1.2.3/>release</a><a href=../1.9.0/>up</a>"
      "<a href=https://evil.example/chromium/2.0.0/>outside</a>");
  ASSERT_TRUE(roots.ok);
  for (const auto& href : roots.hrefs) {
    catalog.AddVersionHref(href);
  }
  ASSERT_EQ(1u, catalog.releases().size());
  auto files = Parse(
      "<base href='https://evil.example/'>"
      "<a href=browser.amr>package</a><a href=release_note.md>note</a>"
      "<a href=../release_note.md>up</a><a href=./other.amr>dot</a>"
      "<a href=release_note>old name</a><a href=release_note.md?raw>query</a>"
      "<a href=%2e%2e/escape.amr>encoded</a>"
      "<a href=https://evil.example/chromium/1.2.3/evil.amr>outside</a>");
  ASSERT_TRUE(files.ok);
  int accepted = 0;
  for (const auto& href : files.hrefs) {
    accepted += catalog.AddReleaseHref(release, href);
  }
  EXPECT_EQ(2, accepted);
  EXPECT_EQ((std::set<std::string>{root + "1.2.3/browser.amr"}),
            catalog.releases().at(release).amr_urls);
  EXPECT_EQ(LinkKind::kReleaseNote,
            ClassifyHref(root, root + "1.2.3/", "release_note.md").kind);
}

class Controller final {
 public:
  explicit Controller(int* calls) : calls_(calls) {}
  void OnLinks(CatalogLinks) { ++*calls_; }
  base::WeakPtr<Controller> GetWeakPtr() { return weak_.GetWeakPtr(); }

 private:
  raw_ptr<int> calls_;
  base::WeakPtrFactory<Controller> weak_{this};
};

TEST_F(UpdateCatalogParserTest, CancelledControllerCanDropPostedReplySafely) {
  int calls = 0;
  auto controller = std::make_unique<Controller>(&calls);
  internal::ExtractUpdateHrefsWithDecoder(
      "<a href=1.2.3/>release</a>", base::BindOnce(&DecodeRealHtml),
      base::BindOnce(&Controller::OnLinks, controller->GetWeakPtr()));
  controller.reset();
  base::RunLoop().RunUntilIdle();
  EXPECT_EQ(0, calls);
}

}  // namespace
}  // namespace pen::update

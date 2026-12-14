// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/navigation
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_extension_package.h"
#include "pen_browser/pen_extension_catalog.h"
#include "pen_browser/pen_session_restore.h"
#include "base/json/json_reader.h"
#include "base/values.h"
#include <cstdio>
#include "base/at_exit.h"
#include "base/command_line.h"
#include "base/files/file_util.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "components/crx_file/crx_creator.h"
#include "crypto/keypair.h"
#include "url/url_util.h"

int main(int argc,char** argv) {
  base::AtExitManager exit;
  base::CommandLine::Init(argc,argv);
  base::SingleThreadTaskExecutor tasks;
  const auto arguments=base::CommandLine::ForCurrentProcess()->GetArgs();
  if(arguments.size()!=3)return 2;
  const base::FilePath source(arguments[0]),profile(arguments[1]);
  if(arguments[2].starts_with("navigation-")) {
    url::ScopedSchemeRegistryForTests schemes;
    url::AddStandardScheme("chrome-extension",url::SCHEME_WITH_HOST);
    const GURL requested(arguments[0]);
    const bool accepted=pen::RestorableExtensionNavigation(requested);
    if(arguments[2]=="navigation-user")
      return accepted && pen::UserUrl(arguments[0],{})==requested.spec()?0:15;
    if(arguments[2]=="navigation-normalized")
      return accepted && requested.spec()=="chrome-extension://"+std::string(requested.host())+"/app.html"?0:16;
    return accepted==(arguments[2]=="navigation-accept")?0:14;
  }
  if(arguments[2].starts_with("catalog-")) {
    std::string bytes;if(!base::ReadFileToString(profile,&bytes))return 10;
    const auto model=base::JSONReader::ReadDict(bytes,base::JSON_PARSE_RFC);if(!model)return 11;
    const auto* index=model->FindString("index");const auto* detail=model->FindString("detail");
    const auto root=pen::catalog::SourceRoot(arguments[0]);
    auto parsed=index?pen::catalog::ParseIndex(root,*index):std::nullopt;
    bool accepted=parsed.has_value();
    if(accepted && detail)accepted=!parsed->entries.empty() && pen::catalog::ParseDetail(root,parsed->entries[0],*detail).has_value();
    return accepted==(arguments[2]=="catalog-accept")?0:12;
  }
  if(arguments[2]=="sign") {
    const auto key=crypto::keypair::PrivateKey::GenerateRsa2048();
    return crx_file::Create(profile,source,key)==crx_file::CreatorResult::OK?0:3;
  }
  if(arguments[2]=="cleanup")
    return pen::CleanupLocalExtensionPackages(profile,{source})?0:9;
  base::FilePath retired;
  {
    auto package=pen::PrepareLocalExtensionPackage(source,profile);
    if(!package.has_value()) {
      base::RunLoop().RunUntilIdle();
      std::printf("rejected\n");
      return arguments[2]=="reject"?0:4;
    }
    if(arguments[2]=="reject" || !pen::VerifyLocalExtensionPackage(*package))return 5;
    retired=package->directory->GetPath();
    if(arguments[2]=="signed" && package->signed_id.size()!=32)return 6;
    if(!base::DirectoryExists(source) && (package->archive_size<=0 || package->archive_sha256.size()!=64))return 13;
    if(arguments[2]=="tamper") {
      if(!base::WriteFile(retired.AppendASCII("content").AppendASCII("manifest.json"),"{}") ||
          pen::VerifyLocalExtensionPackage(*package))return 7;
    }
  }
  base::RunLoop().RunUntilIdle();
  if(base::PathExists(retired))return 8;
  std::printf("prepared and retired\n");
  return 0;
}

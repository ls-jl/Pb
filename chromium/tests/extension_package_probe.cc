// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_extension_package.h"
#include <cstdio>
#include "base/at_exit.h"
#include "base/command_line.h"
#include "base/files/file_util.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "components/crx_file/crx_creator.h"
#include "crypto/keypair.h"

int main(int argc,char** argv) {
  base::AtExitManager exit;
  base::CommandLine::Init(argc,argv);
  base::SingleThreadTaskExecutor tasks;
  const auto arguments=base::CommandLine::ForCurrentProcess()->GetArgs();
  if(arguments.size()!=3)return 2;
  const base::FilePath source(arguments[0]),profile(arguments[1]);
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

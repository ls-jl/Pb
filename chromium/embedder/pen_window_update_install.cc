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
#include "pen_browser/pen_window.h"
#include "base/command_line.h"
#include "base/containers/span.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/json/json_writer.h"
#include "base/path_service.h"
#include "base/process/launch.h"
#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace pen {
void Window::PrepareUpdateInstall(base::FilePath path, update::ArchiveResult archive) {
  const auto* command = base::CommandLine::ForCurrentProcess();
  const auto work = command->GetSwitchValuePath("pen-workdir");
  const auto& snapshot = update_controller_->snapshot();
  base::DictValue job;
  job.Set("schema","1"); job.Set("appid",update::kUpdateAppId);
  job.Set("operation",snapshot.operation);job.Set("current",snapshot.current);
  job.Set("target",archive.target_version.ToString());
  job.Set("session",command->GetSwitchValueASCII("pen-session"));
  job.Set("generation",command->GetSwitchValueASCII("pen-control-generation"));
  job.Set("supervisor",std::to_string(getppid()));job.Set("sha256",archive.archive_sha256);
  job.Set("prepare_parent",std::to_string(getpid()));
  job.Set("contract",archive.launch_contract_sha256);job.Set("bytes",std::to_string(archive.archive_size));
  job.Set("stage","prepared");job.Set("reopen","1");job.Set("candidate",path.value());
  for (const auto& file : archive.files) {
    if (file.path == "assets/browser-runtime/pen_browser") job.Set("engine",file.sha256);
    if (file.path == "assets/browser-app.json") job.Set("app",file.sha256);
    if (file.path == "assets/browser-jsapi-build.json") job.Set("jsapi_build",file.sha256);
    if (file.path == "libs/libjsapi_browser_12345.so") job.Set("jsapi",file.sha256);
  }
  base::FilePath executable;
  if (!base::PathService::Get(base::FILE_EXE,&executable)) {
    update_controller_->InstallFailed("update_install_unavailable");return;
  }
  const auto id=snapshot.operation;
  const bool posted=io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](base::FilePath work,base::FilePath executable,std::string id,base::DictValue job) {
        const auto bytes=base::WriteJson(job);if(!bytes)return false;
        base::ScopedFD directory(open(work.AppendASCII("updates").value().c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC));
        struct stat st{};
        if(!directory.is_valid()||fstat(directory.get(),&st)||st.st_uid!=geteuid()||(st.st_mode&0777)!=0700)return false;
        const auto name="prepare-"+id+".json";
        base::ScopedFD file(openat(directory.get(),name.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600));
        if(!file.is_valid())return false;
        bool saved=true;
        for(size_t at=0;at<bytes->size();) {
          const auto remaining=base::span(*bytes).subspan(at);
          const auto n=write(file.get(),remaining.data(),remaining.size());
          if(n<0&&errno==EINTR)continue;
          if(n<=0){saved=false;break;}at+=static_cast<size_t>(n);
        }
        saved=saved&&!fsync(file.get())&&!fsync(directory.get());
        int result=-1;
        if(saved) {
          base::LaunchOptions options;options.clear_environment=true;
          options.environment={{"PATH","/usr/bin:/bin"},{"HOME","/"},{"LANG","C"},{"LC_ALL","C"}};
          auto process=base::LaunchProcess(std::vector<std::string>{
              executable.DirName().AppendASCII("pen-update-verify").value(),"prepare",work.value(),id},options);
          saved=process.IsValid()&&process.WaitForExitWithTimeout(base::Seconds(120),&result)&&result==0;
          if(process.IsValid()&&result<0)process.Terminate(1,true);
        }
        unlinkat(directory.get(),name.c_str(),0);fsync(directory.get());
        return saved;
      },work,executable,id,std::move(job)),base::BindOnce(
      [](base::WeakPtr<Window> self,bool ok) {
        if(!self||self->closing_||self->exiting_||self->updates_stopped_)return;
        if(!ok){self->update_controller_->InstallFailed("update_storage_failed");return;}
        self->Exit(71);
      },weak_factory_.GetWeakPtr()));
  if(!posted)update_controller_->InstallFailed("update_storage_failed");
}
} // namespace pen

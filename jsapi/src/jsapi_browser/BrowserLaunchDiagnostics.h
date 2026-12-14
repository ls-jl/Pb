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
#pragma once
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <poll.h>
#include <spawn.h>
#include <string>
#include <utility>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

namespace browser {
// HaasUI can extract a sealed 0600 resource as 0644. Fix only that known
// owner-only credential's metadata via its fd, before any reader opens it.
inline bool secureLaunchCredential(const std::string& assets,std::string* contents=nullptr){
    if(contents)contents->clear();
    int dir=open(assets.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(dir<0)return false;
    int fd=openat(dir,"browser-log-upload.json",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    close(dir);
    if(fd<0)return false;
    struct stat st{};
    bool ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        st.st_nlink==1 && st.st_size>0 && st.st_size<=8192 &&
        ((st.st_mode&07777)==0600 || ((st.st_mode&07777)==0644 && fchmod(fd,0600)==0));
    if(ok && contents){
        std::string bytes(static_cast<size_t>(st.st_size),'\0');
        size_t offset=0;
        while(offset<bytes.size()){
            ssize_t n=read(fd,&bytes[offset],bytes.size()-offset);
            if(n<0 && errno==EINTR)continue;
            if(n<=0){ok=false;break;}
            offset+=static_cast<size_t>(n);
        }
        if(ok)*contents=std::move(bytes);
    }
    close(fd);return ok;
}

// The app owns the write end. Closing it (including host death) ends capture.
// Worker argv contains no bearer, destination, feedback text or device ID.
class LaunchDiagnostics {
public:
    ~LaunchDiagnostics(){stop();}
    void stop(){
        if(fd_>=0)close(fd_);
        fd_=-1;
    }
    bool active()const{
        pollfd p{fd_,0,0};return fd_>=0 && poll(&p,1,0)==0;
    }
    bool open(const std::string& work,const std::string& assets,const std::string& code,const std::string& epoch,bool manual=false){
        if(fd_>=0)return true;
        const std::string exe=assets+"/browser-runtime/libexec/pen-launch-diag";
        struct stat st{};
        if(lstat(exe.c_str(),&st)||!S_ISREG(st.st_mode)||
            (access(exe.c_str(),X_OK)&&chmod(exe.c_str(),0755)))return false;
        int fds[2];if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,fds))return false;
        posix_spawn_file_actions_t a;
        bool initialized=posix_spawn_file_actions_init(&a)==0;
        char* args[]={const_cast<char*>(exe.c_str()),const_cast<char*>(work.c_str()),const_cast<char*>(assets.c_str()),
            const_cast<char*>(code.c_str()),const_cast<char*>(epoch.c_str()),
            manual?const_cast<char*>("--manual"):nullptr,nullptr};
        // Do not inherit a Mali preload, debug, TLS-keylog or alternate CA environment.
        char path[]="PATH=/usr/bin:/bin";char* env[]={path,nullptr};
        pid_t pid=-1;
        bool ok=initialized && !posix_spawn_file_actions_adddup2(&a,fds[1],0) &&
            !posix_spawn_file_actions_addopen(&a,1,"/dev/null",O_WRONLY,0) &&
            !posix_spawn_file_actions_adddup2(&a,1,2) && !posix_spawn(&pid,exe.c_str(),&a,nullptr,args,env);
        if(initialized)posix_spawn_file_actions_destroy(&a);
        close(fds[1]);
        if(!ok){close(fds[0]);return false;}
        // Only wait for the tiny fork-and-exit trampoline, not the sampler,
        // TLS, retry deadlines or shutdown. Do not detach DSO-owned threads
        // into Falcon: its application can be unloaded while they are waiting.
        int status=0;pid_t result;
        do{result=waitpid(pid,&status,0);}while(result<0 && errno==EINTR);
        if((result<0 && errno!=ECHILD) || (result>=0 && (!WIFEXITED(status)||WEXITSTATUS(status)))){
            close(fds[0]);return false;
        }
        fd_=fds[0];
        return true;
    }
    void click(){
        timespec t{};
        if(fd_<0||clock_gettime(CLOCK_MONOTONIC,&t))return;
        uint64_t ts=uint64_t(t.tv_sec)*1000000000+t.tv_nsec;
        if(send(fd_,&ts,sizeof(ts),MSG_DONTWAIT|MSG_NOSIGNAL)!=(ssize_t)sizeof(ts))stop();
    }
private:
    int fd_=-1;
};
}

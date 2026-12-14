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
#include "BrowserSpawn.h"
#include "../../../chromium/shared/pen-run-evidence.h"
#include "../../../chromium/shared/pen-run-log.h"

#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

extern char** environ;

namespace browser {
namespace process {
namespace {
bool safePath(const std::string& path)
{
    return !path.empty() && path[0] == '/' && path.size() < 4096
        && path.find('\0') == std::string::npos
        && path.find('\n') == std::string::npos && path.find('\r') == std::string::npos;
}

bool privateName(const std::string& name)
{
    return name == "browser-session" || name == "browser-ready"
        || name == "browser-stop.request" || name == "input-enabled"
        || name == "launcher-diagnostics-request" || name == "launcher-diagnostics-status"
        || name == "parent-display-status";
}

int openDirectory(const std::string& path)
{
    return pen::run_evidence::OpenDirectory(path);
}

void recordStartFailure(const std::string& workdir)
{
    pen::run_log::Journal(workdir).Append("Pen local: supervisor-start-failed", true);
    const auto session = readSessionValue(workdir, "browser-session");
    if (session.size() != 32 || session.find_first_not_of("0123456789abcdef") != std::string::npos) return;
    const std::string receipt = "{\"reason\":\"start_failed\",\"code\":2,\"session\":\"" + session +
        "\",\"shutdown\":\"incomplete\",\"everReady\":false}";
    int directory = openDirectory(workdir);
    if (directory >= 0) {
        // The supervisor may already have published a more specific startup
        // failure, including while this fallback's stage is being written.
        pen::run_evidence::Publish(directory, "browser-exit.json", receipt,
            pen::run_evidence::PublishMode::kIfAbsent);
        close(directory);
    }
}

bool scrubEnvironment(const std::string& key)
{
    return key == "LD_LIBRARY_PATH" || key == "LD_PRELOAD" || key == "LD_AUDIT"
        || key == "LIBGL_DRIVERS_PATH" || key == "GBM_BACKENDS_PATH"
        || key == "GBM_BACKEND" || key == "GALLIUM_DRIVER"
        || key == "MESA_LOADER_DRIVER_OVERRIDE" || key == "LIBGL_ALWAYS_SOFTWARE"
        || key == "GBM_ALWAYS_SOFTWARE" || key.compare(0, 9, "CHROMIUM_") == 0;
}
} // namespace

bool newSessionId(std::string& id)
{
    unsigned char bytes[16];
    int fd = open("/dev/urandom", O_RDONLY | O_CLOEXEC);
    if (fd < 0) return false;
    size_t offset = 0;
    while (offset < sizeof(bytes)) {
        ssize_t n = read(fd, bytes + offset, sizeof(bytes) - offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) { close(fd); return false; }
        offset += static_cast<size_t>(n);
    }
    close(fd);
    static const char digits[] = "0123456789abcdef";
    id.clear();
    for (unsigned char byte : bytes) { id += digits[byte >> 4]; id += digits[byte & 15]; }
    return true;
}

bool writeSessionValue(const std::string& workdir, const std::string& name, const std::string& value)
{
    if (!privateName(name) || value.empty() || value.size() > 4096) return false;
    int directory = openDirectory(workdir);
    if (directory < 0) return false;
    std::string nonce;
    if (!newSessionId(nonce)) { close(directory); return false; }
    const std::string stage = name + "." + nonce;
    int fd = openat(directory, stage.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    bool ok = fd >= 0;
    size_t offset = 0;
    while (ok && offset < value.size()) {
        ssize_t n = write(fd, value.data() + offset, value.size() - offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) ok = false;
        else offset += static_cast<size_t>(n);
    }
    if (ok) ok = fsync(fd) == 0;
    if (fd >= 0) close(fd);
    if (ok) ok = renameat(directory, stage.c_str(), directory, name.c_str()) == 0;
    if (ok) ok = fsync(directory) == 0;
    unlinkat(directory, stage.c_str(), 0);
    close(directory);
    return ok;
}

std::string readSessionValue(const std::string& workdir, const std::string& name)
{
    if (!privateName(name) && name != "browser-renderer" &&
        name != "launch-consent" && name != "launch-status" &&
        name != "manual-upload" && name != "run-log-status" && name != "display-generation") return {};
    int directory = openDirectory(workdir);
    if (directory < 0) return {};
    int fd = openat(directory, name.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    close(directory);
    struct stat st;
    std::string value;
    if (fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
        && (st.st_mode & 0777) == 0600 && st.st_size > 0 && st.st_size <= 4096) {
        value.resize(static_cast<size_t>(st.st_size));
        size_t offset = 0;
        while (offset < value.size()) {
            ssize_t n = read(fd, &value[offset], value.size() - offset);
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) { value.clear(); break; }
            offset += static_cast<size_t>(n);
        }
    }
    if (fd >= 0) close(fd);
    return value;
}

bool keyboardResponseSessionMatches(const std::string& workdir, const std::string& session)
{
    return session.size() == 32 && session.find_first_not_of("0123456789abcdef") == std::string::npos
        && session == readSessionValue(workdir, "browser-session");
}

bool preservePreviousRun(const std::string& workdir, bool consumeReceipt,
    std::string& receipt, std::string& error)
{
    return pen::run_evidence::Preserve(workdir, consumeReceipt, receipt, error);
}

bool spawnSupervisor(const std::string& runtime, const std::string& workdir,
    const std::string& log, const std::string& url,
    const std::map<std::string, std::string>& overrides,
    Identity& identity, std::string& error)
{
    if (!safePath(runtime) || !safePath(workdir) || log != workdir + "/chromium.log"
        || url.find('\0') != std::string::npos || url.size() > 16384) {
        error = "invalid supervisor paths or URL"; return false;
    }
    int directory = openDirectory(workdir);
    if (directory < 0) { error = "workdir must be an owned 0700 directory"; return false; }
    close(directory);
    std::map<std::string, std::string> environment;
    for (char** entry = environ; entry && *entry; ++entry) {
        std::string value(*entry);
        size_t separator = value.find('=');
        if (separator != std::string::npos && !scrubEnvironment(value.substr(0, separator)))
            environment[value.substr(0, separator)] = value.substr(separator + 1);
    }
    for (const auto& item : overrides) {
        if (item.first.empty() || item.first.find_first_of("=\n\r") != std::string::npos
            || item.first.find('\0') != std::string::npos || item.second.find('\0') != std::string::npos) {
            error = "invalid supervisor environment"; return false;
        }
        environment[item.first] = item.second;
    }
    std::vector<std::string> values;
    for (const auto& item : environment) values.push_back(item.first + "=" + item.second);
    std::vector<char*> env;
    for (std::string& value : values) env.push_back(&value[0]);
    env.push_back(nullptr);
    const std::string helper = runtime + "/libexec/browser-spawn";
    std::vector<std::string> arguments = {helper, std::to_string(getpid()), runtime, url};
    std::vector<char*> argv;
    for (std::string& value : arguments) argv.push_back(&value[0]);
    argv.push_back(nullptr);
    std::string receipt;
    if (!preservePreviousRun(workdir, true, receipt, error)) return false;
    pen::run_log::Journal journal(workdir);
    journal.Append("Pen local: browser-session="+readSessionValue(workdir,"browser-session"),true);
    directory=openDirectory(workdir);
    if(directory>=0){pen::private_state::Atomic(directory,"run-log-status","starting");close(directory);}
    int channel[2]={-1,-1};int logFd=-1;
    if(pipe2(channel,O_CLOEXEC|O_NONBLOCK)==0){
        posix_spawn_file_actions_t writer;
        bool initialized=posix_spawn_file_actions_init(&writer)==0;
        std::string program=runtime+"/libexec/pen-launch-diag";
        char* writerArgs[]={const_cast<char*>(program.c_str()),const_cast<char*>("--record"),
            const_cast<char*>(workdir.c_str()),nullptr};
        char writerPath[]="PATH=/usr/bin:/bin";char* writerEnv[]={writerPath,nullptr};
        pid_t writerPid=-1;
        bool ok=initialized && !posix_spawn_file_actions_adddup2(&writer,channel[0],0) &&
            !posix_spawn_file_actions_addopen(&writer,1,"/dev/null",O_WRONLY,0) &&
            !posix_spawn_file_actions_adddup2(&writer,1,2) &&
            !posix_spawn(&writerPid,program.c_str(),&writer,nullptr,writerArgs,writerEnv);
        if(initialized)posix_spawn_file_actions_destroy(&writer);
        close(channel[0]);
        int status=0;pid_t waited=-1;
        if(ok){do{waited=waitpid(writerPid,&status,0);}while(waited<0 && errno==EINTR);}
        ok=ok && ((waited<0 && errno==ECHILD) || (waited>=0 && WIFEXITED(status) && WEXITSTATUS(status)==0));
        if(ok)logFd=channel[1];else close(channel[1]);
    }
    if(logFd<0){
        journal.Append("Pen local: recorder-start-failed",true);
        int d=openDirectory(workdir);
        if(d>=0){pen::private_state::Atomic(d,"run-log-status","storage");close(d);}
        logFd=open("/dev/null",O_WRONLY|O_CLOEXEC);
    }
    if (logFd >= 0 && logFd <= STDERR_FILENO) {
        int duplicate = fcntl(logFd, F_DUPFD_CLOEXEC, STDERR_FILENO + 1);
        close(logFd);
        logFd = duplicate;
    }
    if(logFd<0){error="cannot initialize browser output";return false;}
    posix_spawn_file_actions_t actions;
    int result = posix_spawn_file_actions_init(&actions);
    const bool initialized = result == 0;
    if (!result) result = posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0);
    if (!result) result = posix_spawn_file_actions_adddup2(&actions, logFd, STDOUT_FILENO);
    if (!result) result = posix_spawn_file_actions_adddup2(&actions, logFd, STDERR_FILENO);
    pid_t pid = -1;
    if (!result) result = posix_spawn(&pid, helper.c_str(), &actions, nullptr, argv.data(), env.data());
    if (initialized) posix_spawn_file_actions_destroy(&actions);
    close(logFd);
    if (result) { recordStartFailure(workdir); error = std::string("posix_spawn failed: ") + std::strerror(result); return false; }
    for (int attempt = 0; attempt < 20; ++attempt) {
        if (captureIdentity(pid, runtime, workdir, identity) && identity.processGroup == pid)
            return true;
        int status = 0;
        if (waitpid(pid, &status, WNOHANG) == pid) {
            recordStartFailure(workdir); error = "browser spawn helper exited before supervisor startup"; return false;
        }
        usleep(10000);
    }
    kill(pid, SIGTERM);
    recordStartFailure(workdir);
    error = "browser supervisor process group was not established";
    return false;
}

bool requestSupervisorStop(const Identity& identity)
{
    // Signal only the supervisor: it stops/reaps its child groups before module
    // cleanup. Never wait on the MiniApp UI thread or detach module-owned code.
    return identityMatchesRunningProcess(identity) && kill(identity.pid, SIGTERM) == 0;
}

bool requestSessionStop(const Identity& identity, const std::string& session)
{
    if (session.size() != 32 || session.find_first_not_of("0123456789abcdef") != std::string::npos) return false;
    int directory = openDirectory(identity.workdir);
    if (directory < 0) return false;
    int fd = openat(directory, "browser-host.lock", O_CREAT | O_RDWR | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, 0600);
    struct stat st;
    bool ok = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
        && (st.st_mode & 0777) == 0600 && !flock(fd, LOCK_EX | LOCK_NB);
    // Serialize with startBrowser: neither a stale callback nor a concurrent
    // replacement may turn an old stop into authority over a newer session.
    if (ok) ok = readSessionValue(identity.workdir, "browser-session") == session
        && identityMatchesRunningProcess(identity)
        && (readSessionValue(identity.workdir, "browser-stop.request") == session
            || writeSessionValue(identity.workdir, "browser-stop.request", session));
    // The durable marker is the handoff; the signal only wakes the owner sooner.
    if (ok) requestSupervisorStop(identity);
    if (fd >= 0) close(fd);
    close(directory);
    return ok;
}

bool setSessionVisibility(const std::string& workdir, const std::string& session, bool visible)
{
    if (session.size() != 32 || session.find_first_not_of("0123456789abcdef") != std::string::npos) return false;
    int directory = openDirectory(workdir);
    if (directory < 0) return false;
    int fd = openat(directory, "browser-host.lock", O_CREAT | O_RDWR | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, 0600);
    struct stat st;
    bool ok = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
        && (st.st_mode & 0777) == 0600 && !flock(fd, LOCK_EX | LOCK_NB);
    if (ok) ok = readSessionValue(workdir, "browser-session") == session
        && writeSessionValue(workdir, "input-enabled", visible ? "1" : "0");
    if (fd >= 0) close(fd);
    close(directory);
    return ok;
}
} // namespace process
} // namespace browser

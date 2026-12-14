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
#include "../shared/pen-run-evidence.h"
#include <cassert>
#include <chrono>
#include <csignal>
#include <fcntl.h>
#include <fstream>
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/wait.h>
#include <unistd.h>

using namespace browser::process;
static void WritePrivate(const std::string& path, const std::string& text) {
    std::ofstream out(path); out << text; out.close(); assert(out.good());
    assert(chmod(path.c_str(), 0600) == 0);
}
static std::string Read(const std::string& path) {
    std::ifstream in(path);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}
int main(int argc, char** argv)
{
    assert(argc == 2);
    const std::string runtime(argv[1]), workdir = runtime + "/var";
    std::string session, error;
    assert(newSessionId(session) && session.size() == 32);
    assert(!keyboardResponseSessionMatches(workdir,""));  // No sessionless replies before launch.
    assert(!keyboardResponseSessionMatches(workdir,session));
    assert(writeSessionValue(workdir, "browser-session", session));
    assert(readSessionValue(workdir, "browser-session") == session);
    assert(keyboardResponseSessionMatches(workdir,session));
    assert(!keyboardResponseSessionMatches(workdir,""));
    assert(!keyboardResponseSessionMatches(workdir,std::string(32,'z')));
    assert(chmod((workdir+"/browser-session").c_str(),0644)==0);
    assert(!keyboardResponseSessionMatches(workdir,session));
    assert(!keyboardResponseSessionMatches(workdir,""));
    assert(chmod((workdir+"/browser-session").c_str(),0600)==0);
    assert(setSessionVisibility(workdir, session, true));
    assert(readSessionValue(workdir, "input-enabled") == "1");
    assert(!setSessionVisibility(workdir, std::string(32, 'z'), false));
    assert(readSessionValue(workdir, "input-enabled") == "1");
    std::string next;
    assert(newSessionId(next) && writeSessionValue(workdir, "browser-session", next));
    assert(!keyboardResponseSessionMatches(workdir,session));
    assert(keyboardResponseSessionMatches(workdir,next));
    assert(writeSessionValue(workdir, "input-enabled", "0"));
    assert(!setSessionVisibility(workdir, session, true));
    assert(readSessionValue(workdir, "input-enabled") == "0");
    assert(writeSessionValue(workdir, "browser-session", session));
    assert(!writeSessionValue(workdir, "../../escape", "x"));
    assert(symlink("browser-session", (workdir + "/browser-ready").c_str()) == 0);
    assert(readSessionValue(workdir, "browser-ready").empty());
    assert(unlink((workdir + "/browser-ready").c_str()) == 0);
    assert(writeSessionValue(workdir, "browser-ready", "old-session"));
    assert(readSessionValue(workdir, "browser-ready") != session);
    assert(chmod((workdir + "/browser-ready").c_str(), 0644) == 0);
    assert(readSessionValue(workdir, "browser-ready").empty());
    assert(chmod((workdir + "/browser-ready").c_str(), 0600) == 0);
    const auto liveReceipt = workdir + "/browser-exit.json";
    const auto bundle = workdir + "/browser.previous-run.json";
    const auto receipt = "{\"reason\":\"crash\",\"code\":139,\"session\":\"" + session + "\",\"everReady\":true}";
    WritePrivate(workdir + "/chromium.log", std::string(128 * 1024, 'x') + "\nPen EGL output creation failed\n");
    WritePrivate(workdir + "/weston.log", "synthetic private compositor log\n");
    WritePrivate(liveReceipt, receipt);
    std::string archived;
    std::string evidenceError;
    assert(pen::run_evidence::PreserveRestart(workdir, session, 0, 73, false, false, false, evidenceError));
    assert(Read(liveReceipt) == receipt && access(bundle.c_str(), F_OK) != 0); // First loop: no restart, no archive.
    assert(!pen::run_evidence::PreserveRestart(workdir, session, 1, 73, false, false, true, evidenceError));
    assert(Read(liveReceipt) == receipt && access(bundle.c_str(), F_OK) != 0); // Cleanup incomplete.
    int evidenceDirectory = pen::run_evidence::OpenDirectory(workdir);
    assert(evidenceDirectory >= 0);
    assert(pen::run_evidence::Publish(evidenceDirectory, "browser-exit.json", "generic fallback",
        pen::run_evidence::PublishMode::kIfAbsent));
    assert(Read(liveReceipt) == receipt); // Specific receipt always wins, including EEXIST publication.
    close(evidenceDirectory);
    assert(preservePreviousRun(workdir, true, archived, error) && archived == receipt);
    assert(access(liveReceipt.c_str(), F_OK) != 0);
    const auto prior = Read(bundle);
    assert(!prior.empty() && prior.size() < 272 * 1024);
    assert(Read(workdir + "/chromium.log").size() > 128 * 1024); // Not truncated by archival.
    evidenceDirectory = pen::run_evidence::OpenDirectory(workdir);
    assert(evidenceDirectory >= 0);
    assert(pen::run_evidence::Publish(evidenceDirectory, "browser-exit.json", receipt,
        pen::run_evidence::PublishMode::kIfAbsent));
    struct stat published{};
    assert(lstat(liveReceipt.c_str(), &published) == 0 && published.st_nlink == 1);
    assert(access((workdir + "/.browser.previous-run.tmp").c_str(), F_OK) != 0);
    assert(!pen::run_evidence::Publish(evidenceDirectory, "browser-exit.json", std::string(4097, 'x')));
    assert(Read(liveReceipt) == receipt);
    close(evidenceDirectory);
    WritePrivate(liveReceipt, receipt);
    const auto stage = workdir + "/.browser.previous-run.tmp";
    assert(symlink("browser-session", stage.c_str()) == 0);
    assert(!preservePreviousRun(workdir, true, archived, error));
    assert(Read(bundle) == prior && Read(liveReceipt) == receipt);
    assert(readSessionValue(workdir, "browser-session") == session);
    assert(unlink(stage.c_str()) == 0);
    assert(preservePreviousRun(workdir, true, archived, error));
    const auto latest = Read(bundle);
    evidenceDirectory = pen::run_evidence::OpenDirectory(workdir);
    assert(evidenceDirectory >= 0);
    assert(symlink("browser-session", stage.c_str()) == 0);
    assert(!pen::run_evidence::Publish(evidenceDirectory, "browser-exit.json", "generic fallback",
        pen::run_evidence::PublishMode::kIfAbsent));
    assert(access(liveReceipt.c_str(), F_OK) != 0 && Read(bundle) == latest);
    assert(unlink(stage.c_str()) == 0);
    close(evidenceDirectory);
    assert(unlink((workdir + "/weston.log").c_str()) == 0);
    assert(symlink("browser-session", (workdir + "/weston.log").c_str()) == 0);
    assert(!preservePreviousRun(workdir, false, archived, error));
    assert(Read(bundle) == latest && readSessionValue(workdir, "browser-session") == session);
    assert(unlink((workdir + "/weston.log").c_str()) == 0);
    int inherited = open("/dev/null", O_RDONLY);
    assert(inherited >= 0 && dup2(inherited, 500) == 500);
    close(inherited);
    assert(setenv("GBM_BACKEND", "must-not-inherit", 1) == 0);
    assert(setenv("CHROMIUM_DIAGNOSTIC_NO_SANDBOX", "inherited-invalid", 1) == 0);
    sigset_t mask;
    sigemptyset(&mask); sigaddset(&mask, SIGTERM);
    assert(sigprocmask(SIG_BLOCK, &mask, nullptr) == 0);
    Identity identity;
    const std::map<std::string, std::string> env = {{"CHROMIUM_VAR_DIR", workdir},
        {"PEN_TEST_ARG", "literal"}, {"CHROMIUM_DIAGNOSTIC_NO_SANDBOX", "1"}};
    const std::string url = "https://example.invalid/?x=$(touch unsafe);&y='literal'";
    assert(spawnSupervisor(runtime, workdir, workdir + "/chromium.log", url, env, identity, error));
    assert(identity.processGroup == identity.pid && identityMatchesRunningProcess(identity));
    assert(std::string(getenv("GBM_BACKEND")) == "must-not-inherit");
    assert(std::string(getenv("CHROMIUM_DIAGNOSTIC_NO_SANDBOX")) == "inherited-invalid");
    close(500);
    for (int i = 0; i < 200 && access((workdir + "/observed").c_str(), F_OK); ++i) usleep(10000);
    std::ifstream input((workdir + "/observed").c_str());
    std::string observed((std::istreambuf_iterator<char>(input)), {});
    assert(observed == url + "\nunset\n1\nclosed\n");
    assert(access((runtime + "/unsafe").c_str(), F_OK) != 0);
    assert(!requestSessionStop(identity, std::string(32, 'z')));
    assert(writeSessionValue(workdir, "browser-session", next));
    assert(!requestSessionStop(identity, session));
    assert(readSessionValue(workdir, "browser-stop.request").empty());
    assert(identityMatchesRunningProcess(identity));
    assert(writeSessionValue(workdir, "browser-session", session));
    Identity reused = identity;
    reused.startTime += 1;
    assert(!requestSessionStop(reused, session));
    assert(readSessionValue(workdir, "browser-stop.request").empty());
    assert(identityMatchesRunningProcess(identity));
    int lock = open((workdir + "/browser-host.lock").c_str(), O_RDWR | O_CLOEXEC);
    assert(lock >= 0 && flock(lock, LOCK_EX | LOCK_NB) == 0);
    assert(!requestSessionStop(identity, session));
    assert(readSessionValue(workdir, "browser-stop.request").empty());
    assert(identityMatchesRunningProcess(identity));
    close(lock);
    const auto start = std::chrono::steady_clock::now();
    assert(requestSessionStop(identity, session));
    assert(readSessionValue(workdir, "browser-stop.request") == session);
    assert(std::chrono::steady_clock::now() - start < std::chrono::milliseconds(100));
    // The real supervisor owns delayed cleanup; the calling thread returns.
    usleep(100000);
    assert(identityMatchesRunningProcess(identity));
    int status = 0;
    assert(waitpid(identity.pid, &status, 0) == identity.pid);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    assert(!identityMatchesRunningProcess(identity) && !requestSupervisorStop(identity));
    assert(!requestSessionStop(identity, session));
    assert(!spawnSupervisor("relative", workdir, workdir + "/chromium.log", url, env, identity, error));
    assert(symlink("browser-session", (workdir + "/log-link").c_str()) == 0);
    assert(!spawnSupervisor(runtime, workdir, workdir + "/log-link", url, env, identity, error));
    assert(readSessionValue(workdir, "browser-session") == session);
    assert(sigprocmask(SIG_UNBLOCK, &mask, nullptr) == 0);
}

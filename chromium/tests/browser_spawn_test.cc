// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "BrowserSpawn.h"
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
    assert(spawnSupervisor(runtime, workdir, workdir + "/browser.log", url, env, identity, error));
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
    assert(!spawnSupervisor("relative", workdir, workdir + "/browser.log", url, env, identity, error));
    assert(symlink("browser-session", (workdir + "/log-link").c_str()) == 0);
    assert(!spawnSupervisor(runtime, workdir, workdir + "/log-link", url, env, identity, error));
    assert(readSessionValue(workdir, "browser-session") == session);
    assert(sigprocmask(SIG_UNBLOCK, &mask, nullptr) == 0);
}

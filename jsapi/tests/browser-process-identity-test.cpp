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
#include "BrowserProcessIdentity.h"

#include <cassert>
#include <csignal>
#include <sys/wait.h>
#include <unistd.h>

int main()
{
#ifndef __linux__
    browser::process::Identity fixture;
    fixture.pid = 42;
    fixture.processGroup = 42;
    fixture.startTime = 123456;
    fixture.runtimePath = "/runtime";
    fixture.workdir = "/workdir";
    browser::process::Identity parsed;
    assert(browser::process::parseIdentity(browser::process::serializeIdentity(fixture), parsed));
    assert(parsed.pid == fixture.pid);
    assert(parsed.processGroup == fixture.processGroup);
    assert(parsed.startTime == fixture.startTime);
    assert(!browser::process::parseIdentity("123\n", parsed));
    return 0;
#else
    pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        setpgid(0, 0);
        for (;;)
            pause();
    }
    setpgid(child, child);

    browser::process::Identity identity;
    bool captured = false;
    for (int attempt = 0; attempt < 100; ++attempt) {
        if (browser::process::captureIdentity(child, "/runtime", "/workdir", identity)) {
            captured = true;
            break;
        }
        usleep(10000);
    }
    assert(captured);
    assert(browser::process::identityMatchesRunningProcess(identity));

    browser::process::Identity parsed;
    assert(browser::process::parseIdentity(browser::process::serializeIdentity(identity), parsed));
    assert(parsed.pid == identity.pid);
    assert(parsed.processGroup == identity.processGroup);
    assert(parsed.startTime == identity.startTime);
    assert(parsed.runtimePath == "/runtime");
    assert(parsed.workdir == "/workdir");

    parsed.startTime++;
    assert(!browser::process::identityMatchesRunningProcess(parsed));
    assert(!browser::process::parseIdentity("123\n", parsed));

    kill(child, SIGTERM);
    bool zombieRejected = false;
    for (int attempt = 0; attempt < 100; ++attempt) {
        if (!browser::process::identityMatchesRunningProcess(identity)) {
            zombieRejected = true;
            break;
        }
        usleep(10000);
    }
    assert(zombieRejected);
    waitpid(child, nullptr, 0);
    assert(!browser::process::identityMatchesRunningProcess(identity));
    return 0;
#endif
}

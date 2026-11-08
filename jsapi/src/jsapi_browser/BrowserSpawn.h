#pragma once

#include "BrowserProcessIdentity.h"
#include <map>
#include <string>

namespace browser {
namespace process {

// The helper is exec'd by posix_spawn; no C++ or allocator work runs in a
// forked copy of the multithreaded MiniApp process.
bool spawnSupervisor(const std::string& runtime, const std::string& workdir,
    const std::string& log, const std::string& url,
    const std::map<std::string, std::string>& environment,
    Identity& identity, std::string& error);
// Archive bounded owned log tails and the receipt as one atomic private JSON
// bundle before any truncation/consumption. No raw bytes leave local storage.
bool preservePreviousRun(const std::string& workdir, bool consumeReceipt,
    std::string& receipt, std::string& error);
bool requestSupervisorStop(const Identity& identity);
bool requestSessionStop(const Identity& identity, const std::string& session);
bool newSessionId(std::string& id);
bool writeSessionValue(const std::string& workdir, const std::string& name,
    const std::string& value);
std::string readSessionValue(const std::string& workdir, const std::string& name);
bool keyboardResponseSessionMatches(const std::string& workdir, const std::string& session);
bool setSessionVisibility(const std::string& workdir, const std::string& session, bool visible);

} // namespace process
} // namespace browser

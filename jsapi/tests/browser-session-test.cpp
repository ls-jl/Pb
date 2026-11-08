#include "BrowserSpawn.h"

#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <sys/stat.h>
#include <unistd.h>

int main()
{
    using namespace browser::process;
    char pattern[] = "/tmp/chromium-jsapi-session-XXXXXX";
    char* directory = mkdtemp(pattern);
    assert(directory);
    const std::string root(directory), first(32, 'a'), next(32, 'b');
    const std::string marker = root + "/browser-session";
    assert(!keyboardResponseSessionMatches(root, ""));
    assert(!keyboardResponseSessionMatches(root, first));
    assert(writeSessionValue(root, "browser-session", first));
    assert(keyboardResponseSessionMatches(root, first));
    for (const std::string& invalid : {std::string(), next, std::string(31, 'a'),
             std::string(33, 'a'), std::string(32, 'A'), std::string(32, 'z')})
        assert(!keyboardResponseSessionMatches(root, invalid));
    assert(writeSessionValue(root, "browser-session", next));
    assert(!keyboardResponseSessionMatches(root, first));
    assert(keyboardResponseSessionMatches(root, next));
    assert(chmod(marker.c_str(), 0644) == 0);
    assert(!keyboardResponseSessionMatches(root, next));
    assert(!keyboardResponseSessionMatches(root, ""));
    assert(chmod(marker.c_str(), 0600) == 0);
    const std::string target = root + "/saved-session";
    assert(rename(marker.c_str(), target.c_str()) == 0);
    assert(symlink(target.c_str(), marker.c_str()) == 0);
    assert(!keyboardResponseSessionMatches(root, next));
    assert(!keyboardResponseSessionMatches(root, ""));
    assert(unlink(marker.c_str()) == 0);
    assert(unlink(target.c_str()) == 0);
    assert(rmdir(root.c_str()) == 0);
}

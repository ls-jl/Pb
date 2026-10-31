#include "jqutil_v2/jqutil.h"
#include "utils/log.h"
#include "BrowserDisplayConfig.h"
#include "BrowserFilesystem.h"
#include "BrowserProcessIdentity.h"
#include "BrowserSpawn.h"
#include "BrowserRendererStatus.h"
#include "BrowserSessionPolicy.h"
#include "BrowserHostInputState.h"
#include "BrowserHostScene.h"
#include "BrowserVisibilityCopy.h"
#include "JQuickContext.h"
#include "looper/FunctionalTask.h"

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <fstream>
#include <map>
#include <mutex>
#include <sstream>
#include <strings.h>
#include <string>
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

#ifdef __linux__
#include <sys/prctl.h>
#endif

using namespace JQUTIL_NS;

namespace browser {
namespace {

using display::currentDrmModeSpec;
using display::normalizeRotationValue;
using display::parseJsonStringField;
using filesystem::ensureDirectoryTree;
using filesystem::normalizeDisplayMode;
using filesystem::readDisplayMode;
using filesystem::writeDisplayMode;

const char* kTag = "miniapp-browser-launcher";
const char* kRuntimeRelative = "assets/wpe-runtime";
const char* kDefaultUrl = "https://m.baidu.com/";
const char* kDefaultViewport = "960x266";
const int kDefaultRotation = 270;

static std::string joinPath(const std::string& base, const std::string& name)
{
    if (base.empty()) return name;
    if (base[base.size() - 1] == '/') return base + name;
    return base + "/" + name;
}

static void closeInheritedFileDescriptors()
{
    DIR* directory = opendir("/proc/self/fd");
    if (directory) {
        const int directoryFd = dirfd(directory);
        std::vector<int> descriptors;
        while (dirent* entry = readdir(directory)) {
            char* end = nullptr;
            long value = std::strtol(entry->d_name, &end, 10);
            if (!end || *end || value <= STDERR_FILENO || value == directoryFd)
                continue;
            descriptors.push_back(static_cast<int>(value));
        }
        closedir(directory);
        for (int descriptor : descriptors)
            close(descriptor);
        return;
    }

    long maximum = sysconf(_SC_OPEN_MAX);
    if (maximum < 0)
        maximum = 1024;
    maximum = std::min(maximum, 65536L);
    for (int descriptor = STDERR_FILENO + 1; descriptor < maximum; ++descriptor)
        close(descriptor);
}

static bool pathExists(const std::string& path)
{
    struct stat st;
    return stat(path.c_str(), &st) == 0;
}

static bool dirExists(const std::string& path)
{
    struct stat st;
    return stat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

static bool fileExists(const std::string& path)
{
    struct stat st;
    return stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode);
}

static bool ensureDirRecursive(const std::string& path)
{
    return ensureDirectoryTree(path, 0700);
}

static std::string parentDir(const std::string& path)
{
    size_t slash = path.find_last_of('/');
    if (slash == std::string::npos) return ".";
    if (slash == 0) return "/";
    return path.substr(0, slash);
}

static bool removeRecursive(const std::string& path)
{
    struct stat st;
    if (lstat(path.c_str(), &st) != 0) return errno == ENOENT;
    if (!S_ISDIR(st.st_mode) || S_ISLNK(st.st_mode)) {
        return unlink(path.c_str()) == 0 || errno == ENOENT;
    }

    DIR* dir = opendir(path.c_str());
    if (!dir) return false;
    bool ok = true;
    struct dirent* entry = nullptr;
    while ((entry = readdir(dir)) != nullptr) {
        if (std::strcmp(entry->d_name, ".") == 0 || std::strcmp(entry->d_name, "..") == 0) continue;
        if (!removeRecursive(joinPath(path, entry->d_name))) ok = false;
    }
    closedir(dir);
    if (rmdir(path.c_str()) != 0 && errno != ENOENT) ok = false;
    return ok;
}

static std::string readFile(const std::string& path)
{
    std::ifstream input(path.c_str(), std::ios::in | std::ios::binary);
    if (!input.good()) return "";
    std::ostringstream ss;
    ss << input.rdbuf();
    return ss.str();
}

static std::string readPrivateControlFile(const std::string& path)
{
    int fd = open(path.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    struct stat st;
    std::string value;
    if (fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
        && (st.st_mode & 0777) == 0600 && st.st_size > 0 && st.st_size <= 16384) {
        value.resize(static_cast<size_t>(st.st_size));
        size_t offset = 0;
        while (offset < value.size()) {
            ssize_t count = read(fd, &value[offset], value.size() - offset);
            if (count < 0 && errno == EINTR) continue;
            if (count <= 0) { value.clear(); break; }
            offset += static_cast<size_t>(count);
        }
    }
    if (fd >= 0) close(fd);
    return value;
}

static bool writeFileAtomic(const std::string& path, const std::string& value,
    mode_t mode = 0600, bool syncToDisk = true)
{
    if (!ensureDirRecursive(parentDir(path))) return false;
    std::string pattern = path + ".tmp.XXXXXX";
    std::vector<char> buffer(pattern.begin(), pattern.end());
    buffer.push_back('\0');
    int fd = mkstemp(buffer.data());
    if (fd < 0) return false;
    if (fchmod(fd, mode) != 0 || fcntl(fd, F_SETFD, FD_CLOEXEC) != 0) {
        int savedErrno = errno;
        close(fd);
        unlink(buffer.data());
        errno = savedErrno;
        return false;
    }
    const char* ptr = value.data();
    size_t left = value.size();
    bool ok = true;
    while (left > 0) {
        ssize_t written = write(fd, ptr, left);
        if (written < 0 && errno == EINTR)
            continue;
        if (written <= 0) {
            ok = false;
            break;
        }
        ptr += written;
        left -= static_cast<size_t>(written);
    }
    if (ok && syncToDisk && fsync(fd) != 0) ok = false;
    if (close(fd) != 0) ok = false;
    if (ok && rename(buffer.data(), path.c_str()) != 0) ok = false;
    if (!ok) unlink(buffer.data());
    if (ok) chmod(path.c_str(), mode);
    return ok;
}

static std::string jsonEscape(const std::string& value)
{
    std::string out;
    out.reserve(value.size() + 8);
    for (char ch : value) {
        switch (ch) {
        case '\\': out += "\\\\"; break;
        case '"': out += "\\\""; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (static_cast<unsigned char>(ch) < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", ch);
                out += buf;
            } else {
                out += ch;
            }
            break;
        }
    }
    return out;
}

static JSValue getObjectProperty(JSContext* ctx, JSValueConst obj, const char* name)
{
    if (!JS_IsObject(obj)) return JS_UNDEFINED;
    return JS_GetPropertyStr(ctx, obj, name);
}

static std::string getStringProperty(JSContext* ctx, JSValueConst obj, const char* name, const std::string& fallback)
{
    JSValue value = getObjectProperty(ctx, obj, name);
    if (JS_IsUndefined(value) || JS_IsNull(value)) {
        JS_FreeValue(ctx, value);
        return fallback;
    }
    const char* str = JS_ToCString(ctx, value);
    if (!str) {
        JS_FreeValue(ctx, value);
        return fallback;
    }
    std::string result(str);
    JS_FreeCString(ctx, str);
    JS_FreeValue(ctx, value);
    return result.empty() ? fallback : result;
}

static int getIntProperty(JSContext* ctx, JSValueConst obj, const char* name, int fallback)
{
    JSValue value = getObjectProperty(ctx, obj, name);
    if (!JS_IsNumber(value)) {
        JS_FreeValue(ctx, value);
        return fallback;
    }
    int32_t result = fallback;
    JS_ToInt32(ctx, &result, value);
    JS_FreeValue(ctx, value);
    return result;
}

static bool getBoolProperty(JSContext* ctx, JSValueConst obj, const char* name, bool fallback)
{
    JSValue value = getObjectProperty(ctx, obj, name);
    if (JS_IsUndefined(value) || JS_IsNull(value)) {
        JS_FreeValue(ctx, value);
        return fallback;
    }
    int result = JS_ToBool(ctx, value);
    JS_FreeValue(ctx, value);
    return result < 0 ? fallback : result != 0;
}

static bool getBoundedIntProperty(JSContext* ctx, JSValueConst object, const char* name,
    int minimum, int maximum, int& result)
{
    if (!JS_IsObject(object))
        return false;
    JSValue value = JS_GetPropertyStr(ctx, object, name);
    if (!JS_IsNumber(value)) {
        JS_FreeValue(ctx, value);
        return false;
    }
    int32_t parsed = 0;
    const bool valid = JS_ToInt32(ctx, &parsed, value) == 0 && parsed >= minimum && parsed <= maximum;
    JS_FreeValue(ctx, value);
    if (valid)
        result = parsed;
    return valid;
}

static std::string getStringObjectProperty(JSContext* ctx, JSValueConst object, const char* name)
{
    if (!JS_IsObject(object))
        return "";
    JSValue value = JS_GetPropertyStr(ctx, object, name);
    if (!JS_IsString(value)) {
        JS_FreeValue(ctx, value);
        return "";
    }
    const char* text = JS_ToCString(ctx, value);
    std::string result = text ? text : "";
    if (text)
        JS_FreeCString(ctx, text);
    JS_FreeValue(ctx, value);
    return result;
}

static bool processExists(pid_t pid)
{
    return pid > 1 && (kill(pid, 0) == 0 || errno == EPERM);
}

static bool readPidFile(const std::string& path, const std::string& expectedRuntime,
    const std::string& expectedWorkdir, process::Identity& identity)
{
    if (path.empty() || !process::parseIdentity(readFile(path), identity))
        return false;
    if (!expectedWorkdir.empty() && identity.workdir != expectedWorkdir)
        return false;
    // The installed package path can change across an AMR upgrade while the
    // application data directory remains stable. In that case the protected
    // workdir is the ownership boundary and the old supervisor must still be
    // stoppable. Runtime-only callers keep the stricter comparison.
    if (expectedWorkdir.empty() && !expectedRuntime.empty()
        && identity.runtimePath != expectedRuntime)
        return false;
    if (process::identityMatchesRunningProcess(identity))
        return true;

    // A supervisor that exited between watchdog polls remains visible in
    // /proc as a zombie until its MiniApp parent reaps it. Zombies must not be
    // reported as running, and leaving them unreaped would accumulate one
    // process for every failed launch.
    int status = 0;
    waitpid(identity.pid, &status, WNOHANG);
    return false;
}

static bool writePidFile(const std::string& path, const process::Identity& identity)
{
    const std::string value = process::serializeIdentity(identity);
    return !value.empty() && writeFileAtomic(path, value, 0600, true);
}

static bool isSafeKeyboardId(const std::string& value)
{
    if (value.empty() || value.size() > 96) return false;
    for (char ch : value) {
        unsigned char c = static_cast<unsigned char>(ch);
        if (std::isalnum(c) || ch == '_' || ch == '-') continue;
        return false;
    }
    return true;
}

static std::string keyboardDirForWorkdir(const std::string& workdir)
{
    return joinPath(workdir, "keyboard");
}

static bool prepareKeyboardDirs(const std::string& workdir)
{
    if (workdir.empty()) return false;
    const std::string keyboardDir = keyboardDirForWorkdir(workdir);
    return ensureDirRecursive(joinPath(keyboardDir, "requests")) &&
        ensureDirRecursive(joinPath(keyboardDir, "responses")) &&
        ensureDirRecursive(joinPath(keyboardDir, "status"));
}

static std::string keyboardBackendPath(const std::string& workdir)
{
    return joinPath(keyboardDirForWorkdir(workdir), "backend.json");
}

static std::string browserExitStatusPath(const std::string& workdir)
{
    return joinPath(workdir, "browser-exit.json");
}

static int waitForProcessExit(pid_t pid, int timeoutMs)
{
    if (pid <= 1) return 0;
    int status = 0;
    const int slices = timeoutMs / 100;
    for (int i = 0; i < slices; ++i) {
        pid_t result = waitpid(pid, &status, WNOHANG);
        if (result == pid) return 0;
        if (result < 0 && errno == ECHILD) return processExists(pid) ? -1 : 0;
        if (!processExists(pid)) return 0;
        usleep(100000);
    }
    return -1;
}

static bool waitForIdentityExit(const process::Identity& identity, int timeoutMs)
{
    const int slices = std::max(1, timeoutMs / 100);
    for (int i = 0; i < slices; ++i) {
        int status = 0;
        pid_t result = waitpid(identity.pid, &status, WNOHANG);
        if (result == identity.pid)
            return true;
        if (!process::identityMatchesRunningProcess(identity))
            return true;
        usleep(100000);
    }
    int status = 0;
    if (waitpid(identity.pid, &status, WNOHANG) == identity.pid)
        return true;
    return !process::identityMatchesRunningProcess(identity);
}

static bool signalIdentity(const process::Identity& identity, int signal)
{
    if (!process::identityMatchesRunningProcess(identity))
        return false;
    if (identity.processGroup > 1)
        kill(-identity.processGroup, signal);
    kill(identity.pid, signal);
    return true;
}

static pid_t parseProcPid(const char* name)
{
    if (!name || !name[0]) return -1;
    char* end = nullptr;
    errno = 0;
    long value = std::strtol(name, &end, 10);
    if (errno != 0 || !end || *end != '\0' || value <= 1) return -1;
    return static_cast<pid_t>(value);
}

static bool environmentValueEquals(const std::string& environment,
    const std::string& key, const std::string& expected)
{
    if (key.empty() || expected.empty())
        return false;
    const std::string prefix = key + "=";
    size_t position = 0;
    while (position < environment.size()) {
        size_t end = environment.find('\0', position);
        if (end == std::string::npos)
            end = environment.size();
        if (end - position >= prefix.size()
            && environment.compare(position, prefix.size(), prefix) == 0
            && environment.compare(position + prefix.size(), end - position - prefix.size(), expected) == 0)
            return true;
        position = end + 1;
    }
    return false;
}

static std::string toLowerAscii(std::string value)
{
    std::transform(value.begin(), value.end(), value.begin(), [](unsigned char ch) {
        return static_cast<char>(std::tolower(ch));
    });
    return value;
}

static std::string trimAscii(const std::string& value)
{
    size_t begin = 0;
    while (begin < value.size() && std::isspace(static_cast<unsigned char>(value[begin]))) ++begin;
    size_t end = value.size();
    while (end > begin && std::isspace(static_cast<unsigned char>(value[end - 1]))) --end;
    return value.substr(begin, end - begin);
}

static std::string normalizeKeyboardBackend(const std::string& value, bool allowAuto = true)
{
    const std::string normalized = toLowerAscii(trimAscii(value));
    if (normalized == "textarea" || normalized == "global") return normalized;
    if (allowAuto && normalized == "auto") return normalized;
    return "";
}

static bool isBrowserProcessName(const std::string& cmdline)
{
    return cmdline.find("wpe-drm-minimal") != std::string::npos ||
        cmdline.find("WPEWebProcess") != std::string::npos ||
        cmdline.find("WPENetworkProcess") != std::string::npos;
}

static std::vector<process::Identity> collectScopedBrowserProcesses(
    const std::string& runtimePath, const std::string& workdir)
{
    std::vector<process::Identity> processes;
    if (runtimePath.empty() && workdir.empty()) return processes;

    DIR* proc = opendir("/proc");
    if (!proc) return processes;

    struct dirent* entry = nullptr;
    while ((entry = readdir(proc)) != nullptr) {
        pid_t pid = parseProcPid(entry->d_name);
        if (pid <= 1 || pid == getpid()) continue;

        const std::string procDir = joinPath("/proc", entry->d_name);
        std::string cmdline = readFile(joinPath(procDir, "cmdline"));
        if (cmdline.empty() || !isBrowserProcessName(cmdline)) continue;

        std::string environ = readFile(joinPath(procDir, "environ"));
        const bool scoped = !workdir.empty()
            ? environmentValueEquals(environ, "WPE_VAR_DIR", workdir)
            : (!runtimePath.empty()
                && environmentValueEquals(environ, "WPE_MESA_DIR", runtimePath));
        process::Identity identity;
        if (scoped && process::captureIdentity(pid, runtimePath, workdir, identity))
            processes.push_back(identity);
    }
    closedir(proc);
    return processes;
}

static void cleanupBrowserProcesses(const std::vector<process::Identity>& processes)
{
    if (processes.empty()) return;
    for (const auto& identity : processes)
        signalIdentity(identity, SIGTERM);
    for (int i = 0; i < 20; ++i) {
        bool anyRunning = false;
        for (const auto& identity : processes) {
            if (process::identityMatchesRunningProcess(identity)) {
                anyRunning = true;
                break;
            }
        }
        if (!anyRunning) return;
        usleep(100000);
    }
    for (const auto& identity : processes)
        signalIdentity(identity, SIGKILL);
}

static void cleanupScopedBrowserProcesses(const std::string& runtimePath, const std::string& workdir)
{
    cleanupBrowserProcesses(collectScopedBrowserProcesses(runtimePath, workdir));
}

static bool regularFileNoFollow(const std::string& path, struct stat* result = nullptr)
{
    struct stat st;
    if (lstat(path.c_str(), &st) != 0 || !S_ISREG(st.st_mode)) return false;
    if (result) *result = st;
    return true;
}

static bool validatePackagedWebKitLibrary(const std::string& runtimeDir, std::string& error)
{
    const std::string libDir = joinPath(runtimeDir, "lib");
    const std::string canonical = joinPath(libDir, "libWPEWebKit-2.0.so.1");
    const std::string legacyLinkerName = joinPath(libDir, "libWPEWebKit-2.0.so");
    const std::string legacyVersioned = joinPath(libDir, "libWPEWebKit-2.0.so.1.10.2");

    struct stat canonicalStat;
    if (!regularFileNoFollow(canonical, &canonicalStat)) {
        error = "runtime WebKit canonical file missing or not regular: " + canonical;
        return false;
    }

    const off_t minimumSize = static_cast<off_t>(90) * 1024 * 1024;
    if (canonicalStat.st_size < minimumSize) {
        error = "runtime WebKit library unexpectedly small: " + std::to_string(static_cast<long long>(canonicalStat.st_size));
        return false;
    }

    const std::vector<std::string> obsoleteAliases = { legacyLinkerName, legacyVersioned };
    for (const std::string& alias : obsoleteAliases) {
        struct stat st;
        if (lstat(alias.c_str(), &st) != 0) continue;
        error = "runtime contains duplicate WebKit alias; reinstall a validated package: " + alias;
        return false;
    }
    return true;
}

static bool directoryHasFontFile(const std::string& path)
{
    DIR* dir = opendir(path.c_str());
    if (!dir) return false;
    bool found = false;
    struct dirent* entry = nullptr;
    while ((entry = readdir(dir)) != nullptr) {
        const char* name = entry->d_name;
        size_t len = std::strlen(name);
        if (len > 4) {
            const char* ext = name + len - 4;
            if (!strcasecmp(ext, ".ttf") || !strcasecmp(ext, ".otf") || !strcasecmp(ext, ".ttc")) {
                found = true;
                break;
            }
        }
    }
    closedir(dir);
    return found;
}

static bool chmodIfExists(const std::string& path, mode_t mode)
{
    if (!pathExists(path)) return true;
    return chmod(path.c_str(), mode) == 0;
}

static bool ensurePackagedRuntimeReady(const std::string& runtimeDir, std::string& error)
{
    if (!dirExists(runtimeDir)) {
        error = "runtime dir missing: " + runtimeDir;
        return false;
    }

    const std::vector<std::string> requiredFiles = {
        "run.sh",
        "wpe-drm-minimal",
        "etc/ssl/certs/ca-certificates.crt",
        "libexec/wpe-webkit-2.0/WPEWebProcess",
        "libexec/wpe-webkit-2.0/WPENetworkProcess",
    };
    for (const std::string& file : requiredFiles) {
        const std::string path = joinPath(runtimeDir, file);
        if (!fileExists(path)) {
            error = "runtime file missing: " + path;
            return false;
        }
    }

    if (!validatePackagedWebKitLibrary(runtimeDir, error)) return false;
    if (!directoryHasFontFile(joinPath(runtimeDir, "assets/fonts/dejavu"))) {
        error = "runtime fonts missing: " + joinPath(runtimeDir, "assets/fonts/dejavu");
        return false;
    }

    const std::vector<std::string> executableFiles = {
        "run.sh",
        "wpe-drm-minimal",
        "libexec/wpe-webkit-2.0/WPEWebProcess",
        "libexec/wpe-webkit-2.0/WPENetworkProcess",
        "libexec/wpe-webkit-2.0/WPEGPUProcess",
        "libexec/gstreamer-1.0/gst-plugin-scanner",
        "libexec/gstreamer-1.0/gst-ptp-helper",
        "libexec/wpe-gpu-probe",
    };
    for (const std::string& file : executableFiles) {
        const std::string path = joinPath(runtimeDir, file);
        if (!chmodIfExists(path, 0755)) {
            error = "runtime chmod failed: " + path + ": " + std::strerror(errno);
            return false;
        }
    }

    return true;
}

static bool ensureChromiumRuntimeReady(const std::string& runtimeDir, std::string& error)
{
    if (!dirExists(runtimeDir) || pathExists(joinPath(runtimeDir, "wpe-drm-minimal"))
        || pathExists(joinPath(runtimeDir, "content_shell"))) {
        error = "Chromium runtime must contain exactly one Pen Browser engine";
        return false;
    }
    const std::string capabilityPath = joinPath(runtimeDir, "runtime-capabilities");
    if (readFile(joinPath(runtimeDir, "session-policy")) != pen::SessionPolicyMarker()) {
        error = "Chromium runtime session policy mismatch; rebuild runtime and JSAPI together";
        return false;
    }
    const std::string capabilities = readFile(capabilityPath);
    const bool cpuClean = capabilities == "cpu-clean\n";
    if (pathExists(capabilityPath) && !cpuClean && capabilities != "gpu-private\n") {
        error = "invalid Chromium runtime capability file";
        return false;
    }
    if(!pen::PrepareVisibilityCopyRuntime(runtimeDir,cpuClean,error))return false;
    std::vector<std::string> executables = {"browser-supervisor", "pen_browser", "pen_state", "weston", "libexec/browser-spawn"};
    if (!cpuClean) executables.push_back("libexec/wpe-gpu-probe");
    for (const std::string& name : executables) {
        const std::string path = joinPath(runtimeDir, name);
        // HaasUI's resource extractor does not preserve ZIP execute bits.
        // Restore only this explicit executable set, never rewrite bytes or
        // change library names/permissions in the installed bundle.
        if (!fileExists(path) || (access(path.c_str(), X_OK) != 0 && chmod(path.c_str(), 0755) != 0)) {
            error = "Chromium executable missing or permission restore failed: " + path;
            return false;
        }
    }
    for (const char* name : {"runtime-manifest.json", "modules/pen-backend.so", "modules/pen-shell.so",
             "etc/ssl/certs/ca-certificates.crt"}) {
        if (!fileExists(joinPath(runtimeDir, name))) {
            error = "Chromium runtime file missing: " + joinPath(runtimeDir, name);
            return false;
        }
    }
    return true;
}

static bool validSessionId(const std::string& id)
{
    return id.size() == 32 && id.find_first_not_of("0123456789abcdef") == std::string::npos;
}

struct HostScenePublication { std::string scene, diagnostic; };

static bool publishHostScene(const std::string& workdir, const std::string& session,
    const hostinput::Observation& observation, bool visible, const hostinput::SceneConfig& config,
    bool diagnostics, const std::shared_ptr<HostScenePublication>& publication)
{
    // A queued reply owns values only. Never publish into a replaced/stopping
    // session, even if its browser object or page has already disappeared.
    if (process::readSessionValue(workdir, "browser-session") != session ||
        process::readSessionValue(workdir, "browser-stop.request") == session) return false;
    const auto scene = hostinput::makeScene(observation, session, visible, config);
    if (diagnostics) {
        const auto& facts = observation.facts;
        std::ostringstream diagnostic;
        diagnostic << "{\"session\":\"" << session << "\",\"fresh\":" << observation.fresh
            << ",\"supported\":" << facts.supported << ",\"complete\":" << facts.complete
            << ",\"foreground\":" << facts.foreground << ",\"keyboard\":" << facts.keyboard
            << ",\"controlCenter\":" << facts.controlCenter << ",\"pages\":" << facts.pages
            << ",\"width\":" << facts.width << ",\"height\":" << facts.height
            << ",\"gestureWidth\":" << facts.gestureWidth << ",\"gestureHeight\":" << facts.gestureHeight
            << ",\"focusRendered\":" << facts.focusRendered
            << ",\"focusType\":\"" << jsonEscape(facts.focusType) << "\""
            << ",\"windowTypes\":\"" << jsonEscape(facts.windowTypes) << "\""
            << ",\"scene\":" << scene.state << ",\"visible\":" << visible
            << ",\"reason\":\"" << jsonEscape(facts.reason) << "\"}";
        if (diagnostic.str() != publication->diagnostic) {
            publication->diagnostic = diagnostic.str();
            writeFileAtomic(joinPath(workdir, "host-scene-diagnostics.json"), publication->diagnostic, 0600, false);
        }
    }
    const std::string bytes(reinterpret_cast<const char*>(&scene), sizeof(scene));
    if (bytes == publication->scene) return true;
    if (!writeFileAtomic(joinPath(workdir, "host-scene"), bytes, 0600, false)) return false;
    publication->scene = bytes;
    return true;
}

class JSBrowserPlayer : public JQBaseObject {
public:
    JSBrowserPlayer()
        : browserPid_(-1), hostInputState_(hostinput::createObserver()), hostScene_(hostinput::createObserver(true))
    {
    }

    ~JSBrowserPlayer() override = default;

    void prepareRuntime(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workspace = getStringProperty(ctx, options, "workspace", "");
        const std::string engine = getStringProperty(ctx, options, "engine", "wpe");
        if (workspace.empty()) {
            throwError(info, "workspace is empty");
            return;
        }

        if (engine != "wpe" && engine != "chromium") {
            throwError(info, "invalid browser engine");
            return;
        }
        const std::string runtimeDir = joinPath(workspace,
            engine == "chromium" ? "assets/browser-runtime" : kRuntimeRelative);
        std::string error;
        if (!(engine == "chromium" ? ensureChromiumRuntimeReady(runtimeDir, error)
                                    : ensurePackagedRuntimeReady(runtimeDir, error))) {
            throwError(info, error);
            return;
        }

        publishState("runtime_ready", runtimeDir);
        info.GetReturnValue().Set(runtimeDir);
    }

    void startBrowser(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string engine = getStringProperty(ctx, options, "engine", "wpe");
        if (engine == "chromium") {
            startChromium(info, ctx, options);
            return;
        }
        if (engine != "wpe") { throwError(info, "invalid browser engine"); return; }
        const std::string runtimePath = getStringProperty(ctx, options, "runtimePath", "");
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string logPath = getStringProperty(ctx, options, "logPath", joinPath(workdir, "wpe-drm.log"));
        const std::string url = getStringProperty(ctx, options, "url", kDefaultUrl);
        const std::string viewport = getStringProperty(ctx, options, "viewport", kDefaultViewport);
        const std::string panelSize = getStringProperty(ctx, options, "panelSize", viewport);
        const std::string drmMode = getStringProperty(ctx, options, "drmMode", "");
        const std::string displaySource = getStringProperty(ctx, options, "displaySource", "unknown");
        const std::string layoutTemplate = getStringProperty(ctx, options, "layoutTemplate", "unknown");
        const std::string requestedBrowserMode = getStringProperty(ctx, options, "browserMode", "last");
        const std::string touchDevice = getStringProperty(ctx, options, "touchDevice", "");
        const std::string gpuMode = getStringProperty(ctx, options, "gpuMode", "auto");
        const std::string drm = getStringProperty(ctx, options, "drm", "/dev/dri/card0");
        const int rotation = getIntProperty(ctx, options, "rotation", kDefaultRotation);
        const int layoutRotation = getIntProperty(ctx, options, "layoutRotation", rotation);
        const int touchRotation = getIntProperty(ctx, options, "touchRotation", rotation);
        const int touchOffsetX = getIntProperty(ctx, options, "touchOffsetX", 0);
        const int touchOffsetY = getIntProperty(ctx, options, "touchOffsetY", 0);
        const int fpsMax = getIntProperty(ctx, options, "fpsMax", 0);
        const bool useOverlay = getBoolProperty(ctx, options, "useOverlay", true);
        const int overlayZpos = getIntProperty(ctx, options, "overlayZpos", 3);

        if (runtimePath.empty()) {
            throwError(info, "runtimePath is empty");
            return;
        }
        std::string runtimeError;
        if (!ensurePackagedRuntimeReady(runtimePath, runtimeError)) {
            throwError(info, runtimeError);
            return;
        }
        const std::string launcher = joinPath(runtimePath, "run.sh");
        if (!pathExists(launcher)) {
            throwError(info, std::string("runtime run.sh missing: ") + launcher);
            return;
        }
        if (!pathExists(joinPath(runtimePath, "wpe-drm-minimal"))) {
            throwError(info, std::string("runtime binary missing: ") + joinPath(runtimePath, "wpe-drm-minimal"));
            return;
        }
        if (!ensureDirRecursive(workdir)) {
            throwError(info, std::string("mkdir failed: ") + workdir);
            return;
        }
        std::string browserMode = requestedBrowserMode == "last" || requestedBrowserMode.empty()
            ? readDisplayMode(workdir) : normalizeDisplayMode(requestedBrowserMode);
        if (browserMode.empty()) {
            throwError(info, std::string("invalid browserMode: ") + requestedBrowserMode);
            return;
        }
        std::string displayModeError;
        if (!writeDisplayMode(workdir, browserMode, &displayModeError)) {
            throwError(info, displayModeError);
            return;
        }
        removeRecursive(joinPath(keyboardDirForWorkdir(workdir), "requests"));
        removeRecursive(joinPath(keyboardDirForWorkdir(workdir), "responses"));
        removeRecursive(joinPath(keyboardDirForWorkdir(workdir), "status"));
        if (!prepareKeyboardDirs(workdir)) {
            throwError(info, std::string("keyboard dir mkdir failed: ") + keyboardDirForWorkdir(workdir));
            return;
        }
        ensureDirRecursive(parentDir(logPath));

        const std::string pidFile = joinPath(workdir, "browser.pid");
        stopBrowserByPath(pidFile, runtimePath, workdir);
        cleanupScopedBrowserProcesses(runtimePath, workdir);
        unlink(browserExitStatusPath(workdir).c_str());

        pid_t pid = fork();
        if (pid < 0) {
            throwError(info, std::string("fork failed: ") + std::strerror(errno));
            return;
        }

        if (pid == 0) {
#ifdef __linux__
            prctl(PR_SET_PDEATHSIG, SIGTERM);
            if (getppid() == 1) _exit(126);
#endif
            setpgid(0, 0);
            chdir(runtimePath.c_str());

            int logFd = open(logPath.c_str(), O_CREAT | O_WRONLY | O_TRUNC | O_CLOEXEC, 0600);
            if (logFd >= 0) {
                dup2(logFd, STDOUT_FILENO);
                dup2(logFd, STDERR_FILENO);
                if (logFd > STDERR_FILENO) close(logFd);
            }

            setenv("WPE_MESA_DIR", runtimePath.c_str(), 1);
            setenv("WPE_VAR_DIR", workdir.c_str(), 1);
            setenv("WPE_CHROME_STATE", joinPath(workdir, "browser-state.ini").c_str(), 1);
            setenv("WPE_CHROME_RENDER_STATE", joinPath(workdir, "chrome-render-state.ini").c_str(), 1);
            setenv("WPE_BROWSER_DB", joinPath(workdir, "browser.sqlite3").c_str(), 1);
            setenv("WPE_PROFILES_DIR", joinPath(workdir, "profiles").c_str(), 1);
            setenv("WPE_PROFILE_SWITCH_FILE", joinPath(workdir, "profile-switch.request").c_str(), 1);
            setenv("WPE_DISPLAY_MODE_FILE", joinPath(workdir, "display-mode").c_str(), 1);
            setenv("WPE_CHROME_FONT", joinPath(runtimePath, "assets/fonts/miniapp/HarmonyOS_Sans_SC_Regular.ttf").c_str(), 1);
            setenv("WPE_CHROME_FONT_MEDIUM", joinPath(runtimePath, "assets/fonts/miniapp/HarmonyOS_Sans_SC_Medium.ttf").c_str(), 1);
            setenv("WPE_CHROME_FONT_BOLD", joinPath(runtimePath, "assets/fonts/miniapp/HarmonyOS_Sans_SC_Bold.ttf").c_str(), 1);
            setenv("WPE_KEYBOARD_DIR", keyboardDirForWorkdir(workdir).c_str(), 1);
            setenv("WPE_DRM_RUNTIME_DIR", joinPath(workdir, "runtime-tmp").c_str(), 1);
            setenv("WPE_DRM_SKIP_MASTER", "1", 0);
            setenv("WPE_DRM_USE_OVERLAY", useOverlay ? "1" : "0", 1);
            const std::string overlayZposValue = std::to_string(overlayZpos);
            setenv("WPE_DRM_ZPOS", overlayZposValue.c_str(), 1);
            const std::string rotationValue = std::to_string(rotation);
            const std::string layoutRotationValue = std::to_string(layoutRotation);
            const std::string touchRotationValue = std::to_string(touchRotation);
            if (!panelSize.empty()) setenv("WPE_PANEL_SIZE", panelSize.c_str(), 1);
            if (!viewport.empty()) {
                setenv("WPE_VIEWPORT", viewport.c_str(), 1);
                setenv("WPE_DRM_VIEWPORT", viewport.c_str(), 1);
            }
            if (!drmMode.empty()) setenv("WPE_DRM_MODE", drmMode.c_str(), 1);
            if (!displaySource.empty()) setenv("WPE_DISPLAY_SOURCE", displaySource.c_str(), 1);
            if (!layoutTemplate.empty()) setenv("WPE_LAYOUT_TEMPLATE", layoutTemplate.c_str(), 1);
            setenv("WPE_LAYOUT_ROTATION", layoutRotationValue.c_str(), 1);
            setenv("WPE_BROWSER_MODE", browserMode.c_str(), 1);
            setenv("WPE_PANEL_ROTATION", rotationValue.c_str(), 1);
            setenv("WPE_TOUCH_ROTATION", touchRotationValue.c_str(), 1);
            if (!touchDevice.empty()) setenv("WPE_TOUCH_DEVICE", touchDevice.c_str(), 1);
            setenv("WPE_GPU_MODE", gpuMode.c_str(), 1);
            const std::string touchOffsetXValue = std::to_string(touchOffsetX);
            const std::string touchOffsetYValue = std::to_string(touchOffsetY);
            setenv("WPE_TOUCH_OFFSET_X", touchOffsetXValue.c_str(), 1);
            setenv("WPE_TOUCH_OFFSET_Y", touchOffsetYValue.c_str(), 1);
            if (fpsMax > 0) {
                const std::string fpsMaxValue = std::to_string(fpsMax);
                setenv("WPE_DRM_MAX_FPS", fpsMaxValue.c_str(), 1);
            }
            // The native toolbar owns a reserved WebKit content inset. Keeping
            // this explicit prevents stale package environments from restoring
            // the legacy overlay layout.
            setenv("WPE_CHROME_LAYOUT", "resize", 1);
            setenv("GST_REGISTRY", joinPath(workdir, "gst-registry.bin").c_str(), 1);
            setenv("WPE_DEFAULT_URL", url.c_str(), 1);
            setenv("HOME", workdir.c_str(), 1);

            std::vector<std::string> args;
            args.push_back(launcher);
            args.push_back(url);
            args.push_back(drm);
            args.push_back(viewport);
            args.push_back(std::to_string(rotation));
            std::vector<char*> argv;
            for (std::string& arg : args) argv.push_back(const_cast<char*>(arg.c_str()));
            argv.push_back(nullptr);
            closeInheritedFileDescriptors();
            execv(launcher.c_str(), argv.data());
            _exit(127);
        }

        // Establish the process group from the parent as well, closing the
        // short race before the child reaches setpgid().
        if (setpgid(pid, pid) != 0 && errno != EACCES && errno != EEXIST)
            LOGI("%s warning: setpgid(%ld) failed: %s", kTag, static_cast<long>(pid), std::strerror(errno));

        process::Identity identity;
        bool identityReady = false;
        for (int attempt = 0; attempt < 20; ++attempt) {
            if (process::captureIdentity(pid, runtimePath, workdir, identity)) {
                identityReady = true;
                break;
            }
            usleep(10000);
        }
        if (!identityReady || !writePidFile(pidFile, identity)) {
            if (identityReady)
                signalIdentity(identity, SIGTERM);
            else
                kill(pid, SIGTERM);
            waitForProcessExit(pid, 1000);
            throwError(info, std::string("browser process identity write failed: ") + pidFile);
            return;
        }

        {
            std::lock_guard<std::mutex> lock(processMutex_);
            browserPid_ = pid;
            pidFile_ = pidFile;
            workdir_ = workdir;
            runtimePath_ = runtimePath;
        }
        publishState("running", "pid=" + std::to_string(static_cast<long>(pid)));
        info.GetReturnValue().Set(static_cast<int32_t>(pid));
    }

    void startChromium(JQFunctionInfo& info, JSContext* ctx, JSValueConst options)
    {
        const std::string runtime = getStringProperty(ctx, options, "runtimePath", "");
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        std::string error;
        if (!ensureChromiumRuntimeReady(runtime, error)) { throwError(info, error); return; }
        if (workdir.empty() || !ensureDirRecursive(workdir)) { throwError(info, "invalid Chromium workdir"); return; }
        if (!getBoolProperty(ctx, options, "developmentNoSandbox", false)) {
            throwError(info, "Chromium test package requires explicit development no-sandbox acknowledgement");
            return;
        }
        const std::string panel = getStringProperty(ctx, options, "panelSize", "");
        int width = 0, height = 0;
        char extra = 0;
        const int rotation = getIntProperty(ctx, options, "rotation", -1);
        const int x = getIntProperty(ctx, options, "scanoutOffsetX", -1);
        const int y = getIntProperty(ctx, options, "scanoutOffsetY", -1);
        if (std::sscanf(panel.c_str(), "%dx%d%c", &width, &height, &extra) != 2
            || width < 64 || height < 64 || width > 4096 || height > 4096
            || (rotation != 0 && rotation != 90 && rotation != 180 && rotation != 270)
            || x < 0 || x > 4096 || y < 0 || y > 4096) {
            throwError(info, "Chromium requires resolved panel, rotation and calibrated scanout origin"); return;
        }
        const std::string gpu = getStringProperty(ctx, options, "gpuMode", "auto");
        if (gpu != "auto" && gpu != "off" && gpu != "required") { throwError(info, "invalid GPU mode"); return; }
        const std::string gpuStartupOverride = getStringProperty(ctx, options, "gpuStartupOverride", "");
        if (!gpuStartupOverride.empty() && (!getBoolProperty(ctx, options, "diagnostics", false)
            || (gpuStartupOverride != "auto" && gpuStartupOverride != "off" && gpuStartupOverride != "required"))) {
            throwError(info, "GPU startup override is diagnostic-only"); return;
        }
        const bool inputEnabled = getBoolProperty(ctx, options, "inputEnabled", false);
        const bool capture = getBoolProperty(ctx, options, "diagnosticCapture", false);
        const bool diagnostics = getBoolProperty(ctx, options, "diagnostics", false);
        JSValue timeoutValue = getObjectProperty(ctx, options, "diagnosticTimeoutSeconds");
        const bool timeoutSupplied = !JS_IsUndefined(timeoutValue);
        double requestedTimeout = 0;
        const bool timeoutNumber = !timeoutSupplied || (JS_IsNumber(timeoutValue)
            && JS_ToFloat64(ctx, &requestedTimeout, timeoutValue) == 0);
        JS_FreeValue(ctx, timeoutValue);
        int timeout = 0;
        if (!timeoutNumber || !pen::ResolveSessionTimeout(capture || diagnostics,
                timeoutSupplied, requestedTimeout, timeout)) {
            throwError(info, "diagnostic timeout requires diagnostics/capture and integer 0 or 15..3600 seconds"); return;
        }
        const std::string touchDevice = getStringProperty(ctx, options, "touchDevice", "");
        const int touchRotation = getIntProperty(ctx, options, "touchRotation", rotation);
        const int touchX = getIntProperty(ctx, options, "touchOffsetX", 0);
        const int touchY = getIntProperty(ctx, options, "touchOffsetY", 0);
        if (inputEnabled && (JQuick::getAppid(ctx) != "8001779591038450"
            || touchDevice.compare(0, 11, "/dev/input/") || touchDevice.size() > 255
            || (touchRotation != 0 && touchRotation != 90 && touchRotation != 180 && touchRotation != 270)
            || touchX < -4096 || touchX > 4096 || touchY < -4096 || touchY > 4096)) {
            throwError(info, "Chromium input requires the integration app and resolved system touch configuration"); return;
        }
        const std::string requestedMode = getStringProperty(ctx, options, "browserMode", "last");
        const std::string mode = requestedMode == "last" ? readDisplayMode(workdir) : normalizeDisplayMode(requestedMode);
        if (mode.empty()) { throwError(info, "invalid browser mode"); return; }
        int frameworkRotation = -1, gestureEdge = hostinput::SceneConfig().edge, drmWidth = 0, drmHeight = 0;
        const std::string cfg = readFile("/etc/miniapp/resources/cfg.json");
        JSValue cfgRoot = JS_ParseJSON(ctx, cfg.c_str(), cfg.size(), "host-scene-config");
        if (!JS_IsException(cfgRoot) && JS_IsObject(cfgRoot)) {
            JSValue screen = JS_GetPropertyStr(ctx, cfgRoot, "screen");
            JSValue vue = JS_GetPropertyStr(ctx, cfgRoot, "vue");
            getBoundedIntProperty(ctx, screen, "direction", 0, 270, frameworkRotation);
            if (JS_IsObject(vue)) {
                JSValue edge = JS_GetPropertyStr(ctx, vue, "bottom_swipe_threshold");
                if (!JS_IsUndefined(edge) && !JS_IsNull(edge)) {
                    gestureEdge = 0;
                    getBoundedIntProperty(ctx, vue, "bottom_swipe_threshold", 1, 64, gestureEdge);
                }
                JS_FreeValue(ctx, edge);
            } else if (!JS_IsUndefined(vue) && !JS_IsNull(vue)) gestureEdge = 0;
            JS_FreeValue(ctx, screen); JS_FreeValue(ctx, vue);
        } else if (JS_IsException(cfgRoot)) {
            JSValue exception = JS_GetException(ctx); JS_FreeValue(ctx, exception);
        }
        JS_FreeValue(ctx, cfgRoot);
        const std::string drmMode = getStringProperty(ctx, options, "drmMode", "");
        if (std::sscanf(drmMode.c_str(), "%dx%d%c", &drmWidth, &drmHeight, &extra) != 2 ||
            drmWidth < 64 || drmWidth > 4096 || drmHeight < 64 || drmHeight > 4096) {
            throwError(info, "Chromium requires a valid DRM envelope"); return;
        }
        int lockFd = open(joinPath(workdir, "browser-host.lock").c_str(), O_CREAT | O_RDWR | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK, 0600);
        struct stat st;
        if (lockFd < 0 || fstat(lockFd, &st) || !S_ISREG(st.st_mode) || st.st_uid != geteuid()
            || fchmod(lockFd, 0600) || flock(lockFd, LOCK_EX | LOCK_NB)) {
            if (lockFd >= 0) close(lockFd);
            throwError(info, "Chromium start is already in progress"); return;
        }
        const std::string pidFile = joinPath(workdir, "browser.pid");
        process::Identity previous;
        if (readPidFile(pidFile, "", workdir, previous)) {
            close(lockFd);
            throwError(info, "previous Chromium session is still running or stopping"); return;
        }
        std::string session;
        if (!process::newSessionId(session) || !process::writeSessionValue(workdir, "browser-session", session)
            || !process::writeSessionValue(workdir, "input-enabled", "0")
            || !writeDisplayMode(workdir, mode, &error) || !prepareKeyboardDirs(workdir)) {
            close(lockFd); throwError(info, error.empty() ? "Chromium session preparation failed" : error); return;
        }
        unlink(browserExitStatusPath(workdir).c_str());
        unlink(joinPath(workdir, "host-scene").c_str());
        const std::string log = getStringProperty(ctx, options, "logPath", joinPath(workdir, "chromium.log"));
        ensureDirRecursive(parentDir(log));
        std::map<std::string, std::string> env = {
            {"CHROMIUM_VAR_DIR", workdir}, {"CHROMIUM_SESSION_ID", session},
            {"CHROMIUM_OUTPUT_MODE", "cooperative"}, {"CHROMIUM_PLATFORM_BRINGUP", "1"},
            {"CHROMIUM_PAUSE_MINIAPP", "0"}, {"CHROMIUM_PEN_GPU_LIBRARY_SCOPE", "scoped"},
            {"CHROMIUM_DIAGNOSTIC_NO_SANDBOX", "1"}, {"CHROMIUM_TEST_TIMEOUT", std::to_string(timeout)},
            {"CHROMIUM_PEN_MEMORY_POLICY", "auto"}, {"CHROMIUM_GPU_MODE", gpu},
            {"CHROMIUM_PANEL_WIDTH", std::to_string(width)}, {"CHROMIUM_PANEL_HEIGHT", std::to_string(height)},
            {"CHROMIUM_PANEL_ROTATION", std::to_string(rotation)},
            {"CHROMIUM_SCANOUT_X", std::to_string(x)}, {"CHROMIUM_SCANOUT_Y", std::to_string(y)},
            {"CHROMIUM_DRM_DEVICE", getStringProperty(ctx, options, "drm", "/dev/dri/card0")},
            {"CHROMIUM_BROWSER_MODE", mode}, {"CHROMIUM_INPUT_BRINGUP", inputEnabled ? "1" : "0"},
            {"CHROMIUM_HOST_SCENE_REQUIRED", inputEnabled ? "1" : "0"},
            {"CHROMIUM_RESUME_SESSION", getBoolProperty(ctx, options, "resumeSession", false) ? "1" : "0"},
            {"CHROMIUM_WPE_IMPORT_MODE", getBoolProperty(ctx, options, "importWpeData", true) ? "auto" : "off"},
        };
        if (inputEnabled) {
            env["CHROMIUM_TOUCH_DEVICE"] = touchDevice;
            env["CHROMIUM_TOUCH_ROTATION"] = std::to_string(touchRotation);
            env["CHROMIUM_TOUCH_OFFSET_X"] = std::to_string(touchX);
            env["CHROMIUM_TOUCH_OFFSET_Y"] = std::to_string(touchY);
        }
        if (capture)
            env["CHROMIUM_CAPTURE_SOCKET"] = joinPath(workdir, "capture.sock");
        if (diagnostics) env["CHROMIUM_PEN_DIAGNOSTICS"] = "1";
        if (!gpuStartupOverride.empty()) env["CHROMIUM_GPU_STARTUP_OVERRIDE"] = gpuStartupOverride;
        process::Identity identity;
        const bool spawned = process::spawnSupervisor(runtime, workdir, log,
            getStringProperty(ctx, options, "url", "about:blank"), env, identity, error);
        if (!spawned || !writePidFile(pidFile, identity)) {
            if (spawned) process::requestSupervisorStop(identity);
            close(lockFd); throwError(info, spawned ? "Chromium identity publication failed" : error); return;
        }
        close(lockFd);
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            browserPid_ = identity.pid; pidFile_ = pidFile; workdir_ = workdir; runtimePath_ = runtime;
            hostFrameworkRotation_ = frameworkRotation; hostGestureEdge_ = gestureEdge;
            hostDrmWidth_ = drmWidth; hostDrmHeight_ = drmHeight; hostOffsetX_ = x; hostOffsetY_ = y;
            hostDiagnostics_ = diagnostics; hostPublication_ = std::make_shared<HostScenePublication>();
        }
        publishState("starting", "chromium session=" + session);
        info.GetReturnValue().Set(static_cast<int32_t>(identity.pid));
    }

    void stopBrowser(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string expectedSession = getStringProperty(ctx, options, "session", "");
        if (!expectedSession.empty() && !validSessionId(expectedSession)) {
            throwError(info, "Invalid browser stop session");
            return;
        }
        std::string pidFile;
        std::string runtimePath;
        std::string scopedWorkdir;
        process::Identity identity;
        bool identityValid = false;
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            pidFile = !workdir.empty() ? joinPath(workdir, "browser.pid") : pidFile_;
            runtimePath = runtimePath_;
            scopedWorkdir = !workdir.empty() ? workdir : workdir_;
        }
        identityValid = readPidFile(pidFile, runtimePath, scopedWorkdir, identity);
        if (identityValid && fileExists(joinPath(identity.runtimePath, "pen_browser"))) {
            const std::string session = expectedSession.empty()
                ? process::readSessionValue(scopedWorkdir, "browser-session") : expectedSession;
            if (!process::requestSessionStop(identity, session)) {
                throwError(info, "Chromium stop request failed");
                return;
            }
            hostInputState_->cancelSession(session);
            hostScene_->cancelSession(session);
            // Keep PID identity until the supervisor finishes child/module
            // cleanup. A new start must not race that asynchronous teardown.
            publishState("stopping", "chromium");
            info.GetReturnValue().Set(true);
            return;
        }
        if (!expectedSession.empty()) {
            // A fenced Chromium stop must never fall through to legacy scoped
            // process cleanup when the expected supervisor is already gone.
            info.GetReturnValue().Set(false);
            return;
        }
        const auto scopedProcesses = collectScopedBrowserProcesses(runtimePath, scopedWorkdir);

        // Complete cleanup before returning. The JSAPI object is a process-wide
        // singleton and the framework may disable or unload its native module
        // after page teardown; a detached native thread would then execute
        // unmapped code. Normal exits complete quickly, while the waits below
        // remain bounded for damaged processes.
        if (identityValid)
            signalIdentity(identity, SIGTERM);
        else if (!pidFile.empty())
            unlink(pidFile.c_str());
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            if (pidFile.empty() || pidFile == pidFile_) browserPid_ = -1;
        }
        if (identityValid && !waitForIdentityExit(identity, 2000)) {
            signalIdentity(identity, SIGKILL);
            waitForIdentityExit(identity, 1000);
        }
        if (identityValid && !pidFile.empty()) {
            process::Identity recorded;
            if (process::parseIdentity(readFile(pidFile), recorded)
                && recorded.pid == identity.pid
                && recorded.startTime == identity.startTime)
                unlink(pidFile.c_str());
        }
        cleanupBrowserProcesses(scopedProcesses);
        publishState("stopped", "ok");
        info.GetReturnValue().Set(true);
    }

    void isBrowserRunning(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        std::string pidFile;
        std::string runtimePath;
        process::Identity identity;
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            pidFile = !workdir.empty() ? joinPath(workdir, "browser.pid") : pidFile_;
            runtimePath = runtimePath_;
        }
        const bool running = readPidFile(pidFile, runtimePath, workdir, identity);
        if (!running && !pidFile.empty())
            unlink(pidFile.c_str());
        info.GetReturnValue().Set(running);
    }

    void getBrowserStatus(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        process::Identity identity;
        const bool running = readPidFile(joinPath(workdir, "browser.pid"), "", workdir, identity);
        const std::string session = process::readSessionValue(workdir, "browser-session");
        std::string state = "exited";
        std::string reason;
        if (running) {
            if (!fileExists(joinPath(identity.runtimePath, "pen_browser"))) state = "running";
            else if (!validSessionId(session)) { state = "error"; reason = "invalid_session"; }
            else if (process::readSessionValue(workdir, "browser-stop.request") == session) state = "stopping";
            else if (process::readSessionValue(workdir, "browser-ready") == session) state = "ready";
            else state = "starting";
        } else {
            reason = parseJsonStringField(readFile(browserExitStatusPath(workdir)), "reason");
        }
        std::string host = "null";
        if (state == "ready" && JQuick::getAppid(ctx) == "8001779591038450") {
            bool bound;
            {
                std::lock_guard<std::mutex> lock(processMutex_);
                bound = !workdir.empty() && workdir == workdir_;
            }
            // Reuse the session's 200ms scene heartbeat. Keyboard completion
            // may remove current.json before onHide; foreground evidence must
            // not depend on a still-active input request.
            if (bound) host = hostScene_->poll(session, "host-scene", JQuick::getAppid(ctx));
        }
        std::ostringstream value;
        value << "{\"session\":\"" << (validSessionId(session) ? session : "")
              << "\",\"state\":\"" << state << "\",\"reason\":\"" << jsonEscape(reason)
              << "\",\"pid\":" << (running ? static_cast<long>(identity.pid) : -1)
              << ",\"host\":" << host << ",\"renderer\":"
              << process::rendererEvidenceJson(identity, session, state) << "}";
        info.GetReturnValue().Set(value.str());
    }

    void setBrowserVisible(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        if (JQuick::getAppid(ctx) != "8001779591038450") {
            info.GetReturnValue().Set(false);
            return;
        }
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string session = getStringProperty(ctx, options, "session", "");
        const bool visible = getBoolProperty(ctx, options, "visible", false);
        info.GetReturnValue().Set(process::setSessionVisibility(workdir, session, visible));
    }

    void getHostInputState(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string app = JQuick::getAppid(ctx);
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string session = getStringProperty(ctx, options, "session", "");
        const std::string id = getStringProperty(ctx, options, "id", "");
        bool bound;
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            bound = !workdir.empty() && workdir == workdir_;
        }
        const std::string request = bound ? readPrivateControlFile(
            joinPath(joinPath(keyboardDirForWorkdir(workdir), "requests"), "current.json")) : "";
        if (app != "8001779591038450" || !validSessionId(session) || !bound ||
            process::readSessionValue(workdir, "browser-session") != session ||
            parseJsonStringField(request, "session") != session || parseJsonStringField(request, "id") != id) {
            info.GetReturnValue().Set("{\"status\":\"invalid\"}");
            return;
        }
        info.GetReturnValue().Set(hostInputState_->poll(session, id, app));
    }

    void refreshHostScene(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string app = JQuick::getAppid(ctx);
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string session = getStringProperty(ctx, options, "session", "");
        bool bound;
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            bound = !workdir.empty() && workdir == workdir_;
        }
        if (!bound || app != "8001779591038450" || !validSessionId(session) ||
            process::readSessionValue(workdir, "browser-session") != session) {
            info.GetReturnValue().Set(false); return;
        }
        // This native call is executing on the JS caller's looper. Use the
        // exported Looper API rather than an optional context-helper overload.
        auto looper = JQuick::Looper::myLooper();
        if (!looper.get()) { info.GetReturnValue().Set(false); return; }
        hostinput::SceneConfig config;
        config.rotation = hostFrameworkRotation_; config.edge = hostGestureEdge_;
        config.width = hostDrmWidth_; config.height = hostDrmHeight_;
        config.x = hostOffsetX_; config.y = hostOffsetY_;
        const bool visible = getBoolProperty(ctx, options, "visible", false);
        const bool diagnostics = hostDiagnostics_;
        auto publication = hostPublication_;
        const auto publish = [workdir, session, visible, config, diagnostics, publication](const hostinput::Observation& value) {
            publishHostScene(workdir, session, value, visible, config, diagnostics, publication);
        };
        const auto observation = hostScene_->sample(session, "host-scene", app, publish,
            [looper](std::function<void()> callback) {
                JQuick::sp<JQuick::Handler> handler = new JQuick::Handler(looper);
                return handler->post(new JQuick::std::FunctionalTask(callback));
            });
        // Immediate visibility loss remains fail-closed; completed UI reads
        // subsequently publish on this JS looper, not on the next heartbeat.
        info.GetReturnValue().Set(publishHostScene(workdir, session, observation, visible, config, diagnostics, publication));
    }

    void consumeBrowserExitStatus(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        if (workdir.empty()) {
            info.GetReturnValue().Set("");
            return;
        }

        const std::string path = browserExitStatusPath(workdir);
        struct stat st;
        if (lstat(path.c_str(), &st) != 0 || !S_ISREG(st.st_mode) || st.st_size <= 0 || st.st_size > 4096) {
            info.GetReturnValue().Set("");
            return;
        }

        const std::string value = readFile(path);
        if (value.empty()) {
            info.GetReturnValue().Set("");
            return;
        }
        if (unlink(path.c_str()) != 0 && errno != ENOENT) {
            throwError(info, std::string("browser exit status consume failed: ") + path + ": " + std::strerror(errno));
            return;
        }
        publishState("browser_exit_status", value);
        info.GetReturnValue().Set(value);
    }

    void pollKeyboardRequest(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        if (workdir.empty()) {
            info.GetReturnValue().Set("");
            return;
        }

        const std::string requestPath = joinPath(joinPath(keyboardDirForWorkdir(workdir), "requests"), "current.json");
        struct stat st;
        if (stat(requestPath.c_str(), &st) != 0 || !S_ISREG(st.st_mode)) {
            info.GetReturnValue().Set("");
            return;
        }

        info.GetReturnValue().Set(readFile(requestPath));
    }

    void pollKeyboardCompletion(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string id = getStringProperty(ctx, options, "id", "");
        if (workdir.empty() || !isSafeKeyboardId(id)) {
            info.GetReturnValue().Set("");
            return;
        }
        const std::string statusPath = joinPath(
            joinPath(keyboardDirForWorkdir(workdir), "status"), id + ".json");
        struct stat st;
        if (stat(statusPath.c_str(), &st) != 0 || !S_ISREG(st.st_mode)) {
            info.GetReturnValue().Set("");
            return;
        }
        const std::string value = readFile(statusPath);
        info.GetReturnValue().Set(value);
    }

    void ackKeyboardCompletion(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string id = getStringProperty(ctx, options, "id", "");
        if (workdir.empty()) {
            throwError(info, "workdir is empty");
            return;
        }
        if (!isSafeKeyboardId(id)) {
            throwError(info, "invalid keyboard request id");
            return;
        }
        const std::string statusPath = joinPath(
            joinPath(keyboardDirForWorkdir(workdir), "status"), id + ".json");
        if (unlink(statusPath.c_str()) != 0 && errno != ENOENT) {
            throwError(info, std::string("keyboard completion ack failed: ") +
                statusPath + ": " + std::strerror(errno));
            return;
        }
        publishState("keyboard_completion_ack", id);
        info.GetReturnValue().Set(true);
    }

    void respondKeyboardRequest(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string id = getStringProperty(ctx, options, "id", "");
        const std::string session = getStringProperty(ctx, options, "session", "");
        const bool confirmed = getBoolProperty(ctx, options, "confirmed", false);
        const std::string text = getStringProperty(ctx, options, "text", "");
        const int sequence = std::max(0, getIntProperty(ctx, options, "sequence", 0));

        if (workdir.empty()) {
            throwError(info, "workdir is empty");
            return;
        }
        if (!isSafeKeyboardId(id)) {
            throwError(info, "invalid keyboard request id");
            return;
        }
        if (!process::keyboardResponseSessionMatches(workdir, session)) {
            throwError(info, "stale keyboard browser session");
            return;
        }
        if (!prepareKeyboardDirs(workdir)) {
            throwError(info, std::string("keyboard dir mkdir failed: ") + keyboardDirForWorkdir(workdir));
            return;
        }

        const std::string keyboardDir = keyboardDirForWorkdir(workdir);
        const std::string responsesDir = joinPath(keyboardDir, "responses");
        const std::string responsePath = joinPath(responsesDir, id + (confirmed ? ".ok" : ".cancel"));
        std::ostringstream payload;
        payload << "{\"sequence\":" << sequence;
        if (!session.empty()) payload << ",\"session\":\"" << session << "\"";
        if (confirmed) payload << ",\"text\":\"" << jsonEscape(text) << "\"";
        payload << "}";
        if (!writeFileAtomic(responsePath, payload.str(), 0600, true)) {
            throwError(info, std::string("keyboard response write failed: ") + responsePath + ": " + std::strerror(errno));
            return;
        }
        publishState("keyboard_response", id + (confirmed ? ":ok" : ":cancel"));
        info.GetReturnValue().Set(true);
    }

    void updateKeyboardRequest(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string id = getStringProperty(ctx, options, "id", "");
        const std::string session = getStringProperty(ctx, options, "session", "");
        const std::string text = getStringProperty(ctx, options, "text", "");
        const int sequence = std::max(0, getIntProperty(ctx, options, "sequence", 0));

        if (workdir.empty()) {
            throwError(info, "workdir is empty");
            return;
        }
        if (!isSafeKeyboardId(id)) {
            throwError(info, "invalid keyboard request id");
            return;
        }
        if (!process::keyboardResponseSessionMatches(workdir, session)) {
            throwError(info, "stale keyboard browser session");
            return;
        }
        if (!prepareKeyboardDirs(workdir)) {
            throwError(info, std::string("keyboard dir mkdir failed: ") + keyboardDirForWorkdir(workdir));
            return;
        }

        const std::string keyboardDir = keyboardDirForWorkdir(workdir);
        const std::string updatePath = joinPath(joinPath(keyboardDir, "responses"), id + ".update");
        std::ostringstream payload;
        payload << "{\"sequence\":" << sequence;
        if (!session.empty()) payload << ",\"session\":\"" << session << "\"";
        payload << ",\"text\":\"" << jsonEscape(text) << "\"}";
        if (!writeFileAtomic(updatePath, payload.str(), 0600, false)) {
            throwError(info, std::string("keyboard update write failed: ") + updatePath + ": " + std::strerror(errno));
            return;
        }
        publishState("keyboard_update", id);
        info.GetReturnValue().Set(true);
    }

    void getKeyboardProfile(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        std::string overrideMode = normalizeKeyboardBackend(
            getStringProperty(ctx, options, "override", "auto"));
        if (overrideMode.empty()) overrideMode = "auto";

        std::string learned;
        if (!workdir.empty()) {
            learned = normalizeKeyboardBackend(
                parseJsonStringField(readFile(keyboardBackendPath(workdir)), "backend"), false);
        }
        const std::string mode = overrideMode == "auto"
            ? (learned.empty() ? "auto" : learned)
            : overrideMode;
        const std::string source = overrideMode != "auto"
            ? "override"
            : (learned.empty() ? "probe" : "learned");

        std::ostringstream ss;
        ss << "{";
        ss << "\"mode\":\"" << mode << "\",";
        ss << "\"learned\":\"" << learned << "\",";
        ss << "\"source\":\"" << source << "\"";
        ss << "}";
        info.GetReturnValue().Set(ss.str());
    }

    void reportKeyboardBackend(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string backend = normalizeKeyboardBackend(
            getStringProperty(ctx, options, "backend", ""), false);
        const bool successful = getBoolProperty(ctx, options, "successful", false);
        const std::string evidence = getStringProperty(ctx, options, "evidence", "");
        if (workdir.empty()) {
            throwError(info, "workdir is empty");
            return;
        }
        if (backend.empty()) {
            throwError(info, "invalid keyboard backend");
            return;
        }
        if (!prepareKeyboardDirs(workdir)) {
            throwError(info, std::string("keyboard dir mkdir failed: ") + keyboardDirForWorkdir(workdir));
            return;
        }

        const std::string path = keyboardBackendPath(workdir);
        if (!successful) {
            const std::string stored = normalizeKeyboardBackend(
                parseJsonStringField(readFile(path), "backend"), false);
            if (stored == backend && unlink(path.c_str()) != 0 && errno != ENOENT) {
                throwError(info, std::string("keyboard backend clear failed: ") +
                    path + ": " + std::strerror(errno));
                return;
            }
            publishState("keyboard_backend_failed", backend + ":" + evidence);
            info.GetReturnValue().Set(true);
            return;
        }

        std::ostringstream payload;
        payload << "{\"backend\":\"" << backend << "\",";
        payload << "\"evidence\":\"" << jsonEscape(evidence) << "\"}";
        if (!writeFileAtomic(path, payload.str(), 0600, true)) {
            throwError(info, std::string("keyboard backend write failed: ") +
                path + ": " + std::strerror(errno));
            return;
        }
        publishState("keyboard_backend_selected", backend + ":" + evidence);
        info.GetReturnValue().Set(true);
    }

    void getHostApplicationConfig(JQFunctionInfo& info)
    {
        const char* path = "/etc/miniapp/resources/local_packages.json";
        std::string registry;
        int fd = open(path, O_RDONLY | O_CLOEXEC | O_NONBLOCK);
        struct stat status;
        if (fd >= 0 && fstat(fd, &status) == 0 && S_ISREG(status.st_mode)
            && status.st_size > 0 && status.st_size <= 1024 * 1024) {
            registry.resize(static_cast<size_t>(status.st_size));
            size_t offset = 0;
            while (offset < registry.size()) {
                const ssize_t count = read(fd, &registry[offset], registry.size() - offset);
                if (count < 0 && errno == EINTR) continue;
                if (count <= 0) break;
                offset += static_cast<size_t>(count);
            }
            if (offset != registry.size()) registry.clear();
        }
        if (fd >= 0) close(fd);
        const std::string value = "{\"appId\":\"" + jsonEscape(JQuick::getAppid(info.GetContext()))
            + "\",\"registry\":\"" + jsonEscape(registry) + "\"}";
        info.GetReturnValue().Set(value);
    }

    void getSystemDisplayConfig(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        const std::string cfg = readFile("/etc/miniapp/resources/cfg.json");
        int width = 0;
        int height = 0;
        int direction = kDefaultRotation;
        int videoDirection = -1;
        int touchDirection = -1;
        int touchOffsetX = 0;
        int touchOffsetY = 0;
        int scanoutOffsetX = 0;
        int scanoutOffsetY = 0;
        int fpsMax = 0;
        std::string touchDevice;

        std::string source = cfg.empty() ? "missing" : "invalid";
        if (!cfg.empty()) {
            JSValue root = JS_ParseJSON(ctx, cfg.c_str(), cfg.size(), "miniapp-display-config");
            if (!JS_IsException(root) && JS_IsObject(root)) {
                JSValue screen = JS_GetPropertyStr(ctx, root, "screen");
                JSValue device = JS_GetPropertyStr(ctx, root, "device");
                const bool dimensionsValid =
                    getBoundedIntProperty(ctx, screen, "width", 64, 4096, width) &&
                    getBoundedIntProperty(ctx, screen, "height", 64, 4096, height);
                getBoundedIntProperty(ctx, screen, "direction", -1080, 1080, direction);
                getBoundedIntProperty(ctx, screen, "video_direction", -1080, 1080, videoDirection);
                getBoundedIntProperty(ctx, screen, "tp_direction", -1080, 1080, touchDirection);
                getBoundedIntProperty(ctx, screen, "tp_xoffset", -4096, 4096, touchOffsetX);
                getBoundedIntProperty(ctx, screen, "tp_yoffset", -4096, 4096, touchOffsetY);
                getBoundedIntProperty(ctx, screen, "xoffset", 0, 4096, scanoutOffsetX);
                getBoundedIntProperty(ctx, screen, "yoffset", 0, 4096, scanoutOffsetY);
                getBoundedIntProperty(ctx, screen, "fps_max", 1, 240, fpsMax);
                touchDevice = getStringObjectProperty(ctx, device, "tp");
                if (touchDevice.size() > 255 || (!touchDevice.empty() && touchDevice[0] != '/'))
                    touchDevice.clear();
                source = dimensionsValid ? "system_cfg" : "invalid";
                JS_FreeValue(ctx, screen);
                JS_FreeValue(ctx, device);
            } else if (JS_IsException(root)) {
                JSValue exception = JS_GetException(ctx);
                JS_FreeValue(ctx, exception);
            }
            JS_FreeValue(ctx, root);
        }

        direction = normalizeRotationValue(direction, kDefaultRotation);
        videoDirection = videoDirection >= 0 ? normalizeRotationValue(videoDirection, direction) : direction;
        touchDirection = touchDirection >= 0 ? normalizeRotationValue(touchDirection, videoDirection) : videoDirection;
        const std::string drmMode = currentDrmModeSpec();
        const int displayPower = browser::display::currentDisplayPower();
        int panelWidth = width;
        int panelHeight = height;
        if ((videoDirection == 90 || videoDirection == 270) && panelWidth > 0 && panelHeight > 0 && panelWidth < panelHeight)
            std::swap(panelWidth, panelHeight);
        const std::string panelSize = panelWidth > 0 && panelHeight > 0
            ? std::to_string(panelWidth) + "x" + std::to_string(panelHeight)
            : "";

        std::ostringstream ss;
        ss << "{";
        ss << "\"source\":\"" << source << "\",";
        ss << "\"width\":" << width << ",";
        ss << "\"height\":" << height << ",";
        ss << "\"panelSize\":\"" << jsonEscape(panelSize) << "\",";
        ss << "\"frameworkRotation\":" << direction << ",";
        ss << "\"videoRotation\":" << videoDirection << ",";
        ss << "\"touchRotation\":" << touchDirection << ",";
        ss << "\"touchOffsetX\":" << touchOffsetX << ",";
        ss << "\"touchOffsetY\":" << touchOffsetY << ",";
        ss << "\"screenOffsetX\":" << scanoutOffsetX << ",";
        ss << "\"screenOffsetY\":" << scanoutOffsetY << ",";
        ss << "\"fpsMax\":" << fpsMax << ",";
        ss << "\"displayPowerKnown\":" << (displayPower >= 0 ? "true" : "false") << ",";
        ss << "\"displayPower\":" << displayPower << ",";
        ss << "\"drmMode\":\"" << jsonEscape(drmMode) << "\",";
        ss << "\"touchDevice\":\"" << jsonEscape(touchDevice) << "\"";
        ss << "}";
        info.GetReturnValue().Set(ss.str());
    }

    void getDrmScreenSize(JQFunctionInfo& info)
    {
        info.GetReturnValue().Set(currentDrmModeSpec());
    }

    void getDisplayMode(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(
            getStringProperty(ctx, options, "workdir", ""));
        info.GetReturnValue().Set(readDisplayMode(workdir));
    }

protected:
    void OnGCCollect() override
    {
    }

private:
    std::string normalizeWorkdir(const std::string& value)
    {
        if (!value.empty()) {
            if (value[value.size() - 1] == '/') return value.substr(0, value.size() - 1);
            return value;
        }
        std::lock_guard<std::mutex> lock(processMutex_);
        return workdir_;
    }

    void publishState(const std::string& state, const std::string& detail)
    {
        LOGI("%s state %s %s", kTag, state.c_str(), detail.c_str());
    }

    void publishError(const std::string& message)
    {
        LOGE("%s error %s", kTag, message.c_str());
    }

    void throwError(JQFunctionInfo& info, const std::string& message)
    {
        publishError(message);
        info.GetReturnValue().ThrowInternalError("%s", message.c_str());
    }

    void stopBrowserByPath(const std::string& pidFile, const std::string& runtimePath,
        const std::string& workdir)
    {
        process::Identity identity;
        if (!readPidFile(pidFile, runtimePath, workdir, identity)) {
            if (!pidFile.empty()) unlink(pidFile.c_str());
            std::lock_guard<std::mutex> lock(processMutex_);
            if (pidFile.empty() || pidFile == pidFile_) browserPid_ = -1;
            return;
        }

        signalIdentity(identity, SIGTERM);
        if (!waitForIdentityExit(identity, 2000)) {
            signalIdentity(identity, SIGKILL);
            waitForIdentityExit(identity, 1000);
        }

        if (!pidFile.empty()) unlink(pidFile.c_str());
        std::lock_guard<std::mutex> lock(processMutex_);
        if (pidFile.empty() || pidFile == pidFile_) browserPid_ = -1;
    }

    std::mutex processMutex_;
    pid_t browserPid_;
    std::string pidFile_;
    std::string workdir_;
    std::string runtimePath_;
    std::unique_ptr<hostinput::Observer> hostInputState_;
    std::unique_ptr<hostinput::Observer> hostScene_;
    bool hostDiagnostics_ = false;
    std::shared_ptr<HostScenePublication> hostPublication_ = std::make_shared<HostScenePublication>();
    int hostFrameworkRotation_ = -1, hostGestureEdge_ = 0;
    int hostDrmWidth_ = 0, hostDrmHeight_ = 0, hostOffsetX_ = 0, hostOffsetY_ = 0;
};

static JSValue createBrowserPlayer(JQModuleEnv* env)
{
    JQFunctionTemplateRef tpl = JQFunctionTemplate::New(env, "browserPlayer");
    tpl->InstanceTemplate()->setObjectCreator([]() {
        static JSBrowserPlayer* player = []() {
            JSBrowserPlayer* instance = new JSBrowserPlayer();
            instance->REF();
            return instance;
        }();
        return player;
    });

    tpl->SetProtoMethod("prepareRuntime", &JSBrowserPlayer::prepareRuntime);
    tpl->SetProtoMethod("startBrowser", &JSBrowserPlayer::startBrowser);
    tpl->SetProtoMethod("stopBrowser", &JSBrowserPlayer::stopBrowser);
    tpl->SetProtoMethod("isBrowserRunning", &JSBrowserPlayer::isBrowserRunning);
    tpl->SetProtoMethod("getBrowserStatus", &JSBrowserPlayer::getBrowserStatus);
    tpl->SetProtoMethod("setBrowserVisible", &JSBrowserPlayer::setBrowserVisible);
    tpl->SetProtoMethod("getHostInputState", &JSBrowserPlayer::getHostInputState);
    tpl->SetProtoMethod("refreshHostScene", &JSBrowserPlayer::refreshHostScene);
    tpl->SetProtoMethod("consumeBrowserExitStatus", &JSBrowserPlayer::consumeBrowserExitStatus);
    tpl->SetProtoMethod("pollKeyboardRequest", &JSBrowserPlayer::pollKeyboardRequest);
    tpl->SetProtoMethod("pollKeyboardCompletion", &JSBrowserPlayer::pollKeyboardCompletion);
    tpl->SetProtoMethod("ackKeyboardCompletion", &JSBrowserPlayer::ackKeyboardCompletion);
    tpl->SetProtoMethod("updateKeyboardRequest", &JSBrowserPlayer::updateKeyboardRequest);
    tpl->SetProtoMethod("respondKeyboardRequest", &JSBrowserPlayer::respondKeyboardRequest);
    tpl->SetProtoMethod("getKeyboardProfile", &JSBrowserPlayer::getKeyboardProfile);
    tpl->SetProtoMethod("reportKeyboardBackend", &JSBrowserPlayer::reportKeyboardBackend);
    tpl->SetProtoMethod("getSystemDisplayConfig", &JSBrowserPlayer::getSystemDisplayConfig);
    tpl->SetProtoMethod("getHostApplicationConfig", &JSBrowserPlayer::getHostApplicationConfig);
    tpl->SetProtoMethod("getDrmScreenSize", &JSBrowserPlayer::getDrmScreenSize);
    tpl->SetProtoMethod("getDisplayMode", &JSBrowserPlayer::getDisplayMode);
    return tpl->CallConstructor();
}

}  // namespace

void browser_init(JQModuleEnv* env)
{
    env->setModuleExport("browserPlayer", createBrowserPlayer(env));
}

}  // namespace browser

// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "jqutil_v2/jqutil.h"
#include "utils/log.h"
#include "BrowserDisplayConfig.h"
#include "BrowserParentSurface.h"
#include "BrowserFilesystem.h"
#include "BrowserProcessIdentity.h"
#include "BrowserSpawn.h"
#include "BrowserUpdateBridge.h"
#include "BrowserRendererStatus.h"
#include "BrowserSessionPolicy.h"
#include "BrowserHostInputState.h"
#include "BrowserHostScene.h"
#include "BrowserTouchPlatform.h"
#include "BrowserElementFocus.h"
#include "BrowserTouchDevice.h"
#include "BrowserLaunchDiagnostics.h"
#include "BrowserPerformance.h"
#include "../../../chromium/shared/pen-launch-budget.h"
#include "../../../chromium/shared/pen-device-consent.h"
#include "../../../chromium/shared/pen-launch-ui.h"
#include "../../../chromium/shared/pen-run-log.h"
#include "../../../chromium/shared/pen-launch-input.h"
#include "../../../chromium/shared/pen-page-tools-edge.h"
#include "../../../chromium/shared/pen-orientation.h"
#include "../../../chromium/shared/pen-orientation-io.h"
#include "BrowserVisibilityCopy.h"
#include "../../../chromium/shared/pen-webgl-sync-policy.h"
#include "JQuickContext.h"
#include "looper/FunctionalTask.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <fstream>
#include <map>
#include <mutex>
#include <sstream>
#include <string>
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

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

static std::string joinPath(const std::string& base, const std::string& name)
{
    if (base.empty()) return name;
    if (base[base.size() - 1] == '/') return base + name;
    return base + "/" + name;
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

static bool chromiumEngineRequested(JSContext* ctx, JSValueConst options)
{
    JSValue engine = getObjectProperty(ctx, options, "engine");
    size_t length = 0;
    const char* value = JS_IsString(engine) ? JS_ToCStringLen(ctx, &length, engine) : nullptr;
    const bool accepted = JS_IsUndefined(engine) || (value && std::string(value, length) == "chromium");
    if (value) JS_FreeCString(ctx, value);
    JS_FreeValue(ctx, engine);
    return accepted;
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
    double parsed = 0;
    const bool valid = JS_ToFloat64(ctx, &parsed, value) == 0 && parsed >= minimum && parsed <= maximum &&
        parsed == static_cast<int>(parsed);
    JS_FreeValue(ctx, value);
    if (valid)
        result = static_cast<int>(parsed);
    return valid;
}

static int configuredRotation(JSContext* ctx, JSValueConst screen, const char* name)
{
    int value;
    return getBoundedIntProperty(ctx, screen, name, -1080, 1080, value)
        ? normalizeRotationValue(value, -1) : -1;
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
    std::vector<std::string> executables = {"browser-supervisor", "pen_browser", "pen_state", "pen-update-verify", "pen-orientation-sensor", "weston", "libexec/browser-spawn", "libexec/pen-launch-diag"};
    if (!cpuClean) executables.push_back("libexec/pen-gpu-probe");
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

struct HostScenePublication {
    std::weak_ptr<performance::Session> performance;
    std::string scene, diagnostic;
    hostinput::TouchPlatform touch;
    std::shared_ptr<hostinput::ElementFocus> focus=std::make_shared<hostinput::ElementFocus>();
    hostinput::FocusRequestQueue focusRequests;
    std::string focusState;
    pen_launch_input* meter=nullptr;
    ~HostScenePublication(){if(meter)munmap(meter,sizeof(*meter));}
};

static bool publishHostPermission(const std::string& workdir,const hostinput::FocusRequest& request,
    const hostinput::FocusFacts& facts,const std::shared_ptr<HostScenePublication>& publication,const char* source)
{
    timespec now{};
    const auto generation=process::readSessionValue(workdir,"display-generation");
    if(process::readSessionValue(workdir,"browser-session")!=request.session ||
       process::readSessionValue(workdir,"browser-stop.request")==request.session ||
       !request.generation || pen_display_generation(generation.c_str(),request.session.c_str())!=request.generation ||
       clock_gettime(CLOCK_MONOTONIC,&now) || !pen_touch_fresh(facts.observedNs,uint64_t(now.tv_sec)*1000000000+now.tv_nsec) ||
       !publication->touch.accepts(request.page,request.sequence))return false;
    const auto path=joinPath(workdir,"touch-lease");
    if(!publication->touch.publishObserved(request.session,request.page,request.sequence,request.visible,request.ime,
        facts.focus,facts.panel,facts.observedNs,[&](const pen_touch_lease& lease){
            const bool written=writeFileAtomic(path,std::string(reinterpret_cast<const char*>(&lease),sizeof(lease)),0600,false);
            if(auto lifecycle=publication->performance.lock())
                lifecycle->Foreground(written && (request.ime || pen_focus_granted(lease.reason)));
            if(written)return true;
            unlink(path.c_str());return false;
        }))return false;
    if(pen_launch_active(publication->meter,facts.observedNs))
        __atomic_store_n(&publication->meter->host_reason,publication->touch.reason(),__ATOMIC_RELAXED);
    const auto lease=publication->touch.displayLease(request.generation,request.displayVisible);
    const auto displayPath=joinPath(workdir,"display-lease");
    if(!writeFileAtomic(displayPath,std::string(reinterpret_cast<const char*>(&lease),sizeof(lease)),0600,false))unlink(displayPath.c_str());
    const auto state=std::string(source)+":"+facts.phase;
    if(state!=publication->focusState){publication->focusState=state;LOGI("Pen browser focus: source=%s phase=%s",source,facts.phase);}
    return true;
}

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

// Retire device bodies under the queue lock; leave its canonical Chromium
// index intact. The queue prunes missing bodies on its next normal Load().
bool clearLegacyDeviceReports(JSContext* ctx,int dir)
{
    struct stat st{};
    if(fstatat(dir,"state.json",&st,AT_SYMLINK_NOFOLLOW))return errno==ENOENT;
    const auto bytes=pen::private_state::Read(dir,"state.json",64*1024);
    if(bytes.empty())return false;
    JSValue state=JS_ParseJSON(ctx,bytes.data(),bytes.size(),"diagnostics-index");
    if(JS_IsException(state)){
        JSValue exception=JS_GetException(ctx);JS_FreeValue(ctx,exception);return false;
    }
    JSValue rows=JS_GetPropertyStr(ctx,state,"records"),length=JS_GetPropertyStr(ctx,rows,"length");
    int32_t count=0;
    bool ok=JS_IsArray(ctx,rows)==1 && !JS_ToInt32(ctx,&count,length) && count>=0 && count<=3;
    JS_FreeValue(ctx,length);
    for(int32_t i=0;ok && i<count;++i){
        JSValue row=JS_GetPropertyUint32(ctx,rows,static_cast<uint32_t>(i));
        const auto kind=getStringProperty(ctx,row,"kind","");
        const auto id=getStringProperty(ctx,row,"event_id","");
        if(kind=="device"){
            bool valid=id.size()==36;
            for(size_t j=0;valid && j<id.size();++j)
                valid=(j==8 || j==13 || j==18 || j==23)?id[j]=='-':
                    std::string("0123456789abcdef").find(id[j])!=std::string::npos;
            if(!valid)ok=false;
            else {
                const auto name=id+".json.gz";
                if(!fstatat(dir,name.c_str(),&st,AT_SYMLINK_NOFOLLOW)){
                    ok=S_ISREG(st.st_mode) && st.st_uid==geteuid() && st.st_nlink==1 &&
                        (st.st_mode&07777)==0600 && !unlinkat(dir,name.c_str(),0);
                }else ok=errno==ENOENT;
            }
        }else if(kind!="server_issue")ok=false;
        JS_FreeValue(ctx,row);
    }
    JS_FreeValue(ctx,rows);JS_FreeValue(ctx,state);
    if(!ok){JSValue exception=JS_GetException(ctx);JS_FreeValue(ctx,exception);}
    return ok && !fsync(dir);
}

class JSBrowserPlayer : public JQBaseObject {
public:
    JSBrowserPlayer()
        : browserPid_(-1), hostInputState_(hostinput::createObserver()), hostScene_(hostinput::createObserver(true))
    {
    }

    ~JSBrowserPlayer() override {
        if(performance_)performance_->Cancel();
        process::Identity identity;
        if(!activeSession_.empty() && process::readSessionValue(workdir_,"browser-session")==activeSession_ &&
           readPidFile(pidFile_,runtimePath_,workdir_,identity) && identity.pid==browserPid_)
            process::requestSessionStop(identity,activeSession_);
    }

    void OnCtor(JQFunctionInfo& info) override
    {
        try {
            auto* ctx=info.GetContext();
            JQuick::wp<JQBaseObject> owner(this);
            UpdateBridge::Schedule schedule=[owner](std::function<void()> task) {
                auto native=owner.promote();if(!native)return false;
                auto handler=native->jsHandler();if(!handler)return false;
                handler->run(new JQuick::std::FunctionalTask([owner,task] {
                    auto current=owner.promote();
                    if(current.get() && current->isAttached() && !current->isJSCallDisabled())task();
                }));
                return true;
            };
            updateBridge_=std::make_shared<UpdateBridge>(JQuick::getAppid(ctx),JQuick::getDataDir(ctx),JQuick::getWorkspace(ctx),std::move(schedule));
        } catch (const std::exception& error) {
            LOGE("%s update bridge unavailable: %s",kTag,error.what());
            updateBridge_.reset();
        }
    }

    void updateInstall(JQAsyncInfo& info)
    {
        if(!updateBridge_) { info.postError("update_install_unavailable"); return; }
        updateBridge_->Invoke(info);
    }

    void getStartupPreference(JQAsyncInfo& info)
    {
        if(!updateBridge_) {info.postError("startup_context_unavailable");return;}
        updateBridge_->ReadStartupPreference(info);
    }

    void launchDiagnostics(JQFunctionInfo& info)
    {
        JSContext* ctx=info.GetContext();
        if(JQuick::getAppid(ctx)!="8001237796221269"){info.GetReturnValue().Set("");return;}
        const std::string data=JQuick::getDataDir(ctx), workspace=JQuick::getWorkspace(ctx);
        if(data.empty()||data.front()!='/'||workspace.empty()||workspace.front()!='/'){info.GetReturnValue().Set("");return;}
        const std::string work=data+"/browser/chromium",dir=work+"/diagnostics";
        std::string op=getStringProperty(ctx,info.Length()?info[0]:JS_UNDEFINED,"operation","");
        // Local UI state only. Never open the diagnostics queue or change upload consent.
        if (op == "browserTermsV1") {
            const bool noSandbox = getBoolProperty(ctx, info[0], "noSandbox", false);
            const bool maliOnly = getBoolProperty(ctx, info[0], "maliOnly", false);
            const std::string path = data + "/browser/browser-terms.v1.1";
            const std::string scope = std::string("1.1:") + (noSandbox ? "unsandboxed" : "standard")
                + (maliOnly ? ":mali-only" : ":generic");
            const bool confirmed = getBoolProperty(ctx, info[0], "confirmed", false);
            const bool saved=confirmed ? writeFileAtomic(path, scope) : readPrivateControlFile(path)==scope;
            termsAccepted_=confirmed || saved;
            info.GetReturnValue().Set(saved);
            return;
        }
        const auto owner=getStringProperty(ctx,info.Length()?info[0]:JS_UNDEFINED,"owner","");
        bool uiConfirmed=false;
        const bool polling=op=="poll";
        if(op=="poll") {
            if(owner.empty() || owner!=launchCode_){info.GetReturnValue().Set("");return;}
            pen::launch_ui::Request request;
            const auto session=process::readSessionValue(work,"browser-session");
            if(pen::launch_ui::Accept(process::readSessionValue(work,"launcher-diagnostics-request"),session,
                process::readSessionValue(work,"browser-stop.request"),launchUiRequest_,request)) {
                launchUiRequest_=request.id;op=request.action;uiConfirmed=true;
            } else op="status";
        }
        if(op=="holeStart"||op=="holeEnd"||op=="holeCancel"){
            auto pub=hostPublication_;
            timespec t{};
            if(owner==launchCode_ && !owner.empty() && pub->meter && !clock_gettime(CLOCK_MONOTONIC,&t))
                pen_launch_count(pub->meter,uint64_t(t.tv_sec)*1000000000+t.tv_nsec,
                    op=="holeStart"?PEN_HOLE_START:op=="holeEnd"?PEN_HOLE_END:PEN_HOLE_CANCEL);
            info.GetReturnValue().Set(false);return;
        }
        if(op=="end"){
            if(owner==launchCode_){
                launchArmed_=false;
                termsAccepted_=false;
                launchDiag_.stop();manualDiag_.stop();
                int root=pen::private_state::Directory(work);
                if(root>=0){
                    if(validSessionId(activeSession_) && validSessionId(owner) &&
                        pen::private_state::Read(root,"browser-session",32)==activeSession_ &&
                        pen::private_state::Read(root,"launch-bind.v1",64)==owner+activeSession_){
                        unlinkat(root,"auto-network.v1",0);
                        unlinkat(root,"launch-bind.v1",0);
                        unlinkat(root,"launch-input.v1",0);
                    }
                    close(root);
                }
                launchCode_.clear();
                if(!manualEpoch_.empty() && process::readSessionValue(dir,"manual-upload")==manualEpoch_)
                    writeFileAtomic(dir+"/manual-upload","off",0600,true);
                if(validSessionId(manualCode_)){
                    int d=pen::private_state::Directory(dir);
                    if(d>=0){pen::private_state::Lock guard(d);if(guard)pen_launch::removeGroup(d,"launch-"+manualCode_);close(d);}
                }
            }
            info.GetReturnValue().Set(std::string());return;
        }
        if(op!="status" && op!="open" && op!="enable" && op!="disable" && op!="start" &&
            op!="manualUpload" && op!="cancelManual"){
            info.GetReturnValue().Set("");return;
        }
        std::string uploadConfig;
        bool uploadConfigured=false;
        if(secureLaunchCredential(workspace+"/assets",&uploadConfig)){
            JSValue config=JS_ParseJSON(ctx,uploadConfig.c_str(),uploadConfig.size(),"launch-upload-config");
            if(!JS_IsException(config) && JS_IsObject(config)){
                const auto token=getStringProperty(ctx,config,"token","");
                uploadConfigured=getStringProperty(ctx,config,"endpoint","")=="https://cdn.ls-jl.cn/api/logs" &&
                    token.size()>=32 && token.size()<=4096 &&
                    token.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/-=")==std::string::npos;
            }else if(JS_IsException(config)){
                JSValue exception=JS_GetException(ctx);JS_FreeValue(ctx,exception);
            }
            JS_FreeValue(ctx,config);
        }
        if(!ensureDirRecursive(dir)){info.GetReturnValue().Set("");return;}
        int consentDir=pen::private_state::Directory(dir);
        pen::device_consent::State consent;
        bool consentOk=consentDir>=0 && pen::device_consent::Load(consentDir,consent);
        if(op=="disable" || op=="enable"){
            launchDiag_.stop();manualDiag_.stop();
            consentOk=consentDir>=0 && pen::device_consent::Set(consentDir,op=="enable",consent);
            if(op=="disable"){
                if(auto* meter=pen_launch_map((work+"/launch-input.v1").c_str())){
                    __atomic_store_n(&meter->active,0,__ATOMIC_RELEASE);munmap(meter,sizeof(*meter));
                }
            }
        }
        bool cleanupPending=false;
        if(consentOk && (op=="disable" || op=="enable" ||
            (!consent.enabled() && op=="open" && !manualDiag_.active()))){
            int d=open(dir.c_str(),O_DIRECTORY|O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
            int lock=d>=0?openat(d,"lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600):-1;
            cleanupPending=lock<0 || flock(lock,LOCK_EX|LOCK_NB) ||
                !pen_launch::clearGroups(d) || !clearLegacyDeviceReports(ctx,d);
            if(!cleanupPending && unlinkat(d,"launch-status",0) && errno!=ENOENT)cleanupPending=true;
            if(lock>=0)close(lock);
            if(d>=0)close(d);
        }
        if(cleanupPending && op=="enable"){
            pen::device_consent::Set(consentDir,false,consent);consentOk=false;
        }
        if(launchCode_.empty() && (op=="open" || op=="start"))process::newSessionId(launchCode_);
        pen::run_log::Journal logs(work);
        bool logWriteOk=true;
        if(op=="open" || op=="start")logWriteOk=logs.Append(op=="open"?"Pen local: application-open":"Pen local: start-requested",true);
        // The first frame may not know the active Profile or OS route yet.
        // Discard a previous process's grant before waiting for this Window.
        if(op=="start" && !owner.empty() && owner==launchCode_){
            launchDiag_.stop();
            timespec now{};
            launchArmed_=termsAccepted_ && !clock_gettime(CLOCK_MONOTONIC,&now) &&
                (unlink((work+"/auto-network.v1").c_str())==0 || errno==ENOENT) &&
                uploadConfigured && consentOk && consent.enabled() && !cleanupPending;
            launchClick_=uint64_t(now.tv_sec)*1000000000+now.tv_nsec;
            launchAttempted_=false;
        }
        if(polling && launchArmed_){
            int root=pen::private_state::Directory(work);
            timespec now{};
            const bool canStart=!clock_gettime(CLOCK_MONOTONIC,&now) &&
                uint64_t(now.tv_sec)*1000000000+now.tv_nsec-launchClick_<60000000000ULL;
            const bool allowed=root>=0 &&
                validSessionId(activeSession_) &&
                pen::private_state::Read(root,"launch-bind.v1",64)==launchCode_+activeSession_ &&
                pen::private_state::Read(root,"browser-session",32)==activeSession_ &&
                pen::private_state::Read(root,"auto-network.v1",5)=="allow";
            if(root>=0)close(root);
            if(!allowed || !consentOk || !consent.enabled() || cleanupPending){
                launchDiag_.stop();
            }else if(canStart && !launchAttempted_ && uploadConfigured && !manualDiag_.active() && validSessionId(launchCode_)){
                launchAttempted_=true;
                if(launchDiag_.open(work,workspace+"/assets",launchCode_,consent.epoch))launchDiag_.click(launchClick_);
            }
        }
        if(op=="cancelManual" && owner==launchCode_){
            manualDiag_.stop();
            if(consentDir>=0)pen::private_state::Atomic(consentDir,"manual-upload","off");
        }
        bool manualRequestError=false;
        if(op=="manualUpload" && !logs.Bytes())manualRequestError=true;
        else if(op=="manualUpload" && owner==launchCode_ && !owner.empty() && uploadConfigured &&
            (uiConfirmed || getBoolProperty(ctx,info[0],"confirmed",false)) && !manualDiag_.active()){
            launchDiag_.stop();manualDiag_.stop();
            if(process::newSessionId(manualCode_) && process::newSessionId(manualEpoch_) && consentDir>=0 &&
                pen::private_state::Atomic(consentDir,"manual-job",manualCode_) &&
                pen::private_state::Atomic(consentDir,"manual-upload",manualEpoch_)){
                pen::private_state::Atomic(consentDir,"manual-status",manualCode_.substr(0,8)+":waiting:0:0");
                if(!manualDiag_.open(work,workspace+"/assets",manualCode_,manualEpoch_,true)){
                    manualRequestError=true;
                    pen::private_state::Atomic(consentDir,"manual-status",manualCode_.substr(0,8)+":storage:0:0");
                }
            }else manualRequestError=true;
        }
        std::string status=process::readSessionValue(dir,"launch-status");
        if(!consentOk || !consent.enabled() || status.size()>32 ||
            status.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyz:")!=std::string::npos)status.clear();
        auto manualStatus=consentDir>=0?pen::private_state::Read(consentDir,"manual-status",128):std::string();
        bool manualStatusWriteFailed=false;
        if(manualStatus.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyz:")!=std::string::npos)manualStatus.clear();
        if(consentDir>=0 && !manualDiag_.active() &&
            (manualStatus.find(":waiting:")!=std::string::npos || manualStatus.find(":uploading:")!=std::string::npos)){
            pen::private_state::Lock idle(consentDir,"manual-live.lock");
            const auto job=pen::private_state::Read(consentDir,"manual-job",32);
            if(idle && validSessionId(job) && manualStatus.compare(0,9,job.substr(0,8)+":")==0){
                const auto failed=job.substr(0,8)+":failed:0:0";
                manualStatusWriteFailed=!(pen::private_state::Atomic(consentDir,"manual-upload","off") &&
                    pen::private_state::Atomic(consentDir,"manual-status",failed));
                manualStatus=failed;
            }
        }
        const auto logState=process::readSessionValue(work,"run-log-status");
        if(consentDir>=0)close(consentDir);
        const auto reply=std::string("{\"request\":\"")+launchUiRequest_+"\",\"consent\":\""+(consentOk?consent.choice:"unset")+
            "\",\"owner\":\""+launchCode_+"\",\"status\":\""+status+
            "\",\"startupPolicy\":\"consent-v2"+
            "\",\"uploadConfigured\":"+(uploadConfigured?"true":"false")+
            ",\"manualStatus\":\""+manualStatus+"\",\"logBytes\":"+std::to_string(logs.Bytes())+
            ",\"logEnabled\":"+(logs.Enabled()?"true":"false")+
            ",\"logStorageError\":"+((!logs.valid() || !logWriteOk || manualStatusWriteFailed ||
                logState=="storage" || logState=="starting")?"true":"false")+
            ",\"consentStorageError\":"+(consentOk?"false":"true")+
            ",\"manualRequestError\":"+(manualRequestError?"true":"false")+
            ",\"cleanupPending\":"+(cleanupPending?"true":"false")+"}";
        const auto session=process::readSessionValue(work,"browser-session");
        const auto published=session+"\n"+reply;
        if(pen::launch_ui::Id(session) && published!=launchUiStatus_ &&
            process::writeSessionValue(work,"launcher-diagnostics-status",published))launchUiStatus_=published;
        info.GetReturnValue().Set(reply);
    }

    void prepareRuntime(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workspace = getStringProperty(ctx, options, "workspace", "");
        if (workspace.empty()) {
            throwError(info, "workspace is empty");
            return;
        }

        if (!chromiumEngineRequested(ctx, options)) {
            throwError(info, "invalid browser engine");
            return;
        }
        const std::string runtimeDir = joinPath(workspace, "assets/browser-runtime");
        std::string error;
        if (!ensureChromiumRuntimeReady(runtimeDir, error)) {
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
        if (!chromiumEngineRequested(ctx, options)) {
            throwError(info, "invalid browser engine");
            return;
        }
        startChromium(info, ctx, options);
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
        const bool webglSyncTiming = getBoolProperty(ctx, options, "webglSyncTiming", false);
        JSValue experimentValue = getObjectProperty(ctx, options, "webglSyncExperiment");
        const bool experimentValid = JS_IsUndefined(experimentValue) || JS_IsString(experimentValue);
        JS_FreeValue(ctx, experimentValue);
        const std::string webglSyncExperiment = getStringProperty(ctx, options, "webglSyncExperiment", "");
        if (!experimentValid || !pen::WebGLSyncExperimentAllowed(webglSyncExperiment, diagnostics,
                capture, inputEnabled, timeout, gpu == "off", !gpuStartupOverride.empty())) {
            throwError(info, "WebGL sync experiment requires bounded diagnostics and an available source-bound preset"); return;
        }
        if (!pen::WebGLSyncTimingAllowed(webglSyncTiming, diagnostics, capture, inputEnabled,
                timeout, gpu == "off", !gpuStartupOverride.empty())) {
            throwError(info, "WebGL sync timing requires bounded GPU diagnostics, capture and input"); return;
        }
        const int touchRotation = getIntProperty(ctx, options, "touchRotation", rotation);
        const int touchX = getIntProperty(ctx, options, "touchOffsetX", 0);
        const int touchY = getIntProperty(ctx, options, "touchOffsetY", 0);
        if (inputEnabled && (JQuick::getAppid(ctx) != "8001237796221269"
            || touchDevice.compare(0, 11, "/dev/input/") || touchDevice.size() > 255
            || (touchRotation != 0 && touchRotation != 90 && touchRotation != 180 && touchRotation != 270)
            || touchX < -4096 || touchX > 4096 || touchY < -4096 || touchY > 4096)) {
            throwError(info, "Chromium input requires the integration app and resolved system touch configuration"); return;
        }
        const std::string requestedMode = getStringProperty(ctx, options, "browserMode", "last");
        const std::string mode = requestedMode == "last" ? readDisplayMode(workdir) : normalizeDisplayMode(requestedMode);
        if (mode.empty()) { throwError(info, "invalid browser mode"); return; }
        int frameworkRotation = -1, nativeTouchRotation = -1, nativeHeight = 0, nativeWidth = 0;
        std::string configuredTouchDevice;
        int gestureEdge = hostinput::SceneConfig().edge, drmWidth = 0, drmHeight = 0;
        const std::string cfg = readFile("/etc/miniapp/resources/cfg.json");
        JSValue cfgRoot = JS_ParseJSON(ctx, cfg.c_str(), cfg.size(), "host-scene-config");
        if (!JS_IsException(cfgRoot) && JS_IsObject(cfgRoot)) {
            JSValue device = JS_GetPropertyStr(ctx, cfgRoot, "device");
            configuredTouchDevice = getStringObjectProperty(ctx, device, "tp");
            JS_FreeValue(ctx, device);
            JSValue screen = JS_GetPropertyStr(ctx, cfgRoot, "screen");
            JSValue vue = JS_GetPropertyStr(ctx, cfgRoot, "vue");
            frameworkRotation = configuredRotation(ctx, screen, "direction");
            nativeTouchRotation = configuredRotation(ctx, screen, "tp_direction");
            if (nativeTouchRotation < 0)
                nativeTouchRotation = configuredRotation(ctx, screen, "video_direction");
            if (nativeTouchRotation < 0) nativeTouchRotation = frameworkRotation;
            getBoundedIntProperty(ctx, screen, "height", 64, 4096, nativeHeight);
            getBoundedIntProperty(ctx, screen, "width", 64, 4096, nativeWidth);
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
        const auto output=display::currentDrmOutput();
        if (!output.error.empty()) {
            throwError(info,"Chromium DRM discovery failed: "+output.error); return;
        }
        const auto requested=getStringProperty(ctx,options,"drm","");
        if ((!requested.empty() && requested!=output.device) || drmMode!=output.mode) {
            throwError(info,"Chromium DRM output changed or conflicts with the launch geometry"); return;
        }
        if (inputEnabled) {
            display::TouchCalibration calibration;
            calibration.width=width;calibration.height=height;calibration.rotation=touchRotation;
            calibration.x=touchX;calibration.y=touchY;
            const auto selected=display::resolveTouchDevice(configuredTouchDevice,calibration,output.device);
            if (selected.path.empty() || selected.path!=touchDevice) {
                throwError(info,"Chromium touch discovery failed or changed: "+selected.error); return;
            }
        }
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
        try {
            pen_update_bridge::Journal journal(workdir);
            const auto operation=journal.Active();
            if(!operation.empty()) {
                const auto job=journal.Load(operation);const auto stage=job.at("stage");
                if(stage!="cancelled" && stage!="failed" && stage!="complete") {
                    const auto app=readFile(joinPath(JQuick::getWorkspace(ctx),"assets/browser-app.json"));
                    if(stage!="installed" || parseJsonStringField(app,"version")!=job.at("target")) {
                        close(lockFd);throwError(info,"An update is pending; reconcile it before starting Chromium");return;
                    }
                }
            }
        } catch(...) {close(lockFd);throwError(info,"Cannot inspect pending update");return;}
        std::string session;
        if (!process::newSessionId(session) || !process::writeSessionValue(workdir, "browser-session", session)
            || !process::writeSessionValue(workdir, "input-enabled", "0")
            || !writeDisplayMode(workdir, mode, &error) || !prepareKeyboardDirs(workdir)) {
            close(lockFd); throwError(info, error.empty() ? "Chromium session preparation failed" : error); return;
        }
        JSValue variants = getObjectProperty(ctx, options, "displayVariants");
        if (!JS_IsUndefined(variants)) {
            pen_orientation_table table{};
            table.magic=PEN_ORIENTATION_MAGIC;table.version=1;
            const char* modes[]={"native","rotate90","rotate180","rotate270"};
            std::memcpy(table.session,session.data(),32);
            bool valid=JS_IsArray(ctx,variants);
            for(unsigned i=0;i<4;++i) {
                JSValue item=JS_GetPropertyUint32(ctx,variants,i);
                auto& geometry=table.modes[i];
                const auto size=getStringProperty(ctx,item,"panelSize","");
                geometry.rotation=getIntProperty(ctx,item,"rotation",-1);
                geometry.touch_rotation=getIntProperty(ctx,item,"touchRotation",-1);
                geometry.right_inset=pen_tools_host_right_inset(nativeTouchRotation,
                    geometry.touch_rotation,nativeHeight,gestureEdge);
                valid=valid && std::sscanf(size.c_str(),"%dx%d%c",&geometry.width,&geometry.height,&extra)==2 &&
                    getStringProperty(ctx,item,"browserMode","")==modes[i] &&
                    getIntProperty(ctx,item,"scanoutOffsetX",-1)==x &&
                    getIntProperty(ctx,item,"scanoutOffsetY",-1)==y &&
                    getStringProperty(ctx,item,"drmMode","")==drmMode &&
                    getStringProperty(ctx,item,"touchDevice","")==touchDevice;
                if(mode==modes[i])table.initial=i;
                JS_FreeValue(ctx,item);
            }
            valid=valid && pen_orientation_table_valid(&table,session.c_str());
            const auto& initial=table.modes[table.initial];
            valid=valid && initial.width==width && initial.height==height &&
                initial.rotation==rotation && initial.touch_rotation==touchRotation;
            if(!valid || !writeFileAtomic(joinPath(workdir,"orientation-table.v1"),
                    std::string(reinterpret_cast<const char*>(&table),sizeof(table)),0600,false)) {
                JS_FreeValue(ctx,variants);close(lockFd);
                throwError(info,"Chromium rotation geometry is invalid or unavailable");return;
            }
            if(getBoolProperty(ctx,options,"lockOrientationOnLaunch",false)) {
                int directory=pen_orientation_directory(workdir.c_str());
                pen_orientation_preferences preferences{};
                if(directory<0){JS_FreeValue(ctx,variants);close(lockFd);throwError(info,"Cannot open orientation preferences");return;}
                if(!pen_orientation_read(directory,"orientation-preferences.v1",&preferences,sizeof(preferences)) ||
                   !pen_orientation_preferences_valid(&preferences))pen_orientation_preferences_init(&preferences,table.initial);
                preferences.automatic=0;preferences.locked_mode=table.initial;
                const bool saved=pen_orientation_write(directory,"orientation-preferences.v1",&preferences,sizeof(preferences),true);
                close(directory);
                if(!saved){JS_FreeValue(ctx,variants);close(lockFd);throwError(info,"Cannot save orientation lock");return;}
            }
        }
        JS_FreeValue(ctx,variants);
        if(updateBridge_ && updateBridge_->OwnsWorkdir(workdir) &&
            !writeFileAtomic(joinPath(workdir,"update-bridge-capability"),
                session+(updateBridge_->available()?"\nfalcon-v1\n":"\nunavailable\n"+updateBridge_->CapabilityNote()+"\n"),0600,false)) {
            close(lockFd);throwError(info,"Cannot publish update capability");return;
        }
        // spawnSupervisor archives the old receipt/logs atomically before it
        // retires the receipt or opens the next live log for truncation.
        unlink(joinPath(workdir, "host-scene").c_str());
        const std::string log = getStringProperty(ctx, options, "logPath", joinPath(workdir, "chromium.log"));
        if (log != joinPath(workdir, "chromium.log")) {
            close(lockFd); throwError(info, "Chromium log must be the private session log"); return;
        }
        std::map<std::string, std::string> env = {
            {"CHROMIUM_VAR_DIR", workdir}, {"CHROMIUM_SESSION_ID", session},
            {"CHROMIUM_OUTPUT_MODE", "cooperative"}, {"CHROMIUM_PLATFORM_BRINGUP", "1"},
            {"CHROMIUM_PAUSE_MINIAPP", "0"}, {"CHROMIUM_PEN_GPU_LIBRARY_SCOPE", "scoped"},
            {"CHROMIUM_DIAGNOSTIC_NO_SANDBOX", "1"}, {"CHROMIUM_TEST_TIMEOUT", std::to_string(timeout)},
            {"CHROMIUM_PEN_MEMORY_POLICY", "auto"}, {"CHROMIUM_GPU_MODE", gpu},
            {"CHROMIUM_PANEL_WIDTH", std::to_string(width)}, {"CHROMIUM_PANEL_HEIGHT", std::to_string(height)},
            {"CHROMIUM_PANEL_ROTATION", std::to_string(rotation)},
            {"CHROMIUM_SCANOUT_X", std::to_string(x)}, {"CHROMIUM_SCANOUT_Y", std::to_string(y)},
            {"CHROMIUM_DRM_DEVICE", output.device},
            {"CHROMIUM_DRM_CONNECTOR", output.connector},
            {"CHROMIUM_BROWSER_MODE", mode}, {"CHROMIUM_INPUT_BRINGUP", inputEnabled ? "1" : "0"},
            {"CHROMIUM_HOST_SCENE_REQUIRED", inputEnabled ? "1" : "0"},
            {"CHROMIUM_RESUME_SESSION", getBoolProperty(ctx, options, "resumeSession", false) ? "1" : "0"},
        };
        if (inputEnabled) {
            env["CHROMIUM_TOUCH_DEVICE"] = touchDevice;
            env["CHROMIUM_TOUCH_ROTATION"] = std::to_string(touchRotation);
            env["CHROMIUM_TOUCH_OFFSET_X"] = std::to_string(touchX);
            env["CHROMIUM_TOUCH_OFFSET_Y"] = std::to_string(touchY);
            env[PEN_TOOLS_RIGHT_INSET_ENV] = std::to_string(
                pen_tools_host_right_inset(nativeTouchRotation,touchRotation,nativeHeight,gestureEdge));
        }
        if (capture)
            env["CHROMIUM_CAPTURE_SOCKET"] = joinPath(workdir, "capture.sock");
        env["CHROMIUM_PEN_WEBGL_SYNC_TIMING"] = webglSyncTiming ? "1" : "0";
        env["CHROMIUM_PEN_WEBGL_SYNC_EXPERIMENT"] = webglSyncExperiment;
        if (diagnostics) {
            env["CHROMIUM_PEN_DIAGNOSTICS"] = "1";
            const auto installTrial=getStringProperty(ctx,options,"updateInstallTrial","");
            if(updateBridge_ && updateBridge_->available() && pen_update_bridge::Version(installTrial))
                env["CHROMIUM_PEN_UPDATE_INSTALL_TRIAL"]=installTrial;
            const auto trial = getStringProperty(ctx, options, "updateDownloadTrial", "");
            if (!trial.empty() && trial.size() <= 2048) {
                env["CHROMIUM_PEN_UPDATE_DOWNLOAD_TRIAL"] = trial;
                env["CHROMIUM_PEN_UPDATE_CONNECTIONS"] =
                    getIntProperty(ctx, options, "updateConnections", 12) == 8 ? "8" : "12";
            }
        }
        if (!gpuStartupOverride.empty()) env["CHROMIUM_GPU_STARTUP_OVERRIDE"] = gpuStartupOverride;
        if(readFile(joinPath(runtime,"parent-surface-policy"))=="trial-v3\n") {
            std::string socket;
            if(!diagnostics || timeout<15 || timeout>3600 ||
                !parent_surface::start(workdir,runtime,session,output.device,nativeWidth,nativeHeight,frameworkRotation,socket,error)) {
                close(lockFd);throwError(info,error.empty()?"Parent compositor trial requires bounded diagnostics":error);return;
            }
            env["CHROMIUM_PARENT_SOCKET"]=socket;
            env["CHROMIUM_PARENT_ROTATION"]=std::to_string(frameworkRotation);
        }
        // Weston maps this once during startup. Keep it inactive until both
        // the native network policy and the independent consent check pass.
        unlink((workdir+"/launch-input.v1").c_str());
        unlink((workdir+"/launch-bind.v1").c_str());
        if(launchArmed_ && validSessionId(launchCode_)) {
            launchArmed_=writeFileAtomic(workdir+"/launch-input.v1",std::string(sizeof(pen_launch_input),'\0'),0600,false) &&
                writeFileAtomic(workdir+"/launch-bind.v1",launchCode_+session,0600,false);
        }
        process::Identity identity;
        const bool spawned = process::spawnSupervisor(runtime, workdir, log,
            getStringProperty(ctx, options, "url", "about:blank"), env, identity, error);
        if (!spawned || !writePidFile(pidFile, identity)) {
            if (spawned) process::requestSupervisorStop(identity);
            parent_surface::stop(session);
            close(lockFd); throwError(info, spawned ? "Chromium identity publication failed" : error); return;
        }
        close(lockFd);
        if(performance_)performance_->Cancel();
        performance_=performance::Session::Start(workdir,JQuick::getAppid(ctx),session,
            [workdir,session](const std::string& text) {
                if(process::readSessionValue(workdir,"browser-session")==session)
                    writeFileAtomic(workdir+"/performance-state.v1",text,0600,false);
            },[identity,workdir,session] {
                return process::readSessionValue(workdir,"browser-session")==session &&
                    process::identityMatchesRunningProcess(identity);
            });
        {
            std::lock_guard<std::mutex> lock(processMutex_);
            browserPid_ = identity.pid; pidFile_ = pidFile; workdir_ = workdir; runtimePath_ = runtime;
            hostFrameworkRotation_ = frameworkRotation; hostGestureEdge_ = gestureEdge;
            hostDrmWidth_ = drmWidth; hostDrmHeight_ = drmHeight; hostOffsetX_ = x; hostOffsetY_ = y;
            hostPublication_->focusRequests.cancel();
            hostDiagnostics_ = diagnostics; hostPublication_ = std::make_shared<HostScenePublication>();
            activeSession_=session;hostPublication_->performance=performance_;
            if(!launchCode_.empty())hostPublication_->meter=pen_launch_map((workdir+"/launch-input.v1").c_str());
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
        // Home can arrive after the supervisor was reaped but before Page's
        // update poll learned the UUID. Persist the native session stop token
        // even without a live PID; preparation/submission reads it under lock.
        if(updateBridge_ && updateBridge_->OwnsWorkdir(workdir) &&
            validSessionId(expectedSession) &&
            process::readSessionValue(workdir,"browser-session")==expectedSession &&
            !process::writeSessionValue(workdir,"browser-stop.request",expectedSession)) {
            throwError(info,"Cannot persist Chromium stop decision");return;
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
            hostPublication_->focusRequests.cancel();
            // Keep PID identity until the supervisor finishes child/module
            // cleanup. A new start must not race that asynchronous teardown.
            publishState("stopping", "chromium");
            info.GetReturnValue().Set(true);
            return;
        }
        // Missing or foreign identity never authorizes process-name cleanup.
        info.GetReturnValue().Set(false);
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
            if (!fileExists(joinPath(identity.runtimePath, "pen_browser"))) { state = "error"; reason = "invalid_runtime"; }
            else if (!validSessionId(session)) { state = "error"; reason = "invalid_session"; }
            else if (process::readSessionValue(workdir, "browser-stop.request") == session) state = "stopping";
            else if (process::readSessionValue(workdir, "browser-ready") == session) state = "ready";
            else state = "starting";
        } else {
            reason = parseJsonStringField(readFile(browserExitStatusPath(workdir)), "reason");
        }
        std::string host = "null";
        std::string platformFocus="null";
        if(running && JQuick::getAppid(ctx)=="8001237796221269") {
            std::lock_guard<std::mutex> lock(processMutex_);
            if(!workdir.empty() && workdir==workdir_)
                platformFocus=std::string("{\"provider\":\"")+(hostPublication_->focus->available()?"native-root":"legacy-am")+
                    "\",\"state\":\""+jsonEscape(hostPublication_->focusState)+"\"}";
        }
        if (state == "ready" && JQuick::getAppid(ctx) == "8001237796221269") {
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
              << ",\"performance\":{\"background\":\"" << (performance_?performance_->Background():"close") << "\"}"
              << ",\"host\":" << host << ",\"platformFocus\":" << platformFocus << ",\"renderer\":"
              << process::rendererEvidenceJson(identity, session, state) << "}";
        info.GetReturnValue().Set(value.str());
    }

    void setBrowserVisible(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        if (JQuick::getAppid(ctx) != "8001237796221269") {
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
        if (app != "8001237796221269" || !validSessionId(session) || !bound ||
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
        if (!bound || app != "8001237796221269" || !validSessionId(session) ||
            process::readSessionValue(workdir, "browser-session") != session) {
            info.GetReturnValue().Set(false); return;
        }
        const bool visible = getBoolProperty(ctx, options, "visible", false);
        const int page=getIntProperty(ctx,options,"page",0), seq=getIntProperty(ctx,options,"sequence",0);
        const bool ime=getBoolProperty(ctx,options,"ime",false);
        auto publication = hostPublication_;
        timespec now{};
        if(page<=0 || seq<=0 || !publication->touch.accepts(page,seq) ||
           clock_gettime(CLOCK_MONOTONIC,&now) || process::readSessionValue(workdir,"browser-stop.request")==session){
            info.GetReturnValue().Set(false);return;
        }
        const uint64_t ns=uint64_t(now.tv_sec)*1000000000+now.tv_nsec;
        // Strict host evidence below is for media/keyboard lifecycle only.
        // This native call is executing on the JS caller's looper. Use the
        // exported Looper API rather than an optional context-helper overload.
        auto looper = JQuick::Looper::myLooper();
        if (!looper.get()) { info.GetReturnValue().Set(false); return; }
        hostinput::FocusRequest request;
        request.session=session;request.page=page;request.sequence=seq;request.visible=visible;request.ime=ime;
        request.displayVisible=getBoolProperty(ctx,options,"displayVisible",visible);
        request.generation=pen_display_generation(process::readSessionValue(workdir,"display-generation").c_str(),session.c_str());
        request.legacy=getIntProperty(ctx,options,"focus",-1);
        if(ime || (!request.visible && !request.displayVisible)) {
            publication->focusRequests.cancel();
            hostinput::FocusFacts denied;denied.observedNs=ns;denied.phase="host-revoked";
            publishHostPermission(workdir,request,denied,publication,"host");
        } else if(publication->focus->available()) {
            JSValue element=JS_GetPropertyStr(ctx,options,"element");
            const auto target=publication->focus->bind(element);JS_FreeValue(ctx,element);
            const auto main=JQuick::Looper::getMainLooper();
            if(!main.get()){info.GetReturnValue().Set(false);return;}
            auto post=[](JQuick::sp<JQuick::Looper> queue,hostinput::FocusRequestQueue::Task task){
                JQuick::sp<JQuick::Handler> handler=new JQuick::Handler(queue);
                return handler->post(new JQuick::std::FunctionalTask(std::move(task)));
            };
            std::weak_ptr<HostScenePublication> weak=publication;
            const auto backend=publication->focus;
            publication->focusRequests.request(request,target,
                [main,post](hostinput::FocusRequestQueue::Task task){return post(main,std::move(task));},
                [looper,post](hostinput::FocusRequestQueue::Task task){return post(looper,std::move(task));},
                [backend,app](const hostinput::FocusElement& element){return backend->observe(element,app);},
                [weak,workdir](const hostinput::FocusRequest& current,const hostinput::FocusFacts& facts){
                    if(auto publication=weak.lock())publishHostPermission(workdir,current,facts,publication,"native-root");
                });
        } else {
            publication->focusRequests.cancel();
            hostinput::FocusFacts legacy;legacy.focus=request.legacy;legacy.panel=hostinput::systemPanelVisible();
            legacy.observedNs=ns;legacy.phase="api-unavailable";
            publishHostPermission(workdir,request,legacy,publication,"legacy-am");
        }
        hostinput::SceneConfig config;
        config.rotation = hostFrameworkRotation_; config.edge = hostGestureEdge_;
        config.width = hostDrmWidth_; config.height = hostDrmHeight_;
        config.x = hostOffsetX_; config.y = hostOffsetY_;
        const bool diagnostics = hostDiagnostics_;
        const auto sceneEpoch = publication->touch.sceneEpoch();
        const auto publish = [workdir, session, visible, config, diagnostics, publication, sceneEpoch](const hostinput::Observation& value) {
            if (publication->touch.sceneEpoch() == sceneEpoch)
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

        int lockFd = open(joinPath(workdir, "browser-host.lock").c_str(),
            O_CREAT | O_RDWR | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK, 0600);
        struct stat st{};
        if (lockFd < 0 || fstat(lockFd, &st) || !S_ISREG(st.st_mode) || st.st_uid != geteuid()
            || st.st_nlink != 1 || (st.st_mode & 07777) != 0600 || flock(lockFd, LOCK_EX | LOCK_NB)) {
            if (lockFd >= 0) close(lockFd);
            throwError(info, "browser exit status is busy"); return;
        }
        std::string value, error;
        process::Identity running;
        if (readPidFile(joinPath(workdir, "browser.pid"), "", workdir, running)) {
            close(lockFd); info.GetReturnValue().Set(""); return;
        }
        if (lstat(browserExitStatusPath(workdir).c_str(), &st) && errno == ENOENT) {
            close(lockFd); info.GetReturnValue().Set(""); return;
        }
        const bool archived = process::preservePreviousRun(workdir, true, value, error);
        close(lockFd);
        if (!archived) { throwError(info, error); return; }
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

    void respondKeyboardRequest(JQFunctionInfo& info) { writeKeyboardReply(info, true); }
    void updateKeyboardRequest(JQFunctionInfo& info) { writeKeyboardReply(info, false); }

    void writeKeyboardReply(JQFunctionInfo& info, bool terminal)
    {
        JSContext* ctx = info.GetContext();
        JSValueConst options = info.Length() > 0 ? info[0] : JS_UNDEFINED;
        const std::string workdir = normalizeWorkdir(getStringProperty(ctx, options, "workdir", ""));
        const std::string id = getStringProperty(ctx, options, "id", "");
        const std::string session = getStringProperty(ctx, options, "session", "");
        const bool confirmed = terminal && getBoolProperty(ctx, options, "confirmed", false);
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

        const char* suffix = !terminal ? ".update" : confirmed ? ".ok" : ".cancel";
        const auto path = joinPath(joinPath(keyboardDirForWorkdir(workdir), "responses"), id + suffix);
        std::ostringstream payload;
        payload << "{\"sequence\":" << sequence;
        if (!session.empty()) payload << ",\"session\":\"" << session << "\"";
        if (!terminal || confirmed) payload << ",\"text\":\"" << jsonEscape(text) << "\"";
        payload << "}";
        if (!writeFileAtomic(path, payload.str(), 0600, terminal)) {
            throwError(info, std::string(terminal ? "keyboard response write failed: " : "keyboard update write failed: ") +
                path + ": " + std::strerror(errno));
            return;
        }
        if (terminal) publishState("keyboard_response", id + (confirmed ? ":ok" : ":cancel"));
        else publishState("keyboard_update", id);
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
        const auto systemRegistry = [](const char* path) {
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
            return registry;
        };
        const std::string registry = systemRegistry("/etc/miniapp/resources/local_packages.json");
        const std::string inputRegistry = systemRegistry("/etc/miniapp/resources/local_packages_thirdparty.json");
        const std::string value = "{\"appId\":\"" + jsonEscape(JQuick::getAppid(info.GetContext()))
            + "\",\"registry\":\"" + jsonEscape(registry)
            + "\",\"inputRegistry\":\"" + jsonEscape(inputRegistry) + "\"}";
        info.GetReturnValue().Set(value);
    }

    void getSystemDisplayConfig(JQFunctionInfo& info)
    {
        JSContext* ctx = info.GetContext();
        const std::string cfg = readFile("/etc/miniapp/resources/cfg.json");
        int width = 0;
        int height = 0;
        int direction = -1;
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
                direction = configuredRotation(ctx, screen, "direction");
                videoDirection = configuredRotation(ctx, screen, "video_direction");
                touchDirection = configuredRotation(ctx, screen, "tp_direction");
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

        if (videoDirection < 0) videoDirection = direction;
        if (touchDirection < 0) touchDirection = videoDirection;
        const auto drmOutput = display::currentDrmOutput();
        const std::string drmMode = drmOutput.mode;
        const int displayPower = browser::display::currentDisplayPower();
        int panelWidth = width;
        int panelHeight = height;
        if ((videoDirection == 90 || videoDirection == 270) && panelWidth > 0 && panelHeight > 0 && panelWidth < panelHeight)
            std::swap(panelWidth, panelHeight);
        const std::string panelSize = panelWidth > 0 && panelHeight > 0
            ? std::to_string(panelWidth) + "x" + std::to_string(panelHeight)
            : "";
        const std::string configuredTouchDevice=touchDevice;
        display::TouchCalibration calibration;
        calibration.width=panelWidth;calibration.height=panelHeight;calibration.rotation=touchDirection;
        calibration.x=touchOffsetX;calibration.y=touchOffsetY;
        const auto selectedTouch=display::resolveTouchDevice(touchDevice,calibration,drmOutput.device);
        touchDevice=selectedTouch.path;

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
        ss << "\"touchDevice\":\"" << jsonEscape(touchDevice) << "\",";
        ss << "\"configuredTouchDevice\":\"" << jsonEscape(configuredTouchDevice) << "\",";
        ss << "\"touchSource\":\"" << jsonEscape(selectedTouch.source) << "\",";
        ss << "\"touchError\":\"" << jsonEscape(selectedTouch.error) << "\"";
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

    std::mutex processMutex_;
    std::shared_ptr<performance::Session> performance_;
    std::string activeSession_;
    std::shared_ptr<UpdateBridge> updateBridge_;
    pid_t browserPid_;
    std::string pidFile_;
    std::string workdir_;
    std::string runtimePath_;
    LaunchDiagnostics launchDiag_;
    LaunchDiagnostics manualDiag_;
    std::string manualCode_,manualEpoch_;
    std::string launchCode_;
    bool termsAccepted_=false,launchArmed_=false,launchAttempted_=false;
    uint64_t launchClick_=0;
    std::string launchUiRequest_;
    std::string launchUiStatus_;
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
        // A module export belongs to its JS context. HaasUI can retain this
        // DSO after app exit, but its disabled native objects must not be reused.
        return new JSBrowserPlayer();
    });

    tpl->SetProtoMethod("prepareRuntime", &JSBrowserPlayer::prepareRuntime);
    tpl->SetProtoMethod("launchDiagnostics", &JSBrowserPlayer::launchDiagnostics);
    tpl->SetProtoMethod("startBrowser", &JSBrowserPlayer::startBrowser);
    tpl->SetProtoMethod("stopBrowser", &JSBrowserPlayer::stopBrowser);
    tpl->SetProtoMethodPromise("updateInstall", &JSBrowserPlayer::updateInstall);
    tpl->SetProtoMethodPromise("getStartupPreference", &JSBrowserPlayer::getStartupPreference);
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

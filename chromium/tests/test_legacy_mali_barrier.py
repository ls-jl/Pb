# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile the pinned, patched ANGLE policy/draw bodies; never build in the source tree."""
from pathlib import Path
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]
PIN = 'bad2d7da013177e1ef19675ea123f26e0041db3a'
GL = 'src/libANGLE/renderer/gl/'
UTILS = 'src/libANGLE/renderer/renderer_utils.'
SOURCE = Path(os.environ.get('ANGLE_SOURCE_ROOT',
    '/srv/Pb-build/research/chromium/chromium-150/third_party/angle'))


def run(*args, cwd=None):
    result = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        raise AssertionError(f'{args!r}\n{result.stdout}')
    return result.stdout


def definition(source, signature):
    """Extract whole actual definitions, not a rewritten implementation/model."""
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def between(source, start, end):
    return source[source.index(start):source.index(end, source.index(start))]


class LegacyMaliBarrierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Only absence is optional; existing invalid checkouts must fail Git validation.
        if not SOURCE.exists() and not SOURCE.is_symlink():
            raise unittest.SkipTest(
                f'ANGLE source checkout prerequisite missing: {SOURCE}; set ANGLE_SOURCE_ROOT '
                f'to an existing checkout containing pinned revision {PIN}')
        cls.temporary = tempfile.TemporaryDirectory(prefix='angle-barrier-test-', dir='/dev/shm')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.tree = Path(cls.temporary.name)
        # Read Git objects, not possibly modified canonical working files. No real index writes.
        paths = run('git', '-C', str(SOURCE), 'ls-tree', '-r', '--name-only', PIN,
                    'include/platform', 'util/autogen').splitlines()
        paths += [GL + name for name in ('ContextGL.cpp', 'ContextGL.h',
                                        'renderergl_utils.cpp', 'renderergl_utils.h', 'gl_backend.gni')]
        paths += [UTILS + 'cpp', UTILS + 'h']
        cls.original = {}
        for name in paths:
            content = run('git', '-C', str(SOURCE), 'show', f'{PIN}:{name}')
            cls.original[name] = content
            target = cls.tree / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        spec = json.loads((PROJECT / 'sources.json').read_text())['patched_dependencies']['third_party/angle']
        assert spec['revision'] == PIN
        series = PROJECT / spec['patch_series']
        cls.series = series
        run('git', 'init', '-q', cwd=cls.tree)
        run('git', 'add', '.', cwd=cls.tree)
        run('git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-qm', 'Pinned small ANGLE fixture', cwd=cls.tree)
        for entry in series.read_text().splitlines():
            if entry and not entry.startswith('#'):
                assert Path(entry).name == entry
                run('git', 'apply', '--check', str(series.parent / entry), cwd=cls.tree)
                run('git', 'apply', str(series.parent / entry), cwd=cls.tree)
        cls.cpp = (cls.tree / (GL + 'ContextGL.cpp')).read_text()
        cls.policy = (cls.tree / (GL + 'renderergl_utils.cpp')).read_text()

    def test_existing_dependency_verifier_replays_in_private_index(self):
        index = self.tree / '.git/index'
        before = index.read_bytes()
        # -B keeps this focused test from writing imported project bytecode.
        run(sys.executable, '-B', '-c',
            'import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); '
            'from source_patches import verify_repository; '
            'assert len(verify_repository(Path(sys.argv[2]), Path(sys.argv[3]))) == 2',
            str(PROJECT), str(self.tree), str(self.series))
        self.assertEqual(index.read_bytes(), before)

    def test_generated_outputs_match_normal_generator(self):
        platform = self.tree / 'include/platform'
        run(sys.executable, 'gen_features.py', '--verify-only', cwd=platform)
        outputs = run(sys.executable, 'gen_features.py', 'outputs', cwd=platform).strip().split(',')
        before = [(platform / name).read_bytes() for name in outputs]
        run(sys.executable, 'gen_features.py', cwd=platform)
        self.assertEqual(before, [(platform / name).read_bytes() for name in outputs])
        self.assertIn('WebglDrawMemoryBarrier', (self.tree / 'util/autogen/angle_features_autogen.h').read_text())

    def test_only_draw_barrier_and_policy_change_existing_semantics(self):
        # Strip only the exact diagnostic wrappers, then compare every byte of
        # the original draw implementation; native arguments/errors stay intact.
        cpp = self.cpp.replace(
            '\n    PenWebGLSyncTiming::DrawScope syncTiming(mPenWebGLSyncTiming,\n'
            '        context->isWebGL() && getFeaturesGL().penWebglSyncTiming.enabled);', '')
        self.assertEqual(self.cpp.count('PenWebGLSyncTiming::DrawScope syncTiming('), 12)
        self.assertEqual(self.cpp.count('mPenWebGLSyncTiming.draw('), 19)
        cpp = re.sub(r'mPenWebGLSyncTiming\.(?:draw|barrier)\(\[&\]\(\) \{(.*?); \}\)',
                     lambda match: match[1].strip(), cpp, flags=re.S)
        # Original macro argument indentation is insignificant to instrumentation,
        # but all remaining tokens are checked below against the pinned version.
        helper = definition(cpp, 'void ContextGL::applyWebGLDrawMemoryBarrier(')
        restored = cpp.replace(helper + '\n\n', '').replace(
            '        applyWebGLDrawMemoryBarrier(context);\n', '').replace(
            '    applyWebGLDrawMemoryBarrier(context);\n', '')
        self.assertEqual(re.sub(r'\s+', '', restored),
                         re.sub(r'\s+', '', self.original[GL + 'ContextGL.cpp']))
        # Every native call site is executed by the compiled tests below, including both branches.
        self.assertEqual(self.cpp.count('applyWebGLDrawMemoryBarrier(context);'), 19)
        header = (self.tree / (GL + 'ContextGL.h')).read_text()
        self.assertEqual(header.replace(
            '#include "libANGLE/renderer/gl/PenWebGLSyncTiming.h"\n', '').replace(
            '\n    PenWebGLSyncTiming mPenWebGLSyncTiming;\n', '').replace(
            '    void applyWebGLDrawMemoryBarrier(const gl::Context *context);\n\n', ''),
            self.original[GL + 'ContextGL.h'])
        helper = definition(self.policy, 'bool ShouldEnableWebGLDrawMemoryBarrier(')
        restored = self.policy.replace(helper + '\n\n', '').replace(
            '    ANGLE_FEATURE_CONDITION(features, webglDrawMemoryBarrier,\n'
            '                            ShouldEnableWebGLDrawMemoryBarrier(functions));\n\n', '')
        self.assertEqual(restored, self.original[GL + 'renderergl_utils.cpp'])

    def compile_and_run(self, debug):
        utils = (self.tree / (UTILS + 'cpp')).read_text()
        utils_header = (self.tree / (UTILS + 'h')).read_text()
        gl_header = (self.tree / (GL + 'renderergl_utils.h')).read_text()
        names = re.findall(r'angle::Result ContextGL::((?:draw|multiDraw)\w+)\(', self.cpp)
        self.assertEqual(len(names), 20)  # 12 draw methods and 8 MultiDraw wrappers.
        bodies = [definition(self.cpp, f'angle::Result ContextGL::{name}(') for name in names]
        declarations = '\n'.join(body[:body.index('{')].replace('ContextGL::', '') + ';'
                                 for body in bodies)
        general_names = re.findall(r'angle::Result (MultiDraw\w+General)\(', utils)
        self.assertEqual(len(general_names), 8)
        generals = [definition(utils, f'angle::Result {name}(') for name in general_names]
        general_declarations = '\n'.join(body[:body.index('{')] + ';' for body in generals)
        init = definition(self.policy, 'void InitializeFeatures(')
        assignment = re.search(r'ANGLE_FEATURE_CONDITION\(features, webglDrawMemoryBarrier,.*?;',
                               init, re.S).group()
        source = HARNESS + '\nnamespace angle {\n' + '\n'.join([
            definition(utils, 'bool FeatureNameMatch('),
            definition(utils, 'void FeatureInfo::applyOverride('),
            definition(utils, 'std::string FeatureSetBase::overrideFeatures('),
        ]) + '\n}\n'
        source += definition(self.policy, 'const char *GetString(') + '\n'
        source += definition(self.policy, 'bool ShouldEnableWebGLDrawMemoryBarrier(')
        source += '\nvoid Init(const FunctionsGL *functions, angle::FeaturesGL *features) {\n'
        source += assignment + '\n}\nnamespace rx {\n'
        source += 'class ContextGL; using ContextImpl = ContextGL;\n' + general_declarations
        source += '\nclass ContextGL { public:\n' + declarations + CONTEXT_STUB + '\n};\n'
        source += between(gl_header, '#define ANGLE_GL_TRY_ALWAYS_CHECK', '\nnamespace nativegl_gl')
        source += definition(self.cpp, 'GLsizei GetDrawAdjustedInstanceCount(') + '\n'
        source += definition(self.cpp, 'GLsizei GetInstancedDrawAdjustedInstanceCount(') + '\n'
        source += definition(self.cpp, 'const angle::FeaturesGL &ContextGL::getFeaturesGL(') + '\n'
        source += definition(self.cpp, 'void ContextGL::applyWebGLDrawMemoryBarrier(') + '\n'
        source += between(utils_header, '#define ANGLE_SET_DRAW_ID_UNIFORM_0', '\n#endif')
        source += between(utils, '// These macros are to avoid', 'angle::Result MultiDrawArraysGeneral(')
        source += between(utils_header, 'class ResetBaseVertexBaseInstance', '\nangle::FormatID ConvertToSRGB')
        source += definition(utils, 'ResetBaseVertexBaseInstance::ResetBaseVertexBaseInstance(') + '\n'
        source += definition(utils, 'ResetBaseVertexBaseInstance::~ResetBaseVertexBaseInstance(') + '\n'
        source += '\n'.join(bodies + generals) + '\n}\n' + MAIN
        cc = self.tree / ('debug.cc' if debug else 'release.cc')
        cc.write_text(source)
        binary = cc.with_suffix('')
        command = shlex.split(os.environ.get('CXX', 'c++'))
        command += ['-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                    '-I', str(self.tree / 'include'), '-I', str(self.tree / 'src'), str(cc), '-o', str(binary)]
        if debug:
            command += ['-DANGLE_ENABLE_ASSERTS', '-DANGLE_STATE_VALIDATION_ENABLED']
        run(*command)
        self.assertIn('policy and draw matrix passed', run(str(binary)))

    def test_compiled_release_policy_helper_and_all_draw_paths(self):
        self.compile_and_run(False)

    def test_compiled_debug_policy_helper_and_error_paths(self):
        self.compile_and_run(True)

    def test_actual_timing_disabled_periodic_failure_and_context_lifetime(self):
        cc = self.tree / 'timing.cc'
        cc.write_text(TIMING_HARNESS)
        binary = self.tree / 'timing'
        run(*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17', '-Wall', '-Wextra', '-Werror',
            '-I', str(self.tree / 'src'), str(cc), '-o', str(binary))
        self.assertIn('timing matrix passed', run(str(binary)))


HARNESS = r'''
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <type_traits>
#include <vector>
#include "platform/autogen/FeaturesGL_autogen.h"
#include "libANGLE/renderer/gl/PenWebGLSyncTiming.h"
using GLenum = unsigned int; using GLbitfield = unsigned int; using GLuint = unsigned int;
using GLint = int; using GLsizei = int; using GLubyte = unsigned char; using GLvoid = void;
constexpr GLenum GL_VENDOR = 1, GL_RENDERER = 2, GL_VERSION = 3;
constexpr GLbitfield GL_ALL_BARRIER_BITS = 0xffffffffu;
enum { STANDARD_GL_ES, STANDARD_GL_DESKTOP };
bool linuxOS = true, setupFailure = false, failNative = false;
int nativeCalls = 0, barriers = 0, stringQueries = 0, errorQueries = 0;
int failAt = 1;
std::vector<std::string> events;
std::vector<uintptr_t> arguments;
std::vector<std::string> nativeNames;
bool IsLinux() { return linuxOS; }
namespace angle { enum class Result { Continue, Stop }; struct NonCopyable {}; }
#define ANGLE_TRY(call) do { if ((call) == angle::Result::Stop) return angle::Result::Stop; } while (0)
template<class T> uintptr_t Encode(T value) {
    if constexpr (std::is_pointer_v<T>) return reinterpret_cast<uintptr_t>(value);
    else return static_cast<uintptr_t>(value);
}
struct DrawCall {
    std::string name; bool available = true;
    explicit operator bool() const { return available; }
    template<class... T> void operator()(T... values) const {
        assert(available); ++nativeCalls; events.push_back("draw"); nativeNames.push_back(name);
        arguments = {Encode(values)...};
    }
};
void Barrier(GLbitfield bits) {
    assert(bits == GL_ALL_BARRIER_BITS); assert(!events.empty() && events.back() == "draw");
    events.push_back("barrier"); ++barriers;
}
namespace gl {
struct Version {
    int major, minor; Version(int a, int b): major(a), minor(b) {}
    bool operator<(const Version &v) const {
        return major < v.major || (major == v.major && minor < v.minor);
    }
};
enum class PrimitiveMode { Triangles = 4 }; enum class DrawElementsType { UnsignedShort = 0x1403 };
using AttributesMask = int;
struct ProgramExecutable {
    bool multiview = false, drawID = false, baseVertex = false, baseInstance = false;
    bool usesMultiview() const { return multiview; } int getNumViews() const { return 3; }
    bool hasDrawIDUniform() const { return drawID; }
    bool hasBaseVertexUniform() const { return baseVertex; }
    bool hasBaseInstanceUniform() const { return baseInstance; }
    void setDrawIDUniform(int) {} void setBaseVertexUniform(int) {} void setBaseInstanceUniform(int) {}
};
struct Context;
struct State {
    mutable ProgramExecutable program;
    ProgramExecutable *getProgramExecutable() const { return &program; }
    ProgramExecutable *getLinkedProgramExecutable(const Context *) const { return &program; }
};
struct Context {
    bool webgl = true; State state;
    bool isWebGL() const { return webgl; } const State &getState() const { return state; }
    bool noopDraw(PrimitiveMode, int count) const { return count == 0; }
    bool noopDrawInstanced(PrimitiveMode, int count, int instances) const {
        return count == 0 || instances == 0;
    }
};
struct DrawArraysIndirectCommand { GLuint count, instances, first, baseInstance; };
struct DrawElementsIndirectCommand { GLuint count, instances, first; GLint baseVertex; GLuint baseInstance; };
void MarkTransformFeedbackBufferUsage(const Context *, int, int) {}
void MarkShaderStorageUsage(const Context *) {}
}
template<class T> GLenum ToGLenum(T value) { return static_cast<GLenum>(value); }
struct FunctionsGL {
    int standard = STANDARD_GL_ES; gl::Version version{3, 2};
    const char *vendor = "ARM", *renderer = "Mali-G52", *versionString = "OpenGL ES 3.2 v1.g13p0-01eac0";
    void (*memoryBarrier)(GLbitfield) = Barrier;
    const GLubyte *getString(GLenum name) const {
        ++stringQueries;
        return reinterpret_cast<const GLubyte *>(name == GL_VENDOR ? vendor :
                                               name == GL_RENDERER ? renderer : versionString);
    }
    DrawCall drawArrays{"arrays"}, drawArraysInstanced{"arraysInstanced"},
        drawArraysInstancedBaseInstance{"arraysBaseInstance"}, drawElements{"elements"},
        drawElementsBaseVertex{"elementsBaseVertex"}, drawElementsInstanced{"elementsInstanced"},
        drawElementsInstancedBaseVertex{"elementsInstancedBaseVertex"},
        drawElementsInstancedBaseVertexBaseInstance{"elementsBaseInstance"},
        drawRangeElements{"range"}, drawRangeElementsBaseVertex{"rangeBaseVertex"},
        drawArraysIndirect{"arraysIndirect"}, drawElementsIndirect{"elementsIndirect"};
};
struct Renderer {
    angle::FeaturesGL features;
    const angle::FeaturesGL &getFeatures() const { return features; }
    void markWorkSubmitted() { events.push_back("submit"); }
};
void ClearErrors(const gl::Context *, const char *, const char *, unsigned) {}
angle::Result CheckError(const gl::Context *, const char *, const char *, const char *, unsigned) {
    ++errorQueries;
    return failNative && nativeCalls == failAt ? angle::Result::Stop : angle::Result::Continue;
}
'''

CONTEXT_STUB = r'''
    PenWebGLSyncTiming mPenWebGLSyncTiming;
    Renderer *mRenderer; FunctionsGL *functions; gl::State &mState;
    ContextGL(Renderer *r, FunctionsGL *f, gl::Context &c): mRenderer(r), functions(f), mState(c.state) {}
    const FunctionsGL *getFunctions() const { return functions; }
    const angle::FeaturesGL &getFeaturesGL() const;
    void applyWebGLDrawMemoryBarrier(const gl::Context *context);
    void validateState() {}
    angle::Result setDrawArraysState(const gl::Context *, GLint, GLsizei, GLsizei) {
        return setupFailure ? angle::Result::Stop : angle::Result::Continue;
    }
    angle::Result setDrawElementsState(const gl::Context *, GLsizei, gl::DrawElementsType,
                                      const void *indices, GLsizei, const void **out) {
        *out = indices; return setupFailure ? angle::Result::Stop : angle::Result::Continue;
    }
    gl::AttributesMask updateAttributesForBaseInstance(GLuint) { events.push_back("update"); return 1; }
    void resetUpdatedAttributes(gl::AttributesMask) { events.push_back("restore"); }
    angle::Result handleNoopDrawEvent() { events.push_back("noop"); return angle::Result::Continue; }
    angle::Result handleNoopMultiDrawEvent() { events.push_back("noopMulti"); return angle::Result::Continue; }
'''

MAIN = r'''
void Reset() {
    nativeCalls = barriers = stringQueries = errorQueries = 0; setupFailure = failNative = false;
    failAt = 1; events.clear(); nativeNames.clear(); arguments.clear();
}
void PolicyTests() {
    FunctionsGL f;
    auto check = [&](bool expected) {
        angle::FeaturesGL features; Init(&f, &features);
        assert(features.webglDrawMemoryBarrier.enabled == expected);
    };
    check(true);
    for (const char *v : {"OpenGL ES 3.1 v1.g13p0", "OpenGL ES 3.2 v1.g13p0-build"}) {
        f.versionString = v; check(true);
    }
    for (const char *v : {"OpenGL ES 3.2 v1.g13p01", "OpenGL ES 3.2 v1.g13p1-build",
                         "OpenGL ES 3.2 v1.g17p0-build", "OpenGL ES 3.2 Mesa 24.1 g13p0",
                         "OpenGL ES 3.2 v1.g13p0x", "OpenGL ES 3.2 v1.ag13p0",
                         "OpenGL ES 3.2", "4.6 g13p0", "", "g13p0", "OpenGL ES 3.2 g13p0.1"}) {
        f.versionString = v; check(false);
    }
    f.versionString = nullptr; check(false);
    f.versionString = "OpenGL ES 3.2 v1.g13p0-build";
    for (const char *r : {"Mali-G520", "Mali-G57", "Mali-G72", "Mali-G52 MC2", "llvmpipe", "softpipe", "SwiftShader", "Adreno (TM) 610", ""}) {
        f.renderer = r; check(false);
    }
    f.renderer = nullptr; check(false); f.renderer = "Mali-G52";
    for (const char *v : {"Mesa", "Google Inc.", "Qualcomm", "ARM (Mesa)", ""}) {
        f.vendor = v; check(false);
    }
    f.vendor = nullptr; check(false); f.vendor = "ARM";
    f.standard = STANDARD_GL_DESKTOP; check(false); f.standard = STANDARD_GL_ES;
    f.version = gl::Version(3, 0); check(false); f.version = gl::Version(2, 0); check(false);
    f.version = gl::Version(3, 1); check(true);
    linuxOS = false; check(false); linuxOS = true;
    f.memoryBarrier = nullptr; check(false); f.memoryBarrier = Barrier;
    // Alternate renderers to expose any process-global cached GPU classification.
    FunctionsGL other; other.renderer = "Mali-G57";
    angle::FeaturesGL a, b;
    Init(&f, &a); Init(&other, &b); Init(&f, &a);
    assert(a.webglDrawMemoryBarrier.enabled && !b.webglDrawMemoryBarrier.enabled);
    assert(a.getFeatures().count("webglDrawMemoryBarrier") == 1);
    a.overrideFeatures({"webglDrawMemoryBarrier"}, false); Init(&f, &a);
    assert(!a.webglDrawMemoryBarrier.enabled && a.webglDrawMemoryBarrier.hasOverride);
    b.overrideFeatures({"webglDrawMemoryBarrier"}, true); Init(&other, &b);
    assert(b.webglDrawMemoryBarrier.enabled);
}
int main() {
    PolicyTests();
    gl::Context c; FunctionsGL f; Renderer renderer; rx::ContextGL impl(&renderer, &f, c);
    auto mode = gl::PrimitiveMode::Triangles; auto type = gl::DrawElementsType::UnsignedShort;
    const void *index = reinterpret_cast<const void *>(0x80);
    gl::DrawArraysIndirectCommand ai[3]{}; gl::DrawElementsIndirectCommand ei[3]{};
    for (bool timed : {false, true})
    for (bool enabled : {false, true}) for (bool webgl : {false, true})
    for (bool multiview : {false, true}) for (bool nativeBase : {false, true}) {
        renderer.features.webglDrawMemoryBarrier.enabled = enabled; c.webgl = webgl;
        renderer.features.penWebglSyncTiming.enabled = timed;
        c.state.program.multiview = multiview;
        f.drawArraysInstancedBaseInstance.available = nativeBase;
        f.drawElementsInstancedBaseVertexBaseInstance.available = nativeBase;
        auto verify = [&](auto call, const char *name, std::vector<uintptr_t> args, bool hasSetup,
                          bool restores = false) {
            Reset(); assert(call() == angle::Result::Continue);
            assert(nativeCalls == 1 && barriers == int(enabled && webgl));
            assert(nativeNames == std::vector<std::string>{name}); assert(arguments == args);
            assert(stringQueries == 0);
#ifdef ANGLE_ENABLE_ASSERTS
            assert(errorQueries == 1);
#else
            assert(errorQueries == 0);
#endif
            if (restores) {
                auto restore = std::find(events.begin(), events.end(), "restore");
                assert(restore != events.end());
                if (enabled && webgl) assert(std::find(events.begin(), restore, "barrier") != restore);
            }
            if (hasSetup) {
                Reset(); setupFailure = true; assert(call() == angle::Result::Stop);
                assert(nativeCalls == 0 && barriers == 0);
            }
#ifdef ANGLE_ENABLE_ASSERTS
            Reset(); failNative = true; assert(call() == angle::Result::Stop);
            assert(nativeCalls == 1 && barriers == 0);
            assert(std::find(events.begin(), events.end(), "restore") == events.end());
#endif
        };
        uintptr_t adjusted = multiview ? 6 : 2, views = 3;
        verify([&]{return impl.drawArrays(&c, mode, 7, 11);},
               multiview ? "arraysInstanced" : "arrays", multiview ?
               std::vector<uintptr_t>{4,7,11,views} : std::vector<uintptr_t>{4,7,11}, true);
        verify([&]{return impl.drawArraysInstanced(&c, mode, 7, 11, 2);},
               "arraysInstanced", {4,7,11,adjusted}, true);
        verify([&]{return impl.drawArraysInstancedBaseInstance(&c, mode, 7, 11, 2, 5);},
               nativeBase ? "arraysBaseInstance" : "arraysInstanced", nativeBase ?
               std::vector<uintptr_t>{4,7,11,adjusted,5} : std::vector<uintptr_t>{4,7,11,adjusted}, true, !nativeBase);
        verify([&]{return impl.drawElements(&c, mode, 11, type, index);},
               multiview ? "elementsInstanced" : "elements", multiview ?
               std::vector<uintptr_t>{4,11,0x1403,0x80,views} : std::vector<uintptr_t>{4,11,0x1403,0x80}, true);
        verify([&]{return impl.drawElementsBaseVertex(&c, mode, 11, type, index, 9);},
               multiview ? "elementsInstancedBaseVertex" : "elementsBaseVertex", multiview ?
               std::vector<uintptr_t>{4,11,0x1403,0x80,views,9} : std::vector<uintptr_t>{4,11,0x1403,0x80,9}, true);
        verify([&]{return impl.drawElementsInstanced(&c, mode, 11, type, index, 2);},
               "elementsInstanced", {4,11,0x1403,0x80,adjusted}, true);
        verify([&]{return impl.drawElementsInstancedBaseVertex(&c, mode, 11, type, index, 2, 9);},
               "elementsInstancedBaseVertex", {4,11,0x1403,0x80,adjusted,9}, true);
        verify([&]{return impl.drawElementsInstancedBaseVertexBaseInstance(&c, mode, 11, type, index, 2, 9, 5);},
               nativeBase ? "elementsBaseInstance" : "elementsInstancedBaseVertex", nativeBase ?
               std::vector<uintptr_t>{4,11,0x1403,0x80,adjusted,9,5} : std::vector<uintptr_t>{4,11,0x1403,0x80,adjusted,9}, true, !nativeBase);
        verify([&]{return impl.drawRangeElements(&c, mode, 1, 20, 11, type, index);},
               multiview ? "elementsInstanced" : "range", multiview ?
               std::vector<uintptr_t>{4,11,0x1403,0x80,views} : std::vector<uintptr_t>{4,1,20,11,0x1403,0x80}, true);
        verify([&]{return impl.drawRangeElementsBaseVertex(&c, mode, 1, 20, 11, type, index, 9);},
               multiview ? "elementsInstancedBaseVertex" : "rangeBaseVertex", multiview ?
               std::vector<uintptr_t>{4,11,0x1403,0x80,views,9} : std::vector<uintptr_t>{4,1,20,11,0x1403,0x80,9}, true);
        verify([&]{return impl.drawArraysIndirect(&c, mode, ai);}, "arraysIndirect", {4,Encode(ai)}, false);
        verify([&]{return impl.drawElementsIndirect(&c, mode, type, ei);}, "elementsIndirect", {4,0x1403,Encode(ei)}, false);
        for (int uniforms = 0; uniforms < 8; ++uniforms) {
            c.state.program.drawID = uniforms & 1; c.state.program.baseVertex = uniforms & 2;
            c.state.program.baseInstance = uniforms & 4;
            const GLint firsts[] = {1,2,3}, bases[] = {4,5,6}; const GLuint instancesBase[] = {1,2,3};
            const GLsizei counts[] = {11,0,13}, instances[] = {2,2,2};
            const void *indices[] = {index,index,index};
            auto multi = [&](auto call, int expected) {
                Reset(); assert(call() == angle::Result::Continue);
                assert(nativeCalls == expected && barriers == (enabled && webgl ? expected : 0));
                assert(stringQueries == 0);
#ifdef ANGLE_ENABLE_ASSERTS
                Reset(); failNative = true; failAt = 2; assert(call() == angle::Result::Stop);
                assert(nativeCalls == 2 && barriers == int(enabled && webgl));
#endif
            };
            multi([&]{return impl.multiDrawArrays(&c,mode,firsts,counts,3);},2);
            multi([&]{return impl.multiDrawArraysInstanced(&c,mode,firsts,counts,instances,3);},2);
            multi([&]{return impl.multiDrawElements(&c,mode,counts,type,indices,3);},2);
            multi([&]{return impl.multiDrawElementsInstanced(&c,mode,counts,type,indices,instances,3);},2);
            multi([&]{return impl.multiDrawArraysInstancedBaseInstance(&c,mode,firsts,counts,instances,instancesBase,3);},2);
            multi([&]{return impl.multiDrawElementsInstancedBaseVertexBaseInstance(&c,mode,counts,type,indices,instances,bases,instancesBase,3);},2);
            multi([&]{return impl.multiDrawArraysIndirect(&c,mode,ai,3,0);},3);
            multi([&]{return impl.multiDrawElementsIndirect(&c,mode,type,ei,3,0);},3);
            multi([&]{return impl.multiDrawArraysIndirect(&c,mode,ai,3,sizeof(ai[0]));},3);
            multi([&]{return impl.multiDrawElementsIndirect(&c,mode,type,ei,3,sizeof(ei[0]));},3);
            Reset(); assert(impl.multiDrawArrays(&c,mode,firsts,counts,0) == angle::Result::Continue);
            assert(nativeCalls == 0 && barriers == 0);
        }
    }
    // Forced enable on an unsupported entry point remains safe; non-WebGL never barriers.
    Reset(); c.webgl = true; renderer.features.webglDrawMemoryBarrier.enabled = true;
    f.memoryBarrier = nullptr; assert(impl.drawArrays(&c, mode, 0, 3) == angle::Result::Continue);
    assert(nativeCalls == 1 && barriers == 0 && stringQueries == 0);
    std::cout << "policy and draw matrix passed\n";
}
'''


TIMING_HARNESS = r'''
#include "libANGLE/renderer/gl/PenWebGLSyncTiming.h"
#include <cassert>
#include <iostream>
#include <vector>
using T = rx::PenWebGLSyncTiming;
uint64_t clockNow = 100, reads = 0;
std::vector<T::Snapshot> reports;
uint64_t Clock() { ++reads; return clockNow; }
void Report(const T::Snapshot &s) { reports.push_back(s); }
int main() {
  int draws = 0, barriers = 0;
  {
    T disabled(Clock, Report);
    { T::DrawScope scope(disabled, false);
      disabled.draw([&]{++draws;}); disabled.barrier([&]{++barriers;}); }
  }
  assert(draws == 1 && barriers == 1 && reads == 0 && reports.empty());
  {
    T timing(Clock, Report);
    { T::DrawScope scope(timing, true);
      clockNow = 120; timing.draw([&]{clockNow += 30;});
      clockNow = 170; timing.barrier([&]{clockNow += 40;}); }
    assert(reports.empty());
    timing.flush();
    assert(reports.size() == 1 && reports[0].context && reports[0].draws == 1);
    assert(reports[0].prepare.calls == 1 && reports[0].prepare.total == 20);
    assert(reports[0].native.calls == 1 && reports[0].native.total == 30);
    assert(reports[0].barrier.calls == 1 && reports[0].barrier.total == 40);
    auto id = reports[0].context;
    auto oldReads = reads;
    { T::DrawScope scope(timing, false); timing.draw([]{}); }
    assert(reads == oldReads);
    // Setup/native failure: the actual scope destructor runs on early return.
    auto fail = [&]{ T::DrawScope scope(timing, true); clockNow += 9; return; };
    fail();timing.flush();
    assert(reports.size() == 2 && reports.back().context == id);
    assert(reports.back().prepare.total == 9 && reports.back().native.calls == 0);
    // Long intervals report once, not once per call. No empty destructor report.
    { T::DrawScope scope(timing, true); clockNow += 2000000000ULL; timing.draw([]{}); }
    assert(reports.size() == 3);
  }
  assert(reports.size() == 3);
  {
    T another(Clock, Report);
    { T::DrawScope scope(another, true); another.draw([]{}); }
  }
  assert(reports.size() == 4 && reports[3].context != reports[0].context);
  {
    T rollback(Clock, Report);
    { T::DrawScope scope(rollback, true);
      rollback.draw([]{clockNow -= 20;}); }
  }
  assert(reports.size() == 5 && reports.back().clockErrors);
  assert(reports.back().native.total == 0);
  std::cout << "timing matrix passed\n";
}
'''

if __name__ == '__main__':
    unittest.main()

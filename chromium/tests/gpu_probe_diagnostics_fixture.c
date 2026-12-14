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
/*
 * Execute the actual probe's diagnostics, GLES check and main at mock boundaries.
 */
#define _GNU_SOURCE
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <assert.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <gbm.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char *mode;
static bool fd_live, device_live, display_live, context_live, surface_live;
static bool current, shaders[3], program_live;
static unsigned origin_calls, scanout_calls, draw_calls;
static unsigned char readback[4] = { 32, 128, 223, 255 };
static const char node[] = "/dev/dri/renderD129";
static char long_origin[4096];
static const char *selected_node = node;

static bool is(const char *value) { return !strcmp(mode, value); }
static int probe_open(const char *path, int flags)
{
    assert(!strcmp(path, selected_node) && flags == (O_RDWR | O_CLOEXEC));
    if (is("open_fail")) { errno = EACCES; return -1; }
    assert(!fd_live);
    fd_live = true;
    errno = EBUSY; /* Successful calls need not clear an earlier errno. */
    return 41;
}
static int probe_close(int fd)
{
    assert(fd == 41 && fd_live && !device_live);
    fd_live = false;
    return 0;
}
struct gbm_device *gbm_create_device(int fd)
{
    assert(fd == 41 && fd_live && !device_live && errno == 0);
    if (!strncmp(mode, "gbm_", 4)) {
        if (is("gbm_errno")) errno = ENODEV;
        if (is("gbm_enoent")) errno = ENOENT;
        return NULL;
    }
    device_live = true;
    return (struct gbm_device *)(uintptr_t)1;
}
void gbm_device_destroy(struct gbm_device *device)
{
    assert(device == (struct gbm_device *)(uintptr_t)1 && device_live);
    assert(!display_live && !context_live && !surface_live && !current);
    device_live = false;
}
static int probe_dladdr(const void *address, Dl_info *info)
{
    assert(address == (const void *)gbm_create_device ||
           address == (const void *)eglGetProcAddress ||
           address == (const void *)eglGetDisplay ||
           address == (const void *)eglInitialize);
    ++origin_calls;
    errno = ERANGE; /* Diagnostics must use the already captured call errno. */
    if (is("gbm_unknown")) return 0;
    if (is("gbm_null_names")) { memset(info, 0, sizeof(*info)); return 1; }
    if (is("gbm_long_origin")) {
        memset(long_origin, 'x', sizeof(long_origin) - 1);
        info->dli_fname = info->dli_sname = long_origin;
        return 1;
    }
    return dladdr(address, info);
}
static EGLDisplay platform_display(EGLenum platform, void *native, const EGLint *attrs)
{
    assert(platform == EGL_PLATFORM_GBM_KHR && native && !attrs);
    return eglGetDisplay((EGLNativeDisplayType)native);
}
__eglMustCastToProperFunctionPointerType eglGetProcAddress(const char *name)
{
    assert(!strcmp(name, "eglGetPlatformDisplayEXT"));
    return is("legacy_display") ? NULL :
        (__eglMustCastToProperFunctionPointerType)platform_display;
}
EGLDisplay eglGetDisplay(EGLNativeDisplayType native)
{
    assert(native && device_live);
    return is("display_fail") ? EGL_NO_DISPLAY : (EGLDisplay)(uintptr_t)2;
}
EGLBoolean eglInitialize(EGLDisplay display, EGLint *major, EGLint *minor)
{
    assert(display == (EGLDisplay)(uintptr_t)2);
    if (is("initialize_fail")) return EGL_FALSE;
    display_live = true;
    *major = 1; *minor = 4;
    return EGL_TRUE;
}
EGLint eglGetError(void) { return EGL_BAD_ALLOC; }
EGLBoolean eglChooseConfig(EGLDisplay display, const EGLint *attrs,
                          EGLConfig *config, EGLint count, EGLint *found)
{
    assert(display && display_live && attrs && count == 1);
    *config = (EGLConfig)(uintptr_t)3;
    *found = is("config_empty") ? 0 : 1;
    return is("config_fail") ? EGL_FALSE : EGL_TRUE;
}
EGLBoolean eglBindAPI(EGLenum api)
{ assert(api == EGL_OPENGL_ES_API); return EGL_TRUE; }
EGLContext eglCreateContext(EGLDisplay display, EGLConfig config,
                            EGLContext shared, const EGLint *attrs)
{
    assert(display_live && display && config && !shared && attrs);
    if (is("context_fail")) return EGL_NO_CONTEXT;
    context_live = true;
    return (EGLContext)(uintptr_t)4;
}
EGLSurface eglCreatePbufferSurface(EGLDisplay display, EGLConfig config,
                                  const EGLint *attrs)
{
    assert(display_live && display && config && attrs);
    if (is("surface_fail")) return EGL_NO_SURFACE;
    surface_live = true;
    return (EGLSurface)(uintptr_t)5;
}
EGLBoolean eglMakeCurrent(EGLDisplay display, EGLSurface draw,
                          EGLSurface read, EGLContext context)
{
    assert(display && display_live);
    if (!context) {
        assert(!draw && !read);
        current = false;
        return EGL_TRUE;
    }
    assert(draw && read && context_live && surface_live);
    if (is("current_fail")) return EGL_FALSE;
    current = true;
    return EGL_TRUE;
}
EGLBoolean eglDestroySurface(EGLDisplay display, EGLSurface surface)
{
    assert(display && surface && surface_live && !current);
    surface_live = false;
    return EGL_TRUE;
}
EGLBoolean eglDestroyContext(EGLDisplay display, EGLContext context)
{
    assert(display && context && context_live && !current);
    context_live = false;
    return EGL_TRUE;
}
EGLBoolean eglTerminate(EGLDisplay display)
{
    assert(display && display_live && !surface_live && !context_live && !current);
    display_live = false;
    return EGL_TRUE;
}
const char *eglQueryString(EGLDisplay display, EGLint name)
{ assert(display && name == EGL_VENDOR); return is("not_mali") ? "other" : "ARM"; }
const GLubyte *glGetString(GLenum name)
{
    assert(current && (name == GL_VENDOR || name == GL_RENDERER || name == GL_VERSION));
    return (const GLubyte *)(is("not_mali") ? "other" : "Mali");
}
GLuint glCreateShader(GLenum type)
{
    GLuint shader = type == GL_VERTEX_SHADER ? 1 : 2;
    assert(current && !shaders[shader]);
    if ((shader == 1 && is("vertex_create_fail")) ||
        (shader == 2 && is("fragment_create_fail"))) return 0;
    shaders[shader] = true;
    return shader;
}
void glShaderSource(GLuint shader, GLsizei count, const GLchar *const *text,
                    const GLint *length)
{ assert(shaders[shader] && count == 1 && text && !length); }
void glCompileShader(GLuint shader) { assert(shaders[shader]); }
void glGetShaderiv(GLuint shader, GLenum name, GLint *value)
{
    assert(shaders[shader] && name == GL_COMPILE_STATUS);
    *value = (shader == 1 && is("vertex_compile_fail")) ||
             (shader == 2 && is("fragment_compile_fail")) ? GL_FALSE : GL_TRUE;
}
void glGetShaderInfoLog(GLuint shader, GLsizei size, GLsizei *length, GLchar *log)
{ assert(shaders[shader] && size > 0 && !length); log[0] = 0; }
void glDeleteShader(GLuint shader)
{ assert(shader < 3 && shaders[shader]); shaders[shader] = false; }
GLuint glCreateProgram(void)
{
    assert(!program_live);
    if (is("program_create_fail")) return 0;
    program_live = true;
    return 3;
}
void glAttachShader(GLuint program, GLuint shader)
{ assert(program == 3 && program_live && shaders[shader]); }
void glBindAttribLocation(GLuint program, GLuint index, const GLchar *name)
{ assert(program == 3 && program_live && !index && !strcmp(name, "position")); }
void glLinkProgram(GLuint program) { assert(program == 3 && program_live); }
void glGetProgramiv(GLuint program, GLenum name, GLint *value)
{
    assert(program == 3 && program_live && name == GL_LINK_STATUS);
    *value = is("link_fail") ? GL_FALSE : GL_TRUE;
}
void glDeleteProgram(GLuint program)
{ assert(program == 3 && program_live); program_live = false; }
void glViewport(GLint x, GLint y, GLsizei width, GLsizei height)
{ assert(!x && !y && width == 8 && height == 8); }
void glUseProgram(GLuint program) { assert(program == 3 && program_live); }
void glVertexAttribPointer(GLuint index, GLint size, GLenum type,
                           GLboolean normalized, GLsizei stride, const void *data)
{ assert(!index && size == 2 && type == GL_FLOAT && !normalized && !stride && data); }
void glEnableVertexAttribArray(GLuint index) { assert(!index); }
void glDrawArrays(GLenum type, GLint first, GLsizei count)
{ assert(type == GL_TRIANGLES && !first && count == 3); ++draw_calls; }
void glReadPixels(GLint x, GLint y, GLsizei width, GLsizei height,
                   GLenum format, GLenum type, void *pixels)
{
    assert(draw_calls == 1 && x == 4 && y == 4 && width == 1 && height == 1);
    assert(format == GL_RGBA && type == GL_UNSIGNED_BYTE);
    memcpy(pixels, readback, sizeof(readback));
}
GLenum glGetError(void) { return is("read_error") ? GL_INVALID_OPERATION : GL_NO_ERROR; }
static bool test_linear_scanout(struct gbm_device *device, int fd, const char *path)
{
    assert(device && fd == 41 && !strcmp(path, selected_node) && current);
    assert(!program_live && !shaders[1] && !shaders[2]);
    ++scanout_calls;
    return !is("scanout_fail");
}

#define open probe_open
#define close probe_close
#define dladdr probe_dladdr
#define main actual_probe_main
#include "probe-diagnostics.inc"
#undef main
#undef dladdr
#undef close
#undef open

int main(int argc, char **argv)
{
    assert(argc == 2 || argc == 6);
    mode = argv[1];
    if (is("gbm_long_node")) {
        memset(long_origin, 'n', sizeof(long_origin) - 1);
        selected_node = long_origin;
    }
    if (is("symbol_lookup")) {
        static const char *names[] = {
            "gbm_create_device", "eglGetProcAddress", "eglGetDisplay", "eglInitialize"
        };
        const void *addresses[] = {
            (const void *)gbm_create_device, (const void *)eglGetProcAddress,
            (const void *)eglGetDisplay, (const void *)eglInitialize
        };
        for (unsigned i = 0; i < 4; ++i) {
            void *address = dlsym(RTLD_DEFAULT, names[i]);
            assert(address == addresses[i]);
            Dl_info info = { 0 };
            assert(dladdr(address, &info) && info.dli_fname && info.dli_sname);
            assert(!strcmp(info.dli_sname, names[i]));
        }
        puts("fixture: dlsym=linked-address dladdr=entry-point");
    }
    if (argc == 6) {
        for (unsigned i = 0; i < 4; ++i) {
            int value = atoi(argv[i + 2]);
            assert(value >= 0 && value <= 255);
            readback[i] = (unsigned char)value;
        }
    }
    char *args[] = { (char *)"probe", (char *)selected_node, NULL };
    int result = actual_probe_main(2, args);
    assert(!fd_live && !device_live && !display_live && !context_live &&
           !surface_live && !current && !program_live && !shaders[1] && !shaders[2]);
    assert(origin_calls == (!strncmp(mode, "gbm_", 4) ? 4U : 0U));
    assert(scanout_calls == (result == 0 || result == 17 ? 1U : 0U));
    printf("fixture: cleanup=ok result=%d\n", result);
    return result;
}

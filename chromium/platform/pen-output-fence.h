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
#ifndef PEN_OUTPUT_FENCE_H
#define PEN_OUTPUT_FENCE_H
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/sync_file.h>
#include <stdbool.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

struct pen_output_fence_api {
    EGLDisplay (*display)(void);
    EGLContext (*context)(void);
    const char *(*query)(EGLDisplay, EGLint);
    EGLint (*error)(void);
    GLenum (*gl_error)(void);
    void (*flush)(void);
    __eglMustCastToProperFunctionPointerType (*address)(const char *);
};

static inline bool pen_output_fence_api_load(struct pen_output_fence_api *api)
{
    /* No new GL dependency or driver loading in the CPU backend. The scoped
     * GPU owner already selected and preloaded this exact vendor object. */
    void *library = dlopen("libmali.so.1", RTLD_NOW | RTLD_NOLOAD | RTLD_LOCAL);
    if (!library) return false;
    api->display = (void *)dlsym(library, "eglGetCurrentDisplay");
    api->context = (void *)dlsym(library, "eglGetCurrentContext");
    api->query = (void *)dlsym(library, "eglQueryString");
    api->error = (void *)dlsym(library, "eglGetError");
    api->gl_error = (void *)dlsym(library, "glGetError");
    api->flush = (void *)dlsym(library, "glFlush");
    api->address = (void *)dlsym(library, "eglGetProcAddress");
    dlclose(library);
    return api->display && api->context && api->query && api->error &&
        api->gl_error && api->flush && api->address;
}

static inline bool pen_output_extension(const char *extensions, const char *name)
{
    if (!extensions) return false;
    size_t length = strlen(name);
    for (const char *p = extensions; (p = strstr(p, name)); p += length)
        if ((p == extensions || p[-1] == ' ') && (!p[length] || p[length] == ' ')) return true;
    return false;
}

/* Some measured legacy drivers export real native sync files without listing
 * the extension. Do not alter EGL's advertised capabilities or enable client
 * explicit-sync. This fence covers only this current output context's work. */
static inline bool pen_output_fence_candidate(const struct pen_output_fence_api *api)
{
    EGLDisplay display = api->display();
    if (display == EGL_NO_DISPLAY) return false;
    const char *extensions = api->query(display, EGL_EXTENSIONS);
    return pen_output_extension(extensions, "EGL_KHR_fence_sync") &&
        !pen_output_extension(extensions, "EGL_ANDROID_native_fence_sync");
}

static inline int pen_output_fence(const struct pen_output_fence_api *api,
                                   EGLDisplay display, EGLContext context)
{
    if (display == EGL_NO_DISPLAY || context == EGL_NO_CONTEXT ||
        api->display() != display || api->context() != context) {
        errno = ENOTSUP;
        return -1;
    }
    const char *extensions = api->query(display, EGL_EXTENSIONS);
    if (!pen_output_extension(extensions, "EGL_KHR_fence_sync") ||
        pen_output_extension(extensions, "EGL_ANDROID_native_fence_sync") ||
        api->error() != EGL_SUCCESS || api->gl_error() != GL_NO_ERROR) {
        errno = ENOTSUP;
        return -1;
    }
    PFNEGLCREATESYNCKHRPROC create = (void *)api->address("eglCreateSyncKHR");
    PFNEGLDESTROYSYNCKHRPROC destroy = (void *)api->address("eglDestroySyncKHR");
    PFNEGLDUPNATIVEFENCEFDANDROIDPROC duplicate = (void *)api->address("eglDupNativeFenceFDANDROID");
    if (!create || !destroy || !duplicate) { errno = ENOSYS; return -1; }
    const EGLint attributes[] = {
        EGL_SYNC_NATIVE_FENCE_FD_ANDROID, EGL_NO_NATIVE_FENCE_FD_ANDROID, EGL_NONE
    };
    EGLSyncKHR sync = create(display, EGL_SYNC_NATIVE_FENCE_ANDROID, attributes);
    if (sync == EGL_NO_SYNC_KHR) { errno = ENOTSUP; return -1; }
    api->flush();
    int fd = duplicate(display, sync);
    if (!destroy(display, sync)) {
        if (fd >= 0) close(fd);
        errno = EIO;
        return -1;
    }
    if (fd < 0) { errno = ENOTSUP; return -1; }
    int error = 0;
    int flags = fcntl(fd, F_GETFD);
    if (flags < 0 || fcntl(fd, F_SETFD, flags | FD_CLOEXEC)) error = errno;
    if (!error) {
        struct sync_file_info info = { 0 };
        int result;
        do { result = ioctl(fd, SYNC_IOC_FILE_INFO, &info); } while (result && errno == EINTR);
        if (result) error = errno;
        else if (info.status < 0) error = info.status >= -4095 ? -info.status : EIO;
        else if (info.status > 1) error = EPROTO;
    }
    if (error) {
        close(fd);
        errno = error;
        return -1;
    }
    return fd;
}
#endif

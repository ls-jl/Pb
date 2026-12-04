/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_OUTPUT_FENCE_H
#define PEN_OUTPUT_FENCE_H
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/sync_file.h>
#include <stdbool.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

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
static inline int pen_output_fence(EGLDisplay display, EGLContext context)
{
    if (display == EGL_NO_DISPLAY || context == EGL_NO_CONTEXT ||
        eglGetCurrentDisplay() != display || eglGetCurrentContext() != context) {
        errno = ENOTSUP;
        return -1;
    }
    const char *extensions = eglQueryString(display, EGL_EXTENSIONS);
    if (!pen_output_extension(extensions, "EGL_KHR_fence_sync") ||
        pen_output_extension(extensions, "EGL_ANDROID_native_fence_sync") ||
        eglGetError() != EGL_SUCCESS || glGetError() != GL_NO_ERROR) {
        errno = ENOTSUP;
        return -1;
    }
    PFNEGLCREATESYNCKHRPROC create = (void *)eglGetProcAddress("eglCreateSyncKHR");
    PFNEGLDESTROYSYNCKHRPROC destroy = (void *)eglGetProcAddress("eglDestroySyncKHR");
    PFNEGLDUPNATIVEFENCEFDANDROIDPROC duplicate = (void *)eglGetProcAddress("eglDupNativeFenceFDANDROID");
    if (!create || !destroy || !duplicate) { errno = ENOSYS; return -1; }
    const EGLint attributes[] = {
        EGL_SYNC_NATIVE_FENCE_FD_ANDROID, EGL_NO_NATIVE_FENCE_FD_ANDROID, EGL_NONE
    };
    EGLSyncKHR sync = create(display, EGL_SYNC_NATIVE_FENCE_ANDROID, attributes);
    if (sync == EGL_NO_SYNC_KHR) { errno = ENOTSUP; return -1; }
    glFlush();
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

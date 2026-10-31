/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_HOST_SCENE_READER_H
#define PEN_HOST_SCENE_READER_H
#include "../shared/pen-host-scene.h"
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

/* Byte transport only. Validate with a clock sampled after this read so a
 * legitimate concurrent publisher is not mistaken for a future timestamp. */
static inline bool pen_host_scene_read(const char *path, struct pen_host_scene *scene)
{
    if (!path) return false;
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    struct stat st;
    bool valid = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid() &&
        (st.st_mode & 0777) == 0600 && st.st_size == sizeof(*scene);
    size_t used = 0;
    while (valid && used < sizeof(*scene)) {
        ssize_t count = read(fd, (char *)scene + used, sizeof(*scene) - used);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { valid = false; break; }
        used += (size_t)count;
    }
    if (fd >= 0) close(fd);
    return valid;
}
static inline bool pen_host_scene_load(const char *path, const char *session, uint64_t now,
                                      int width, int height, struct pen_host_scene *scene)
{
    return pen_host_scene_read(path,scene) && pen_host_scene_valid(scene,session,now,width,height);
}
#endif

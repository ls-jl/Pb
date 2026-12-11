/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_CALIBRATION_HELPER_H
#define PEN_CALIBRATION_HELPER_H

#include <errno.h>
#include <spawn.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;

/* Return wait status like system(), but never interpret paths as shell text. */
static inline int
pen_calibration_helper_exec(const char *helper, const char *device,
                            const float matrix[6])
{
    char values[6][64];
    char *arguments[9];
    pid_t child;
    int status;
    if (!helper || !*helper || !device || !matrix) {
        errno = EINVAL;
        return -1;
    }
    arguments[0] = (char *)helper;
    arguments[1] = (char *)device;
    for (unsigned i = 0; i < 6; ++i) {
        int length = snprintf(values[i], sizeof(values[i]), "%f", matrix[i]);
        if (length < 0 || (size_t)length >= sizeof(values[i])) {
            errno = EOVERFLOW;
            return -1;
        }
        arguments[i + 2] = values[i];
    }
    arguments[8] = NULL;
    int error = posix_spawnp(&child, helper, NULL, NULL, arguments, environ);
    if (error) {
        errno = error;
        return -1;
    }
    while (waitpid(child, &status, 0) < 0) {
        if (errno != EINTR)
            return -1;
    }
    return status;
}

#endif

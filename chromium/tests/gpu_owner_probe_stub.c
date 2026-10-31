/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
/* Host process boundary, deliberately contains no GPU or module operations. */
#define _POSIX_C_SOURCE 200809L
#include <time.h>
int main(void) {struct timespec delay={.tv_nsec=80000000};nanosleep(&delay,0);return 0;}

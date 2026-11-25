/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
/* Host process boundary, deliberately contains no GPU or module operations. */
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <string.h>
int main(int argc,char **argv) {
    if(argc!=2)return 2;
    if(!strcmp(argv[1],"/dev/dri/card3"))return 11;
    if(strcmp(argv[1],"/dev/dri/card2"))return 2;
    struct timespec delay={.tv_nsec=80000000};nanosleep(&delay,0);return 0;
}

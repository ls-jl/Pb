// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <unistd.h>

#ifndef PR_SET_VMA
#define PR_SET_VMA 0x53564d41
#endif
#ifndef PR_SET_VMA_ANON_NAME
#define PR_SET_VMA_ANON_NAME 0
#endif

/* Only inspect this process's own single-page mapping, including continuation bytes. */
static int observe(void *address, const char *phase)
{
    FILE *stream = fopen("/proc/self/maps", "r");
    if (!stream)
        return -1;
    char *line = NULL;
    size_t capacity = 0;
    ssize_t length;
    int found = 0;
    while ((length = getline(&line, &capacity, stream)) >= 0) {
        unsigned long start, end;
        if (sscanf(line, "%lx-%lx", &start, &end) == 2) {
            if (found)
                break;
            found = start == (unsigned long)address;
        }
        if (!found)
            continue;
        printf("%s hex=", phase);
        for (ssize_t i = 0; i < length; ++i)
            printf("%02x", (unsigned char)line[i]);
        putchar('\n');
    }
    free(line);
    fclose(stream);
    return found ? 0 : -1;
}

int main(void)
{
    long page = sysconf(_SC_PAGESIZE);
    if (page <= 0)
        return 1;
    void *memory = mmap(NULL, page, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (memory == MAP_FAILED)
        return 1;
    char name[64] = "pen-mapping-before";
    int result = prctl(PR_SET_VMA, PR_SET_VMA_ANON_NAME, memory, page, name);
    printf("prctl=%d errno=%d\n", result, result ? errno : 0);
    if (!result) {
        result = observe(memory, "before");
        strcpy(name, "pen-mapping-after");
        result |= observe(memory, "after");
        memcpy(name, "pen-\nK\xe4\x7f\0", 9);
        result |= observe(memory, "newline");
    }
    if (munmap(memory, page))
        result = -1;
    return result ? 1 : 0;
}

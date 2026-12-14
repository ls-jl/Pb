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
 * Explicit bounded diagnostic. No mlock, global VM changes or foreign buffers.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/dma-heap.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/utsname.h>
#include <time.h>
#include <unistd.h>

#define MIB (1024UL * 1024)
static volatile sig_atomic_t stopping;
static void stop(int value) { (void)value; stopping = 1; }
static uint64_t now_ns(void)
{
	struct timespec now;
	if (clock_gettime(CLOCK_MONOTONIC, &now)) exit(2);
	return (uint64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}
static unsigned long available(void)
{
	FILE *file = fopen("/proc/meminfo", "r");
	char line[256]; unsigned long value = 0;
	if (!file) return 0;
	while (fgets(line, sizeof(line), file))
		if (sscanf(line, "MemAvailable: %lu kB", &value) == 1) break;
	fclose(file); return value * 1024;
}
int main(int argc, char **argv)
{
	struct utsname info;
	if (argc != 2 || strcmp(argv[1], "--bounded-pressure") || uname(&info) ||
	    strcmp(info.machine, "aarch64") || sysconf(_SC_PAGESIZE) != 4096) return 2;
	struct sigaction action = {.sa_handler = stop}; sigemptyset(&action.sa_mask);
	sigaction(SIGTERM, &action, NULL); sigaction(SIGINT, &action, NULL);
	const uint64_t deadline = now_ns() + UINT64_C(20000000000);
	unsigned long before = available(), minimum = before, touched = 0;
	if (before < 160 * MIB) { fprintf(stderr, "Insufficient pressure-test headroom\n"); return 75; }
	int heap = open("/dev/dma_heap/system", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
	if (heap < 0) return 2;
	unsigned char *pressure = mmap(NULL, 64 * MIB, PROT_READ | PROT_WRITE,
					MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (pressure == MAP_FAILED) { close(heap); return 2; }
	/* Stop touching before crossing the safety floor, not at OOM. This is
	 * swappable test-owned memory, not a promise of pinned resident pressure. */
	while (touched < 64 * MIB && !stopping && now_ns() < deadline) {
		unsigned long free = available();
		if (free < minimum) minimum = free;
		if (free < 160 * MIB) break;
		for (unsigned long i = 0; i < MIB; i += 4096) pressure[touched + i] = 0x53;
		touched += MIB;
	}
	unsigned successes = 0, failed = 0; uint64_t longest = 0;
	for (unsigned i = 0; i < 32 && !stopping && now_ns() < deadline; ++i) {
		unsigned long free = available();
		if (free < minimum) minimum = free;
		if (free < 128 * MIB) break;
		struct dma_heap_allocation_data request = {.len = 16 * MIB, .fd_flags = O_RDWR | O_CLOEXEC};
		uint64_t began = now_ns();
		int result = ioctl(heap, DMA_HEAP_IOCTL_ALLOC, &request), error = errno;
		uint64_t elapsed = now_ns() - began;
		if (elapsed > longest) longest = elapsed;
		if (!result) { ++successes; close((int)request.fd); }
		else if (error == ENOMEM || error == EINTR) ++failed;
		else { stopping = 1; fprintf(stderr, "Unexpected allocation errno=%d\n", error); }
		struct timespec pause = {.tv_nsec = 10000000}; nanosleep(&pause, NULL);
	}
	munmap(pressure, 64 * MIB); close(heap);
	printf("{\"touched_bytes\":%lu,\"minimum_available_bytes\":%lu,\"successes\":%u,\"failed\":%u,\"maximum_ioctl_us\":%llu,\"stopped\":%s}\n",
		touched, minimum, successes, failed, (unsigned long long)(longest / 1000), stopping ? "true" : "false");
	return stopping ? 1 : 0;
}

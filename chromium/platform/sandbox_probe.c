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
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

typedef struct {
    int supported;
    int error;
    char stage[48];
} Result;

static void fail(Result *result, const char *stage)
{
    result->error = errno ? errno : EIO;
    snprintf(result->stage, sizeof(result->stage), "%s", stage);
}

static int write_mapping(const char *path, const char *mapping, int optional)
{
    int fd = open(path, O_WRONLY | O_CLOEXEC);
    if (fd < 0) return optional && errno == ENOENT ? 0 : -1;
    size_t length = strlen(mapping);
    ssize_t written = write(fd, mapping, length);
    int error = errno;
    close(fd);
    errno = error;
    return written == (ssize_t)length ? 0 : -1;
}

static int drop_identity(Result *result)
{
    if (setgroups(0, NULL) || setresgid(65534, 65534, 65534) ||
        setresuid(65534, 65534, 65534)) {
        fail(result, "drop_identity");
        return -1;
    }
    if (prctl(PR_SET_DUMPABLE, 1)) {
        fail(result, "proc_mapping_access");
        return -1;
    }
    return 0;
}

static int namespace_init(void *unused)
{
    (void)unused;
    prctl(PR_SET_PDEATHSIG, SIGKILL);
    return getpid() == 1 ? 0 : 1;
}

static int pid_network_namespace(Result *result)
{
    const size_t stack_size = 1024 * 1024;
    void *stack = mmap(NULL, stack_size, PROT_READ | PROT_WRITE,
                       MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK, -1, 0);
    if (stack == MAP_FAILED) {
        fail(result, "namespace_stack");
        return -1;
    }
    pid_t child = clone(namespace_init, (char *)stack + stack_size,
                        CLONE_NEWPID | CLONE_NEWNET | SIGCHLD, NULL);
    if (child < 0) {
        fail(result, "pid_network_clone");
        munmap(stack, stack_size);
        return -1;
    }
    int status = 0;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) ||
        WEXITSTATUS(status) != 0) {
        errno = EIO;
        fail(result, "pid_namespace_verification");
        munmap(stack, stack_size);
        return -1;
    }
    munmap(stack, stack_size);
    return 0;
}

static void user_namespace(Result *result)
{
    if (drop_identity(result)) return;
    if (syscall(SYS_unshare, CLONE_NEWUSER)) {
        fail(result, "user_unshare");
        return;
    }
    if (write_mapping("/proc/self/setgroups", "deny\n", 1) ||
        write_mapping("/proc/self/uid_map", "0 65534 1\n", 0) ||
        write_mapping("/proc/self/gid_map", "0 65534 1\n", 0)) {
        fail(result, "user_namespace_mapping");
        return;
    }
    if (pid_network_namespace(result)) return;
    result->supported = 1;
}

static void seccomp_filter(Result *result)
{
#if defined(__aarch64__)
    const unsigned architecture = AUDIT_ARCH_AARCH64;
#elif defined(__x86_64__)
    const unsigned architecture = AUDIT_ARCH_X86_64;
#else
    errno = ENOTSUP;
    fail(result, "seccomp_architecture");
    return;
#endif
    struct sock_filter instructions[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, architecture, 1, 0),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_getppid, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | EACCES),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    struct sock_fprog program = {
        .len = sizeof(instructions) / sizeof(instructions[0]),
        .filter = instructions,
    };
    if (syscall(SYS_prctl, PR_SET_NO_NEW_PRIVS, 1UL, 0UL, 0UL, 0UL)) {
        fail(result, "no_new_privs");
        return;
    }
    if (syscall(SYS_prctl, PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program, 0UL, 0UL)) {
        fail(result, "seccomp_install");
        return;
    }
    errno = 0;
    if (syscall(SYS_getppid) != -1 || errno != EACCES || getpid() <= 0) {
        errno = EIO;
        fail(result, "seccomp_enforcement");
        return;
    }
    result->supported = 1;
}

static Result run_probe(int kind)
{
    Result result = {0};
    int channel[2];
    if (pipe2(channel, O_CLOEXEC)) {
        fail(&result, "pipe");
        return result;
    }
    pid_t child = fork();
    if (!child) {
        close(channel[0]);
        setpgid(0, 0);
        prctl(PR_SET_PDEATHSIG, SIGKILL);
        if (kind == 0) user_namespace(&result);
        else if (kind == 1) result.supported = pid_network_namespace(&result) == 0;
        else if (drop_identity(&result) == 0) seccomp_filter(&result);
        ssize_t written = write(channel[1], &result, sizeof(result));
        _exit(written == (ssize_t)sizeof(result) ? 0 : 1);
    }
    close(channel[1]);
    if (child < 0) {
        fail(&result, "fork");
    } else {
        struct pollfd item = {.fd = channel[0], .events = POLLIN};
        int ready;
        do { ready = poll(&item, 1, 5000); } while (ready < 0 && errno == EINTR);
        if (ready <= 0 || !(item.revents & POLLIN) ||
            read(channel[0], &result, sizeof(result)) != sizeof(result)) {
            errno = ready == 0 ? ETIMEDOUT : EIO;
            fail(&result, "probe_timeout_or_exit");
            kill(child, SIGKILL);
            kill(-child, SIGKILL);
        }
        int status;
        while (waitpid(child, &status, 0) < 0 && errno == EINTR) {}
    }
    close(channel[0]);
    return result;
}

static void print_result(const char *name, const Result *result)
{
    printf("\"%s\":{\"supported\":%s,\"errno\":%d,\"stage\":\"%s\"}",
           name, result->supported ? "true" : "false", result->error, result->stage);
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--seccomp-self-test")) {
        Result result = {0};
        if (geteuid() == 0) {
            if (drop_identity(&result) == 0) seccomp_filter(&result);
        } else seccomp_filter(&result);
        printf("{"); print_result("seccomp", &result); printf("}\n");
        return result.supported ? 0 : 3;
    }
    if (argc != 1 || geteuid() != 0) {
        fprintf(stderr, "Run kernel preflight as root, or use --seccomp-self-test\n");
        return 2;
    }
    Result user = run_probe(0), suid = run_probe(1), seccomp = run_probe(2);
    errno = 0;
    long query = syscall(SYS_prctl, PR_GET_SECCOMP, 0UL, 0UL, 0UL, 0UL);
    int query_error = query < 0 ? errno : 0;
    int feasible = seccomp.supported && (user.supported || suid.supported);
    printf("{");
    print_result("nonroot_user_pid_network", &user); printf(",");
    print_result("privileged_pid_network_primitives", &suid); printf(",");
    print_result("nonroot_seccomp", &seccomp);
    printf(",\"seccomp_query\":{\"value\":%ld,\"errno\":%d},"
           "\"kernel_feasible\":%s,\"production_sandbox_verified\":false}\n",
           query, query_error, feasible ? "true" : "false");
    return feasible ? 0 : 3;
}

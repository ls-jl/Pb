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
#define _POSIX_C_SOURCE 200809L
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

enum { MAX_OWNERS = 4, MAX_TASKS = 12, MAX_ROWS = 600 };
struct counts { char state; uint64_t birth, ticks, minor, major; };
struct owner { const char *role; int pid; uint64_t birth; char exe[PATH_MAX]; };
struct task { int owner, tid; uint64_t birth; const char *kind; };
struct task_row {
  bool present, sched_present, wchan_present;
  struct counts counts;
  uint64_t runtime_ns, wait_ns, slices;
  char wchan[96];
};
struct row {
  uint64_t begin_ns, end_ns;
  struct counts owners[MAX_OWNERS];
  struct task_row tasks[MAX_TASKS];
  bool memory_present, vm_present, psi_present;
  uint64_t available_kb, swap_free_kb, pswpin, pswpout, pgmajfault;
  uint64_t psi_some_us, psi_full_us;
};
static struct owner owners[MAX_OWNERS];
static struct task tasks[MAX_TASKS];
static struct row rows[MAX_ROWS];
static int owner_count, task_count;
static volatile sig_atomic_t cancelled;

static void stop(int sig) { (void)sig; cancelled = 1; }
static uint64_t now_ns(void) {
  struct timespec t;
  if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
  return (uint64_t)t.tv_sec * 1000000000 + (uint64_t)t.tv_nsec;
}
static bool number(const char *s, uint64_t *value) {
  if (!s || !*s) return false;
  for (const char *p = s; *p; ++p) if (!isdigit((unsigned char)*p)) return false;
  errno = 0;
  char *end;
  unsigned long long n = strtoull(s, &end, 10);
  if (errno || *end) return false;
  *value = n;
  return true;
}
static bool read_text(const char *path, char *out, size_t capacity) {
  FILE *f = fopen(path, "re");
  if (!f) return false;
  size_t n = fread(out, 1, capacity - 1, f);
  bool ok = !ferror(f) && feof(f) && !memchr(out, 0, n);
  out[n] = 0;
  if (fclose(f)) ok = false;
  return ok;
}
static bool parse_stat(char *text, int pid, struct counts *out) {
  char prefix[32];
  int n = snprintf(prefix, sizeof(prefix), "%d (", pid);
  char *end = strrchr(text, ')');
  if (n <= 0 || strncmp(text, prefix, (size_t)n) || !end || end[1] != ' ') return false;
  char *save = NULL, *token = strtok_r(end + 2, " \n", &save);
  if (!token || strlen(token) != 1 || !strchr("RSDITtZXxWP", token[0])) return false;
  struct counts c = {.state = token[0]};
  uint64_t user = 0, system = 0;
  for (int field = 4; field <= 22; ++field) {
    token = strtok_r(NULL, " \n", &save);
    if (!token) return false;
    if (field == 10 || field == 12 || field == 14 || field == 15 || field == 22) {
      uint64_t v;
      if (!number(token, &v)) return false;
      if (field == 10) c.minor = v;
      if (field == 12) c.major = v;
      if (field == 14) user = v;
      if (field == 15) system = v;
      if (field == 22) c.birth = v;
    }
  }
  if (!c.birth || UINT64_MAX - user < system) return false;
  c.ticks = user + system;
  *out = c;
  return true;
}
static bool stat_at(const char *path, int pid, struct counts *out) {
  char text[4096];
  return read_text(path, text, sizeof(text)) && parse_stat(text, pid, out);
}
static bool live(const struct counts *c) { return !strchr("TtZXx", c->state); }
static bool owner_stat(int index, struct counts *out) {
  const struct owner *o = &owners[index];
  char path[96], exe[PATH_MAX];
  snprintf(path, sizeof(path), "/proc/%d/exe", o->pid);
  ssize_t n = readlink(path, exe, sizeof(exe) - 1);
  if (n <= 0 || (size_t)n >= sizeof(exe) - 1) return false;
  exe[n] = 0;
  if (strcmp(exe, o->exe)) return false;
  snprintf(path, sizeof(path), "/proc/%d/stat", o->pid);
  return stat_at(path, o->pid, out) && out->birth == o->birth && live(out);
}
static bool session_matches(const char *path, const char *expected) {
  char text[128];
  if (!read_text(path, text, sizeof(text))) return false;
  size_t n = strlen(text);
  if (n && text[n - 1] == '\n') text[--n] = 0;
  return !strcmp(text, expected);
}
static bool add_task(int index, int tid, uint64_t birth, const char *kind) {
  if (task_count == MAX_TASKS) return false;
  tasks[task_count++] = (struct task){.owner=index, .tid=tid, .birth=birth, .kind=kind};
  return true;
}
static bool discover_tasks(int index) {
  struct owner *o = &owners[index];
  if (!add_task(index, o->pid, o->birth, "main")) return false;
  char path[128], text[128];
  snprintf(path, sizeof(path), "/proc/%d/task", o->pid);
  DIR *directory = opendir(path);
  if (!directory) return false;
  bool ok = true;
  unsigned visited = 0;
  struct dirent *entry;
  for (;;) {
    errno = 0;
    entry = readdir(directory);
    if (!entry) { if (errno) ok = false; break; }
    uint64_t tid;
    if (!number(entry->d_name, &tid)) continue;
    if (++visited > 512 || tid > INT_MAX || !tid) { ok = false; break; }
    if ((int)tid == o->pid) continue;
    snprintf(path, sizeof(path), "/proc/%d/task/%d/comm", o->pid, (int)tid);
    if (!read_text(path, text, sizeof(text))) continue;
    const char *kind = !strcmp(text, "Compositor\n") ? "Compositor" :
        !strcmp(text, "VizCompositorTh\n") ? "VizCompositorTh" : NULL;
    if (!kind) continue;
    struct counts c;
    snprintf(path, sizeof(path), "/proc/%d/task/%d/stat", o->pid, (int)tid);
    if (!stat_at(path, (int)tid, &c) || !live(&c) || !add_task(index, (int)tid, c.birth, kind)) {
      ok = false; break;
    }
  }
  /* A transient disappearing unselected thread is harmless; selected identities
     are fixed. Sampling never searches for or substitutes a replacement TID. */
  if (closedir(directory)) ok = false;
  return ok;
}
static bool labelled(const char *text, const char *name, uint64_t *value) {
  size_t length = strlen(name);
  for (const char *line = text; line && *line; ) {
    if (!strncmp(line, name, length) && (line[length] == ' ' || line[length] == '\t')) {
      const char *start = line + length;
      while (*start == ' ' || *start == '\t') ++start;
      const char *end = start;
      while (isdigit((unsigned char)*end)) ++end;
      if (end == start || (size_t)(end - start) >= 32 ||
          (*end && *end != ' ' && *end != '\n' && *end != '\t')) return false;
      char digits[32]; memcpy(digits, start, (size_t)(end - start)); digits[end - start] = 0;
      return number(digits, value);
    }
    line = strchr(line, '\n');
    if (line) ++line;
  }
  return false;
}
static bool psi_totals(const char *text, uint64_t *some, uint64_t *full) {
  const char *lines[2] = {text, strchr(text, '\n')};
  if (!lines[1]) return false;
  ++lines[1];
  for (int i = 0; i < 2; ++i) {
    if (strncmp(lines[i], i ? "full " : "some ", 5)) return false;
    const char *end = strchr(lines[i], '\n'), *total = strstr(lines[i], " total=");
    if (!end || !total || total >= end || end - (total + 7) >= 32) return false;
    char digits[32]; size_t n = (size_t)(end - total - 7);
    memcpy(digits, total + 7, n); digits[n] = 0;
    if (!number(digits, i ? full : some)) return false;
  }
  return true;
}
static void system_row(struct row *r) {
  char text[32768];
  r->memory_present = read_text("/proc/meminfo", text, sizeof(text)) &&
      labelled(text, "MemAvailable:", &r->available_kb) && labelled(text, "SwapFree:", &r->swap_free_kb);
  r->vm_present = read_text("/proc/vmstat", text, sizeof(text)) &&
      labelled(text, "pswpin", &r->pswpin) && labelled(text, "pswpout", &r->pswpout) &&
      labelled(text, "pgmajfault", &r->pgmajfault);
  r->psi_present = read_text("/proc/pressure/memory", text, sizeof(text)) &&
      psi_totals(text, &r->psi_some_us, &r->psi_full_us);
}
static bool task_row(int index, struct task_row *r) {
  const struct task *t = &tasks[index];
  const struct owner *o = &owners[t->owner];
  char path[128], text[512];
  /* /proc/PID/stat aggregates the thread group, even for PID == TID. */
  snprintf(path, sizeof(path), "/proc/%d/task/%d/stat", o->pid, t->tid);
  r->present = stat_at(path, t->tid, &r->counts) && r->counts.birth == t->birth;
  if (!r->present) return t->tid != o->pid;
  if (!live(&r->counts)) return false;
  snprintf(path, sizeof(path), "/proc/%d/task/%d/schedstat", o->pid, t->tid);
  if (read_text(path, text, sizeof(text))) {
    char a[32], b[32], c[32], extra;
    r->sched_present = sscanf(text, "%31s %31s %31s %c", a, b, c, &extra) == 3 &&
        number(a, &r->runtime_ns) && number(b, &r->wait_ns) && number(c, &r->slices);
  }
  snprintf(path, sizeof(path), "/proc/%d/task/%d/wchan", o->pid, t->tid);
  if (read_text(path, r->wchan, sizeof(r->wchan))) {
    size_t n = strlen(r->wchan);
    if (n && r->wchan[n - 1] == '\n') r->wchan[--n] = 0;
    r->wchan_present = n > 0;
    for (size_t i = 0; i < n; ++i)
      if (!(isalnum((unsigned char)r->wchan[i]) || r->wchan[i] == '_')) r->wchan_present = false;
    /* Kernel addresses are not symbols or permission to infer a wait. */
    bool digits = n > 1;
    for (size_t i = 0; i < n; ++i) if (!isxdigit((unsigned char)r->wchan[i])) digits = false;
    if (digits) r->wchan_present = false;
  }
  struct counts after;
  snprintf(path, sizeof(path), "/proc/%d/task/%d/stat", o->pid, t->tid);
  if (!stat_at(path, t->tid, &after) || after.birth != t->birth) {
    r->present = r->sched_present = r->wchan_present = false;
    return t->tid != o->pid;
  }
  return live(&after);
}
static void emit_counts(const struct counts *c) {
  printf("{\"state\":\"%c\",\"ticks\":%" PRIu64 ",\"minor_faults\":%" PRIu64
         ",\"major_faults\":%" PRIu64 "}", c->state, c->ticks, c->minor, c->major);
}
static void emit(int count, bool complete, const char *reason, int period, int duration,
                 uint64_t started, uint64_t finished, uint64_t cpu_ns, unsigned skipped, long hz,
                 const char *session) {
  printf("{\"version\":2,\"complete\":%s,\"reason\":\"%s\",\"clock\":\"CLOCK_MONOTONIC\","
      "\"period_ms\":%d,\"duration_ms\":%d,\"started_ns\":%" PRIu64 ",\"finished_ns\":%" PRIu64
      ",\"observer_cpu_ns\":%" PRIu64 ",\"storage_bytes\":%zu,\"skipped_deadlines\":%u,\"clock_ticks\":%ld,"
      "\"session\":\"%s\",\"owners\":[", complete ? "true" : "false", reason, period, duration, started, finished,
      cpu_ns, sizeof(rows), skipped, hz, session);
  for (int i = 0; i < owner_count; ++i)
    printf("%s{\"role\":\"%s\",\"pid\":%d,\"birth\":\"%" PRIu64 "\"}",
        i ? "," : "", owners[i].role, owners[i].pid, owners[i].birth);
  printf("],\"tasks\":[");
  for (int i = 0; i < task_count; ++i)
    printf("%s{\"owner\":%d,\"tid\":%d,\"birth\":\"%" PRIu64 "\",\"kind\":\"%s\"}",
        i ? "," : "", tasks[i].owner, tasks[i].tid, tasks[i].birth, tasks[i].kind);
  printf("],\"samples\":[");
  for (int n = 0; n < count; ++n) {
    const struct row *r = &rows[n];
    printf("%s{\"begin_ns\":%" PRIu64 ",\"end_ns\":%" PRIu64 ",\"owners\":[", n ? "," : "", r->begin_ns, r->end_ns);
    for (int i = 0; i < owner_count; ++i) { if (i) putchar(','); emit_counts(&r->owners[i]); }
    printf("],\"tasks\":[");
    for (int i = 0; i < task_count; ++i) {
      const struct task_row *t = &r->tasks[i];
      if (i) putchar(',');
      if (!t->present) { printf("null"); continue; }
      printf("{\"counts\":"); emit_counts(&t->counts);
      printf(",\"sched\":");
      if (t->sched_present) printf("[ %" PRIu64 ",%" PRIu64 ",%" PRIu64 "]", t->runtime_ns, t->wait_ns, t->slices);
      else printf("null");
      printf(",\"wchan\":");
      if (t->wchan_present) printf("\"%s\"", t->wchan); else printf("null");
      putchar('}');
    }
    printf("],\"memory_kb\":");
    if (r->memory_present) printf("[ %" PRIu64 ",%" PRIu64 "]", r->available_kb, r->swap_free_kb); else printf("null");
    printf(",\"vm_counters\":");
    if (r->vm_present) printf("[ %" PRIu64 ",%" PRIu64 ",%" PRIu64 "]", r->pswpin, r->pswpout, r->pgmajfault); else printf("null");
    printf(",\"memory_psi_us\":");
    if (r->psi_present) printf("[ %" PRIu64 ",%" PRIu64 "]", r->psi_some_us, r->psi_full_us); else printf("null");
    putchar('}');
  }
  printf("]}\n");
}
int main(int argc, char **argv) {
  uint64_t duration, period;
  if (argc < 10 || (argc - 7) % 3 || !number(argv[1], &duration) || !number(argv[2], &period) ||
      duration < 1000 || duration > 60000 || period < 100 || period > 1000 || duration % period ||
      duration / period > MAX_ROWS || argv[3][0] != '/' || argv[5][0] != '/' || strlen(argv[4]) != 32) return 2;
  for (int i = 0; i < 32; ++i) if (!strchr("0123456789abcdef", argv[4][i])) return 2;
  /* argv[6] is a literal protocol marker, not an option/command to execute. */
  if (strcmp(argv[6], "owners")) return 2;
  owner_count = (argc - 7) / 3;
  if (owner_count > MAX_OWNERS) return 2;
  for (int i = 0; i < owner_count; ++i) {
    const char *role = argv[7 + i * 3];
    uint64_t pid, birth;
    if ((strcmp(role, "browser") && strcmp(role, "renderer") && strcmp(role, "gpu") && strcmp(role, "weston")) ||
        !number(argv[8 + i * 3], &pid) || pid <= 1 || pid > INT_MAX ||
        !number(argv[9 + i * 3], &birth) || !birth) return 2;
    for (int j = 0; j < i; ++j) if (!strcmp(role, owners[j].role) || owners[j].pid == (int)pid) return 2;
    owners[i] = (struct owner){.role=role, .pid=(int)pid, .birth=birth};
    int n = snprintf(owners[i].exe, sizeof(owners[i].exe), "%s/%s", argv[5],
        !strcmp(role, "weston") ? "weston" : "pen_browser");
    if (n < 0 || n >= (int)sizeof(owners[i].exe)) return 2;
  }
  struct timespec cpu_start, cpu_end;
  if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu_start)) return 3;
  if (!session_matches(argv[3], argv[4])) return 3;
  for (int i = 0; i < owner_count; ++i) {
    struct counts c;
    if (!owner_stat(i, &c) || !discover_tasks(i)) return 3;
  }
  struct sigaction action = {.sa_handler=stop};
  sigemptyset(&action.sa_mask);
  if (sigaction(SIGTERM, &action, NULL) || sigaction(SIGINT, &action, NULL)) return 3;
  uint64_t start = now_ns(), deadline = start, end = start + duration * 1000000;
  if (!start) return 3;
  int count = 0;
  unsigned skipped = 0;
  const char *reason = "duration_complete";
  while (deadline < end && count < MAX_ROWS) {
    struct timespec target = {.tv_sec=(time_t)(deadline / 1000000000), .tv_nsec=(long)(deadline % 1000000000)};
    int error;
    do { error = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL); } while (error == EINTR && !cancelled);
    if (cancelled) { reason = "cancelled"; break; }
    if (error) { reason = "clock_failed"; break; }
    if (!session_matches(argv[3], argv[4])) { reason = "session_changed"; break; }
    struct row *r = &rows[count];
    r->begin_ns = now_ns();
    bool ok = r->begin_ns > 0;
    for (int i = 0; i < owner_count && ok; ++i) ok = owner_stat(i, &r->owners[i]);
    for (int i = 0; i < task_count && ok; ++i) ok = task_row(i, &r->tasks[i]);
    system_row(r);
    for (int i = 0; i < owner_count && ok; ++i) {
      struct counts c;
      ok = owner_stat(i, &c);
    }
    if (!session_matches(argv[3], argv[4])) { reason = "session_changed"; break; }
    if (!ok) { reason = "owner_changed_or_stopped"; break; }
    r->end_ns = now_ns();
    if (r->end_ns < r->begin_ns) { reason = "clock_failed"; break; }
    ++count;
    deadline += period * 1000000;
    /* Do not turn a delayed observer into a burst of catch-up IO. */
    if (r->end_ns > deadline) {
      uint64_t missed = (r->end_ns - deadline) / (period * 1000000) + 1;
      skipped += (unsigned)missed;
      deadline += missed * period * 1000000;
    }
  }
  if (!strcmp(reason, "duration_complete")) {
    struct timespec target = {.tv_sec=(time_t)(end / 1000000000), .tv_nsec=(long)(end % 1000000000)};
    int error;
    do { error = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL); } while (error == EINTR && !cancelled);
    if (cancelled) reason = "cancelled";
    else if (error) reason = "clock_failed";
    else if (!session_matches(argv[3], argv[4])) reason = "session_changed";
    else for (int i = 0; i < owner_count; ++i) {
      struct counts c;
      if (!owner_stat(i, &c)) { reason = "owner_changed_or_stopped"; break; }
    }
  }
  uint64_t finish = now_ns();
  if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu_end)) return 3;
  uint64_t cpu = (uint64_t)(cpu_end.tv_sec - cpu_start.tv_sec) * 1000000000 +
      (uint64_t)cpu_end.tv_nsec - (uint64_t)cpu_start.tv_nsec;
  long hz = sysconf(_SC_CLK_TCK);
  if (!finish || hz <= 0) return 3;
  bool complete = !strcmp(reason, "duration_complete");
  emit(count, complete, reason, (int)period, (int)duration, start, finish, cpu, skipped, hz, argv[4]);
  return ferror(stdout) ? 4 : complete ? 0 : 5;
}

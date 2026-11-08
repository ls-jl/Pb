// Test-only loopback MV3 fixture. Bounded socket/header parser adapted from
// chromium/tests/privacy_http.c; no proxy, general file server, or runtime API.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopping;
static char expected_host[64], expected_origin[64];
static void stop(int sig) { (void)sig; stopping = 1; }
static double now(void) {
  struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + ts.tv_nsec / 1e9;
}
static bool send_all(int fd, const char* data, size_t size) {
  while (size && !stopping) {
    ssize_t n = send(fd, data, size, MSG_NOSIGNAL);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return false;
    data += n; size -= (size_t)n;
  }
  return !size;
}
static void reply(int fd, int code, const char* body, size_t size, const char* mime) {
  char header[384];
  int n = snprintf(header, sizeof(header),
      "HTTP/1.1 %d Fixture\r\nConnection: close\r\nCache-Control: no-store\r\n"
      "X-Content-Type-Options: nosniff\r\nContent-Type: %s\r\nContent-Length: %zu\r\n\r\n",
      code, mime, size);
  if (n > 0 && (size_t)n < sizeof(header) && send_all(fd, header, (size_t)n))
    send_all(fd, body, size);
}
static int header_once(const char* request, const char* name, char* value, size_t capacity) {
  int count = 0;
  const char* line = strstr(request, "\r\n");
  while (line && line[2] && line[2] != '\r') {
    line += 2;
    const char* end = strstr(line, "\r\n");
    if (!end) return -1;
    const char* colon = memchr(line, ':', (size_t)(end - line));
    if (!colon || colon == line || line[0] == ' ' || line[0] == '\t') return -1;
    for (const char* p = line; p < colon; ++p)
      if (!((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') ||
            (*p >= '0' && *p <= '9') || *p == '-')) return -1;
    for (const char* p = colon + 1; p < end; ++p)
      if (((unsigned char)*p < 32 && *p != '\t') || (unsigned char)*p >= 127) return -1;
    if ((size_t)(colon - line) == strlen(name) && !strncasecmp(line, name, strlen(name))) {
      const char* first = colon + 1;
      while (first < end && (*first == ' ' || *first == '\t')) ++first;
      while (end > first && (end[-1] == ' ' || end[-1] == '\t')) --end;
      size_t size = (size_t)(end - first);
      if (size >= capacity) return -1;
      memcpy(value, first, size); value[size] = 0; ++count;
    }
    line = strstr(line, "\r\n");
  }
  return count;
}
static ssize_t read_file(int dir, const char* name, char* out, size_t cap) {
  int fd = openat(dir, name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
  struct stat st;
  ssize_t size = -1;
  if (fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_size >= 0 &&
      (size_t)st.st_size < cap) {
    size_t used = 0;
    while (used < (size_t)st.st_size) {
      ssize_t n = read(fd, out + used, (size_t)st.st_size - used);
      if (n < 0 && errno == EINTR) continue;
      if (n <= 0) break;
      used += (size_t)n;
    }
    if (used == (size_t)st.st_size) { out[used] = 0; size = (ssize_t)used; }
  }
  if (fd >= 0) close(fd);
  return size;
}
// Publish immutable parser receipts only after the entire bounded request exists.
static bool record(int dir, const char* name, const char* data, size_t size) {
  int fd = openat(dir, "receipt.pending", O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
  if (fd < 0) return false;
  size_t used = 0;
  while (used < size) {
    ssize_t n = write(fd, data + used, size - used);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) break;
    used += (size_t)n;
  }
  bool ok = used == size && !fsync(fd);
  close(fd);
  ok = ok && !linkat(dir, "receipt.pending", dir, name, 0);
  int saved_errno = errno;
  unlinkat(dir, "receipt.pending", 0);
  errno = saved_errno;
  return ok;
}
static void serve(int fd, int root, int bridge) {
  struct timeval timeout = {1, 0};
  setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
  setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
  char request[8192] = {0}; size_t received = 0;
  double deadline = now() + 3;
  while (received < sizeof(request) - 1 && !stopping && now() < deadline) {
    ssize_t n = recv(fd, request + received, sizeof(request) - 1 - received, 0);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return;
    if (memchr(request + received, 0, (size_t)n)) goto bad;
    received += (size_t)n; request[received] = 0;
    if (strstr(request, "\r\n\r\n")) break;
  }
  char* header_end = strstr(request, "\r\n\r\n");
  if (!header_end) goto bad;
  char* first_end = strstr(request, "\r\n");
  char method[8], path[512], version[16], extra;
  *first_end = 0;
  int fields = sscanf(request, "%7s %511s %15s %c", method, path, version, &extra);
  *first_end = '\r';
  if (fields != 3 || strcmp(version, "HTTP/1.1") || strspn(path, "!#$%&'()*+,-./0123456789:;=?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]_abcdefghijklmnopqrstuvwxyz~") != strlen(path)) goto bad;
  // Do not scan a POST body as if it contained additional HTTP headers.
  header_end[2] = 0;
  char host[64], origin[128] = {0}, length[32] = {0}, transfer[64], type[64];
  int origins = header_once(request, "Origin", origin, sizeof(origin));
  int lengths = header_once(request, "Content-Length", length, sizeof(length));
  if (header_once(request, "Host", host, sizeof(host)) != 1 || strcmp(host, expected_host) ||
      origins < 0 || origins > 1 || lengths < 0 || lengths > 1 ||
      header_once(request, "Transfer-Encoding", transfer, sizeof(transfer)) != 0) goto bad;
  header_end[2] = '\r';
  bool post = !strcmp(method, "POST"), get = !strcmp(method, "GET");
  if (!get && !post) { reply(fd, 405, "", 0, "text/plain"); return; }
  if (get && (lengths || received != (size_t)(header_end + 4 - request))) goto bad;
  if (get && !strcmp(path, "/__pen_extensions__/page.js")) {
    char body[65536];
    int site = openat(root, "fixtures/site", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    ssize_t n = site < 0 ? -1 : read_file(site, "page.js", body, sizeof(body));
    if (site >= 0) close(site);
    reply(fd, n < 0 ? 404 : 200, body, n < 0 ? 0 : (size_t)n, "text/javascript"); return;
  }
  const char* prefix = "/__pen_extensions__/";
  if (strncmp(path, prefix, strlen(prefix))) goto missing;
  const char* route = path + strlen(prefix);
  const char* slash = strchr(route, '/');
  if (!slash || slash - route > 9) goto missing;
  const char* nonce = slash + 1;
  size_t count = strspn(nonce, "0123456789abcdef");
  if (count != 32 || (nonce[32] && nonce[32] != '?')) goto missing;
  char name[33]; memcpy(name, nonce, 32); name[32] = 0;
  int phase = openat(bridge, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (phase < 0) goto missing;
  char body[65536], receipt[9216];
  if (get && slash - route == 4 && !strncmp(route, "page", 4)) {
    ssize_t n = read_file(phase, "page-target", body, sizeof(body));
    if (n < 0 || strcmp(body, path)) { close(phase); goto missing; }
    int nreceipt = snprintf(receipt, sizeof(receipt), "GET\n%s\n", path);
    if (!record(phase, "page.receipt", receipt, (size_t)nreceipt) && errno != EEXIST) { close(phase); goto bad; }
    int site = openat(root, "fixtures/site", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    n = site < 0 ? -1 : read_file(site, "page.html", body, sizeof(body));
    if (site >= 0) close(site);
    close(phase);
    reply(fd, n < 0 ? 404 : 200, body, n < 0 ? 0 : (size_t)n, "text/html; charset=utf-8"); return;
  }
  if (nonce[32]) { close(phase); goto missing; }
  bool challenge = slash - route == 9 && !strncmp(route, "challenge", 9);
  if (get && challenge) {
    close(phase); reply(fd, 405, "", 0, "text/plain"); return;
  }
  if (post && challenge) {
    header_end[2] = 0;
    int types = header_once(request, "Content-Type", type, sizeof(type));
    header_end[2] = '\r';
    if (lengths != 1 || strcmp(length, "0") || types != 1 ||
        strcmp(type, "text/plain") || received != (size_t)(header_end + 4 - request)) {
      close(phase); goto bad;
    }
  }
  if (origins != 1 || strcmp(origin, expected_origin)) {
    close(phase); reply(fd, 403, "", 0, "text/plain"); return;
  }
  if (read_file(phase, "release", body, sizeof(body)) != 1 || body[0] != '1') {
    close(phase); reply(fd, 425, "{\"pending\":true}", 16, "application/json"); return;
  }
  if (post && challenge) {
    ssize_t n = read_file(phase, "challenge.json", body, sizeof(body));
    int nreceipt = snprintf(receipt, sizeof(receipt), "POST\n%s\n%s\n", path, origin);
    if (n < 0 || (!record(phase, "challenge.receipt", receipt, (size_t)nreceipt) && errno != EEXIST)) { close(phase); goto bad; }
    close(phase); reply(fd, 200, body, (size_t)n, "application/json"); return;
  }
  if (post && slash - route == 5 && !strncmp(route, "proof", 5)) {
    header_end[2] = 0;
    int types = header_once(request, "Content-Type", type, sizeof(type));
    header_end[2] = '\r';
    if (lengths != 1 || !length[0] || strlen(length) > 4 || strspn(length, "0123456789") != strlen(length) ||
        types != 1 || strcmp(type, "application/json") ||
        read_file(phase, "challenge.receipt", body, sizeof(body)) <= 0) { close(phase); goto bad; }
    size_t size = (size_t)strtoul(length, NULL, 10);
    size_t used = received - (size_t)(header_end + 4 - request);
    if (!size || size > 8192 || used > size) { close(phase); goto bad; }
    memcpy(body, header_end + 4, used);
    while (used < size && !stopping && now() < deadline) {
      ssize_t n = recv(fd, body + used, size - used, 0);
      if (n < 0 && errno == EINTR) continue;
      if (n <= 0) break;
      used += (size_t)n;
    }
    if (used != size || memchr(body, 0, size)) { close(phase); goto bad; }
    int n = snprintf(receipt, sizeof(receipt), "POST\n%s\n%s\n%zu\n", path, origin, size);
    memcpy(receipt + n, body, size);
    bool accepted = record(phase, "proof.receipt", receipt, (size_t)n + size);
    close(phase);
    reply(fd, accepted ? 200 : 409, accepted ? "{\"recorded\":true}" : "", accepted ? 17 : 0, "application/json"); return;
  }
  close(phase);
missing:
  reply(fd, 404, "", 0, "text/plain"); return;
bad:
  reply(fd, 400, "", 0, "text/plain");
}
int main(int argc, char** argv) {
  if (argc != 5 || strlen(argv[3]) != 32 || strspn(argv[3], "abcdefghijklmnop") != 32 ||
      !argv[2][0] || strspn(argv[2], "0123456789") != strlen(argv[2]) ||
      !argv[4][0] || strspn(argv[4], "0123456789") != strlen(argv[4])) return 2;
  unsigned long port = strtoul(argv[2], NULL, 10), lifetime = strtoul(argv[4], NULL, 10);
  if (port < 1024 || port > 65535 || lifetime < 1 || lifetime > 120) return 2;
  umask(077);
  int root = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  int bridge = root < 0 ? -1 : openat(root, "bridge", O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  if (bridge < 0) return 3;
  snprintf(expected_host, sizeof(expected_host), "127.0.0.1:%lu", port);
  snprintf(expected_origin, sizeof(expected_origin), "chrome-extension://%s", argv[3]);
  signal(SIGTERM, stop); signal(SIGINT, stop);
  int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
  struct sockaddr_in address = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port),
      .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  if (fd < 0 || bind(fd, (struct sockaddr*)&address, sizeof(address)) || listen(fd, 8)) return 4;
  printf("READY %d %lu\n", getpid(), port); fflush(stdout);
  double deadline = now() + lifetime;
  for (unsigned requests = 0; !stopping && now() < deadline && requests < 1024;) {
    struct pollfd ready = {.fd = fd, .events = POLLIN};
    if (poll(&ready, 1, 100) <= 0) continue;
    int client = accept4(fd, NULL, NULL, SOCK_CLOEXEC);
    if (client < 0) continue;
    ++requests; serve(client, root, bridge); close(client);
  }
  close(fd); close(bridge); close(root); return 0;
}

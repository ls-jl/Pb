#define _GNU_SOURCE
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static void *compositor(void *unused) {
  bool busy = unused != NULL;
  pthread_setname_np(pthread_self(), "Compositor");
  if (busy) { volatile unsigned n = 0; for (;;) ++n; }
  for (;;) pause();
  return NULL;
}
int main(int argc, char **argv) {
  pthread_t thread;
  void *busy = argc == 2 && !strcmp(argv[1], "busy") ? argv : NULL;
  if (pthread_create(&thread, NULL, compositor, busy)) return 1;
  puts("ready"); fflush(stdout);
  for (;;) pause();
}

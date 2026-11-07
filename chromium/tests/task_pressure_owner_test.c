#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static void *compositor(void *unused) {
  (void)unused;
  pthread_setname_np(pthread_self(), "Compositor");
  for (;;) pause();
  return NULL;
}
int main(void) {
  pthread_t thread;
  if (pthread_create(&thread, NULL, compositor, NULL)) return 1;
  puts("ready"); fflush(stdout);
  for (;;) pause();
}

// Execute the actual key reader against a named pipe, with a bounded child.
#include "pen_cookie_key.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <csignal>
#include <sys/wait.h>
#include <thread>

int main(int argc, char** argv) {
  assert(argc==2);
  const std::string path=std::string(argv[1])+"/CookieKey";
  assert(mkfifo(path.c_str(),0600)==0);
  const pid_t child=fork();assert(child>=0);
  if(!child) {
    pen::CookieKey generated{},key{};
    const bool accepted=pen::LoadOrCreateCookieKey(path,generated,&key);
    _exit(accepted?9:0);
  }
  int status=0;
  for(unsigned i=0;i<100;++i) {
    if(waitpid(child,&status,WNOHANG)==child) {
      assert(WIFEXITED(status)&&WEXITSTATUS(status)==0);
      std::puts("Actual CookieKey reader rejects FIFO without blocking");return 0;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(10));
  }
  assert(kill(child,SIGKILL)==0&&waitpid(child,&status,0)==child);
  std::puts("COOKIE_KEY_FIFO_BLOCKED: killed only the bounded fixture child");
  return 5;
}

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
// Bounded loopback-only fixture. Never used by the application runtime.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static int send_all(int fd,const void* data,size_t size) {
  const char* at=data;
  while(size){ssize_t n=send(fd,at,size,MSG_NOSIGNAL);if(n<0 && errno==EINTR)continue;
    if(n<=0)return 0;at+=n;size-=(size_t)n;}return 1;
}
static void reply(int fd,int code,const char* type,const char* body,size_t size) {
  char header[256];int n=snprintf(header,sizeof(header),"HTTP/1.1 %d Result\r\nContent-Type: %s\r\nContent-Length: %zu\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n",code,type,size);
  if(n>0 && (size_t)n<sizeof(header) && send_all(fd,header,(size_t)n))send_all(fd,body,size);
}
static int listener(const char* address) {
  int fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);if(fd<0)return -1;
  int yes=1;setsockopt(fd,SOL_SOCKET,SO_REUSEADDR,&yes,sizeof(yes));
  struct sockaddr_in target={.sin_family=AF_INET,.sin_port=htons(18794)};
  if(inet_pton(AF_INET,address,&target.sin_addr)!=1 || bind(fd,(struct sockaddr*)&target,sizeof(target)) || listen(fd,8)){close(fd);return -1;}
  return fd;
}
int main(int argc,char** argv) {
  if(argc!=2)return 2;
  int root=open(argv[1],O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);if(root<0)return 3;
  struct pollfd sockets[2]={{listener("127.0.0.1"),POLLIN,0},{listener("127.0.0.2"),POLLIN,0}};
  if(sockets[0].fd<0 || sockets[1].fd<0)return 4;
  signal(SIGPIPE,SIG_IGN);const time_t deadline=time(NULL)+180;
  while(time(NULL)<deadline){
    if(poll(sockets,2,500)<=0)continue;
    for(int i=0;i<2;i++){
      if(!(sockets[i].revents&POLLIN))continue;
      int fd=accept4(sockets[i].fd,NULL,NULL,SOCK_CLOEXEC);if(fd<0)continue;
      struct timeval limit={2,0};setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&limit,sizeof(limit));setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&limit,sizeof(limit));
      char request[4096]={0},verb[16]={0},path[2048]={0};size_t used=0;
      while(used<sizeof(request)-1 && !strstr(request,"\r\n\r\n")){
        ssize_t n=recv(fd,request+used,sizeof(request)-1-used,0);if(n<=0)break;used+=(size_t)n;request[used]=0;
      }
      if(sscanf(request,"%15s %2047s",verb,path)!=2 || strcmp(verb,"GET")){reply(fd,400,"text/plain","",0);close(fd);continue;}
      const char* file=NULL;const char* mime="text/html; charset=utf-8";
      if(!strcmp(path,"/"))file="badging.html";
      else if(!strcmp(path,"/frame?same") || !strcmp(path,"/frame?cross"))file="badging-frame.html";
      else if(!strcmp(path,"/worker.js")){file="badging-worker.js";mime="application/javascript";}
      else if(!strncmp(path,"/report?kind=",13)){
        char kind[16]={0};unsigned ok=2;int end=0;
        if(sscanf(path,"/report?kind=%15[a-z]&ok=%u%n",kind,&ok,&end)==2 && !path[end] && ok<=1 &&
            (!strcmp(kind,"window") || !strcmp(kind,"same") || !strcmp(kind,"cross") || !strcmp(kind,"worker") || !strcmp(kind,"heartbeat"))){
          printf("%s=%u\n",kind,ok);fflush(stdout);reply(fd,200,"text/plain","ok",2);
        }else reply(fd,400,"text/plain","",0);
        close(fd);continue;
      }
      if(!file){reply(fd,404,"text/plain","",0);close(fd);continue;}
      int input=openat(root,file,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);struct stat st;
      if(input<0 || fstat(input,&st) || !S_ISREG(st.st_mode) || st.st_size<0 || st.st_size>65536){if(input>=0)close(input);reply(fd,500,"text/plain","",0);close(fd);continue;}
      char body[65536];size_t size=0;while(size<(size_t)st.st_size){ssize_t n=read(input,body+size,(size_t)st.st_size-size);if(n<=0)break;size+=(size_t)n;}
      close(input);reply(fd,size==(size_t)st.st_size?200:500,mime,body,size);close(fd);
    }
  }
  close(sockets[0].fd);close(sockets[1].fd);close(root);return 0;
}

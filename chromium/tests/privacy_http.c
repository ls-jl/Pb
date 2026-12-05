// Bounded loopback-only diagnostic fixture server, never a runtime component.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/poll.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopping;
static const char* rtc_session;
static struct {char* body;size_t size;} rtc_slots[5];
static void stop(int signal) { (void)signal; stopping=1; }
static bool allowed_fixture(const char* path) {
  static const char* const paths[]={
    "/data-seat.html","/privacy-frame.html","/privacy-sw.js","/ime-controls.html","/dialog-seat.html",
    "/input-seat.html","/native-ime-seat-frame.html",
    "/live-orientation.html",
    "/capture-consent.html","/capture-audio.html","/capture-camera.html","/capture-av.html","/capture-encode.js","/capture-ordinary.html","/capture-frame.html","/remote-rtc-seat.html",
    "/rotation-seat.html","/rotation-webgl.js","/compare-scroll.html","/gpu-recovery.html","/gpu-kernel-reset.html","/gpu-frame-integrity.html","/gpu-recovery-rtc.js","/gpu-recovery-h264.mp4","/native-webgl-performance.html","/settings-seat.html",
    "/media-seat.html","/test-720p30.mp4","/mse-seat.html","/mse-720.mp4","/mse-360.mp4",
    "/hevc-seat.html","/hevc-main8.mp4","/hevc-fragmented.mp4","/hevc-packets.json",
    "/rtc-stats-seat.html","/rtc-stats-iterator.js"
  };
  for(size_t i=0;i<sizeof(paths)/sizeof(paths[0]);++i) if(!strcmp(path,paths[i])) return true;
  return false;
}
static double now(void) {
  struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts);
  return ts.tv_sec+ts.tv_nsec/1e9;
}
static bool send_all(int fd,const char* body,size_t size) {
  while(size) {
    ssize_t count=send(fd,body,size,MSG_NOSIGNAL);
    if(count<0 && errno==EINTR && !stopping) continue;
    if(count<=0) return false;
    body+=count;size-=(size_t)count;
  }
  return true;
}
static void reply(int fd,int code,const char* body,size_t size,bool head) {
  char header[256];
  int length=snprintf(header,sizeof(header),"HTTP/1.1 %d Fixture\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: application/json\r\nContent-Length: %zu\r\n\r\n",code,size);
  if(send_all(fd,header,(size_t)length)&&!head)send_all(fd,body,size);
}
static int header_once(const char* request,const char* name,char* value,size_t capacity) {
  int count=0;const char* line=strstr(request,"\r\n");
  while(line&&line[2]&&line[2]!='\r') {
    line+=2;const char* end=strstr(line,"\r\n");if(!end)return -1;
    const char* colon=memchr(line,':',(size_t)(end-line));
    if(colon&&(size_t)(colon-line)==strlen(name)&&!strncasecmp(line,name,strlen(name))) {
      const char* first=colon+1;while(first<end&&(*first==' '||*first=='\t'))++first;
      const char* last=end;while(last>first&&(last[-1]==' '||last[-1]=='\t'))--last;
      size_t size=(size_t)(last-first);if(size>=capacity)return -1;
      memcpy(value,first,size);value[size]=0;++count;
    }
    line=end;
  }
  return count;
}
static void serve_movie(int fd,int directory,const char* path,const char* request,bool head) {
  /* Keep the read buffer bounded even for adaptive representations. Only the
   * caller's exact allowlisted names enter here; never serve a directory tree. */
  int file=openat(directory,path+1,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  struct stat st;
  int code=404;
  size_t total=0,length=0,offset=0;
  char range_headers[160]={0};
  if(file>=0&&!fstat(file,&st)&&S_ISREG(st.st_mode)&&st.st_size>=0) {
    if(st.st_size>16*1024*1024)code=413;
    else {
      code=200;total=length=(size_t)st.st_size;
      strcpy(range_headers,"Accept-Ranges: bytes\r\n");
      char range[128]={0};int fields=header_once(request,"Range",range,sizeof(range));
      if(fields<0||fields>1)code=400;
      else if(fields==1) {
        char* end=NULL;errno=0;
        const char* first=range+6;
        unsigned long long begin=!strncmp(range,"bytes=",6)?strtoull(first,&end,10):0;
        if(strncmp(range,"bytes=",6)||!first[0]||first[0]<'0'||first[0]>'9'||errno||!end||end==first||*end!='-')code=400;
        else {
          const char* tail=end+1;char* last=NULL;errno=0;
          unsigned long long finish=*tail?strtoull(tail,&last,10):(total?total-1:0);
          if(*tail&&(*tail<'0'||*tail>'9'||errno||!last||*last))code=400;
          else if(begin>=total||finish<begin) {
            code=416;snprintf(range_headers,sizeof(range_headers),"Content-Range: bytes */%zu\r\n",total);
          } else {
            size_t stop=finish>=total?total-1:(size_t)finish;
            offset=(size_t)begin;length=stop-offset+1;code=206;
            snprintf(range_headers,sizeof(range_headers),"Accept-Ranges: bytes\r\nContent-Range: bytes %zu-%zu/%zu\r\n",offset,stop,total);
          }
        }
      }
    }
  }
  bool success=code==200||code==206;
  if(!success)length=0;
  char header[512];
  int size=snprintf(header,sizeof(header),"HTTP/1.1 %d Fixture\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: %s\r\n%sContent-Length: %zu\r\n\r\n",
      code,success?"video/mp4":"text/plain",range_headers,length);
  if(size>0&&(size_t)size<sizeof(header)&&send_all(fd,header,(size_t)size)&&!head&&success) {
    char chunk[16384];
    while(length&&!stopping) {
      size_t wanted=length<sizeof(chunk)?length:sizeof(chunk);
      ssize_t count=pread(file,chunk,wanted,(off_t)offset);
      if(count<0&&errno==EINTR)continue;
      if(count<=0||!send_all(fd,chunk,(size_t)count))break;
      offset+=(size_t)count;length-=(size_t)count;
    }
  }
  if(file>=0)close(file);
}
static bool settings_header(const char* request,const char* name,char* escaped,size_t capacity,size_t limit) {
  char value[1024]={0};
  if(limit>sizeof(value)||capacity<limit*2)return false;
  int count=header_once(request,name,value,limit);
  if(count<0||count>1)return false;
  size_t used=0;
  for(const unsigned char* p=(const unsigned char*)value;*p;++p) {
    if(*p<32||*p>126)return false;
    if(*p=='"'||*p=='\\')escaped[used++]='\\';
    escaped[used++]=(char)*p;
  }
  escaped[used]=0;
  return true;
}
static bool rtc_request(int fd,const char* request,size_t received,const char* method,const char* path,bool head) {
  if(strncmp(path,"/_rtc/",6))return false;
  const char* const names[]={"offer","answer","sender","sender_ice","receiver_ice"};
  int slot=-1;
  if(rtc_session)for(int i=0;i<5;++i) {
    char expected[96];snprintf(expected,sizeof(expected),"/_rtc/%s/%s",rtc_session,names[i]);
    if(!strcmp(path,expected))slot=i;
  }
  if(slot<0){reply(fd,404,"",0,head);return true;}
  if(!strcmp(method,"POST")) {
    char size_text[32],type[64],transfer[64],host[128],origin[256];
    int origins=header_once(request,"Origin",origin,sizeof(origin));
    if(header_once(request,"Content-Length",size_text,sizeof(size_text))!=1||
        header_once(request,"Content-Type",type,sizeof(type))!=1||strcmp(type,"application/json")||
        header_once(request,"Transfer-Encoding",transfer,sizeof(transfer))!=0||
        header_once(request,"Host",host,sizeof(host))!=1||strncmp(host,"127.0.0.1:",10)||
        origins<0||origins>1) {reply(fd,400,"",0,false);return true;}
    char expected_origin[256];snprintf(expected_origin,sizeof(expected_origin),"http://%s",host);
    if(origins&&strcmp(origin,expected_origin)){reply(fd,403,"",0,false);return true;}
    if(!size_text[0]||strspn(size_text,"0123456789")!=strlen(size_text)||
        !host[10]||strspn(host+10,"0123456789")!=strlen(host+10)) {reply(fd,400,"",0,false);return true;}
    unsigned long size=strtoul(size_text,NULL,10),port=strtoul(host+10,NULL,10);
    if(!size||size>98304||!port||port>65535){reply(fd,400,"",0,false);return true;}
    const char* start=strstr(request,"\r\n\r\n")+4;
    size_t initial=received-(size_t)(start-request);
    if(initial>size){reply(fd,400,"",0,false);return true;}
    char* body=malloc(size+1);if(!body){reply(fd,503,"",0,false);return true;}
    memcpy(body,start,initial);size_t used=initial;
    while(used<size&&!stopping) {
      ssize_t n=recv(fd,body+used,size-used,0);
      if(n<0&&errno==EINTR)continue;
      if(n<=0)break;
      used+=(size_t)n;
    }
    body[used]=0;
    if(used!=size||memchr(body,0,size)){free(body);reply(fd,400,"",0,false);return true;}
    if(slot<2&&rtc_slots[slot].body&&
        (rtc_slots[slot].size!=size||memcmp(body,rtc_slots[slot].body,size))) {
      free(body);reply(fd,409,"",0,false);return true;
    }
    free(rtc_slots[slot].body);rtc_slots[slot].body=body;rtc_slots[slot].size=size;
    reply(fd,200,"{\"accepted\":true}",17,false);return true;
  }
  if(strcmp(method,"GET")&&!head){reply(fd,405,"",0,false);return true;}
  if(!rtc_slots[slot].body){reply(fd,200,"{\"ready\":false,\"value\":null}",28,head);return true;}
  const char* prefix="{\"ready\":true,\"value\":";
  size_t size=strlen(prefix)+rtc_slots[slot].size+1;char header[256];
  int length=snprintf(header,sizeof(header),"HTTP/1.1 200 Fixture\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: application/json\r\nContent-Length: %zu\r\n\r\n",size);
  if(send_all(fd,header,(size_t)length)&&!head&&send_all(fd,prefix,strlen(prefix))&&
      send_all(fd,rtc_slots[slot].body,rtc_slots[slot].size))send_all(fd,"}",1);
  return true;
}
static bool fixture_cookie(const char* request,const char* expected) {
  const char* line=strstr(request,"\r\n");
  while(line && line[2]) {
    line+=2;
    const char* end=strstr(line,"\r\n");
    if(!end) break;
    if(!strncasecmp(line,"Cookie:",7)) {
      const char* value=line+7;
      while(value<end) {
        while(value<end && (*value==' ' || *value==';')) ++value;
        const char* next=memchr(value,';',(size_t)(end-value));
        if(!next) next=end;
        if((size_t)(next-value)==strlen(expected) && !memcmp(value,expected,strlen(expected))) return true;
        value=next;
      }
    }
    line=end;
  }
  return false;
}
static const char* const first_party_values[]={"base","named","guest","blocked"};
static bool first_party_marker(const char* request,const char* name,const char** marker) {
  *marker=NULL;
  for(size_t i=0;i<sizeof(first_party_values)/sizeof(first_party_values[0]);++i) {
    char expected[64];
    snprintf(expected,sizeof(expected),"%s=%s",name,first_party_values[i]);
    if(fixture_cookie(request,expected)) {
      if(*marker)return false;
      *marker=first_party_values[i];
    }
  }
  return true;
}
static void serve(int fd,int directory) {
  struct timeval timeout={1,0};
  setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout));
  setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof(timeout));
  char request[8192]={0};size_t size=0;
  while(size<sizeof(request)-1 && !stopping) {
    ssize_t count=recv(fd,request+size,sizeof(request)-size-1,0);
    if(count<0 && errno==EINTR) continue;
    if(count<=0) return;
    size+=(size_t)count;request[size]=0;
    if(strstr(request,"\r\n\r\n")) break;
  }
  char method[8],path[1024],version[16];
  if(!strstr(request,"\r\n\r\n") || sscanf(request,"%7s %1023s %15s",method,path,version)!=3) return;
  bool head=!strcmp(method,"HEAD");
  char* query=strchr(path,'?');
  bool settings_headers=query&&!strcmp(query,"?probe=headers");
  if(query) *query=0;
  if(rtc_request(fd,request,size,method,path,head))return;
  const char* extension=strrchr(path,'.');
  if((!strcmp(method,"GET")||head)&&allowed_fixture(path)&&extension&&!strcmp(extension,".mp4")) {
    serve_movie(fd,directory,path,request,head);return;
  }
  int code=404;const char* type="text/plain";char body[65536],set_cookie[128]={0},range_headers[160]={0};size_t length=0;
  if(strcmp(method,"GET") && !head) code=405;
  else if(!strcmp(path,"/settings-seat.html")&&settings_headers) {
    char language[512],ua[2048];
    if(!settings_header(request,"Accept-Language",language,sizeof(language),256)||
        !settings_header(request,"User-Agent",ua,sizeof(ua),1024))code=400;
    else {
      code=200;type="application/json";
      length=(size_t)snprintf(body,sizeof(body),"{\"language\":\"%s\",\"ua\":\"%s\"}",language,ua);
    }
  } else if(!strcmp(path,"/privacy-first-party-cookie")) {
    const char *profile=NULL,*server=NULL,*set=NULL;
    if(query) {
      for(size_t i=0;i<sizeof(first_party_values)/sizeof(first_party_values[0]);++i) {
        char expected[32];snprintf(expected,sizeof(expected),"set=%s",first_party_values[i]);
        if(!strcmp(query+1,expected))set=first_party_values[i];
      }
    }
    if((query&&!set)||!first_party_marker(request,"pen_profile_probe",&profile)||
        !first_party_marker(request,"pen_server_probe",&server))code=400;
    else if(head&&set)code=405;
    else {
      code=200;type="application/json";
      length=(size_t)snprintf(body,sizeof(body),"{\"profile\":%s%s%s,\"server\":%s%s%s,\"set\":%s%s%s}",
          profile?"\"":"",profile?profile:"null",profile?"\"":"",
          server?"\"":"",server?server:"null",server?"\"":"",
          set?"\"":"",set?set:"null",set?"\"":"");
      if(set)snprintf(set_cookie,sizeof(set_cookie),
          "Set-Cookie: pen_server_probe=%s; Path=/; Max-Age=86400; SameSite=Lax; HttpOnly\r\n",set);
    }
  } else if(!strcmp(path,"/privacy-cookie")) {
    code=200;type="application/json";
    length=(size_t)snprintf(body,sizeof(body),"{\"sent\":%s,\"blockedSent\":%s}",
        fixture_cookie(request,"pen_third_party_probe=fixture")?"true":"false",
        fixture_cookie(request,"pen_third_party_probe=blocked")?"true":"false");
  } else if(allowed_fixture(path)) {
    int file=openat(directory,path+1,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    struct stat st;
    if(file>=0 && !fstat(file,&st) && S_ISREG(st.st_mode) && st.st_size>=0 && st.st_size<(off_t)sizeof(body)) {
      while(length<(size_t)st.st_size) {
        ssize_t count=read(file,body+length,(size_t)st.st_size-length);
        if(count<0 && errno==EINTR) continue;
        if(count<=0) break;
        length+=(size_t)count;
      }
      code=length==(size_t)st.st_size?200:500;
      const char* extension=strrchr(path,'.');
      type=extension && !strcmp(extension,".js")?"application/javascript":"text/html; charset=utf-8";
      if(extension && !strcmp(extension,".mp4")) type="video/mp4";
      if(extension && !strcmp(extension,".json")) type="application/json";
    }
    if(file>=0) close(file);
  }
  if(code!=200&&code!=206) {length=0;type="text/plain";set_cookie[0]=0;}
  char header[512];
  int header_size=snprintf(header,sizeof(header),"HTTP/1.1 %d Fixture\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: %s\r\n%s%sContent-Length: %zu\r\n\r\n",code,type,set_cookie,range_headers,length);
  if(header_size>0&&(size_t)header_size<sizeof(header)&&send_all(fd,header,(size_t)header_size)&&!head) send_all(fd,body,length);
}
int main(int argc,char** argv) {
  if(argc!=3 && argc!=4 && argc!=5 && argc!=6) return 2;
  int lifetime=600;
  if(argc==4) {
    if(strcmp(argv[3],"600") && strcmp(argv[3],"1800")) return 2;
    lifetime=atoi(argv[3]);
  }
  if(argc>=5) {
    if(strcmp(argv[3],"--rtc-session")||strlen(argv[4])!=32||strspn(argv[4],"0123456789abcdef")!=32)return 2;
    rtc_session=argv[4];
    if(argc==6) {
      if(strcmp(argv[5],"1800"))return 2;
      lifetime=1800;
    }
  }
  char* end=NULL;long port=strtol(argv[2],&end,10);
  if(!argv[2][0] || *end || port<0 || port>65535) return 2;
  int directory=open(argv[1],O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  if(directory<0) {perror("fixture directory");return 2;}
  int listener=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
  int reuse=1;
  if(listener>=0) setsockopt(listener,SOL_SOCKET,SO_REUSEADDR,&reuse,sizeof(reuse));
  struct sockaddr_in address={.sin_family=AF_INET,.sin_port=htons((uint16_t)port),.sin_addr={htonl(INADDR_LOOPBACK)}};
  if(listener<0 || bind(listener,(struct sockaddr*)&address,sizeof(address)) || listen(listener,16)) {perror("fixture listen");return 2;}
  socklen_t address_size=sizeof(address);
  if(getsockname(listener,(struct sockaddr*)&address,&address_size)) return 2;
  struct sigaction action={.sa_handler=stop};sigemptyset(&action.sa_mask);
  for(size_t i=0;i<3;++i) sigaction((int[]){SIGTERM,SIGINT,SIGHUP}[i],&action,NULL);
  signal(SIGPIPE,SIG_IGN);
  int owner=openat(directory,"http-owner",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if(owner<0) {perror("fixture owner");return 2;}
  int recorded=dprintf(owner,"%ld\n",(long)getpid());close(owner);
  if(recorded<=0) {perror("fixture owner write");unlinkat(directory,"http-owner",0);return 2;}
  printf("READY %ld %u\n",(long)getpid(),ntohs(address.sin_port));fflush(stdout);
  double deadline=now()+lifetime;
  while(!stopping && now()<deadline) {
    struct pollfd ready={listener,POLLIN,0};
    if(poll(&ready,1,250)<=0) continue;
    int connection=accept4(listener,NULL,NULL,SOCK_CLOEXEC);
    if(connection<0) continue;
    serve(connection,directory);close(connection);
  }
  close(listener);unlinkat(directory,"http-owner",0);close(directory);
  for(size_t i=0;i<5;++i)free(rtc_slots[i].body);
  return 0;
}

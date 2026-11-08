#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <stdarg.h>
#define main injector_main
#define ioctl test_ioctl
#define write test_write
#define nanosleep test_sleep
#include "../../tools/diagnostics/evdev_touch_injector.c"
#undef main
#undef ioctl
#undef write
#undef nanosleep

static unsigned writes,downs,ups,sleeps;
static unsigned reports,final_motion_reports;
static int packet_motion,packet_up;
static void revoke(void)
{
    const char* path=getenv("PEN_GUARD_GATE");assert(path);
    int fd=open(path,O_WRONLY);assert(fd>=0&&pwrite(fd,"0",1,0)==1);close(fd);
}
int test_ioctl(int fd,unsigned long request,...)
{
    assert((fcntl(fd,F_GETFL)&O_ACCMODE)==O_WRONLY);
    if(getenv("PEN_GUARD_QUERY_ERROR")){errno=EIO;return -1;}
    va_list args;va_start(args,request);void* value=va_arg(args,void*);va_end(args);
    unsigned code=_IOC_NR(request);
    if(code==_IOC_NR(EVIOCGNAME(128)))strcpy(value,"hyn_ts");
    else if(code==_IOC_NR(EVIOCGABS(ABS_MT_POSITION_X)))
        *(struct input_absinfo*)value=(struct input_absinfo){.minimum=0,.maximum=568};
    else if(code==_IOC_NR(EVIOCGABS(ABS_MT_POSITION_Y)))
        *(struct input_absinfo*)value=(struct input_absinfo){.minimum=0,.maximum=1210};
    else if(code==_IOC_NR(EVIOCGABS(ABS_MT_SLOT)))
        *(struct input_absinfo*)value=(struct input_absinfo){.minimum=0,.maximum=getenv("PEN_GUARD_OVERSIZE")?32:4};
    else if(code==_IOC_NR(EVIOCGMTSLOTS(24))) {
        assert(_IOC_SIZE(request)==6*sizeof(int));int* ids=value;assert(ids[0]==ABS_MT_TRACKING_ID);
        for(int i=1;i<=5;++i)ids[i]=-1;
        if(getenv("PEN_GUARD_HELD"))ids[2]=123;
        if(getenv("PEN_GUARD_REVOKE_INFO"))revoke();
    }else assert(!"unknown guarded ioctl");
    return 0;
}
ssize_t test_write(int fd,const void* bytes,size_t count)
{
    (void)fd;assert(count==sizeof(struct input_event));++writes;
    const char* error=getenv("PEN_GUARD_WRITE_ERROR");
    if(error&&writes==(unsigned)atoi(error)){errno=EIO;return -1;}
    const struct input_event* event=bytes;
    if(event->type==EV_ABS && (event->code==ABS_MT_POSITION_X || event->code==ABS_MT_POSITION_Y))packet_motion=1;
    if(event->type==EV_ABS&&event->code==ABS_MT_TRACKING_ID) {
        if(event->value>=0)++downs;else {++ups;packet_up=1;}
    }
    if(event->type==EV_SYN && event->code==SYN_REPORT) {
        ++reports;final_motion_reports+=packet_motion && packet_up;
        packet_motion=packet_up=0;
    }
    return (ssize_t)count;
}
int test_sleep(const struct timespec* delay,struct timespec* remaining)
{
    (void)delay;(void)remaining;
    if(!sleeps++) {
        if(getenv("PEN_GUARD_REVOKE_SLEEP"))revoke();
        if(getenv("PEN_GUARD_SIGNAL"))raise(SIGTERM);
    }
    return 0;
}
int main(int argc,char** argv)
{
    int result=injector_main(argc,argv);
    printf("{\"writes\":%u,\"downs\":%u,\"ups\":%u,\"reports\":%u,\"final_motion_reports\":%u}\n",
        writes,downs,ups,reports,final_motion_reports);
    return result;
}

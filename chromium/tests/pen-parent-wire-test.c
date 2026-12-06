/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#define _GNU_SOURCE
#include "../shared/pen-parent-wire.h"
#include <assert.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/syscall.h>

static struct pen_parent_packet hello(void)
{
    struct pen_parent_packet p={.magic=PEN_PARENT_MAGIC,.version=1,.size=sizeof(p),
        .kind=PEN_PARENT_HELLO,.generation=7,.slots=PEN_PARENT_SLOTS,
        .width=80,.height=64,.stride=320,.format=PEN_PARENT_ARGB};
    memset(p.session,'a',sizeof(p.session));return p;
}
static void rotations(void)
{
    uint32_t src[80*64],out[80*64];
    for(unsigned y=0;y<64;++y)for(unsigned x=0;x<80;++x)src[y*80+x]=(y<<8)|x;
    for(unsigned angle=0;angle<360;angle+=90){
        unsigned w=angle%180?64:80,h=angle%180?80:64;
        assert(pen_parent_copy(out,w,h,src,80,64,320,angle));
        for(unsigned y=0;y<h;++y)for(unsigned x=0;x<w;++x){
            unsigned sx=x,sy=y;
            switch(angle){case 90:sx=79-y;sy=x;break;case 180:sx=79-x;sy=63-y;break;case 270:sx=y;sy=63-x;break;}
            assert(out[y*w+x]==(src[sy*80+sx]|0xff000000));
        }
    }
    assert(!pen_parent_copy(out,80,64,src,80,64,319,0));
    assert(!pen_parent_copy(out,80,64,src,80,64,320,45));
    assert(!pen_parent_copy(out,2048,2048,src,2048,2048,8192,0));
}
int main(void)
{
    rotations();struct pen_parent_packet p=hello(),r;assert(pen_parent_packet_valid(&p));
    int sockets[2],fds[PEN_PARENT_SLOTS];unsigned count=0;
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0,sockets));
    assert(!pen_parent_receive(sockets[1],&r,fds,&count));
    int fd=(int)syscall(SYS_memfd_create,"parent-test",MFD_CLOEXEC|MFD_ALLOW_SEALING);assert(fd>=0);
    assert(!pen_parent_send(sockets[0],&p,&fd,1));assert(pen_parent_receive(sockets[1],&r,fds,&count)==1);
    assert(count==1 && (fcntl(fds[0],F_GETFD)&FD_CLOEXEC));close(fds[0]);
    assert(pen_parent_same(&p,&r));r.generation++;assert(!pen_parent_same(&p,&r));
    p.slot=3;assert(!pen_parent_packet_valid(&p));
    assert(!pen_parent_send(sockets[0],&p,&fd,1));assert(pen_parent_receive(sockets[1],&r,fds,&count)==-1 && !count);
    p=hello();p.session[0]='x';assert(!pen_parent_packet_valid(&p));
    p=hello();p.width=2048;p.height=2048;p.stride=8192;assert(!pen_parent_packet_valid(&p));
    assert(send(sockets[0],"bad",3,MSG_NOSIGNAL)==3);assert(pen_parent_receive(sockets[1],&r,fds,&count)==-1);
    close(fd);close(sockets[0]);assert(pen_parent_receive(sockets[1],&r,fds,&count)==-1);close(sockets[1]);
    return 0;
}

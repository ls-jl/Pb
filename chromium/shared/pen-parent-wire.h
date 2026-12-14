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
#ifndef PEN_PARENT_WIRE_H
#define PEN_PARENT_WIRE_H
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#include <errno.h>

#define PEN_PARENT_MAGIC UINT32_C(0x31534850)
#define PEN_PARENT_VERSION 3
#define PEN_PARENT_SLOTS 3
#define PEN_PARENT_XRGB UINT32_C(0x34325258)
enum pen_parent_kind {PEN_PARENT_HELLO=1,PEN_PARENT_READY=2,PEN_PARENT_FRAME=3,
    PEN_PARENT_PRESENTED=4,PEN_PARENT_RELEASE=5,PEN_PARENT_HIDE=6,PEN_PARENT_DRAINED=7};
struct pen_parent_packet {
    uint32_t magic,version,size,kind,generation,epoch,slot,slots;
    uint32_t width,height,stride,format,rotation,visible;
    uint32_t source_pitch,source_offset;
    uint64_t serial,presented_ns;
    char session[32];
};
#if defined(__cplusplus)
static_assert(sizeof(pen_parent_packet)==112,"parent packet layout");
#else
_Static_assert(sizeof(struct pen_parent_packet)==112,"parent packet layout");
#endif
static inline int pen_parent_packet_valid(const struct pen_parent_packet *p)
{
    if(!p || p->magic!=PEN_PARENT_MAGIC || p->version!=PEN_PARENT_VERSION || p->size!=sizeof(*p) ||
       p->kind<PEN_PARENT_HELLO || p->kind>PEN_PARENT_DRAINED || !p->generation ||
       p->slots!=PEN_PARENT_SLOTS || p->slot>=PEN_PARENT_SLOTS || p->visible>1 ||
       p->width<64 || p->height<64 || p->width>2048 || p->height>2048 ||
       (uint64_t)p->width*p->height>2097152 || p->stride!=p->width*4 ||
       p->format!=PEN_PARENT_XRGB || p->rotation>270 || p->rotation%90 ||
       p->source_pitch>16384 || p->source_offset>32*1024*1024)return 0;
    for(unsigned i=0;i<sizeof(p->session);++i)
        if(!((p->session[i]>='0'&&p->session[i]<='9') || (p->session[i]>='a'&&p->session[i]<='f')))return 0;
    return 1;
}
static inline int pen_parent_same(const struct pen_parent_packet *a,const struct pen_parent_packet *b)
{
    return a->generation==b->generation && !memcmp(a->session,b->session,32) &&
        a->width==b->width && a->height==b->height && a->stride==b->stride &&
        a->format==b->format && a->rotation==b->rotation && a->slots==b->slots;
}
static inline int pen_parent_send(int fd,const struct pen_parent_packet *p,const int *fds,unsigned count)
{
    if(count>PEN_PARENT_SLOTS){errno=EINVAL;return -1;}
    struct iovec iov={(void*)p,sizeof(*p)};
    union {struct cmsghdr align;char bytes[CMSG_SPACE(PEN_PARENT_SLOTS*sizeof(int))];} control;
    memset(&control,0,sizeof(control));
    struct msghdr msg;memset(&msg,0,sizeof(msg));msg.msg_iov=&iov;msg.msg_iovlen=1;
    if(count){msg.msg_control=control.bytes;msg.msg_controllen=CMSG_SPACE(count*sizeof(int));
        struct cmsghdr *c=CMSG_FIRSTHDR(&msg);c->cmsg_level=SOL_SOCKET;c->cmsg_type=SCM_RIGHTS;
        c->cmsg_len=CMSG_LEN(count*sizeof(int));memcpy(CMSG_DATA(c),fds,count*sizeof(int));}
    ssize_t n;do{n=sendmsg(fd,&msg,MSG_NOSIGNAL);}while(n<0&&errno==EINTR);
    if(n==(ssize_t)sizeof(*p))return 0;
    if(n>=0)errno=EPROTO;
    return -1;
}
/* 1 packet, 0 would block, -1 closed/malformed. All unexpected FDs are closed. */
static inline int pen_parent_receive(int fd,struct pen_parent_packet *p,int *fds,unsigned *count)
{
    *count=0;
    struct iovec iov={p,sizeof(*p)};
    union {struct cmsghdr align;char bytes[CMSG_SPACE((PEN_PARENT_SLOTS+1)*sizeof(int))];} control;
    memset(&control,0,sizeof(control));
    struct msghdr msg;memset(&msg,0,sizeof(msg));msg.msg_iov=&iov;msg.msg_iovlen=1;
    msg.msg_control=control.bytes;msg.msg_controllen=sizeof(control.bytes);
    ssize_t n;do{n=recvmsg(fd,&msg,MSG_CMSG_CLOEXEC);}while(n<0&&errno==EINTR);
    if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK))return 0;
    int valid=n==(ssize_t)sizeof(*p) && !(msg.msg_flags&(MSG_TRUNC|MSG_CTRUNC));
    for(struct cmsghdr *c=CMSG_FIRSTHDR(&msg);c;c=CMSG_NXTHDR(&msg,c)) {
        if(c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_RIGHTS || c->cmsg_len<CMSG_LEN(0)) {valid=0;continue;}
        size_t bytes=c->cmsg_len-CMSG_LEN(0);if(bytes%sizeof(int))valid=0;
        for(size_t i=0;i<bytes/sizeof(int);++i){int value;memcpy(&value,(char*)CMSG_DATA(c)+i*sizeof(int),sizeof(value));
            if(*count<PEN_PARENT_SLOTS)fds[(*count)++]=value;else{close(value);valid=0;}}
    }
    if(valid && pen_parent_packet_valid(p))return 1;
    for(unsigned i=0;i<*count;++i)close(fds[i]);
    *count=0;errno=EPROTO;return -1;
}
/* Declare the buffer's native orientation; Wayland applies its inverse. */
static inline int pen_parent_buffer_transform(unsigned rotation)
{
    return rotation>270 || rotation%90 ? -1 : (int)(rotation/90);
}
/* Leave the parent compositor time to render before the same vblank. */
static inline int pen_parent_repaint_window(int upstream,int millihz)
{
    if(millihz<10000 || millihz>240000)return upstream;
    int budget=1000000/millihz-2;
    if(budget<1)budget=1;
    if(budget>14)budget=14;
    return budget>upstream?budget:upstream;
}
#endif

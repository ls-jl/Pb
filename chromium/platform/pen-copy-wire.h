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
/*
 * Private socketpair ABI. FD order is source, private destination; never a
 * filesystem service or a scanout destination. One request may be in flight.
 */
#ifndef PEN_COPY_WIRE_H
#define PEN_COPY_WIRE_H
#include <stdbool.h>
#include <errno.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#define PEN_COPY_MAGIC 0x50435631u
#define PEN_COPY_FORMAT 0x34325241u
#define PEN_COPY_MAX_BYTES (4u*1024*1024)
struct pen_copy_request {
    uint32_t magic,version,width,height,source_pitch,destination_pitch,format,reserved;
    uint64_t sequence;
};
struct pen_copy_reply {uint32_t magic,version;uint64_t sequence;int32_t status;uint32_t reserved;};
_Static_assert(sizeof(struct pen_copy_request)==40 && sizeof(struct pen_copy_reply)==24,"Copy ABI changed");
static inline bool pen_copy_valid(const struct pen_copy_request *r)
{
    return r->magic==PEN_COPY_MAGIC && r->version==1 && r->sequence && !r->reserved && r->format==PEN_COPY_FORMAT &&
        r->width>=16 && r->width<=4096 && r->height>=16 && r->height<=4096 &&
        r->source_pitch>=r->width*4 && r->source_pitch<=65536 && !(r->source_pitch%4) &&
        r->destination_pitch>=r->width*4 && r->destination_pitch<=65536 && !(r->destination_pitch%64) &&
        (uint64_t)r->source_pitch*r->height<=64u*1024*1024 &&
        (uint64_t)r->destination_pitch*r->height<=PEN_COPY_MAX_BYTES;
}
static inline ssize_t pen_copy_send(int socket,const void *bytes,size_t length,const int *fds,unsigned count)
{
    if(count>2)return -1;
    struct iovec iov={.iov_base=(void *)bytes,.iov_len=length};
    union {struct cmsghdr alignment;char bytes[CMSG_SPACE(2*sizeof(int))];} control={0};
    struct msghdr message={.msg_iov=&iov,.msg_iovlen=1};
    if(count){
        message.msg_control=control.bytes;message.msg_controllen=CMSG_SPACE(count*sizeof(int));
        struct cmsghdr *c=CMSG_FIRSTHDR(&message);c->cmsg_level=SOL_SOCKET;c->cmsg_type=SCM_RIGHTS;c->cmsg_len=CMSG_LEN(count*sizeof(int));
        memcpy(CMSG_DATA(c),fds,count*sizeof(int));
    }
    return sendmsg(socket,&message,MSG_NOSIGNAL);
}
static inline ssize_t pen_copy_receive(int socket,void *bytes,size_t length,int *fds,unsigned *count)
{
    struct iovec iov={.iov_base=bytes,.iov_len=length};
    union {struct cmsghdr alignment;char bytes[CMSG_SPACE(4*sizeof(int))];} control={0};
    struct msghdr message={.msg_iov=&iov,.msg_iovlen=1,.msg_control=control.bytes,.msg_controllen=sizeof(control.bytes)};
    *count=0;ssize_t size=recvmsg(socket,&message,MSG_CMSG_CLOEXEC);
    if(size<0)return size;
    bool valid=!(message.msg_flags&(MSG_TRUNC|MSG_CTRUNC));
    for(struct cmsghdr *c=CMSG_FIRSTHDR(&message);c;c=CMSG_NXTHDR(&message,c)){
        if(c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_RIGHTS || c->cmsg_len<CMSG_LEN(0)) {valid=false;continue;}
        size_t n=(c->cmsg_len-CMSG_LEN(0))/sizeof(int);int *values=(void *)CMSG_DATA(c);
        if((c->cmsg_len-CMSG_LEN(0))%sizeof(int))valid=false;
        for(size_t j=0;j<n;++j){if(*count<2)fds[(*count)++]=values[j];else{close(values[j]);valid=false;}}
    }
    if(!valid){for(unsigned j=0;j<*count;++j)close(fds[j]);*count=0;errno=EPROTO;return -1;}
    return size;
}
#endif

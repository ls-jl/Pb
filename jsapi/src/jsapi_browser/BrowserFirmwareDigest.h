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
#pragma once
#include <cerrno>
#include <dlfcn.h>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
namespace browser { namespace ocr {
inline bool VerifyFirmwareDigest(const char* path,const char* digest) {
    if(!path || !digest || std::string(path).find("/oem/YoudaoDictPen/output/libs/")!=0)return false;
    // Reuse the firmware's already-loaded crypto provider with opaque EVP
    // handles. Do not fork a child that the shared host's SIGCHLD handler owns.
    void* crypto=dlopen("libcrypto.so.1.1",RTLD_NOW|RTLD_NOLOAD);
    if(!crypto)return false;
    auto create=reinterpret_cast<void*(*)()>(dlsym(crypto,"EVP_MD_CTX_new"));
    auto destroy=reinterpret_cast<void(*)(void*)>(dlsym(crypto,"EVP_MD_CTX_free"));
    auto sha256=reinterpret_cast<const void*(*)()>(dlsym(crypto,"EVP_sha256"));
    auto init=reinterpret_cast<int(*)(void*,const void*,void*)>(dlsym(crypto,"EVP_DigestInit_ex"));
    auto update=reinterpret_cast<int(*)(void*,const void*,size_t)>(dlsym(crypto,"EVP_DigestUpdate"));
    auto finish=reinterpret_cast<int(*)(void*,unsigned char*,unsigned*)>(dlsym(crypto,"EVP_DigestFinal_ex"));
    if(!create || !destroy || !sha256 || !init || !update || !finish){dlclose(crypto);return false;}
    const int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);struct stat st{};
    bool ok=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) &&
        st.st_size>0 && st.st_size<32*1024*1024;
    void* context=ok?create():nullptr;
    ok=ok && context && init(context,sha256(),nullptr)==1;
    char bytes[16384];off_t total=0;
    while(ok) {
        const auto count=read(fd,bytes,sizeof(bytes));
        if(count<0 && errno==EINTR)continue;
        if(count<0){ok=false;break;}
        if(!count)break;
        total+=count;if(total>st.st_size){ok=false;break;}
        ok=update(context,bytes,static_cast<size_t>(count))==1;
    }
    unsigned char hash[64]{};unsigned size=0;
    ok=ok && total==st.st_size && finish(context,hash,&size)==1 && size==32;
    if(context)destroy(context);
    if(fd>=0)close(fd);
    dlclose(crypto);
    if(!ok)return false;
    std::string text;const char* digits="0123456789abcdef";
    for(unsigned i=0;i<32;++i){text+=digits[hash[i]>>4];text+=digits[hash[i]&15];}
    return text==digest;
}
}}  // namespace browser::ocr

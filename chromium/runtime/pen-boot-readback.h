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
 * Read a bounded FIT directory, not the boot payload. A FIT hash below is
 * an untrusted declaration useful for matching an independently held image.
 * It is never an admission result or a verified kernel digest.
 */
#ifndef PEN_BOOT_READBACK_H
#define PEN_BOOT_READBACK_H
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace pen_boot {
inline constexpr size_t kMaxFitDirectory=64*1024;
inline constexpr uint64_t kMaxBoot=256ULL*1024*1024;
struct FitKernel {
    uint32_t position=0,size=0;
    std::string declared_sha256;
    bool compressed=false;
};
inline constexpr const char* kRequiredSymbols[]={
    "dma_buf_export","dma_buf_put","dma_map_sg_attrs","dma_unmap_sg_attrs",
    "dma_sync_sg_for_cpu","dma_sync_sg_for_device","sg_alloc_table_from_pages",
    "of_find_device_by_node","of_device_alloc","platform_device_unregister",
    "device_add","get_device","put_device"
};
// Only export/version marker names count. Bare kallsyms function names do not
// establish an exported symbol, and a marker does not establish its CRC value.
inline void observeSymbol(std::string_view line,uint32_t& exports,uint32_t& versions){
    const auto first=line.find(' ');
    if(first!=16 || line.substr(0,16).find_first_not_of("0123456789abcdefABCDEF")!=std::string_view::npos ||
        line.size()<=19 || line[18]!=' ')return;
    const auto name=line.substr(19);
    if(name.find_first_of(" \t")!=std::string_view::npos)return;
    for(size_t i=0;i<sizeof(kRequiredSymbols)/sizeof(kRequiredSymbols[0]);++i){
        const auto symbol=std::string_view(kRequiredSymbols[i]);
        if(name.substr(0,10)=="__ksymtab_" && name.substr(10)==symbol)exports|=1u<<i;
        if(name.substr(0,6)=="__crc_" && name.substr(6)==symbol)versions|=1u<<i;
    }
}
inline uint32_t be32(const char* p){
    return uint32_t((unsigned char)p[0])<<24 | uint32_t((unsigned char)p[1])<<16 |
        uint32_t((unsigned char)p[2])<<8 | uint32_t((unsigned char)p[3]);
}
inline bool range(size_t offset,size_t size,size_t width){
    return offset<=width && size<=width-offset;
}
inline bool label(std::string_view name){
    return !name.empty() && name.size()<=96 &&
        name.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#_@.,+-")==
            std::string_view::npos;
}
inline std::string_view cvalue(std::string_view data){
    if(data.empty() || data.back()!='\0')return {};
    data.remove_suffix(1);
    return data.find('\0')==std::string_view::npos?data:std::string_view{};
}
inline FitKernel fitKernel(std::string_view fit,uint64_t partition){
    if(fit.size()<40 || be32(fit.data())!=0xd00dfeed || be32(fit.data()+20)!=17)return {};
    const size_t total=be32(fit.data()+4), so=be32(fit.data()+8), ss=be32(fit.data()+36);
    const size_t to=be32(fit.data()+12), ts=be32(fit.data()+32);
    if(total<40 || total>kMaxFitDirectory || total>fit.size() || total>partition ||
        so<40 || to<40 || (so&3) || !range(so,ss,total) || !range(to,ts,total) ||
        !(so+ss<=to || to+ts<=so))return {};
    const auto strings=fit.substr(to,ts);
    std::vector<std::string_view> names;
    std::map<std::string,std::string_view> props;
    bool root=false, ended=false;
    for(size_t p=so;range(p,4,so+ss);){
        const auto token=be32(fit.data()+p);p+=4;
        if(token==1){
            auto end=fit.find('\0',p);
            if(end==std::string_view::npos || end>=so+ss || names.size()>=12)return {};
            const auto name=fit.substr(p,end-p);
            if(names.empty()){if(root || !name.empty())return {};root=true;}
            else if(!label(name))return {};
            names.push_back(name);p=(end+4)&~size_t(3);
        }else if(token==2){
            if(names.empty())return {};
            names.pop_back();
        }else if(token==3){
            if(names.empty() || !range(p,8,so+ss))return {};
            const auto n=be32(fit.data()+p), q=be32(fit.data()+p+4);p+=8;
            if(!range(p,n,so+ss) || q>=strings.size())return {};
            const auto end=strings.find('\0',q);
            if(end==std::string_view::npos)return {};
            auto key=strings.substr(q,end-q);
            if(names.size()>=2 && names.size()<=4 && (names[1]=="images" || names[1]=="configurations") &&
               (key=="default" || key=="kernel" || key=="type" || key=="arch" || key=="compression" ||
                key=="data-position" || key=="data-size" || key=="data-offset" || key=="data" ||
                key=="algo" || key=="value")){
                std::string path;
                for(const auto part:names){path.append(part);path+='/';}
                path.append(key);
                if(!props.emplace(std::move(path),fit.substr(p,n)).second)return {};
            }
            p=(p+n+3)&~size_t(3);
        }else if(token==9){
            if(!root || !names.empty())return {};
            ended=true;break;
        }else if(token!=4)return {};
    }
    if(!ended)return {};
    auto get=[&](const std::string& key)->std::string_view{
        auto it=props.find(key);return it==props.end()?std::string_view{}:it->second;
    };
    const auto config=cvalue(get("/configurations/default"));
    if(!label(config))return {};
    const auto kernel=cvalue(get("/configurations/"+std::string(config)+"/kernel"));
    if(!label(kernel))return {};
    const auto prefix="/images/"+std::string(kernel)+"/";
    if(cvalue(get(prefix+"arch"))!="arm64" || cvalue(get(prefix+"type"))!="kernel")return {};
    const auto off=get(prefix+"data-position"), len=get(prefix+"data-size");
    if(off.size()!=4 || len.size()!=4 || props.count(prefix+"data-offset") || props.count(prefix+"data"))return {};
    FitKernel result;
    result.position=be32(off.data());result.size=be32(len.data());
    if(result.position<total || !result.size ||
        uint64_t(result.position)+result.size>partition || uint64_t(result.position)+result.size>kMaxBoot)return {};
    const auto compression=cvalue(get(prefix+"compression"));
    if(compression!="none" && compression!="gzip" && compression!="lz4" && compression!="lzma" &&
        compression!="zstd" && compression!="lzo")return {};
    result.compressed=compression!="none";
    for(const auto& prop:props){
        const auto& name=prop.first;
        if(name.compare(0,prefix.size(),prefix) || name.size()<prefix.size()+6 ||
            name.compare(name.size()-5,5,"/algo") || cvalue(prop.second)!="sha256")continue;
        const auto node=std::string_view(name).substr(prefix.size(),name.size()-prefix.size()-5);
        if(!label(node) || node.size()<4 || node.substr(0,4)!="hash")continue;
        const auto bytes=get(name.substr(0,name.size()-4)+"value");
        if(bytes.size()!=32 || !result.declared_sha256.empty())return {};
        static constexpr char hex[]="0123456789abcdef";
        for(unsigned char b:bytes){result.declared_sha256+=hex[b>>4];result.declared_sha256+=hex[b&15];}
    }
    return result.declared_sha256.empty()?FitKernel{}:result;
}
}  // namespace pen_boot
#endif

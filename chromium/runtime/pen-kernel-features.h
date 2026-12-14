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
// Read-only, bounded ARM64 stock-kernel evidence. No module loading or raw memory access.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <elf.h>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

namespace pen::gpu::kernel {
constexpr size_t kMaximumImage = 128 * 1024 * 1024;
enum class Role { Allocator, OwnedGpu };
enum class Abi { V510, V419 };
struct Bytes {
  const unsigned char* data=nullptr;
  size_t size=0;
  bool Range(uint64_t at,uint64_t count) const { return at<=size && count<=size-at; }
  uint32_t U32(size_t at) const {
    if(!Range(at,4))return 0;
    return uint32_t(data[at]) | uint32_t(data[at+1])<<8 | uint32_t(data[at+2])<<16 | uint32_t(data[at+3])<<24;
  }
  uint64_t U64(size_t at) const { return Range(at,8)?uint64_t(U32(at)) | uint64_t(U32(at+4))<<32:0; }
  uint32_t BE32(size_t at) const { return __builtin_bswap32(U32(at)); }
  std::string String(size_t at,size_t limit=256) const {
    if(at>=size)return {};
    const auto* end=static_cast<const unsigned char*>(std::memchr(data+at,0,std::min(limit,size-at)));
    return end?std::string(reinterpret_cast<const char*>(data+at),end-(data+at)):std::string();
  }
};
inline bool Identifier(const std::string& s,bool empty=false) {
  if(s.empty())return empty;
  if(!((s[0]>='A' && s[0]<='Z') || (s[0]>='a' && s[0]<='z') || s[0]=='_'))return false;
  return s.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789")==std::string::npos;
}
inline bool ExtractImage(Bytes boot,Bytes& image,std::string& why) {
  auto fail=[&](const char* reason){why=reason;return false;};
  if(boot.Range(0,64) && boot.U32(56)==0x644d5241) {image=boot;return boot.size<=kMaximumImage;}
  if(!boot.Range(0,40) || boot.BE32(0)!=0xd00dfeed)return fail("kernel-container");
  const uint32_t total=boot.BE32(4),structure=boot.BE32(8),strings=boot.BE32(12);
  const uint32_t ns=boot.BE32(32),nt=boot.BE32(36);
  if(total>1024*1024 || total<40 || !boot.Range(0,total) || structure>total || nt>total-structure ||
      strings>total || ns>total-strings)return fail("kernel-fit-bounds");
  std::vector<std::string> stack;
  std::map<std::string,std::map<std::string,std::string>> nodes;
  size_t at=structure,end=structure+nt;
  bool finished=false;
  while(at<end) {
    if(end-at<4)return fail("kernel-fit-token");
    const uint32_t token=boot.BE32(at);at+=4;
    if(token==1) {
      const auto* zero=static_cast<const unsigned char*>(std::memchr(boot.data+at,0,end-at));
      if(!zero || stack.size()>=8)return fail("kernel-fit-node");
      std::string name(reinterpret_cast<const char*>(boot.data+at),zero-(boot.data+at));
      if(name.find('/')!=std::string::npos || name.size()>128)return fail("kernel-fit-name");
      stack.push_back(name);at=(size_t(zero-boot.data)+4)&~size_t(3);
    } else if(token==2) {
      if(stack.empty())return fail("kernel-fit-stack");
      stack.pop_back();
    } else if(token==3) {
      if(end-at<8 || stack.empty())return fail("kernel-fit-property");
      uint32_t length=boot.BE32(at),offset=boot.BE32(at+4);at+=8;
      if(offset>=ns || length>end-at)return fail("kernel-fit-property-bounds");
      std::string name=Bytes{boot.data+strings,ns}.String(offset);
      if(name.empty())return fail("kernel-fit-property-name");
      std::string path;
      for(const auto& part:stack){if(!path.empty() || !part.empty())path+='/';path+=part;}
      auto& properties=nodes[path];
      if(properties.count(name))return fail("kernel-fit-duplicate");
      properties[name]=std::string(reinterpret_cast<const char*>(boot.data+at),length);
      at=(at+length+3)&~size_t(3);
    } else if(token==4)continue;
    else if(token==9 && stack.empty()){finished=true;break;}
    else return fail("kernel-fit-token");
  }
  if(!finished)return fail("kernel-fit-incomplete");
  unsigned found=0;
  for(const auto& node:nodes) {
    const auto& p=node.second;
    auto type=p.find("type");
    if(type==p.end() || type->second!=std::string("kernel\0",7))continue;
    if(++found!=1)return fail("kernel-fit-ambiguous");
    auto compression=p.find("compression"),length=p.find("data-size");
    if(compression==p.end() || compression->second!=std::string("none\0",5) || length==p.end())
      return fail("kernel-fit-compression");
    const auto number=[](const std::string& value,uint64_t& out){
      if(value.size()!=4 && value.size()!=8)return false;
      out=0;for(unsigned char ch:value)out=(out<<8)|ch;return true;
    };
    uint64_t size=0,position=0;
    auto direct=p.find("data-position"),offset=p.find("data-offset");
    if(!number(length->second,size) || !size || size>kMaximumImage)return fail("kernel-fit-size");
    if(direct!=p.end()) {if(!number(direct->second,position))return fail("kernel-fit-position");}
    else {
      if(offset==p.end() || !number(offset->second,position) || position>UINT64_MAX-((uint64_t(total)+3)&~UINT64_C(3)))
        return fail("kernel-fit-offset");
      position+=(uint64_t(total)+3)&~UINT64_C(3);
    }
    if(!boot.Range(position,size))return fail("kernel-fit-payload");
    image={boot.data+position,static_cast<size_t>(size)};
  }
  if(found!=1 || !image.Range(0,64) || image.U32(56)!=0x644d5241)return fail("kernel-image");
  return true;
}

struct ModuleRequirements {std::set<std::string> imports,exports;};
inline bool ReadModule(Bytes file,ModuleRequirements& result,std::string& why,Abi abi=Abi::V510) {
  auto fail=[&](const char* reason){why=reason;return false;};
  Elf64_Ehdr eh{};
  if(!file.Range(0,sizeof(eh)))return fail("module-elf");
  std::memcpy(&eh,file.data,sizeof(eh));
  if(std::memcmp(eh.e_ident,ELFMAG,SELFMAG) || eh.e_ident[EI_CLASS]!=ELFCLASS64 ||
      eh.e_ident[EI_DATA]!=ELFDATA2LSB || eh.e_machine!=EM_AARCH64 || eh.e_type!=ET_REL ||
      !eh.e_shnum || eh.e_shnum>512 || eh.e_shentsize!=sizeof(Elf64_Shdr) ||
      eh.e_shstrndx>=eh.e_shnum || !file.Range(eh.e_shoff,uint64_t(eh.e_shnum)*sizeof(Elf64_Shdr)))return fail("module-elf-layout");
  std::vector<Elf64_Shdr> sections(eh.e_shnum);
  std::memcpy(sections.data(),file.data+eh.e_shoff,sections.size()*sizeof(Elf64_Shdr));
  auto view=[&](const Elf64_Shdr& sh){return file.Range(sh.sh_offset,sh.sh_size)?Bytes{file.data+sh.sh_offset,static_cast<size_t>(sh.sh_size)}:Bytes{};};
  const Bytes names=view(sections[eh.e_shstrndx]);
  bool metadata=false,symbols=false,scaffold=false;
  for(const auto& sh:sections) {
    const auto name=names.String(sh.sh_name);
    if(name=="__versions")return fail("module-versioned-abi-unsupported");
    if(name==".gnu.linkonce.this_module")scaffold=sh.sh_size==(abi==Abi::V419?896:640);
    if(name==".modinfo") {
      const Bytes info=view(sh);
      const std::string required=abi==Abi::V419?"vermagic=4.19.161 SMP mod_unload aarch64":
          "vermagic=5.10.160 SMP mod_unload aarch64";
      for(size_t at=0;at<info.size;) {
        auto entry=info.String(at,info.size-at);
        if(entry==required)metadata=true;
        at+=entry.size()+1;
      }
    }
    if(sh.sh_type!=SHT_SYMTAB)continue;
    if(symbols || sh.sh_link>=sections.size() || sh.sh_entsize!=sizeof(Elf64_Sym) || sh.sh_size%sizeof(Elf64_Sym))return fail("module-symbols");
    symbols=true;
    const Bytes table=view(sh),strings=view(sections[sh.sh_link]);
    if(!table.data || !strings.data)return fail("module-symbol-bounds");
    for(size_t at=0;at<table.size;at+=sizeof(Elf64_Sym)) {
      Elf64_Sym symbol{};std::memcpy(&symbol,table.data+at,sizeof(symbol));
      if(symbol.st_shndx<sections.size() && symbol.st_shndx!=SHN_UNDEF) {
        const auto section=names.String(sections[symbol.st_shndx].sh_name);
        const auto n=strings.String(symbol.st_name);
        if((section=="__ksymtab" || section=="__ksymtab_gpl") && n.rfind("__ksymtab_",0)==0 &&
            Identifier(n.substr(10)))result.exports.insert(n.substr(10));
      }
      if(symbol.st_shndx!=SHN_UNDEF || ELF64_ST_BIND(symbol.st_info)!=STB_GLOBAL)continue;
      const auto n=strings.String(symbol.st_name);
      if(!Identifier(n))return fail("module-import-name");
      result.imports.insert(n);
    }
  }
  return metadata && symbols && scaffold && !result.imports.empty()?true:fail("module-abi");
}

class Evidence {
 public:
  bool Parse(Bytes image,const std::string& kallsyms,const std::string& notes,std::string& why,Abi abi=Abi::V510) {
    image_=image;exports_.clear();symbols_.clear();
    abi_=abi;
    const size_t recordSize=abi==Abi::V419?8:12;
    auto fail=[&](const char* reason){why=reason;return false;};
    if(!image.Range(0,64) || image.U32(56)!=0x644d5241 || image.size>kMaximumImage ||
        image.U64(16)<image.size || image.U64(16)>kMaximumImage || (image.U64(24)&1))return fail("kernel-image-abi");
    std::set<std::string> ambiguous;
    std::istringstream rows(kallsyms);std::string row;
    while(std::getline(rows,row)) {
      std::istringstream fields(row);std::string address,type,name,extra;
      if(!(fields>>address>>type>>name) || fields>>extra || (type!="T" && type!="t") ||
          address.size()!=16 || !Identifier(name))continue;
      if(address.find_first_not_of("0123456789abcdefABCDEF")!=std::string::npos)continue;
      uint64_t at=0;for(char ch:address)at=(at<<4)|uint64_t(ch<='9'?ch-'0':(ch|32)-'a'+10);
      if(!at)continue;
      auto inserted=symbols_.emplace(name,at);
      if(!inserted.second && inserted.first->second!=at)ambiguous.insert(name);
    }
    for(const auto& name:ambiguous)symbols_.erase(name);
    if(symbols_.size()<64)return fail("kernel-live-symbols");
    std::map<size_t,std::string> strings;
    for(size_t at=1;at<image.size;) {
      if(image.data[at-1] || !((image.data[at]>='A' && image.data[at]<='Z') ||
          (image.data[at]>='a' && image.data[at]<='z') || image.data[at]=='_')){++at;continue;}
      const auto name=image.String(at);
      if(Identifier(name) && symbols_.count(name))strings.emplace(at,name);
      at+=name.empty()?1:name.size()+1;
    }
    struct Export {std::string name,space;uint64_t target;};
    const auto record=[&](size_t at,Export& out){
      if(at<64 || at%4 || !image.Range(at,recordSize))return false;
      int64_t location=int64_t(at+4)+int32_t(image.U32(at+4));
      int64_t target=int64_t(at)+int32_t(image.U32(at));
      if(location<0 || target<64 || uint64_t(target)>=image.U64(16))return false;
      auto name=image.String(static_cast<size_t>(location));
      std::string ns;
      if(recordSize==12) {
        int64_t space=int64_t(at+8)+int32_t(image.U32(at+8));
        if(space<0 || uint64_t(space)>=image.size)return false;
        ns=image.String(static_cast<size_t>(space));
        if(!Identifier(ns,true) || (ns.empty() && image.data[space]))return false;
      }
      if(!Identifier(name))return false;
      out={name,ns,uint64_t(target)};return true;
    };
    std::map<uint64_t,std::map<size_t,Export>> bases;
    for(size_t at=64;image.Range(at,recordSize);at+=4) {
      int64_t location=int64_t(at+4)+int32_t(image.U32(at+4));
      if(location<0)continue;
      auto name=strings.find(static_cast<size_t>(location));
      if(name==strings.end())continue;
      Export item;
      if(!record(at,item))continue;
      uint64_t address=symbols_.at(name->second);
      if(address<item.target)continue;
      uint64_t base=address-item.target;
      if(base>=UINT64_C(0xffff000000000000) && !(base&4095))bases[base].emplace(at,item);
    }
    unsigned qualified=0;
    for(const auto& base:bases) {
      std::set<std::string> names;
      for(const auto& row:base.second)names.insert(row.second.name);
      if(names.size()>=16){base_=base.first;++qualified;}
    }
    if(qualified!=1)return fail("kernel-live-anchor-mismatch");
    // Only complete, sorted export tables anchored to this running kernel can
    // authorize imports. kallsyms intentionally omits some exported data names.
    std::set<size_t> seen;
    for(const auto& anchor:bases.at(base_)) {
      if(seen.count(anchor.first))continue;
      size_t first=anchor.first;
      Export previous=anchor.second,candidate;
      while(first>=64+recordSize && record(first-recordSize,candidate) && candidate.name<previous.name) {
        first-=recordSize;previous=candidate;
      }
      std::vector<std::pair<size_t,Export>> rows;
      std::string last;
      for(size_t at=first;record(at,candidate) && (last.empty() || candidate.name>last);at+=recordSize) {
        auto live=symbols_.find(candidate.name);
        if(live!=symbols_.end() && live->second!=base_+candidate.target)return fail("kernel-export-address");
        rows.emplace_back(at,candidate);last=candidate.name;
      }
      if(rows.size()<64)continue;
      for(const auto& row:rows) {
        if(!exports_.emplace(row.second.name,row.second.space).second)return fail("kernel-export-ambiguous");
        seen.insert(row.first);
      }
    }
    if(exports_.size()<64)return fail("kernel-export-table");
    for(const auto& anchor:bases.at(base_))if(!seen.count(anchor.first))return fail("kernel-export-anchor");
    if(abi==Abi::V419 && notes.empty())return fail("kernel-note-missing");
    if(!notes.empty()) {
      if(notes.size()>4096)return fail("kernel-note-size");
      const auto* first=std::search(image.data,image.data+image.size,notes.begin(),notes.end(),
          [](unsigned char a,char b){return a==static_cast<unsigned char>(b);});
      if(first==image.data+image.size || std::search(first+1,image.data+image.size,notes.begin(),notes.end(),
          [](unsigned char a,char b){return a==static_cast<unsigned char>(b);})!=image.data+image.size)return fail("kernel-note-mismatch");
    }
    return true;
  }
  bool Imports(const ModuleRequirements& module,std::string& why,const std::set<std::string>& providers={}) const {
    for(const auto& symbol:module.imports) {
      if(providers.count(symbol))continue;
      const auto found=exports_.find(symbol);
      if(found==exports_.end()){why="kernel-missing-export:"+symbol;return false;}
      if(!found->second.empty()){why="kernel-export-namespace:"+symbol;return false;}
    }
    return true;
  }
  bool Word(const char* function,size_t offset,uint32_t expected,std::string& why) const {
    auto found=symbols_.find(function);
    if(found==symbols_.end() || found->second<base_ || !image_.Range(found->second-base_,offset+4) ||
        image_.U32(found->second-base_+offset)!=expected){why=std::string("kernel-fragment:")+function;return false;}
    return true;
  }
  bool Call(const char* function,size_t offset,const char* target,std::string& why) const {
    auto source=symbols_.find(function),destination=symbols_.find(target);
    if(source==symbols_.end() || destination==symbols_.end() || source->second<base_ ||
        !image_.Range(source->second-base_,offset+4)){why="kernel-call-symbol";return false;}
    uint32_t word=image_.U32(source->second-base_+offset);
    int64_t displacement=int64_t(word&0x03ffffff)<<2;
    if(displacement&(INT64_C(1)<<27))displacement-=INT64_C(1)<<28;
    if((word&0xfc000000)!=0x94000000 || uint64_t(int64_t(source->second+offset)+displacement)!=destination->second){why=std::string("kernel-call:")+function;return false;}
    return true;
  }
  bool Has(const char* symbol) const {return symbols_.count(symbol);}
  size_t ExportCount() const {return exports_.size();}
  bool Check(Role role,std::string& why) const;
 private:
  Abi abi_=Abi::V510;
  Bytes image_{};
  uint64_t base_=0;
  std::map<std::string,uint64_t> symbols_;
  std::map<std::string,std::string> exports_;
};

// Field-access instructions from the reviewed vendor GPL kernel, not whole-Image pins.
inline bool Evidence::Check(Role role,std::string& why) const {
  struct Check {const char* function;unsigned offset;uint32_t instruction;};
  if(abi_==Abi::V419) {
    if(role!=Role::Allocator){why="kernel-owned-gpu-abi-unsupported";return false;}
    if(Has("dma_heap_add")){why="kernel-heap-core-present";return false;}
#include "pen-kernel-419-features.inc"
    return true;
  }
  static constexpr Check common[]={{"__mutex_init",0,0xf900001f},{"__mutex_init",4,0x91004001},
    {"__mutex_init",8,0xf9000801},{"__mutex_init",12,0xb900081f},{"__mutex_init",16,0xb9000c1f},
    {"__mutex_init",20,0xf9000c01},{"__mutex_init",24,0xd65f03c0}};
  for(const auto& c:common)if(!Word(c.function,c.offset,c.instruction,why))return false;
  if(role==Role::Allocator) {
    if(Has("dma_heap_add")){why="kernel-heap-core-present";return false;}
    static constexpr Check heap[]={
      {"dma_buf_export",0x9c,0xf9004660},{"dma_buf_export",0xa4,0xf9001260},{"dma_buf_export",0x118,0xf9004a74},
      {"dma_buf_mmap",0x1c,0xf9401003},{"dma_buf_mmap",0x24,0xf9403063},
      {"dma_buf_mmap",0x90,0xf9405036},{"dma_buf_mmap",0x94,0xa9098c22},
      {"dma_buf_begin_cpu_access",0x1c,0xf9402042},{"dma_buf_end_cpu_access",4,0xf9402842},
      {"dma_buf_begin_cpu_access_partial",0x1c,0xf9402484},{"dma_buf_end_cpu_access_partial",4,0xf9402c84},
      {"dma_buf_vmap",0x1c,0xf9403400},{"dma_buf_vunmap",0x5c,0xf9403802}};
    for(const auto& c:heap)if(!Word(c.function,c.offset,c.instruction,why))return false;
    return true;
  }
  static constexpr Check platform[]={
    {"platform_match",12,0xd1004017},{"platform_device_alloc",28,0x910ce400},
    {"platform_device_alloc",68,0x91004260},{"platform_get_resource",36,0x8b041860},
    {"platform_device_alloc",136,0x910be260},{"platform_match",32,0xf94196e0},
    {"dev_bus_name",0,0xf9403001},{"dev_driver_string",0,0xf9403401},
    {"__device_driver_lock",40,0x91020260},{"device_match_of_node",0,0xf9414400},
    {"platform_device_alloc",120,0xf9412a60},{"platform_device_alloc",104,0xf9412e60},
    {"device_driver_attach",24,0xf9402021},{"kobject_get",20,0x9100e000},
    {"platform_get_resource",40,0xf9400c03},{"kobject_uevent_env",1432,0x3940f280},
    {"kobject_uevent_env",1436,0x37200120}};
  for(const auto& c:platform)if(!Word(c.function,c.offset,c.instruction,why))return false;
#include "pen-kernel-sync-features.inc"
  return true;
}
}  // namespace pen::gpu::kernel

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
// Exact measured Falcon ELF SONAME/RUNPATH transform. Code, data and symbol
// identity are preserved; no library exclusion or guessed rewrite is admitted.
#ifndef PEN_UPDATE_ELF_H_
#define PEN_UPDATE_ELF_H_
#include "pen-update-bridge.h"
#include <algorithm>
#include <vector>
#include <string_view>

namespace pen_update_bridge {
class ElfImage {
 public:
  struct Section {
    std::string name;
    uint64_t type,flags,address,offset,size,link,alignment,entry;
  };
  explicit ElfImage(const std::string& bytes);
  ~ElfImage();
  uint64_t Number(uint64_t offset,unsigned count) const {
    Need(count<=8&&offset<=bytes_.size()&&count<=bytes_.size()-offset,"update_elf_bounds");
    uint64_t result=0;
    for(unsigned i=0;i<count;++i)result|=uint64_t(static_cast<unsigned char>(bytes_.at(size_t(offset+i))))<<(8*i);
    return result;
  }
  std::string Text(uint64_t offset,uint64_t length) const {
    Need(offset<=bytes_.size()&&length<=bytes_.size()-offset,"update_elf_bounds");
    return std::string(bytes_.substr(size_t(offset),size_t(length)));
  }
  std::string String(const Section& section,uint64_t offset) const {
    Need(offset<section.size,"update_elf_string");
    Need(section.offset<=bytes_.size()&&section.size<=bytes_.size()-section.offset,"update_elf_bounds");
    auto text=bytes_.substr(size_t(section.offset+offset),size_t(section.size-offset));auto end=text.find('\0');
    Need(end!=text.npos&&end<=4096,"update_elf_string");return std::string(text.substr(0,end));
  }
  const Section& At(const std::string& name) const {
    auto found=names_.find(name);Need(found!=names_.end(),"update_elf_section");return sections_.at(found->second);
  }
  const Section& Index(uint64_t index) const {
    Need(index<sections_.size(),"update_elf_section");return sections_.at(size_t(index));
  }
  std::string Symbol(const Section& section,uint64_t index_in_section) const {
    Need(section.entry==24&&section.size%24==0&&section.size<=16*1024*1024,"update_elf_symbols");
    const auto& strings=Index(section.link);
    Need(index_in_section<section.size/24,"update_elf_symbol_index");
    const auto at=section.offset+index_in_section*24;
      const auto index=Number(at+6,2);auto value=Number(at+8,8);
      std::string owner=std::to_string(index);
      if(index&&index<0xff00) {
        const auto& target=Index(index);owner=target.name;
        if((Number(at+4,1)&15)==3) {Need(value>=target.address,"update_elf_symbol_address");value-=target.address;}
      }
      return String(strings,Number(at,4))+"\n"+owner+"\n"+
          std::to_string(Number(at+4,1))+"\n"+std::to_string(Number(at+5,1))+"\n"+
          std::to_string(value)+"\n"+std::to_string(Number(at+16,8));
  }
  std::vector<std::pair<uint64_t,uint64_t>> Dynamic(const std::string& soname,const std::string& directory) const {
    const auto& section=At(".dynamic");const auto& strings=At(".dynstr");
    Need(section.entry==16&&section.size%16==0&&section.size<=65536,"update_elf_dynamic");
    std::vector<std::pair<uint64_t,uint64_t>> result;unsigned paths=0,names=0;bool ended=false;
    for(uint64_t at=section.offset;at<section.offset+section.size;at+=16) {
      auto tag=Number(at,8),value=Number(at+8,8);
      if(tag==29) {Need(!directory.empty()&&String(strings,value)==directory+"/"&&++paths==1,"update_elf_runpath");continue;}
      if(tag==14) {Need(String(strings,value)==soname&&++names==1,"update_elf_soname");value=0;}
      else if(tag==4||tag==5) {Need(value==At(tag==4?".hash":".dynstr").address,"update_elf_loader_address");value=0;}
      else if(tag==10) {Need(value==strings.size,"update_elf_string_size");value=0;}
      result.emplace_back(tag,value);
      if(!tag){ended=true;break;}
    }
    Need(ended&&names==1&&paths==(directory.empty()?0u:1u),"update_elf_dynamic");return result;
  }
  const std::map<std::string,size_t>& names() const{return names_;}
 private:
  std::string_view bytes_;
  std::vector<Section> sections_;
  std::map<std::string,size_t> names_;
};
inline ElfImage::ElfImage(const std::string& bytes):bytes_(bytes) {
  Need(bytes.size()>=64&&bytes.size()<=128*1024*1024&&bytes.substr(0,7)==std::string("\177ELF\2\1\1",7)&&
      Number(18,2)==183&&(Number(16,2)==2||Number(16,2)==3)&&Number(58,2)==64,"update_elf_identity");
  const auto table=Number(40,8),count=Number(60,2),strings=Number(62,2);
  Need(count>0&&count<4096&&strings<count&&table<=bytes.size()&&count*64<=bytes.size()-table,"update_elf_sections");
  for(uint64_t i=0;i<count;++i) {
    const auto at=table+i*64;
    Section s{{},Number(at+4,4),Number(at+8,8),Number(at+16,8),Number(at+24,8),
        Number(at+32,8),Number(at+40,4),Number(at+48,8),Number(at+56,8)};
    if(s.type!=8)Need(s.offset<=bytes.size()&&s.size<=bytes.size()-s.offset,"update_elf_bounds");
    sections_.push_back(s);
  }
  for(uint64_t i=0;i<count;++i) {
    auto name=String(Index(strings),Number(table+i*64,4));sections_.at(size_t(i)).name=name;
    Need(names_.emplace(name,size_t(i)).second,"update_elf_duplicate_section");
  }
}
inline ElfImage::~ElfImage()=default;
inline bool InstalledJsapiMatches(const std::string& original,const std::string& installed,
    const std::string& name,const std::string& directory) {
  try {
    ElfImage a(original),b(installed);
    for(auto field:{std::pair<unsigned,unsigned>{16,2},{18,2},{24,8},{48,4}})
      Need(a.Number(field.first,field.second)==b.Number(field.first,field.second),"update_elf_header_change");
    Need(a.names().size()==b.names().size(),"update_elf_section_change");
    const auto& left=a.At(".dynstr");const auto& right=b.At(".dynstr");
    Need(b.Text(right.offset,right.size)==a.Text(left.offset,left.size)+directory+std::string("/\0",2)+name+'\0',"update_elf_string_change");
    Need(a.Dynamic("libjsapi_browser.so",{})==b.Dynamic(name,directory),"update_elf_loader_change");
    for(const auto& entry:a.names()) {
      const auto& x=a.At(entry.first);const auto& y=b.At(entry.first);
      Need(x.type==y.type&&x.flags==y.flags&&x.entry==y.entry&&
          (entry.first==".dynstr"?(x.alignment==1&&y.alignment==8):x.alignment==y.alignment),"update_elf_section_change");
      if(entry.first!=".hash"&&entry.first!=".dynstr"&&entry.first!=".dynamic")Need(x.address==y.address,"update_elf_address_change");
      if(entry.first==".dynsym"||entry.first==".symtab") {
        Need(x.size==y.size&&x.entry==24&&x.size%24==0,"update_elf_symbols");
        for(uint64_t index=0;index<x.size/24;++index)Need(a.Symbol(x,index)==b.Symbol(y,index),"update_elf_symbol_change");
      }
      else if(entry.first!=".dynstr"&&entry.first!=".dynamic") {
        Need(x.size==y.size,"update_elf_data_change");
        if(x.type!=8)Need(a.Text(x.offset,x.size)==b.Text(y.offset,y.size),"update_elf_data_change");
      }
    }
    return true;
  }catch(...){return false;}
}
} // namespace pen_update_bridge
#endif

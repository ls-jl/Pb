// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "../runtime/pen-kernel-features.h"
#include <fstream>
#include <iostream>
#include <iterator>

static std::string read(const char* path) {
  std::ifstream file(path,std::ios::binary);
  if(!file)throw std::runtime_error("fixture input missing");
  return {std::istreambuf_iterator<char>(file),std::istreambuf_iterator<char>()};
}
int main(int argc,char** argv) {
  using namespace pen::gpu::kernel;
  if(argc<4 || argc>10)return 2;
  const auto bytes=read(argv[1]),symbols=read(argv[2]);
  std::string reason;
  Bytes image{};
  if(!ExtractImage({reinterpret_cast<const unsigned char*>(bytes.data()),bytes.size()},image,reason)) {
    std::cerr<<reason<<'\n';return 1;
  }
  Evidence evidence;
  const auto notes=argc>=6?read(argv[5]):std::string();
  const std::string mode=argv[3];
  const auto abi=mode.find("419")!=std::string::npos?Abi::V419:Abi::V510;
  if(!evidence.Parse(image,symbols,notes,reason,abi) ||
      !evidence.Check(mode.rfind("allocator",0)==0?Role::Allocator:Role::OwnedGpu,reason)) {
    std::cerr<<reason<<'\n';return 1;
  }
  if(argc>=5) {
    std::set<std::string> providers;
    for(int index=6;index<argc;++index) {
      const auto bytes=read(argv[index]);ModuleRequirements module;
      if(!ReadModule({reinterpret_cast<const unsigned char*>(bytes.data()),bytes.size()},module,reason,abi) ||
          !evidence.Imports(module,reason,providers)) {std::cerr<<reason<<'\n';return 1;}
      providers.insert(module.exports.begin(),module.exports.end());
    }
    const auto module=read(argv[4]);ModuleRequirements imports;
    if(!ReadModule({reinterpret_cast<const unsigned char*>(module.data()),module.size()},imports,reason,abi) ||
        !evidence.Imports(imports,reason,providers)) {std::cerr<<reason<<'\n';return 1;}
  }
  std::cout<<"matched exports="<<evidence.ExportCount()<<'\n';
}

// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Actual Library loader is injected; platform dynamic loading is the boundary.
#include <cassert>
#include <cstring>
#include <initializer_list>
#include <utility>
#include "pen_mpp_encoder.h"

static uint32_t library_abi;
static bool omit_rates=false,load_success=true;
static unsigned other_calls;
extern "C" {
uint32_t pen_mpp_encoder_abi_version() {return library_abi;}
PenMppEncoder* pen_mpp_encoder_create(const PenEncodeConfig*) {++other_calls;return nullptr;}
size_t pen_mpp_encoder_capacity(const PenMppEncoder*) {++other_calls;return 0;}
PenEncodeStatus pen_mpp_encoder_encode(PenMppEncoder*,const PenEncodeInput*,void*,size_t,PenEncodeOutput*) {
  ++other_calls;return PEN_ENCODE_FAILED;
}
PenEncodeStatus pen_mpp_encoder_rates(PenMppEncoder*,const PenEncodeConfig*) {++other_calls;return PEN_ENCODE_FAILED;}
const char* pen_mpp_encoder_error(const PenMppEncoder*) {++other_calls;return "fixture";}
void pen_mpp_encoder_destroy(PenMppEncoder*) {++other_calls;}
}
namespace base {
struct FilePath {
  bool absolute=true,parent=false;
  bool IsAbsolute() const {return absolute;}
  bool ReferencesParent() const {return parent;}
};
struct NativeLibraryLoadError {};
bool LoadNativeLibrary(const FilePath&,NativeLibraryLoadError*) {return load_success;}
struct ScopedNativeLibrary {
  bool valid=false;
  ScopedNativeLibrary()=default;
  explicit ScopedNativeLibrary(bool value):valid(value) {}
  bool is_valid() const {return valid;}
  void* GetFunctionPointer(const char* name) {
    if(omit_rates && !std::strcmp(name,"pen_mpp_encoder_rates"))return nullptr;
#define SYMBOL(suffix) if(!std::strcmp(name,"pen_mpp_encoder_" #suffix))return reinterpret_cast<void*>(&pen_mpp_encoder_##suffix);
    SYMBOL(abi_version) SYMBOL(create) SYMBOL(capacity) SYMBOL(encode)
    SYMBOL(rates) SYMBOL(error) SYMBOL(destroy)
#undef SYMBOL
    assert(false);return nullptr;
  }
};
}
PRODUCTION_LIBRARY
int main() {
  for(uint32_t version:{0u,1u,2u,3u}) {
    library_abi=version;Library library;
    assert(library.Open({})==(version==2));
    assert(library.handle.is_valid()==(version==2));
  }
  library_abi=2;
  {omit_rates=true;Library library;assert(!library.Open({}) && !library.handle.is_valid());
    omit_rates=false;assert(library.Open({}) && library.handle.is_valid());}
  {load_success=false;Library library;assert(!library.Open({}));load_success=true;}
  {Library library;assert(!library.Open({false,false}) && !library.Open({true,true}));}
  assert(!other_calls);
}

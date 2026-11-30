// SPDX-License-Identifier: BSD-3-Clause
// Keep Chromium's pinned libc++ inside this test DSO. The sanitized host
// harness uses libstdc++; only opaque iterator handles cross the C boundary.
#include <unicode/ubrk.h>
#include <unicode/udata.h>

extern "C" bool PenTestInstallIcuData(const void* bytes) {
  UErrorCode error=U_ZERO_ERROR;
  udata_setCommonData(bytes,&error);
  return U_SUCCESS(error);
}
extern "C" void* PenTestOpenGraphemes(const char16_t* text,int32_t length) {
  UErrorCode error=U_ZERO_ERROR;
  auto* iter=ubrk_open(UBRK_CHARACTER,"root",text,length,&error);
  if (U_SUCCESS(error)) return iter;
  ubrk_close(iter);
  return nullptr;
}
extern "C" void PenTestCloseGraphemes(void* iter) {
  ubrk_close(static_cast<UBreakIterator*>(iter));
}
extern "C" int32_t PenTestNextGrapheme(void* iter) {
  return ubrk_next(static_cast<UBreakIterator*>(iter));
}

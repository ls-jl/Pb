// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_DINO_H_
#define PEN_BROWSER_DINO_H_
#include <string>
#include <string_view>
namespace pen {
// Uses the pinned Chromium offline runner, sprites and sounds, inlined by GRIT.
std::string DinoPage(bool english,bool offline,int top,int side,std::string_view owner={});
inline constexpr char kDinoCsp[]=
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data:; media-src data:; base-uri 'none'; form-action 'none'";
}  // namespace pen
#endif

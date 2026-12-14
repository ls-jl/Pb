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
// Production policy, file validation, geometry and contact state, not hardware.
#include "pen_keyboard_edge_contacts.h"
#include "pen_local_keyboard_layout.h"
#include "pen_local_keyboard_surface.h"
#include "pen-keyboard-region.h"
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <string>

int main() {
  static_assert(sizeof(pen_keyboard_region)==64);
  constexpr char session[]="0123456789abcdef0123456789abcdef";
  pen_keyboard_region r={PEN_KEYBOARD_REGION_MAGIC,1,280,936,449,936,3,{}};
  memcpy(r.session,session,32);
  assert(pen_keyboard_region_valid(&r,session,3,280,936));
  assert(pen_keyboard_region_contains(&r,279,500));
  assert(!pen_keyboard_region_contains(&r,279,448));
  assert(!pen_keyboard_region_contains(&r,280,500));
  assert(!pen_keyboard_region_valid(&r,session,4,280,936));
  assert(!pen_keyboard_region_valid(&r,"ffffffffffffffffffffffffffffffff",3,280,936));
  assert(!pen_keyboard_region_valid(&r,session,3,266,960));
  auto changed=r;changed.top=changed.bottom=0;
  assert(!pen_keyboard_region_valid(&changed,session,3,280,936));
  changed=r;changed.bottom=937;
  assert(!pen_keyboard_region_valid(&changed,session,3,280,936));
  char temporary[]="/tmp/keyboard-edge-policy-XXXXXX";
  char* directory=mkdtemp(temporary);assert(directory);
  const auto path=std::string(directory)+"/region";
  int fd=open(path.c_str(),O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC,0600);assert(fd>=0);
  assert(write(fd,&r,sizeof(r))==sizeof(r));close(fd);
  pen_keyboard_region actual={};
  assert(pen_keyboard_region_read(path.c_str(),&actual,session,3,280,936));
  assert(!pen_keyboard_region_read(path.c_str(),&actual,session,2,280,936));
  assert(!chmod(path.c_str(),0644));
  assert(!pen_keyboard_region_read(path.c_str(),&actual,session,3,280,936));
  assert(!chmod(path.c_str(),0600));
  fd=open(path.c_str(),O_WRONLY|O_APPEND);assert(fd>=0);assert(write(fd,"x",1)==1);close(fd);
  assert(!pen_keyboard_region_read(path.c_str(),&actual,session,3,280,936));
  const auto link=std::string(directory)+"/link";
  assert(!symlink(path.c_str(),link.c_str()));
  assert(!pen_keyboard_region_read(link.c_str(),&actual,session,3,280,936));
  assert(!unlink(link.c_str()));assert(!unlink(path.c_str()));assert(!rmdir(directory));

  using Edge=pen::KeyboardEdgeContacts;
  using Event=Edge::Event;
  Edge edge;
  const auto feed=[&](Event event,int id,int x,int y,std::string_view target="target-a",bool over=true) {
    return edge.Feed(event,id,x,y,280,21,target,over);
  };
  assert(!feed(Event::kDown,1,270,550));
  assert(edge.protected_group());
  assert(!feed(Event::kUp,1,270,550));
  assert(!edge.active());
  assert(!feed(Event::kDown,2,270,550));
  assert(feed(Event::kMove,2,250,550));
  assert(feed(Event::kUp,2,250,550));
  assert(!feed(Event::kDown,3,270,550));
  assert(feed(Event::kUp,3,270,550,"",false));
  assert(!feed(Event::kDown,4,270,550));
  assert(feed(Event::kUp,4,270,550,"target-b"));
  assert(!feed(Event::kDown,5,270,550));
  assert(feed(Event::kDown,6,50,550));
  assert(feed(Event::kUp,5,270,550));
  assert(feed(Event::kUp,6,50,550));
  assert(!edge.active());
  assert(feed(Event::kDown,7,270,100,"",false));
  assert(feed(Event::kUp,7,270,100,"",false));
  assert(!feed(Event::kDown,8,270,550));
  assert(feed(Event::kMove,8,INT_MAX,INT_MIN));
  assert(feed(Event::kCancel,8,0,0));
  assert(!edge.active());
  // An ordinary page group keeps its existing multi-touch semantics.
  assert(!feed(Event::kDown,9,120,100,"",false));
  assert(!feed(Event::kDown,10,270,100,"",false));
  assert(!feed(Event::kUp,9,120,100,"",false));
  assert(!feed(Event::kUp,10,270,100,"",false));
  assert(!edge.active());
  for(int w:{266,280,568}) {
    const int h=w==266?960:w==280?936:1210;
    const auto surface=pen::LocalKeyboardPresentation(w,h,false,true,w==568);
    for(int inset:{0,21,33,65})for(bool ready:{false,true}) {
      const int content=pen::LocalKeyboardContentRightInset(w,h,true,ready,inset);
      assert(content==(ready?0:inset));
      const auto g=pen::LocalKeyboardBounds(w,h,0,0,true,false,false,w==568,surface.y,content);
      assert(g.overlay.width==w-content);
      for(const auto& key:g.keys)assert(key.x>=0 && key.width>0 && key.x+key.width<=w-content);
      assert(g.preedit.y==g.candidates.y+44 && g.preedit.height==24);
      assert(g.preedit.y+g.preedit.height==g.keyboard.y-8);
    }
  }
  assert(pen::LocalKeyboardContentRightInset(936,280,true,true,21)==21);
  assert(pen::LocalKeyboardContentRightInset(280,936,false,true,21)==21);
  std::puts("Keyboard edge: scoped records, stale/invalid inputs, tap/swipe/target/multi cancellation and full-width geometry passed");
}

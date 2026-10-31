#include "pen_ui_geometry.h"
#include "pen_overflow_paging.h"
#include <array>
#include <cassert>
#include <limits>

int main() {
  {
    pen::OverflowPaging paging;
    paging.Begin();paging.Move(-100,640);paging.End(640,.2);paging.Advance(.25);
    assert(paging.page()==1 && paging.offset()>0);
    const float visible=paging.offset()-paging.page()*640;
    paging.Begin();
    assert(paging.offset()-paging.page()*640==visible && "Interrupting a snap must preserve visible content");
    paging.Advance(.9);
    assert(paging.offset()-paging.page()*640==visible && "A cancelled tick must not overwrite the drag");
  }
  for(int width:{177,378,640,806}) {
    pen::OverflowPaging paging;
    paging.Move(-100,width);assert(paging.offset()==0);
    assert(!paging.End(width,.01));
    paging.Begin();paging.Move(-10,width);paging.End(width,.1);
    assert(paging.page()==0);
    paging.Advance(1);assert(paging.offset()==0 && !paging.animating());
    paging.Begin();paging.Move(-10,width);paging.End(width,.01);
    assert(paging.page()==1 && paging.animating());
    paging.Advance(.25);
    float offset=paging.offset();
    paging.Begin();paging.Move(2,width);
    assert(paging.offset()==offset+2);
    paging.End(width,1);
    assert(paging.page()==1 && "An old offset must not synthesize a new fling");
    const float old=paging.offset();
    assert(!paging.End(width,.001) && paging.page()==1 && paging.offset()==old && paging.animating());
    paging.Advance(.25);offset=paging.offset();
    paging.Begin();paging.Move(60,width);
    const float visible=-width+paging.offset();
    paging.End(width,.2);
    assert(paging.page()==0 && std::abs(paging.offset()-visible)<.001);
    paging.Advance(1);assert(paging.offset()==0);
    paging.Begin();paging.Move(5000,width);assert(paging.offset()==0);
    paging.Move(std::numeric_limits<float>::quiet_NaN(),width);assert(paging.offset()==0);
    assert(!paging.End(width,1));
    paging.Begin();paging.Move(-5000,width);paging.End(width,1);
    assert(paging.page()==1 && paging.offset()==0 && !paging.animating());
    paging.Begin();paging.Move(-100,width);assert(paging.offset()==0);
    paging.End(width,.01);assert(paging.page()==1);
    for(int i=0;i<100;++i) {
      paging.Begin();paging.Move(i%2?100:-100,width);paging.End(width,.1);paging.Advance(.25);
      const float position=paging.offset()-paging.page()*width;
      paging.Begin();assert(paging.offset()-paging.page()*width==position);
      paging.Advance(.75);assert(paging.offset()-paging.page()*width==position);
      paging.Move(i%2?-20:20,width);paging.End(width,.1);paging.Advance(1);
      assert(paging.offset()==0 && paging.page()>=0 && paging.page()<=1);
    }
  }
  for (auto size : {std::array{960,266}, std::array{266,960}, std::array{568,1210},
                   std::array{1210,568}, std::array{280,936}, std::array{936,280}}) {
    for (int buttons : {4,5}) {
      auto geometry = pen::Geometry(size[0], size[1], true, buttons);
      assert(geometry.toolbar_height == (size[0] < size[1] ? 80 : 44));
      auto content = geometry.Content();
      auto recovery=pen::RecoveryBounds(content.width,content.height);
      for(auto rect:{recovery.title,recovery.message,recovery.retry,recovery.home}) {
        assert(rect.x>=0 && rect.y>=0 && rect.width>0 && rect.height>0);
        assert(rect.x+rect.width<=content.width && rect.y+rect.height<=content.height);
      }
      assert(recovery.title.y+recovery.title.height<=recovery.message.y);
      assert(recovery.message.y+recovery.message.height<=recovery.retry.y);
      assert(recovery.retry.height==44 && recovery.home.height==44);
      assert(recovery.retry.x+recovery.retry.width<recovery.home.x);
      assert(content.y == geometry.toolbar_height && content.height + content.y == size[1]);
      auto address = geometry.Address();
      assert(address.x >= 0 && address.width > 0 && address.x + address.width <= size[0]);
      for (int i = 0; i < buttons; ++i) {
        auto button = geometry.Button(i);
        assert(button.x >= 0 && button.x + button.width <= size[0]);
        assert(button.y >= 0 && button.y + button.height <= geometry.toolbar_height);
        if (i) assert(geometry.Button(i - 1).x + geometry.Button(i - 1).width <= button.x);
      }
      auto tabs = geometry.Panel(true);
      assert(tabs.width == size[0] / 2 && tabs.x + tabs.width == size[0]);
      auto menu = geometry.Panel(false);
      assert(menu.width == size[0] * 2 / 3 && menu.x + menu.width == size[0]);
      assert(tabs.y == content.y && menu.height == content.height);
      auto hidden = pen::Geometry(size[0], size[1], false, buttons);
      assert(hidden.Content().y == 0 && hidden.Content().height == size[1]);
    }
  }
  assert(pen::RecoveryBounds(0,0).retry.width==0);
}

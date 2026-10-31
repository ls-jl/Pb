// White-box check of the actual settings table, not a second list of keys.
#include "pen_preferences.cc"
#include "pen_strings.h"
#include "pen_ui_model.h"
#include <cassert>
#include <iostream>

int main() {
  for(const auto& setting:pen::kSettings) {
    for(bool english:{false,true}) {
      const auto text=pen::Localized(setting.key,english);
      if(text.empty() || text==u"?") {
        std::cerr<<"Missing preference label: "<<setting.key<<" english="<<english<<'\n';
        return 1;
      }
    }
  }
  for(const auto& item:pen::kMenuItems)
    assert(pen::Localized(item.label,false)!=u"?" && pen::Localized(item.label,true)!=u"?");
}

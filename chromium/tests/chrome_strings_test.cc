// White-box check of the actual settings table, not a second list of keys.
#include "pen_preferences.cc"
#include "pen_strings.h"
#include "pen_ui_model.h"
#include <cassert>
#include <iostream>

int main() {
  assert(pen::SiteMark(u"Example Domain","example.com")==u"E");
  assert(pen::SiteMark(u"\u54d4\u54e9\u54d4\u54e9 (\u309c-\u309c)","www.bilibili.com")==u"\u54d4");
  assert(pen::SiteMark(u"(github) x","github.com")==u"G");
  assert(pen::SiteMark(u"\u2014 \u2026","www.zhihu.com")==u"Z");
  assert(pen::SiteMark(u"","www.")==u"\u00b7" && pen::SiteMark(u"","8.8.8.8")==u"8");
  for(const char* key:{"bookmarks_empty","bookmarks_empty_hint"})
    for(bool english:{false,true}) assert(pen::Localized(key,english)!=u"?");
  assert(pen::Localized("update",false)==u"更新");
  assert(pen::Localized("update",true)==u"Update");
  for(bool english:{false,true}) assert(pen::Localized("update_notes",english)!=u"?");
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
  for(const char* key : {"site_permissions", "capture_mic", "capture_camera", "capture_other",
      "capture_state_active", "capture_state_starting", "capture_state_requesting",
      "capture_state_blocked", "capture_state_denied", "capture_state_failed",
      "capture_state_dismissed", "capture_state_allowed", "capture_state_ask", "capture_stop_block"}) {
    const auto zh=pen::Localized(key,false), en=pen::Localized(key,true);
    assert(!zh.empty() && !en.empty() && zh!=u"?" && en!=u"?" && zh!=en);
  }
  for(const char* key : {"site_permissions", "capture_scope", "capture_scope_document",
      "capture_ask", "capture_not_requested", "capture_allowed_page", "capture_blocked_page",
      "capture_block_mic", "capture_block_camera", "capture_reset_one", "capture_reset_page",
      "capture_last_result", "capture_waiting", "capture_dismissed", "capture_unsupported",
      "capture_unavailable", "capture_document_gone", "capture_background", "capture_insecure",
      "capture_frame_policy", "capture_host_blocked", "capture_origin_mismatch", "capture_queue_full",
      "capture_prompt_unavailable", "capture_no_hardware", "capture_device_busy", "capture_route_failed",
      "capture_camera_active_stop", "capture_camera_pending_stop", "capture_av_active_stop", "capture_av_pending_stop"})
    for(bool english : {false,true}) assert(pen::Localized(key,english)!=u"?");
}

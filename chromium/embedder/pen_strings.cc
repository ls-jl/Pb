// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_strings.h"
namespace pen {
std::u16string Localized(std::string_view id, bool english) {
  struct Message { const char* id; const char16_t* zh; const char16_t* en; };
  static constexpr Message messages[] = {
    {"address",u"地址",u"Address"},{"back",u"后退",u"Back"},{"forward",u"前进",u"Forward"},
    {"tabs",u"标签页",u"Tabs"},{"new_tab",u"新建标签页",u"New tab"},{"close_tab",u"关闭标签页",u"Close tab"},
    {"dismiss_tabs",u"关闭面板",u"Dismiss panel"},{"stop",u"停止加载",u"Stop loading"},{"reload",u"刷新",u"Reload"},
    {"menu",u"菜单",u"Menu"},{"close_menu",u"关闭菜单",u"Close menu"},{"shutdown",u"关闭浏览器",u"Close browser"},
    {"bookmark_toggle",u"添加或移除书签",u"Add/remove bookmark"},{"history",u"历史记录",u"History"},
    {"bookmarks",u"书签",u"Bookmarks"},{"profiles",u"用户",u"Profiles"},{"privacy",u"隐私与 Cookie",u"Privacy & cookies"},
    {"settings",u"设置",u"Settings"},{"rotation",u"旋转",u"Rotation"},{"appearance",u"外观",u"Appearance"},
    {"web",u"网页",u"Web"},{"startup",u"启动与搜索",u"Startup & search"},{"about",u"关于",u"About"},
    {"language",u"语言 / Language",u"Language / 语言"},{"ui_theme",u"主题",u"Theme"},{"light",u"浅色",u"Light"},{"dark",u"深色",u"Dark"},
    {"toolbar_auto_hide",u"工具栏自动隐藏",u"Auto-hide toolbar"},{"toolbar_gesture_in_immersive",u"全屏/游戏双指三击",u"Fullscreen/game toolbar gesture"},
    {"gpu_acceleration",u"GPU 加速",u"GPU acceleration"},{"renderer",u"实际渲染器",u"Actual renderer"},
    {"page_zoom",u"页面缩放",u"Page zoom"},{"default_font_size",u"默认字体",u"Default font size"},
    {"site_profile",u"网页模式",u"Site mode"},{"mobile",u"手机",u"Mobile"},{"desktop",u"电脑",u"Desktop"},
    {"javascript_enabled",u"JavaScript",u"JavaScript"},{"autoplay_requires_gesture",u"自动播放需要用户操作",u"Autoplay requires interaction"},
    {"smooth_scrolling",u"平滑滚动",u"Smooth scrolling"},{"block_popups",u"阻止自动弹窗",u"Block automatic popups"},
    {"search_engine",u"搜索引擎",u"Search engine"},{"baidu",u"百度",u"Baidu"},{"bing",u"Bing",u"Bing"},
    {"google",u"Google",u"Google"},{"custom",u"自定义",u"Custom"},{"custom_search_template",u"自定义 HTTPS 搜索模板",u"Custom HTTPS search template"},
    {"home_url",u"主页",u"Home page"},{"restore_tabs",u"启动时恢复标签页",u"Restore tabs on startup"},
    {"cookie_policy",u"Cookie 策略",u"Cookie policy"},{"cookies_all",u"接受全部",u"Accept all"},
    {"cookies_third_party",u"拒绝第三方",u"No third party"},{"cookies_never",u"拒绝全部",u"Accept never"},
    {"clear_site",u"清除 Cookie 与站点数据",u"Clear cookies & site data"},{"clear_cache",u"清缓存",u"Clear cache"},
    {"clear_history",u"清历史记录",u"Clear history"},{"confirm",u"确认",u"Confirm"},{"cancel",u"取消",u"Cancel"},
    {"delete",u"删除",u"Delete"},{"saved",u"已保存",u"Saved"},{"failed",u"操作失败",u"Operation failed"},
    {"cleared",u"清理完成",u"Cleared"},{"busy",u"处理中",u"Working"},{"empty",u"暂无记录",u"No entries"},
    {"previous",u"上一页",u"Previous"},{"next",u"下一页",u"Next"},{"guest",u"访客",u"Guest"},
    {"new_profile",u"新建用户",u"New profile"},{"manage_profile",u"管理当前用户",u"Manage active profile"},
    {"rename_profile",u"重命名",u"Rename"},{"delete_profile",u"删除当前用户",u"Delete active profile"},
    {"native",u"原生方向",u"Native"},{"rotate90",u"旋转 90°",u"Rotate 90°"},
    {"rotate180",u"旋转 180°",u"Rotate 180°"},{"rotate270",u"旋转 270°",u"Rotate 270°"},
    {"zh-CN",u"简体中文",u"简体中文"},{"en-US",u"English",u"English"},
    {"version",u"版本",u"Version"},{"project",u"项目地址",u"Project"},{"display",u"显示与方向",u"Display & rotation"},
    {"gpu",u"MALI-G52 GPU",u"MALI-G52 GPU"},{"cpu-off",u"SKIA CPU · GPU 已关闭",u"SKIA CPU · GPU OFF"},
    {"gpu-mali",u"MALI GPU",u"MALI GPU"},{"renderer-unknown",u"渲染器未知",u"RENDERER UNKNOWN"},
    {"cpu-fallback",u"SKIA CPU · GPU 回退",u"SKIA CPU · GPU FALLBACK"},{"cpu-unavailable",u"SKIA CPU · GPU 不可用",u"SKIA CPU · GPU UNAVAILABLE"},
    {"invalid",u"输入无效",u"Invalid input"},{"limit",u"已达数量上限",u"Limit reached"},
    {"on",u"开启",u"On"},{"off",u"关闭",u"Off"},{"default",u"默认",u"Default"},
    {"dialog_alert",u"网页提示",u"Web alert"},{"dialog_confirm",u"网页确认",u"Web confirmation"},
    {"dialog_prompt",u"网页输入",u"Web input"},{"dialog_leave",u"离开此网页？",u"Leave this page?"},
    {"dialog_unsaved",u"此网页的更改可能尚未保存。",u"Changes on this page may not be saved."},
    {"dialog_local",u"本地或不透明来源",u"Local / opaque page"},
    {"page_stopped",u"网页已停止",u"Page stopped"},
    {"page_stopped_message",u"网页进程已退出，标签页已保留。你可以重试或打开主页。",u"The page process stopped. Tabs are kept. Retry the page or open your home page."},
    {"retry",u"重试",u"Retry"},{"open_home",u"打开主页",u"Open home"},
    {"capture_permission",u"允许此网页使用采集设备？",u"Allow capture for this page?"},
    {"capture_camera_mic",u"摄像头和麦克风",u"Camera and microphone"},
    {"capture_camera",u"摄像头",u"Camera"},{"capture_mic",u"麦克风",u"Microphone"},
    {"capture_requesting",u"请求来源：",u"Requesting origin:"},
    {"capture_embedding",u"顶层页面：",u"Top-level origin:"},
    {"capture_allow",u"允许本页",u"Allow once"},{"capture_deny",u"拒绝",u"Deny"},
    {"capture_active_stop",u"麦克风正在使用 · 停止",u"Microphone active · Stop"},
    {"capture_pending_stop",u"正在启动麦克风 · 停止",u"Microphone starting · Stop"},
  };
  for (const auto& message : messages) if (id == message.id) return english ? message.en : message.zh;
  return u"?";
}
}  // namespace pen

# Pb 内部页面与离线小恐龙

当前 `dev` 的内部地址统一使用 `pb://`。例如：

- `pb://settings/`：设置及各级子页。
- `pb://history/`、`pb://bookmarks/`：历史和书签。
- `pb://downloads/`、`pb://extensions/`：下载及扩展。
- `pb://dino/`：离线小恐龙；也可从「关于」进入。

内部页仍使用原有独立 WebContents 和原生导航栈，不占逻辑标签，不替换
下方正在运行的网页。前进、后退、左侧返回和原地行更新沿用原有入口。
旧的 `chromium://` 不再作为可执行内部操作的协议注册；历史验收记录中的
旧地址只描述当时的版本，不作全仓改写。应用 ID、用户数据和 OTA 地址不变。

## 小恐龙

游戏使用锁定 Chromium revision 的 `components/neterror/resources`，
复用其跑酷、碰撞、计分、跳跃、蹲下、重开及暂停逻辑。引擎补丁 `1000`
把专用游戏地址识别改为 `pb://dino/`，同时迁移内部文档、链接、列表及图片的协议校验。

GN 的 `dino_resources` 先构建上游 TypeScript/JS，再用上游 GRIT 内联器
合并 HTML、CSS、脚本、精灵图和声音，生成单一只读头文件。它不引入整包
无关组件资源，也不需要联网下载或设备端额外文件。资源上限为 512 KiB；
普通启动不创建游戏页面。构建 depfile 绑定实际使用的输入。

明确的主框架 HTTP/HTTPS `ERR_INTERNET_DISCONNECTED` 使用同一游戏页面。
子框架、取消、DNS、代理和证书错误不被改写为断网页面。不自动重发网页
请求，用户仍可使用导航栏刷新。

设置等页面保持脚本禁用；只有当前 `pb://dino/` 文档启用游戏脚本，离开时
恢复设置页策略。游戏资源内联，CSP 禁止外部网络、表单、子框架等访问；
内部页面的接收器仍校验当前文档和所有者。游戏页没有设置操作令牌。

## 定向检查

- `python3 chromium/tests/test_pb_pages.py`：生产包装器、断网选择条件、
  协议和权限边界，资源与模板边界为显式夹具，使用 ASan/UBSan。
- `python3 chromium/tests/test_internal_page.py`：内部页更新、返回、图片、
  旧协议拒绝及游戏和设置间的脚本策略切换。
- `python3 chromium/tests/test_store_rows.py` 和
  `python3 chromium/tests/test_extension_ui_review.py`：商店及扩展真实目标地址。

生产游戏资源可传入 `test_pb_pages.py --render-dir <dir>
--upstream-template <html>`，生成包装后的页面用于宿主浏览器排版及交互检查。
宿主浏览器测试不代替重新构建 Pb 后的词典笔实机验收。

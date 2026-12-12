# Pb Bilibili 0.1.0

独立 Manifest V3 扩展原型，非哔哩哔哩官方产品。当前未发布源码包含
独立轻量首页／搜索；与已发布 0.1.0 不同，部署前需要新版 Pb 的通用扩展页
导航／会话恢复支持。不是单独替换已发布 ZIP 就算完成设备适配。

## 功能

- B 站风格粉色界面，跟随 Pb 深浅色；触控目标不小于 44px，加载时显示骨架。
- 横屏左侧导航；词典笔这类矮横屏和宽屏三列，常规竖屏两列，窄竖屏单列。
- 首页、搜索、我和插件设置使用本扩展自己的轻量页面，不保留隐藏的原站整页。
  列表地址会显示为 `chrome-extension://…/app.html`，视频仍使用真实 B 站地址。
- 横屏左侧官方播放器上下顶满；右侧依次是标题、UP 主、数据、简介、点赞／投币／收藏／分享和分 P，
  下面是“推荐／评论”两个标签。竖屏播放器在上，下面是同样的内容。
  关注、点赞、投币、收藏操作原站自己的按钮，登录或投币弹窗由原站显示在插件上层。
  B 站网页版没有视频点踩（只有 App 有），因此不提供点踩。
- 保留官方视频节点与父级，不复制播放器，不改变清晰度和账号播放限制。
- 内嵌和全屏共用一套触控控件，操作同一个官方视频，官方桌面控制栏隐藏，全页只有一条进度条。
  单击显示／隐藏，双击任意位置播放／暂停，横向拖动预览后跳转，
  长按临时 2 倍速；“播放选项”里有倍速、原站画质、静音和弹幕。
- 搜索、排序、更多结果、本机最近搜索，视频分 P，评论排序／分页，前十条楼中楼回复。
- 轻量账号状态及官方登录入口。不实现收藏、历史和关注列表。
- 自动为接管页面提供桌面身份，不改变 Pb 的全局网页模式。
- 插件设置中的“返回原版”关闭接管并进入对应原版地址；原版页面右下角可重新启用。

## 安装

将构建得到的 ZIP 放到 `/userdisk/Favorite/` 或其子目录，从 Pb 的
“扩展 → 本地安装”选择，阅读实际权限后确认。安装后刷新已打开的 B 站。
未请求其他网站访问、Cookie 读取、调试器或原生宿主权限。
视频 CDN 权限仅为统一 B 站页面发起的 `bilivideo.com`／`bilivideo.cn`
媒体请求桌面身份；不修改其他网站发起的媒体请求，不代理或下载视频分段。

只接管 `www.bilibili.com`、`m.bilibili.com` 的首页／普通 BV 视频页，以及
`search.bilibili.com` 搜索页。移动版会转换到对应桌面入口；番剧、直播、
会员购、账号登录、个人空间等继续使用原版，不伪造未实现的界面。

## 构建与测试

```sh
node --test extensions/pb-bilibili/tests/core.test.cjs extensions/pb-bilibili/tests/background.test.cjs extensions/pb-bilibili/tests/state.test.mjs
python3 extensions/pb-bilibili/build.py --output /absolute/output
```

真实 Chromium 扩展试验（使用独立临时浏览器 Profile）：

```sh
export PB_PLAYWRIGHT_MODULE=/absolute/playwright-core/index.mjs
export PB_BILI_EVIDENCE=/absolute/evidence/layout
node extensions/pb-bilibili/tests/live.mjs
# 同样的环境变量下运行完整站点交互；从移动 UA 开始，检查真实请求头。
PB_BILI_EVIDENCE=/absolute/evidence/flows node extensions/pb-bilibili/tests/flows.mjs
```

脚本通过 Chromium 的扩展加载接口加载真实扩展，不用 `addInitScript`、
伪造 `chrome.*` 或网络拦截代替。需要支持该调试接口的 Chromium；调试开关
只用于本机临时浏览器，不进入插件包或 Pb 普通包。结果及截图写到证据目录。
实机出屏、触摸、音频与实际开销必须另行记录，不能从桌面截图外推。
两套真实站点脚本记录运行时源码哈希；失败结果与后续成功结果分目录保存，
不覆盖旧证据。单元测试的网络替身只用于边界与取消逻辑，不算站点验收。

## 边界

B 站可能要求登录、验证码或限制接口；页面明确显示错误，可返回原版完成
验证。不会绕过登录、试看或付费限制，不保证未公开接口永久兼容。
播放页保留官方运行环境，后台仍有原站脚本；首页／搜索则只运行扩展本地代码。
列表接口要求验证时，可静态读取官方 HTML 已包含的视频数据，不执行响应中的脚本。
专门的视频列表、排序和分页必须匹配当前请求；失败提示返回原版，不拿其他推荐冒充。
所有请求直接到 B 站；不使用第三方代理、不新增遥测、不上传账号数据。
播放器质量选项直接来自原站，登录或会员条件不满足时仍由原站处理。
评论暂不支持发布；楼中楼只展开前十条。匿名用户遇到时间排序无结果时
显示真实空态，不拿热度评论冒充时间排序。原站自己弹出的登录推广框会自动关闭；
用户刚操作原站控件后出现的弹窗，或无法关闭的弹窗，浮到插件上层，关闭后继续使用精简界面。番剧、直播及 DRM 播放不在本原型接管范围内。

项目自有源码采用 AGPLv3 或作者单独书面授权，见 `LICENSE`。
`vendor/` 和 `icons/` 保留各自许可证。manifest 中的公钥只
固定 ZIP 扩展 ID，不是发布签名。构建包含源码摘要，但不将自报哈希称为独立签名。

## 加载

首页和搜索的跳转写在静态规则集 `rules.json` 中，随安装包生效，浏览器冷启动时不用先唤醒
Service Worker；普通视频页直接进入原站的 `/zh-Hans/video/` 地址，避免原站再刷新一次。
桌面身份请求头需要运行时内核版本，仍由 Service Worker 写入动态规则。开关使用
`updateEnabledRulesets`。规则中的扩展 ID 由 manifest 公钥决定，单元测试会核对。
Chrome 加载未打包扩展时会生成 `_metadata/`，不进入 Git 或插件包。

## 未发布工作区

后续搜索预取、全屏触控和资源生命周期改进见 `OPTIMIZATION_STATUS.md`。
本次独立页面、播放器取舍及验证结果见 `STANDALONE_STATUS.md`；加载、弹窗、触控与界面
重做见 `STATUS_20261211.md`。
这些改动尚未成为新的商店包，不覆盖已发布的 0.1.0。
定向宿主测试可用相同 Playwright 环境运行 `tests/fullscreen.mjs`（触控手势、全屏往返、弹窗处理），
尺寸用 `PB_BILI_SIZE`（flows）或 `PB_BILI_SIZES`（live、fullscreen）指定，例如 `960x266,936x280`；
`tests/performance.mjs` 与已发布 ZIP 作串行三轮对照，结果不外推为设备性能。

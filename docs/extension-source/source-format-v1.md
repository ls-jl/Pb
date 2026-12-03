# Pb 扩展源规范 v1

Pb 扩展源是静态文件目录，不需要登录、目录索引或服务器程序。
默认源为 `https://cdn.ls-jl.cn/pb-extensions/`；第三方可在自己的
HTTP 或 HTTPS 目录提供同样格式，然后在扩展的「管理来源」中添加根地址。
这个目录不是应用 OTA 更新通道，也不是日志上传接口。

## 信任与传输

- 建议 HTTPS，客户端严格验证证书。HTTP 可以用于局域网，但明文数据可被
  中间人替换，包括目录、图片、ZIP 包及其自报哈希。添加 HTTP 源需要确认风险。
- 不在 URL 中放用户名、密码或密钥。客户端不发送网页 Cookie、登录凭据、
  Referer、日志 token 或 OTA 授权。不要配置需要这些身份的源。
- 客户端只访问选择的根目录内资源。路径必须是相对根目录的 ASCII 路径，
  每段只含英文字母、数字、`-`、`_`、`.`，不能有空段、`.`、`..`、百分号编码、
  反斜杠、查询串或片段。禁止绝对 URL，不能通过重定向跨源或逃出根目录。
  为兼容客户端，所有文件应直接返回 `200`，不要依赖重定向。
- SHA256 是传输与发布一致性检查，不是独立发布签名。CRX3 另外验证包签名与
  扩展 ID；ZIP 的 manifest key 提供稳定 ID，但不为 ZIP 内容提供签名。
- 源不允许远程 HTML 或脚本。说明和截图说明按纯文本显示。
  不要放账号、用户数据或无权公开分发的扩展。默认源不会自动收录第三方提交。

## 推荐目录

```text
pb-extensions/
  index.json
  extensions/<id>/detail.json
  extensions/<id>/assets/1.2/icon.png
  extensions/<id>/assets/1.2/screenshot-01.webp
  extensions/<id>/releases/1.2/package.crx
  source-format-v1.html
  source-format-v1.md
  schema/v1/index.schema.json
  schema/v1/detail.schema.json
```

`index.json` 是唯一目录入口。空商店也必须提供有效索引：

```json
{"schema_version":1,"name":"我的扩展源","extensions":[]}
```

## 索引示例

下面的 ID、大小和哈希都是占位示例，发布时必须换成真实包的值。

```json
{
  "schema_version": 1,
  "name": "我的扩展源",
  "extensions": [{
    "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "name": "阅读工具",
    "summary": "由用户手动启用的阅读辅助扩展",
    "version": "1.2",
    "icon": "extensions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/assets/1.2/icon.png",
    "detail": "extensions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/detail.json"
  }]
}
```

索引不超过 2 MiB、1000 个条目。ID 必须是 32 位 `a` 到 `p`，不可重复。
源名、扩展名、简介的 UTF-8 字节上限分别为 128、256、512，不能含控制字符。
JSON Schema 的 maxLength 按字符计数；客户端还会检查这些字节限制。

## 详情示例

```json
{
  "schema_version": 1,
  "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "version": "1.2",
  "description": "第一段纯文本介绍。\n第二段说明扩展需要的权限和用法。",
  "screenshots": [{
    "path": "extensions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/assets/1.2/screenshot-01.webp",
    "description": "阅读面板"
  }],
  "package": {
    "path": "extensions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/releases/1.2/package.crx",
    "format": "crx3",
    "size": 12345,
    "sha256": "0000000000000000000000000000000000000000000000000000000000000000"
  }
}
```

- 详情的 ID、版本必须与索引以及真实 manifest 完全一致。
- 扩展版本遵循 Chromium 规则：1 到 4 段整数，各段 0–65535，不全为零，
  无前缀、预发布标签、空段或多余前导零。例如 `1`、`1.2`、`1.2.0.4`。
  不使用应用 OTA 的三段版本限制。
- 详情不超过 2 MiB；介绍最多 32768 UTF-8 字节，可以包含换行和制表符。
- 1–6 张截图，图标与截图仅接受 PNG、JPEG、WebP。每张编码文件最多 2 MiB，
  解码后最多 800 万像素；不使用 SVG、GIF 或远程图片 URL。
- 包最多 64 MiB，格式是 `crx3` 对应 `.crx`，或 `zip` 对应 `.zip`。
  展开后总大小仍须不超过 64 MiB，最多 4096 个文件，禁止路径穿越、符号链接。
- 只支持 Manifest V3。CRX3 必须通过签名和 ID 校验。ZIP 的 manifest 必须有
  base64 DER 公钥 `key`，ID 由该公钥的 SHA256 前 16 字节按 `a`–`p` 映射得出。
  没有稳定 key 的 ZIP 不可作为商店包；不要在源中分发私钥。
- 不添加未定义字段。索引/详情中的同名 JSON 键不应重复。

## 安装与更新

用户先确认包下载，再确认真实包声明的权限，之后扩展才激活。
包保存在 `/userdisk/Favorite/Pb-Downloads/`；安装副本按 Profile 隔离。
删除下载包不会卸载扩展。离开浏览器不会后台下载或自动安装。

更新由用户手动执行，新权限必须重新确认。扩展绑定最初安装来源与 ID；
其他源的同名或同 ID 条目不能接管它。修改来源地址视为新来源，
删除来源不会卸载已安装扩展。发布者需要保留原密钥以维持 ID。

## 发布与离线检查

1. 先上传带版本号的包与图片，不修改已发布版本的文件。
2. 上传对应 detail.json，确认 ID、版本、大小、SHA256 以及引用资源一致。
3. 最后用同目录临时文件加原子 rename 替换 index.json。
4. 为 JSON 设置 `application/json`，图片和包设置正确类型。
   为版本化包配置强 ETag、Content-Length 和 Range 支持，可改善中断后的续传。

在 Pb 源码仓库运行：

```sh
python3 tools/validate_extension_source.py /absolute/path/to/pb-extensions
```

该离线工具检查整个目录的 JSON、相对路径、文件大小与包哈希，以及 ZIP
的 manifest 身份。它不替代 Chromium 的 CRX3 签名、权限和运行时兼容性校验。
JSON Schema 可在 `schema/v1/index.schema.json` 和 `schema/v1/detail.schema.json`
下载，用于编辑器提示；客户端的包验证仍是最终检查。

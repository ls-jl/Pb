# 原创与贡献者权利核查

当前补充：[胶囊来源复核](capsule-origin-20261214.md)已确认两份胶囊文件的本项目实现与署名纠正。
本页和JSON保留原12项冻结证据；当前审计另列已复核2项、待核查10项，不回写旧哈希。

冻结证据来自 `c52403ec1afb3e89df6470fe9155f8588a9caa48`；登记只涉及原221文件调查中的12个owner-review项。
当前字节漂移另报，不把旧结论自动套用于新版本。保留全部现有BSD声明，不按Git author、模板文件头、
AI生成或只有一位提交者推定独占版权。PenChat既有本人授权范围仍按原登记，不将其重新当未知第三方。

| 文件 | 代码依据分类 | 结论 |
|---|---|---|
| `chromium/embedder/pen_announcement_feed.cc` | feed | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_announcement_model.cc` | feed | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_announcement_model.h` | feed | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_capsule.h` | capsule | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_extension_catalog.cc` | catalog | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_extension_catalog.h` | catalog | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_proxy_endpoint.h` | endpoint | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/embedder/pen_startup_preference.h` | startup | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/tests/announcement_model_test.cc` | feed | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/tests/capsule_test.cc` | capsule | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/tests/proxy_endpoint_test.cc` | endpoint | 原创部分、历史授权及Mali例外授权范围待核实 |
| `chromium/tests/startup_preference_test.cc` | startup | 原创部分、历史授权及Mali例外授权范围待核实 |

运行：

```sh
python3 -B scripts/audit_contributor_rights.py --json
python3 -B scripts/audit_contributor_rights.py --require-confirmed
python3 -B scripts/test_contributor_rights.py
```

默认退出0表示证据一致，不是取得授权；严格模式在未确认时返回2。内容被篡改或证据不一致返回1。
登记中的 authorizations 为空，工具不能伪造书面授权；确认后应另立证据与审核流程，不靠修改一个status。
每个条目已保留引入提交、范围哈希、历史修订与上游对照的定位依据，旧BSD义务不会被新选择覆盖。

后续应由相关权利人逐项确认其原创贡献、版本、可授予的权利及Mali链接例外权限。私人协议不提交公开仓库。
已有效授予的旧MIT权利不因历史改写消失；自有可授权部分与第三方部分分别处理。
本轮不改变外部授权合同、不将未确认文件整份改成Pb专有或AGPL。

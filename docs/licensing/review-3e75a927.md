# Pb 1.2.1 第三方材料复核（2026-12-13）

适用 AMR：`3e75a9279b2f9be755ef9782a174eacc7baebe905d985883d52d55a0f55fd748`。
对应提交：`5ebe169716feb478b215b5537de70956fa1f6cb2`。不同于同版号的 87d057a5、3c1a49d7。
本次是归档核对，不是修改已生成的 AMR、公开发布决定或对全部链接对象的法律意见。

## 授权边界

- [Mali 实物记录](mali-combination-3e75a927.json)：90 个 ELF，5 个 KO。
  包内 g29p1 的字节、来源、原厂通知与上一包相同。Pb 的 LICENSE 及独立文件均包含
  [第 7 条附加许可](../../LICENSES/Pb-Mali-Linking-Exception-1.0.txt)，只针对适用的 Pb 代码。
  不推定其他贡献者、第三方组件或内核模块也授予同一例外。CPU 回退不会移除包内驱动。
- [原厂 EULA](../../licenses/mali/END_USER_LICENCE_AGREEMENT.txt) 的 Applications 定义、1.1 和 1.2
  仍需单独对照。已核对原始二进制、声明及 EULA 随包提供。没有以 ELF 哈希证明产品取得 ARM 许可，
  也没有证据证明一个通用应用的所有用途满足仅限相应产品的条件，或该 ELF 是完整 Software。
  在确认具体产品与发行方式前，GPU 包的组合许可结论仍未定。不要套用旧包缺少例外文本的判断。
- Falcon SDK 未找到整体许可证，按[逐文件说明](../../licenses/falcon-sdk/README.md)披露。
  不纳入 Pb 的 AGPL 或替代授权，保留全部源文件及原声明，不单独以此阻断项目发布。

## 复核与重链接

[源码绑定](linked-source-3e75a927.json)记录 40 组 Debian 源、补充材料、重编结果及各层摘要。
在仓库根执行，AMR 和对应源码目录按原构建目录结构保存，COMPANION 指 AMR 哈希子目录：

```sh
python3 -B scripts/audit_mali_combination.py "$AMR" "$COMPANION"
python3 -B scripts/verify_license_supplement.py --amr "$AMR" --companion "$COMPANION" --root "$SUPPLEMENT"
```

核对范围为引擎发现的 280 个组件、288 份原始通知、运行时 lib/ 的全部 63 个文件、关联模块、
FFmpeg 实际依赖及修正后的 ARM64 CRC、MPP 重建与可替换对象。报告中的 relink_rerun=false
指校验命令没有重新编译；实际重建证据在 tests 和 supplement/review/replays.json。

精简副本只省略 source/build/linux/debian_bullseye_arm64-sysroot/ 和
source/third_party/llvm-build/，保留两个工具包的原始清单。按 Chromium
`d3091a1912a6669eb7bf4afac17352c9c314b04d` 的
build/linux/sysroot_scripts/sysroots.json 准备 bullseye_arm64
（归档 SHA256 c7176a4c7aacbf46bda58a029f39f79a68008d3dee6518f154dcf5161a5486d8）
和 LLVM `llvmorg-23-init-10931-g20b6ec66-11`。使用已核验来源的材料，在独立空目录运行：

```sh
tar --zstd -xf "$PORTABLE/ffmpeg-kit.thin.tar.zst" -C "$WORK"
tar --zstd -xf "$PORTABLE/lgpl-objects.thin.tar.zst" -C "$WORK"
python3 -B "$PORTABLE/restore_relink_inputs.py" --root "$WORK" --source "$SRC" --binding "$PORTABLE/binding.json"
python3 -B "$WORK/lgpl-objects/relink_lgpl.py" --kit "$WORK/ffmpeg-kit" --llvm-bin "$SRC/third_party/llvm-build/Release+Asserts/bin" --object obj/third_party/blink/renderer/core/core/html_div_element.o --output "$WORK/result"
```

9,107 个 sysroot 输入和 1 个 LLVM 输入已在本地按 SHA256 还原。用恢复后的材料重编全部 283 个
FFmpeg 对象和 5 个原生对象后，浏览器与 AMR 内字节一致。没有宣称 9,140 个对象全部重编。
精简版不能单独替代完整对应源码目录。引擎目标文件包含多个第三方实现，GN 发现的引擎通知
不能证明所有中间输入均可独立分发；仍需核对头文件、生成物和目标归档中未被最终链接选中的成员。

# A7R3 移植 ZV-1M2 Gen5 UI：工具与实验记录

非官方研究项目。目标：在 Sony A7R3（固件 3.10）上，通过开机接管（boot takeover）运行 ZV-1M2 的 Gen5 菜单 UI。

本仓库只包含这项移植工作的工具源码、生成器与实验记录，不含 Sony 固件或任何专有资产。运行需要你自己合法获得的固件与工具链。

本项目与 Sony 无隶属关系，相关商标归 Sony 所有。只在你自己拥有或获机主授权维修的相机上使用。刷写可能导致设备无法启动，使用风险自负；救砖相关规则见 [NOTES.md](NOTES.md)。

## 救砖工具链

救砖路线依赖独立的公开仓库 **[a7r3-toolkit](https://github.com/Kevin2651486613/a7r3-toolkit)**（GPL-3.0）。本项目的刷写脚本（`tools/flash/`）调用其中的：

- `fastboot/pico/inject_payload.py`：RP2040 Pico 的 BootROM 串口注入器
- `fastboot/host/bootstrap.py`：stage2 引导
- `fastboot/prebuilt/stage1.bin`、`stage2-flash.bin`：裸机 stage1 / stage2 镜像

```bash
git clone https://github.com/Kevin2651486613/a7r3-toolkit
export TOOLKIT=/path/to/a7r3-toolkit/fastboot   # 刷写脚本的默认值是占位符，需改为本地路径
```

刷写还需要你自己相机的 eMMC 备份 `nflashaB0`（脚本中的 `B0` 参数）。它是单机数据，不随任何仓库提供。

## 目前状态

- **画面：已摆正。** v26 起：appFw 面板状态函数入口 fc 2→0，`vdf_set_panel_reverse` 入口 state→0，并使用原生读取方向 h=1。触摸正确。
- **关机：未解决。** 拨杆 OFF 不会断电。v31、v32 直接向 `/dev/usb/buspwr` 发 ioctl 后，机器停机约 3 秒，被看门狗重启。
- **未完成：** 直方图；水平仪（A7R3 上没有 `/dev/accel` 节点）；EVF 数据源；触摸全方向确认。
- 逐版改动与实机结果见 [ITERATIONS.md](ITERATIONS.md)；完整日志见 [notes/PROGRESS.md](notes/PROGRESS.md)。

## 不包含的内容

- Sony 固件、/usr 镜像、eMMC 备份。
- 字体、图标、界面字符串等 Sony 资产。
- BootROM 注入用的预编译 stage1/stage2 与 Pico 注入工具（它们在 a7r3-toolkit 中，本仓库不重复）。
- ZVE10-Astra-Public 源码（MIT，独立仓库；构建时需要其 `src/`）。
- 构建产物（`build/`）与镜像。

## 目录

```
README.md                 本文件
NOTES.md                  注意事项、刷写规则、关键地址与常量、未解决问题
ITERATIONS.md             v1–v32 迭代表：改了什么、镜像 sha256、实机结果
THIRD_PARTY_NOTICES.md    第三方来源与许可
notes/PROGRESS.md         逐步详细日志
tools/gen/                生成器（make_*.py）、镜像构建 build_prod_diag.py、offset_map_a7r3.json
tools/src/                真机版 shim 源码 appFwBoot_a7r3_real.c 与 A7R3 桥接头文件副本
tools/flash/              刷写与读日志脚本（flash_image.sh、read_logs.sh），以及 fetch/parse 辅助
tools/analysis/           静态分析小工具（反汇编区间、BL 查找、字符串引用查找）
```

文档中出现的 `gen5_tools/prod_a7r3/` 即本仓库的 `tools/gen/`。

## 外部依赖（需自备）

- **a7r3-toolkit**：见上文。
- **ZVE10-Astra-Public**（MIT）：提供 `src/` 下的头文件与 `appFwBoot_g4host.c`，生成器与构建脚本引用它。
- **交叉编译器**：`ziglang`（`python -m ziglang cc`），目标 `arm-linux-gnueabi.2.4`，见 NOTES.md §3。
- **出厂 /usr 镜像**（nflasha15 stock，sha256 见 NOTES.md）：用作构建底包。
- **ZV-1M2 固件目录**：`build_prod_diag.py` 等从中取库（闭包分析）。

## 路径占位符

发布版把本机绝对路径替换为 `/path/to/...`、`<workspace>`、`<tools>` 等占位符。运行前请改为你的本地路径。刷写脚本支持用环境变量覆盖：`TOOLKIT`、`PY`、`FB`、`B0`。

## 生成链

每个版本都是在上一版源码上生成，顺序如下：

```
realshim（tools/src/appFwBoot_a7r3_real.c）
→ make_diag_shim → make_rotate_hook → make_probe_v12 / v17 / v20 → make_link_v18
→ make_bridge_a7r3 → make_trans_cycle_v22 → make_probe_v23 → make_scan_v24
→ make_probe_v25 → make_panel_v26 → make_power_v27 → make_poweroff_v28
→ make_nextoff_v29 → make_buspwr_v31
```

每版的中间 `.c` 文件写在 `build/diag/` 下，不在本仓库中。需要按 ITERATIONS.md 的约定重建。

## 工作与刷写规则（必读）

- 只写 nflasha15（/usr）。不改 boot0、boot1 与分区表。
- 每次刷写前校验 sha256，刷写需要人工确认。
- 相机读取（inject、fetch）会重置相机；读完后再决定是否 `fastboot reboot`。
- 异常状态不要用电源开关强关。
- 每次构建 shim 都使用新的 `ZIG_LOCAL_CACHE_DIR`，并把 e_flags 改为 `0x05000002`。
- 完整规则与踩过的坑见 NOTES.md。

## 授权

- 本项目按 GNU GPL v3 发布，见 [LICENSE](LICENSE)。
- 第三方来源（ZVE10-Astra-Public，MIT）的版权与许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 救砖工具链 a7r3-toolkit 同为 GPL-3.0，按其自身仓库的条款使用。

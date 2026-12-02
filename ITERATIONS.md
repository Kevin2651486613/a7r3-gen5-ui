# 迭代记录（v1–v32）

sha256 为 `usr_prod_diag.ext2` 的前 16 位。镜像本身**不在本文件夹**；重建方法见 NOTES.md §3。
所有 v22 以后的版本都是「在上一版源码上生成」，且镜像只与上一版差 `/lib/appFwBoot.so`（验证于 build 日志）。

| 版本 | 主要改动 | sha256 前16 | 实机结果 |
|---|---|---|---|
| v1–v11 | 诊断 shim 逐步定位崩溃：SetContextGetter 偏移、bridge 偏移（改用 A7R3 头文件）、zig 缓存陈旧、e_flags 0x5000200→0x5000002 | 6747c487 / ed73f740 / f15efcff / 20bfd64b / 38edd64c / cb6fca88 / f8108f72 / 36fc4f7e | 逐步通过；v12 起带 probe |
| v12–v16 | probe 与全闭包（17 库）实验 | 63fc279e 等 | 全闭包 → **黑屏**；ZV-1M2 IMDB 亦黑屏 |
| bisA / bisB / compass | 二分：组 A（8 库）亮屏；组 B 含 ZV-1M2 `libsencore` → 黑屏；compass IMDB 修正 | 6beef52d / ba7944d0 / 473f327d | **组 A 是可用基线** |
| v18–v20 | 符号链接 /mnt/compass 等；/dev、/mnt 只读（EROFS） | e5cf8bc1 / cf69aecd / ec3012bc | 链接失败，/dev 只读 |
| v21 | 组 A + compass + 探针 | c6175930 | 画面 **180° 倒置**，16:9；触摸上下反 |
| v22 | 读取方向 h 强制 + Trans 拦截 + 组合轮换（rotcyc22） | 124a88e9 | 组合轮换基础设施 |
| v23 | Trans 描述符探针（flags/bpp）+ Channel 强制 + (h,t,ch) 轮换 | be894918 | 4 组：(0,0,1)左右镜像；(1,0,1)180°；(0,1,1)左右镜像；(1,1,1)180°。**t、Channel 对 UI 无可见影响**；Gen5 caller 的 flags=0x1、bpp=2 |
| v24 | DataScan GOT 拦截 + (h,scan) 轮换 | 2bb44e2d | 结果同基线；**DataScan 从未被调用（SCAN_CALL=0），实验无效** |
| v25 | 全量探针：46 个 Set 类 GOT、入口蹦床（ImageSizeInfo 0x53820、scan 0x590d0、appFw 状态/面板/VDF 函数）、VDF 全消息记录 | ca297a9d | 发现：0x53820 与 0x590d0 **从未执行**，YC 设置保持构造函数零值；开机时面板状态 **fc=2**（初值）被送入 vdf_set_panel_reverse |
| v26 | 面板强制正常：状态函数入口 fc 2→0，vdf_set_panel_reverse 入口 state→0；h 轮换 (1,0,1,0) | 77b2f154 | **画面正立，触摸正确（首次摆正）**。但 h 轮换仍在，下次冷启动会左右镜像 |
| v27 | 去轮换（原生 h=1）+ 面板正常 + 关机路径探针（Off Factor 记录、动作函数、控制函数） | 9f258f8f | 画面正常；拨 OFF：**记录写入、UI 继续运行、不断电、不重启** |
| v28 | OFF 记录 (factor=0x0e,type=2) 时直接 `reboot(RB_POWER_OFF)` | c6e8bf96 | 拨 OFF：内核停机，随后**重启**（内核没有电源驱动，看门狗复位） |
| v29 | 撤 v28 reboot；OFF 记录 next_reboot 2→0（记录函数 0x1d1b046 入口，unaligned12 蹦床） | c4bb3316 | next=0 生效；**仍不断电** |
| v30 | 把所有 UpmSet 调用记录为 V30_UPMSET（改 g4host_bridge_usb.h 副本，仅日志） | c9ab2062 | 拨 OFF 后 UpmSet 序列与开机相同（(7,1)(8,2)(9,1)(24,104)(10,33)），**rc 为固定占位值 830839908/830839812**，无断电命令 |
| v31 | OFF 时 open("/dev/usb/buspwr") + ioctl(0xF220,0) | cc351115 | open fd=72 成功；**ioctl rc=0**；随后重启 |
| v32 | OFF 时依次 ioctl 0xF21F、0xF21E（每次前后写日志） | 4ec1b0ba | 两次 rc=0；**停机约 3 秒后看门狗重启**（用户观察「死机约3s后重启」） |

## 当前在机镜像
- **v32**（sha256 `4ec1b0ba3c8534f9…`）。相机停在 stage2（读取后未 reboot），屏幕暗。

## 候选基线
- **v27**：画面正常（原生 h=1 + 面板正常），拨 OFF 不重启（UI 继续运行）。体积大（46 个 GOT 探针 + 入口蹦床），但行为已知。
- **建议新建 v33**＝v27 去掉全部探针（保留 make_panel_v26 的面板强制与 native h=1，去掉 v27 的关机探针与 v25 的 GOT 探针），作为日常版本。
- **v26 不要作日常版本**（h 轮换会让每次冷启动的画面都不同）。

## 版本依赖（生成链，按顺序）
realshim (`tools/src/appFwBoot_a7r3_real.c`) → make_diag_shim → make_rotate_hook → make_probe_v12/v17/v20 → make_link_v18 → make_bridge_a7r3（头文件副本）→ make_trans_cycle_v22（v21 备份）→ make_probe_v23（v22 备份）→ make_scan_v24（v23 备份）→ make_probe_v25（v24 备份）→ make_panel_v26（v25 备份）→ make_power_v27（v26 备份）→ make_poweroff_v28（v27 备份）→ make_nextoff_v29（v28 备份）→ make_buspwr_v31（v30 备份）。

注意：中间备份文件名依赖原工作区的 `build/diag/appFwBoot_a7r3_diag_vNN.c`，重建时需按此名保存每一版的 .c；build_prod_diag.py 另需 BISECT_LIBS（见 NOTES.md）。

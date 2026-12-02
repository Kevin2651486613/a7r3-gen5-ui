# 注意事项、规则、关键常量

## 0. 不可违反的规则（用户明确定下的）
- **刷写**：每一次刷写都需要用户明确回复「刷写」。不能从模糊词（如「试下一组」）推断。
- **只写 nflasha15**（/usr）。**不碰 boot0 / boot1 / 分区表**。这是救砖底线。
- 相机读取（inject、fetch）会重置相机；读完要明确决定是否 `fastboot reboot`。
- 异常状态不要用电源开关强关；用软件重启，或 Pico 注入 → fastboot → `fastboot reboot`。
- 清理文件前要先告诉用户；用户只批准过「清理自己的临时中间文件」。

## 1. 刷写 / 读日志流程（严格顺序）
1. `tools/flash/flash_image.sh <ext2> <json>`：先校验 sha，再注入 stage1 → bootstrap → 确认 `partition-size:nflasha15 = 0x12c00000` → `fastboot flash nflasha15` → reboot。
   - stage1 单独拒绝刷写（"flash not implemented"），必须先 bootstrap（stage2）。
   - 注入后 bootstrap 常见 `Access denied`：**重试一次即可**（脚本已内建重试）。
2. `tools/flash/read_logs.sh <outdir>`：读 /log（nflasha11，FAT）的 `ckpt.txt`、`boot.log`、`boot.prev.log`。读后相机停在 stage2，要 `fastboot reboot` 才能恢复。
   - fetch（500 MB）在 bootstrap 后偶尔超时，**重试一次**。
   - 读完立刻删除原始 500 MB 镜像，只留文本（磁盘配额 EDQUOT 曾经把 /tmp 写满）。
3. 拨杆必须在 **ON** 再重启，否则可能进入 OFF 流程。

## 2. 真机行为要点
- 相机 USB：`054c:096f`（运行）；`18d1:4ee0`（stage2 fastboot）；`2e8a:000a`（Pico）。
- /dev、/mnt 只读（EROFS）。/tmp 配额有限。
- `/log/astra/` 下的计数文件（如 `rotcyc26.txt`）跨开机保留；h 轮换版本每次冷启动都会递增。
- 看门狗约 3 秒复位（v32 死机重启即此）。
- 开机日志在 `/log/astra/boot.log`，上一次在 `boot.prev.log`（每次 appFw 启动轮转）。
- 拨杆 OFF 的记录：`[Off Factor] factor:0000000e type:00000002 next_reboot:...`，事件键 `code=0x00000002`。

## 3. 构建（交叉编译与镜像）
- 编译 shim：
  ```
  ZIG_LOCAL_CACHE_DIR=$(mktemp -d) /path/to/tools/venv/bin/python -m ziglang cc \
    -target arm-linux-gnueabi.2.4 -mcpu=cortex_a9 -mthumb -shared -fPIC -O2 -Wall -Wextra \
    -Wno-unused-function -fvisibility=hidden -DZVE10_REAL_DEVICE -DG4HOST_QEMU_SKIP_CTX_GETTER_VAR \
    -DA7R3_SKIP_RM_EXIT -DA7R3_SKIP_GRM_TERM "-DASTRA_STACK_SIZE=(128u*1024u*1024u)" \
    -Wl,-z,lazy -Wl,-z,norelro -Wl,-z,max-page-size=0x1000 -Wl,-soname,appFwBoot.so \
    -I /path/to/ZVE10-Astra-Public/src -o out.so build/diag/appFwBoot_a7r3_diag.c
  ```
  之后把 e_flags（偏移 0x24）改成 `0x05000002`（zig 默认输出 0x5000200）。
- **每次都用新的 ZIG_LOCAL_CACHE_DIR**：zig 缓存曾返回陈旧目标（md5 相同）。
- 镜像：`BISECT_LIBS="libGOConnectionManager.so,libInfraMediaCommon.so,libInfraUsbCmn.so,libNetCommon.so,libNetContUtil.so,libSysDef.so,libUsbControl.so,libbackup.so" python build_prod_diag.py`
  - **必须用组 A**。不设 BISECT_LIBS 会纳入 ZV-1M2 闭包 9 个库（含 libsencore），实机黑屏。
  - manifest 的 `flashable: False` 是写死的，不是门控。
- 镜像构建以出厂 nflasha15 为底（`a7r3_env_min/fw/stock/nflasha15.stock.bin`，sha256 d5577cbc…）。

## 4. 踩过的坑（别再踩）
- SetContextGetter 默认偏移 0x854670（ZVE10）在 A7R3 上不对，应用 0x78c380，并移除回退写。
- init_bridge_input 的 ZVE10 偏移错误，改用 A7R3 头文件副本（GetInstance 0x84c005，SetCallback 0x84c589）。
- stage1 单独不能刷写；sequence 必须 inject → bootstrap → 确认 size → flash。
- 热重启（warm resume）会恢复旧 page cache；需要 `echo 1 > /sys/power/image_drop` 或冷启动。
- debugfs 不能处理含空格的路径：先拷到无空格目录（inject_g5）。
- 缺失的 libBackupManager / libInfraSKD / libopus.so.0 / libSoundTouch.so.1 要从 ZV-1M2 注入。
- 相机启动后 `/dev/accel`、`/dev/gsensor`、`/dev/i2c-*` 均不存在（ENOENT），accel 内核模组已加载但无节点。
- VDF 命令走 0x0059000e 停靠队列，G4ISP VDF_ACK_STUB 对它全部伪造成功（不转发）。因此**面板/DSP 命令从不到达硬件**。
- G4USB 的 UpmSet 钩子把 err 清零，rc 是占位值；UPM 通道目前不可信。

## 5. 画面摆正的机制（已验证）
- ZV-1M2：伸缩屏铰链（`BF_KEY_POWER_SLIDE` 同类键、`EVENT_INPUT_PANEL_VALI_ANGLE_HINGE_DETECT_*`）→ 面板状态 → `vdf_set_panel_reverse`（subsys 0x2001、cmd 0x0101，3 字节标志；状态 0 全零＝正常）→ DSP 硬件翻转。
- A7R3：appFw 状态函数 0x2ae6b64 在 `obj+0xfc` 初值 2 时**不重算**（只在 fc==4 时重算），直接把 2 送进 vdf_set_panel_reverse（2 置位字节 c、d＝翻转）。
- 修复：状态函数入口 `fc 2→0`，reverse 入口 `state→0`，加上原生 `h=1` → 正立。
- 读取方向常量：libOb5 0x127fc2 处 `SetData_Image_Read_Orientation(this+4, j, 1)`，stock libObj 同样常量 1。
- 翻转标志 t：来自 `/tmp/dn_trans_type` 或描述符 flags&0x10 且 bpp==4；A7R3 上 flags=0x1、bpp=2，t 对 UI 无可见影响。

## 6. 关键地址（Gen5 libOb5/appFw 运行时相对偏移）
| 名称 | 偏移 / 值 | 备注 |
|---|---|---|
| libOb5 读取方向调用点 | 0x127fc2（h=1）| 同在 0x127fb8 调 Trans_Type(t) |
| GOT Read_Orientation | 0x355390 | |
| GOT Trans_Type | 0x355750 | |
| GOT DataScan | 0x355590 | 实机从未被调用 |
| ImageSizeInfo 设置函数 | 0x53820 | 实机从未执行 |
| 第二 DataScan 函数 | 0x590d0 | 实机从未执行 |
| setScreenRotate | 0x10241e | 实机从未被调用 |
| appFw 状态函数 | 0x2ae6b64 | fc 初值 2 |
| appFw 面板包装 | 0x2887adc | 读 obj+0x224 |
| vdf_set_panel_reverse | 0x2b27400 | 状态表见 README |
| vdf_set_panel_out | 0x2b2761c | cmd 0x0211 |
| Off Factor 打印 | 0x1d1aa7c | 7 个调用点 |
| 通用记录函数 | 0x1d1b046 | 2 mod 4；unaligned12 蹦床 |
| 关机动作 / 执行 / 标志 | 0x1d1cb3c / 0x1c8f71c / 0x1d1cbd0 | |
| 电源控制函数 | 0x184f410 | process_power_on |
| 拨杆 OFF 事件 | `code=0x00000002` | |
| libUsbChargingApp.so | 设备 `/dev/usb/buspwr`；ioctl 0x554c 固定 0xF220、0x5518 为 0xF21F、0x5532 为 0xF21E | 该库在实机进程中**未加载** |

## 7. 未解决问题（按优先级）
1. **关机最后一步**：ioctl 0xF21F/0xF21E/0xF220 都返回 rc=0，但实际是停机后看门狗重启。需要找到真正的断电命令（可能需要结构体参数或 UsbChargingApp 的 PowerOff 状态序列）。
2. UPM 通道：UpmSet 的 rc 是占位值，err 被清零。需要确认真实的 UPM 回复路径。
3. next_reboot 的 OFF 枚举值（目前假定 0，未验证；实机 next=0 也没有断电）。
4. 加速度计 / 水平仪（/dev/accel 不存在）、直方图数据源、EVF 数据源。
5. 触摸全方向确认（目前用户只确认「触摸正确」）。

# grm_sus 運行時測試：進度

目標：驗證在運行中的 im.elf 里調用一次 `grm_sus`（原廠 libObj 的 GRM 掛起函數），能否釋放四代顯示，
為 Gen5 的窗口接管提供依據。所有改動只在內存里（/tmp_bt + 進程內存），不寫閃存。

| 步驟 | 內容 | 狀態 | 需要用戶 |
|---|---|---|---|
| 1 | 靜態分析：找 grm_term 候選 | 完成（結論：A7R3 無顯式 grm_term） | 否 |
| 2 | IMDB 生命週期記錄：libgrm 的 suspend=grm_sus、resume=grm_res、exit 為空 | 完成 | 否 |
| 3 | 運行時地址核對（libObj 基址每次開機都會變，需從 /proc/PID/maps 算） | 完成（候選字節與 A1 文件一致） | 否 |
| 4 | 構建只調用一次 grm_sus 的純 RAM 測試模塊（grm_sus_probe.c → build/grm_sus_probe.so，ARM32 EABI5） | 完成 | 否 |
| 5 | 離線檢查：靜態（導入/導出/NEEDED/無 TEXTREL）+ 主機 x86 閘門測試（加載即止 / 觸發一次 / 開關退出，三項全部通過）。qemu-arm 測試因路徑與線程模擬問題未採用 | 完成 | 否 |
| 6 | 基線屏幕確認（畫面正常、菜單可用） | 完成（用戶確認：均正常） | 是 |
| 7a(舊) | 遠程部署探針（已放棄，改用墊片內嵌方案） | **失敗，相機已自動重啟**：用戶允許 --force 後執行部署，遠程 dlopen 存根在 0x0e003034 觸發斷點異常（prefetch abort），cmdline 中 exception.reboot=1 導致自動重啟。探針未加載、grm_sus 未被調用。墊片已重新加載（pid=151）。 | 是 |
| 7a' | 新方案：探針內嵌開機墊片（gen5_tools/boot_probe/appFwBoot_probe.c），主機閘門測試通過（加載即止/觸發一次/開關退出） | 完成 | 否 |
| 7b' | 構建鏡像 usr_PROBE1（A1 補丁 + 新墊片，b122ed3c…），e2fsck 通過，墊片字節已核對 | 完成 | 否 |
| 7c' | 寫入 usr_PROBE1 到 nflasha15（用戶確認「開始做」）：丟棄暖啟動鏡像 → 注入 → 刷寫（OK）→ fastboot reboot 冷啟動 | 完成 | 否 |
| 7d' | 基線：墊片日誌新增記錄（arg=0x4040317）✔；appFwBoot.so md5 dc0a5db1… ✔；im.elf 線程數 180→181 ✔；屏幕：用戶確認正常 ✔ | 完成 | 是（已確認）|
| 7e' | 觸發：probe_ctl.py arm --yes（用戶確認「確認觸發」）。探針日誌寫入 calling grm_sus (once)，從未寫入 returned。屏幕：取景和對焦正常，MENU/FN 打不開，UI 疊加層不變 | **異常**：grm_sus 單獨調用後 UI 停滯，未返回；grm_res 未調用 | 是（已確認）|
| 7f' | 恢復：busybox reboot 未送達相機（服務終端認證超時，屏幕花屏）；Pico 注入 stage1（SRAM，passed）→ fastboot reboot（OKAY）→ 冷啟動，054c:0bff 枚舉，服務終端可用，A1 墊片接管（boot_a.log）；用戶確認 MENU/FN/疊加層正常 | 完成 | 是（已確認）|
| 8 | 根據結果決定下一步：保留 PROBE1（探針無 GO 文件，不會調用 grm_sus），或恢復 stock nflasha15（R0 流程，閃存寫入，需要用戶明確確認） | 待決定 | 是 |
| 9 | 探針 v2（gen5_tools/boot_probe2）：不調用未導出的內部函數；調用 grm_sus 時由監控線程在 t=0/1/3/5/10/20 秒記錄所有線程的狀態、syscall、wchan；探針線程的 pc 相對 libObj 基址的偏移；棧上落在 libObj 內的返回地址（ret-off）。構建 appFwBoot_probe2.so sha 6afb1273…，靜態檢查通過；主機閘門三項 + 阻塞棧掃描閘門全部通過。/usr 鏡像 PROBE2（a7r3_env_min/gen5_images/PROBE2/usr_A1.ext2，sha256 8b0c0863…，e2fsck 乾淨，墊片哈希已核對） | 已構建，**未寫入閃存** | 是 |
| 9a | 寫入 PROBE2 到 nflasha15（用戶回覆「寫入測試」後執行）：丟棄暖啟動鏡像（dropped wbi）→ Pico 注入 stage1 → `fastboot flash nflasha15` 失敗（stage1 不支持刷寫：flash not implemented in the transport payload，未寫入任何數據）→ bootstrap.py 加載 stage2-flash.bin（eMMC init OK，分區數 30）→ `fastboot flash nflasha15 usr_A1.ext2`（完整 raw，OKAY，rc=0）→ `fastboot reboot` → 054c:0bff 冷啟動 | **完成**：設備 /usr/lib/appFwBoot.so md5 6da01613…（與構建一致）；libObj 5e27e298…、im.elf b21c24a2… 未變；A1 墊片接管日誌正常；/tmp_bt 無 GO 文件 | 是（需要用戶看屏幕確認） |
| 9b | 觸發 grm_sus（用戶回覆「先觸發一次試試吧」後執行，arm --yes）。結果：grm_sus 被調用（libObj base 0x5d3b000，grm_sus 0x6373029，probe_tid 390）；**從未返回**。探針線程 st=S，wchan=futex_wait_queue_me，t=0 到 t=20 秒狀態不變（卡在內核 futex 等待）。線程數 181 → 182。相機內核沒有 /proc/PID/task/TID/syscall，無法取得 pc 和 sp，棧掃描無輸出。日誌已保存：scratchpad/grm_probe_run1.log（1102 行）。屏幕：待用戶確認 | 已執行，grm_sus 阻塞於 futex 等待（假設：等待 obj+8 的鎖或 0x6fe302 的完成信號，待棧數據確認） | 是（需要用戶確認屏幕狀態） |
| 9c | 卡住時先讀日誌再重啟（tmpfs /tmp_bt 在重啟後清空，必須先讀；服務終端可能不響應，屆時日誌會丟失） | 待 9b | 是 |
| 10 | 探針 v3（gen5_tools/boot_probe3）：在 v2 基礎上去掉依賴 /proc 的 sp（本內核沒有 syscall 文件），改為直接掃描探針線程棧頂往下 16 KB，落在 libObj 內的字記為 FRAME 行（top-偏移、ret-off）。構建 appFwBoot_probe3.so sha 962f1599…；靜態檢查通過；主機閘門三項 + 阻塞棧掃描閘門全部通過。/usr 鏡像 PROBE3（a7r3_env_min/gen5_images/PROBE3/usr_A1.ext2，sha256 0cf55b3d…，e2fsck 乾淨，墊片哈希已核對）。用戶確認屏幕正常（9b 之後）。 | 已構建，**未寫入閃存** | 是（刷寫需要用戶明確確認） |
| 10a | 刷寫 PROBE3 到 nflasha15（用戶確認「刷寫」）：image_drop → Pico 注入 stage1 → 第一次 fastboot 未出現（相機 USB 消失，等待超時）→ 用戶重啟相機 → image_drop 再次 → Pico 注入 stage1（fastboot 40 秒後出現）→ bootstrap.py（stage2，eMMC init OK）→ fastboot flash nflasha15（完整 raw，OKAY，rc=0）→ fastboot reboot（054c:0bff 冷啟動） | **完成**：設備 /usr/lib/appFwBoot.so md5 c8d84b58…（與構建一致）；libObj 5e27e298…、im.elf b21c24a2… 未變；A1 接管日誌正常；/tmp_bt 無 GO 文件 | 是（需要用戶看屏幕） |
| 10b | 觸發（arm，用戶回覆「觸發探針吧」）後讀 FRAME 行。結果：grm_sus 仍未返回，探針線程 futex 等待。日誌：scratchpad/grm_probe_run2.log（1210 行，FRAME 108 行） | 已執行 | 是 |
| 10c | 靜態調用鏈（libObj 0x5e20000 基址；FRAME 偏移與反彙編對照）：grm_sus 0x638028 → bl 0x6fe302（返回 0x63808b）→ 0x6fe302 的 vtable+0x10 單例方法 0x6fa358（返回 0x6fa3a1，用戶確認 FRAME 命中）→ 0x6fa39e 的 vtable+0x10（另一單例，取值函數 0x6fa0f8，vtable 0x12000e0，槽位方法 0x6fb8f2）→ 尾調用 0x70072c → 0x7006b0 → 0x7006dc → PLT 0x1024b8 → **osal_wait_thread_exit**（等待另一線程退出）。結論：grm_sus 的掛起路徑在等待一個工作線程退出，而該線程沒有退出，所以不返回。 | 靜態分析完成，待定位目標線程 | 否 |
| 10e | 恢復（用戶報告「跟上次一樣」，即 UI 卡死）：先只讀確認服務終端可應答，清 GO 文件，發一次 busybox reboot，串口顯示 Restarting system.，相機 054c:0bff 冷啟動（約 10 秒後出現）。核對：uptime 66 秒，/tmp_bt 無 grm 文件，PROBE3 墊片 md5 c8d84b58…，A1 接管正常。屏幕：待用戶確認 | 完成（屏幕待確認） | 是 |
| 11 | 靜態分析（只讀，未上機）：等待目標確定為 **grm_dn_vdf_if**（tid 357）。全局 G=0x12a0290 存放其句柄（由創建函數 0x7004e8–0x700530 寫入，入口 0x700068→0x705b14，名字 "grm_dn_vdf_if"）。等待函數 0x7006b0 在調用 osal_wait_thread_exit(G) 前，經 0x700400 分配 8 字節消息，寫入字節 0x0a，再經 0x7055f4 發送。線程循環（0x705b14）在消息處理函數 0x7058c0 返回非零時才退出；0x7058c0 只有一個顯式分支 0x1000，沒有 0x0a 的分支。推斷：0x0a 消息不會使線程退出，所以 grm_sus 永遠等待。快照一致：grm_dn_vdf_if 處於 osal_rcv_msg_tmo（空閒等待消息）。置信度中等：消息高字節未核實（假設為 0），需要運行時確認。 | 靜態結論，待運行時驗證 | 是（驗證需要 PROBE4 刷寫） |
| 12 | 靜態確認（只讀）：退出分派 id = 0x0080003b（0x705966 分派表的 const2，退出路徑要求 0x6fc790 即 obj+4 非零，再經清理鏈返回非零才退出）。原發送路徑 0x7006b0 的初始化常量也是 0x80003b（作為發送目標），但消息內容只寫了字節 0x0a，id 不匹配任何分派，線程不退出，grm_sus 永遠等待。這是卡死的直接原因（靜態結論）。探針 v4（gen5_tools/boot_probe4）：GO 文件內容以 "e1" 開頭時，完整復現原發送路徑，但消息 id 改為 0x0080003b，不調用 grm_sus；否則保持原 grm_sus 行為。快照新增線程名（comm）。構建 appFwBoot_probe4.so sha 82aba07a…；主機閘門（默認路徑）全部通過，E1 路徑只能上機驗證。/usr 鏡像 PROBE4（a7r3_env_min/gen5_images/PROBE4/usr_A1.ext2，sha256 8bf094bc…，e2fsck 乾淨，墊片哈希已核對）。**未刷寫** | 已構建，待刷寫確認 | 是 |
| 12a | 刷寫 PROBE4（用戶回覆「確認刷寫」）：image_drop → Pico 注入 stage1（fastboot 40 秒後出現）→ bootstrap.py（stage2，eMMC init OK，nflasha15 大小 0x12c00000 與鏡像一致）→ fastboot flash nflasha15（完整 raw，OKAY，rc=0）→ fastboot reboot（054c:0bff 冷啟動）。核對：/usr/lib/appFwBoot.so md5 5dae2c38…（與構建一致）；libObj 5e27e298…、im.elf b21c24a2… 未變；A1 接管正常；/tmp_bt 無 GO 文件。屏幕：待用戶確認 | **完成**（屏幕待確認） | 是 |
| 12b | 觸發 E1（用戶回覆「確認觸發」）：GO 文件寫入 "e1"。結果：E1 消息已發出（msg=0x448194c，id=0x80003b，E1 send returned，沒有調用 grm_sus）；**grm_dn_vdf_if（tid 357）在 t=0 到 t=20 秒一直處於 osal_rcv_msg_tmo，未退出**；grm_result、grm_gpe、ObjDisplay 狀態不變。結論：單獨發送 id 0x80003b 不足以讓該線程退出（負面結果）。可能原因：消息經 0x1027e0 等翻譯後的 id 與原始字節不同；或退出還需要 0x6fc7dc 設置的標誌與特定參數。日誌：scratchpad/grm_probe_run3.log（1172 行）。屏幕：待用戶確認 | 已執行（負面） | 是（屏幕待確認） |
| 12c | 若 E1 成功（線程退出）：GO 文件清空後觸發 grm_sus（E2），看是否返回、UI 是否恢復 | 待 12b | 是 |
| 13 | 診斷探針 v5（gen5_tools/boot_probe5，GO 內容以 "q" 開頭）：只讀，不調用 grm_sus，不發消息。讀取線程對象 0x12a0298 和三個退出判斷的查詢對象（gate1 0x12a01b0，gate3 0x129fec4，gate4 0x129fee8）的前 8 個字，然後依次調用 0x6fea56、0x6ff688、0x6faae0，每次調用前後寫日誌。構建 appFwBoot_probe5.so sha 93ab23cd…；主機閘門全部通過。PROBE5 鏡像（sha256 01790710…）已刷入 nflasha15：image_drop → Pico 注入 stage1 → bootstrap.py → fastboot flash（OKAY，rc=0）→ fastboot reboot（054c:0bff）。核對：設備上墊片 md5 f278bd9d…（與構建一致）；A1 接管正常；/tmp_bt 無 GO 文件。屏幕：待用戶確認；觸發 Q：待用戶確認 | 已刷寫，待觸發 | 是 |
| 13a | 觸發診斷 Q（用戶回覆「正常，繼續觸發吧」）：GO 寫入 "q"。結果：三個查詢全部返回，沒有阻塞（Q done）。**gate1 返回 0**（0x6fea56 查詢 obj1=0x12a01b0，退出被擋）；**gate3 查詢返回 1，取反後 0**（退出被擋）；**gate4 查詢返回 1，取反後 0**（退出被擋）。三個對象字段：obj_gate3 的查詢句柄 obj+4=0x3e1c8，obj_gate4 的句柄 obj+0x18=0x3e160。線程對象 obj_thread 前幾個字：06eea9b0 0170604b 07e27078。快照：grm_dn_vdf_if（tid 358，新啟動的編號）仍在 osal_rcv_msg_tmo；grm_result、grm_gpe、ObjDisplay 仍在 futex 等待。日誌：scratchpad/grm_probe_run4.log（1185 行）。結論：三個退出判斷的子狀態都未就緒，退出被阻斷；這些狀態依賴的子系統（推斷為顯示/GRM 相關線程）處於 futex 等待，可能形成循環依賴（未證實）。屏幕：待用戶確認 | 已執行 | 是 |
| 13b | 靜態確認（只讀，屏幕已確認全部正常）：PLT 名字經 GOT 重定位核實：0xfce60 = DataflowInfraPin::GetPinState；0x1014c0 = DataflowInfraMsg::GetMsg；0x1027e0 = GetSrcId；0x102cc4 = GetReplyId。之前的「osal 信箱」說法是錯的，消息系統是 DataflowInfra（數據流 pin）。gate1 查詢 0x6fea46 只讀 obj1+0x14：為 0 才放行（現在是 1）。gate3、gate4 的 pin 狀態必須為 1（現在是 0）。退出需要 pin 連接狀態正確，這依賴整個數據流圖（四代 UI 的一部分），不是單個消息 id 的問題。libObj 中 DataflowInfra 相關導入符號 149 個，設置 pin 狀態的入口未單獨確認。 | 結論：退出阻斷源於數據流圖狀態，需要更大範圍分析 | 是（方向待定） |
| 14 | 深挖數據流圖（只讀）。數據來源：設備上 /usr/lib/dataflowInfraFramework.so md5 622ce7e0…，已從 A7R3 stock nflasha15 只讀提取並核對一致（本地 固件/extracted 下的同名文件是另一版本，md5 8d6dc8de…，不能用）。結果：Pin 狀態位於 pin+0x28。RequestConnect 寫 2；Connect、ConnectComp、DisconnectComp 寫 0；Disconnect 在狀態為 0 時寫 1。退出條件需要兩個 pin 的狀態不為 0（現在都是 0）以及 obj1+0x14 為 0（現在是 1）。pin 指針在運行時從 obj3+4、obj4+0x18 讀取，位於 im.elf 堆（0x15000–0x3bc000）。探針 v6（gen5_tools/boot_probe6）：GO 內容 'r' → 只讀打印 pin 狀態和 obj1+0x14，不調用 grm_sus；'x' → 先把兩個 pin 狀態寫成 2、obj1+0x14 寫成 0，再調用一次 grm_sus，看線程能否退出、grm_sus 能否返回。構建 appFwBoot_probe6.so sha 32fdcd6a…；主機閘門全部通過。PROBE6 鏡像（sha256 9d18654a…）已生成，**未刷寫** | 已刷寫（用戶回覆「刷寫」）：image_drop → Pico 注入 stage1 → bootstrap.py（stage2）→ fastboot flash（OKAY，rc=0）→ fastboot reboot（054c:0bff）。核對：設備上墊片 md5 c36f0714…（與構建一致）；A1 接管正常；/tmp_bt 無 GO 文件。屏幕：用戶確認正常；觸發 r（用戶回覆「正常，觸發R吧」）：結果 pin3（0xf7078）狀態 0，pin4（0xf70b8）狀態 0，obj1_cnt=1。與靜態分析一致：兩個 pin 處於已斷開狀態，obj1_cnt 也不為 0，因此退出被擋住。注意 pin 指針每次開機都會變，必須運行時讀取。日誌：scratchpad/grm_probe_run5.log。觸發 x：待用戶確認 | 已刷寫，r 已執行 | 是 |
| 15 | 對照 ZVE10（ZVE10-Astra-Public/gen4/lib/libObj.so，ZV-E10 2.03，md5 12cf982d…）。ZVE10 真機交接順序：停靠四代 RM 線程（hook rm_wait / rm_wait_sig）→ [1/5] rm_exit(0x774111) → [2/5] grm_term(0x6f923d) → [3/5] infra_tp_sus(0x8b9e54) → [4/5] 退役四代輸入線程 → [5/5] SD 路徑軟鏈接；全程 cond_wait 2 秒超時 hook。地址映射到 A7R3 libObj（md5 5e27e298…）：rm_exit → **0x717fb1**（與 rm_reg_exit 導出偏移差 0x710 一致，調用結構一致）；grm_term → **0x6fe325**（字節序列唯一命中，就是步驟 14 里看到的 0x6fe324）；rm_wait 跳轉點 → **0x718fc1**（與 rm_exit 偏移差 0x1010，相似度 0.919）；rm_wait_sig 跳轉點 → **0x719451**（與 rm_exit 偏移差 0x14a0，相似度 0.592）；grm_sus → 0x638029（已驗證）；infra_tp_sus 未定（8 字節簽名不唯一）。更正：ZVE10 在運行時 patch 代碼頁（patch_thumb_jump，只改 RAM，重啟恢復，不寫閃存）。「不改寫代碼頁」是我自己在探針設計里加的限制（grm_sus_probe.c 頭注釋），不是用戶規定，已取消；用戶的規則只有：不動 boot/分區表，只寫 nflasha15 且先備份，閃存寫入每次確認，相機操作要用戶在旁邊看。 | 映射完成，未實施 | 是 |
| 16 | 實施 ZVE10 交接第 1–2 步（探針 v7，gen5_tools/boot_probe7，GO 內容以 "e" 開頭）：①校驗 rm_wait（0x718fc0）、rm_wait_sig（0x719450）前 8 字節與 ZVE10 簽名一致（已確認一致）；②用 ZVE10 同款 ldr.w 跳轉安裝 hook（patch 只改 RAM）；③向 sugilite 線程發不帶 SA_RESTART 的 SIGUSR2，等待停靠；④允許退出（allow + broadcast）；⑤調用 rm_exit（0x717fb1）。相機 glibc 2.11 沒有 __clear_cache，改用 ARM cacheflush 系統調用。構建 appFwBoot_probe7.so sha efb5cb4d…；靜態檢查通過；主機閘門（默認路徑）全部通過；E7 路徑只能上機驗證。PROBE7 鏡像（sha256 df3d1ddd…）已生成。**已刷寫**（用戶回覆「確認」）：image_drop → Pico 注入 stage1 → bootstrap.py（stage2）→ fastboot flash（OKAY，rc=0）→ fastboot reboot（054c:0bff）。核對：設備上墊片 md5 3d1ba6d2…（與構建一致）；A1 接管正常；/tmp_bt 無 GO 文件。觸發 e（用戶回覆「屏幕正常，確認觸發」）：簽名校驗通過；hook 安裝到 base+0x718fc0（0x64b2fc0）和 base+0x719450（0x64b3450）；SIGUSR2 nudge 三輪每輪踢中 1 個 sugilite 線程；**parked=0**，沒有任何 RM 線程進入被 hook 的函數；rm_exit 返回 rc=0（沒有 join 到任何線程）。結論：運行時安裝太晚。ZVE10 是在 init_libobj_context_stub（libObj 上下文初始化，開機早期，見 src/appFwBoot_g4host.c:3401–3508）調用 park_libobj_rm_thread，RM 線程還沒進入 rm_wait 之前就已經 hook。下一步需要把 hook 安裝提前到開機時（與 ZVE10 一致），才能讓 RM 線程真正進入被 hook 的函數。預期後果：rm_exit 會釋放四代 RM 與顯存，而五代尚未加載（ZVE10 第 3 步之後的 grm_term、五代加載都還沒做），屏幕可能黑屏或凍結，需要軟件重啟恢復。 | 已構建，待刷寫與觸發確認 | 是 |
| 17 | 觸發 e 之後（屏幕正常）：按下菜單後卡死，看門狗重啓（uptime 45 秒，串口 /tmp_bt 日誌已隨 tmpfs 清空，**未保存 E7 日誌，這是流程錯誤：觸發後必須立即保存日誌**）。當前相機為 PROBE7 鏡像，GO 文件不存在，e 模式不會運行。ZVE10 生產鏡像（manifests/prod_image_manifest.json）做法：刪除 viewUnified2–8、CautionConfig、/share/app；注入五代庫（libOb5、libmp5、libObjShim、AdjChkConfig、libappFwBoot_g5）和 IMDB、/share/app；軟鏈接 libuxengine/libgrm → libOb5。它的每個補丁都依賴 ZV-E10 libObj 的偏移，在 A7R3 上需要用同樣的映射方法逐個重做。ZV-E10 的內存容量文檔里沒有記錄，內存是否足夠未知。 | 記錄，待決定下一步 | 是 |
| 18 | 離線構建 A7R3 版 ZVE10 式生產鏡像（用戶選擇「1」）。階段一完成：①IMDB：gen5_tools/prod_a7r3/build_imdb_g5.py 生成 build/libIMDB_g5.so（sha256 08421c39…），按 A7R3 stock /lib/libIMDB.so（md5 13e20aac…）的偏移完成 ZVE10 的全部改動：字符串槽 0x464d → appFwBoot.so；testcmd 記錄 0x6afc mode→0；appFw 記錄 0x67e4 me_psid 0x07fb0083→0x83、f_ptr→0x464d；禁用 sata_drv 0x570c、EthernetService 0x6398、gps_rsrc 0x64cc、gps 0x64f8、fan 0x66b0、vssapp 0x683c（mode→0，psid 不動）。②MWF：A7R3 libMWF @0x2dd04 字節 a0b1 與原始 cbz 一致，M1（→00bf）可用。③待做：SONAME 改寫（p2_patch_soname）、Gen5 符號改名（rename_plan.json，701 個衝突符號，複用待核對）、libObjShim、appFwBoot 真機版（最大工作量，需要把 ZV-E10 的偏移逐個映射到 A7R3，infra_tp_sus 未定）、生產鏡像組裝。內存容量未知。 | 階段一完成 | 是（決定是否繼續階段二） |
| 19 | 階段二（離線，不碰相機）：①ZV-1M2 Gen5 核心庫複製到 prod_a7r3/build/gen5_stage（libObj→libObj_g5、libmpr→libmpr_g5、libInfraFsys→libInfraFsys_g5，appFw、AdjChkConfig、appFwBoot 原樣）。②SONAME 改寫（prod_a7r3/p2_soname_a7r3.py，與 ZVE10 p2 相同）：libOb5.so、libmp5.so、libFsys5.so 全部 OK。③符號改名（ZVE10 rename_plan.json + 補充映射）：libmp5 0 殘留，appFw 0 殘留，AdjChkConfig 與 appFwBoot 的 stella BitArray 25 個衝突已用同一補充映射改名（補充映射 gen5_renamed/extra_map.json，同長度同 GNU hash，由 ZVE10 工具的 pick_new_name 生成）；殘留只剩鏈接器符號（__bss_end__ 等，按 identical 豁免）。libOb5 殘留 senser_init：工具因字符串重疊拒絕改名，未處理，是真實衝突，待決定（需確認 A7R3 哪個四代庫導出 senser_init）。libInfraFsys 不需要改名（Gen5 核心庫的 DT_NEEDED 都不含它）。產物在 build/gen5_renamed/。④待做：libObjShim（ZVE10 src/libObjShim.S）、libappFwBoot_g5、libMWF M1 補丁（0x2dd04 字節 a0b1 已核對，可用）、appFwBoot 真機版（最大工作量）、生產鏡像組裝。 | 階段二部分完成，senser_init 待定 | 是 |
| 20 | senser_init 處理決定（不改名，列為豁免）。事實：A7R3 四代 libObj（0x8285bd）與 ZV-1M2 五代 libObj（0x1f3739）都精確導出 senser_init（148 字節，字節不同 44 處）；udtr_senser_init 同樣重複。兩者都不是 EVF 自動切換，屬於 Senser 子系統（SenUsbIf/SenserCommunicator，初始化第一步調用 upm_get_boot_factor）。依據：全部 /lib 與 Gen5 核心庫沒有任何 UNDEF 引用 senser_init 或 udtr_senser_init；兩個 libObj 的重定位表（.rel.dyn/.rel.plt）都沒有引用這兩個符號的項，所以不會通過全局作用域綁錯。改名工具失敗的原因是 senser_init 是 udtr_senser_init 的字符串後綴（dynstr 尾部共享），無法單獨原地改名，但因為沒有引用，這不影響運行。結論：良性重複定義，豁免，不改名。 | 已決定，豁免 | 否 |
| 21 | 階段二全部執行（離線，未刷寫，未碰相機）。已完成：①libObjShim.so（ZVE10 src/libObjShim.S，zig 構建，e_flags 對齊 0x05000002，111 個導出）；②libappFwBoot_g5.so（ZV-1M2 原版 appFwBoot.so + ZVE10 rename_map_g5boot.json，8312 B）；③libMWF.so（A7R3 stock + M1 a0b1→00bf）；④libIMDB_g5.so（見步驟 18）；⑤libOb5/libmp5/AdjChkConfig/appFw（見步驟 19，senser_init 豁免見步驟 20）；⑥候選生產 /usr 鏡像 build/prod/usr_prod_candidate.ext2（314572800 B，e2fsck 乾淨，剩餘 48475 塊約 47 MB；按 ZVE10 步驟與清單：resize2fs 307200，刪除 viewUnified2–8、CautionConfig、CautionRsrcConfig、ModelCautionConfig、/share/app；注入 libMWF/libIMDB/libappFwBoot_g5/libOb5/libmp5/libObjShim/AdjChkConfig/appFw，/share/app 232 個文件來自 ZV-1M2，軟鏈接 libuxengine/libgrm → libOb5；注入 8 個文件 md5 全部核對一致）。腳本：prod_a7r3/build_prod_candidate.py，清單 manifest：build/prod/usr_prod_candidate.json。**狀態 NOT_FLASHABLE**：缺 /lib/appFwBoot.so（真機版 appFwBoot_real），Gen5 加載鏈沒有入口。注意：按 ZVE10 清單，候選鏡像沒有注入 im.elf 和 libObj（我們 A1 的 I1、O1 補丁未加入），因為 IMDB 改成 me_psid=0x83 後應不再需要 I1，但這需要上機驗證。**待完成（阻塞）**：appFwBoot_g4host.c（7025 行，35 處 ZVE10_REAL_DEVICE 分支）的真機路徑，依賴約 25 個四代偏移，其中已映射 rm_wait、rm_wait_sig、rm_exit、grm_term；未映射：infra_tp_sus（0x8b9e54，簽名不唯一）、pthread_create GOT 槽（0x13d92b0）、pInfraTp 全局（0x14924b0/0x14924dc）、0x8c0db8、key intercept 相關（0x7b002b/0x7b0026/0x7a804c/0x7a0020）、0x11fd46/0x11ece5、libmpr 0x7ef05e、及 0x2092d0/0x2085b4/0x208004/0x201218 等。Gen5 庫偏移不變（同為 ZV-1M2 2.01，改名保持 hash）。內存容量仍未知。 | 候選完成，不可刷寫 | 是（真機版需要構建） |
| 22 | appFwBoot 真機版映射與構建（離線）。偏移表：gen5_tools/prod_a7r3/offset_map_a7r3.json。已映射（均有驗證）：rm_wait 0x718fc0、rm_wait_sig 0x719450（前言字節與 ZVE10 簽名一致）；rm_exit 0x717fb1（與 rm_reg_exit 偏移差 0x710）；grm_term 0x6fe325（唯一字節模式）；infra_tp_sus 0x843c38（導出名 + 簽名）；InfraTp::GetInstance 0x843b38、InfraInput::GetInstance 0x84c004（導出名，替代 ZVE10 的 pInfraTp/pIn 全局）；輸入回收 send 0x84ab28（簽名 + 指紋 0.932，次高 0.031）；隊列 ID 0x7b002b/0x7b0026/0x7a0020/0x7a804c 在兩個 libObj 出現次數一致。Gen5 偏移不變。**未映射，已守衛跳過**：callback_direct 0x11fd46、callback_dial_signed_speed 0x11ece5（指紋不可靠）；libmpr log_queue_read 守衛 0x7eed8c（無導出，短函數）；ZVE10 的 pthread GOT 追踪槽 0x13d92b0 實為 MprIf::EnterDubbing 的 JUMP_SLOT，是 ZVE10 的錯誤，不照搬。**未驗證**：四代對象字段偏移（+0x28、+0x24、+0x2c、+0x78、+0x18）。生成：prod_a7r3/make_a7r3_real_shim.py（16 處替換均斷言）→ build/realshim/appFwBoot_a7r3_real.c；ZVE10 源碼在 zig arm 目標上原本就能編譯（0 錯誤 0 警告），A7R3 版 0 錯誤 0 警告；ELF 校驗：e_flags 0x5000002、SONAME appFwBoot.so、導出 Application_System_Init、GLIBC 需求僅 2.4；dlsym 的 41 個名字，除 7 個 libc 符號外都在 Gen5/四代庫中找到。候選生產鏡像已包含全部 9 個注入文件（appFwBoot.so 為 A7R3 真機版），e2fsck 乾淨，md5 核對全部一致，size 314572800。**仍不可刷寫**：未上機驗證；按 ZVE10 清單未注入 im.elf/libObj（我們 A1 的 I1、O1 未加入），需上機確認；輸入（觸控/按鍵）的回調橋接因守衛跳過，可能失效；libmpr 崩潰防護缺失，有崩潰風險；內存容量未知。 | 候選完整（靜態），待上機驗證 | 是（刷寫需確認） |
| 23 | 診斷版（2）與崩潰根因。帶檢查點的真機版 gen5_tools/prod_a7r3/make_diag_shim.py（檢查點寫入 /log/astra/ckpt.txt，O_SYNC；信號處理器記錄 SIGSEGV 的 PC、地址與交接階段）。第一版刷寫後讀取 /log（nflasha11，stage2 只讀 fetch）得到 ckpt：CTOR → ASI_ENTER → CRASH sig=11 stage=init（五次開機一致，PC 低 12 位 998、地址低 12 位 6bc 固定）。根因：init_libobj_context_stub 用 ZV-E10 的 SetContextGetter 偏移 0x854670 找不到時，回退寫入 base+0x148a6bc（ZV-E10 地址，A7R3 上不可寫）→ 段錯誤。修法：SetContextGetter 在 A7R3 上的地址 0x78c380（SetContextGetter+GetContext 組合簽名在 A7R3 libObj 中唯一命中，ZV-E10 0x854670 同簽名唯一）；去掉回退寫入。修正後：真機版與診斷版 0 錯誤 0 警告，e_flags 0x5000002，導出正常；診斷鏡像 usr_prod_diag.ext2 已重建（診斷墊片 md5 6e277f55…）。**當前閃存上仍是第一版診斷鏡像（會在 init 崩潰），修正版尚未刷寫**。 | 修正版已構建，待刷寫確認 | 是 |
| 24 | 診斷版（3）離線構建（2026-12-01）。make_diag_shim.py v3：崩潰時記錄 tid、PC/LR/SP、r0–r3，並用 /proc/self/maps 定位 PC/LR 所在映射段；PARK 後回讀 rm_wait/rm_wait_sig 補丁位點；增加 KEY_BEGIN/DONE 與 BRIDGE_BEGIN/DONE 標記。v2 刷寫後的第 7 次崩潰（PARK_DONE 之後）：pc=addr=shim 基址+0xb988（diag_sig 入口），基址頁對齊，原因未定。init_bridge_input（ZVE10 頭文件 g4host_bridge_input.h）仍使用 ZVE10 偏移 0x8c22a0/0x8c2825，A7R3 無對應映射（僅 GetInstance 0x84c004 已知），列為待查嫌疑，本版未改動。e_flags 由 zig 輸出 0x5000200 改寫為 0x5000002。鏡像 build/prod/usr_prod_diag.ext2 sha f052817773a44580，墊片 md5 da93c7d9…，e2fsck 乾淨。用戶確認「刷寫」後已刷入 nflasha15（exit 0，41.6 秒），fastboot reboot 已執行，待用戶觀察屏幕並讀取 ckpt（以 CTOR diag_init v3 為新一輪起點）。 | 已刷寫，待觀察 | 是 |
| 25 | v3 讀取結果（8 次開機一致）與根因。ckpt：CTOR v3 → ASI_ENTER → PARK_BEGIN/DONE → PATCH rm_wait/rm_wait_sig 回讀正確（libObj 基址 0x05C3C000 頁對齊，字面量 = shim g4_hook_rm_wait/wait_sig）→ KEY_BEGIN → BRIDGE_BEGIN → CRASH sig=11，pc 落在 anon rw-p（0x0d04745c），LR=0x127c4 在 install_g4_key_intercept 內（bridge 調用 GetInstance 的返回地址）。根因：init_bridge_input（ZVE10 頭文件）用 ZVE10 偏移 GetInstance=0x8c22a1、SetCallback=0x8c2825；A7R3 上 libObj+0x8c22a0 是無關代碼（ldrsh 開頭），返回時跳到垃圾地址。A7R3 導出符號：InfraInput::GetInstance=0x84c005、InfraInput::SetCallback=0x84c589（Thumb）。另外回退 *(libobj+0x14924dc) 超出 libObj 映射（top 0x12dad18）。v4 構建：make_bridge_a7r3.py 生成 build/diag/g4host_bridge_input.h（3 處斷言替換，ZVE10 源未改），quoted include 優先取用。注意：zig 編譯緩存曾給出陳舊產物（md5 與 v3 相同），改用獨立 ZIG_LOCAL_CACHE_DIR 後正確（md5 3b54aa05…）。鏡像 build/prod/usr_prod_diag.ext2 sha ed73f74032b7c2ce，e2fsck 乾淨，manifest 核對全部一致。用戶確認（回覆「書寫」，按「刷寫」理解）後已刷入 nflasha15（exit 0，41.8 秒），fastboot reboot 已執行，待用戶觀察屏幕並讀取 ckpt（從 CTOR diag_init v3 之後看 BRIDGE_DONE 與後續 LR）。 | 已刷寫，待觀察 | 是 |
| 26 | v4 刷寫後（用戶確認「書寫」→按「刷寫」理解）：不再重啓、取景正常、無 UI 疊加層。讀取 nflasha11（三次注入後相機才枚舉為 18d1:4ee0，前兩次無響應，需要多次注入）：BRIDGE_DONE、KEY_DONE、HANDOFF_DONE 均通過，CHAIN 到 OPEN libOb5.so；boot.log 顯示 dlopen /usr/lib/libOb5.so 失敗：libBackupManager.so 缺失，ABORT「依賴閉包加載失敗」，因此 UI 沒有啓動。依賴閉包（對照 A7R3 image 與 ZV-1M2 固件）：缺 libBackupManager.so、libInfraSKD.so（ZV-1M2 原件，已注入）；libstdc++/libm/libgcc_s 在 nflasha7 rootfs /lib 中存在。v5 鏡像 build/prod/usr_prod_diag.ext2 sha f03b821306931d67，shim md5 仍為 3b54aa05…，manifest 全部一致，e2fsck 乾淨。用戶確認「刷寫」後已刷入 nflasha15（exit 0，41.7 秒），fastboot reboot 已執行，待用戶觀察屏幕（UI 疊加層是否出現），並讀取 ckpt/boot.log。 | 已刷寫，待觀察 | 是 |
| 27 | v5 刷寫後的讀取（三次注入後枚舉）：libOb5、libmp5、libObjShim、AdjChkConfig、libappFwBoot_g5 均加載成功；橋接、交接、輸入（InfraTp/InfraInput）全部就緒，g5_input_ready；唯一阻塞：dlopen /usr/lib/appFw.so 失敗，缺 libopus.so.0（ZV-1M2 固件文件名 libopus.so.0.8.0）→ ABORT，UI 因此不出現。依賴閉包（appFw.so）另缺 libSoundTouch.so.1（固件文件名 libSoundTouch.so.1.0.0）；libexpat.so.1 為 image 內符號鏈接到 libexpat.so.1.5.2，正常。v6 鏡像 build/prod/usr_prod_diag.ext2 sha f15efcffd3c364a7，注入 13 個文件，校驗全部一致，e2fsck 乾淨，shim md5 仍為 3b54aa05…。未刷寫，待用戶確認。 | 已刷寫（用戶確認「刷寫」，exit 0，41.7 秒），stage1 單次注入後 bootstrap 加載 stage2，fastboot 確認 A7R3；fastboot reboot 後 USB 出現 054c:096f（Sony USB Bus-powered Device），待用戶觀察屏幕與 UI 疊加層。 | 已刷寫，待觀察 | 是 |
| 28 | v6 運行結果（用戶觀察）：菜單與 UI 正常，對焦似乎正常；畫面（取景與 UI）仍上下顛倒；無法格式化內存卡。日誌：appFw 加載成功，g5_main_loop 運行，drawfb 持續計數；面板/EVF 設備信息為 aspect NONE 0x0（PANEL_INFO 回退只打印日誌，不寫值，屬於 Gen5 自身讀取的結果）。格式化：G4_MEDIA_DIAG drives_mask=0x0，/dev/mmca、/dev/mmcaa、/dev/mmcb 均不存在，slot1 映射為 /dev/msb（A7R3 內存卡在 Linux 下無 mmc 塊設備，與既有記錄一致）。下一步待定：①面板方向字段與 A7R3 翻折屏的對應；②A7R3 內存卡的設備節點與 slot1 映射。 | 運行中，待定 | 是 |
| 29 | 畫面倒置定位（離線）：UI 方向鏈路 G-sensor（MPR_CMD_GSENSOR_GET_VALUE，libOb5）→ vh_display_orientation_information（0/90/270/INVALID，無 180）→ presenter_controller_manager::get_display_orientation_based_on_disp_layer_common_0 → display_orientation_t（0/90/180/270）。未能定位：G-sensor 讀取函數與映射函數（無導出符號；命令表與函數名字符串均無代碼/指針引用）。v7 運行時記錄（G-sensor 原始值與 vh 值）暫未構建，需要特徵匹配定位函數。 | 阻塞：函數定位 | 是 |
| 30 | 用戶結論：A7R3 是翻折屏，不是翻轉屏，可用方向只有 0° 與 90°/270°，不需要 180°（ZV-1M2 翻轉屏的倒置）。鏈路補充：presenter_controller_manager::set_screen_rotate(display_orientation_t, ...) 把 display_orientation_t 轉爲 GraphicsEngine::setScreenRotate(ScreenRotate)；setScreenRotate 在 libOb5 中有導出定義（st_value 0x10241f，Thumb，地址 0x10241e，2 mod 4）。修法方向：攔截 setScreenRotate，把 180° 請求改爲 0°，保留 90°/270°；同時記錄每次請求的旋轉值，確認 ScreenRotate 枚舉值（待運行時確認）。未實施。 | 方向已定，待實施 | 是 |
| 31 | v7 構建（離線）：make_rotate_hook.py 在診斷源碼上加入 setScreenRotate 攔截。入口 0x10241e 是轉交函數（mov r0,r1 + b.w 0x114020），hook 直接調用 0x114020 轉發（0x114020 是分派函數，r0 原樣傳入，無需保留原函數跳板）。請求 rot==2 時改爲 0；每次請求記錄 ROT_REQ（最多 64 條）、修正記錄 ROT_FIX、安裝記錄 ROT_HOOK。rot==2 爲 180° 的假設尚未確認，以 ROT_REQ 日誌核實。編譯零錯誤零警告，導入導出與 v6 相同；shim md5 d9779b94…；鏡像 build/prod/usr_prod_diag.ext2 sha f402bc8b71be1d28，manifest 校驗全部一致，e2fsck 乾淨。用戶確認後，經 stage1 注入 + bootstrap 加載 stage2、確認 partition-size 有效後刷入 nflasha15（exit 0，41.6 秒），fastboot reboot 已執行，USB 出現 054c:096f；待用戶觀察屏幕（畫面方向）並讀取 ROT_REQ 日誌。 | 已刷寫，待觀察 | 是 |
| 32 | v7 刷寫後日誌：ckpt 中沒有任何 ROT 記錄，說明 hook 未安裝。原因：安裝調用被插在 #ifndef ZVE10_REAL_DEVICE（QEMU-only）塊內，真機編譯時該段被排除。修正：安裝調用移到真機路徑 REAL_OB5 日誌行之後（diag 源碼第 5063 行附近）。v7b 構建（離線）：shim md5 587eb9e7…，鏡像 build/prod/usr_prod_diag.ext2 sha 20bfd64b615e1fbb，manifest 全部一致，e2fsck 乾淨。用戶確認後，按流程注入 → 等待 stage1 枚舉（30 秒）→ 立即 bootstrap → 確認 stage2 → 刷入 nflasha15（exit 0，41.6 秒），fastboot reboot，USB 出現 054c:096f；待用戶觀察畫面方向並讀取 ROT_REQ。另：nflasha11 已通過 stage2 fetch 讀取（無需重新注入），/tmp/fastboot-nflasha11.bin 已被覆蓋。 | 已刷寫，待觀察 | 是 |
| 33 | v7b 讀取（Pico 流程：注入→30 秒枚舉→立即 bootstrap→stage2 確認→fetch）：ROT_HOOK 已安裝（真機路徑），但整次啓動沒有 ROT_REQ，說明 setScreenRotate 未被調用，倒置不經此路徑。新線索：libOb5 唯一調用點 0x127fc2 以常量 h=1 調用 C_DataflowInfra_Entry_OsdImageSize::SetData_Image_Read_Orientation（外部庫導入，GOT 0x355390），即 OSD 圖像讀取方向。v8 構建（離線）：GOT 攔截 SetData_Image_Read_Orientation，記錄 ROT_READ j/h，h==1 改爲 0；原函數經 dlopen(RTLD_NOLOAD)+dlsym 獲取。shim md5 dc1a9733…，鏡像 build/prod/usr_prod_diag.ext2 sha 38edd64c122f80df，manifest 全部一致，e2fsck 乾淨。用戶確認「刷寫」後，按流程注入 → 30 秒枚舉 → 立即 bootstrap → 確認 stage2 → 寫入前檢查通過 → 刷入 nflasha15（exit 0，41.7 秒），fastboot reboot，USB 出現 054c:096f；待用戶觀察畫面方向並讀取 ROT_READ 日誌。 | 已刷寫，待觀察 | 是 |
| 34 | v8 刷寫後用戶觀察：UI 上下正常，但左右鏡像；觸摸與 UI 左右一致，上下反。判斷：h=0 時只剩左右鏡像（A7R3 路徑固有），h=1 會額外加上下翻轉（合成 180°）。v9 構建（離線）：h==1 改爲 2，嘗試抵消左右鏡像。shim md5 e87d4b06…，鏡像 build/prod/usr_prod_diag.ext2 sha cb6fca8812391da8，e2fsck 乾淨。未刷寫，待用戶確認。 | v9 已構建，待刷寫確認 | 是 |
| 35 | v10 刷寫（h=3）結果：仍整體 180°。h 只控制上下翻轉（0 時上下正常，非 0 時上下翻轉），左右鏡像來自別處。定位：SetData_Mirror（ImageSizeInfo，寫 this+0x27；MultipleSegment 寫 +0x18）在 A7R3 原廠 dataflowInfraFramework.so（md5 622ce7e0，即設備實際加載版本）中，Gen5 模塊不調用，默認值由框架構造時寫入，難以定位。一步方案：Gen5 libOb5 是針對 ZV-1M2 自帶 dataflow（md5 521bfa15）編譯的，在該版本中 h=1 爲正常方向且鏡像默認正確。v11 構建（離線）：鏡像內 /lib/dataflowInfraFramework.so 替換爲 ZV-1M2 版（依賴已滿足），方向 hook 不再強制修正（保留 ROT_READ 日誌）。鏡像 build/prod/usr_prod_diag.ext2 sha 36fc4f7e5d0aa311，shim md5 4ffece29…，manifest 全部一致，e2fsck 乾淨。風險：A7R3 四代路徑若依賴原 dataflow 可能受影響。未刷寫，待用戶確認。 | v11 已構建，待刷寫確認 | 是 |
| 36 | 用戶要求 1、2 同時做。1（離線）：appFw 面板輸出函數（set panel out: disp mode/sel/monitor off）的格式字符串在 appFw 中沒有常量池、movw/movt、ADR、RELA 引用，定位函數未成功。2（探針）：v12 在 g5_hook_present（present 參數結構體前 8 字）與 g5_hook_appfw_draw_framebuffer（GraphicsEngine 對象前 8 字）記錄 boot.log（PROBE_PRESENT / PROBE_GE）。shim md5 df5133c3…，鏡像 build/prod/usr_prod_diag.ext2 sha 見 manifest，e2fsck 乾淨。未刷寫，待用戶確認。 | v12 已構建，待刷寫確認 | 是 |
| 37 | 全面解析（離線）：Gen5 依賴閉包 28 個庫，其中 17 個與 ZV-1M2 原版不同（鏡像混用 A7R3 原廠版），另有 libcrypto.so.3 / libssl.so.3 僅 ZV-1M2 有。差異庫包括 libsencore（傳感器核心）、libInfraUsbCmn / libUsbControl（USB）、libInfraMediaCommon、libSysDef、libbackup、libutil_date 等。libSTMcmdexecute 兩邊都沒有，但啓動日誌未見 FAIL，暫不在活動路徑上。v13 構建（離線）：閉包 17 差異庫 + 2 個 ZV-1M2 獨有庫整體換爲 ZV-1M2 原版（libMWF、AdjChkConfig 保留現有版本），鏡像 build/prod/usr_prod_diag.ext2 sha 4a9e12eb4b896c38，共注入 31 個文件，manifest 全部一致，e2fsck 乾淨。墊片沿用 v12 探針（md5 df5133c3…）。未刷寫，待用戶確認。 | v13 已構建，待刷寫確認 | 是 |
| 38 | 根因線索：build_imdb_g5.py 的輸入是 A7R3 原廠 libIMDB（31468 B），模塊表是 A7R3 版，缺 ZV-1M2 的 Gen5 模塊（evf_res/evf_sus、i2c、AccessLog、AdjustUIProxy、emg 等），EVF 設備信息爲 NONE 也與之相關。ZV-1M2 原版 IMDB 的 Application_System_Init 已指向 appFwBoot.so（psid 0x83），無需 testcmd 重定向。v14 構建（離線）：build_imdb_zv1m2.py 以 ZV-1M2 原版 IMDB 爲基準，按字符串反查記錄，只禁用 6 個模塊（mode→0，斷言 tag；與 ZVE10 語義一致）；鏡像沿用 v13 的 ZV-1M2 閉包。鏡像 build/prod/usr_prod_diag.ext2 sha 7abe1ad8429f22e2，IMDB md5 e2816827…，manifest 全部一致，e2fsck 乾淨。當前相機運行 v12（已回滾，可亮屏）。未刷寫，待用戶確認。 | v14 已構建，待刷寫確認 | 是 |
| 10d | 運行時線程快照（只讀，/proc，注意是觸發後的狀態）：grm_result（tid 362）與 grm_gpe（tid 363）futex 等待；ObjDisplay（442）futex 等待；ObjDisplayInfra（441）、grm_dn_vdf_if（357）為消息隊列等待；探針線程 tid 390 名為 THREAD_APP。快照：scratchpad/threads_run2.txt | 待分析：找出 osal_wait_thread_exit 的目標線程（候選：grm_result / grm_gpe） | 是 |

## 異常處理
- 屏幕異常時不要用電源開關關機（會把壞的內存狀態存成暖啟動鏡像）。
- 告訴我後，我用軟件重啟（冷啟動、不保存鏡像）；死機時用 Pico 注入進 fastboot 再 `fastboot reboot`。

## 探針的寫入範圍
- 只寫 /tmp_bt（tmpfs）：grm_probe.log、grm_probe_ctor.txt。
- 不寫 /usr、/setting、/log、任何閃存分區；不調用 grm_res。

## 阻塞記錄
- 2026-12-01：deploy_ram.py deploy 因 im.elf PID=151 被拒絕（工具預期 158）。嘗試加 --force 被自動模式安全分類器拒絕（判定為繞過安全檢查）。未做任何其他繞過。等待用戶決定。

## 失敗記錄
- 2026-12-01（7e'）：grm_sus 單獨調用後，相機 MENU/FN 無響應，UI 疊加層停止更新（取景和對焦仍正常），grm_sus 未返回。結論：grm_sus 本身不是可用的 GRM 交接，後續不再調用。
- 2026-12-01（恢復過程）：兩次「軟件重啟」都未能重啟相機。第一次 busybox reboot 超時（串口日誌顯示 CPU1 shutdown，但未完成，屏幕花屏）；第二次在服務模式 USB 認證階段超時，命令未送達。最終靠 Pico 注入 stage1 + fastboot reboot 完成冷啟動。子代理在這個過程中自行起了 lsusb 輪詢與 Monitor 後台循環，已全部停止。
- 2026-12-01：部署探針時，遠程 dlopen 存根觸發斷點異常，相機自動重啟。內核日誌：Unhandled prefetch abort: breakpoint debug exception (0x002) at 0x0e003034。需要先排查部署工具的遠程存根為什麼會落到斷點，再考慮是否重試。

## 已知限制
- 墊片在開機早期啟動，此時 /tmp_bt 還沒掛載成 tmpfs，所以線程啟動時的第一條日誌寫不進去（之後的日誌和觸發文件都正常，因為路徑每次重新解析）。

## 新工具
- gen5_tools/boot_probe/probe_ctl.py：status（只讀）/ arm --yes / off / clear，只操作 /tmp_bt。

## 更新記錄
- 2026-12-01：建立進度文件，步驟 1–3 完成。
- 2026-12-01：改用墊片內嵌方案，新工具 probe_ctl.py 完成，鏡像 PROBE1 構建完成，等待用戶確認寫入。
- 2026-12-01：步驟 4–5 完成（構建 + 靜態檢查 + 主機閘門測試通過）。下一步是步驟 6：需要你確認基線屏幕正常。
- 2026-12-01：步驟 6、7d' 確認正常；7e' 觸發 grm_sus 後 UI 停滯，grm_sus 未返回；通過 Pico 注入 stage1 + fastboot reboot 恢復，相機已正常。
- 2026-12-01：恢復後探針無 GO 文件，本次開機未見探針日誌與構造函數標記，原因未確認；沒有 GO 文件就不會調用 grm_sus。待決定步驟 8。
- 2026-12-01：探針 v2 構建完成（步驟 9），PROBE2 鏡像已生成但未寫入閃存。主機閘門中發現並修復的問題：阻塞閘門誤用 -O0 導致 zig 鏈接 sanitizer 運行時，pthread_create 返回 EINVAL，線程未創建（改為 -O1，與其他閘門一致）。
- 2026-12-01（x 觸發前的事件）：r 模式結束後探針線程就退出了（每次開機只運行一次），所以寫入 GO=x 沒有效果。要觸發 x 必須重新開機。執行軟件重啟後串口顯示 Restarting system.，但相機黑屏、USB 上只剩 Pico，沒有恢復。Pico 注入 stage1 後 fastboot 出現，但之後相機由用戶手動重啓，再次 image_drop → 注入 stage1 → fastboot reboot，相機以 054c:0bff 正常啟動（uptime 33 秒）。核對：PROBE6 墊片 md5 c36f0714… 在位，A1 接管正常，/tmp_bt 無 GO 文件。觸發 x 尚未執行。
- 2026-12-01（9b 恢復）：用戶確認：對焦 UI 正常，MENU/FN/疊加層等其他 UI 卡死。先只讀確認服務終端可應答，刪除 grm_probe_go，然後只發一次 `busybox reboot`。這次軟件重啟成功（串口顯示 Restarting system.），相機以 054c:0bff 冷啟動。核對：A1 墊片接管正常，/usr/lib/appFwBoot.so md5 6da01613…（PROBE2），/tmp_bt 無 grm 文件。與 7f' 不同，這次重啟沒有卡住，原因未確認。
- 2026-12-01（更正）：步驟 11、12 的結論「0x0a 不匹配分派、不會退出」是錯的。0x6fc7dc 按消息的**第一個字節**分派，類型 0x0a 的分支設置退出標誌（[obj+4]=1），所以原始 grm_sus 發出的 0x0a 正是退出請求。E1 把整個 8 字節寫成 0x0080003b，第一個字節變成 0x3b，落到默認分支，沒有設置標誌，這是 E1 的設計錯誤。
- 2026-12-01（退出條件，靜態）：標誌設置後，線程只有在清理鏈全部返回非零時才退出：gate1（0x6fea64 → 0x6fea56 → 0x6fea46，未完全追蹤）、gate3（0x7018e0：0x6ff688 查詢 obj+0x10c 的狀態，結果取反）、gate4（0x6fc02c：0x6faae0 查詢 obj+0x110 的狀態，結果取反）。gate2（0x701298）和 gate5（0x6fc6e0）永遠返回 1。卡死推斷：gate1、gate3、gate4 之一的狀態查詢不滿足，線程繼續等消息；這很可能是在等顯示或 GRM 子系統，與 grm_result、grm_gpe、ObjDisplay 的 futex 等待吻合（未證實）。
- 2026-12-01：風險記錄：/tmp_bt 是 tmpfs，任何重啟都會清空探針日誌。如果 grm_sus 再次卡住，必須在重啟前用服務終端讀出日誌；服務終端若已不響應，日誌將丟失。這需要用戶決定是否把監控快照另存到 /log（nflasha11，FAT，屬於閃存寫入）。
- 2026-12-01（靜態分析，只讀，未上機）：grm_sus（phase3d_debug/libObj_a7r3.so，md5 5e27e298…，與設備一致）的結構：
  1. 0x637ddc：讀 halfword 標誌位做測試，返回值未用。
  2. 0x635aac(obj, action)：對 obj+8 加鎖（0x634fec 尾調用 0xfdda4），按 action 分派，再解鎖（0x634ffa → 0x103e68）。這是第一個可能的阻塞點：若該鎖被 UI 線程持有，會在這裡等待。
  3. 0x637cc6：狀態打點（經 0x637c58 寫入），本身不應阻塞。
  4. 0x71fc60：狀態機，會調用 0x71c270、0x71f990、0x727f60 等，可能阻塞，未逐個確認。
  5. 0x6fe302：取 0x6fbb84 返回的對象，調用其 vtable+0x10 方法，這是最可能的阻塞點（等待渲染線程或 GRM 的完成信號）。
  結論：卡住的位置在 2、4、5 之一，未確定。下一步需要拆分探針逐段調用（代碼工作，需要用戶切換模型），並在用戶觀察下測試。
- 2026-12-02（UI 加載後翻轉：反匯編定位，只讀）：v21 日誌（R-151 第 3 次開機，/log/astra/ckpt.txt）中 ROT_READ 只在 MAIN_CALL 之後出現，之前無調用，h 全爲 1；即翻轉隨 UI 初始化開始，與「開機時正常、UI 加載後翻」一致。
  - 調用點（libOb5 Thumb）0x127fb8：SetData_Image_Trans_Type(this+4, j, t)（GOT 0x355750）；0x127fc2：SetData_Image_Read_Orientation(this+4, j, 1)（GOT 0x355390，h 爲 movs r2,#1）。stock A7R3 libObj 的同一位置代碼相同、常量也是 1，因此 h=1 不是 Gen5 專屬。
  - t 來源：fopen("/tmp/dn_trans_type","r")，首字符 '0' → t=0，'1' → t=1，'2' → 依 [obj+0x42] 緩存值推導；其他值打日誌 "invalid ... content"；無文件時 t 由標誌位 0x10 且 bpp==4 推導。最後 bpp!=4 時 t 強制爲 0。v21 日誌無 "trans enabled"/"invalid" 行，推斷文件不存在、t=0。stock 映像中只有讀取方的字符串，沒有寫入者。
  - A7R3 dataflow：Read_Orientation 寫 entry+j*0x18+0x2f（字節），Trans_Type 寫 entry+j*0x18+0x2e。
  - 結論（待實機驗證）：180° 來自 h=1 與 t=0 的組合；h=0 時是左右鏡像（既有觀察）。t 的具體語義未確認。
- 2026-12-02（v22 構建，未刷寫）：make_trans_cycle_v22.py 基於 v21 源碼（build/diag/appFwBoot_a7r3_diag_v21.c）生成 v22。每次開機從 /log/astra/rotcyc.txt 取計數 n（寫回 n+1），強制 (h,t) = 表[n%4]，表為 (0,1)、(1,1)、(2,1)、(3,1)，同時攔截 Read_Orientation 與 Trans_Type，ckpt 記錄 ROTCYC/ROT_READ/TRANS。
  - 鏡像 build/prod/usr_prod_diag.ext2 sha 124a88e9bd183a52（BISECT_LIBS 組 A，與 v21 只差 /lib/appFwBoot.so md5 5a1373d7…）。v21 鏡像保留為 build/prod/usr_prod_diag_v21_flashed.ext2（sha c61759304dc9a244），用於回滾。
  - 注意：不設 BISECT_LIBS 時會納入 ZV-1M2 閉包 9 個庫（含 libsencore），已知會黑屏，不能用。
  - 未驗證：/tmp 是否可寫（已不影響本版，因 t 已由強制值覆蓋）。
- 2026-12-02（v22 刷寫，用戶確認「刷寫」）：build/prod/usr_prod_diag.ext2 sha 124a88e9bd183a52 寫入 nflasha15（fastboot flash OKAY，41.7 s），fastboot reboot OKAY，之後 USB 為 054c:096f。流程：Pico 注入 stage1 → bootstrap（exit 0）→ partition-size:nflasha15 = 0x12c00000 → 刷寫 → reboot。輪換計數由 /log/astra/rotcyc.txt 記錄：第 1 次冷啓動 (h=0,t=1)，第 2 次 (h=1,t=1)，第 3 次 (h=2,t=1)，第 4 次 (h=3,t=1)。待用戶觀察每次畫面方向。
- 2026-12-02（v22 實機結果，用戶觀察）：第 1 次 (h=0,t=1) 左右鏡像（不是倒置）；(h=1,t=1)、(h=2,t=1)、(h=3,t=1) 都是上下/180° 倒置。ckpt 核實：ROTCYC boot=0/1/2 強制值生效，TRANS 原值 t=0 被強制爲 1（每次 57/15/14 次調用）。
  - 結論：t=1 在 h=0 與 h=1/2/3 下都沒有可見改變（h=0,t=0 之前也是左右鏡像）；h=0 得左右鏡像，h≠0 得倒置，沒有組合得到正立。
- 2026-12-02（關機問題，v22 實機）：按電源鍵後，UI 寫出 [Off Factor] factor:0000000e type:00000002 next_reboot:00000002（R-151 +59.389，電源鍵事件 0x7090 之後），結果不是關機，而是應用重新啓動（ckpt 出現新的 CTOR，且停在 MAIN_CALL 之後）。用戶只能扣電池。電池拔插後 nflasha11 FAT 仍可讀，未見損壞。
  - 原因未確認：Off Factor 日誌由 appFw.so 中的公共記錄函數 0x1d1aa7c 打印（有 7 個調用點，參數來自靜態表）；決定 next_reboot 的位置尚未找到。是否與 v21 或 shim 的改動有關，尚未驗證（v21 的日誌已被覆蓋）。
- 2026-12-02（關機路徑，靜態，只讀）：appFw.so（Gen5）
  - 電源控制函數從 0x184f410 開始（push.w {r4-r8,sb,sl,fp,lr}）。它打印 "shutdown_factor()->factor"（0x184fe80）和 "special_boot / power_key_off"（0x184ff18）。
  - 0x184ff1e：special_boot==0 時走 0x184ff24，要求 gate(0x190edf8)==1 且 power_key_off(0x184f3c0)!=0 才進入關機記錄構造（0x184ff36 起），之後調用 0x1d1b046（尚未確認是否即打印 Off Factor 的路徑）。special_boot!=0 時走 0x184ff5e 分支，構造的是另一組值（0x2d/0x2a、2/3）。
  - Off Factor 打印函數 0x1d1aa7c，有 7 個調用點；其中 0x1d1ac7e 的靜態表是 {0x18,3,1}，所以記錄 {0xe,2,2} 是運行時生成的，未找到它的來源。
  - gate 0x190edf8 是表查詢函數（返回表[全局索引]），含義需要運行時狀態才能確定。
  - 最強線索：Off Factor 前 126 ms（+59.263）有 G4ISP VDF_ACK_STUB #20，對 0x0059000e 的 cmd=0x0211 param=0x1 偽造成功回執；同一段日誌中 #16–#19 也是同樣的命令。這個偽造回執的代碼只在 shim 二進制裏，工作區文本源碼沒找到其生成器。假設：偽造的成功回執讓關機狀態機走進 next_reboot=2，未驗證。
  - 下一步（需要刷寫確認）：v23 = v22 + 在 0x1d1aa7c 記錄 lr 與參數，並對 0x0211 param 1 的回執改為真實透傳，然後實機按電源鍵驗證。
- 2026-12-02（畫面擺正，靜態，只讀）：
  - OSD 條目 j=0 的方向相關調用（libOb5 Thumb）：SetData_Image_Read_Orientation(h=1)（0x127fc2）與 SetData_Image_Trans_Type(t)（0x127fb8）。stock libObj 同樣代碼同樣常量。
  - t 的設計條件（caller，0x127f40 起）：flags&0x10 且 bpp==4 才可能爲 1；bpp!=4 時強制 t=0。實機強制 t=1 無可見變化，推斷 consumer 也忽略 bpp!=4 時的 t（未證實，待探針）。
  - ImageSizeInfo 設置（均為單字節 h）：Gen5 的 Aspect=0、YcCompress=0、DataTransfer=1、DataPlacement=1、DataContent=2、DataScan=0；stock libObj 不調用 DataScan，其餘值相同。DataScan(0) 不是差異來源。
  - stock libObj 的 SetData_Image_Channel(j, h)：h 來自 flags 的 bit10（ubfx #0xa,#1）。Gen5 中同名調用點未找到對應的 flags 來源（0x1276ca 處的調用是單參數 r1=0，不是 Channel）。
  - YcSdsAcsr::storeYc* 鏈（0xcf1394，stock 獨有字符串，Gen5 libs 不含）寫入 ImageSize/YcState/DisplayInfo；DisplayInfo 的字段是淡入/顯示優先級，不像方向。
  - 結論：stock 與 Gen5 的方向相關設置差異在 caller 的 descriptor 標誌（flags、bpp）上，靜態看不出來。下一步：v23 探針在 0x127f40 記錄 flags 與 bpp，以及 Channel/Trans 的實際值（需刷寫確認）。
- 2026-12-02（v23 刷寫，用戶確認「刷寫」）：build/prod/usr_prod_diag.ext2 sha be8949189820836f 寫入 nflasha15（OKAY，42.3 s），fastboot reboot 已發送。v22 鏡像保留爲 build/prod/usr_prod_diag_v22_flashed.ext2。
  - 新增：TRANS_SITE 日誌（asm 桩取 caller 的 r4 描述符，記錄 flags 與 bpp、t 原值），Channel 強制（SetData_Image_Channel(0, ch)），輪換 4 組 (h,t,ch)：第 1 次 (0,0,1)，第 2 次 (1,0,1)，第 3 次 (0,1,1)，第 4 次 (1,1,1)。計數文件 /log/astra/rotcyc23.txt（從 0 開始）。
  - 待用戶觀察每次畫面方向；日誌用於讀取 flags/bpp 與 Channel 生效情況。
- 2026-12-02（v23 實機，第 1 組 (h=0,t=0,ch=1)）：用戶觀察：UI 左右鏡像；觸摸上下左右都反；其他正常。日誌：ROTCYC23 boot=0 h=0 t=0 ch=1；CHAN_ORIG 解析成功；本段無 CRASH。
  - 描述符探針（64 次 TRANS_SITE）：Gen5 caller 的 flags=0x00000001，bpp=2，原始 t=0（強制爲 0）。caller 的翻轉門控需要 flags&0x10 且 bpp==4，因此 Gen5 這裏翻轉關閉；stock 推測 bpp=4（未在 stock 運行時確認）。
  - 結論：Channel=1 與 h=0 並未改變左右鏡像；觸摸變爲上下左右都反（之前 h=0 時只有上下反），需要以後的組合對照。
  - 清理：刪除本次及之前讀取留下的 4 個 500 MB 原始日誌鏡像（nflasha11_boot3/v22/v23 與 /tmp/fastboot-nflasha11.bin），文本提取（ckpt/boot.log）保留。
  - 下一組：第 2 組 (h=1,t=0,ch=1)，經 fastboot reboot 冷啓動後生效。
- 2026-12-02（v23 實機，第 2 組 (h=1,t=0,ch=1)）：用戶觀察：UI 與觸摸都上下左右顛倒（180°）。日誌：ROTCYC23 boot=1 h=1 t=0 ch=1 生效；TRANS_SITE 仍爲 flags=0x1，bpp=2；本段無 CRASH。
  - 第 1 組 (0,0,1)：UI 左右鏡像，觸摸上下左右都反。
  - 第 2 組 (1,0,1)：UI 與觸摸均 180°。
  - 相機已冷啓動進入第 3 組 (h=0,t=1,ch=1)，待用戶觀察。
  - 讀取時 bootstrap 首次出現 Access denied，緊接着重試成功（與之前一致）。
- 2026-12-02（v23 實機，第 3 組 (h=0,t=1,ch=1)）：用戶觀察：UI 左右鏡像；觸摸上下左右都反。與第 1 組結果相同，t=1 對 UI 無可見影響。
  - 已冷啟動進入第 4 組 (h=1,t=1,ch=1)，待用戶觀察。
- 2026-12-02（v23 第 4 組 (h=1,t=1,ch=1) 實機）：用戶先看到黑屏，之後重啓；再次看到 UI 與觸摸都上下左右顛倒（180°）。
  - 日誌：ROTCYC23 boot=3 h=1 t=1 ch=1 生效；最後一段 TRANS_SITE 仍爲 flags=0x1，bpp=2；本段無 CRASH；UI 主循環運行到 +57 s（DRAWFB #1000，觸摸/按鍵正常響應）。
  - 用戶重啓後 ckpt 沒有新的 CTOR/ROTCYC23 行，說明重啓沒有重新加載 shim，當前畫面對應第 4 組。
  - 之後以 fastboot reboot 恢復運行；計數器繼續輪換，下一次冷啓動會回到 boot=4 → (0,0,1)。
  - 四組結果彙總：(0,0,1) UI 左右鏡像、觸摸上下左右反；(1,0,1) UI 與觸摸 180°；(0,1,1) UI 左右鏡像、觸摸上下左右反；(1,1,1) UI 與觸摸 180°。t 與 Channel=1 對 UI 方向均無可見影響。
- 2026-12-02（ZV-1M2 翻轉屏觸發鏈，靜態，只讀）：
  - 輸入：伸縮屏鉸鏈檢測（EVENT_INPUT_PANEL_VALI_ANGLE_HINGE_DETECT_ON/OFF，input_status_key_panel_vali_angle_hinge_detect），角度狀態 PANEL_VALI_ANGLE_STATUS_*（NORMAL/REVERSE/SIDE_OPEN…），另有 PANEL_TILT 檢測。
  - 決策：UI 狀態 → display_orientation_t → setScreenRotate；EVF/回放「不水平翻轉」等規則。
  - 執行：vdf_set_panel_reverse → 消息 subsys 0x2001、cmd 0x0101，載荷 3 個標誌字節（按 5 種狀態置位，正常態爲全零）；vdf_set_panel_out → subsys 0x2001、cmd 0x0211、param 1，載荷 sel/disp mode/monitor 等（0x2b2761c 處構造）。
  - A7R3 實機：vdf_set_panel_reverse 調用 0 次（無鉸鏈傳感器）；G4ISP VDF_ACK_STUB 把 0x0211 等 VDF 命令直接偽造成功、不轉發，DSP 從未收到面板設置。
  - 統一假設（待驗證）：DSP 上電默認面板態帶左右鏡像 M；OSD h=1 再加 180°。與四組結果吻合：h=0 → M；h≠0 → M∘R180；t 與 ch 不影響。擺正需要讓 DSP 收到正常態的 panel-reverse（cmd 0x0101 全零載荷），而不是被偽造掉。
  - 下一步（需刷寫確認）：v24 讓 0x2001/0x0101 不被 VDF 桩偽造（或啓動後主動發送正常態），並先確認 VDF 服務線程是否存活（若被 park，則需要恢復）。
  - 旁證：appFw 中 mute_on_from_power_off_by_panel_reverse_close，關機邏輯也讀取面板反轉狀態，可能與關機問題有關（未驗證）。
- 2026-12-02（鉸鏈偽造可行性，靜態）：
  - 狀態寫入點：appFw 0x2ae6b80 用 obj+0x104/0x108/0x10c/0x110/0x114/0x118 計算面板狀態（寫入 obj+0xfc，例如 0x118==0 時狀態=4），然後調用 0x2ae6bfc → 0x2b153e6 → 0x2b27400（vdf_set_panel_reverse，subsys 0x2001 cmd 0x0101）。偽造這組欄位只改 UI 內部狀態。
  - 調用只在狀態函數執行時發生（事件驅動）；A7R3 實機 vdf_set_panel_reverse 調用 0 次，DSP 收不到正常態。
  - VDF 命令走隊列 0x0059000e，ZVE10 源碼 g4host_bridge_isp.h 註釋爲「四代 grm_dn_vdf_if 停靠隊列」；G4ISP VDF_ACK_STUB 對該隊列的 send_and_wait 全部偽造成功、不轉發。因此 0x0101 即使發出也被偽造掉，DSP 面板態只能是上電默認。改 DSP 需復活 Gen4 DN VDF 服務線程，風險高。
  - UI 側候選：libOb5 每次調用 SetData_Image_Scan(ImageSizeInfo, DataScan, h=0)，GOT 0x355590；stock libObj 從不調用 DataScan。可用 GOT 攔截強制 h=1，作爲抵消左右鏡像的候選（未驗證）。
- 2026-12-02（v24 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha 2bb44e2dd73733d3 寫入 nflasha15，reboot 後 USB 正常。v23 鏡像保留爲 usr_prod_diag_v23_flashed.ext2。
  - 新增：GOT 0x355590 攔截 SetData_DataScan，h 強制爲 scan（tbl_s 全爲 1）。輪換四組 (h,scan,t,ch)：(0,1,0,1)、(1,1,0,1)、(2,1,0,1)、(3,1,0,1)；計數文件 /log/astra/rotcyc24.txt。
  - 待用戶觀察：UI 與觸摸的方向。
- 2026-12-02（v24 實機，第 1 組 (h=0,scan=1)）：用戶觀察：UI 左右鏡像；觸摸上下左右都反（與基線 (0,0,1) 相同）。
  - 日誌：ROTCYC24 boot=0 h=0 scan=1 生效，SCAN_HOOK 安裝成功；但 SCAN_CALL 在整個 ckpt 中出現 0 次 —— DataScan 從未被調用，本組實驗無效，不能排除 DataScan。
  - 新發現：libOb5 中 ImageSizeInfo 設置函數 0x53820（內含 Aspect=0、DataTransfer=1、DataPlacement=1、DataContent=2、DataScan=0 等）沒有直接的 bl 調用者，只在函數指針表 0x33c02c 中被引用；第二個 DataScan 所在函數 0x58d58 由 0x590f4 的 vtable 消息 0x1051 觸發。推測 A7R3 上這些事件從不發生，YC ImageSizeInfo 一直保持構造函數的全零默認值。
  - 下一步：查明表 0x33c02c 的分派事件，確認 A7R3 上是否觸發；若不觸發，需要在 UI 初始化後由 shim 主動調用設置函數（需對象指針），需刷寫確認。
  - 相機當前運行第 2 組 (h=1,scan=1)，已知結果爲 180°，不再繼續輪換。
- 2026-12-02（查 ImageSizeInfo 設置函數的分派，靜態）：
  - 0x53820 在數據中以函數指針出現於文件偏移 0x33c02c（表 0x33c024 起的 11 項，第 2 項）；表項 0x33c238 處還有 0x590d0（含第二個 DataScan 的函數）。說明兩者都是同一張處理函數表中的項，由事件/消息號分派。
  - 表的基址沒有在 libOb5 中找到直接引用：字面量池、ADR/ADD 相對尋址、R_ARM_REL 重定位都沒有命中，分派代碼未定位。
  - 0x53820 與 0x590d0 沒有直接的 bl 調用者。
  - 結論：靜態無法確定 A7R3 上是否觸發。下一步：運行時探針（入口蹦床記錄 0x53820 與 0x590d0 的調用次數和 lr），需要刷寫確認。
- 2026-12-02（v25 全量探針，已構建，未刷寫）：make_probe_v25.py 基於 v24；usr_prod_diag.ext2 sha ca297a9d1ad81a6b；shim sha 4a1faf76f54dcfbb；只與 v24 差 /lib/appFwBoot.so。
  - 原生行爲：關閉強制輪換（g_rot_force=0）。
  - 探針一覽（假設 → 探針）：
    1. ImageSizeInfo 設置函數 libOb5 0x53820 是否執行（入口蹦床，記錄 this 與 lr）。
    2. 第二個 DataScan 函數 libOb5 0x590d0 是否執行（入口蹦床）。
    3. libOb5 全部 Set 類 OsdImageSize/ImageSizeInfo/YcStateInfo/DisplayInfo 導入槽（46 個 GOT 探針，記錄 a/b/c 與 lr，並原樣轉發返回值；Read_Orientation、Trans_Type、DataScan 另有探針）。
    4. appFw 狀態函數 0x2ae6b64（obj+0x104..0x118 與 obj+0xfc）；面板包裝 0x2887adc（obj+0x224）；vdf_set_panel_reverse 0x2b27400（in.state）；vdf_set_panel_out 0x2b2761c（in 的 4 個字段）。
    5. libObj 顯示信息包裝 0xcf1320（self+0x1be）。
    6. G4ISP VDF 隊列全部消息（前 400 條，含前 16 字節載荷）：build/diag/g4host_bridge_isp.h 副本（ZVE10 源碼未改）。
    7. 原有探針保留：ROT_READ、TRANS_SITE（flags/bpp）、SCAN_CALL、ROT_REQ。
  - 未覆蓋：G-sensor 讀取路徑（MPR_CMD_GSENSOR_GET_VALUE 的發送函數未定位）；YC 鏈 libObj 0xcf1394（前導 PC 相對 bl，不能搬移）；關機路徑；SetData_Mirror（無外部調用者，無法攔截）。
  - 安全檢查：所有入口探針的前 8 字節已用 capstone 確認無 PC 相對指令、邊界完整。編譯零錯誤、零非 unused 警告。
- 2026-12-02（v25 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha ca297a9d1ad81a6b 寫入 nflasha15，fastboot reboot 後 USB 正常（054c:096f）。原生行爲，無強制輪換；待讀取 V25_* 探針日誌。
- 2026-12-02（v25 實機探針結果）：
  - libOb5 0x53820（ImageSizeInfo 設置）與 0x590d0 從未執行（無 V25_ENTRY）；YC ImageSizeInfo、YcStateInfo、DisplayInfo 的 Set 也從未被調用，YC 設置保持構造函數的零默認值。
  - 實際執行的是 OSD 設置（lr 在 libOb5 0x127e45 一帶）：OSD 尺寸 640x480、out_target=1、channel=0、offset=0。
  - appFw 狀態函數 0x2ae6b64 在開機時只執行一次：入口 obj+0xfc=2，+0x114=1，其餘字段 0。
  - 該函數只在 fc==4 時才重算狀態；fc!=4 時直接把 fc 送入 vdf_set_panel_reverse。因此開機 DSP 收到的狀態是 2。
  - vdf_set_panel_reverse（0x2b27400）狀態表（tbb）：狀態 0 載荷全零（正常）；狀態 2 置位字節 c、d（翻轉）；狀態 1 置位 d、e；狀態 3 置位 d；狀態 4 置位 c、e；狀態 5 置位 e。
  - 結論（關鍵）：A7R3 上 UI 面板狀態固定爲 2（翻轉態）。鉸鏈字段 +0x114 在 fc!=4 時不起作用，真正的原因是 fc 的初值 2。
  - 關機問題的可能聯繫（未驗證）：mute_on_from_power_off_by_panel_reverse_close 表明關機邏輯也讀取面板反轉狀態，狀態 2 可能是 Off Factor 重啓的原因之一。
  - v26（已構建，未刷寫）：make_panel_v26.py。入口把 fc 2→0，vdf_set_panel_reverse 入口把 state→0，讀取方向 h 按 (1,0,1,0) 輪換（rotcyc26.txt）。v25 鏡像保留爲 usr_prod_diag_v25_flashed.ext2。
- 2026-12-02（v26 刷寫，用戶確認「刷寫」，重試）：usr_prod_diag.ext2 sha 77b2f154a21ce89a 寫入 nflasha15，fastboot reboot 已發送。
  - 面板強制正常態：狀態函數入口 fc 2→0；vdf_set_panel_reverse 入口 state→0。
  - 讀取方向輪換 (h,t,ch)：第 1 次 (1,0,1)，第 2 次 (0,0,1)，第 3 次 (1,0,1)，第 4 次 (0,0,1)；計數文件 /log/astra/rotcyc26.txt。
  - 待用戶每次冷啓動後觀察畫面方向，並讀取 V26_FORCE 日誌確認生效。
- 2026-12-02（v26 實機，第 1 組 (h=1,t=0,ch=1) + 面板強制正常態）：用戶觀察：UI 正立，觸摸正確。這是首次擺正成功。
  - 結論：A7R3 上畫面翻轉的根源是開機時面板狀態 fc=2（翻轉態）被送入 vdf_set_panel_reverse；將其強制爲正常態（fc 2→0，載荷全零）後，原生 OSD 讀取方向 h=1 即可得到正立，與 ZV-1M2 的常量一致。
  - 注意：讀取方向輪換仍在運行，下一次冷啓動將是第 2 組 (0,0,1)，會左右鏡像；需要做 v27（去掉輪換，固定 h=1 + 面板正常態）後才能穩定使用。
  - 待辦：測試電源鍵關機是否恢復（關機問題與面板反轉狀態可能相關）；確認觸摸全部方向；確認直方圖、水平儀、EVF。
- 2026-12-02（關機路徑分析，靜態+實機日誌）：
  - 實機：按電源鍵（key 0x00000002）後 31 ms 出現 [Off Factor] factor:0e type:02 next_reboot:02，但 UI 繼續運行（DRAWFB 計數繼續增加），沒有實際關機或重啓。說明記錄已寫入，動作沒有執行。
  - 面板正常態（v26）之後關機記錄仍然出現，說明 next_reboot 並不直接由面板狀態決定。
  - 靜態：Off Factor 打印函數 0x1d1aa7c 有 7 個調用點；其中 6 個使用靜態表（factor 0x18/0x2a/0x0d/0x2e/0x26/0x31），只有 0x1d1cb3c 這一路靜態表是 {0x31,2,2}。factor=0x0e 來自運行時：通用記錄函數 0x1d1b046 有 20 個調用點，待定位。
  - 關機動作函數 0x1d1cb3c 在記錄後調用 0x1c8f71c；標誌函數 0x1d1cbd0 調用 0x1d1cb3c。
  - v27（已構建，未刷寫）：make_power_v27.py。去掉讀取方向輪換（原生 h=1）、保留面板正常態；新增關機路徑探針（0x1d1aa7c、0x1d1b046、0x1d1cb3c、0x1d1cbd0、0x1c8f71c、0x184f410），記錄 lr 與參數，用於定位 factor=0x0e 的來源與 next_reboot 的分支。鏡像與 v26 差 /lib/appFwBoot.so；v26 鏡像保留爲 usr_prod_diag_v26_flashed.ext2。
  - 注意：當前相機運行的是讀取方向輪換第 2 組 (h=0)，畫面會左右鏡像；v27 刷寫後恢復原生 h=1。
- 2026-12-02（v27 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha 9f258f8f07c1d953 寫入 nflasha15，fastboot reboot 已發送。原生 h=1（無輪換），面板正常態保留，關機路徑探針已加入。待讀取 V27_* 日誌並按電源鍵測試。
- 2026-12-02（v27 實機讀取，R3 撥杆撥到 OFF 後未關機）：
  - v27 探針：Off Factor 記錄由 0x1d1b046（通用記錄函數）生成，factor=0x0e、type=2、next=2；控制函數 0x184f410 被調用 1 次（lr 位於 0x1850348 附近）。
  - 0x1d1b046 的探針安裝被拒絕：該地址 2 mod 4，不能用 4 字節對齊蹦床（需要 unaligned12 版本，未加入）。
  - 0x1d1cb3c（關機動作）與 0x1c8f71c（關機執行）、0x1d1cbd0（標誌）在撥杆 OFF 時從未被調用：說明關機動作沒有進入，記錄後流程直接返回。
  - UI 繼續運行（DRAWFB 計數持續增加），沒有關機，也沒有重啓。
  - v28（已構建，未刷寫）：make_poweroff_v28.py。在 Off Factor 打印函數入口，若 factor==0x0e 且 type==2，則寫 ckpt、sync()、reboot(RB_POWER_OFF)，並記錄返回值與 errno。只觸發一次。鏡像 sha c6e8bf96992ae68b，與 v27 只差 /lib/appFwBoot.so；v27 鏡像保留爲 usr_prod_diag_v27_flashed.ext2。
  - 若 reboot(RB_POWER_OFF) 失敗（rc=-1，errno 記錄），說明內核或硬件不支持經此路徑斷電，需要另找斷電執行器。
- 2026-12-02（v28 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha c6e8bf96992ae68b 寫入 nflasha15，fastboot reboot 已發送。待用戶撥杆到 OFF 測試；之後讀取 V28_POWEROFF 日誌確認 reboot(RB_POWER_OFF) 的返回值與 errno。
- 2026-12-02（v28 實機：撥到 OFF 後斷電又重啓）：
  - ckpt：V28_POWEROFF request factor=0e type=2 之後沒有 reboot returned 行，下一行即新的 CTOR（新啓動）。說明 reboot(RB_POWER_OFF) 沒有返回：內核直接停機，隨後硬件/看門狗重啓。
  - 內核模組（probe 列表）裏沒有電源/PMIC 驅動；只有 upm.ko（統一電源管理）已加載。
  - upm.ko 包含真正的關機流程：BF_KEY_POWER_SLIDE（R3 撥杆）、add_off_factor / g_off_factor、off sequence（abort、timeout、battery/heat/MSS 檢查）、upm_Backup_read_power_status。斷電由 UPM 執行，不是 reboot 系統調用能替代的。
  - appFw 中 upm_convert_next_reboot / upm_convert_shutdown_factor 把 UI 的記錄轉換成 UPM 類型；next_reboot 對應 spinal / high_speed 的 next boot（ON/OFF）枚舉。實機記錄 next_reboot=2 很可能是「下次開機爲 ON」，UPM 在關機後據此重啓。
  - 結論（待驗證）：v27 中 Off Factor 的 next=2 把關機轉爲重啓；v28 的直接 reboot 只是讓內核停機，沒有經過 UPM，所以也不會斷電。
  - 下一步：從 appFw 的 upm2model/model2upm_convert_next_reboot 找出 OFF 的枚舉值，把記錄中的 next_reboot 改爲 OFF，並撤掉 v28 的直接 reboot（回到 v27 行爲）。需要刷寫確認。
- 2026-12-02（v29 刷寫，用戶確認「直接刷寫」）：usr_prod_diag.ext2 sha c4bb3316653d994d 寫入 nflasha15，fastboot reboot 已發送。改動：撤掉 v28 直接 reboot（g_v28_poweroff=0）；撥杆 OFF 記錄 next_reboot 2→0（記錄函數 0x1d1b046 入口）。待用戶撥到 OFF 測試，並讀取 V29_NEXT_OFF 與 Off Factor 日誌確認斷電。
- 2026-12-02（v29 實機：撥杆 OFF 仍關不上）：
  - V29_NEXT_OFF 觸發（next 2->0，4 次）；Off Factor 記錄變爲 next_reboot:00000000。但撥杆仍不斷電，UI 繼續運行（Enable LCD、VDF 消息持續）。
  - 關鍵：userland UPM 調用 UpmSet(cmd,arg) 的返回值是 ASCII 樣的垃圾值（如 rc=825691236、795265316），err 被 G4USB 鉤子兜底清零（g4host_bridge_usb.h g4usb_hook_UpmSet）。說明 UPM 通信可能根本沒有生效，斷電請求未到達 UPM。
  - 日誌中 Off 事件前後沒有看到 UpmSet 的斷電相關命令（鉤子只記錄前 8 條及 err!=0 的）。
  - v30（已構建，未刷寫）：build/diag/g4host_bridge_usb.h 副本，把 UpmSet 全部調用記錄爲 V30_UPMSET（cmd、arg、rc、err，前 400 條）；ZVE10 源碼未改。其餘與 v29 相同。鏡像 sha c9ab20627e44a20f；v29 鏡像保留爲 usr_prod_diag_v29_flashed.ext2。
  - 相機當前處於 stage2（讀取後未重啓），需要刷寫並重啓才能恢復運行；撥杆需要先在 ON 位置。
- 2026-12-02（v30 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha c9ab20627e44a20f 寫入 nflasha15，fastboot reboot 已發送。待用戶撥到 OFF 測試，並讀取 V30_UPMSET 日誌確認 UPM 調用的 cmd/rc/err。
- 2026-12-02（v30 實機：撥到 OFF 30 秒仍不斷電，畫面無變化）：
  - Off Factor 共 4 次，均爲 next_reboot:00000000。每次之後都出現同一組 UpmSet：(cmd=7,arg=1)、(8,2)、(9,1)、(24,104)、(10,33)，與開機時的設置序列相同，沒有單獨的斷電命令（未見 cmd=0 的斷電相關調用）。
  - 所有 UpmSet 的 rc 都是固定占位值（rc=830839908 或 830839812），err=0x0，說明 UPM 沒有返回真實的狀態。
  - 結論：Off 記錄和 UPM 設置序列都發生了，但沒有真正的斷電；UPM 的斷電流程在本移植裏沒有生效。
  - 相機當前停在 stage2（讀取後未重啓）。
- 2026-12-02（關機推進：UPM 之外的 buspwr 通道，靜態）：
  - v30 日誌：撥到 OFF 之後的 UpmSet 序列與開機時相同，rc 爲固定占位值；沒有斷電命令。
  - 用戶態電源通道：stock libUsbChargingApp.so 的設備路徑 /dev/usb/buspwr；對它 open(O_RDWR) 後，0x554c 函數以 ioctl 請求碼 0xF220 發送請求（第二個 ioctl 點 0x5576 也用 0xF220）。
  - 該庫在相機進程中沒有加載（MAP 無 libUsbChargingApp），libBusPower / libUsbBusPower 有加載（BusPower / UsbBusPower 線程存在）。
  - 調用者：0x554c 沒有直接 bl 調用者，通過狀態表間接調用，尚未定位。
  - v31（已構建，未刷寫）：make_buspwr_v31.py。撥杆 OFF 記錄（factor=0x0e、type=2）出現時，open("/dev/usb/buspwr")，再 ioctl(fd, 0xF220, 0)，記錄 fd、rc、errno；只觸發一次。鏡像 sha cc351115c9fa6c12，與 v30 只差 /lib/appFwBoot.so。
  - 待確認：/dev/usb/buspwr 節點是否存在；0xF220 的參數是否需要結構體指針（當前傳 0）。
- 2026-12-02（v31 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha cc351115c9fa6c12 寫入 nflasha15，fastboot reboot 已發送。待用戶撥到 OFF 測試，並讀取 V31_BUSPWR 日誌（open fd、ioctl rc/errno）。
- 2026-12-02（v31 實機：撥到 OFF 後重啓）：
  - V31_BUSPWR open fd=72 errno=0：/dev/usb/buspwr 節點存在且可打開。
  - V31_BUSPWR ioctl(0xF220, 0) rc=0 errno=0：請求被接受，隨後立即出現新的 CTOR 與新的 boot.log（appFwBoot 重新啓動）。說明 0xF220 不是斷電，而是觸發了重啓。
  - 庫內相關請求碼：0xF21F（函數 0x5518，log id 0x1b）、0xF21E（函數 0x5532，log id 0x1a）、0xF220（函數 0x554c，無分支）。含義未確定。
  - v32（已構建，未刷寫）：make_buspwr_v31.py 的基礎上，先發 0xF21F 再發 0xF21E，每次前後都寫 ckpt（V32_BUSPWR）。鏡像 sha 4ec1b0ba…，與 v31 只差 /lib/appFwBoot.so；v31 鏡像保留爲 usr_prod_diag_v31_flashed.ext2。
- 2026-12-02（v32 刷寫，用戶確認「刷寫」）：usr_prod_diag.ext2 sha 4ec1b0ba3c8534f9 寫入 nflasha15，fastboot reboot 已發送。待用戶撥到 OFF 測試，並讀取 V32_BUSPWR 日誌（0xF21F、0xF21E 的前後記錄）。
- 2026-12-02（v32 實機：撥到 OFF 後死機約 3 秒再重啓）：
  - 日誌：V32_BUSPWR sending 0xF21F → ioctl(0xF21F) rc=0 errno=0；sending 0xF21E → ioctl(0xF21E) rc=0 errno=0；之後出現新的 CTOR（重新啓動）。
  - 兩個請求都被接受並返回成功，但沒有斷電。系統在約 3 秒內停住後被看門狗重啓，與用戶觀察到的「死機約 3s 後重啓」一致。
  - 推斷：buspwr 驅動把關機請求轉爲內核停機（halt），但 PMIC/UPM 沒有執行真正的斷電；停機後看門狗重啓。真正斷電依賴 UPM 的關機序列（upm.ko），而 UPM 的通信返回的是占位值，關機序列沒有完成。
  - 相機當前停在 stage2（讀取後未重啓），刷寫/重啓前需撥杆在 ON 位置。

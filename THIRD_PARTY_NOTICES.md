# 第三方来源与许可

## ZVE10-Astra-Public（MIT）

来源：ZVE10-Astra-Public 仓库（版权：ZVE10-ASTRA-Port Contributors）。本项目中的以下文件派生自或引用其代码：

- `tools/src/appFwBoot_a7r3_real.c`：以 ZVE10 的 `appFwBoot_g4host.c` 为基础改写。具体哪些段落来自原代码，需要作者逐项确认。
- `tools/src/g4host_bridge_input.h`、`tools/src/g4host_bridge_isp.h`、`tools/src/g4host_bridge_usb.h`：ZVE10 桥接头文件的副本，加入了日志与 A7R3 偏移。改动见各文件注释。
- `tools/gen/make_a7r3_real_shim.py`、`tools/gen/make_bridge_a7r3.py`、`tools/gen/make_probe_v25.py`：读取 ZVE10 源码的路径并生成 A7R3 版本。这些脚本只引用路径，本身不含其代码。

以下为 ZVE10-Astra-Public 的 MIT 许可原文：


```text
MIT License

Copyright (c) 2026 ZVE10-ASTRA-Port Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

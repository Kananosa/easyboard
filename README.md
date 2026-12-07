# EasyBoard（易板）

从需求到可布通的电路板：在嘉立创 EDA 专业版里完成选型、原理图、PCB 布局、接地与布线，每一步回读核对、留下记录。
第三方社区项目，只使用嘉立创 EDA 专业版内置的官方 CLI，非嘉立创官方产品。

#嘉立创EDA AI生态热身赛

设计说明与规则见 [docs/design.md](docs/design.md)，目标验收表与测试用例见 [docs/acceptance.md](docs/acceptance.md)。

## 环境

支持 macOS 与 Windows（两个平台上开发；macOS 上完整实测）。

- 嘉立创 EDA 专业版桌面客户端 4.1.70 以上（已在 4.1.126 验证），保持打开
- Python 3.10 以上；可选：`matplotlib`（PCB 预览图）、`pdfplumber`（读手册）
- 可选：ngspice（电源网络仿真）。macOS：`brew install ngspice`；Windows：从 [ngspice 官网](https://ngspice.sourceforge.io/download.html) 下载，
  解压后把 `bin\ngspice_con.exe` 所在目录加入 PATH，或设置 `EASYBOARD_NGSPICE`

```sh
pip install -e ".[preview]"        # 安装后可直接用 easyboard 命令；不安装时用 python3 -m easyboard（Windows 用 py -m easyboard）
easyboard doctor                    # 检查客户端、CLI 连接和工程目录
easyboard selftest                  # 不开编辑器的自检
```

自动查找失败时可用环境变量指定：

| 变量 | 作用 |
| --- | --- |
| `EASYBOARD_CLI` | 客户端可执行文件（macOS：`/Applications/嘉立创EDA(专业版).app/Contents/MacOS/LCEDA-Pro`；Windows：`C:\Program Files\lceda-pro\lceda-pro.exe` 等） |
| `EASYBOARD_PROJECT_ROOT` | 工程目录（默认读「文档/LCEDA-Pro/config.json」的 `APP_PROJECT_DIR`） |
| `EASYBOARD_NGSPICE` | ngspice 可执行文件（Windows 用 `ngspice_con.exe`） |

## 作为 Agent Skill 使用

```sh
easyboard skills install --host all            # Claude Code（~/.claude/skills）与 Codex（~/.agents/skills）；OpenCode 也会读取
easyboard skills install --host opencode       # 只装到 OpenCode（~/.config/opencode/skills）
easyboard skills install --scope project       # 装进当前仓库（.claude/skills）
```

同时安装本项目 Skill `easyboard` 与官方 Skill `easyeda-cli`、`easyeda-schematic-review`（见 `easyboard/skills/third_party/NOTICE.md`）。

## 命令

每个命令只打印几行结果，完整内容在运行目录，便于 Agent 少读、少写。

```sh
easyboard parts C8734 C84681                   # 核对料号：每个一行（型号、封装、基础 / 扩展库）
easyboard pins C84681                          # 查符号引脚号与引脚名（写规格用）
easyboard lint examples/stm32-ldo/spec.json    # 检查规格缺漏
easyboard sim examples/stm32-ldo/spec.json --parts tests/fixtures/stm32-ldo.parts.json   # 电源网络仿真（ngspice）
easyboard build examples/stm32-min/spec.json --decide agent      # 跑闭环：每步一行，最后十几行摘要
easyboard summary --board stm32-ldo            # 再看某块板最近一次运行的摘要（失败时列出关键细节）
easyboard boards --project demo1               # 列出工程里的板子
easyboard inspect --project demo1 --board stm32-ldo              # 只读查看 PCB：走线、过孔、铺铜、DRC
easyboard plan examples/stm32-ldo/spec.json --footprints tests/fixtures/stm32-ldo.footprints.json   # 离线排布与布线计划
easyboard reroute --project demo1 --board stm32-min --spec examples/stm32-min/spec.json   # 按固定方案重布（原位修改，先征得同意）
easyboard selftest                             # 不开编辑器的自检：测试 + 示例规格检查
easyboard golden                               # 规则有意修改后重新生成回归存档
easyboard evidence                             # 把各示例板最近一次通过的结果拷到 docs/evidence
```

`build` 加 `--verbose` 打印每步完整摘要。

## 排布与布线由固定脚本完成

模型只负责理解需求、选型、写规格；排布、直连、接地、铺铜、布线参数全部由程序按固定规则算出，换模型运行结果相同：

1. 电气上相关的器件靠在一起放，连接焊盘对齐（去耦电容—电源脚、限流电阻—LED、上下拉电阻—引脚、滤波电容—稳压器）。
2. 能横平竖直就一条直线直连；不行再走 45° 夹角（不用超过 1 mm 的长斜线）。
3. 地：底层整板地，贴片地焊盘就近打过孔；多路电源时顶层按电源域分区铺铜，电源由覆铜连通。
4. 剩下的连接交给编辑器布线引擎，按所选风格完成；布线后核对直连保留、无未连接、DRC 为 0。
5. 布线后打地缝合过孔（两层都有地铜时 2.5 mm 网格），检查每块顶层地铜都接地；散热焊盘按需打过孔。

电源从电源侧开始设计：先建电源树、核对电流预算，电源主干先布并报告最窄处能承载的电流；电源是否铺铜按策略判断（稳压器散热、≥ 1 A、规格指定）。
原理图画好后用 ngspice 仿真电源网络：电源电压、稳压器压差余量 / 电流 / 功耗、LED 电流、电阻功耗、电容耐压、芯片供电范围；
模型全部由立创器件参数换算，不预置。

规则与实测见 [docs/design.md](docs/design.md) 第 5–8 节。离线 `plan` 与 `tests/golden/` 锁定三块示例板的结果。

运行目标、布线风格、信号线宽：开始时问一次由谁决定（`--decide user | agent`）。交给 Agent 时用默认方案；自己决定时：

| 参数 | 选项 | 默认方案 |
| --- | --- | --- |
| `--target` | `new-project` 新建工程 / `new-board` 在已有工程中新建板子 / `modify` 原位修改 | 不存在则新建工程，存在则新建板子 |
| `--route-style` | `chamfer45` / `orthogonal` / `free45` / `free90` | `chamfer45` |
| `--signal-width` | 8 或 10 mil 等，最低 8 | 8 mil |

## 设计规格

一份 JSON 描述器件、网络与功能块，格式见 [spec-format.md](easyboard/skills/easyboard/references/spec-format.md)。示例：

- [examples/stm32-min](examples/stm32-min/spec.json)：STM32F103C8T6 最小系统（去耦、BOOT0 下拉、指示灯、SWD）
- [examples/stm32-ldo](examples/stm32-ldo/spec.json)：在上面基础上加 5V 输入与 AMS1117-3.3 稳压，含网络电流与分区铺铜
- [examples/ch340-usb-serial](examples/ch340-usb-serial/spec.json)：USB Type-C 转 TTL 串口（CH340C、CC 下拉、VBUS 电容、电源指示灯、串口排针）

## 运行结果

每次运行在 `runs/<时间>-<工程>/` 留下：

| 文件 | 内容 |
| --- | --- |
| `report.md` / `report.json` | 步骤表与各项结果 |
| `steps/NN_<步骤>.json` | 每一步的输入、输出、耗时 |
| `netlist.enet` | 从编辑器导出的网表 |
| `schematic.png`、`pcb_preview.png` | 给能看图的模型和人 |
| `schematic_preview.md`、`pcb_preview.md` | 字符示意图，给纯文本模型 |
| `pcb_routed.png`、`routing.md` | 布线结果：图（顶层红、底层蓝、过孔绿、直连虚线）与文字版 |
| `routing_plan.json` | 完整布线计划：线宽、直连走线、地过孔、铺铜、引擎参数、电源树 |
| `sim/sim.md`、`sim/sim.cir` | 电源网络仿真结果与 ngspice 模型 |
| `pcb_rules.json` | 网络属性、线宽与依据、分区铺铜 |

## 测试

```sh
easyboard selftest                 # 或 python3 -m unittest discover -s tests
```

31 项测试覆盖排布与布线计划（三块示例板的回归存档）、直连规则、过孔规则、电源策略、仿真、规格检查；不需要打开编辑器。

## 许可

Apache-2.0。第三方 Skill 保留各自许可证。

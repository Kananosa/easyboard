# 设计闭环运行报告：demo1

结果：通过

| # | 步骤 | 结果 | 耗时 (s) | 说明 |
| --- | --- | --- | --- | --- |
| 1 | lint | ✓ | 0.0 | 错误 0、建议 0、提示 0 |
| 2 | environment | ✓ | 0.0 | 原位修改 ~/Documents/LCEDA-Pro/projects/demo1/demo1.eprj3 中的板子「stm32-min」 |
| 3 | find_board | ✓ | 0.49 | stm32-min = stm32-min_SCH/P1 + PCB |
| 4 | resolve_parts | ✓ | 1.23 | 6/6 个料号解析成功 |
| 5 | symbol_geometry | ✓ | 2.44 | 符号几何读取完成 |
| 6 | plan_schematic | ✓ | 0.0 | 可读性 {'labels': 6, 'flags': 21, 'crossings': 0, 'wiresThroughParts': 0, 'overlaps': 0} |
| 7 | sch_refresh | ✓ | 1.78 | 删除旧绘图元素 {'wires': 29, 'rectangles': 3, 'texts': 3, 'netflags': 21}；器件 moved 9、added 0、readded 0 |
| 8 | draw_zones | ✓ | 1.15 | 分区框 3 |
| 9 | draw_wires | ✓ | 1.7 | 导线 29，电源/地符号 21 |
| 10 | schematic_check | ✓ | 1.43 | 原理图 DRC {'warn:CHECKFLOATPIN': 2}；图片 ['runs/20261206-204110-demo1-modify/schematic.png'] |
| 11 | verify_netlist | ✓ | 0.0 | 连接 31/31 一致，多连 0，料号不符 0 |
| 12 | simulate | ✓ | 0.03 | 全部通过（9 项）；详见 sim/sim.md |
| 13 | pcb_clear | ✓ | 0.68 | 删除 {'pours': 2, 'lines': 53, 'arcs': 0, 'vias': 45, 'boardOutline': 1}，保留器件 9 个 |
| 14 | pcb_prepare | ✓ | 1.98 | 导入 9 个器件并读取焊盘；编辑器旋转方向 ccw |
| 15 | plan_pcb | ✓ | 0.0 | 规则排布 9 个器件；去耦配对 C1→9/8, C2→24/23, C3→36/35, C4→48/47；自动板框 19.0×25.5 mm（器件占用 15.8×22.2 mm，四周留边 1.5 mm） |
| 16 | pcb_apply | ✓ | 2.5 | 写入坐标 9/9，板框 19.0×25.5 mm，读回焊盘，保存 True |
| 17 | check_pcb | ✓ | 0.49 | 规则 7/7 通过；飞线 95.5 mm |
| 18 | plan_routing | ✓ | 0.01 | 直连 10/12（直线 7、倒角 L 3），交给布线引擎 2；地过孔 9 |
| 19 | pcb_route | ✓ | 5.44 | 风格 chamfer45；线宽 15 mil ['3V3']、8 mil ['$1N274', '$1N288', 'LED', 'SWCLK', 'SWDIO']；铺铜 2 块（GND/L2、GND/L1）；直连 10 条（直线 7），线段保留 16/16；横竖走线占 0.908，信号过孔 8；GND 双层覆铜，地焊盘过孔 9 个；每块覆铜均已铺出，其余网络自动布线（completed），DRC 0 个错误，保存 True |
| 20 | pcb_stitch | ✓ | 4.57 | 地缝合过孔 28 个（2.5 mm 网格，候选 70 点）；顶层地铜皮 23 块，补孔前孤岛 0 块、补孔 0 个、仍孤立 0 块；DRC 0 个错误 |

各步骤的完整输入输出见 `steps/`，网表见 `netlist.enet`。

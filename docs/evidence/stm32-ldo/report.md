# 设计闭环运行报告：demo1

结果：通过

| # | 步骤 | 结果 | 耗时 (s) | 说明 |
| --- | --- | --- | --- | --- |
| 1 | lint | ✓ | 0.0 | 错误 0、建议 0、提示 1 |
| 2 | environment | ✓ | 0.0 | 原位修改 ~/Documents/LCEDA-Pro/projects/demo1/demo1.eprj3 中的板子「stm32-ldo」 |
| 3 | find_board | ✓ | 0.51 | stm32-ldo = stm32-ldo_SCH/P1 + PCB |
| 4 | resolve_parts | ✓ | 1.83 | 10/10 个料号解析成功 |
| 5 | symbol_geometry | ✓ | 4.25 | 符号几何读取完成 |
| 6 | plan_schematic | ✓ | 0.0 | 可读性 {'labels': 6, 'flags': 31, 'crossings': 0, 'wiresThroughParts': 0, 'overlaps': 0} |
| 7 | sch_refresh | ✓ | 2.58 | 删除旧绘图元素 {'wires': 39, 'rectangles': 4, 'texts': 4, 'netflags': 31}；器件 moved 13、added 0、readded 0 |
| 8 | draw_zones | ✓ | 1.17 | 分区框 4 |
| 9 | draw_wires | ✓ | 1.78 | 导线 39，电源/地符号 31 |
| 10 | schematic_check | ✓ | 1.33 | 原理图 DRC {'warn:CHECKFLOATPIN': 2}；图片 ['runs/20261206-204137-demo1-modify/schematic.png'] |
| 11 | verify_netlist | ✓ | 0.0 | 连接 41/41 一致，多连 0，料号不符 0 |
| 12 | simulate | ✓ | 0.03 | 全部通过（15 项）；详见 sim/sim.md |
| 13 | pcb_clear | ✓ | 0.71 | 删除 {'pours': 2, 'lines': 64, 'arcs': 0, 'vias': 95, 'boardOutline': 1}，保留器件 13 个 |
| 14 | pcb_prepare | ✓ | 2.04 | 导入 13 个器件并读取焊盘；编辑器旋转方向 ccw |
| 15 | plan_pcb | ✓ | 0.0 | 规则排布 13 个器件；去耦配对 C1→9/8, C2→24/23, C3→36/35, C4→48/47；自动板框 20.0×42.0 mm（器件占用 16.5×38.9 mm，四周留边 1.5 mm） |
| 16 | pcb_apply | ✓ | 2.1 | 写入坐标 13/13，板框 20.0×42.0 mm，读回焊盘，保存 True |
| 17 | check_pcb | ✓ | 0.45 | 规则 8/8 通过；飞线 144.2 mm |
| 18 | plan_routing | ✓ | 0.01 | 电源：3V3 主干 15 mil≈381 mA，5V 主干 20 mil≈508 mA；直连 14/17（直线 11、倒角 L 3），交给布线引擎 3；地过孔 12 |
| 19 | pcb_route | ✓ | 5.49 | 风格 chamfer45；线宽 20 mil ['5V']、15 mil ['3V3']、8 mil ['$1N715', '$1N739', 'LED', 'SWCLK', 'SWDIO']；铺铜 2 块（GND/L2、GND/L1）；直连 14 条（直线 11），线段保留 20/20；横竖走线占 0.923，信号过孔 10；GND 双层覆铜，地焊盘过孔 12 个；每块覆铜均已铺出，其余网络自动布线（completed），DRC 0 个错误，保存 True |
| 20 | pcb_stitch | ✓ | 3.81 | U2.4（3V3）为散热焊盘 8.4 mm²：底层是地平面，不打过孔，热量经顶层 3V3 铜皮散开；地缝合过孔 73 个（2.5 mm 网格，候选 136 点）；顶层地铜皮 36 块，补孔前孤岛 0 块、补孔 0 个、仍孤立 0 块；DRC 0 个错误 |

各步骤的完整输入输出见 `steps/`，网表见 `netlist.enet`。

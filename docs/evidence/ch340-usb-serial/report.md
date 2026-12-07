# 设计闭环运行报告：demo1

结果：通过

| # | 步骤 | 结果 | 耗时 (s) | 说明 |
| --- | --- | --- | --- | --- |
| 1 | lint | ✓ | 0.0 | 错误 0、建议 0、提示 1 |
| 2 | environment | ✓ | 0.0 | 原位修改 ~/Documents/LCEDA-Pro/projects/demo1/demo1.eprj3 中的板子「ch340-usb-serial」 |
| 3 | find_board | ✓ | 0.49 | ch340-usb-serial = ch340-usb-serial_SCH/P1 + PCB |
| 4 | resolve_parts | ✓ | 1.43 | 8/8 个料号解析成功 |
| 5 | symbol_geometry | ✓ | 2.58 | 符号几何读取完成 |
| 6 | plan_schematic | ✓ | 0.0 | 可读性 {'labels': 14, 'flags': 21, 'crossings': 0, 'wiresThroughParts': 0, 'overlaps': 0} |
| 7 | sch_refresh | ✓ | 1.76 | 删除旧绘图元素 {'wires': 37, 'rectangles': 4, 'texts': 4, 'netflags': 21}；器件 moved 10、added 0、readded 0 |
| 8 | draw_zones | ✓ | 1.16 | 分区框 4 |
| 9 | draw_wires | ✓ | 1.7 | 导线 37，电源/地符号 21 |
| 10 | schematic_check | ✓ | 1.36 | 原理图 DRC {'warn:CHECKFLOATPIN': 1}；图片 ['runs/20261206-204206-demo1-modify/schematic.png'] |
| 11 | verify_netlist | ✓ | 0.0 | 连接 39/39 一致，多连 0，料号不符 0 |
| 12 | simulate | ✓ | 0.03 | 全部通过（8 项）；详见 sim/sim.md |
| 13 | pcb_clear | ✓ | 0.72 | 删除 {'pours': 2, 'lines': 74, 'arcs': 0, 'vias': 57, 'boardOutline': 1}，保留器件 10 个 |
| 14 | pcb_prepare | ✓ | 2.09 | 导入 10 个器件并读取焊盘；编辑器旋转方向 ccw |
| 15 | plan_pcb | ✓ | 0.0 | 规则排布 10 个器件；去耦配对 C3→16/None；自动板框 29.5×21.0 mm（器件占用 26.3×17.6 mm，四周留边 1.5 mm） |
| 16 | pcb_apply | ✓ | 2.05 | 写入坐标 10/10，板框 29.5×21.0 mm，读回焊盘，保存 True |
| 17 | check_pcb | ✓ | 0.41 | 规则 5/5 通过；飞线 147.2 mm |
| 18 | plan_routing | ✓ | 0.01 | 电源：5V 主干 15 mil≈381 mA；直连 8/15（直线 7、倒角 L 1），交给布线引擎 7；地过孔 8（未能打孔 ['J1.B1A12']） |
| 19 | pcb_route | ✓ | 4.29 | 风格 chamfer45；线宽 15 mil ['5V']、8 mil ['$1N521', '$1N542', 'CC1', 'RXD', 'TXD', 'USB_DN', 'USB_DP', 'V3']；铺铜 2 块（GND/L2、GND/L1）；直连 8 条（直线 7），线段保留 10/10；横竖走线占 0.906，信号过孔 7；GND 双层覆铜，地焊盘过孔 8 个（未能打孔 ['J1.B1A12']）；每块覆铜均已铺出，其余网络自动布线（completed），DRC 0 个错误，保存 True |
| 20 | pcb_stitch | ✓ | 3.61 | 地缝合过孔 42 个（2.5 mm 网格，候选 96 点）；顶层地铜皮 37 块，补孔前孤岛 0 块、补孔 0 个、仍孤立 0 块；DRC 0 个错误 |

各步骤的完整输入输出见 `steps/`，网表见 `netlist.enet`。

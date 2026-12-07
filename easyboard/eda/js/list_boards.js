// 只读：列出当前工程中的板子（名称、原理图、PCB 及 UUID）
return { boards: (await eda.dmt_Board.getAllBoardsInfo()).map((b) => ({ name: b.name, sch: b.schematic && b.schematic.name, schUuid: b.schematic && b.schematic.uuid, pcb: b.pcb && b.pcb.name, pcbUuid: b.pcb && b.pcb.uuid })) };

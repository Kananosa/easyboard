// 只读：列出当前工程中的板子（名称、原理图、PCB 及 UUID）。先等工程就绪：新开的会话里工程可能尚未加载完。
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
let proj;
for (let i = 0; i < 20 && !proj; i++) { proj = await eda.dmt_Project.getCurrentProjectInfo(); if (!proj) await sleep(1000); }
if (!proj) throw new Error('当前会话没有打开工程（工程尚未加载）');
await eda.dmt_Project.waitForReady(proj.uuid, 60000);
let boards;
for (let i = 0; i < 10 && !Array.isArray(boards); i++) { boards = await eda.dmt_Board.getAllBoardsInfo(); if (!Array.isArray(boards)) await sleep(1000); }
return { project: proj.friendlyName, boards: (boards || []).map((b) => ({ name: b.name, sch: b.schematic && b.schematic.name, schUuid: b.schematic && b.schematic.uuid,
  pcb: b.pcb && b.pcb.name, pcbUuid: b.pcb && b.pcb.uuid })) };

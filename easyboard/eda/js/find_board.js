// 在已打开的工程中按名称找到板子，返回其原理图（首页）与 PCB 标识。args: { board }
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
let proj;
for (let i = 0; i < 20 && !proj; i++) { proj = await eda.dmt_Project.getCurrentProjectInfo(); if (!proj) await sleep(1000); }
if (!proj) throw new Error('未能读取当前工程');
await eda.dmt_Project.waitForReady(proj.uuid, 60000);
const boards = await eda.dmt_Board.getAllBoardsInfo();
const b = boards.find((x) => x.name === __CLI__.args.board);
if (!b || !b.schematic || !b.pcb) throw new Error(`工程中没有名为「${__CLI__.args.board}」的完整板子；现有：${boards.map((x) => x.name).join(', ')}`);
const sch = (await eda.dmt_Schematic.getAllSchematicsInfo()).find((s) => s.uuid === b.schematic.uuid);
return { projectUuid: proj.uuid, boardName: b.name, schematicUuid: sch.uuid, schematicName: sch.name,
         pageName: sch.page[0].name, pageUuid: sch.page[0].uuid, pcbUuid: b.pcb.uuid, boardsBefore: boards.length - 1 };

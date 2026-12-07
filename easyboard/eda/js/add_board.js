// 在已打开的工程里新增一套「Board = 原理图 + PCB」并按给定名称命名，工程中已有的板子保持不变。
// args: { name }   名称已被占用时自动加序号
const a = __CLI__.args;
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
const log = [];
let proj;
for (let i = 0; i < 20 && !proj; i++) {
  proj = await eda.dmt_Project.getCurrentProjectInfo();
  if (!proj) await sleep(1000);
}
if (!proj) throw new Error('未能读取当前工程（工程尚未打开）');
const ready = () => eda.dmt_Project.waitForReady(proj.uuid, 60000);
await ready();
const taken = new Set([...(await eda.dmt_Board.getAllBoardsInfo()).map((b) => b.name),
  ...(await eda.dmt_Schematic.getAllSchematicsInfo()).map((s) => s.name), ...(await eda.dmt_Pcb.getAllPcbsInfo()).map((p) => p.name)]);
let name = a.name, k = 2;
while (taken.has(name) || taken.has(name + '_SCH') || taken.has(name + '_PCB')) name = `${a.name}_${k++}`;
const before = (await eda.dmt_Board.getAllBoardsInfo()).length;
const schUuid = await eda.dmt_Schematic.createSchematic();
const pcbUuid = await eda.dmt_Pcb.createPcb();
await ready();
const boardName = await eda.dmt_Board.createBoard(schUuid, pcbUuid);
if (!schUuid || !pcbUuid || !boardName) throw new Error(`新建板子失败 sch=${schUuid} pcb=${pcbUuid} board=${boardName}`);
await ready();
log.push(['created', boardName, schUuid, pcbUuid]);
// 改名后回读确认；新建的文档偶尔尚未就绪导致改名不生效，最多重试 5 次
const boardNow = async () => (await eda.dmt_Board.getAllBoardsInfo()).find((b) => b.schematic && b.schematic.uuid === schUuid);
for (let i = 0; i < 5; i++) {
  const b = await boardNow();
  const sn = ((await eda.dmt_Schematic.getAllSchematicsInfo()).find((x) => x.uuid === schUuid) || {}).name;
  const pn = ((await eda.dmt_Pcb.getAllPcbsInfo()).find((x) => x.uuid === pcbUuid) || {}).name;
  if (b && b.name === name && sn === name + '_SCH' && pn === name + '_PCB') { log.push(['renamed', i]); break; }
  if (!b || b.name !== name) log.push(['renameBoard', i, await eda.dmt_Board.modifyBoardName(b ? b.name : boardName, name)]);
  if (sn !== name + '_SCH') log.push(['renameSchematic', i, await eda.dmt_Schematic.modifySchematicName(schUuid, name + '_SCH')]);
  if (pn !== name + '_PCB') log.push(['renamePcb', i, await eda.dmt_Pcb.modifyPcbName(pcbUuid, name + '_PCB')]);
  await ready();
  await sleep(1000);
}
let sch = (await eda.dmt_Schematic.getAllSchematicsInfo()).find((s) => s.uuid === schUuid);
if (!sch.page || sch.page.length === 0) {
  log.push(['createSchematicPage', await eda.dmt_Schematic.createSchematicPage(schUuid)]);
  await ready();
  sch = (await eda.dmt_Schematic.getAllSchematicsInfo()).find((s) => s.uuid === schUuid);
}
const board = (await eda.dmt_Board.getAllBoardsInfo()).find((b) => b.schematic && b.schematic.uuid === schUuid);
return { projectUuid: proj.uuid, boardName: board ? board.name : boardName, schematicUuid: sch.uuid, schematicName: sch.name,
         pageName: sch.page[0].name, pageUuid: sch.page[0].uuid, pcbUuid, boardsBefore: before, log };

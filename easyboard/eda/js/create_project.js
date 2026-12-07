// 新建工程并确认存在一套「Board = 原理图 + PCB」与首个图页，返回后续步骤需要的标识。
// 4.1.126 半离线模式下 createProject 会自动建好 Board1、原理图和 PCB1（与接口文档描述不同），
// 而且是在 openProject / waitForReady 返回之后异步生成的。立即检查会误判为「没有」，导致重复建一套。
// 因此先轮询到工程树稳定，再决定复用还是新建。
// args: { friendlyName, projectName, description?, settleMs? }
const a = __CLI__.args;
const log = [];
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
const projectUuid = await eda.dmt_Project.createProject(a.friendlyName, a.projectName, undefined, undefined, a.description || '');
if (!projectUuid) throw new Error('createProject 返回 undefined（工程名可能重复或不合法：仅支持字母、数字、中划线）');
log.push(['createProject', projectUuid]);
// 刚创建的工程有时尚未登记完成，openProject 会立即返回 false；稍等重试
let opened = false;
for (let i = 0; i < 5 && !opened; i++) {
  opened = await eda.dmt_Project.openProject(projectUuid);
  log.push(['openProject', i + 1, opened]);
  if (!opened) await sleep(1000);
}
if (!opened) throw new Error('openProject 重试 5 次仍失败，工程 ' + projectUuid);
if (!(await eda.dmt_Project.waitForReady(projectUuid, 60000))) throw new Error('打开工程后 waitForReady 超时');

const t0 = Date.now();
let board, prev = '', stable = 0;
while (Date.now() - t0 < (a.settleMs || 15000)) {
  const boards = await eda.dmt_Board.getAllBoardsInfo();
  const cur = JSON.stringify(boards.map((b) => [b.name, b.schematic && b.schematic.uuid, b.pcb && b.pcb.uuid]));
  stable = cur === prev ? stable + 1 : 0;
  prev = cur;
  board = boards.find((b) => b.schematic && b.pcb);
  log.push(['poll', Date.now() - t0, cur]);
  if ((board && stable >= 1) || (!board && stable >= 3)) break;
  await sleep(1000);
}
if (!board) {
  const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
  const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  const schUuid = (schs.find((s) => !s.parentBoardName) || {}).uuid || (await eda.dmt_Schematic.createSchematic());
  const pcbUuid = (pcbs.find((p) => !p.parentBoardName) || {}).uuid || (await eda.dmt_Pcb.createPcb());
  await eda.dmt_Project.waitForReady(projectUuid, 60000);
  const name = await eda.dmt_Board.createBoard(schUuid, pcbUuid);
  if (!name) throw new Error('createBoard 失败');
  log.push(['createBoard', name, schUuid, pcbUuid]);
  await eda.dmt_Project.waitForReady(projectUuid, 60000);
  board = (await eda.dmt_Board.getAllBoardsInfo()).find((b) => b.name === name);
} else {
  log.push(['reuseBoard', board.name]);
}

let sch = (await eda.dmt_Schematic.getAllSchematicsInfo()).find((s) => s.uuid === board.schematic.uuid);
if (!sch.page || sch.page.length === 0) {
  log.push(['createSchematicPage', await eda.dmt_Schematic.createSchematicPage(sch.uuid)]);
  await eda.dmt_Project.waitForReady(projectUuid, 60000);
  sch = (await eda.dmt_Schematic.getAllSchematicsInfo()).find((s) => s.uuid === board.schematic.uuid);
}

return {
  projectUuid,
  boardName: board.name,
  schematicUuid: sch.uuid,
  schematicName: sch.name,
  pageName: sch.page[0].name,
  pageUuid: sch.page[0].uuid,
  pcbUuid: board.pcb.uuid,
  log,
};

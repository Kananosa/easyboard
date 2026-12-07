// 在已打开的工程中按板子名称找到 PCB 并打开为当前文档。args: { board }
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
let proj;
for (let i = 0; i < 20 && !proj; i++) { proj = await eda.dmt_Project.getCurrentProjectInfo(); if (!proj) await sleep(1000); }
if (!proj) throw new Error('未能读取当前工程');
await eda.dmt_Project.waitForReady(proj.uuid, 60000);
const boards = await eda.dmt_Board.getAllBoardsInfo();
const b = boards.find((x) => x.name === __CLI__.args.board);
if (!b || !b.pcb) throw new Error(`工程中没有名为「${__CLI__.args.board}」且带 PCB 的板子；现有：${boards.map((x) => x.name).join(', ')}`);
const tab = await eda.dmt_EditorControl.openDocument(b.pcb.uuid);
if (tab) { try { await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { /* 激活失败时仍按 UUID 等待 */ } } // 懒加载标签页须激活后才加载
if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab || b.pcb.uuid, 20000))) {
  throw new Error('PCB 文档未能加载（状态 ' + (await eda.dmt_EditorControl.getDocumentReadyState(tab || b.pcb.uuid)) + '）。常见原因：该 PCB 正在另一个编辑器窗口中打开，同一文档不能在两个窗口同时加载；请在其他窗口关闭该 PCB 标签页后重试');
}
const ready = true;
return { project: proj.friendlyName, board: b.name, pcbUuid: b.pcb.uuid, pcbName: b.pcb.name, ready };

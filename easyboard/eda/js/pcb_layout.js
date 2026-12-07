// 打开 PCB → 从原理图导入 → 画板框 → 自动布局（作业模式）→ 回读器件坐标 → PCB DRC → 保存。
// 每步记录结果与耗时，单步失败不中断。坐标单位 mil。
// args: { pcbUuid, schematicUuid, boardMil: [w, h], autoLayout: true, layoutTimeoutMs }
const a = __CLI__.args;
const steps = [];
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
const step = async (name, fn) => {
  const t0 = Date.now();
  try { const value = await fn(); steps.push({ name, ok: true, ms: Date.now() - t0, value }); return value; }
  catch (e) { steps.push({ name, ok: false, ms: Date.now() - t0, error: String((e && e.message) || e) }); return undefined; }
};
const components = async () => (await eda.pcb_PrimitiveComponent.getAll()).map((c) => {
  const g = (k) => (typeof c['getState_' + k] === 'function' ? c['getState_' + k]() : undefined);
  return { ref: g('Designator'), x: g('X'), y: g('Y'), rotation: g('Rotation'), layer: g('Layer'), primitiveId: g('PrimitiveId') };
});

const tab = await step('openDocument', () => eda.dmt_EditorControl.openDocument(a.pcbUuid));
await step('waitForDocumentReady', () => eda.dmt_EditorControl.waitForDocumentReady(tab || a.pcbUuid, 60000));
await step('importChanges', () => eda.pcb_Document.importChanges(a.schematicUuid, true));
await step('componentsAfterImport', components);
const [w, h] = a.boardMil;
await step('boardOutline', async () => {
  const poly = eda.pcb_MathPolygon.createPolygon([0, 0, 'L', w, 0, w, h, 0, h, 0, 0]);
  const pl = await eda.pcb_PrimitivePolyline.create('', 11, poly, 10, false); // 11 = BOARD_OUTLINE
  return pl && pl.getState_PrimitiveId();
});
let jobId;
if (a.autoLayout !== false) {
  const job = await step('startAutoLayout', () => eda.pcb_Document.startAutoLayout());
  jobId = job && job.jobId;
  if (jobId) {
    const t0 = Date.now();
    let st;
    while (Date.now() - t0 < (a.layoutTimeoutMs || 300000)) {
      await sleep(1000);
      st = await eda.pcb_Document.getAutoJobStatus(jobId);
      if (!st || ['completed', 'failed', 'cancelled', 'canceled', 'error'].includes(String(st.state).toLowerCase())) break;
    }
    steps.push({ name: 'autoLayoutStatus', ok: !!st && String(st.state).toLowerCase() === 'completed', ms: Date.now() - t0, value: st });
    await step('autoLayoutLog', () => eda.pcb_Document.getAutoJobLog(jobId));
  }
}
const placed = await step('componentsAfterLayout', components);
const drc = await step('pcbDrc', () => eda.pcb_Drc.check(true, false, true));
await step('save', () => eda.pcb_Document.save());
return { steps, components: placed, drc, boardMil: [w, h] };

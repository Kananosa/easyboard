// 只读：打开指定 PCB，统计器件、走线（按层）、过孔（按网络）、覆铜与实际铺出的铜皮块数，并做一次 DRC。args: { pcbUuid }
const a = __CLI__.args;
const st = (o, k) => (typeof o['getState_' + k] === 'function' ? o['getState_' + k]() : undefined);
const tab = await eda.dmt_EditorControl.openDocument(a.pcbUuid);
if (tab) { try { await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { /* 激活失败时仍按 UUID 等待 */ } }
if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab || a.pcbUuid, 20000))) {
  return { ready: false, state: await eda.dmt_EditorControl.getDocumentReadyState(a.pcbUuid),
           hint: '该 PCB 可能正在另一个编辑器窗口中打开，请先关闭那个标签页' };
}
const count = (arr, key) => arr.reduce((m, x) => { const k = key(x); m[k] = (m[k] || 0) + 1; return m; }, {});
const lines = await eda.pcb_PrimitiveLine.getAll();
const vias = await eda.pcb_PrimitiveVia.getAll();
const pourOf = {};
for (const p of await eda.pcb_PrimitivePour.getAll()) pourOf[st(p, 'PrimitiveId')] = `${st(p, 'Net')}/L${st(p, 'Layer')}`;
const fills = {};
for (const q of await eda.pcb_PrimitivePoured.getAll()) fills[pourOf[st(q, 'PourPrimitiveId')] || '?'] = (st(q, 'PourFills') || []).length;
let drc;
try {
  const r = await eda.pcb_Drc.checkDetailed({ includeGroups: true });
  drc = { errors: r.totalCount, groups: (r.groups || []).filter((g) => g.count).map((g) => `${g.name}:${g.count}`) };
} catch (e) { drc = { error: String((e && e.message) || e) }; }
return { ready: true, components: (await eda.pcb_PrimitiveComponent.getAll()).length,
         tracksByLayer: count(lines.filter((l) => [1, 2].includes(st(l, 'Layer'))), (l) => `L${st(l, 'Layer')}`),
         viasByNet: count(vias, (v) => st(v, 'Net') || '无网络'), pours: Object.keys(pourOf).map((k) => pourOf[k]), pourFills: fills, drc };

// 原位修改覆铜：删除已有覆铜，按规划顺序（先分区、后整板平面）重建，填充并检查每块是否铺出铜，再 DRC、保存。走线与过孔不动。
// args: { pours: [{ net, layer, rect, priority, role }] }
const a = __CLI__.args;
const st = (o, k) => (typeof o['getState_' + k] === 'function' ? o['getState_' + k]() : undefined);
const old = (await eda.pcb_PrimitivePour.getAll()).map((p) => st(p, 'PrimitiveId'));
if (old.length) await eda.pcb_PrimitivePour.delete(old);
const order = [...a.pours].sort((x, y) => x.priority - y.priority);
const perLayer = {}, ids = [];
for (const q of order) {
  const pri = perLayer[q.layer] = (perLayer[q.layer] === undefined ? 0 : perLayer[q.layer] + 1);
  const [x0, y0, x1, y1] = q.rect;
  const poly = eda.pcb_MathPolygon.createPolygon([x0, y0, 'L', x1, y0, x1, y1, x0, y1, x0, y0]);
  const p = await eda.pcb_PrimitivePour.create(q.net, q.layer, poly, 'solid', false, `${q.net}_L${q.layer}`, pri);
  ids.push({ id: p && p.getState_PrimitiveId(), net: q.net, layer: q.layer, role: q.role, priority: pri,
             actualPriority: p && typeof p.getState_PourPriority === 'function' ? p.getState_PourPriority() : null });
}
const res = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
const fills = ids.map((q) => { const r = (res || []).find((x) => x && x.pourPrimitiveId === q.id); return { ...q, fillCount: r && r.pourFills ? r.pourFills.length : 0 }; });
let drc;
try { drc = await eda.pcb_Drc.check(true, false, true); } catch (e) { drc = { error: String((e && e.message) || e) }; }
const saved = await eda.pcb_Document.save();
return { deleted: old.length, fills, drc, saved };

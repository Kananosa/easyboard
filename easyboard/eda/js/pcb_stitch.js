// 布线后加过孔（地缝合 / 散热 / 孤岛补孔）：创建过孔 → 重新铺铜 → 读回各覆铜实际铺出的铜皮轮廓 → （可选）DRC → 保存。
// args: { net, holeMil, diameterMil, vias: [{x, y}], drc: true|false }
// 铜皮轮廓 complexPolygon 单位为 10 mil，由程序换算；只读回 net 网络的覆铜。
const a = __CLI__.args;
const st = (o, k) => (typeof o['getState_' + k] === 'function' ? o['getState_' + k]() : undefined);
let created = 0;
for (const v of a.vias || []) {
  if (await eda.pcb_PrimitiveVia.create(a.net, v.x, v.y, a.holeMil, a.diameterMil)) created += 1;
}
await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
const pours = {};
for (const p of await eda.pcb_PrimitivePour.getAll()) pours[st(p, 'PrimitiveId')] = { net: st(p, 'Net'), layer: st(p, 'Layer') };
const fills = [];
for (const q of await eda.pcb_PrimitivePoured.getAll()) {
  const owner = pours[st(q, 'PourPrimitiveId')] || {};
  if (owner.net !== a.net) continue;
  for (const f of st(q, 'PourFills') || []) fills.push({ layer: owner.layer, polygon: (f.path && f.path.complexPolygon) || [] });
}
let drc = null;
if (a.drc) {
  try {
    const r = await eda.pcb_Drc.checkDetailed({ includeGroups: true });
    drc = { groups: (r.groups || []).filter((g) => g.count).map((g) => ({ name: g.name, count: g.count })),
            noConnection: (r.violations || []).filter((v) => v.errorType === 'No Connection').length,
            violations: (r.violations || []).slice(0, 20).map((v) => ({ type: v.errorType, rule: v.ruleName, x: v.position && v.position.x, y: v.position && v.position.y, o1: v.obj1Type, o2: v.obj2Type })) };
  } catch (e) { drc = { error: String((e && e.message) || e) }; }
}
const vias = (await eda.pcb_PrimitiveVia.getAll()).map((v) => ({ net: st(v, 'Net') || '', x: st(v, 'X'), y: st(v, 'Y'), d: st(v, 'Diameter') }));
const saved = await eda.pcb_Document.save();
return { created, fills, drc, vias, saved };

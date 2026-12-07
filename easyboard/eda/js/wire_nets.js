// 每个要连接的引脚沿所在一侧画一段引出短线并写网络名，同名网络由编辑器自动连通。
// 可选 expectNames：按手册核对符号引脚名，不一致的引脚不连线并报告。
// args: { projectId, schematicName, pageName, stub, components: { REF: { primitiveId, pageName?, pins: { num: net }, expectNames?: { num: name } } } }
const a = __CLI__.args;
const id = { projectId: a.projectId, schematicName: a.schematicName, pageName: a.pageName };
const stub = a.stub || 20;
const wires = [];
const nameCheck = [];
for (const [ref, c] of Object.entries(a.components)) {
  const cid = { ...id, pageName: c.pageName || a.pageName };
  const g = await eda.sch_SourcePin.getGeometry({ ...cid, primitiveId: c.primitiveId });
  if (!g.ok) { wires.push({ ref, error: g.error }); continue; }
  const byNum = Object.fromEntries(g.value.map((p) => [String(p.pinNumber), p]));
  for (const [num, net] of Object.entries(c.pins)) {
    const p = byNum[num];
    if (!p) { wires.push({ ref, num, net, ok: false, error: 'PIN_NOT_FOUND' }); continue; }
    const want = c.expectNames && c.expectNames[num];
    if (want) {
      const ok = p.pinName.split('-')[0].toUpperCase() === String(want).toUpperCase();
      nameCheck.push({ ref, num, symbolName: p.pinName, expected: want, ok });
      if (!ok) { wires.push({ ref, num, net, ok: false, error: 'PIN_NAME_MISMATCH' }); continue; }
    }
    // 连接点在本体包围盒哪一侧就朝哪一侧引出，与坐标轴方向约定无关
    const b = p.bodyBBox;
    let dx = 0, dy = 0;
    if (p.x < b.minX) dx = -stub; else if (p.x > b.maxX) dx = stub;
    else if (p.y > b.maxY) dy = stub; else if (p.y < b.minY) dy = -stub;
    const r = await eda.sch_SourcePrimitiveWire.add({ ...cid, line: [[p.x, p.y], [p.x + dx, p.y + dy]], net });
    wires.push({ ref, num, net, ok: r.ok, error: r.ok ? undefined : r.error });
  }
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: a.projectId, timeoutMs: 60000 });
return { nameCheck, wires, persisted };

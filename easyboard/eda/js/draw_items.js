// 画导线与电源 / 地符号。带 net 的导线显示网络标签（只用于跨块接口），其余为普通导线。
// args: { projectId, schematicName, pageUuids: {图页名: UUID}, wires: [{ pageName, line, net?, canvas? }], flags: [{ pageName, type: 'Power'|'Ground', net, x, y, rotation }] }
// canvas 导线（导线与导线相接的部分）在数据接口写完、落盘后，打开图页用画布接口创建并保存：
// 数据接口每次写入是独立的导线组，端点重合也不连通；画布接口会并入落点所在的导线组并自动打断。
const a = __CLI__.args;
const id = (pageName) => ({ projectId: a.projectId, schematicName: a.schematicName, pageName });
const wires = [];
for (const w of a.wires.filter((x) => !x.canvas)) {
  const opts = { ...id(w.pageName), line: w.line };
  if (w.net) opts.net = w.net;
  const r = await eda.sch_SourcePrimitiveWire.add(opts);
  wires.push(r.ok ? { ok: true } : { ok: false, error: r.error, line: w.line });
}
const flags = [];
for (const f of a.flags) {
  const r = await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id(f.pageName), type: f.type, net: f.net, x: f.x, y: f.y, rotation: f.rotation });
  flags.push(r.ok ? { ok: true } : { ok: false, error: r.error, flag: f });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: a.projectId, timeoutMs: 60000 });
const canvas = a.wires.filter((x) => x.canvas);
let saved = null;
for (const pageName of [...new Set(canvas.map((w) => w.pageName))]) {
  const uuid = (a.pageUuids || {})[pageName];
  if (!uuid) { for (const w of canvas.filter((x) => x.pageName === pageName)) wires.push({ ok: false, error: 'no pageUuid', line: w.line }); continue; }
  const tab = await eda.dmt_EditorControl.openDocument(uuid);
  if (tab) { try { await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { /* 激活失败时仍按 UUID 等待 */ } }
  await eda.dmt_EditorControl.waitForDocumentReady(tab || uuid, 30000);
  for (const w of canvas.filter((x) => x.pageName === pageName)) {
    let r = null; let err = null;
    try { r = await eda.sch_PrimitiveWire.create(w.line.flat()); } catch (e) { err = String((e && e.message) || e); }
    wires.push(r ? { ok: true, canvas: true } : { ok: false, canvas: true, error: err || 'create returned empty', line: w.line });
  }
  saved = await eda.sch_Document.save();
}
return { wires: { total: wires.length, canvas: canvas.length, failed: wires.filter((x) => !x.ok) }, flags: { total: flags.length, failed: flags.filter((x) => !x.ok) }, persisted, saved };

// 原位修改原理图：删除本页之前生成的导线、电源 / 地符号、分区框与文字；按新位置更新已有器件（保留器件对象与唯一 ID，
// PCB 关联不变）；规格中有而页面上没有的器件新增；页面上有而规格中没有的器件保留不动，只报告。
// 器件引用已丢失的对象（编辑器报 MISSDEVICE）删除后按库重新放置（action: readded），PCB 需重新导入。
// args: { projectId, schematicName, pageName, pageUuid, parts: [{ ref, x, y, rotation, libraryUuid, name }] }
const a = __CLI__.args;
const st = (o, k) => (typeof o['getState_' + k] === 'function' ? o['getState_' + k]() : undefined);
const tab = await eda.dmt_EditorControl.openDocument(a.pageUuid);
if (tab) { try { await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { /* 激活失败时仍按 UUID 等待 */ } } // 懒加载标签页须激活后才加载
await eda.dmt_EditorControl.waitForDocumentReady(tab || a.pageUuid, 60000);
const removed = {};
const del = async (cls, name, ids) => { if (ids.length) await cls.delete(ids); removed[name] = ids.length; };
await del(eda.sch_PrimitiveWire, 'wires', await eda.sch_PrimitiveWire.getAllPrimitiveId());
await del(eda.sch_PrimitiveRectangle, 'rectangles', await eda.sch_PrimitiveRectangle.getAllPrimitiveId());
await del(eda.sch_PrimitiveText, 'texts', await eda.sch_PrimitiveText.getAllPrimitiveId());
const comps = await eda.sch_PrimitiveComponent.getAll();
await del(eda.sch_PrimitiveComponent, 'netflags', comps.filter((c) => st(c, 'ComponentType') === 'netflag').map((c) => st(c, 'PrimitiveId')));
const parts = {};
const broken = [];  // 器件引用丢失（器件 / 封装 UUID 为空）的对象：删除后按库重新放置，否则 DRC 报 MISSDEVICE / MISSFOOTPRINT
for (const c of comps) {
  if (st(c, 'ComponentType') !== 'part') continue;
  const ref = st(c, 'Component') || {};
  if (!ref.uuid) broken.push({ d: st(c, 'Designator'), id: st(c, 'PrimitiveId') });
  else parts[st(c, 'Designator')] = st(c, 'PrimitiveId');
}
if (broken.length) await del(eda.sch_PrimitiveComponent, 'brokenParts', broken.filter((b) => a.parts.some((p) => p.ref === b.d)).map((b) => b.id));
const id = { projectId: a.projectId, schematicName: a.schematicName, pageName: a.pageName };
const placed = [];
// 第一阶段（画布接口）：移动已有器件，保存，关闭本图页标签
for (const p of a.parts.filter((q) => parts[q.ref])) {
  // 用画布接口移动：实测数据接口 update 在部分图页上会清空器件引用（编辑器随后报 MISSDEVICE / MISSFOOTPRINT）
  let ok = false; let err = null;
  try { ok = !!(await eda.sch_PrimitiveComponent.modify(parts[p.ref], { x: p.x, y: p.y, rotation: p.rotation || 0 })); } catch (e) { err = String((e && e.message) || e); }
  placed.push(ok ? { ref: p.ref, primitiveId: parts[p.ref], action: 'moved' } : { ref: p.ref, error: err || 'modify failed', action: 'move' });
}
const extra = Object.keys(parts).filter((d) => !a.parts.some((p) => p.ref === d));
const saved = await eda.sch_Document.save();
// 回读核对（画布接口，须在关闭前）：移动过的器件都还有器件引用
const lost = (await eda.sch_PrimitiveComponent.getAll()).filter((c) => st(c, 'ComponentType') === 'part' && !(st(c, 'Component') || {}).uuid).map((c) => st(c, 'Designator'));
// 关闭标签，避免之后打开着的旧画布副本被保存而覆盖数据接口写入的内容（实测会丢失整页导线与符号）
let closed = false;
if (tab) { try { closed = !!(await eda.dmt_EditorControl.closeDocument(tab)); } catch (e) { closed = false; } }
// 第二阶段（数据接口）：新增或重放器件
for (const p of a.parts.filter((q) => !parts[q.ref])) {
  const r = await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: p.libraryUuid, name: p.name, x: p.x, y: p.y, designator: p.ref, rotation: p.rotation || 0 });
  const again = broken.some((b) => b.d === p.ref);
  placed.push(r.ok ? { ref: p.ref, primitiveId: r.value.primitiveId, action: again ? 'readded' : 'added' } : { ref: p.ref, error: r.error, action: 'add' });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: a.projectId, timeoutMs: 60000 });
return { removed, placed, keptNotInSpec: extra, saved, closed, persisted, lostDevice: lost };

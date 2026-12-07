// 用 Source API 放置器件，等待落盘后返回每个器件的图元 ID。
// args: { projectId, schematicName, pageName, parts: [{ ref, libraryUuid, name, x, y, rotation?, pageName? }] }
const a = __CLI__.args;
const id = { projectId: a.projectId, schematicName: a.schematicName, pageName: a.pageName };
const placed = [];
for (const p of a.parts) {
  const r = await eda.sch_SourcePrimitiveComponent.add({
    ...id, pageName: p.pageName || a.pageName, libraryUuid: p.libraryUuid, name: p.name, x: p.x, y: p.y, designator: p.ref, rotation: p.rotation || 0,
  });
  placed.push(r.ok ? { ref: p.ref, primitiveId: r.value.primitiveId, designator: r.value.designator }
    : { ref: p.ref, error: r.error });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: a.projectId, timeoutMs: 60000 });
return { placed, persisted };

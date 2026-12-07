// 画功能分区：矩形框 + 左上角标题文字。
// args: { projectId, schematicName, zones: [{ pageName, title, x, y, width, height, titleAt: [x, y] }] }
const a = __CLI__.args;
const out = [];
for (const z of a.zones) {
  const id = { projectId: a.projectId, schematicName: a.schematicName, pageName: z.pageName };
  const r = await eda.sch_SourcePrimitiveRectangle.add({ ...id, x: z.x, y: z.y, width: z.width, height: z.height });
  const t = await eda.sch_SourcePrimitiveText.add({ ...id, text: z.title, x: z.titleAt[0], y: z.titleAt[1] });
  out.push({ title: z.title, rect: r.ok ? r.value : r.error, text: t.ok ? t.value : t.error, ok: r.ok && t.ok });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: a.projectId, timeoutMs: 60000 });
return { zones: out, persisted };

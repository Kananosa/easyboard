// 只读：打开原理图图页，导出编辑器生成的 ngspice 仿真网表文本。args: { pageUuid }
const a = __CLI__.args;
const tab = await eda.dmt_EditorControl.openDocument(a.pageUuid);
if (tab) { try { await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { /* 激活失败时仍按 UUID 等待 */ } }
await eda.dmt_EditorControl.waitForDocumentReady(tab || a.pageUuid, 30000);
const f = await eda.sch_ManufactureData.getSimulationNetlistFile('easyboard', 'Ngspice');
const text = f ? await f.text() : null;
if (tab) { try { await eda.dmt_EditorControl.closeDocument(tab); } catch (e) { /* 只读，无需保存 */ } }
return { ok: !!text, name: f && f.name, text };

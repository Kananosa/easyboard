// 打开图页并等画布与源数据一致，导出 JLCEDA 网表与原理图 PNG（多页时为 zip），运行原理图 DRC（返回明细）。
// args: { pageUuid, netlistName, pngWidth? }
const a = __CLI__.args;
const tab = await eda.dmt_EditorControl.openDocument(a.pageUuid);
if (tab) { try { await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { /* 激活失败时仍按 UUID 等待 */ } } // 懒加载标签页须激活后才加载
const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab || a.pageUuid, 60000);
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
const file = await eda.sch_ManufactureData.getNetlistFile(a.netlistName || 'netlist', 'JLCEDA');
const netlistText = file ? await file.text() : null;
let drc;
try { drc = await eda.sch_Drc.check(true, false, true); } catch (e) { drc = { error: String((e && e.message) || e) }; }
let image = null;
try {
  const png = await eda.sch_ManufactureData.getPngFile(a.netlistName || 'schematic', { width: a.pngWidth || 2400 });
  if (png) {
    const b64 = await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
      reader.readAsDataURL(png);
    });
    image = { name: png.name, type: png.type, base64: b64 };
  }
} catch (e) { image = { error: String((e && e.message) || e) }; }
return { ready, consistent: { ok: consistent.ok, timeout: consistent.timeout }, netlistText, drc, image };

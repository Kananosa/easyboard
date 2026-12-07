// 按立创 C 编号解析器件：库 UUID、器件名、厂商料号、封装、基础库/扩展库、手册链接、参数字段。
// args: { lcsc: ["C8734", ...] }
const out = {};
for (const c of __CLI__.args.lcsc) {
  try {
    const d = await eda.lib_Device.getByLcscIds(c);
    if (!d) { out[c] = { error: 'NOT_FOUND' }; continue; }
    const p = d.otherProperty || {};
    const skip = new Set(['Symbol', 'Footprint', '3D Model', '3D Model Title', '3D Model Transform', 'Name', 'Designator', 'Add into BOM', 'Convert to PCB']);
    out[c] = {
      libraryUuid: d.libraryUuid,
      name: d.name,
      supplierPart: p['Supplier Part'],
      manufacturer: p['Manufacturer'],
      manufacturerPart: p['Manufacturer Part'],
      footprint: p['Supplier Footprint'],
      partClass: p['JLCPCB Part Class'],
      datasheet: p['Datasheet'],
      description: d.description,
      params: Object.fromEntries(Object.entries(p).filter(([k]) => !skip.has(k))),
    };
  } catch (e) {
    out[c] = { error: String((e && e.message) || e) };
  }
}
return out;

// 按 C 编号读取器件符号的几何（rotation=0，相对锚点，Y 轴向上），供原理图排布在写入前计算坐标。
// args: { lcsc: ["C8734", ...] }
const out = {};
for (const c of __CLI__.args.lcsc) {
  try {
    const d = await eda.lib_Device.getByLcscIds(c);
    const s = d && d.symbol;
    const g = s && (await eda.lib_Symbol.getGeometry(s.uuid, s.libraryUuid));
    out[c] = g
      ? { bodyBBox: g.bodyBBox, fullBBox: g.fullBBox,
          pins: g.pins.map((p) => ({ pinNumber: String(p.pinNumber), pinName: p.pinName, x: p.x, y: p.y, side: p.side, length: p.length })) }
      : { error: 'NO_GEOMETRY' };
  } catch (e) {
    out[c] = { error: String((e && e.message) || e) };
  }
}
return out;

// 只读：按关键字搜索立创器件，返回候选（去掉社区伪编号 C99…），并取回每个候选的参数用于筛选。
// args: { queries: [{ key, limit? }] }
const a = __CLI__.args;
const out = {};
for (const q of a.queries) {
  let items = [];
  for (let i = 0; i < 3 && !items.length; i++) {
    try { items = (await eda.lib_Device.search(q.key, undefined, undefined, 2, q.limit || 30, 1)) || []; }
    catch (e) { await new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), 1500, r)); }
  }
  const ids = [...new Set(items.map((x) => x.supplierId || x.supplierPart || (x.otherProperty || {})['Supplier Part']).filter((c) => c && /^C\d+$/.test(c) && !/^C99\d{6,}$/.test(c)))];
  let full = [];
  if (ids.length) { try { full = (await eda.lib_Device.getByLcscIds(ids.slice(0, q.limit || 30))) || []; } catch (e) { full = []; } }
  out[q.key] = full.map((d) => {
    const p = d.otherProperty || {};
    return { lcsc: d.supplierId || p['Supplier Part'], name: d.name, mpn: p['Manufacturer Part'] || d.manufacturerId, footprint: p['Supplier Footprint'],
             cls: p['JLCPCB Part Class'], value: p['Value'] || p['Frequency'] || null, voltage: p['Voltage Rating'] || null,
             load: p['Load Capacitance'] || null, desc: (d.description || '').slice(0, 90) };
  });
}
return out;

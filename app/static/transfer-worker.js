// These are declared resources, not necessarily painted objects. Return flags only.
self.transferHints = function (page) {
  const {PDFName, PDFArray, PDFDict, PDFStream} = PDFLib;
  const flags = new Set(), seen = new Set();
  const get = (dict, key) => dict?.lookup(PDFName.of(key));
  let budget = 1500;
  function group(resources, key, scan) {
    const dict = get(resources, key);
    if (!dict) return;
    if (!(dict instanceof PDFDict)) { flags.add("unknown"); return; }
    for (const name of dict.keys()) {
      if (--budget < 0) { flags.add("unknown"); break; }
      scan(dict.lookup(name));
    }
  }
  function color(space) {
    const head = space instanceof PDFArray ? space.lookup(0) : space;
    if (head === PDFName.of("ICCBased")) flags.add("icc");
    if (head === PDFName.of("DeviceRGB") || head === PDFName.of("CalRGB")) flags.add("rgb");
    if (head === PDFName.of("Separation") || head === PDFName.of("DeviceN")) flags.add("spot");
  }
  function font(obj) {
    if (!(obj instanceof PDFDict)) { flags.add("unknown"); return; }
    const subtype = get(obj, "Subtype");
    if (subtype === PDFName.of("Type3")) { flags.add("unknown"); return; }
    if (subtype === PDFName.of("Type0")) obj = get(obj, "DescendantFonts")?.lookup(0);
    const descriptor = get(obj, "FontDescriptor");
    if (!["FontFile", "FontFile2", "FontFile3"].some(key => get(descriptor, key) instanceof PDFStream))
      flags.add("font");
  }
  function visit(res, depth) {
    if (!res || seen.has(res)) return;
    if (depth > 8 || !(res instanceof PDFDict)) { flags.add("unknown"); return; }
    seen.add(res);
    group(res, "ColorSpace", color);
    group(res, "Font", font);
    group(res, "XObject", obj => {
      if (!(obj instanceof PDFStream)) { flags.add("unknown"); return; }
      color(get(obj.dict, "ColorSpace"));
      visit(get(obj.dict, "Resources"), depth + 1);
    });
  }
  try { visit(page.node.Resources(), 0); }
  catch { flags.add("unknown"); }
  return Array.from(flags);
};

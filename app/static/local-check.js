// Short-lived worker. Geometry by default, optional resource hints. No rendering.
importScripts("/static/pdf-lib-1.17.1.min.js");

self.onmessage = async ({data: {file, groupSizes, maxPages, maxSide, maxArea, coverGeometry, rawSheets, transfer}}) => {
  const {PDFDocument, PDFName, PDFNumber, EncryptedPDFError} = PDFLib;
  try {
    if (await file.slice(0, 5).text() !== "%PDF-") return postMessage({error:"invalid"});
    const pdf = await PDFDocument.load(await file.arrayBuffer(), {updateMetadata:false});
    const count = pdf.getPageCount();
    if (!count) return postMessage({error:"invalid"});
    if (count > maxPages) return postMessage({count, error:"pages"});
    let first;
    const groups = [], paper = [];
    const mixed = [], cropped = [], rotated = [], oversized = [];
    const hints = [];
    if (transfer) importScripts("/static/transfer-worker.js?v=1");
    for (const [i, page] of pdf.getPages().entries()) {
      const unit = page.node.lookupMaybe(PDFName.of("UserUnit"), PDFNumber)?.asNumber() ?? 1;
      const dims = box => [box.width, box.height].map(n => Math.abs(n) * unit / 72);
      const media = page.getMediaBox(), crop = page.getCropBox();
      const size = dims(media), [w,h] = dims(crop);
      if (![...size,w,h].every(n => Number.isFinite(n) && n > 0)) return postMessage({error:"invalid"});
      if (coverGeometry) {
        // Compare the entire sheet. The visible crop can hide marks and template margins.
        const rect = box => [box.x, box.y, box.x + box.width, box.y + box.height].map(n => n * unit / 72);
        const boxes = {media:rect(media), crop:rect(crop)};
        if (page.node.has(PDFName.of("TrimBox"))) boxes.trim = rect(page.getTrimBox());
        if (page.node.has(PDFName.of("BleedBox"))) boxes.bleed = rect(page.getBleedBox());
        const rotation = page.getRotation().angle;
        if (!Number.isFinite(rotation) || Object.values(boxes).some(b =>
          !b.every(Number.isFinite) || b[2] <= b[0] || b[3] <= b[1])) return postMessage({error:"invalid"});
        return postMessage({first:size, boxes, rotation});
      }
      if (rawSheets) {
        if (![media, crop].every(b => Number.isFinite(b.x) && Number.isFinite(b.y) && b.width > 0 && b.height > 0)
            || !Number.isFinite(page.getRotation().angle)) return postMessage({error:"invalid"});
        paper.push(size);
        if (transfer) hints.push(self.transferHints(page));
      } else if (groupSizes) {
        // Compare each page before rounding/grouping, oriented as displayed.
        paper.push(page.getRotation().angle % 180 ? [size[1], size[0]] : size);
        const group = groups.find(g => size.every((n,j) => Math.abs(n - g.size[j]) < 0.001));
        if (group) group.pages.push(i+1);
        else groups.push({size, pages:[i+1]});
      }
      if (!i) first = size;
      if (size.some((n,j) => Math.abs(n - first[j]) >= 0.001)) mixed.push(i+1);
      if (["x","y","width","height"].some(k => Math.abs(media[k] - crop[k]) * unit >= 0.072)) cropped.push(i+1);
      if (page.getRotation().angle % 360) rotated.push(i+1);
      if (Math.max(w,h) > maxSide || w*h > maxArea) oversized.push(i+1);
    }
    postMessage({count, first, groups, paper, mixed, cropped, rotated, oversized, hints});
  } catch (err) {
    // In the browser bundle some Error subclasses lose their prototype.
    const locked = err instanceof EncryptedPDFError || err?.message === new EncryptedPDFError().message;
    postMessage({error:locked ? "locked" : "unreadable"});
  }
};

// Local print copies. The only network reads are same-origin application assets.
(() => {
  "use strict";
  const el = id => document.getElementById("ed-" + id);
  const tool = document.querySelector(".editor").dataset.tool;
  const tr = (en, zh) => document.documentElement.lang.startsWith("zh") ? zh : en;
  const { PDFDocument, PDFName, PDFArray, rgb } = PDFLib;
  const key = PDFName.of;
  const mm = 72 / 25.4;
  const fmt = x => +x.toFixed(2);
  const dims = p => fmt(p.w / mm) + " × " + fmt(p.h / mm) + " mm";
  const sizeKey = p => Math.round(p.w * 10) + "/" + Math.round(p.h * 10);
  const failure = (en, zh) => new RangeError(tr(en, zh));
  let isSample, source, sheets, common, viewer, render, cached, revision = 0, busy = false;
  const status = (message, error = false) => {
    el("status").classList.toggle("error", error);
    el("status").textContent = message;
  };

  // Map PDF coordinates into upright bottom-left page coordinates, including displaced origins.
  function describe(page, index) {
    const media = page.getMediaBox(), crop = page.getCropBox();
    const x = Math.max(media.x, crop.x), y = Math.max(media.y, crop.y);
    const w = Math.min(media.x + media.width, crop.x + crop.width) - x;
    const h = Math.min(media.y + media.height, crop.y + crop.height) - y;
    const rotation = ((page.getRotation().angle % 360) + 360) % 360;
    const unit = page.node.lookup(key("UserUnit"));
    const matrix = {
      0: [1, 0, 0, 1, -x, -y],
      90: [0, -1, 1, 0, -y, x + w],
      180: [-1, 0, 0, -1, x + w, y + h],
      270: [0, 1, -1, 0, y + h, -x]
    }[rotation];
    if (!matrix || (unit && unit.asNumber() !== 1) ||
        ![w,h].every(v => Number.isFinite(v) && v >= 1 && v <= 14400)) {
      throw failure("Unsupported page geometry on page " + (index+1), "不支持的页面尺寸、单位或角度，页码 " + (index+1));
    }
    const sheet = { index, matrix, w: rotation % 180 ? h : w, h: rotation % 180 ? w : h };
    function box(name) {
      if (!page.node.has(key(name))) return null;
      const r = name === "TrimBox" ? page.getTrimBox() : page.getBleedBox();
      const [a,b,c,d,e,f] = matrix;
      const u = a*r.x + c*r.y + e, v = b*r.x + d*r.y + f;
      const dx = a*r.width + c*r.height, dy = b*r.width + d*r.height;
      const area = { x: Math.min(u,u+dx), y: Math.min(v,v+dy), w: Math.abs(dx), h: Math.abs(dy) };
      return contains(sheet, area) && area.w >= 1 && area.h >= 1 ? area : null;
    }
    sheet.trim = box("TrimBox");
    sheet.bleed = box("BleedBox");
    if (sheet.trim && sheet.bleed && !contains(sheet.bleed, sheet.trim)) sheet.bleed = null;
    return sheet;
  }

  function contains(outer, inner) {
    const {x=0, y=0, w, h} = outer;
    return inner && inner.x >= x - 0.01 && inner.y >= y - 0.01 &&
      inner.x + inner.w <= x + w + 0.01 && inner.y + inner.h <= y + h + 0.01;
  }
  function number(id) {
    const input = el(id);
    if (!input.checkValidity() || !Number.isFinite(input.valueAsNumber)) {
      throw failure("Enter a value within the allowed range.", "请填写允许范围内的数值。");
    }
    return input.valueAsNumber * mm;
  }
  function target() {
    const size = el("size").value;
    if (size === "common") return common;
    if (size === "custom") return { w: number("w"), h: number("h") };
    const [w,h] = size.split(",").map(n => n * mm);
    return {w,h};
  }
  function plan(sheet) {
    const {index, w, h} = sheet;
    const full = {x: 0, y: 0, w, h};
    const part = (area, side = "") => ({area, w: area.w, h: area.h, scale: 1, side});
    if (tool === "resize") {
      const size = target();
      const scale = Math.min(size.w/w, size.h/h, el("fit").value === "shrink" ? 1 : Infinity);
      return [{area: full, w: size.w, h: size.h, scale}];
    }
    if (tool === "crop") {
      const mode = el("box").value;
      let area = sheet[mode];
      if (mode === "manual") {
        const x = number("l"), y = number("b");
        area = {x, y, w: w-x-number("r"), h: h-y-number("t")};
      }
      if (!area || area.w < 1 || area.h < 1) {
        throw failure("Margins exceed page " + (index+1) + ".", "裁切范围超过第 " + (index+1) + " 页。");
      }
      const item = part(area);
      if (mode === "bleed" && contains(area,sheet.trim)) {
        item.trim = {...sheet.trim, x: sheet.trim.x-area.x, y: sheet.trim.y-area.y};
      }
      return [item];
    }
    if ((el("first").checked && index === 0) || (el("last").checked && index === sheets.length-1) ||
        (el("portrait").checked && w <= h)) return [{...part(full), trim: sheet.trim, bleed: sheet.trim ? sheet.bleed : null}];
    const extra = number("overlap");
    if (extra >= w/2) throw failure("Overlap must be smaller than half a page.", "重叠必须小于半页宽度。");
    const left = part({...full,w:w/2+extra}, tr("Left","左"));
    const right = part({...full,x:w/2-extra,w:w/2+extra}, tr("Right","右"));
    left.trim = {...full, w:w/2};
    right.trim = {...left.trim,x:extra};
    return el("order").value === "rtl" ? [right,left] : [left,right];
  }

  // Reuse the original streams and shared resources once per source page.
  // Wrap in a clip before applying the page transform so hidden artwork cannot enter new margins.
  async function exportPdf(plans) {
    const output = await PDFDocument.create();
    // Exclude interactive page links before copying. A destination can reference an entire page tree.
    for (const page of source.getPages()) page.node.delete(key("Annots"));
    const copies = await output.copyPages(source, source.getPageIndices());
    const context = output.context;
    const stream = code => context.register(context.stream(code + "\n"));
    const num = v => Number(v).toFixed(8);
    const end = stream("\nQ");
    for (const [i, original] of copies.entries()) {
      const contents = original.node.Contents();
      const operators = contents instanceof PDFArray ? contents.asArray() :
        contents ? [original.node.get(key("Contents"))] : [];
      for (const {w,h,scale,area,trim,bleed} of plans[i]) {
        const page = output.addPage([w,h]);
        const dx = (w-area.w*scale)/2, dy = (h-area.h*scale)/2;
        const matrix = sheets[i].matrix.map(v => v*scale);
        matrix[4] += dx-area.x*scale;
        matrix[5] += dy-area.y*scale;
        const clip = [dx,dy,area.w*scale,area.h*scale].map(num).join(" ");
        const start = stream("q " + clip + " re W n " + matrix.map(num).join(" ") + " cm");
        page.node.set(key("Contents"), context.obj([start, ...operators, end]));
        for (const name of ["Resources","Group"]) {
          const ref = original.node.get(key(name));
          if (ref) page.node.set(key(name),ref);
        }
        page.setCropBox(0,0,w,h);
        page.setBleedBox(...(bleed && (!trim || contains(bleed,trim)) ?
          [bleed.x,bleed.y,bleed.w,bleed.h] : [0,0,w,h]));
        page.setTrimBox(...(trim ? [trim.x,trim.y,trim.w,trim.h] : [0,0,w,h]));
      }
    }
    return output.save();
  }

  async function sample(a3) {
    const doc = await PDFDocument.create();
    const sizes = a3 ? [[420*mm,297*mm]] : tool === "resize" ? [[432,648],[612,792],[432,648]] :
      tool === "split" ? [[360,504],[720,504],[360,504]] : [[504,720]];
    for (const [i,[w,h]] of sizes.entries()) {
      const page = doc.addPage([w,h]);
      const margin = tool === "crop" ? 27 : 0;
      const rect = (x,y,width,height,color) => page.drawRectangle({x,y,width,height,color});
      const green = rgb(.07,.29,.23), cream = rgb(.99,.92,.77);
      rect(margin,margin,w-margin*2,h-margin*2,cream);
      page.drawCircle({x:w*.68,y:h*.6,size:w*.14,color:rgb(.85,.39,.21)});
      rect(margin,margin,w-margin*2,h*.44-margin,green);
      for (let j=0;j<9;j++) {
        rect(margin,h*(.18+j*.023),w-2*margin,1,rgb(.61,.78,.68));
      }
      page.drawText("TIDELINES",{x:margin+24,y:h-margin-78,size:Math.min(w*.092,46),color:green});
      page.drawText("COASTAL STUDIES     /     0"+(i+1),{x:margin+26,y:h-margin-101,size:12,color:green});
      if (w>h) page.drawText("02     /     EAST",{x:w/2+32,y:48,size:18,color:cream});
      page.drawText(w>h ? "01     /     WEST" : "ISSUE   04",{x:margin+28,y:margin+48,size:18,color:cream});
      if (margin) {
        page.setTrimBox(36,36,w-72,h-72);
        page.setBleedBox(27,27,w-54,h-54);
        for (const x of [36,w-36]) for (const y of [36,h-36]) {
          rect(x, y===36 ? 3 : h-23, 1.8, 20, green);
          rect(x===36 ? 3 : w-23,y,20,1.8,green);
        }
      }
    }
    return doc.save();
  }
  function configure() {
    const groups = new Map();
    for (const s of sheets) {
      const id = sizeKey(s);
      if (!groups.has(id)) groups.set(id,{sheet:s,count:0});
      groups.get(id).count++;
    }
    const top = [...groups.values()].sort((a,b) => b.count-a.count)[0];
    common = top.sheet;
    if (tool === "resize") {
      el("size").options[0].textContent = tr("Most common · ","最常见 · ") + dims(common) +
        " (" + top.count + "/" + sheets.length + ")";
    }
    if (tool === "crop") {
      for (const option of el("box").options) {
        const type = option.value;
        option.disabled = type !== "manual" && (!sheets.every(s => s[type]) ||
          !sheets.some(s => s.w-s[type].w > .01 || s.h-s[type].h > .01));
      }
      el("box").value = [...el("box").options].find(o => !o.disabled).value;
    }
    el("page").replaceChildren(...sheets.map((s,i) => new Option((i+1) + " / " + sheets.length, i)));
    const first = sheets.findIndex(s => tool === "resize" ? sizeKey(s)!==sizeKey(common) :
      tool === "split" && s.w>s.h);
    el("page").value = String(Math.max(first,0));
  }

  function summarize(plans, i) {
    const count = plans.reduce((n,row) => n+row.length,0);
    const item = plans[i][0], sheet = sheets[i];
    const summary = el("summary"), detail = el("detail");
    let warning = "";
    if (tool === "resize") {
      const odd = sheets.filter(s => sizeKey(s) !== sizeKey(common)).map(s => s.index+1);
      summary.textContent = tr("Different from most common","与最常见尺寸不同的页码") + " · " +
        (odd.length ? odd.slice(0,18).join(", ") + (odd.length>18 ? " … (" + odd.length + ")" : "") : tr("None","无")) +
        " → " + sheets.length + tr(" pages at "," 页统一为 ") + dims(item);
      detail.textContent = tr("Scale ","缩放 ") + fmt(item.scale*100) + "% · " +
        tr("Example","示例") + " 300 → " + fmt(300/item.scale) + " ppi · " +
        tr("Centered with margins as needed. Recheck bleed.","等比居中，比例不同时留白。请复核出血。");
    } else if (tool === "crop") {
      const changed = plans.filter(([p],j) => sheets[j].w-p.w > .01 || sheets[j].h-p.h > .01).length;
      summary.textContent = ["trim","bleed"].map(id => (id==="trim"?"TrimBox":"BleedBox") +
        " " + (sheet[id] ? dims(sheet[id]) : tr("unavailable","不可用"))).join(" · ");
      detail.textContent = changed + " / " + sheets.length + tr(sheets.length === 1 ? " page cropped. Inspect all corners at full size." :
        " pages cropped. Inspect all corners at full size.",
        " 页已设置裁切。请放大核对四角，保留区内的标记仍会显示。");
      if (!changed) warning = tr("No smaller area selected. Enter the margins to remove in mm.",
        "尚未选定更小的范围，请填写需要裁掉的边距（毫米）。");
    } else {
      summary.textContent = sheets.length + " → " + count + tr(" pages · "," 页 · ") +
        (count-sheets.length) + tr(count-sheets.length === 1 ? " spread split" : " spreads split"," 个跨页拆分");
      detail.textContent = (item.side ? tr("Each page ","每页 ") + fmt(item.w/mm) + " × " + fmt(item.h/mm) +
        " mm · " : tr("Kept single · ","本页保留 · ")) +
        tr("No new outer bleed. Check the fold.","外侧不会新增出血，请检查中缝。");
      if (count === sheets.length) warning = tr("All pages are kept. Uncheck a keep option to split.",
        "所有页面均保留了，请取消相应保留选项后再拆页。");
    }
    return warning;
  }

  async function raster(index, rev) {
    if (cached?.index === index) return cached.canvas;
    const page = await viewer.getPage(index+1);
    if (revision !== rev) return;
    const sheet = sheets[index];
    const view = page.getViewport({scale:1});
    if (Math.abs(sheet.w-view.width) > .1 || Math.abs(sheet.h-view.height) > .1) {
      throw failure("Page size could not be verified.","无法核实页面尺寸。");
    }
    const viewport = page.getViewport({scale: 1200 / Math.max(view.width,view.height)});
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1,Math.round(viewport.width));
    canvas.height = Math.max(1,Math.round(viewport.height));
    render = page.render({canvasContext: canvas.getContext("2d"), viewport, annotationMode:0});
    try {
      await render.promise;
      if (rev === revision) cached = {index,canvas};
      return canvas;
    } finally {
      page.cleanup();
      if (rev === revision) render = null;
    }
  }

  function figure(canvas, title, size) {
    const fig = document.createElement("figure"), head = document.createElement("strong");
    head.textContent = title;
    fig.append(head,canvas,document.createTextNode(dims(size)));
    return fig;
  }

  function preview(input, sheet, parts, start) {
    const figures = [figure(input,tr("Before","原页") + " · " + (sheet.index+1),sheet)];
    for (const [n,item] of parts.entries()) {
      const {w,h,area,scale,side} = item;
      const canvas = document.createElement("canvas");
      const ratio = 1200/Math.max(w,h);
      canvas.width = Math.max(1,Math.round(w*ratio));
      canvas.height = Math.max(1,Math.round(h*ratio));
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "white";
      ctx.fillRect(0,0,canvas.width,canvas.height);
      const sx = input.width/sheet.w, sy = input.height/sheet.h;
      const dw = area.w*scale*ratio, dh = area.h*scale*ratio;
      ctx.drawImage(input,area.x*sx,(sheet.h-area.y-area.h)*sy,area.w*sx,area.h*sy,
        (canvas.width-dw)/2,(canvas.height-dh)/2,dw,dh);
      figures.push(figure(canvas,(side || tr("After","输出")) + " · " + (start+n),item));
    }
    el("preview").replaceChildren(...figures);
  }

  async function update() {
    if (!source || busy) return;
    const rev = ++revision;
    render?.cancel();
    el("save").disabled = true;
    el("next").hidden = true;
    el("output").textContent = "";
    el("summary").textContent = el("detail").textContent = "";
    el("preview").replaceChildren();
    if (el("custom")) el("custom").hidden = tool === "crop" ?
      el("box").value !== "manual" : el("size").value !== "custom";
    try {
      const i = Number(el("page").value);
      const plans = sheets.map(plan);
      const warning = summarize(plans,i);
      status(tr("Rendering preview…","正在预览…"));
      const input = await raster(i,rev);
      if (revision !== rev) return;
      preview(input,sheets[i],plans[i],1+plans.slice(0,i).reduce((n,row) => n+row.length,0));
      el("save").disabled = Boolean(warning);
      if (tool === "split" && isSample) {
        el("next").hidden = el("own").hidden = false;
        el("check").hidden = true;
      }
      if (!warning) {
        const count = plans.reduce((n, row) => n + row.length, 0);
        el("output").textContent = (isSample ? tr("Sample · ","样稿 · ") : "") +
          count + tr(count === 1 ? " page" : " pages"," 页") + tr(" · On this device"," · 本机生成");
      }
      status(warning, Boolean(warning));
    } catch (error) {
      if (revision === rev) status(error instanceof RangeError ? error.message :
        tr("Could not preview this page. Check your PDF.","无法预览此页，请检查原稿。"),true);
    }
  }

  function lock(value) {
    busy = value;
    if (tool === "split") el("a3").disabled = value;
    for (const id of ["options","reset","choose","demo","page","save"]) el(id).disabled = value;
  }
  function reset() {
    revision++;
    render?.cancel();
    if (viewer) viewer.destroy().catch(() => {});
    render = viewer = source = cached = sheets = common = null;
    el("preview").replaceChildren();
    el("preview").classList.remove("large");
    el("zoom").setAttribute("aria-pressed","false");
    el("zoom").textContent = tr("Enlarge preview","放大预览");
    el("name").textContent = el("file").value = "";
    el("work").hidden = true;
    el("start").hidden = false;
    for (const input of el("options").querySelectorAll("input,select")) {
      if (input.tagName === "SELECT") input.selectedIndex = 0;
      else if (input.type === "checkbox") input.checked = input.defaultChecked;
      else input.value = input.defaultValue;
    }
    status("");
  }

  async function open(file, a3 = false) {
    if (busy || source) return;
    lock(true);
    status(tr("Reading on this device…","正在本机读取…"));
    try {
      if (file && file.size > 40*1024*1024) throw failure("Select a PDF up to 40 MB.","请选择 40 MB 以内的 PDF。");
      const bytes = file ? new Uint8Array(await file.arrayBuffer()) : await sample(a3);
      source = await PDFDocument.load(bytes,{updateMetadata:false});
      if (!source.getPageCount() || source.getPageCount() > 300) {
        throw failure("Choose a PDF with 1–300 pages.","请选择 1 至 300 页的 PDF。");
      }
      const forms = source.catalog.lookup(key("AcroForm"));
      if (forms?.lookup(key("Fields"))?.size() || forms?.has(key("XFA"))) {
        throw failure("Flatten forms or signatures in a print copy first.","请先导出已拼合表单或签名的印刷副本。");
      }
      sheets = source.getPages().map(describe);
      const pdf = await import("/static/pdfjs-5.4.624/pdf.min.mjs");
      pdf.GlobalWorkerOptions.workerSrc = "/static/pdfjs-5.4.624/pdf.worker.min.mjs";
      const job = pdf.getDocument({data:bytes.slice(),isEvalSupported:false,useWasm:false,enableXfa:false});
      try {
        viewer = await job.promise;
      } catch (error) {
        await job.destroy();
        throw error;
      }
      if (viewer.numPages !== sheets.length) throw failure("Page count mismatch.","文件页数无法核对。");
      configure();
      isSample = !file;
      if (tool === "split") {
        el("save").textContent = isSample ? tr("Download sample PDF","下载拆分样稿") : tr("Download split PDF","下载拆分后的 PDF");
      }
      el("name").textContent = file ? file.name : a3 ? "TIDELINES-A3.pdf" : "TIDELINES.pdf";
      el("start").hidden = true;
      el("work").hidden = false;
    } catch (error) {
      reset();
      status(error instanceof RangeError ? error.message :
        tr("Could not open this PDF. Use an unlocked file and a current browser.","打开失败，请使用未加密的 PDF 和新版浏览器。"),true);
    } finally {
      lock(false);
    }
    await update();
  }

  el("save").onclick = async () => {
    if (!source || busy || el("save").disabled) return;
    lock(true);
    status(tr("Preparing print copy…","正在生成印刷副本…"));
    try {
      const bytes = await exportPdf(sheets.map(plan));
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));
      a.download = el("name").textContent.replace(/\.pdf$/i,"") + "-" + tool + ".pdf";
      try { a.click(); } finally { setTimeout(() => URL.revokeObjectURL(a.href),10000); }
      status(tr("Download started. Check your copy before printing.","已发起下载。印刷前请核对新文件。"));
      el("own").hidden = !isSample;
      el("check").hidden = isSample;
      el("next").hidden = false;
      el("next").scrollIntoView({block:"nearest"});
    } catch {
      status(tr("Export failed. Check the source or try a smaller PDF.","导出失败，请检查源文件或尝试较小的 PDF。"),true);
    } finally { lock(false); }
  };
  el("zoom").onclick = () => {
    const large = el("preview").classList.toggle("large");
    el("zoom").setAttribute("aria-pressed", String(large));
    el("zoom").textContent = large ? tr("Compare","并排对比") : tr("Enlarge preview","放大预览");
  };
  el("options").oninput = el("page").onchange = update;
  el("reset").onclick = reset;
  el("another").onclick = () => {
    if (tool === "split" && isSample) {
      el("file").click();
      return;
    }
    reset();
    el("choose").focus();
    el("file").click();
  };
  el("choose").onclick = () => el("file").click();
  el("file").onchange = e => {
    const file = e.target.files[0];
    if (!file || busy) return;
    if (tool === "split" && isSample && source) reset();
    open(file);
  };
  if (tool === "split") el("a3").onclick = () => open(null, true);
  el("demo").onclick = () => open(null);
  el("start").ondragover = e => { e.preventDefault(); el("start").classList.add("over"); };
  el("start").ondragleave = () => el("start").classList.remove("over");
  el("start").ondrop = e => {
    e.preventDefault();
    el("start").classList.remove("over");
    if (e.dataTransfer.files.length === 1) open(e.dataTransfer.files[0]);
    else status(tr("Choose one PDF at a time.","每次请选择一份 PDF。"),true);
  };
})();

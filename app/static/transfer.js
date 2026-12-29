(() => {
  "use strict";
  const cn = document.documentElement.lang.startsWith("zh");
  const t = (en, zh) => cn ? zh : en;
  const el = key => document.getElementById("tr-" + key);
  const limit = Number(document.querySelector("[data-tool=transfer]").dataset.limit);
  const fields = [el("width"), el("height")], target = [NaN, NaN];
  const unit = el("unit"), file = el("file"), report = el("report");
  const scale = () => unit.value === "mm" ? 1 : 25.4;
  const pagesLabel = n => n + t(n === 1 ? " page" : " pages", " 页");
  const show = n => Number((n / scale()).toFixed(scale() === 1 ? 3 : 5));
  const pair = dims => dims.map(show).join(" × ") + " " + unit.value;
  const labels = {
    size: t("Size", "尺寸"), rotated:t("Rotation", "旋转"), cropped:t("Crop", "裁切"),
    font:t("Font", "字体"), icc:"ICC", rgb:"RGB", spot:t("Spot color", "专色"),
    unknown:t("Manual review", "人工复核")
  };
  const notes = {
    size:t("Check export scaling and marks. Re-export from the source at the target size.",
           "检查缩放和打印标记，在源文件按目标尺寸重新导出。"),
    rotated:t("Review page orientation before comparing the artwork.", "请先复核页面方向，再比对图稿。"),
    cropped:t("The visible crop differs from the full sheet. Check hidden edges.", "裁切框与完整页面不同，请检查隐藏的边缘。"),
    font:t("A font resource has no embedded file. Verify usage and embed it in the source export.",
           "发现未带字体文件的资源。确认使用情况并在源文件导出时嵌入。"),
    icc:t("A profile is declared. Check the notice and proof before changing colors.",
          "存在 ICC 声明。先确认通知是否阻止提交，核对样张后再决定是否转换。"),
    rgb:t("RGB resources found. Review photos and the proof for color shifts.", "发现 RGB 资源，请核对图片与样张色差。"),
    spot:t("Review special inks in your source design before converting to process colors.",
           "请先核实源文件中的专色用途，再决定如何转换。"),
    unknown:t("Some resources could not be verified. Inspect the source manually.", "部分资源无法判定，请人工复核源文件。")
  };
  let cover = true, data, worker, timer, example = false;
  function invalidate() {
    report.hidden = true;
    el("error").textContent = "";
    el("rows").replaceChildren();
    el("findings").replaceChildren();
  }
  function stop() {
    if (worker) worker.terminate();
    worker = null;
    clearTimeout(timer);
    el("check").disabled = false;
  }
  function clear(keepFile = false) {
    stop();
    invalidate();
    data = null;
    if (!keepFile) file.value = "";
    example = false;
    fields.forEach(f => f.value = "");
    target.fill(NaN);
    el("status").textContent = "";
    el("detail").open = false;
  }
  function choose(isCover) {
    clear();
    cover = isCover;
    el("cover").setAttribute("aria-pressed", String(cover));
    el("inside").setAttribute("aria-pressed", String(!cover));
    el("mode").textContent = cover ?
      t("One wraparound page with back, spine and front.", "选择封底、书脊、封面合为一页的整封 PDF。") :
      t("Choose individual pages in reading order, including blanks.", "选择按阅读顺序排列的单页内文 PDF，含空白页。");
    el("guide").textContent = cover ?
      t("Use the full document size printed on the new cover template, including its margins.",
        "使用新封面模板标注的完整文档尺寸，包含模板留白。") :
      t("Use the required single-page PDF size for this project, including bleed if applicable.",
        "使用新项目要求的内页单页尺寸，按需计入出血。");
  }
  function error(msg) { el("error").textContent = msg; }
  function read() {
    const pdf = file.files[0];
    if (example) clear(true);
    stop();
    invalidate();
    data = null;
    el("status").textContent = "";
    if (!pdf) return;
    if (pdf.size > limit * 1048576) return error(t("File exceeds ", "文件超过 ") + limit + " MB");
    const errors = {
      locked:t("Unlock this PDF on your device first.", "请先在本机解除 PDF 密码保护。"),
      pages:t("Choose a PDF of up to 2,000 pages.", "请选择不超过 2,000 页的 PDF。"),
      timeout:t("Check timed out. Try a smaller file.", "检查超时，请换用更小的文件。")
    };
    function finish(result) {
      stop();
      el("status").textContent = "";
      if (result.error) return error(errors[result.error] || t("Cannot read this PDF. Check the file or export again.", "无法读取，请核对 PDF 或重新导出。"));
      data = result;
      el("status").textContent = pdf.name + " · " + pagesLabel(result.count) + " · " + pair(result.first.map(n => n * 25.4));
    }
    try {
      const active = worker = new Worker("/static/local-check.js?v=transfer1");
      el("status").textContent = t("Reading locally…", "正在本机读取…");
      el("check").disabled = true;
      active.onmessage = e => { if (worker === active) finish(e.data); };
      active.onerror = () => { if (worker === active) finish({error:"worker"}); };
      timer = setTimeout(() => finish({error:"timeout"}), 20000);
      active.postMessage({file:pdf, rawSheets:true, transfer:true, maxPages:2000});
    } catch { finish({error:"worker"}); }
  }
  function fill() {
    fields.forEach((f,i) => f.value = Number.isFinite(target[i]) ? show(target[i]) : "");
  }
  function demo() {
    clear();
    example = true;
    const paper = cover ? [[12.55,9.25]] : [[6.125,9.25],[12.25,9.25],[6.125,9.25]];
    target[0] = (cover ? 12.61 : 6.125) * 25.4;
    target[1] = 9.25 * 25.4;
    fill();
    data = {count:paper.length, paper, cropped:[], rotated:[], hints:cover ? [["icc"]] : [[],[],["font"]]};
    el("status").textContent = t("Illustrative values only. Use your own template for a real file.", "示例数据仅供演示，实际文件请使用自己的模板。");
    compare();
  }
  function compare() {
    invalidate();
    if (!data) return error(t("Choose a PDF or try the example first.", "请先选择 PDF 或试用示例。"));
    const supplied = fields.some(f => f.value || f.validity.badInput);
    if (supplied && !target.every(n => show(n) > 0 && n <= 10000))
      return error(t("Enter two positive dimensions up to 10,000 mm, or clear both.", "请填写两个正数，单边不超过 10,000 mm，或将两项都留空。"));
    const multi = cover && data.count !== 1;
    const findings = new Map();
    const rows = document.createDocumentFragment();
    const rotations = new Set(data.rotated), crops = new Set(data.cropped);
    for (const [index, sheet] of data.paper.entries()) {
      const num = index + 1;
      const dims = sheet.map(v => v * 25.4), diff = dims.map((n,i) => n - target[i]);
      const issues = [];
      if (supplied && diff.some(n => Math.round(Math.abs(n) * 1e6) > 100000)) issues.push("size");
      if (rotations.has(num)) issues.push("rotated");
      if (crops.has(num)) issues.push("cropped");
      issues.push(...data.hints[index]);
      for (const k of issues) {
        if (!findings.has(k)) findings.set(k, []);
        findings.get(k).push(num);
      }
      const row = document.createElement("tr");
      const delta = supplied ? diff.map(v => (show(v)>0 ? "+" : "") + show(v)).join(" / ") : "—";
      for (const v of [num, dims.map(show).join(" × "), delta, issues.map(k=>labels[k]).join(" · ") || "—"])
        row.insertCell().textContent = v;
      rows.append(row);
    }
    el("rows").append(rows);
    const layout = multi || ["size","rotated","cropped"].some(k => findings.has(k));
    const title = multi ? t("Export the cover as one page", "封面需合成一页") :
      !supplied ? t("Target missing · Size unverified", "未提供目标，尺寸待核对") :
      layout ? t("Review the page layout", "请复核页面设置") :
      t("Page size matches · Review the artwork", "尺寸吻合，仍需复核图稿");
    el("title").textContent = (example ? t("Example · ", "示例 · ") : "") + title;
    const first = data.paper[0].map(v=>v*25.4);
    el("dims").textContent = pagesLabel(data.count) + t(" · Page 1 ", " · 第 1 页 ") + pair(first) +
      (supplied ? t(" · Target ", " · 目标 ") + pair(target) : "");
    el("action").textContent = cover ?
      t("Overlay the new template. Check the spine, barcode and safety guides before submitting.",
        "请叠加新模板核对书脊、条码及安全线，再提交。") :
      t("Check for spreads, then inspect text near the spine and artwork at the trim.",
        "先检查是否误导出跨页，再复核装订边文字与裁切线处的图稿。");
    for (const key of Object.keys(labels)) {
      if (!findings.has(key)) continue;
      const pages = findings.get(key), item = document.createElement("div");
      const label = document.createElement("strong");
      label.textContent = labels[key] + t(" · PDF page ", " · PDF 页码 ") + pages.slice(0,10).join(", ") + (pages.length>10 ? " …" : "");
      item.append(label, notes[key]);
      el("findings").append(item);
    }
    if (!findings.size) el("findings").textContent = t("No additional flags in the resources checked.", "已查资源未见额外提示。");
    el("template").hidden = !cover;
    el("page").hidden = cover;
    const tooLong = data.count > Number(el("report").closest("[data-tool]").dataset.uploadPages);
    el("limit").hidden = !tooLong;
    el("font").hidden = tooLong || !findings.has("font");
    el("icc").hidden = !findings.has("icc");
    el("scan").hidden = tooLong || layout || findings.has("font");
    el("detail").open = data.count <= 5 || layout;
    report.dataset.review = String(layout || !supplied || findings.size > 0);
    report.hidden = false;
    el("title").focus();
  }
  fields.forEach((f,i) => f.oninput = () => {
    target[i] = f.valueAsNumber * scale();
    invalidate();
  });
  unit.onchange = () => {
    fill();
    if (data && !example) el("status").textContent = file.files[0].name + " · " + pagesLabel(data.count);
    if (!report.hidden) compare();
  };
  file.onchange = read;
  el("cover").onclick = () => { if (!cover) choose(true); };
  el("inside").onclick = () => { if (cover) choose(false); };
  el("demo").onclick = demo;
  el("reset").onclick = () => clear();
  el("check").onclick = compare;
  choose(true);
})();

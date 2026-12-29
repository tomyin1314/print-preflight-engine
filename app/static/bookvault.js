(() => {
  "use strict";
  const el = key => document.getElementById("bv-" + key);
  const cn = document.documentElement.lang.startsWith("zh");
  const t = (en, zh) => cn ? zh : en;
  const limit = Number(document.getElementById("preflight-tool").dataset.limit);
  const part = el("part"), unit = el("unit"), fields = [el("w"), el("h")];
  const confirm = el("confirm");
  const mm = () => unit.value === "mm" ? 1 : 25.4;
  const fmt = n => Number((n / mm()).toFixed(mm() === 1 ? 3 : 5));
  const pair = size => size.map(fmt).join(" × ");
  const cover = () => part.value === "cover";
  const jobs = new Map();
  let doc, example;
  const target = [NaN, NaN]; // Millimeters, independent of display rounding.

  function clearReport() {
    el("results").hidden = true;
    el("rows").replaceChildren();
    el("message").textContent = "";
  }
  function cancel(key) {
    jobs.get(key)?.();
    jobs.delete(key);
    el("run").disabled = jobs.size > 0;
  }
  function reset(keepFile) {
    for (const key of ["file","ref"]) {
      cancel(key);
      if (key !== keepFile) el(key).value = "";
    }
    doc = null;
    example = false;
    target.fill(NaN);
    fields.forEach(f => f.value = "");
    confirm.checked = false;
    el("status").textContent = el("ref-status").textContent = "";
    el("controls").hidden = part.value === "other";
    el("info").textContent = part.value === "other"
      ? t("This check only covers paperback interiors and single outside covers. Use your binding-specific template.",
          "这里只支持平装内页与单面整封。请按对应装订模板人工核对。")
      : cover() ? t("Include back, spine and front on one page. Use the complete cover width.",
                    "将封底、书脊和封面排在同一页，填写整封宽度。")
                : t("Use one PDF page per interior page. Include bleed where your template shows it.",
                    "内页使用单页，按模板要求计入出血。");
    clearReport();
  }
  function fill(size) {
    fields.forEach((f,i) => {
      target[i] = size[i];
      f.value = Number.isFinite(size[i]) ? fmt(size[i]) : "";
    });
  }
  function demo(isCover) {
    part.value = isCover ? "cover" : "inside";
    reset();
    const sizes = isCover ? [[305,216]] : [[154,216],[308,216],[154,210],[154,216]];
    fill([isCover ? 308 : 154,216]);
    doc = {paper:sizes.map(s => s.map(n => n / 25.4)), count:sizes.length, rotated:[], cropped:[]};
    confirm.checked = example = true;
    el("status").textContent = t("Sample dimensions only", "示例尺寸，仅供演示");
    compare();
  }
  const errors = {
    locked:t("Unlock the PDF locally first.", "请先在本机解密 PDF。"),
    invalid:t("Choose a valid PDF.", "请选择有效 PDF。"),
    pages:t("Use a one-page template or an export up to 2,000 pages.", "模板限一页，待测文件最多 2,000 页。"),
    timeout:t("Check timed out. Try a smaller file.", "处理超时，请换用较小的文件。"),
    size:t("File limit: ", "文件上限为 ") + limit + " MB",
    unreadable:t("Could not read this PDF. Try exporting again.", "无法读取，请重新导出 PDF。")
  };
  function read(key) {
    const ref = key === "ref", file = el(key).files[0];
    const status = el(ref ? "ref-status" : "status");
    // A real file must never inherit a sample target or a sample result.
    if (example) reset(key);
    cancel(key);
    clearReport();
    if (ref) {
      confirm.checked = false;
      target.fill(NaN);
      fields.forEach(f => f.value = "");
    } else doc = null;
    status.textContent = "";
    if (!file) return;
    if (file.size > limit * 1048576) {
      status.textContent = errors.size;
      return;
    }
    status.textContent = t("Reading locally…", "正在本机读取…");
    let worker, timer;
    function finish(data) {
      cancel(key);
      if (data.error) {
        status.textContent = errors[data.error] || errors.unreadable;
        return;
      }
      if (ref) {
        if (data.rotated.length || data.cropped.length) {
          status.textContent = t("Template rotated or cropped. Enter the printed dimensions manually.",
                                 "模板包含旋转或裁切。请手填标注尺寸。");
          return;
        }
        fill(data.first.map(v => v * 25.4));
        status.textContent = t("This outer box may include marks. Verify the printed width and height.",
                               "读取的是外框，可能包含打印标记，请核对标注宽高。");
      } else {
        doc = data;
        status.textContent = file.name + " · " + data.count + t(" page(s)", " 页");
      }
    }
    try {
      worker = new Worker("/static/local-check.js?v=book1");
      jobs.set(key, () => { worker.terminate(); clearTimeout(timer); });
      el("run").disabled = true;
      timer = setTimeout(() => finish({error:"timeout"}), 20000);
      worker.onerror = () => finish({error:"unreadable"});
      worker.onmessage = e => finish(e.data);
      worker.postMessage({file, rawSheets:true, maxPages:ref ? 1 : 2000});
    } catch {
      finish({error:"unreadable"});
    }
  }

  function compare() {
    clearReport();
    const warn = msg => el("message").textContent = msg;
    if (!target.every(n => fmt(n) > 0 && n <= 10000))
      return warn(t("Enter both template dimensions (up to 10,000 mm).", "请填写模板宽高，单边不超过 10,000 mm。"));
    if (!confirm.checked) return warn(t("Confirm the template dimensions first.", "请先确认模板标注尺寸。"));
    if (!doc) return warn(t("Choose an exported PDF.", "请选择导出的 PDF。"));
    const multi = cover() && doc.count !== 1;
    // Compare in mm after removing sub-micrometre PDF point serialization noise.
    const near = n => Math.round(Math.abs(n) * 1e6) <= 100000;
    let issues = 0, spread = false;
    const mixed = [0,1].some(k => {
      const sizes = doc.paper.map(s => s[k]);
      return !near((Math.max(...sizes) - Math.min(...sizes)) * 25.4);
    });
    const rows = document.createDocumentFragment();
    for (const [i, sheet] of doc.paper.entries()) {
      const dims = sheet.map(n => n * 25.4);
      const diff = dims.map((n,k) => n - target[k]);
      const flags = [];
      if (!diff.every(near)) {
        if (!cover() && Math.abs(dims[0] / target[0] - 2) < 0.05 && near(diff[1])) {
          flags.push(t("Possible spread", "疑似跨页"));
          spread = true;
        } else if (dims.every((n,k) => near(n - target[1-k]))) {
          flags.push(t("Width and height swapped", "宽高疑似颠倒"));
        } else flags.push(t("Size differs", "尺寸不符"));
      }
      if (doc.rotated.includes(i+1)) flags.push(t("Rotation", "旋转"));
      if (doc.cropped.includes(i+1)) flags.push(t("CropBox differs", "裁切框不同"));
      if (flags.length) issues++;
      const row = document.createElement("tr");
      row.dataset.flag = String(Boolean(flags.length));
      const delta = diff.map(n => (fmt(n) > 0 ? "+" : "") + fmt(n)).join(" / ");
      for (const value of [i+1, pair(dims), delta, flags.join(" · ") || t("Size matches", "尺寸吻合")]) {
        row.insertCell().textContent = value;
      }
      rows.append(row);
    }
    const review = Boolean(multi || issues || mixed);
    el("rows").append(rows);
    el("results").dataset.review = String(review);
    el("title").textContent = (example ? t("Example · ", "示例 · ") : "") +
      (multi ? t("Use one full cover page", "整封请使用单页 PDF") :
       review ? t("Review these pages", "请复核页面") : t("Page dimensions match", "页面尺寸吻合"));
    el("summary").textContent = t("Target ", "目标 ") + pair(target) + " " + unit.value +
      (multi ? " · " + doc.count + t(" pages found", " 页") :
       " · " + issues + " / " + doc.count + t(" pages flagged", " 页需复核")) +
      (mixed ? t(" · Mixed page sizes", " · 混合尺寸") : "");
    el("next").textContent = multi ? t("Export the back, spine and front together on one sheet.", "请将封底、书脊和封面合并导出为一张整封。") :
      review ? t("Check page setup, marks and scaling in the source before exporting again.", "请在源文件核对页面设置、标记和缩放后重新导出。") :
      t("Review artwork and bleed against the template next.", "请继续对照模板核对图稿和出血。");
    el("split").hidden = !spread;
    el("font").hidden = review;
    el("results").hidden = false;
    el("title").focus();
  }

  unit.onchange = () => {
    const visible = !el("results").hidden;
    fill(target);
    document.querySelectorAll(".bv-u").forEach(node => node.textContent = unit.value);
    if (visible) compare();
  };
  for (const field of fields) field.oninput = () => {
    target[fields.indexOf(field)] = field.valueAsNumber * mm();
    cancel("ref");
    confirm.checked = false;
    el("ref").value = el("ref-status").textContent = "";
    clearReport();
  };
  for (const key of ["file","ref"]) el(key).onchange = () => read(key);
  part.onchange = () => reset();
  confirm.onchange = clearReport;
  el("demo").onclick = () => demo(false);
  el("cover").onclick = () => demo(true);
  el("clear").onclick = () => reset();
  el("run").onclick = compare;
  reset();
})();

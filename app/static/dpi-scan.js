(() => {
  const root = document.getElementById("dpi-scan");
  const get = id => document.getElementById("ds-" + id);
  const zh = document.documentElement.lang.startsWith("zh");
  const tr = (en, cn) => zh ? cn : en;
  const picker = get("file"), drop = get("drop"), run = get("run"), reset = get("reset");
  const title = get("name").textContent, limit = Number(root.dataset.mb), perPage = 20;
  let file, active, issues = [], offset = 0;
  function message(text, error = false) {
    get("status").classList.toggle("error", error);
    get("status").textContent = text;
  }
  function choose(next) {
    if (active) active.abort();
    active = null;
    file = next;
    issues = [];
    get("results").hidden = true;
    get("rows").replaceChildren();
    picker.value = "";
    get("name").textContent = next ? next.name : title;
    reset.hidden = !next;
    reset.textContent = tr("Clear", "清除");
    run.disabled = !file || !file.size || file.size > limit * 1048576;
    message(next && run.disabled ? tr("Choose a non-empty PDF up to " + limit + " MB.", "请选择非空 PDF，最大 " + limit + " MB。") : "", run.disabled);
  }
  picker.onchange = () => choose(picker.files[0]);
  drop.ondragover = e => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = e => {
    e.preventDefault();
    drop.classList.remove("over");
    choose(e.dataTransfer.files[0]);
  };
  reset.onclick = () => { choose(null); picker.focus(); };
  function render() {
    const rows = get("rows");
    rows.replaceChildren();
    for (const [page, index, w, h, width, height, dpi, x, y] of issues.slice(offset, offset + perPage)) {
      const row = rows.insertRow();
      row.insertCell().textContent = page + " / " + index;
      row.insertCell().textContent = dpi;
      const size = row.insertCell();
      size.textContent = w + " × " + h;
      const inches = document.createElement("small");
      inches.textContent = width + " × " + height + " in";
      size.append(inches);
      row.insertCell().textContent = x + " × " + y;
    }
    get("range").textContent = (offset + 1) + "–" + Math.min(offset + perPage, issues.length) + " / " + issues.length;
    get("prev").disabled = !offset;
    get("next").disabled = offset + perPage >= issues.length;
    get("pages").hidden = issues.length <= perPage;
  }
  function move(step) {
    offset += step;
    render();
    get("heading").focus();
  }
  get("prev").onclick = () => move(-perPage);
  get("next").onclick = () => move(perPage);
  get("csv").onclick = () => {
    const columns = "PDF page,Image on page,Width px,Height px,Width in,Height in,Effective DPI,Width px at 300 DPI,Height px at 300 DPI";
    const csv = [columns, ...issues.map(row => row.join(","))].join("\r\n");
    const link = document.createElement("a");
    link.download = "inkcap-low-dpi.csv";
    link.href = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  };
  get("form").onsubmit = async event => {
    event.preventDefault();
    if (!file || active || run.disabled) return;
    const controller = new AbortController();
    active = controller;
    run.disabled = true;
    reset.textContent = tr("Cancel", "取消");
    message(tr("Uploading and checking image resolution…", "正在上传并检查图片分辨率…"));
    const timer = setTimeout(() => controller.abort(), 120000);
    try {
      const response = await fetch("/api/dpi", {method:"POST", headers:{"Content-Type":"application/pdf"},
        body:file, signal:controller.signal});
      const data = await response.json().catch(() => ({}));
      if (active !== controller) return;
      if (!response.ok || !Array.isArray(data.issues)) {
        let msg = tr("Could not complete the scan. Try a smaller PDF.", "检测未完成，请尝试较小的文件。");
        if (response.status === 429) msg = tr("Hourly scan limit reached. Please try later.", "已达到每小时检测上限，请稍后再试。");
        if (response.status === 400) msg = tr(data.detail || "Check your PDF.", "请检查 PDF 是否加密、损坏或超出尺寸限制。");
        if (/page limit|too many images/i.test(data.detail || "")) msg = tr("Use smaller sections of up to 500 pages. Keep the original image sizes.", "请分成不超过 500 页的较小文件，保留原图尺寸。");
        throw new Error(msg);
      }
      issues = data.issues;
      const result = tr(data.pages+" pages · "+data.checked+" placements checked · "+data.skipped+" skipped. ",
                        data.pages+" 页 · 检查 "+data.checked+" 处图片 · 跳过 "+data.skipped+" 处。");
      message(result + (issues.length ? "" : !data.checked ?
        tr("No eligible raster images found.", "没有符合检测范围的位图。") :
        tr("No checked images below 285 DPI.", "已检查的图片中没有低于 285 DPI 的图片。")));
      if (issues.length) {
        get("heading").textContent = tr("Below 285 DPI · "+issues.length, "低于 285 DPI · "+issues.length+" 处");
        get("results").hidden = false;
        offset = 0;
        render();
      }
    } catch (err) {
      if (active !== controller) return;
      message(err.name === "Error" ? err.message : tr("Check interrupted. Please try again.", "检测中断，请重试。"), true);
      run.disabled = false;
    } finally {
      clearTimeout(timer);
      if (active === controller) {
        active = null;
        reset.textContent = tr("Clear", "清除");
      }
    }
  };
})();

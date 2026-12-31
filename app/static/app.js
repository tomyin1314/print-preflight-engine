function inkcapDpiTable(prefix, issues) {
  const get = id => document.getElementById(prefix + "-" + id);
  const perPage = 20;
  let offset = 0;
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
  render();
}

(function () {
  const cfg = window.INKCAP_CONFIG || {};
  const t = cfg.i18n || {};
  const isZh = (cfg.lang || t.lang) === "zh";

  const uploadPanel = document.getElementById("upload-panel");
  const recoveryArea = document.getElementById("recovery-area");
  const recentJobsBar = document.getElementById("recent-jobs-bar");
  const recentJobsList = document.getElementById("recent-jobs-list");
  const recoverForm = document.getElementById("recover-form");
  const recoverInput = document.getElementById("recover-input");
  const recoverBtn = document.getElementById("recover-btn");
  const recoverMsg = document.getElementById("recover-msg");
  const fileInput = document.getElementById("pdf-input");
  const loadingPanel = document.getElementById("loading-panel");
  const loadingTitle = document.getElementById("loading-title");
  const loadingSub = document.getElementById("loading-sub");
  const errorPanel = document.getElementById("error-panel");
  const errorText = document.getElementById("error-text");
  const reportPanel = document.getElementById("report-panel");
  const verdictBadge = document.getElementById("verdict-badge");
  const reportFilename = document.getElementById("report-filename");
  const reportMeta = document.getElementById("report-meta");
  const metricsGrid = document.getElementById("metrics-grid");
  const defectsBlock = document.getElementById("defects-block");
  const defectsList = document.getElementById("defects-list");
  const warningsBlock = document.getElementById("warnings-block");
  const warningsList = document.getElementById("warnings-list");
  const checkoutPanel = document.getElementById("checkout-panel");
  const unfixablePanel = document.getElementById("unfixable-panel");
  const unfixableFonts = document.getElementById("unfixable-fonts");
  const existingOrder = document.getElementById("existing-order");
  const btnCheckout = document.getElementById("btn-checkout");
  const originalCheckoutText = btnCheckout?.textContent.trim();
  const readyPanel = document.getElementById("ready-panel");
  const compareGrid = document.getElementById("compare-grid");
  const readyLowDpiNote = document.getElementById("ready-low-dpi-note");
  const readyLowDpiList = document.getElementById("ready-low-dpi-list");
  const paidFailedPanel = document.getElementById("paid-failed-panel");
  const paidFailedReason = document.getElementById("paid-failed-reason");
  const paidFailedRefs = document.getElementById("paid-failed-refs");
  const btnDownload = document.getElementById("btn-download");
  const btnNewFile = document.getElementById("btn-new-file");
  const btnRetryUpload = document.getElementById("btn-retry-upload");

  // Keep internal test navigation labelled without changing ordinary visitors' links.
  if (new URLSearchParams(location.search).get("utm_campaign")?.toLowerCase() === "qa") {
    for (const a of document.querySelectorAll('a[href^="/"]')) {
      const target = new URL(a.href);
      if (target.origin !== location.origin || target.pathname.startsWith("/api/")) continue;
      target.searchParams.set("utm_campaign","qa");
      a.href = target.href;
    }
  }

  if (!uploadPanel || !fileInput) return;
  if (typeof InkCapNotice === "undefined" || !window.inkCapLayout) return;

  // Link activity to this render only. Keep the original campaign separate.
  const {view, ...arrival} = cfg.touch || {};
  function firstTouch() {
    const now = Date.now();
    let labels = arrival;
    try {
      const key = "inkcap_touch";
      const saved = JSON.parse(sessionStorage.getItem(key) || "null");
      if (saved?.until > now && (saved.touch?.campaign === "qa") === (arrival.campaign === "qa")) {
        labels = saved.touch;
      } else {
        sessionStorage.setItem(key, JSON.stringify({touch:arrival, until:now + 86400000}));
      }
    } catch { /* Use the current page when storage is unavailable. */ }
    return {...labels, view};
  }
  firstTouch();

  function record(event, job, token, reason) {
    const headers = {"Content-Type":"application/json"};
    if (token) headers["X-Job-Token"] = token;
    const payload = job ? {event, job_id:job.job_id} : {event, touch:JSON.stringify(firstTouch())};
    if (job && platform.value) payload.platform = platform.value;
    if (event === "local_failed" && reason) payload.reason = reason;
    fetch("/api/events", {method:"POST", headers, keepalive:true, body:JSON.stringify(payload)}).catch(()=>{});
  }

  if (view) {
    let sent = false, timer;
    function engaged(event) {
      if (sent || document.visibilityState !== "visible" || (event && !event.isTrusted)) return;
      sent = true;
      clearTimeout(timer);
      record("view_engaged");
      record(event ? "engaged_input" : "engaged_timer");
      document.removeEventListener("visibilitychange", watch);
      for (const type of ["pointerdown","keydown"]) document.removeEventListener(type, engaged);
    }
    function watch() {
      clearTimeout(timer);
      if (document.visibilityState === "visible") timer = setTimeout(engaged, 10000);
    }
    document.addEventListener("visibilitychange", watch);
    for (const type of ["pointerdown","keydown"]) document.addEventListener(type, engaged);
    watch();
  }

  const noticePanel = document.getElementById("notice-panel");
  const ingramGuide = noticePanel.hasAttribute("data-ingram");
  // Passive visibility and picker intent are separate from the existing engagement metric.
  if (view) {
    for (const input of [fileInput, document.getElementById("layout-file")].filter(Boolean)) {
      input.addEventListener("click", () => {
        input.value = ""; // A repeat selection is a selection, not a cancel.
        record("picker_opened");
      });
      input.addEventListener("cancel", () => record("picker_cancelled"));
      input.addEventListener("change", () => {
        if (input.files.length) record("picker_selected");
      });
    }
    noticePanel.addEventListener("toggle", () => {
      if (noticePanel.open && !ingramGuide) record("notice_opened");
    });
    for (const link of document.querySelectorAll("a[href]")) {
      if (link.origin !== location.origin || link.pathname !== "/privacy") continue;
      link.addEventListener("click", () => record("privacy_clicked"));
    }
    if ("IntersectionObserver" in window) {
      let inView = false;
      const reportVisibility = () => {
        if (!inView || document.visibilityState !== "visible") return;
        observer.disconnect();
        document.removeEventListener("visibilitychange", reportVisibility);
        record("upload_visible");
      };
      const observer = new IntersectionObserver(([entry]) => {
        inView = entry.intersectionRatio >= 0.5;
        reportVisibility();
      }, {threshold: 0.5});
      document.addEventListener("visibilitychange", reportVisibility);
      observer.observe(uploadPanel);
    }
  }

  let currentJob = null;
  let currentToken = null;
  let pollTimer = null;
  let awaitingPaymentConfirm = false;

  function show(el) { if (el) el.classList.remove("hidden"); }
  function hide(el) { if (el) el.classList.add("hidden"); }
  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function fmt(tpl, vars) {
    return String(tpl || "").replace(/\{(\w+)\}/g, (_, k) => (vars[k] != null ? String(vars[k]) : ""));
  }

  function translateIssue(msg) {
    if (!isZh || !msg) return msg;
    const s = String(msg);
    let m;
    if ((m = s.match(/^Found (\d+) object-level \/ICCBased color space\(s\)/))) {
      return `检测到 ${m[1]} 处对象级 /ICCBased 色彩配置文件（不符合 InkCap 的 CMYK 输出目标）。`;
    }
    if ((m = s.match(/^Found (\d+) RGB\/CalRGB\/Lab color usage\(s\)/))) {
      return `检测到 ${m[1]} 处 RGB / CalRGB / Lab 色彩对象（InkCap 输出目标为 DeviceCMYK 或 DeviceGray）。`;
    }
    if ((m = s.match(/^Found (\d+) live transparency construct\(s\)/))) {
      return `检测到 ${m[1]} 处未拼合的活透明层（PDF/X-1a:2001 严禁活透明层）。`;
    }
    if ((m = s.match(/^Unembedded custom font\(s\) missing font data \(cannot auto-embed without font substitution\): (.+)\. Re-export/))) {
      return `存在未嵌入的外部自定义字体（PDF 内缺少字形数据，无法自动嵌入且会被替换成其他字体）：${m[1]}。请回 Canva/Word 重新导出并勾选“嵌入字体”。`;
    }
    if ((m = s.match(/^Unembedded font\(s\): (.+)\.$/))) {
      return `存在未嵌入字体：${m[1]}。`;
    }
    if ((m = s.match(/^Existing ([\d.]+)" bleed detected \(TrimBox ([\d.]+)"×([\d.]+)" inside ([\d.]+)"×([\d.]+)"\)/))) {
      return `检测到文件已自带 ${m[1]} 英寸出血（裁切框 ${m[2]}"×${m[3]}"，整页 ${m[4]}"×${m[5]}"）——InkCap 会自动保留原裁切框，绝不重复加出血。`;
    }
    if (s.startsWith("No bleed margin detected")) {
      return "检测到当前文件无出血边（0.00\" 出血，裁切框与整页同尺寸）——如果画面顶到页面边缘，请选择带出血的封面或内页预设。";
    }
    if (s.includes("already been paid")) {
      return "该任务已完成付款，请勿重复付费。请刷新状态或凭任务编号 / Creem 订单号联系客服协助或全额退款。";
    }
    if ((m = s.match(/^Max Total Ink Coverage ([\d.]+)% exceeds ([\d.]+)% limit \(([\d.]+)% pixels over\)\.$/))) {
      return `最大总墨量（TAC）达 ${m[1]}%，超过 ${m[2]}% 印刷上限（全页 ${m[3]}% 的像素超标）。`;
    }
    if (s.startsWith("Missing PDF/X /OutputIntents")) {
      return "缺少 PDF/X 输出意图（/OutputIntents / /GTS_PDFX）声明。";
    }
    if ((m = s.match(/^(\d+) page\(s\) missing \/TrimBox\.$/))) {
      return `有 ${m[1]} 页缺少裁切框（/TrimBox）。`;
    }
    if ((m = s.match(/^(\d+) page\(s\) missing \/BleedBox\.$/))) {
      return `有 ${m[1]} 页缺少出血框（/BleedBox）。`;
    }
    if ((m = s.match(/^Metadata reveals Canva \(Creator='(.*)'\)\.$/))) {
      return `文件元数据暴露了 Canva 导出标记（Creator='${m[1]}'）。`;
    }
    if ((m = s.match(/^(\d+) placed image\(s\) below 300 DPI \(lowest: ([\d.]+) DPI on page (\d+)\)\.$/))) {
      return `有 ${m[1]} 张图片有效分辨率低于 300 DPI（最低为第 ${m[3]} 页的 ${m[2]} DPI）。`;
    }
    if (s.includes("Creem payment is not configured")) {
      return "当前为本地测试模式，尚未配置 Creem 支付密钥（CREEM_API_KEY / CREEM_PRODUCT_ID）。如需测试付费后的真实修复与下载界面，请触发本地模拟 Webhook。";
    }
    if (s.includes("not a valid PDF")) {
      return "上传的文件不是有效的 PDF 文件（文件头校验未通过）。";
    }
    if (s.includes("encrypted") || s.includes("password")) {
      return "不支持加密或带密码保护的 PDF，请先解除密码后再上传。";
    }
    if (s.includes("Could not open PDF file")) {
      return "无法打开该 PDF 文件（文件可能已损坏或格式不受支持）。";
    }
    if (s.includes("Strict PDF/X-1a quality gate blocked delivery")) {
      return `质检熔断：自动转换后严格复检仍有未通过项，为避免交付不合格文件已拦截发货。原详情：${s}`;
    }
    if ((m = s.match(/exceeds the (\d+) MB upload limit/))) {
      return `文件体积超过 ${m[1]} MB 上传上限。`;
    }
    if ((m = s.match(/Rate limit exceeded \(max (\d+)/))) {
      return `请求过于频繁（每小时最多检测 ${m[1]} 次），请稍后再试。`;
    }
    return s;
  }

  const byId = id => document.getElementById(id);
  const platform = byId("platform"), part = byId("print-part"), edge = byId("edge");
  const colour = byId("colour"), consent = byId("confirm-output"), optional = byId("opt-conversion");
  const dpiConsent = byId("confirm-dpi");
  const draftFields = [platform, part, colour, edge];
  const output = byId("output-options");
  const coverCheck = window.inkCapCover;
  const coverNext = byId("cover-next"), coverNextCopy = byId("cover-next-copy");
  const coverUpload = byId("cover-upload"), coverClear = byId("cover-clear");
  let pendingCoverFile = null;

  function kdpOfferCopy(state, inline = false) {
    if (state === "match") {
      return zh(
        "Dimensions match. Next, check for hidden KDP rejection triggers — low-DPI photos (<285 DPI), unembedded fonts, live transparency and ink coverage — free before uploading to KDP. Files are deleted within 24 hours.",
        "尺寸已匹配。下一步可免费检查 KDP 隐形退稿项——低清图片（<285 DPI）、未嵌入字体、透明层与总墨量——再上传 KDP。文件 24 小时内自动删除。"
      );
    }
    if (state === "mismatch") {
      return zh(
        "You’ll need to resize the canvas in your design file — run a free check now so you also catch low-DPI photos (<285 DPI), unembedded fonts or live transparency before re-exporting. Files are deleted within 24 hours.",
        "需要回源文件调整画布尺寸；现在顺手免费深检一次，就能同时查出低清图片（<285 DPI）、未嵌入字体或透明层问题，一次改到位避免二次返工。文件 24 小时内自动删除。"
      );
    }
    if (state === "no_target") {
      return inline
        ? zh(
            "Enter your page count or KDP target size above to compare dimensions, or upload this PDF now for a free KDP check (low-DPI images, fonts, transparency and ink). Deleted within 24 hours.",
            "在上方填写内页总页数或 KDP 目标尺寸即可自动比对；也可以直接一键上传这份 PDF，免费检查 KDP 图片清晰度、字体嵌入、透明层与总墨量（24 小时内删除）。"
          )
        : zh(
            "Close to enter your page count above — your PDF stays ready below without picking it again — or upload now for a free KDP check (fonts, image DPI, transparency and ink). Deleted within 24 hours.",
            "可先关闭弹窗在上方填写页数（所选 PDF 会暂留在下方，无需重选），或现在直接上传，免费检查 KDP 字体嵌入、图片清晰度、透明层与墨量（24 小时内删除）。"
          );
    }
    if (state === "multipage") {
      return zh(
        "KDP requires a single-page wraparound cover. If this PDF is your interior manuscript or multi-page draft, you can still upload it for a free KDP preflight report. Files are deleted within 24 hours.",
        "KDP 封面需导出为单页整封。如果这是你的内文或草稿 PDF，依然可以直接上传免费体检（图片清晰度、字体、透明层与出血）。文件 24 小时内自动删除。"
      );
    }
    return zh(
      "Catch hidden KDP rejection triggers before uploading to Amazon: run a free report for low-resolution images (<285 DPI), unembedded fonts, live transparency and ink coverage. Files are deleted within 24 hours.",
      "避免被 KDP 二次退稿：上传这份 PDF，免费检查低清图片（<285 DPI）、未嵌入字体、透明层与总墨量。上传后 24 小时内自动删除。"
    );
  }

  function clearPendingCover() {
    pendingCoverFile = null;
    if (coverNext) coverNext.hidden = true;
    if (coverNextCopy) coverNextCopy.textContent = "";
  }

  function syncCoverNext() {
    if (!coverNext || !coverNextCopy || !coverCheck) return;
    if (!pendingCoverFile) {
      coverNext.hidden = true;
      return;
    }
    coverNextCopy.textContent = kdpOfferCopy(coverCheck.state?.() || "empty", true);
    coverNext.hidden = false;
  }

  coverCheck?.onUpdate?.(() => syncCoverNext());
  coverClear?.addEventListener("click", () => {
    clearPendingCover();
    coverCheck?.();
  });
  coverUpload?.addEventListener("click", () => {
    if (!pendingCoverFile) return;
    const fileToUpload = pendingCoverFile;
    clearPendingCover();
    record("upload_confirmed");
    record("cover_inline_upload");
    if (currentJob?.status === "demo") resetToUpload();
    uploadFile(fileToUpload, null);
  });
  window.addEventListener("pagehide", clearPendingCover);
  const pagePlatform = coverCheck || byId("interior-bleed") || cfg.defaultPreset?.startsWith("kdp_") ? "kdp" :
    (location.pathname.startsWith("/fix-ingramspark-") || byId("cb-template") || noticePanel.hasAttribute("data-resolution") ? "ingram" : "other");
  let previewFailed = false;
  let verifiedProof = null;
  function selectedPreset() {
    if (currentJob?.status !== "inspected") return currentJob?.preset || cfg.defaultPreset;
    if (edge.value === "keep") return "no_bleed_" + colour.value;
    if (part.value === "cover") return "ingramspark_cover";
    return colour.value === "gray" ? "kdp_bw_interior" : "kdp_color_interior";
  }

  function showError(msg) {
    hide(loadingPanel);
    errorText.textContent = translateIssue(msg);
    show(errorPanel);
    try {
      errorPanel.scrollIntoView({ behavior: "smooth", block: "center" });
    } catch (_) {}
  }

  const waitBack = document.getElementById("wait-back");
  waitBack.addEventListener("click", resetToUpload);
  const RECENT_KEY = "inkcap_recent_jobs";
  function loadRecentJobs() {
    try {
      const raw = localStorage.getItem(RECENT_KEY);
      const list = JSON.parse(raw || "[]");
      const cutoff = Date.now() - 24 * 60 * 60 * 1000;
      return Array.isArray(list) ? list.filter((x) => x && x.jobId && x.token && (x.ts || 0) >= cutoff) : [];
    } catch (_) {
      return [];
    }
  }
  function saveRecentJob(jobId, token, filename, draft) {
    try {
      const jobs = loadRecentJobs();
      const old = jobs.find(x => x.jobId === jobId && x.token === token);
      const list = jobs.filter(x => x.jobId !== jobId);
      list.unshift({ jobId, token, confirming: awaitingPaymentConfirm, filename: filename || old?.filename || "manuscript.pdf",
        ts: old?.ts || Date.now(), draft: draft ?? old?.draft });
      localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, 3)));
      renderRecentJobs();
    } catch (_) {}
  }
  function renderRecentJobs() {
    if (!recentJobsBar || !recentJobsList) return;
    const list = loadRecentJobs();
    if (!list.length) {
      hide(recentJobsBar);
      return;
    }
    recentJobsList.innerHTML = list.map((item) => `
      <button type="button" class="recent-chip" data-job="${esc(item.jobId)}" data-token="${esc(item.token)}" title="${esc(item.filename)}">${esc(item.filename)}</button>
    `).join("");
    show(recentJobsBar);
  }

  const demoButton = document.getElementById("try-sample");
  const previewButton = document.getElementById("preview-button");
  const comparison = document.getElementById("comparison");
  const previewStatus = document.getElementById("preview-status");
  const pageList = document.getElementById("page-guide");
  const zh = (en, cn) => isZh ? cn : en;
  // Values stay in the current tab. Convert the physical size when units change.
  const dpiCalc = byId("dpi-calc");
  const targetPixels = inches => Math.ceil(inches * 300 - 1e-8);
  if (dpiCalc) {
    const unit = byId("dpi-unit");
    let scale = Number(unit.value);
    const sides = ["dpi-w", "dpi-h"].map(byId);
    const pixels = ["dpi-x", "dpi-y"].map(byId);
    const result = byId("dpi-result"), note = byId("dpi-note"), target = byId("dpi-target");
    function calculateDpi() {
      const next = Number(unit.value);
      if (scale !== next) {
        for (const field of sides) {
          if (field.value)
            field.value = String(Number((field.valueAsNumber / scale * next).toFixed(10)));
        }
        scale = next;
      }
      result.textContent = "—";
      target.textContent = "";
      if (!sides.every(field => field.validity.valid && field.valueAsNumber > 0)) {
        note.textContent = zh("Enter both print dimensions between 0.001 and 10,000.", "印刷宽高均需在 0.001 至 10000 之间。");
        return;
      }
      const [w, h] = sides.map(field => field.valueAsNumber / scale);
      target.textContent = zh("For 300 DPI: ", "达到 300 DPI 需要 ") + targetPixels(w) + " × " + targetPixels(h) + " px";
      if (pixels.every(field => !field.value && !field.validity.badInput)) {
        note.textContent = zh("Add the pixel dimensions to check an image.", "输入图片像素可核算现有分辨率。");
        return;
      }
      if (!pixels.every(field => field.validity.valid && Number.isInteger(field.valueAsNumber))) {
        note.textContent = zh("Use two whole pixel counts from 1 to 1,000,000.", "请填写两个 1 至 1000000 的整数像素值。");
        return;
      }
      const [x, y] = pixels.map(field => field.valueAsNumber);
      const dpi = Math.min(x / w, y / h);
      result.textContent = (dpi < 1 ? "<1" : Math.floor(dpi + 1e-8)) + " DPI";
      note.textContent = (dpi + 1e-8 >= 300
        ? zh("Meets the 300 DPI target.", "达到 300 DPI 目标。")
        : zh("Use a larger original or print smaller.", "请换用更大的原图或缩小印刷尺寸。")) +
        (Math.abs(x * h / (y * w) - 1) > 0.005
          ? zh(" Proportions differ. Check the crop before printing.", " 宽高比例不同，请核对裁剪范围。") : "");
    }
    dpiCalc.addEventListener("input", calculateDpi);
    calculateDpi();
  }

  const mixamInk = byId("mixam-ink");
  if (mixamInk) {
    const plates = Array.from(mixamInk.querySelectorAll("input"));
    const needle = mixamInk.querySelector(".mixam-rule i");
    function updateInk() {
      const valid = plates.every(input => input.validity.valid);
      const total = +plates.reduce((sum, input) => sum + input.valueAsNumber, 0).toFixed(2);
      needle.hidden = !valid;
      if (valid) needle.style.left = (total / 4) + "%";
      byId("mixam-total").textContent = valid ? total + "%" : "—";
      byId("mixam-reading").textContent = !valid
        ? zh("Enter a value from 0 to 100 for each ink.", "请为每种油墨输入 0 到 100 的数值。")
        : total > 250
        ? zh("Above 250%. Review this color in the exported PDF and check a printed proof.", "超过 250%。请复查导出的 PDF 中的颜色并打样确认。")
        : total < 150
        ? zh("Below 150%. Light colors and black text need no extra ink to reach this range.", "低于 150%。浅色和黑色文字无需为达到该范围而增加墨量。")
        : zh("Within Mixam’s suggested range for dark colors. Check shadow detail on a proof.", "在 Mixam 深色配色建议范围内。请通过实物打样确认暗部细节。");
    }
    mixamInk.addEventListener("input", updateInk);
    mixamInk.querySelectorAll("[data-inks]").forEach(button => button.addEventListener("click", () => {
      const values = button.dataset.inks.split(" ");
      plates.forEach((field, i) => { field.value = values[i]; });
      updateInk();
    }));
    updateInk();
  }

  function showMixamInk(pre) {
    const pages = pre.tac_pages || [];
    const high = pages.filter(row => row.max_tac_pct > 250).map(row => row.page);
    byId("mixam-peak").textContent = zh("Original PDF · Peak ink ", "原稿 · 墨量峰值 ") +
      pre.max_tac_pct.toFixed(1) + "%";
    const summary = zh("Pages checked ", "已测页数 ") + pages.length + "/" + pre.page_count + ". ";
    byId("mixam-pages").textContent = summary + (high.length
      ? zh("Review these pages above 250% — ", "请复查峰值超过 250% 的页码 — ") + high.join(", ")
      : pages.length
      ? zh("No measured page exceeded 250%. Check a proof for lost shadow detail.", "已检测页均未超过 250%。请打样确认是否丢失暗部细节。")
      : zh("Page measurements are unavailable. Check the source PDF.", "缺少逐页数据，请检查源 PDF。"));
  }

  const interiorBleed = byId("interior-bleed");
  function interiorSize() {
    const [width, height] = byId("bleed-trim").value.split("x").map(Number);
    const extra = byId("bleed-mode").value === "bleed" ? 0.125 : 0;
    return [width + extra, height + 2 * extra].map(n => +n.toFixed(3));
  }
  if (interiorBleed) {
    const calculate = () => {
      const size = interiorSize();
      byId("bleed-output").textContent = size.join(" × ") + " in";
      byId("bleed-mm").textContent = size.map(n => +(n * 25.4).toFixed(3)).join(" × ") + " mm";
      byId("bleed-sides").textContent = byId("bleed-mode").value === "bleed"
        ? zh("Add 0.125 in on top, bottom and the outside edge. For left-to-right books the outside edge is right on odd pages and left on even pages.",
             "上、下、外侧各加 0.125 英寸。左侧装订时，奇数页外侧在右，偶数页外侧在左。")
        : zh("Keep the trim size. Leave clear margins on all sides, including the binding edge.",
             "保持成品尺寸，四周及装订侧均需留足安全边距。");
    };
    interiorBleed.addEventListener("change", calculate);
    window.addEventListener("pageshow", calculate);
    calculate();
  }

  const luluSize = byId("lulu-size");
  function updateLuluSize(localSize) {
    const read = kind => ["w", "h"].map(axis => {
      const input = byId("lulu-" + kind + "-" + axis);
      return input.validity.valid ? input.valueAsNumber : NaN;
    });
    const target = read("trim").map(v => +(v + 0.25).toFixed(4));
    const valid = target.every(Number.isFinite);
    const expected = target.join(" × ") + " in";
    const invalid = zh("Enter both trim sizes in inches (0.001–24).", "请填写成品宽高（0.001 至 24 英寸）。");
    byId("lulu-target").textContent = valid ? expected : invalid;

    function compare(size) {
      if (!valid) return invalid;
      if (!size || size.length !== 2 || !size.every(v => Number.isFinite(v) && v > 0))
        return zh("Check both PDF dimensions in inches.", "请核实 PDF 的宽高，单位为英寸。");
      const delta = size.map((v, i) => v - target[i]);
      // Allow for rounding of PDF coordinates, not a printer acceptance tolerance.
      if (delta.every(d => Math.abs(d) < 0.001))
        return zh("Matches " + expected + ". Check that artwork reaches all four edges.",
                  "与目标 " + expected + " 一致。请再检查画面是否铺满四边。");
      if (delta.every(d => Math.abs(d + 0.25) < 0.001))
        return zh("Trim size only. Extend artwork by 0.125 in on each side and export at " + expected + ".",
                  "仅有成品尺寸。四边各延伸 0.125 英寸，再按 " + expected + " 导出。");
      return zh("Expected " + expected + ". Check page orientation, extra marks and bleed settings.",
                "目标为 " + expected + "。请核对方向、额外标记和出血设置。");
    }

    if (Array.isArray(localSize)) return compare(localSize);
    const manual = read("pdf");
    byId("lulu-manual").textContent = manual.every(Number.isNaN) ? "" : compare(manual);
    const report = byId("lulu-report");
    report.hidden = !currentJob || currentJob.status === "demo";
    if (!report.hidden) {
      report.textContent = zh("Lulu · Page 1 — ", "Lulu · 第 1 页 — ") +
        compare(currentJob.pre_inspect?.first_page_mediabox_in);
    }
  }
  if (luluSize) {
    luluSize.addEventListener("input", updateLuluSize);
    updateLuluSize();
  }
  const milestones = new Set();
  function reportOnce(event) {
    if (currentJob?.status !== "inspected" || !currentToken) return;
    const key = currentJob.job_id + "/" + event;
    if (milestones.has(key)) return;
    milestones.add(key);
    record(event, currentJob, currentToken);
  }
  const layoutConsent = byId("confirm-layout");
  const layout = window.inkCapLayout(zh, handleFile, () => {
    clearPreview();
    layoutConsent.checked = optional.checked = dpiConsent.checked = consent.checked = false;
    if (layout.review) {
      if (platform.value === "other") platform.value = "kdp";
      part.value = "interior";
      edge.value = layout.review.adjust ? "add" : "keep";
    }
    guidance();
  }, record);
  let previewSequence = 0;
  const noticeInput = byId("notice-input"), noticePlatform = byId("notice-platform");
  const noticeResult = byId("notice-result"), noticeReview = byId("notice-review");
  const noticeMode = byId("notice-mode"), noticeFile = byId("notice-file");
  function readNotice() {
    return noticeInput.value.trim() ? InkCapNotice.parse(noticeInput.value, noticePlatform.value, noticeFile.value, noticeMode.value) : null;
  }
  const noticeUpload = byId("notice-upload");
  noticeUpload.onclick = () => fileInput.click();
  let reportedAnalysis = false;
  function markAnalysis() {
    if (reportedAnalysis) return;
    reportedAnalysis = true;
    record("notice_analyzed");
  }
  function clearResult() {
    hide(noticeUpload);
    noticeResult.replaceChildren();
    hide(noticeResult);
  }
  function clearNotice() {
    clearResult();
    noticeInput.value = "";
    noticePlatform.value = ingramGuide ? "ingram" : "auto";
    if (ingramGuide) byId("notice-settings").open = false;
    noticeMode.value = "notice";
    noticeFile.value = "unknown";
  }
  function analyzeNotice() {
    const notice = readNotice();
    if (notice) {
      if (noticeMode.value === "notice") markAnalysis();
      InkCapNotice.render(noticeResult, notice, zh);
      show(noticeUpload);
    }
    else {
      clearResult();
      noticeInput.focus();
    }
  }
  noticeInput.addEventListener("input", clearResult);
  for (const field of [noticeMode, noticePlatform, noticeFile]) {
    field.addEventListener("change", () => {
      if (noticeInput.value.trim()) analyzeNotice();
      else clearResult();
    });
  }
  byId("notice-analyze").addEventListener("click", analyzeNotice);
  byId("notice-clear").addEventListener("click", clearNotice);
  byId("notice-example").addEventListener("click", () => {
    hide(noticeUpload);
    const sample = noticePanel.hasAttribute("data-resolution")
      ? "IngramSpark\nINTERIOR: LOW RESOLUTION IMAGES IN FILE"
      : ingramGuide
        ? "IngramSpark\nCOVER: PDF CONTAINS ICC COLOR PROFILES\nINTERIOR: Total ink coverage exceeds 240%."
        : "KDP\nCover: Reduce the size of your spine text.\nInterior: Your file contains insufficient bleed. See examples PDF page(s) 3, 8.";
    InkCapNotice.render(noticeResult, InkCapNotice.parse(sample), zh, sample);
  });
  window.addEventListener("pagehide", clearNotice);

  function clearPreview() {
    previewSequence++;
    previewFailed = false;
    verifiedProof = null;
    previewStatus.dataset.busy = "";
    comparison.replaceChildren();
    hide(comparison);
    previewStatus.textContent = "";
    previewButton.disabled = false;
  }
  function profileComparison(scans) {
    const available = scans.filter(item => item.scan);
    if (!available.length) return null;
    const box = document.createElement("details");
    box.className = "page-guide ink-comparison";
    const heading = document.createElement("summary");
    const first = available[0].scan;
    heading.textContent = zh("ICC output comparison", "ICC 输出对比") +
      (available.length === 1 ? zh(" · Page ", " · 第 ") + first.page + zh("", " 页") : "");
    box.append(heading);
    const note = text => {
      const p = document.createElement("p");
      p.textContent = text;
      box.append(p);
    };
    for (const {label, scan, peak} of available) {
      const source = scan.source === "embedded"
        ? zh("Embedded profile · ", "内嵌输出配置 · ") + scan.profile
        : scan.source === "assumed"
        ? zh("Untagged CMYK assumed to be GRACoL 2006", "未标记的 CMYK 按 GRACoL 2006 模拟")
        : zh("No usable PDF/X output profile", "无法读取 PDF/X 输出配置");
      note(label + zh(" · Page ", " · 第 ") + scan.page + zh(" · ", " 页 · ") +
        scan.dpi + " DPI · Ghostscript · " + source);
      const list = document.createElement("ul");
      for (const [name, value] of [
        [zh("File scan", "文件实测"), peak],
        [zh("Simulated", "模拟输出") + " · CGATS21 CRPC1", scan.crpc1],
        [zh("Simulated", "模拟输出") + " · GRACoL 2006 Coated1v2", scan.gracol]
      ]) {
        const row = document.createElement("li");
        const title = document.createElement("span");
        title.textContent = name;
        const reading = document.createElement("strong");
        reading.textContent = Number.isFinite(value) ? value.toFixed(1) + "%" : zh("Unavailable", "未测得");
        row.append(title, reading);
        list.append(row);
      }
      box.append(list);
    }
    note(zh("Only the page shown for each file is simulated. Changing output profiles can raise ink above 240%. Confirm the profile with your printer. Simulations do not change the file verdict.",
      "每份文件仅模拟所示页面。更换输出配置可能使墨量超过 240%，请与印厂确认目标配置。模拟值不改变文件检测结论。"));
    return box;
  }

  function renderGuide(pre, post) {
    byId("report-ink-comparison")?.remove();
    const profiles = profileComparison([
      {label: zh("Original", "原稿"), scan: pre.ink_comparison, peak: pre.max_tac_pct},
      {label: zh("Converted", "转换稿"), scan: post?.ink_comparison, peak: post?.max_tac_pct}
    ]);
    if (profiles) {
      profiles.id = "report-ink-comparison";
      pageList.before(profiles);
    }
    const pages = pre.tac_pages || [];
    const names = {
      TrimBox: zh("Missing trim box", "缺少裁切框"), BleedBox: zh("Missing bleed box", "缺少出血框"),
      ink: mixamInk ? zh("InkCap conversion target exceeded (240%)", "超过 InkCap 转换目标（240%）") : zh("Ink over 240%", "墨量超过 240%"),
      DPI: zh("Low resolution · check original", "分辨率不足，请检查原图"),
      RGB: "RGB", ICC: "ICC", transparency: zh("Transparency", "透明效果")
    };
    if (!pages.length) { hide(pageList); return; }
    const problem = pages.filter(row => row.flags?.length);
    const rows = problem.map(row => '<li><b>' + zh('Page ', '页码 ') + row.page +
      '</b><span>' + row.flags.map(k=>esc(names[k] || k)).join(' · ') + '</span><strong>' +
      row.max_tac_pct.toFixed(1) + '%</strong></li>').join('');
    pageList.innerHTML = '<summary>' + zh('Technical scan · ', '技术检测 · ') + pages.length + '/' + pre.page_count +
      zh(' pages · ', ' 页 · ') + problem.length +
      zh(problem.length===1?' page with notes':' pages with notes', ' 页有提示') + '</summary>' +
      '<p>' + zh("Page findings and peak ink. Shared resources and document-wide issues may only appear in the summary.",
      "逐页列出问题与峰值墨量。共享资源和文档级问题请同时查看汇总。") + '</p><ul>' + rows + '</ul>';
    if (pre.tac_method) {
      const method = document.createElement("p");
      method.textContent = zh("File scan · ", "文件实测 · ") + pre.tac_method;
      pageList.querySelector("summary").after(method);
    }
    pageList.open = false;
    show(pageList);
  }
  function proofSummary(data, pre) {
    const changes = [];
    const ink = pre.tac_pages?.find(row => row.page === data.page)?.max_tac_pct;
    if (ink != null && data.after_tac != null)
      changes.push(zh("Peak ink ", "峰值墨量 ") + ink.toFixed(1) + "% → " + data.after_tac.toFixed(1) + "%");
    for (const [key, label] of [["rgb", "RGB"], ["icc", zh("Object ICC", "对象 ICC")],
                                ["transparency", zh("Live transparency", "透明项")]]) {
      const before = data.findings_before[key], after = data.findings_after[key];
      if (before !== after) changes.push(label + " " + before + " → " + after);
    }
    return [zh("Page " + data.page + " only", "仅第 " + data.page + " 页"), ...changes].join(" · ");
  }

  function showComparison(data, pre) {
    const ink = pre.tac_pages?.find(r=>r.page===data.page)?.max_tac_pct;
    const original = zh("Original", "原始效果"), corrected = zh("Converted", "转换效果");
    const metric = value => value == null ? "" : " · " + value.toFixed(1) + "% TAC";
    const toggle = (id, text) => '<button type="button" aria-pressed="false" id="'+id+'">'+text+'</button>';
    comparison.innerHTML = '<h3>'+zh('Preview · Page ', '修复预览 · 页码 ')+data.page+'</h3>'+
      '<div class="proof-controls">'+toggle("split-proof", zh("Slide to compare","滑动对比"))+
      (data.marked ? toggle("ink-proof", zh("Highlight ink over 240%","标出超过 240% 的墨量区域")) : "")+
      (data.spine ? toggle("spine-proof", zh("Spine detail","书脊侧放大")) : "")+'</div>'+
      '<div class="proof-grid"><figure><img alt="'+original+'"><figcaption>'+original+metric(ink)+
      '</figcaption></figure><figure><img alt="'+corrected+'"><figcaption>'+corrected+metric(data.after_tac)+
      '</figcaption></figure></div>'+
      '<label class="proof-range hidden">'+original+'<input type="range" min="0" max="100" value="50" aria-label="'+
      zh("Reveal original page","显示原始页面")+'">'+corrected+'</label>'+
      '<p class="proof-note"></p><p>'+
      zh("One page only. Screen colours are approximate.","仅展示所选样页，屏幕颜色仅供参考。")+'</p>';
    const changes = document.createElement("div");
    changes.className = "proof-changes";
    function line(text) {
      const row = document.createElement("div");
      row.textContent = text;
      changes.append(row);
    }
    if (ink != null && data.after_tac != null)
      line(zh("Peak ink ", "峰值墨量 ") + ink.toFixed(1) + "% → " + data.after_tac.toFixed(1) + "%");
    const originalSize = data.original_size?.join(" × ");
    const size = data.size.join(" × ");
    line(zh("Page size ", "页面尺寸 ") + (originalSize && originalSize !== size ? originalSize + " → " : "") + size + " in");
    if (pre.low_dpi_count) line(zh("Conversion cannot restore missing image detail.", "转换无法恢复低清图片的细节。"));
    comparison.querySelector("h3").after(changes);
    const grid = comparison.querySelector(".proof-grid");
    const [before, after] = grid.querySelectorAll("img");
    function addFindings(image, result) {
      const counts = document.createElement("p");
      counts.textContent = [
        zh("Object ICC ", "对象 ICC ") + result.icc,
        "RGB " + result.rgb,
        zh("Live transparency ", "透明项 ") + result.transparency,
        zh("PDF/X output intent ", "PDF/X 输出意图 ") + (result.intent ? zh("present", "已检出") : zh("absent", "未检出"))
      ].join(" · ");
      image.closest("figure").querySelector("figcaption").append(counts);
    }
    addFindings(before, data.findings_before);
    addFindings(after, data.findings_after);
    const profiles = profileComparison([
      {label: original, scan: data.before_ink, peak: ink},
      {label: corrected, scan: data.after_ink, peak: data.after_tac}
    ]);
    if (profiles) comparison.append(profiles);
    const range = comparison.querySelector(".proof-range");
    const slider = range.querySelector("input");
    const split = byId("split-proof"), mark = byId("ink-proof"), spine = byId("spine-proof");
    const active = button => button?.getAttribute("aria-pressed") === "true";
    function updateProof() {
      const detail = active(spine), highlighted = active(mark), sliding = active(split);
      grid.classList.toggle("sliding", sliding);
      range.classList.toggle("hidden", !sliding);
      before.src = detail ? data.spine_before : highlighted ? data.marked : data.before;
      after.src = detail ? data.spine_after : data.after;
      const notes = [];
      if (highlighted) notes.push(zh("Orange marks the original areas above 240% total ink at 100 DPI.",
        "橙色标出原稿中按 100 DPI 测得总墨量超过 240% 的区域。"));
      if (detail) notes.push(data.spine === "right" ? zh("Even page · right binding edge, centre crop.","偶数页 · 右侧装订边中部。") :
        zh("Odd page · left binding edge, centre crop.","奇数页 · 左侧装订边中部。"));
      if (sliding) notes.push(zh("Original on the left, converted on the right. Different page sizes may not align.",
        "左侧原稿，右侧转换稿。页面尺寸不同时可能无法对齐。"));
      comparison.querySelector(".proof-note").textContent = notes.join(" ");
    }
    slider.oninput = () => grid.style.setProperty("--cut", slider.value + "%");
    for (const button of [split, mark, spine].filter(Boolean)) {
      button.onclick = () => {
        button.setAttribute("aria-pressed", String(!active(button)));
        if (button === mark) spine?.setAttribute("aria-pressed", "false");
        if (button === spine) mark?.setAttribute("aria-pressed", "false");
        updateProof();
      };
    }
    updateProof();
    if (!data.passed) previewStatus.textContent = zh('Preview failed checks. Contact support before paying.', '预览未通过检查，付款前请先联系支持。');
    show(comparison);
    if (currentJob?.status === "inspected") comparison.scrollIntoView({block:"nearest"});
  }
  let viewedSample = "";
  const printTool = byId("preflight-tool")?.dataset.tool;
  const example = printTool === "size" ? "interior" :
    ["pdfx", "cmyk"].includes(printTool) ? "colour" :
    cfg.defaultPreset?.startsWith("kdp_") ? "interior" :
    /icc-profile|canva-to-pdf-x|flatten-pdf-transparency|inkcap-vs-printpdfx/.test(location.pathname) ? "colour" : "cover";
  const sampleTitles = {
    cover: zh("See an ink fix · No upload", "查看降墨效果 · 无需上传"),
    colour: zh("Compare ICC & transparency · No upload", "查看 ICC 和透明层对比 · 无需上传"),
    interior: zh("See KDP bleed before & after · No upload", "查看 KDP 出血对比 · 无需上传")
  };
  const sampleActions = {
    pdfx: zh("Compare the sample page", "查看样页转换对比"),
    cmyk: zh("See the sample color report", "查看样稿颜色报告"),
    size: zh("Compare sample bleed sizes", "对比样稿出血尺寸")
  };
  demoButton.textContent = sampleActions[printTool] || sampleTitles[example];
  const sampleBack = byId("sample-back");
  demoButton.addEventListener("click", () => showSample(example));
  document.querySelectorAll("[data-sample]").forEach(button => {
    button.addEventListener("click", () => showSample(button.dataset.sample));
  });
  async function showSample(scenario) {
    record("sample_clicked");
    hide(errorPanel); hide(uploadPanel); hide(recoveryArea); show(loadingPanel);
    loadingTitle.textContent = zh("Checking the two-page sample…","正在检查两页示例…");
    loadingSub.textContent = zh("Preparing a before-and-after view. This example uses test artwork. No upload needed.", "正在准备示例对比，无需上传你的文件。");
    const controller = new AbortController();
    sampleBack.onclick = () => controller.abort();
    show(sampleBack);
    const timeout = setTimeout(() => controller.abort("timeout"), 30000);
    try {
      const resp = await fetch("/api/sample?scenario=" + scenario, {signal: controller.signal});
      if (!resp.ok) throw new Error();
      const sample = await resp.json();
      controller.signal.throwIfAborted();
      renderJob(sample, null);
      viewedSample = scenario;
      record("sample_viewed");
    } catch (_) {
      hide(loadingPanel); show(uploadPanel); show(recoveryArea);
      if (controller.signal.aborted && controller.signal.reason !== "timeout") {
        demoButton.focus();
      } else {
        showError(zh("Sample unavailable. Retry or check your own PDF for free.", "示例暂不可用。可重试或免费检查自己的 PDF。"));
      }
    } finally {
      clearTimeout(timeout);
      sampleBack.onclick = null;
      hide(sampleBack);
    }
  }
  previewButton.addEventListener("click", async () => {
    if (currentJob?.status !== "inspected" || previewButton.disabled) return;
    record("preview_clicked", currentJob, currentToken);
    clearPreview();
    const seq = previewSequence;
    previewButton.disabled = true;
    previewFailed = true;
    hide(checkoutPanel);
    previewStatus.dataset.busy = "yes";
    dpiConsent.checked = consent.checked = false;
    dpiConsent.disabled = consent.disabled = true;
    btnCheckout.disabled = true;
    previewStatus.textContent = zh("Rendering one problem page…","正在生成单页预览…");
    guidance();
    try {
      const res = await fetch("/api/jobs/"+currentJob.job_id+"/preview",{
        method:"POST", headers:{"Content-Type":"application/json","X-Job-Token":currentToken},
        body:JSON.stringify({preset:selectedPreset(), platform:platform.value, layout_id:layout.review?.id})});
      if (!res.ok) throw new Error();
      const data = await res.json();
      if (seq !== previewSequence) return;
      previewStatus.textContent = "";
      showComparison(data,currentJob.pre_inspect);
      previewFailed = !data.passed;
      verifiedProof = data.passed ? {preset: selectedPreset(), summary: proofSummary(data, currentJob.pre_inspect)} : null;
      guidance();
    } catch (_) {
      if (seq === previewSequence) previewStatus.textContent = zh("Preview unavailable. Retry or contact support before paying.","预览暂不可用，请重试或先联系支持。");
    } finally { if(seq===previewSequence) { previewStatus.dataset.busy = ""; guidance(); } }
  });
  function explainPreset() {
    if (!part.value) {
      colour.disabled = false;
      byId("preset-hint").textContent = byId("preview-setting").textContent =
        zh("Choose the file type above to preview a page.", "请先在上方选择文件类型，再预览。");
      byId("confirm-summary").textContent = "";
      return;
    }
    const pre = currentJob.pre_inspect;
    const keep = edge.value === "keep", cover = part.value === "cover";
    colour.disabled = cover;
    if (cover) colour.value = "cmyk";
    const size = keep ? pre.first_page_mediabox_in : (pre.first_page_trimbox_in || pre.first_page_mediabox_in);
    const dims = layout.review && !layout.review.blocked && !cover ? layout.review.expected.map(v => +(v/72).toFixed(3)) : size && (keep ? size : [+(size[0]+(cover ? .25 : .125)).toFixed(3), +(size[1]+.25).toFixed(3)]);
    const summary = [part.selectedOptions[0].text, colour.selectedOptions[0].text,
      keep ? zh("Keep size","保持尺寸") : cover ? zh("Four-sided bleed","四边出血") : zh("Outside, top & bottom bleed","外侧及上下出血"),
      dims ? zh("Page 1 ≈ ","第 1 页约 ")+dims.join(" × ")+" in" : zh("Check size in preview","请在预览核对尺寸")].join(" · ");
    const note = part.value === "print"
      ? zh("Use your printer’s template for any bleed. This conversion preserves page size.", "请按印刷方模板准备出血。转换保留页面尺寸。")
      : layout.review && !layout.review.blocked && !cover
      ? zh("Verified target size. Check artwork separately.","已核对目标尺寸，请另行核对画面。")
      : cover ? zh("Supply a complete spread with the correct spine width.","请提供书脊宽度正确的完整封面。") :
      zh("Keep size if there is no edge artwork or bleed is already correct.","画面不到边或出血已经正确时，请保持尺寸。");
    byId("preset-hint").textContent = edge.value === "unknown"
      ? zh("Check your printer’s template first. Use bleed for artwork reaching the cut edge.","请先核对印刷模板。画面延伸至裁切边时需要出血。")
      : summary+" · "+note;
    byId("preview-setting").textContent = edge.value === "unknown" ? zh("Choose a bleed setting above to preview.","请先在上方选择出血方式。") : summary;
    byId("scope-settings").textContent = zh("Review settings", "核对设置") + " · " + summary;
    byId("confirm-summary").textContent = zh("I confirm these settings. ","我确认以下设置。")+summary;
  }

  function renderFindings(pre) {
    const list = byId("plain-issues");
    list.replaceChildren();
    const add = text => {
      const li = document.createElement("li");
      li.textContent = text;
      list.append(li);
    };
    if (mixamInk && pre.max_tac_pct > 250)
      add(zh("Inspect the heavy ink on the pages listed above before adjusting your artwork.", "请先查看上方列出的高墨量页面，再决定是否修改源稿。"));
    else if (!mixamInk && pre.max_tac_pct > 240)
      add(zh("Dark areas reach "+pre.max_tac_pct+"% ink. Our target is 240% or less.",
             "深色区域墨量达到 "+pre.max_tac_pct+"%，修复目标为不超过 240%。"));
    if (pre.device_rgb_object_count || pre.object_icc_count)
      add(zh("Some colours may shift in print. Check the converted page.","部分颜色印刷时可能变化，请核对转换后的样页。"));
    if (pre.unembedded_fonts.length && !pre.unembedded_nonstandard_fonts.length)
      add(zh("Some fonts are missing from the PDF. Check the lettering in the preview.","部分字体未嵌入，请核对预览中的文字。"));
    if (pre.transparency_issue_count)
      add(zh("Transparent layers need flattening for PDF/X-1a.","导出 PDF/X-1a 需要拼合透明图层。"));
    if (pre.pages_missing_trimbox || pre.pages_missing_bleedbox)
      add(zh("Some page boundaries are missing. Check the finished size below.","部分页面未标记裁切或出血范围，请核对成品尺寸。"));
    if (list.children.length > 3) {
      const extra = list.children.length - 3;
      while (list.children.length > 3) list.lastElementChild.remove();
      const link = document.createElement("button");
      link.className = "more-details";
      link.textContent = zh("View details · "+extra+" more", "另有 "+extra+" 项，查看技术明细");
      link.onclick = () => {
        byId("technical").open = true;
        byId("technical").scrollIntoView({block:"start"});
      };
      list.appendChild(document.createElement("li")).appendChild(link);
    }
    if (!pre.pdfx_checks_passed && !list.children.length)
      add(zh("This file does not meet InkCap’s PDF/X-1a declaration checks.","此文件不符合 InkCap 的 PDF/X-1a 声明要求。"));
  }

  const reportNav = byId("report-nav"), nextAction = byId("report-next"), jump = byId("report-jump");
  // A visible button is a different milestone from rendering or enabling it.
  const exposureTimers = new Map();
  function inView(button) {
    const r = button.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    const w = Math.min(innerWidth, r.right) - Math.max(0, r.left);
    const h = Math.min(innerHeight, r.bottom) - Math.max(0, r.top);
    if (w <= 0 || h <= 0 || w*h < r.width*r.height/2) return false;
    return button.contains(document.elementFromPoint(r.left + r.width/2, r.top + r.height/2));
  }
  function cancelExposure(button) {
    clearTimeout(exposureTimers.get(button));
    exposureTimers.delete(button);
  }
  const planPreview = byId("plan-preview");
  function checkExposure() {
    if (currentJob?.status !== "inspected" || document.hidden || !currentToken) return clearExposure();
    for (const button of [nextAction, planPreview, previewButton, btnCheckout]) {
      const event = button === btnCheckout ? "checkout_visible" : "preview_visible";
      if (milestones.has(currentJob.job_id + "/" + event) ||
          ((button === nextAction || button === planPreview) && button.dataset.target !== "preview-button") ||
          (button === previewButton && button.disabled) || !inView(button)) {
        cancelExposure(button);
      } else if (!exposureTimers.has(button)) {
        exposureTimers.set(button, setTimeout(() => {
          checkExposure();
          if (exposureTimers.has(button)) reportOnce(event);
          cancelExposure(button);
        }, 1000));
      }
    }
  }
  function clearExposure() {
    for (const button of exposureTimers.keys()) cancelExposure(button);
  }
  window.addEventListener("scroll", checkExposure, {passive:true});
  window.addEventListener("resize", checkExposure);
  window.addEventListener("pagehide", clearExposure);
  window.addEventListener("pageshow", checkExposure);
  document.addEventListener("visibilitychange", checkExposure);
  if ("ResizeObserver" in window) new ResizeObserver(checkExposure).observe(reportPanel);
  function goToSection(id) {
    const target = byId(id);
    if (!target || target.classList.contains("hidden")) return;
    const details = target.closest("details");
    if (details) details.open = true;
    target.tabIndex = -1;
    target.focus({preventScroll:true});
    target.scrollIntoView({block:"start"});
  }
  jump.onchange = () => { goToSection(jump.value); jump.value = ""; };
  nextAction.onclick = planPreview.onclick = event => {
    const target = event.currentTarget.dataset.target;
    if (target === "preview-button") {
      goToSection("proof-area");
      if (!previewButton.disabled) previewButton.click();
    } else goToSection(target);
  };

  function reportActions({held, blocked, needsChoice, needsProof, level}) {
    const sections = [
      ["guidance",zh("Summary","检查结论")], ["notice-review",zh("Message","退稿通知")],
      ["layout-panel",zh("KDP layout","KDP 版面")], ["output-options",zh("Print settings","印刷设置")],
      ["proof-area",zh("Preview","修复预览")], ["layout-line",zh("Layout review","核对版面")],
      ["optional-line",zh("Optional conversion","可选转换")], ["dpi-line",zh("Image quality","图片质量")],
      ["checkout-panel",zh("Order summary","订单确认")], ["page-guide",zh("Page guide","页码指引")],
      ["technical",zh("Technical details","技术明细")]
    ];
    while (jump.options.length > 1) jump.remove(1);
    const visible = id => !byId(id).classList.contains("hidden");
    for (const [id,label] of sections) if (visible(id)) jump.add(new Option(label,id));
    function action(id,en,cn) {
      nextAction.dataset.target = id;
      nextAction.textContent = zh(en,cn);
    }
    const layoutIssue = currentJob.notice?.issues.some(i =>
      i.part !== "cover" && ["margin","gutter","bleed"].includes(i.kind));
    if (layout.review && part.value !== "interior" && visible("output-options"))
      return action("output-options","Check file type","核对文件类型");
    if (blocked || (held && layoutIssue && platform.value === "kdp"))
      return action("layout-panel","Check trim & margins","检查开本和边距");
    if (held) return action("notice-review","Review the message","核对退稿通知");
    if (level === "manual") return action("technical","Check source issues","查看源稿问题");
    if (level === "clear") {
      if (platform.value === "kdp" && part.value === "interior") return action("layout-panel","Check layout","检查版面");
      return action("technical","Read the report","查看检查明细");
    }
    if (needsChoice) return action("output-options","Set print options","选择印刷设置");
    if (previewStatus.dataset.busy === "yes") return action("proof-area","Rendering preview…","正在生成预览…");
    if (!verifiedProof && !previewFailed && !consent.checked &&
        (level === "partial" ? !dpiConsent.checked : !optional.checked))
      return action("preview-button","Preview one page free","免费预览一页");
    if (needsProof || previewFailed) return action("proof-area","Review preview","查看修复预览");
    if (visible("layout-line") && !layoutConsent.checked)
      return action("layout-decision",layout.review.flagged ? "Review layout risks" : "Confirm layout",
                    layout.review.flagged ? "核对版面风险" : "确认版面");
    if (visible("optional-line") && !optional.checked) return action("optional-line","Review optional fix","查看可选转换");
    if (visible("dpi-line") && !dpiConsent.checked) return action("dpi-line","Review image quality","核对图片质量");
    if (visible("checkout-panel") && !consent.checked)
      return action("confirm-line","Confirm print settings","确认印刷设置");
    return action("checkout-panel","Review your order","核对订单");
  }

  function conversionSteps(pre) {
    const steps = [];
    const gray = colour.value === "gray";
    if (pre.max_tac_pct > 240 && !gray) {
      steps.push(zh("Reduce peak ink coverage from " + pre.max_tac_pct + "% to a target of 240% or less",
                    "将峰值墨量从 " + pre.max_tac_pct + "% 降至 240% 以内（转换目标）"));
    }
    const spaces = [pre.device_rgb_object_count && "RGB", pre.object_icc_count && "ICC"].filter(Boolean).join(" / ");
    if (gray) steps.push(zh("Convert artwork to grayscale", "将画面转换为灰度"));
    else if (spaces) steps.push(zh("Convert " + spaces + " artwork to CMYK", "将 " + spaces + " 内容转换为 CMYK"));
    if (pre.transparency_issue_count)
      steps.push(zh("Flatten transparency for PDF/X-1a", "拼合透明效果，适配 PDF/X-1a"));
    if (pre.unembedded_fonts.length && !pre.unembedded_nonstandard_fonts.length)
      steps.push(zh("Embed standard fonts and check the lettering", "嵌入标准字体并复查字体状态"));
    steps.push(zh("Convert to PDF/X-1a and check " + (currentJob.page_count === 1 ? "the full page" :
                  "all " + currentJob.page_count + " pages"),
                  "转换为 PDF/X-1a，逐页进行技术复检（共 " + currentJob.page_count + " 页）"));
    return steps;
  }

  function renderConversionPlan(pre, showPlan, optIn, needsChoice) {
    byId("conversion-plan").classList.toggle("hidden", !showPlan);
    byId("plain-issues").classList.toggle("hidden", showPlan);
    byId("source-warning").classList.toggle("hidden", showPlan || !pre.low_dpi_count);
    if (!showPlan) return;
    byId("plan-title").textContent = optIn ? zh("Optional conversion", "可选转换") :
      zh("What InkCap can fix", "这份 PDF 可以修复什么");
    const reviewed = verifiedProof && verifiedProof.preset === selectedPreset();
    const ready = nextAction.dataset.target === "preview-button" && !previewButton.disabled;
    byId("plan-proof").classList.toggle("hidden", !reviewed && !ready);
    planPreview.dataset.target = reviewed ? "comparison" : "preview-button";
    planPreview.textContent = reviewed ? zh("Review this page", "查看本页对比") :
      zh("Compare one page free", "免费对比一页修复效果");
    byId("plan-effect").textContent = reviewed ? verifiedProof.summary :
      colour.value === "gray" ? zh("Compare grayscale tones and text before paying.", "先看灰度层次和文字清晰度，无需付款。") :
      pre.max_tac_pct > 240 ? zh("Compare ink levels and shadow detail before paying.", "先看墨量变化和暗部细节，无需付款。") :
      zh("Compare colours, lettering and fine detail before paying.", "先看颜色、文字和细节变化，无需付款。");
    const steps = conversionSteps(pre);
    byId("plan-actions").replaceChildren(...steps.map(text => {
      const row = document.createElement("li");
      row.textContent = text;
      return row;
    }));
    byId("conversion-scope").textContent = zh("PDF/X-1a conversion and technical checks", "PDF/X-1a 转换与技术复检");
    const risk = pre.critical_dpi;
    const n = pre.low_dpi_count;
    byId("scope-original").classList.toggle("hidden", !n);
    byId("scope-original").textContent = !n ? "" :
      zh(n + (n === 1 ? " low-resolution placement" : " low-resolution placements"), n + " 处低清图片") +
      (risk ? zh(" · lowest " + risk.dpi + " DPI on page " + risk.page,
                 " · 最低 " + risk.dpi + " DPI，位于第 " + risk.page + " 页") : "") +
      zh(". Conversion cannot restore detail or extend artwork for bleed.",
         "。转换无法恢复图片细节或补绘出血区域。");
    const canva = pre.has_canva_metadata;
    const hint = !part.value ? zh("Choose a file type to preview one page for free.", "选好文件类型后，可免费预览一页。") :
      part.value === "cover" ? zh("Check the full spread, including the spine and back cover.", "核对封底、书脊和封面是否在同一张展开图上。") :
      part.value === "print" ? zh("Keep the PDF size. Check the printer’s dimensions and bleed.", "保留 PDF 尺寸，请核对印刷方要求的尺寸和出血。") :
      zh("Check trim size and the binding edge on facing pages.", "核对成品尺寸和左右页装订边。");
    byId("plan-review").textContent = (canva ? zh("Canva PDF · ", "Canva 文件 · ") : "") + hint;
    if (needsChoice) byId("scope-settings").textContent = zh("Choose print settings", "选择印刷设置");
  }

  function describePartialFix(pre) {
    const risk = pre.critical_dpi;
    byId("dpi-advice").textContent = (risk
      ? zh(risk.count+(risk.count === 1 ? " image may" : " images may")+" print blurry. The lowest resolution is "+risk.dpi+" DPI on page "+risk.page+". ",
           "有 "+risk.count+" 处严重低清图片，最低为第 "+risk.page+" 页的 "+risk.dpi+" DPI。")
      : zh("The file has "+pre.low_dpi_count+(pre.low_dpi_count === 1 ? " low-resolution image. " : " low-resolution images. "), "检测到 "+pre.low_dpi_count+" 处低清图片。")) +
      zh("For sharper prints, replace the images in your source file and export again.",
         "如需提高印刷清晰度，请在源稿中更换高清原图并重新导出。");
    byId("dpi-summary").textContent = zh("I want the technical fixes only. I understand that conversion cannot restore image detail.",
      "我只需要技术转换，已了解转换无法恢复图片细节。");
  }

  function guidance() {
    const pre = currentJob.pre_inspect;
    if (currentJob.status === "inspected") syncPurpose();
    const level = pre.guidance[platform.value];
    const labels = {
      clear: zh("No critical issues detected","未发现关键问题"),
      optional: zh("Optional improvements","可选改进"),
      fixable: zh("Technical fixes available","可修复已检出的技术问题"),
      partial: zh("Some fixes available","可修复部分问题"),
      manual: zh("Check your source file","请检查源文件")
    };
    verdictBadge.textContent = labels[level];
    verdictBadge.className = "verdict-badge " + (level==="clear" ? "verdict-pass" :
      level==="manual" ? "verdict-fail" : "verdict-review");
    const details = {
      clear: zh("No purchase needed. Check layout and margins in your printer’s preview.","无需购买。请使用平台预览核对排版和页边距。"),
      manual: zh("Edit the original and export again. No payment needed.","请修改源文件后重新导出，无需付款。"),
      optional: zh("Conversion is optional. These findings alone do not predict rejection.","转换可选。仅凭这些检查结果不能判断平台会拒稿。"),
      partial: zh("For sharper prints, replace low-resolution images in the original and recheck for free.","如需提高印刷清晰度，请在源稿中替换低清图片后免费复检。"),
      fixable: zh("Preview the fixes below. Check margins, spine and final layout separately.","请先预览修复效果。页边距、书脊及最终版面仍需另行核对。")
    };
    const context = {
      kdp: zh("KDP prefers PDF/X-1a. Other PDFs may also be accepted.","KDP 优先推荐 PDF/X-1a，也可能接受其他 PDF。"),
      ingram: zh("IngramSpark lists PDF/X-1a:2001 and PDF/X-3:2002. InkCap checks the first format only.","IngramSpark 列出 PDF/X-1a:2001 和 PDF/X-3:2002，InkCap 只检查前者。"),
      other: zh("These are InkCap checks. Confirm your printer’s requirements.","这些是 InkCap 的检查结果，请核对印刷方要求。")
    };
    byId("decision").textContent = details[level]+" "+context[platform.value];
    byId("source-warning").textContent = zh("Low-resolution images need sharper originals. Conversion cannot restore detail.","低清图片需要替换原图，格式转换无法恢复细节。");
    const editing = currentJob.status === "inspected";
    const pending = currentJob.status === "checkout_pending";
    const available = editing && ["fixable","optional","partial"].includes(level);
    const source = editing && currentJob.notice;
    // Fill gaps using the user's choices. Never relabel explicit findings to make a file match.
    const notice = source && {
      ...source,
      platform: source.platform === "other" ? platform.value : source.platform,
      issues: source.issues.map(i => i.part === "unknown" && part.value ? {...i, part:part.value} : i),
    };
    const review = layout.review;
    const checkedPages = layout.comparable ? layout.pages : null;
    const held = notice && !InkCapNotice.matches(notice, pre, platform.value, part.value, checkedPages);
    const layoutMatched = notice && !held && notice.issues.some(i => ["margin","gutter","bleed"].includes(i.kind));
    const needsTarget = available && !review && platform.value === "kdp" && part.value === "interior" && edge.value === "add";
    const wrongTarget = review && (part.value !== "interior" || edge.value !== (review.adjust ? "add" : "keep"));
    const blocked = layout.dirty || review?.blocked || wrongTarget || needsTarget;
    const needsProof = review?.adjust && verifiedProof?.preset !== selectedPreset();
    const canBuy = available && !held && !blocked && !needsProof && (!review || layoutConsent.checked);
    const optIn = level === "optional" || Boolean(notice?.optional);
    if (notice && noticeReview.dataset.selection !== [platform.value,part.value].join("/")) {
      InkCapNotice.render(noticeReview, notice, zh);
      noticeReview.dataset.selection = [platform.value,part.value].join("/");
    }
    if (held) {
      verdictBadge.textContent = zh("Review the message first","请先核对退稿通知");
      verdictBadge.className = "verdict-badge verdict-review";
      byId("decision").textContent = notice.tentative
        ? zh("This is a possible cause. Check the original message before buying.", "这是推测的原因，请先核对平台通知原文，暂缓购买。")
        : notice.platform === "other" || !part.value
        ? zh("Confirm the publishing platform and file type. Review any remaining issues before buying.", "请确认出版平台和文件类型，再核对其余问题，暂缓购买。")
        : zh(
        "Hold off on payment. Check the platform and file type. The PDF check cannot account for every point in this message.",
        "建议暂缓付款。请核对平台及文件类型，本次 PDF 检查未能对应通知中的全部问题。");
    } else if (notice?.optional && available) {
      verdictBadge.textContent = zh("Conversion is optional","转换可选");
      verdictBadge.className = "verdict-badge verdict-review";
      byId("decision").textContent = zh(
        "The file check found a matching issue. Check whether you can proceed and review a proof first. Only opt in if you want a converted PDF.",
        "文件检查发现了对应问题。请先确认能否继续提交并核对样张，确需转换时再主动选择购买。");
    } else if (layoutMatched) {
      byId("decision").textContent = zh("The reported layout risk was not detected on the checked pages. Verify them before choosing the remaining technical fixes.",
        "通知中的版面风险在所核对的页面上未再检出。请人工确认后再决定是否购买其余技术修复。");
    } else if (notice) {
      byId("decision").textContent += zh(" The issue types match. Verify the actual pages separately."," 问题类型一致，仍需另行核对实际页面。");
    }
    let layoutMessage = "";
    if (needsTarget && !layout.dirty) {
      byId("layout-panel").open = true;
      layoutMessage = zh("Before adding bleed, confirm the finished trim size and run Check all pages above.",
        "添加出血前，请先确认成品开本并点击「检查全部页面」。");
    } else if (layout.dirty) {
      layoutMessage = zh("Complete the layout check with the current dimensions before preview or checkout.",
        "请按当前开本完成逐页检查，再预览或结算。");
    } else if (review?.blocked) {
      layoutMessage = zh("Check trim, bleed and rotated or cropped pages. Correct the source or recheck the settings before ordering.",
        "页面尺寸或页面框不符。请核对开本、出血、旋转和裁剪设置，修正后重新检测。");
    } else if (wrongTarget) {
      layoutMessage = zh("Choose book interior and use the checked size.","请选用书籍内页并使用核对后的尺寸。");
    } else if (review?.adjust) {
      layoutMessage = zh("The page size needs adjustment. Preview the new dimensions and check the artwork manually. Conversion cannot extend artwork.",
        "需要调整页面尺寸。请先预览新尺寸并人工核对画面，技术转换无法补绘出血区域。");
    } else if (review?.flagged) {
      layoutMessage = zh("Review " + review.flagged + " page(s) first. Correct the source and upload a revision. Technical conversion cannot move text or extend artwork.",
        "请先核对 " + review.flagged + " 页，修改源稿后上传复核。技术转换不能移动文字或延伸画面。");
    } else if (review) {
      layoutMessage = zh("Keep the checked PDF size. Review layout in KDP Previewer before ordering.",
        "将保留已核对的 PDF 尺寸。购买前请在 KDP 预览器核对版面。");
    }
    if (blocked || review?.flagged) {
      verdictBadge.textContent = zh("Check the layout first","请先核对版面");
      verdictBadge.className = "verdict-badge verdict-review";
      byId("decision").textContent = layoutMessage + (held ? " " + byId("decision").textContent : "");
    }
    byId("layout-decision").textContent = layoutMessage;
    byId("layout-decision").classList.toggle("hidden", !layoutMessage || !available);
    byId("layout-line").classList.toggle("hidden", !review || !available || held || blocked || needsProof);
    byId("layout-summary").textContent = review?.flagged
      ? zh("I have reviewed the flagged pages. I want only technical conversion and accept that layout risks remain.",
           "我已核对标记页，只购买技术转换，了解仍有版面风险需要自行处理。")
      : zh("I checked the layout and page order. I only want the remaining technical conversion.",
           "我已核对版面和页序，只购买其余技术转换。");
    edge.disabled = Boolean(review) || part.value === "print";
    const demo = currentJob.status === "demo";
    platform.disabled = !editing;
    byId("guidance").classList.toggle("hidden", !editing);
    reportPanel.classList.toggle("is-sample", demo);
    byId("preview-setting").classList.toggle("hidden", demo);
    if (!editing && !demo) {
      verdictBadge.textContent = ({
        paid: zh("Payment received","已付款"), processing: zh("Processing","修复中"),
        ready: zh("Ready to download","可下载"), expired: zh("Expired","已过期"),
        failed: zh("Conversion stopped","转换已停止"), checkout_pending: zh("Checkout pending","结算待确认")
      })[currentJob.status] || zh("Checking status","正在确认状态");
    }
    output.classList.toggle("hidden", !available);
    byId("proof-area").classList.toggle("hidden", !demo && !available);
    previewButton.classList.toggle("hidden", !available);
    byId("optional-line").classList.toggle("hidden", !(canBuy && optIn));
    byId("confirm-line").classList.toggle("hidden", !canBuy);
    const partial = level === "partial";
    const needsChoice = !part.value || edge.value === "unknown";
    byId("dpi-line").classList.toggle("hidden", !canBuy || !partial);
    if (editing && partial) describePartialFix(pre);
    byId("standard-offer").classList.toggle("hidden", partial);
    byId("partial-offer").classList.toggle("hidden", !partial);
    byId("confirm-hint").classList.toggle("hidden", !canBuy || !partial || consent.checked);
    layoutConsent.disabled = dpiConsent.disabled = consent.disabled = previewStatus.dataset.busy === "yes";
    if (editing) {
      explainPreset();
      checkoutPanel.classList.toggle("hidden", !canBuy || needsChoice || previewFailed || (partial && !dpiConsent.checked) || (optIn && !optional.checked));
      previewButton.disabled = blocked || needsChoice || previewStatus.dataset.busy === "yes";
      reportActions({held,blocked,needsChoice,needsProof,level});
      if (!checkoutPanel.classList.contains("hidden")) reportOnce("checkout_offered");
    }
    renderConversionPlan(pre, available && !held && !blocked && !previewFailed &&
      (!review?.flagged || layoutConsent.checked), optIn, needsChoice);
    reportNav.classList.toggle("hidden", !editing);
    const canSubmitCheckout = !currentJob.paid_at && (pending || (canBuy && consent.checked &&
      (!partial || dpiConsent.checked) && !previewFailed && !needsChoice && (!optIn || optional.checked)));
    btnCheckout.disabled = !canSubmitCheckout;
    if (editing && canSubmitCheckout) reportOnce("checkout_enabled");
    checkExposure();
    updateLicenseButtonState(canSubmitCheckout && !pending);
  }

  // File purpose is a local UI choice. The API receives only existing print presets.
  function offerPurpose(count, baseline) {
    const picker = byId("purpose-picker");
    if (!picker) return;
    const select = byId("local-purpose");
    select.value = "";
    picker.hidden = Boolean(baseline || readNotice());
    if (picker.hidden) return;
    select.querySelector('[value="cover"]').disabled = count !== 1;
    if (select.hasAttribute("data-book")) select.value = count === 1 ? "cover" : "interior";
    select.onchange = () => {
      byId("purpose-hint").textContent = ({
        gray: zh("Preview the interior in grayscale. Leave the color cover out. Check that chart colors stay distinct as grays.",
          "内页按灰度预览，请勿包含彩色封面。核对图表中的颜色转灰后能否分辨。"),
        print: zh("Keep the PDF size. Check bleed with your printer.", "保持 PDF 尺寸，请向印刷方核对出血要求。"),
        cover: zh("Use one page with the back, spine and front together.", "请将封底、书脊、封面放在同一页。"),
        interior: zh("Use individual pages in reading order. Check the binding edge.", "按阅读顺序使用单页，注意装订边。")
      })[select.value] || zh("You can change this in the report.", "可在报告中调整用途。");
    };
    select.onchange();
  }

  function syncPurpose() {
    const simple = byId("local-purpose") && !currentJob.notice && !layout.review;
    const allowPrint = simple && platform.value === "other";
    const print = part.querySelector('[value="print"]');
    print.hidden = print.disabled = !allowPrint;
    const cover = part.querySelector('[value="cover"]');
    cover.disabled = Boolean(simple && currentJob.page_count > 1);
    if (part.selectedOptions[0]?.disabled && part.value) part.value = "";
    if (part.value === "print") edge.value = "keep";
  }

  function initGuidance(job) {
    output.disabled = optional.disabled = consent.disabled = btnNewFile.disabled = false;
    platform.value = pagePlatform;
    part.value = job.preset==="ingramspark_cover" || (coverCheck && job.status !== "demo") ? "cover" : "interior";
    colour.value = ["kdp_bw_interior","no_bleed_gray"].includes(job.preset) ? "gray" : "cmyk";
    edge.value = job.preset.startsWith("no_bleed") ? "keep" : "add";
    if (job.status === "inspected" && (job.printPurpose || (byId("local-purpose") &&
        (job.pre_inspect.has_canva_metadata || byId("preflight-tool").hasAttribute("data-canva"))))) {
      part.value = job.printPurpose || "";
      edge.value = "keep";
    }
    if (luluSize || coverCheck) {
      const addBleed = edge.querySelector('[value="add"]');
      addBleed.disabled = job.preset.startsWith("no_bleed");
    }
    noticeReview.replaceChildren();
    delete noticeReview.dataset.selection;
    hide(noticeReview);
    if (job.notice) {
      platform.value = job.notice.platform;
      const files = new Set(job.notice.issues.map(i => i.part));
      part.value = files.size === 1 && !files.has("unknown") ? job.notice.issues[0].part : "";
      edge.value = "unknown";
    }
    const draft = !job.printPurpose && job.status === "inspected" &&
      loadRecentJobs().find(x => x.jobId === job.job_id && x.token === currentToken)?.draft;
    if (!job.notice && draft && draftFields.every(el => Array.from(el.options).some(opt => opt.value === draft[el.id]))) {
      draftFields.forEach(el => { el.value = draft[el.id]; });
      previewStatus.textContent = zh("Saved settings restored. Review them before checkout.",
        "已恢复本次任务保存的设置，请在结算前重新核对。");
    }
    if (layout.review) {
      part.value = "interior";
      edge.value = layout.review.adjust ? "add" : "keep";
      if (platform.value === "other") platform.value = "kdp";
    }
    layoutConsent.checked = optional.checked = dpiConsent.checked = consent.checked = false;
    guidance();
    if (job.status==="checkout_pending") {
      explainPreset();
      byId("offer").classList.add("hidden");
      existingOrder.textContent = zh("Existing checkout · ","原结算 · ")+
        (edge.value === "keep" ? colour.selectedOptions[0].text + zh(" · Keep current size"," · 保持原有尺寸") : byId("preset-hint").textContent);
      show(existingOrder);
    } else {
      show(byId("offer"));
      hide(existingOrder);
    }
  }
  for (const el of draftFields) {
    el.addEventListener("change", () => {
      clearPreview();
      layoutConsent.checked = optional.checked = dpiConsent.checked = consent.checked = false;
      guidance();
      if (currentJob.status === "inspected")
        saveRecentJob(currentJob.job_id, currentToken, currentJob.filename,
          Object.fromEntries(draftFields.map(field => [field.id, field.value])));
    });
  }
  layoutConsent.addEventListener("change", () => {
    optional.checked = dpiConsent.checked = consent.checked = false;
    guidance();
  });
  // Expanding checkout can cause the browser to anchor to the content below it.
  function refreshConsent(event) {
    const field = event.currentTarget;
    const top = field.getBoundingClientRect().top;
    if (field === optional) dpiConsent.checked = false;
    consent.checked = false;
    guidance();
    const shift = field.getBoundingClientRect().top - top;
    if (Math.abs(shift) > 1) window.scrollBy({top:shift, behavior:"instant"});
  }
  optional.addEventListener("change", refreshConsent);
  dpiConsent.addEventListener("change", refreshConsent);
  consent.addEventListener("change", guidance);

  function resetToUpload() {
    clearExposure();
    clearPendingCover();
    coverCheck?.();
    layout.reset();
    clearPreview();
    hide(waitBack);
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    currentJob = null;
    currentToken = null;
    noticeReview.replaceChildren();
    clearNotice();
    noticePanel.open = ingramGuide;
    awaitingPaymentConfirm = false;
    fileInput.value = "";
    hide(loadingPanel);
    hide(errorPanel);
    hide(reportPanel);
    hide(readyPanel);
    hide(paidFailedPanel);
    hide(unfixablePanel);
    hide(existingOrder);
    show(uploadPanel);
    show(recoveryArea);
    renderRecentJobs();
    (ingramGuide ? noticePanel : uploadPanel).scrollIntoView({block:"center"});
    if (window.location.search) {
      const keepLang = new URLSearchParams(window.location.search).get("lang");
      const nextUrl = keepLang ? `${window.location.pathname}?lang=${encodeURIComponent(keepLang)}` : window.location.pathname;
      window.history.replaceState({}, "", nextUrl);
    }
  }

  function pageRanges(numbers) {
    const ranges = [];
    for (let i = 0; i < numbers.length; i++) {
      const start = numbers[i];
      while (numbers[i+1] === numbers[i]+1) i++;
      ranges.push(start === numbers[i] ? start : start + "–" + numbers[i]);
    }
    return ranges.join(", ");
  }

  function paperName(size) {
    const [w,h] = size.map(v => v*25.4).sort((a,b) => a-b);
    const formats = [["A3",297,420],["A4",210,297],["A5",148,210],["US Letter",215.9,279.4],
      ["US Legal",215.9,355.6],["6 × 9",152.4,228.6],["5 × 8",127,203.2],["5.5 × 8.5",139.7,215.9]];
    return formats.find(([,x,y]) => Math.abs(w-x)<0.2 && Math.abs(h-y)<0.2)?.[0] || zh("Custom","自定义");
  }

  function renderFocusScan(pre) {
    const panel = byId("focus-scan");
    if (!panel) return;
    const list = byId("focus-items");
    list.replaceChildren();
    const add = (text, value) => {
      const li = document.createElement("li");
      li.textContent = text;
      if (value !== undefined) {
        const detail = document.createElement("strong");
        detail.textContent = value;
        li.append(" ", detail);
      }
      list.appendChild(li);
    };
    const summary = byId("focus-summary"), advice = byId("focus-advice");
    if (panel.dataset.check === "cmyk") {
      const groups = pre.color_scan;
      panel.hidden = !groups;
      if (!groups) return;
      const labels = {RGB:"RGB", CMYK:"CMYK", Gray:zh("Gray","灰度"), Lab:"Lab",
        Spot:zh("Spot","专色"), DeviceN:"DeviceN", Mixed:zh("Mixed","混色"), ICC:"ICC",
        Unknown:zh("Unresolved or no explicit color","未识别或未明确指定颜色")};
      const types = Object.keys(labels).filter(k => groups[k] && !["Mixed","ICC","Unknown"].includes(k));
      summary.textContent = types.map(k => labels[k]).join(" + ") || zh("Color undetermined","颜色待核实");
      panel.classList.toggle("has-issues", !!groups.RGB || !!groups.Unknown || !types.length);
      for (const [key,label] of Object.entries(labels)) {
        if (groups[key]) add(label, zh(groups[key].length === 1 ? "Page " : "Pages ", "页码 ") + pageRanges(groups[key]));
      }
      add(zh("Embedded ICC objects","内嵌 ICC 对象数"), pre.object_icc_count);
      advice.textContent = (groups.RGB
        ? zh("If your printer requires CMYK, check the RGB pages for color shifts in a proof. ","若印厂要求 CMYK，请用样张核对上述 RGB 页面的色差。")
        : zh("No RGB detected. This alone cannot confirm a CMYK-only file. ","未检出 RGB，仍需核实是否全稿均为 CMYK。")) +
        zh("The scan may miss patterns, annotations and implicit colors.",
           "检查可能遗漏图案、批注和隐式颜色。");
    } else if (panel.dataset.check === "pdfx") {
      const manual = pre.guidance.other === "manual";
      panel.classList.toggle("has-issues", manual || !pre.pdfx_checks_passed);
      summary.textContent = manual ? zh("Edit the source first.","请先修改源稿。") :
        pre.pdfx_checks_passed ? zh("Source passes InkCap’s PDF/X checks.","原稿通过 InkCap 的 PDF/X 检查。") :
        zh("Source does not pass all PDF/X checks.","原稿未通过全部 PDF/X 检查。");
      add(zh("Output intent","输出意图"), pre.has_pdfx_output_intent ? zh("Present","已设置") : zh("Missing","未设置"));
      add(zh("Transparency flags","透明项"), pre.transparency_issue_count);
      add(zh("Unembedded fonts","未嵌入字体"), pre.unembedded_fonts.length);
      advice.textContent = manual ? zh("Replace missing fonts or low-resolution images and recheck.","请替换缺失字体或低清图片，再免费复检。") :
        pre.guidance.other === "clear"
          ? zh("No conversion recommended. Check your printer’s proof before printing.","当前无需转换。请在印刷前核对印厂样张。")
          : zh("Review the print settings below. If eligible, preview one page for free and compare the colors and edges.",
               "请核对下方印刷设置。符合条件时，可免费预览一页，检查颜色和边缘变化。");
    } else if (panel.dataset.check === "fonts") {
      const fonts = pre.unembedded_fonts || [];
      const custom = new Set(pre.unembedded_nonstandard_fonts || []);
      panel.classList.toggle("has-issues", fonts.length > 0);
      summary.textContent = fonts.length
        ? zh("Unembedded fonts: ", "未嵌入字体数：") + fonts.length
        : zh("No unembedded fonts detected.", "未检测到未嵌入的字体。");
      for (const name of fonts) {
        add(name + (custom.has(name) ? zh(" · Re-export from the source", " · 请从源文件重新导出") : ""));
      }
      advice.textContent = fonts.length
        ? zh("Embed or replace these fonts in the design file, re-export and check again. Conversion cannot recover missing custom glyphs.",
             "请在源稿中嵌入或替换所列字体，重新导出后再检查。转换无法恢复缺失的自定义字形。")
        : zh("Scans and outlined text may have no font references. Review the printed appearance too.",
             "扫描件和转曲文字可能不引用字体，请另行确认印刷效果。");
    } else {
      const images = (pre.low_dpi_images || []).slice(0, 10);
      const total = pre.low_dpi_count ?? images.length;
      panel.classList.toggle("has-issues", total > 0);
      summary.textContent = total
        ? zh("Image warnings below 285 DPI: ", "低于 285 DPI 的图片警告数：") + total
        : zh("No images flagged below 285 DPI.", "未发现低于 285 DPI 的图片警告。");
      for (const i of images) {
        const pixels = i.width_px && i.height_px ? " · " + i.width_px + " × " + i.height_px + " px" : "";
        const size = i.width_in && i.height_in ? " · " + i.width_in + " × " + i.height_in + " in" : "";
        const replacement = i.width_in > 0 && i.height_in > 0
          ? zh("· Approx. pixels for 300 DPI: ", "· 300 DPI 约需 ") +
            (i.target_width_px || targetPixels(i.width_in)) + " × " + (i.target_height_px || targetPixels(i.height_in)) + " px"
          : undefined;
        add(zh("Page " + i.page, "第 " + i.page + " 页") + " · " + i.effective_dpi + " DPI" + pixels + size, replacement);
      }
      advice.textContent = (total > images.length ? zh("Showing the first " + images.length + ". ", "仅显示前 " + images.length + " 条。") : "") +
        (total ? zh("Replace the originals or print them smaller. ", "请更换原图或缩小印刷尺寸。") : "") +
        zh("Aim for 300 DPI. Images under 0.25 in on either side are skipped. Images from 285 to under 300 DPI are not flagged.",
           "建议以 300 DPI 为目标。宽或高不足 0.25 英寸的图片会被跳过。285 到不足 300 DPI 的图片不会报警。");
    }
  }

  function renderDpiList(pre) {
    const box = byId("dpi-detail");
    const images = pre.low_dpi_images || [];
    box.hidden = true;
    box.open = false;
    byId("fd-rows").replaceChildren();
    byId("fd-prev").onclick = byId("fd-next").onclick = byId("fd-csv").onclick = null;
    // Historic reports and samples may only contain a short summary.
    if (!images.length || images.length !== pre.low_dpi_count || !images.every(i => i.image_index)) return;
    const rows = images.map(i => [
      i.page, i.image_index, i.width_px, i.height_px, i.width_in, i.height_in,
      i.effective_dpi, i.target_width_px, i.target_height_px
    ]);
    if (!rows.every(row => row.every(Number.isFinite))) return;
    byId("dpi-label").textContent = zh("All placements below 285 DPI", "低于 285 DPI 的全部图片位置") +
      " (" + rows.length + ") · " + zh("View or export CSV", "查看或导出 CSV");
    byId("fd-heading").textContent = zh("Original PDF · each placement counts separately", "原始 PDF · 同一图片多次放置分别计数");
    inkcapDpiTable("fd", rows);
    byId("fd-results").hidden = false;
    box.hidden = false;
  }

  function renderMetrics(pre) {
    const tacBad = pre.max_tac_pct > (mixamInk ? 250 : 240);
    const pdfxBad = !pre.pdfx_checks_passed;
    const colorBad = (pre.object_icc_count + pre.device_rgb_object_count) > 0;
    const transBad = pre.transparency_issue_count > 0;
    const fontBad = (pre.unembedded_fonts || []).length > 0;
    const boxBad = (pre.pages_missing_trimbox + pre.pages_missing_bleedbox) > 0;

    const cells = [
      { label: t.metric_tac || "Max Ink (TAC)", val: `${pre.max_tac_pct.toFixed(1)}%`, bad: tacBad },
      { label: t.metric_pdfx || "PDF/X-1a:2001", val: pdfxBad ? (t.metric_pdfx_missing || "MISSING") : (t.metric_pdfx_ok || "COMPLIANT"), bad: pdfxBad },
      { label: t.metric_color || "Obj ICC / RGB", val: `${pre.object_icc_count} / ${pre.device_rgb_object_count}`, bad: colorBad },
      { label: t.metric_trans || "Transparency", val: `${pre.transparency_issue_count}`, bad: transBad },
      { label: t.metric_fonts || "Unembedded Fonts", val: `${(pre.unembedded_fonts || []).length}`, bad: fontBad },
      { label: t.metric_boxes || "Missing Boxes", val: `${pre.pages_missing_trimbox + pre.pages_missing_bleedbox}`, bad: boxBad },
    ];
    metricsGrid.innerHTML = cells.map((c) => `
      <div class="metric-cell ${c.bad ? "metric-bad" : "metric-ok"}">
        <span class="metric-label">${esc(c.label)}</span>
        <span class="metric-val">${esc(c.val)}</span>
      </div>
    `).join("");
  }

  function renderJob(job, token, baseline = null) {
    clearExposure();
    layout.bind(job, token, baseline);
    const newReport = job.job_id && job.job_id !== currentJob?.job_id;
    if (job.status === "demo" || (newReport && !job.token)) coverCheck?.();
    currentJob = job;
    currentToken = token;
    hide(uploadPanel);
    hide(recoveryArea);
    hide(errorPanel);
    if (job.status !== "demo") {
      awaitingPaymentConfirm = job.status === "checkout_pending" && (awaitingPaymentConfirm ||
        loadRecentJobs().some(item => item.jobId === job.job_id && item.confirming));
      saveRecentJob(job.job_id, token, job.filename, job.printPurpose && !job.notice ? {
        platform: pagePlatform, "print-part": job.printPurpose, colour: job.preset === "no_bleed_gray" ? "gray" : "cmyk", edge: "keep"
      } : undefined);
    }
    waitBack.classList.toggle("hidden", !(awaitingPaymentConfirm || ["processing", "paid"].includes(job.status))
      || !loadRecentJobs().some(item => item.jobId === job.job_id));

    const pre = job.pre_inspect;
    if (!pre) return;

    reportFilename.textContent = job.filename;
    const kb = (job.file_size_bytes / 1024).toFixed(1);
    const box = pre.first_page_mediabox_in ? `${pre.first_page_mediabox_in[0]}" × ${pre.first_page_mediabox_in[1]}"` : "—";
    reportMeta.textContent = fmt(t.meta_tpl || "{pages} page(s) · {kb} KB · Page 1 size {box}", {
      pages: job.page_count,
      kb,
      box,
    });

    renderFindings(pre);
    renderMetrics(pre);
    renderDpiList(pre);
    renderFocusScan(pre);
    if (luluSize) updateLuluSize();
    if (mixamInk) showMixamInk(pre);
    renderGuide(pre, job.post_inspect);
    clearPreview();
    const demo = job.status === "demo";
    initGuidance(job);

    if (pre.errors && pre.errors.length) {
      defectsList.innerHTML = pre.errors.map((e) => `<li>${esc(translateIssue(e))}</li>`).join("");
      show(defectsBlock);
    } else {
      hide(defectsBlock);
    }

    const warnItems = (pre.warnings || []).map(translateIssue);
    if (pre.low_dpi_images && pre.low_dpi_images.length) {
      pre.low_dpi_images.slice(0, 10).forEach((img) => {
        warnItems.push(fmt(t.low_dpi_tpl || 'Page {page}: image is {dpi} DPI ({wpx}×{hpx}px at {win}"×{hin}") — below 285 DPI.', {
          page: img.page,
          dpi: img.effective_dpi,
          wpx: img.width_px,
          hpx: img.height_px,
          win: img.width_in,
          hin: img.height_in,
        }));
      });
    }
    if (warnItems.length) {
      warningsList.innerHTML = warnItems.map((w) => `<li>${esc(w)}</li>`).join("");
      show(warningsBlock);
    } else {
      hide(warningsBlock);
    }

    btnCheckout.textContent = job.status === "checkout_pending" ? zh("Resume existing checkout","继续原结算") : originalCheckoutText;
    explainPreset();

    show(reportPanel);
    if (newReport || demo) {
      byId("technical").open = false;
      const head = reportPanel.querySelector(".report-head");
      head.focus({preventScroll:true});
      requestAnimationFrame(() => {
        if (currentJob === job) {
          const target = loadingPanel.classList.contains("hidden") ? reportPanel : loadingPanel;
          target.scrollIntoView({block:"start"});
        }
      });
    }
    if (newReport) record("report_viewed", job, token);

    if (demo) {
      verdictBadge.textContent = zh("Test artwork · Before and after","自制样稿 · 修复前后");
      verdictBadge.className = "verdict-badge verdict-pass";
      [loadingPanel,checkoutPanel,readyPanel,unfixablePanel,paidFailedPanel].forEach(hide);
      showComparison(job.preview,pre);
      const descriptions = {
        cover: zh("Cover · Compare ink levels on page 1.","封面示例 · 对比第 1 页修复前后的墨量。"),
        interior: zh("Book interior · Page 2 starts at 6.25 × 9.25 in. The right edge faces the spine. Check that edge and the new width.",
                     "内页示例 · 第 2 页原尺寸为 6.25 × 9.25 英寸。右侧靠书脊，请留意右边缘和修复后的宽度。"),
        colour: zh("Page 2 · Compare the tagged gradient and translucent circle. The PDF/X output intent describes the printing conditions separately from image profiles.",
                   "第 2 页 · 请对比带 ICC 的渐变图与半透明圆形。PDF/X 输出意图描述整份文件的印刷条件，与图片自带的 ICC 分开检查。")
      };
      if (job.preview.passed) previewStatus.textContent = descriptions[job.scenario];
    } else if (job.status === "expired") {
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
      [checkoutPanel,readyPanel,paidFailedPanel,unfixablePanel].forEach(hide);
      showError(job.paid_at
        ? (isZh ? "订单文件已过期，请联系支持核实交付或退款。请勿再次付款。" : "Paid file expired. Contact support for delivery or refund help. Do not pay again.")
        : (isZh ? "文件已过期，请重新上传。" : "File expired. Upload your PDF again."));
    } else if (job.status === "ready" && job.download_url) {
      awaitingPaymentConfirm = false;
      hide(loadingPanel);
      hide(checkoutPanel);
      hide(unfixablePanel);
      hide(paidFailedPanel);
      renderReady(pre, job.post_inspect, job.download_url, job.source_low_dpi_warnings);
      show(readyPanel);
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    } else if (job.status === "paid" || job.status === "processing") {
      awaitingPaymentConfirm = false;
      hide(checkoutPanel);
      hide(unfixablePanel);
      hide(readyPanel);
      hide(paidFailedPanel);
      loadingTitle.textContent = t.loading_paid_title || "Payment confirmed — fixing your PDF to PDF/X-1a:2001…";
      loadingSub.textContent = t.loading_paid_sub || "Running LittleCMS2 ink separation, vector-safe transparency flattening, and Ghostscript PDF/X-1a verification.";
      show(loadingPanel);
      startPolling(job.job_id, token);
    } else if (job.status === "failed") {
      awaitingPaymentConfirm = false;
      hide(loadingPanel);
      hide(readyPanel);
      hide(unfixablePanel);
      if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
      if (job.paid_at) {
        // NEVER re-show Pay button once paid!
        hide(checkoutPanel);
        if (paidFailedReason) paidFailedReason.textContent = translateIssue(job.error_message || t.err_convert_fallback || "Conversion failed.");
        if (paidFailedRefs) {
          const refs = [`Job ID: ${job.job_id}`];
          if (job.order_id) refs.push(`Order ID: ${job.order_id}`);
          paidFailedRefs.textContent = refs.join("  ·  ");
        }
        show(paidFailedPanel);
      } else {
        hide(paidFailedPanel);
        show(checkoutPanel);
        showError(job.error_message || t.err_convert_fallback || "Conversion failed. Please try again.");
      }
    } else if (awaitingPaymentConfirm && job.status === "checkout_pending") {
      hide(checkoutPanel);
      hide(unfixablePanel);
      hide(readyPanel);
      hide(paidFailedPanel);
      loadingTitle.textContent = t.loading_verify_title || "Verifying payment & preparing your fixed PDF…";
      loadingSub.textContent = t.loading_verify_sub || "Waiting for Creem confirmation (usually 2–5 seconds).";
      show(loadingPanel);
      startPolling(job.job_id, token, true);
    } else if ((pre.unembedded_nonstandard_fonts || []).length > 0) {
      // Deterministic pre-payment block: missing custom font data cannot be auto-embedded without substitution
      awaitingPaymentConfirm = false;
      hide(loadingPanel);
      hide(readyPanel);
      hide(paidFailedPanel);
      hide(checkoutPanel);
      if (unfixableFonts) {
        unfixableFonts.textContent = fmt(t.unfixable_fonts_tpl || "Missing custom font(s): {fonts}", {
          fonts: pre.unembedded_nonstandard_fonts.join(", "),
        });
      }
      show(unfixablePanel);
    } else {
      awaitingPaymentConfirm = false;
      hide(loadingPanel);
      hide(readyPanel);
      hide(paidFailedPanel);
      hide(unfixablePanel);
      if (job.status === "checkout_pending") show(checkoutPanel);
      else if (job.status !== "inspected") hide(checkoutPanel);
    }
  }

  function renderReady(pre, post, downloadUrl, sourceLowDpi) {
    btnDownload.href = downloadUrl;
    if (readyLowDpiNote && readyLowDpiList) {
      const dpiItems = (sourceLowDpi && sourceLowDpi.length) ? sourceLowDpi : (pre.low_dpi_images || []);
      if (dpiItems.length) {
        readyLowDpiList.innerHTML = dpiItems.slice(0, 10).map((img) => `<li>${esc(fmt(t.low_dpi_tpl || 'Page {page}: image is {dpi} DPI ({wpx}×{hpx}px at {win}"×{hin}") — below 285 DPI.', {
          page: img.page,
          dpi: img.effective_dpi,
          wpx: img.width_px,
          hpx: img.height_px,
          win: img.width_in,
          hin: img.height_in,
        }))}</li>`).join("");
        show(readyLowDpiNote);
      } else {
        hide(readyLowDpiNote);
      }
    }
    if (!post) {
      compareGrid.innerHTML = "";
      return;
    }
    const cards = [
      { label: t.metric_tac || "Max Ink (TAC)", val: `${pre.max_tac_pct.toFixed(1)}% → ${post.max_tac_pct.toFixed(1)}%` },
      { label: t.metric_color || "Obj ICC / RGB", val: `${pre.object_icc_count + pre.device_rgb_object_count} → ${post.object_icc_count + post.device_rgb_object_count}` },
      { label: t.metric_trans || "Transparency", val: `${pre.transparency_issue_count} → ${post.transparency_issue_count}` },
      { label: t.metric_fonts || "Unembedded Fonts", val: `${(pre.unembedded_fonts || []).length} → ${(post.unembedded_fonts || []).length}` },
    ];
    compareGrid.innerHTML = cards.map((c) => `
      <div class="compare-card"><span>${esc(c.label)}</span><strong>${esc(c.val)}</strong></div>
    `).join("");
  }

  async function fetchJobStatus(jobId, token, sync = false) {
    const qs = `token=${encodeURIComponent(token)}${sync ? "&sync=1" : ""}`;
    const resp = await fetch(`/api/jobs/${encodeURIComponent(jobId)}?${qs}`);
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || fmt(t.err_load_fallback || "Could not load job ({status})", { status: resp.status }));
    }
    return resp.json();
  }

  function startPolling(jobId, token, syncWhenPending = false) {
    if (pollTimer) return;
    let ticks = 0, busy = false, elapsed = 0;
    const timer = setInterval(async () => {
      if (busy || timer !== pollTimer) return;
      if (++elapsed > 45 && elapsed % 5 !== 0) return;
      busy = true;
      ticks += 1;
      try {
        const updated = await fetchJobStatus(jobId, token, syncWhenPending && ticks % 2 === 0);
        if (timer !== pollTimer) return;
        renderJob(updated, token);
        if (timer !== pollTimer) return;
        if (elapsed >= 45) {
          hide(checkoutPanel);
          loadingSub.textContent = awaitingPaymentConfirm
            ? zh("Confirming payment. Do not pay again. If the delay continues, contact support with your order ID.","仍在核实支付结果，请勿重复付款。如长时间未确认，请凭订单号联系支持。")
            : isZh ? "仍在处理，请勿重复付款。稍后可从最近任务查看进度。" :
            "Still working. Do not pay again. You can return using Recent files.";
        }
      } catch (err) {
        if (timer !== pollTimer) return;
        hide(checkoutPanel);
        loadingSub.textContent = isZh ? "暂时无法刷新状态，正在重试。" : "Could not refresh status. Retrying…";
      } finally { busy = false; }
    }, 2000);
    pollTimer = timer;
  }

  // The picker, drop zone, example and revision flow all enter through this gate.
  function reviewPaper(paper, demo = false) {
    const panel = byId("paper-target").content.firstElementChild.cloneNode(true);
    const target = panel.querySelector("[data-paper]");
    const orientation = panel.querySelector("[data-orientation]");
    const tolerance = panel.querySelector("[data-mm]");
    const status = panel.querySelector("p");
    if (!demo && paperDemo?.open) {
      for (const selector of ["[data-paper]", "[data-orientation]", "[data-mm]"]) {
        panel.querySelector(selector).value = paperDemo.querySelector(selector).value;
      }
    }
    if (demo) status.removeAttribute("role");
    function compare() {
      const [w,h] = target.value.split(",").map(Number);
      const mode = orientation.value;
      const close = (inch,mm) => Math.abs(inch * 25.4 - mm) <= +tolerance.value + 1e-7;
      const failed = [];
      paper.forEach(([x,y],i) => {
        if (mode !== "landscape" && close(x,w) && close(y,h)) return;
        if (mode !== "portrait" && close(x,h) && close(y,w)) return;
        failed.push(i+1);
      });
      status.textContent = target.selectedOptions[0].text + " · " + (paper.length-failed.length) +
        "/" + paper.length + zh(" match"," 页符合") + (failed.length ?
        zh(" · Check pages "," · 请核对第 ") + pageRanges(failed) + zh(""," 页") : "");
      status.classList.toggle("local-warning", failed.length > 0);
      panel.querySelector("a").hidden = !failed.length;
      if (demo) {
        byId("thesis-result").textContent = status.textContent;
        document.querySelectorAll(".paper-leaf").forEach((leaf, i) => {
          leaf.classList.toggle("mismatch", failed.includes(i+1));
        });
      }
    }
    panel.onchange = compare;
    compare();
    return panel;
  }

  const paperDemo = document.querySelector(".paper-demo");
  if (paperDemo) {
    const a4 = [210/25.4,297/25.4];
    const panel = reviewPaper([a4,[a4[1],a4[0]],[8.5,11]], true);
    const choose = document.createElement("button");
    choose.type = "button";
    choose.className = "btn-primary";
    choose.textContent = zh("Check my PDF with these settings","按此设置检查我的 PDF");
    choose.onclick = () => fileInput.click();
    paperDemo.append(panel, choose);
  }

  function compareCanvaBook(result, offer, {count, first, mixed, rotated, cropped}) {
    const box = byId("cb-template").content.firstElementChild.cloneNode(true);
    result.append(box);
    const type = byId("cb-part"), bleed = byId("cb-bleed"), summary = byId("cb-result");
    const dimensions = [byId("cb-width"), byId("cb-height")];
    type.value = count === 1 ? "cover" : "interior";
    function compare() {
      const cover = type.value === "cover";
      const invalidCover = cover && count !== 1;
      byId("cb-fields").hidden = offer.hidden = invalidCover;
      byId("cb-edges").hidden = cover;
      byId("cb-help").textContent = cover
        ? zh("Optional · Enter the full PDF dimensions from your cover template, including all surrounding space.", "可选 · 输入封面模板的整张 PDF 尺寸，包含模板四周留白。")
        : zh("Optional · Enter the finished trim size of a single page, without bleed.", "可选 · 输入单页裁切后的成品尺寸，不含出血。");
      summary.className = "local-warning";
      if (invalidCover) {
        summary.textContent = zh("Export the whole cover as one page, separate from the interior.", "请将完整封面单独导出为一页，与内页分开。");
        return;
      }
      if (mixed.length || cropped.length || rotated.length) {
        summary.textContent = zh("Review the page warnings above before comparing dimensions.", "页面有尺寸、裁切或旋转提示，请先核对后再比较。");
        return;
      }
      const target = dimensions.map(el => el.valueAsNumber);
      if (!dimensions.every(el => el.validity.valid && Number.isFinite(el.valueAsNumber))) {
        summary.textContent = dimensions.every(el => !el.value && el.validity.valid) ? "" :
          zh("Enter a positive width and height in inches.", "请输入有效的宽度和高度，单位为英寸。");
        return;
      }
      if (!cover && bleed.checked) {
        target[0] += 0.125;
        target[1] += 0.25;
      }
      const match = target.every((v,i) => Math.abs(v - first[i]) < 0.001);
      summary.className = match ? "interior-comparison" : "local-warning";
      summary.textContent = zh("Target ", "目标 ") + target.map(v => +v.toFixed(4)).join(" × ") + " in · " +
        (match ? zh("Page 1 matches. Check the artwork and margins separately.", "第 1 页尺寸一致，仍需另行核对图案和边距。")
               : zh("Page 1 differs. Check the canvas size and bleed in Canva before conversion.", "第 1 页尺寸不同。转换前请在 Canva 核对画布和出血。"));
    }
    type.onchange = () => {
      for (const el of dimensions) el.value = "";
      bleed.checked = false;
      compare();
    };
    for (const el of [...dimensions, bleed]) el.oninput = compare;
    compare();
  }

  function handleFile(file, baseline = null) {
    if (!file) return;
    const dialog = byId("local-check");
    if (!dialog || dialog.open || dialog.onclose) return;
    fileInput.value = "";
    clearPendingCover();
    coverCheck?.();
    record("file_selected");
    if (!dialog.showModal) {
      (baseline ? layout.uploadError : showError)(zh("Use a current browser for local checks. Nothing was uploaded.", "请用新版浏览器进行本机检查。文件未上传。"));
      return;
    }
    const result = byId("local-result"), offer = byId("local-offer"), upload = byId("local-upload");
    if (byId("purpose-picker")) byId("purpose-picker").hidden = true;
    const offerCopy = byId("local-offer-copy");
    const retry = byId("local-retry");
    retry.hidden = true;
    byId("local-heading").textContent = file.name;
    offer.hidden = true;
    result.textContent = zh("Reading page sizes on this device…", "正在本机读取页面尺寸…");
    let worker, timer, confirmed = false, canKeepCover = false;
    function stop() {
      clearTimeout(timer);
      worker?.terminate();
      worker = null;
    }
    const dismiss = () => dialog.close();
    byId("local-close").onclick = dismiss;
    window.addEventListener("pagehide", dismiss);
    upload.onclick = () => {
      if (offer.hidden || !dialog.open || confirmed) return;
      confirmed = true;
      record("upload_confirmed");
      dialog.close();
    };
    dialog.onclose = () => {
      stop();
      window.removeEventListener("pagehide", dismiss);
      byId("local-close").onclick = retry.onclick = upload.onclick = dialog.onclose = null;
      byId("local-heading").textContent = "";
      const printPurpose = byId("cb-part")?.value ||
        (byId("purpose-picker")?.hidden === false ? byId("local-purpose").value : "");
      result.replaceChildren();
      offer.hidden = true;
      if (!confirmed) {
        if (canKeepCover && coverCheck && !baseline) {
          pendingCoverFile = file;
          syncCoverNext();
        }
        return;
      }
      clearPendingCover();
      if (currentJob?.status === "demo") resetToUpload();
      uploadFile(file, baseline, printPurpose);
    };
    dialog.showModal();
    dialog.scrollTop = 0;

    function display(data) {
      stop();
      if (!dialog.open) return;
      const {count, first, error, mixed, rotated, cropped, oversized} = data;
      result.replaceChildren();
      function line(text, type = "") {
        const p = document.createElement("p");
        p.textContent = text;
        p.className = type;
        result.append(p);
      }
      const reason = error || (oversized.length ? "oversized" : undefined);
      record(reason ? "local_failed" : "local_checked", null, null, reason);
      retry.hidden = !["unavailable","timeout","unreadable"].includes(error);
      if (error) {
        const messages = {
          size: fmt(t.err_size_tpl, {mb:(file.size / 1048576).toFixed(1), max:cfg.maxUploadMb}),
          pages: zh(count + " pages. Export up to " + cfg.maxPages + " pages at a time.", "共 " + count + " 页。请分段导出，每份最多 " + cfg.maxPages + " 页。"),
          locked: zh("This PDF is encrypted. Export an unprotected copy first.", "此 PDF 已加密，请先导出无密码保护的副本。"),
          invalid: zh("No readable PDF pages. Export a new PDF and try again.", "未找到可读的 PDF 页面，请重新导出。"),
          unreadable: zh("Couldn’t read this PDF locally. Try exporting a new, unprotected PDF.", "本机无法读取这份 PDF，请重新导出无密码保护的副本。"),
          timeout: zh("The local check took too long. Retry here or choose the server check below.", "本机检查超时。可在本机重试，也可自行选择下方的服务器检查。"),
          unavailable: zh("Local check unavailable. Retry here or choose the server check below.", "本机预检暂不可用。可在本机重试，也可自行选择下方的服务器检查。")
        };
        line(messages[error], "local-warning");
        offer.hidden = !["unavailable","timeout"].includes(error);
        return;
      }
      const inches = first.map(v => +v.toFixed(3)).join(" × ");
      const mm = first.map(v => +(v * 25.4).toFixed(2)).join(" × ");
      line(zh(count + (count === 1 ? " page" : " pages"), count + " 页") + " · " +
        (file.size < 1048576 ? Math.ceil(file.size / 1024) + " KB" : (file.size / 1048576).toFixed(1) + " MB"));
      line(inches + " in", "local-dimensions");
      line(mm + " mm · " + zh("Page 1 MediaBox, before rotation", "第 1 页原始纸张尺寸，未应用旋转"));
      if (printTool === "size" && data.groups?.length) {
        const section = document.createElement("div");
        section.className = "paper-groups";
        if (data.paper?.length) result.prepend(reviewPaper(data.paper));
        for (const {size, pages} of data.groups) {
          const row = document.createElement("div");
          const title = document.createElement("strong");
          title.textContent = paperName(size) + zh(pages.length === 1 ? " · Page " : " · Pages ", " · 页码 ") + pageRanges(pages);
          row.append(title);
          for (const [scale, unit] of [[25.4,"mm"], [1,"in"], [72,"pt"]]) {
            const dim = document.createElement("span");
            dim.textContent = size.map(v => +(v*scale).toFixed(3)).join(" × ") + " " + unit;
            row.append(dim);
          }
          section.append(row);
        }
        result.append(section);
      }
      const pages = list => printTool === "size" ? pageRanges(list) : list.slice(0,8).join(", ") + (list.length > 8 ? "…" : "");
      if (mixed.length) line(zh("Size differs from page 1. Check pages ", "与第 1 页尺寸不同，请核对页码 ") + pages(mixed), "local-warning");
      else if (count > 1) line(zh("All pages have the same MediaBox size.", "所有页面的原始纸张尺寸一致。"));
      if (rotated.length) line(zh("Rotation set on pages ", "以下页面设置了旋转 ") + pages(rotated), "local-warning");
      if (cropped.length) line(zh("CropBox differs from MediaBox on pages ", "以下页面的可见范围与纸张范围不同 ") + pages(cropped), "local-warning");
      if (interiorBleed) {
        const size = interiorSize();
        const match = size.every((n, i) => Math.abs(n - first[i]) < 0.001);
        const hint = rotated.length || cropped.length
          ? zh("Check page rotation and cropping before comparing.", "请先核对页面旋转和裁切设置。")
          : match ? zh("Page 1 size matches. Check artwork and margins separately.", "第 1 页尺寸一致，请另外核对图案和页边距。")
                  : zh("Page 1 differs. Check your trim and bleed settings.", "第 1 页尺寸不符，请检查开本和出血设置。");
        line("KDP · " + size.join(" × ") + " in · " + hint, "interior-comparison");
      }
      if (luluSize) line("Lulu · " + updateLuluSize(first));
      if (coverCheck && !baseline) {
        line("KDP · " + coverCheck({count, first, cropped, rotated}), "cover-comparison");
        const kdpState = coverCheck.state?.() || "empty";
        if (kdpState === "no_target" || kdpState === "match" || kdpState === "mismatch" || kdpState === "multipage") {
          record("local_kdp_" + kdpState);
        }
        if (offerCopy) offerCopy.textContent = kdpOfferCopy(kdpState, false);
      }
      if (oversized.length) {
        line(zh("Over InkCap’s page limit (", "以下页面超过 InkCap 尺寸上限（") + cfg.maxSide + " in / " + cfg.maxArea + " in²" + zh(") on pages ", "），页码 ") + pages(oversized), "local-warning");
        return;
      }
      canKeepCover = Boolean(coverCheck && !baseline);
      offer.hidden = false;
      offerPurpose(count, baseline);
      if (!baseline && byId("cb-template")) compareCanvaBook(result, offer, data);
    }
    if (file.size > cfg.maxUploadMb * 1048576) {
      record("file_too_large");
      display({error:"size"});
      return;
    }
    function checkLocal() {
      if (worker || !dialog.open || confirmed) return;
      offer.hidden = retry.hidden = true;
      result.textContent = zh("Reading page sizes on this device…", "正在本机读取页面尺寸…");
      try {
        const active = worker = new Worker("/static/local-check.js?v=academic1");
        const finish = data => {
          if (worker === active && dialog.open && !confirmed) display(data);
        };
        timer = setTimeout(() => finish({error:"timeout"}), 15000);
        active.onerror = () => finish({error:"unavailable"});
        active.onmessage = event => finish(event.data);
        active.postMessage({file, groupSizes:printTool === "size", maxPages:cfg.maxPages, maxSide:cfg.maxSide, maxArea:cfg.maxArea});
      } catch {
        display({error:"unavailable"});
      }
    }
    retry.onclick = checkLocal;
    checkLocal();
  }

  async function uploadFile(file, baseline, printPurpose) {
    hide(uploadPanel);
    hide(recoveryArea);
    hide(errorPanel);
    hide(reportPanel);
    loadingTitle.textContent = t.loading_inspect_title || "Inspecting PDF with Ghostscript & pikepdf…";
    loadingSub.textContent = t.loading_inspect_sub || "Measuring exact CMYK Total Ink Coverage, color spaces, transparency, and bleed boxes.";
    show(loadingPanel);

    const form = new FormData();
    const notice = baseline ? currentJob.notice : readNotice();
    form.append("file", file);
    if (printTool === "cmyk") form.append("color_scan", "true");
    const grayInterior = printPurpose === "gray";
    const preset = grayInterior ? "no_bleed_gray" : "no_bleed_cmyk";
    form.append("preset", printPurpose && !notice ? preset : cfg.defaultPreset || "ingramspark_cover");
    form.append("touch", JSON.stringify(firstTouch()));
    if (viewedSample) form.append("after_sample", viewedSample);
    if (baseline) form.append("revision_of", currentJob.job_id);
    else if (notice && noticeMode.value === "notice" && !noticeUpload.classList.contains("hidden")) {
      form.append("after_notice", "true");
    }

    let failureStage = "upload_network_error";
    const slowUpload = setTimeout(() => {
      loadingSub.textContent = zh("Upload or inspection is still in progress. Keep this tab open. You don't need to submit again.",
        "仍在上传或检测中。请保持此页面打开，无需重复提交。");
    }, 15000);
    try {
      const headers = baseline ? {"X-Job-Token":currentToken} : {};
      const resp = await fetch("/api/inspect", { method: "POST", headers, body: form });
      failureStage = resp.ok ? "upload_response_error" : "upload_http_error";
      const data = resp.ok ? await resp.json() : await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(data.detail || fmt(t.err_inspect_fallback || "Inspection failed (HTTP {status})", { status: resp.status }));
      }
      viewedSample = "";
      // Local only. Never include notice text in the upload or saved job settings.
      if (notice) data.notice = notice;
      else if (printPurpose) data.printPurpose = grayInterior ? "interior" : printPurpose;
      clearNotice();
      renderJob(data, data.token, baseline);
    } catch (err) {
      record(failureStage);
      if (baseline) {
        hide(loadingPanel);
        show(reportPanel);
        layout.uploadError(err.message);
        return;
      }
      show(uploadPanel);
      show(recoveryArea);
      showError(err.message);
    } finally {
      clearTimeout(slowUpload);
    }
  }

  uploadPanel.addEventListener("click", event => {
    if (event.target !== fileInput) fileInput.click();
  });
  uploadPanel.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
  });
  fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];
    if (!file) return;
    handleFile(file);
  });
  uploadPanel.addEventListener("dragover", (e) => { e.preventDefault(); uploadPanel.classList.add("drag-over"); });
  uploadPanel.addEventListener("dragleave", () => uploadPanel.classList.remove("drag-over"));
  uploadPanel.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadPanel.classList.remove("drag-over");
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      record("file_dropped");
      handleFile(e.dataTransfer.files[0]);
    }
  });

  for (const button of document.querySelectorAll("#demo-choose, #demo-upload")) {
    button.addEventListener("click", () => fileInput.click());
  }
  byId("demo-return").addEventListener("click", () => {
    resetToUpload();
    uploadPanel.focus({preventScroll:true});
  });
  // Keep the native reload link available until the picker and drop handlers work.
  const controls = byId("tool-controls");
  if (controls) {
    controls.hidden = false;
    byId("tool-startup").hidden = true;
  }
  if (view) record("script_ready");
  if (btnNewFile) btnNewFile.addEventListener("click", resetToUpload);
  byId("dpi-recheck").addEventListener("click", () => {
    resetToUpload();
    uploadPanel.focus({preventScroll:true});
  });
  if (btnRetryUpload) btnRetryUpload.addEventListener("click", resetToUpload);

  if (recentJobsList) {
    recentJobsList.addEventListener("click", async (e) => {
      const btn = e.target.closest(".recent-chip");
      if (!btn) return;
      const jid = btn.getAttribute("data-job");
      const tok = btn.getAttribute("data-token");
      if (!jid || !tok) return;
      hide(uploadPanel);
      hide(recoveryArea);
      hide(errorPanel);
      loadingTitle.textContent = t.loading_report_title || "Loading your preflight report…";
      loadingSub.textContent = "";
      show(loadingPanel);
      try {
        const job = await fetchJobStatus(jid, tok);
        renderJob(job, tok);
      } catch (err) {
        show(uploadPanel);
        show(recoveryArea);
        showError(err.message);
      }
    });
  }

  if (recoverForm && recoverInput && recoverBtn) {
    recoverForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const ref = (recoverInput.value || "").trim();
      hide(recoverMsg);
      if (ref.length < 6) {
        recoverMsg.textContent = t.recover_empty || "Please paste your Creem Order ID (e.g. ord_...).";
        show(recoverMsg);
        return;
      }
      recoverBtn.disabled = true;
      recoverBtn.textContent = t.recover_loading || "Looking up order…";
      try {
        const resp = await fetch("/api/recover", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ order_ref: ref }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          throw new Error(resp.status === 404 ? (t.recover_not_found || data.detail) : (data.detail || `HTTP ${resp.status}`));
        }
        renderJob(data, data.token);
      } catch (err) {
        recoverMsg.textContent = translateIssue(err.message);
        show(recoverMsg);
      } finally {
        recoverBtn.disabled = false;
        recoverBtn.textContent = t.recover_btn || "Recover download";
      }
    });
  }

  renderRecentJobs();

  const LICENSE_STORAGE_KEY = "inkcap_license_key_v1";
  const licActiveBar = byId("license-active-bar");
  const licTierPill = byId("license-tier-pill");
  const licBalanceText = byId("license-balance-text");
  const btnLicenseUnlock = byId("btn-license-unlock");
  const btnLicenseChange = byId("btn-license-change");
  const licDrawer = byId("license-drawer");
  const licKeyInput = byId("license-key-input");
  const btnLicenseApply = byId("btn-license-apply");
  const licMsg = byId("license-msg");
  const originalLicenseText = btnLicenseUnlock?.textContent.trim() || zh("Fix with 1 License Credit ($0)", "使用 1 次授权额度转换 ($0)");
  let activeLicense = null;
  let lastCanLicenseUnlock = false;

  function showLicMsg(text, ok = false) {
    if (!licMsg) return;
    licMsg.textContent = text;
    licMsg.classList.toggle("is-ok", ok);
    show(licMsg);
  }
  function hideLicMsg() {
    if (!licMsg) return;
    licMsg.textContent = "";
    hide(licMsg);
  }
  function updateLicenseButtonState(canUnlock) {
    lastCanLicenseUnlock = Boolean(canUnlock);
    if (!btnLicenseUnlock) return;
    const hasCredits = Boolean(activeLicense && activeLicense.status === "active" && activeLicense.remaining_this_month > 0);
    btnLicenseUnlock.disabled = !(lastCanLicenseUnlock && hasCredits);
  }
  function renderLicenseWidget(lic) {
    activeLicense = (lic && lic.status === "active") ? lic : null;
    if (!licActiveBar || !licDrawer) return;
    if (!activeLicense) {
      hide(licActiveBar);
      hide(licDrawer);
      updateLicenseButtonState(lastCanLicenseUnlock);
      return;
    }
    licTierPill.textContent = activeLicense.stacked_codes > 1
      ? `${activeLicense.tier_label || activeLicense.tier} (${activeLicense.stacked_codes}x)`
      : (activeLicense.tier_label || activeLicense.tier);
    licBalanceText.textContent = activeLicense.remaining_this_month > 0
      ? zh(`${activeLicense.remaining_this_month} / ${activeLicense.monthly_limit} fixes left this month (resets ${activeLicense.resets_on})`,
           `本月剩余 ${activeLicense.remaining_this_month} / ${activeLicense.monthly_limit} 次（${activeLicense.resets_on} 重置）`)
      : zh(`Monthly limit reached (0 / ${activeLicense.monthly_limit}). Resets ${activeLicense.resets_on} UTC.`,
           `本月额度已用完（0 / ${activeLicense.monthly_limit}），将于 ${activeLicense.resets_on} UTC 重置。`);
    show(licActiveBar);
    hide(licDrawer);
    updateLicenseButtonState(lastCanLicenseUnlock);
  }

  async function lookupLicense(code, { silent = false } = {}) {
    const cleaned = (code || "").trim();
    if (!cleaned) return null;
    try {
      const resp = await fetch(`/api/licenses/status?code=${encodeURIComponent(cleaned)}`);
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || !data.license) {
        if (!silent) showLicMsg(data.detail || zh("License code not found.", "未找到该授权码。"));
        return null;
      }
      const lic = data.license;
      if (lic.status === "unused") {
        if (!silent) showLicMsg(zh("New activations are closed.", "新码激活已关闭。"));
        return null;
      }
      if (lic.status === "revoked") {
        try { localStorage.removeItem(LICENSE_STORAGE_KEY); } catch (_) {}
        renderLicenseWidget(null);
        if (!silent) showLicMsg(zh("This license code has been revoked.", "该授权码已作废。"));
        return null;
      }
      try { localStorage.setItem(LICENSE_STORAGE_KEY, lic.code); } catch (_) {}
      hideLicMsg();
      renderLicenseWidget(lic);
      return lic;
    } catch (err) {
      if (!silent) showLicMsg(err.message);
      return null;
    }
  }

  if (licActiveBar) {
    let savedLic = "";
    try { savedLic = localStorage.getItem(LICENSE_STORAGE_KEY) || ""; } catch (_) {}
    if (savedLic) lookupLicense(savedLic, { silent: true });
  }

  btnLicenseApply?.addEventListener("click", async () => {
    hideLicMsg();
    const val = (licKeyInput?.value || "").trim();
    if (!val) {
      showLicMsg(zh("Please paste your active license code.", "请先粘贴已激活的授权码。"));
      return;
    }
    btnLicenseApply.disabled = true;
    try {
      await lookupLicense(val, { silent: false });
    } finally {
      btnLicenseApply.disabled = false;
    }
  });

  btnLicenseChange?.addEventListener("click", () => {
    try { localStorage.removeItem(LICENSE_STORAGE_KEY); } catch (_) {}
    if (licKeyInput) licKeyInput.value = "";
    hideLicMsg();
    renderLicenseWidget(null);
    if (licDrawer) {
      show(licDrawer);
      licDrawer.open = true;
    }
    licKeyInput?.focus();
  });

  btnLicenseUnlock?.addEventListener("click", async () => {
    if (!currentJob || !currentToken || currentJob.paid_at || !activeLicense || btnLicenseUnlock.disabled) return;
    output.disabled = platform.disabled = optional.disabled = dpiConsent.disabled = consent.disabled = layoutConsent.disabled = true;
    byId("layout-panel").inert = true;
    previewButton.disabled = btnNewFile.disabled = byId("dpi-recheck").disabled = true;
    btnCheckout.disabled = btnLicenseUnlock.disabled = true;
    btnLicenseUnlock.textContent = zh("Unlocking with License Credit…", "正在使用授权额度解锁…");
    hide(errorPanel);
    hideLicMsg();
    try {
      const resp = await fetch(`/api/jobs/${encodeURIComponent(currentJob.job_id)}/unlock-with-license?token=${encodeURIComponent(currentToken)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          license_code: activeLicense.code,
          preset: selectedPreset(),
          platform: platform.value,
          confirmed: consent.checked,
          acknowledged_low_dpi: dpiConsent.checked,
          optional_conversion: optional.checked,
          layout_id: layout.review?.id,
          acknowledged_layout: layoutConsent.checked,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.detail || `License unlock error (HTTP ${resp.status})`);
      if (data.license) renderLicenseWidget(data.license);
      btnLicenseUnlock.textContent = originalLicenseText;
      if (data.job) {
        saveRecentJob(data.job.job_id, currentToken);
        renderJob(data.job, currentToken);
      }
    } catch (err) {
      byId("layout-panel").inert = false;
      output.disabled = optional.disabled = consent.disabled = btnNewFile.disabled = byId("dpi-recheck").disabled = false;
      guidance();
      btnLicenseUnlock.textContent = originalLicenseText;
      showLicMsg(err.message);
    }
  });

  btnDownload?.addEventListener("click", () => record("download_clicked", currentJob, currentToken));

  if (btnCheckout) {
    btnCheckout.addEventListener("click", async () => {
      if (!currentJob || !currentToken || currentJob.paid_at || btnCheckout.disabled) return;
      output.disabled = platform.disabled = optional.disabled = dpiConsent.disabled = consent.disabled = layoutConsent.disabled = true;
      byId("layout-panel").inert = true;
      previewButton.disabled = btnNewFile.disabled = byId("dpi-recheck").disabled = true;
      record("checkout_clicked", currentJob, currentToken);
      btnCheckout.disabled = true;
      btnCheckout.textContent = t.btn_creating_checkout || "Creating secure Creem checkout…";
      hide(errorPanel);
      try {
        const resp = await fetch(`/api/jobs/${encodeURIComponent(currentJob.job_id)}/checkout?token=${encodeURIComponent(currentToken)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preset: selectedPreset(), platform: platform.value,
            confirmed: consent.checked, acknowledged_low_dpi: dpiConsent.checked, optional_conversion: optional.checked,
            layout_id: layout.review?.id, acknowledged_layout: layoutConsent.checked }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(data.detail || fmt(t.err_checkout_fallback || "Checkout error (HTTP {status})", { status: resp.status }));
        if (data.download_url) {
          window.location.href = data.download_url;
          return;
        }
        window.location.href = data.checkout_url;
      } catch (err) {
        byId("layout-panel").inert = false;
        output.disabled = optional.disabled = consent.disabled = btnNewFile.disabled = byId("dpi-recheck").disabled = false;
        guidance();
        btnCheckout.textContent = currentJob?.status === "checkout_pending" ? zh("Resume existing checkout","继续原结算") : originalCheckoutText;
        showError(err.message);
      }
    });
  }

  // Resume flow when returning from Creem success_url (?job=...&token=...&paid=1)
  (async function resumeFromUrl() {
    const params = new URLSearchParams(window.location.search);
    const jobId = params.get("job");
    const token = params.get("token");
    const paidFlag = params.get("paid");
    if (!jobId || !token) return;
    hide(uploadPanel);
    hide(recoveryArea);
    loadingTitle.textContent = paidFlag
      ? (t.loading_verify_title || "Verifying payment & preparing your fixed PDF…")
      : (t.loading_report_title || "Loading your preflight report…");
    loadingSub.textContent = t.loading_verify_sub || "Waiting for Creem confirmation (usually 2–5 seconds).";
    show(loadingPanel);
    try {
      if (paidFlag) awaitingPaymentConfirm = true;
      if (paidFlag) saveRecentJob(jobId, token);
      const job = await fetchJobStatus(jobId, token);
      renderJob(job, token);
      // Scrub private access token from browser URL bar / history once loaded
      const keepLang = params.get("lang");
      const cleanUrl = keepLang ? `${window.location.pathname}?lang=${encodeURIComponent(keepLang)}` : window.location.pathname;
      window.history.replaceState({}, "", cleanUrl);
    } catch (err) {
      awaitingPaymentConfirm = false;
      show(uploadPanel);
      show(recoveryArea);
      showError(err.message);
    }
  })();
})();

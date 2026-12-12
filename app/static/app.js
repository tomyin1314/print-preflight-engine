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
  const alreadyPassedNote = document.getElementById("already-passed-note");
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

  if (!uploadPanel || !fileInput) return;

  // First arrival in this tab. Never persist URLs, job tokens or referrer strings.
  function firstTouch() {
    const now = Date.now();
    try {
      const key = "inkcap_touch";
      const saved = JSON.parse(sessionStorage.getItem(key) || "null");
      if (saved?.until > now && (saved.touch?.campaign === "qa") === (cfg.touch?.campaign === "qa")) return saved.touch;
      sessionStorage.setItem(key, JSON.stringify({ touch: cfg.touch, until: now + 86400000 }));
    } catch { /* Storage is optional. Use the current page when unavailable. */ }
    return cfg.touch;
  }
  firstTouch();

  function record(event, job, token) {
    const headers = {"Content-Type":"application/json"};
    if (token) headers["X-Job-Token"] = token;
    const payload = job ? {event, job_id:job.job_id} : {event, touch:JSON.stringify(firstTouch())};
    fetch("/api/events", {method:"POST", headers, keepalive:true, body:JSON.stringify(payload)}).catch(()=>{});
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
      return `检测到 ${m[1]} 处对象级 /ICCBased 色彩配置文件（IngramSpark 会直接拒稿）。`;
    }
    if ((m = s.match(/^Found (\d+) RGB\/CalRGB\/Lab color usage\(s\)/))) {
      return `检测到 ${m[1]} 处 RGB / CalRGB / Lab 色彩对象（印刷版必须为纯 DeviceCMYK 或 DeviceGray）。`;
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

  function selectedPreset() {
    const checked = document.querySelector('input[name="preset"]:checked');
    return checked ? checked.value : (cfg.defaultPreset || "ingramspark_cover");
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
  function saveRecentJob(jobId, token, filename) {
    try {
      const list = loadRecentJobs().filter((x) => x.jobId !== jobId);
      list.unshift({ jobId, token, confirming: awaitingPaymentConfirm, filename: filename || "manuscript.pdf", ts: Date.now() });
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
  let previewSequence = 0;
  function clearPreview() {
    previewSequence++;
    comparison.replaceChildren();
    hide(comparison);
    previewStatus.textContent = "";
    previewButton.disabled = false;
  }
  function renderGuide(pre) {
    const pages = pre.tac_pages || [];
    const names = {
      TrimBox: zh("Missing trim box", "缺少裁切框"), BleedBox: zh("Missing bleed box", "缺少出血框"),
      ink: zh("Ink over 240%", "墨量超过 240%"), DPI: zh("Low resolution · check original", "分辨率不足，请检查原图"),
      RGB: "RGB", ICC: "ICC", transparency: zh("Transparency", "透明效果")
    };
    if (!pages.length) { hide(pageList); return; }
    const problem = pages.filter(row => row.flags?.length);
    const rows = problem.map(row => '<li><b>' + zh('Page ', '页码 ') + row.page +
      '</b><span>' + row.flags.map(k=>esc(names[k] || k)).join(' · ') + '</span><strong>' +
      row.max_tac_pct.toFixed(1) + '%</strong></li>').join('');
    pageList.innerHTML = '<summary>' + zh('Ink scan · ', '墨量检测 · ') + pages.length + '/' + pre.page_count +
      zh(' pages at 100 DPI · ', ' 页，100 DPI · ') + problem.length +
      zh(problem.length===1?' flagged page':' flagged pages', ' 页有提示') + '</summary>' +
      '<p>' + zh("Page findings and peak ink. Shared resources and document-wide issues may only appear in the summary.",
      "逐页列出问题与峰值墨量。共享资源和文档级问题请同时查看汇总。") + '</p><ul>' + rows + '</ul>';
    pageList.open = problem.length > 0 && problem.length <= 4;
    show(pageList);
  }
  function showComparison(data, pre) {
    const ink = pre.tac_pages?.find(r=>r.page===data.page)?.max_tac_pct;
    const view = (title,src,metric) => '<figure><img alt="'+title+'" src="'+esc(src)+'"><figcaption>'+title+
      ' · '+ (metric == null ? '—' : metric.toFixed(1)+'% TAC') + '</figcaption></figure>';
    comparison.innerHTML = '<h3>'+zh('Preview · Page ', '修复预览 · 页码 ')+data.page+'</h3><div class="proof-grid">'+
      view(zh('Original','原始效果'),data.before,ink)+view(zh('Corrected','修复效果'),data.after,data.after_tac)+
      '</div><p>'+zh("Output size", "输出尺寸")+' '+data.size.join(' × ')+' in · '+
      zh("Single page only. Screen colours are approximate. Check the original artwork before printing.",
         "仅展示所选样页，屏幕颜色仅供参考。送印前请核对原稿。")+'</p>';
    if (!data.passed) previewStatus.textContent = zh('Preview failed checks. Contact support before paying.', '预览未通过检查，付款前请先联系支持。');
    show(comparison);
  }
  demoButton.addEventListener("click",async () => {
    hide(errorPanel); hide(uploadPanel); hide(recoveryArea); show(loadingPanel);
    loadingTitle.textContent = zh("Checking the two-page sample…","正在检查两页示例…");
    loadingSub.textContent = zh("No upload or payment required.","无需上传或付款。");
    try {
      const resp=await fetch("/api/sample");
      if (!resp.ok) throw new Error();
      renderJob(await resp.json(), null);
      record("sample_viewed");
    } catch (_) {
      show(uploadPanel); show(recoveryArea);
      showError(zh("Sample unavailable. Please try later.", "示例暂时不可用，请稍后重试。"));
    }
  });
  previewButton.addEventListener("click", async () => {
    if (currentJob?.status !== "inspected" || previewButton.disabled) return;
    clearPreview();
    const seq = previewSequence;
    previewButton.disabled = true;
    previewStatus.textContent = zh("Rendering one problem page…","正在生成单页预览…");
    try {
      const res = await fetch("/api/jobs/"+currentJob.job_id+"/preview",{
        method:"POST", headers:{"Content-Type":"application/json","X-Job-Token":currentToken},
        body:JSON.stringify({preset:selectedPreset()})});
      if (!res.ok) throw new Error();
      const data = await res.json();
      if (seq !== previewSequence) return;
      previewStatus.textContent = "";
      showComparison(data,currentJob.pre_inspect);
    } catch (_) {
      if (seq === previewSequence) previewStatus.textContent = zh("Preview unavailable. Try later or ask support.","预览暂不可用，请稍后重试或联系支持。");
    } finally { if(seq===previewSequence) previewButton.disabled=false; }
  });
  function explainPreset() {
    const el = document.getElementById('preset-hint');
    const pre = currentJob?.pre_inspect;
    const selected = selectedPreset();
    const trim = pre?.first_page_trimbox_in;
    const media = pre?.first_page_mediabox_in;
    const kdp = selected.startsWith("kdp_");
    const size = selected==="no_bleed_cmyk" ? media : (trim || media);
    if (!size) { el.textContent=""; return; }
    const dims = selected==="no_bleed_cmyk" ? size :
      [+(size[0]+(kdp ? 0.125 : 0.25)).toFixed(3), +(size[1]+.25).toFixed(3)];
    el.textContent = (selected==="ingramspark_cover" ? zh("Four-sided cover bleed. ","封面四边出血。") :
      kdp ? zh("Interior · alternating outside bleed, no spine bleed. ","内页交替外侧出血，书脊侧不留出血。") :
      zh("Keep existing dimensions. ","保持原有尺寸。")) + zh("Page 1 target ≈ ","第 1 页目标尺寸约 ")+dims.join(" × ")+" in";
  }
  document.querySelectorAll('input[name="preset"]').forEach(el=>el.addEventListener('change',()=>{clearPreview();explainPreset();}));

  function resetToUpload() {
    clearPreview();
    hide(waitBack);
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    currentJob = null;
    currentToken = null;
    awaitingPaymentConfirm = false;
    fileInput.value = "";
    hide(loadingPanel);
    hide(errorPanel);
    hide(reportPanel);
    hide(readyPanel);
    hide(paidFailedPanel);
    hide(unfixablePanel);
    hide(alreadyPassedNote);
    show(uploadPanel);
    show(recoveryArea);
    renderRecentJobs();
    if (window.location.search) {
      const keepLang = new URLSearchParams(window.location.search).get("lang");
      const nextUrl = keepLang ? `${window.location.pathname}?lang=${encodeURIComponent(keepLang)}` : window.location.pathname;
      window.history.replaceState({}, "", nextUrl);
    }
  }

  function renderMetrics(pre) {
    const tacBad = pre.max_tac_pct > 240.0;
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

  function renderJob(job, token) {
    const newReport = job.job_id && job.job_id !== currentJob?.job_id;
    currentJob = job;
    currentToken = token;
    hide(uploadPanel);
    hide(recoveryArea);
    hide(errorPanel);
    if (job.status !== "demo") {
      awaitingPaymentConfirm = job.status === "checkout_pending" && (awaitingPaymentConfirm ||
        loadRecentJobs().some(item => item.jobId === job.job_id && item.confirming));
      saveRecentJob(job.job_id, token, job.filename);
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

    if (pre.passed_strict) {
      verdictBadge.textContent = t.verdict_pass || "PASSES STRICT PDF/X-1a CHECKS";
      verdictBadge.className = "verdict-badge verdict-pass";
      show(alreadyPassedNote);
    } else {
      verdictBadge.textContent = fmt(t.verdict_fail || "LIKELY REJECTED · {n} DEFECT(S) FOUND", {
        n: pre.defect_count,
      });
      verdictBadge.className = "verdict-badge verdict-fail";
      hide(alreadyPassedNote);
    }

    renderMetrics(pre);
    renderGuide(pre);
    clearPreview();
    const demo = job.status === "demo";
    const available = job.status === "inspected" && pre.can_auto_fix;
    document.getElementById("proof-area").classList.toggle("hidden", !demo && !available);
    previewButton.classList.toggle("hidden", !available);

    if (pre.errors && pre.errors.length) {
      defectsList.innerHTML = pre.errors.map((e) => `<li>${esc(translateIssue(e))}</li>`).join("");
      show(defectsBlock);
    } else {
      hide(defectsBlock);
    }

    const warnItems = (pre.warnings || []).map(translateIssue);
    if (pre.low_dpi_images && pre.low_dpi_images.length) {
      pre.low_dpi_images.forEach((img) => {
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

    const presetValue = demo ? selectedPreset() : job.preset;
    for (const input of document.querySelectorAll('input[name="preset"]')) {
      input.disabled = job.status !== "inspected";
    }
    btnCheckout.disabled = Boolean(job.paid_at) || !["inspected", "checkout_pending"].includes(job.status);
    const radio = document.querySelector(`input[name="preset"][value="${presetValue}"]`);
    if (radio) radio.checked = true;
    btnCheckout.textContent = job.status === "checkout_pending" ? zh("Resume existing checkout","继续原结算") : originalCheckoutText;
    explainPreset();

    show(reportPanel);
    if (newReport) record("report_viewed", job, token);

    if (demo) {
      [loadingPanel,checkoutPanel,readyPanel,unfixablePanel,paidFailedPanel].forEach(hide);
      showComparison(job.preview,pre);
      previewStatus.textContent = zh("Sample only · Cover preset. Choose New file to check your PDF.","这是封面预设示例。请选择新文件检查自己的 PDF。");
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
      show(checkoutPanel);
    }
  }

  function renderReady(pre, post, downloadUrl, sourceLowDpi) {
    btnDownload.href = downloadUrl;
    if (readyLowDpiNote && readyLowDpiList) {
      const dpiItems = (sourceLowDpi && sourceLowDpi.length) ? sourceLowDpi : (pre.low_dpi_images || []);
      if (dpiItems.length) {
        readyLowDpiList.innerHTML = dpiItems.map((img) => `<li>${esc(fmt(t.low_dpi_tpl || 'Page {page}: image is {dpi} DPI ({wpx}×{hpx}px at {win}"×{hin}") — below 285 DPI.', {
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

  async function handleFile(file) {
    if (!file) return;
    record("file_selected");
    if (cfg.maxUploadMb && file.size > cfg.maxUploadMb * 1024 * 1024) {
      record("file_too_large");
      showError(fmt(t.err_size_tpl || "File is {mb} MB, over the {max} MB limit.", {
        mb: (file.size / (1024 * 1024)).toFixed(1),
        max: cfg.maxUploadMb,
      }));
      return;
    }
    hide(uploadPanel);
    hide(recoveryArea);
    hide(errorPanel);
    hide(reportPanel);
    loadingTitle.textContent = t.loading_inspect_title || "Inspecting PDF with Ghostscript & pikepdf…";
    loadingSub.textContent = t.loading_inspect_sub || "Measuring exact CMYK Total Ink Coverage, color spaces, transparency, and bleed boxes.";
    show(loadingPanel);

    const form = new FormData();
    form.append("file", file);
    form.append("preset", selectedPreset());
    form.append("touch", JSON.stringify(firstTouch()));

    try {
      const resp = await fetch("/api/inspect", { method: "POST", body: form });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(data.detail || fmt(t.err_inspect_fallback || "Inspection failed (HTTP {status})", { status: resp.status }));
      }
      // Recent files are saved by renderJob when local storage is available.
      renderJob(data, data.token);
    } catch (err) {
      show(uploadPanel);
      show(recoveryArea);
      showError(err.message);
    }
  }

  uploadPanel.addEventListener("click", () => fileInput.click());
  uploadPanel.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
  });
  fileInput.addEventListener("change", () => handleFile(fileInput.files[0]));
  uploadPanel.addEventListener("dragover", (e) => { e.preventDefault(); uploadPanel.classList.add("drag-over"); });
  uploadPanel.addEventListener("dragleave", () => uploadPanel.classList.remove("drag-over"));
  uploadPanel.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadPanel.classList.remove("drag-over");
    if (e.dataTransfer.files && e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
  });

  if (btnNewFile) btnNewFile.addEventListener("click", resetToUpload);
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

  btnDownload?.addEventListener("click", () => record("download_clicked", currentJob, currentToken));

  if (btnCheckout) {
    btnCheckout.addEventListener("click", async () => {
      if (!currentJob || !currentToken || currentJob.paid_at || btnCheckout.disabled) return;
      record("checkout_clicked", currentJob, currentToken);
      btnCheckout.disabled = true;
      btnCheckout.textContent = t.btn_creating_checkout || "Creating secure Creem checkout…";
      hide(errorPanel);
      try {
        const resp = await fetch(`/api/jobs/${encodeURIComponent(currentJob.job_id)}/checkout?token=${encodeURIComponent(currentToken)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preset: selectedPreset() }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(data.detail || fmt(t.err_checkout_fallback || "Checkout error (HTTP {status})", { status: resp.status }));
        if (data.download_url) {
          window.location.href = data.download_url;
          return;
        }
        window.location.href = data.checkout_url;
      } catch (err) {
        btnCheckout.disabled = false;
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

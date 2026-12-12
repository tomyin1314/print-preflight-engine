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

  function record(event, job, token) {
    const headers = {"Content-Type":"application/json"};
    if (token) headers["X-Job-Token"] = token;
    const payload = job ? {event, job_id:job.job_id} : {event, touch:JSON.stringify(firstTouch())};
    fetch("/api/events", {method:"POST", headers, keepalive:true, body:JSON.stringify(payload)}).catch(()=>{});
  }

  if (view) {
    let sent = false, timer;
    function engaged(event) {
      if (sent || document.visibilityState !== "visible" || (event && !event.isTrusted)) return;
      sent = true;
      clearTimeout(timer);
      record("view_engaged");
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
  const pagePlatform = cfg.defaultPreset?.startsWith("kdp_") ? "kdp" :
    (location.pathname.startsWith("/fix-ingramspark-") ? "ingram" : "other");
  let previewFailed = false;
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
  let previewSequence = 0;
  function clearPreview() {
    previewSequence++;
    previewFailed = false;
    previewStatus.dataset.busy = "";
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
    pageList.open = false;
    show(pageList);
  }
  function showComparison(data, pre) {
    const ink = pre.tac_pages?.find(r=>r.page===data.page)?.max_tac_pct;
    const original = zh("Original", "原始效果"), corrected = zh("Converted", "转换效果");
    const metric = value => value == null ? "" : " · " + value.toFixed(1) + "% TAC";
    const sizes = data.original_size ? data.original_size.join(" × ") + " in → " : "";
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
      '<p class="proof-note"></p><p>'+sizes+data.size.join(" × ")+' in · '+
      zh("One page only. Screen colours are approximate.","仅展示所选样页，屏幕颜色仅供参考。")+'</p>';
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
  const example = cfg.defaultPreset?.startsWith("kdp_") ? "interior" :
    /icc-profile|flatten-pdf-transparency|inkcap-vs-printpdfx/.test(location.pathname) ? "colour" : "cover";
  demoButton.addEventListener("click", () => showSample(example));
  document.querySelectorAll("[data-sample]").forEach(button => {
    button.addEventListener("click", () => showSample(button.dataset.sample));
  });
  async function showSample(scenario) {
    hide(errorPanel); hide(uploadPanel); hide(recoveryArea); show(loadingPanel);
    loadingTitle.textContent = zh("Checking the two-page sample…","正在检查两页示例…");
    loadingSub.textContent = zh("No upload or payment required.","无需上传或付款。");
    try {
      const resp=await fetch("/api/sample?scenario="+scenario);
      if (!resp.ok) throw new Error();
      renderJob(await resp.json(), null);
      viewedSample = scenario;
      record("sample_viewed");
    } catch (_) {
      show(uploadPanel); show(recoveryArea);
      showError(zh("Sample unavailable. Please try later.", "示例暂时不可用，请稍后重试。"));
    }
  }
  previewButton.addEventListener("click", async () => {
    if (currentJob?.status !== "inspected" || previewButton.disabled) return;
    clearPreview();
    const seq = previewSequence;
    previewButton.disabled = true;
    previewFailed = true;
    previewStatus.dataset.busy = "yes";
    dpiConsent.checked = consent.checked = false;
    dpiConsent.disabled = consent.disabled = true;
    btnCheckout.disabled = true;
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
      previewFailed = !data.passed;
      guidance();
    } catch (_) {
      if (seq === previewSequence) previewStatus.textContent = zh("Preview unavailable. Retry or contact support before paying.","预览暂不可用，请重试或先联系支持。");
    } finally { if(seq===previewSequence) { previewStatus.dataset.busy = ""; guidance(); } }
  });
  function explainPreset() {
    const pre = currentJob.pre_inspect;
    const keep = edge.value === "keep", cover = part.value === "cover";
    colour.disabled = cover;
    if (cover) colour.value = "cmyk";
    const size = keep ? pre.first_page_mediabox_in : (pre.first_page_trimbox_in || pre.first_page_mediabox_in);
    const dims = size && (keep ? size : [+(size[0]+(cover ? .25 : .125)).toFixed(3), +(size[1]+.25).toFixed(3)]);
    const summary = [part.selectedOptions[0].text, colour.selectedOptions[0].text,
      keep ? zh("Keep size","保持尺寸") : cover ? zh("Four-sided bleed","四边出血") : zh("Outside, top & bottom bleed","外侧及上下出血"),
      dims ? zh("Page 1 ≈ ","第 1 页约 ")+dims.join(" × ")+" in" : zh("Check size in preview","请在预览核对尺寸")].join(" · ");
    const note = cover ? zh("Supply a complete spread with the correct spine width.","请提供书脊宽度正确的完整封面。") :
      zh("Keep size if there is no edge artwork or bleed is already correct.","画面不到边或出血已经正确时，请保持尺寸。");
    byId("preset-hint").textContent = edge.value === "unknown"
      ? zh("Check your printer’s template first. Use bleed for artwork reaching the cut edge.","请先核对印刷模板。画面延伸至裁切边时需要出血。")
      : summary+" · "+note;
    byId("preview-setting").textContent = edge.value === "unknown" ? zh("Choose bleed below to preview.","请先选择出血方式。") : summary;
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
    if (pre.max_tac_pct > 240)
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

  function guidance() {
    const pre = currentJob.pre_inspect;
    const level = pre.guidance[platform.value];
    const labels = {
      clear: zh("No critical issues detected","未发现关键问题"),
      optional: zh("Optional improvements","可选改进"),
      fixable: zh("Fixable issues found","发现可修复的问题"),
      manual: zh("Check your source file","请检查源文件")
    };
    verdictBadge.textContent = labels[level];
    verdictBadge.className = "verdict-badge " + (level==="clear" ? "verdict-pass" :
      level==="manual" ? "verdict-fail" : "verdict-review");
    const details = {
      clear: zh("No purchase needed. Check layout and margins in your printer’s preview.","无需购买。请使用平台预览核对排版和页边距。"),
      manual: zh("Edit the original and export again. No payment needed.","请修改源文件后重新导出，无需付款。"),
      optional: zh("Conversion is optional. These findings alone do not predict rejection.","转换可选。仅凭这些检查结果不能判断平台会拒稿。"),
      fixable: zh("Review the affected pages and try a free preview before deciding.","请核对问题页，免费预览后再决定是否修复。")
    };
    const context = {
      kdp: zh("KDP prefers PDF/X-1a. Other PDFs may also be accepted.","KDP 优先推荐 PDF/X-1a，也可能接受其他 PDF。"),
      ingram: zh("IngramSpark lists PDF/X-1a:2001 and PDF/X-3:2002. InkCap checks the first format only.","IngramSpark 列出 PDF/X-1a:2001 和 PDF/X-3:2002，InkCap 只检查前者。"),
      other: zh("These are InkCap checks. Confirm your printer’s requirements.","这些是 InkCap 的检查结果，请核对印刷方要求。")
    };
    byId("decision").textContent = details[level]+" "+context[platform.value];
    byId("source-warning").classList.toggle("hidden", !pre.low_dpi_count);
    byId("source-warning").textContent = zh("Low-resolution images need sharper originals. Conversion cannot restore detail.","低清图片需要替换原图，格式转换无法恢复细节。");
    const editing = currentJob.status === "inspected";
    const pending = currentJob.status === "checkout_pending";
    const available = editing && ["fixable","optional"].includes(level);
    const demo = currentJob.status === "demo";
    platform.disabled = !editing;
    byId("guidance").classList.toggle("hidden", !editing);
    byId("demo-upload").classList.toggle("hidden", !demo);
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
    byId("optional-line").classList.toggle("hidden", !(available && level === "optional"));
    byId("confirm-line").classList.toggle("hidden", !available);
    const risk = pre.critical_dpi;
    byId("dpi-line").classList.toggle("hidden", !available || !risk);
    byId("dpi-summary").textContent = risk ? zh(
      "I understand that " + risk.count + " low-resolution image(s) may still print blurry. The lowest is " + risk.dpi + " DPI on page " + risk.page + ". This purchase won’t restore detail.",
      "我了解有 " + risk.count + " 处严重低清图片，最低为第 " + risk.page + " 页的 " + risk.dpi + " DPI。付费转换无法恢复细节，印刷仍可能模糊。") : "";
    dpiConsent.disabled = consent.disabled = previewStatus.dataset.busy === "yes";
    const needsChoice = edge.value === "unknown";
    if (editing) {
      explainPreset();
      checkoutPanel.classList.toggle("hidden", !available || (level==="optional" && !optional.checked));
      previewButton.disabled = needsChoice || previewStatus.dataset.busy === "yes";
    }
    btnCheckout.disabled = Boolean(currentJob.paid_at) || !(pending || (available && consent.checked &&
      (!risk || dpiConsent.checked) && !previewFailed && !needsChoice && (level!=="optional" || optional.checked)));
  }

  function initGuidance(job) {
    output.disabled = optional.disabled = consent.disabled = btnNewFile.disabled = false;
    platform.value = pagePlatform;
    part.value = job.preset==="ingramspark_cover" ? "cover" : "interior";
    colour.value = ["kdp_bw_interior","no_bleed_gray"].includes(job.preset) ? "gray" : "cmyk";
    edge.value = job.preset.startsWith("no_bleed") ? "keep" : "add";
    const draft = job.status === "inspected" &&
      loadRecentJobs().find(x => x.jobId === job.job_id && x.token === currentToken)?.draft;
    if (draft && draftFields.every(el => Array.from(el.options).some(opt => opt.value === draft[el.id]))) {
      draftFields.forEach(el => { el.value = draft[el.id]; });
      previewStatus.textContent = zh("Saved settings restored. Review them before checkout.",
        "已恢复本次任务保存的设置，请在结算前重新核对。");
    }
    optional.checked = dpiConsent.checked = consent.checked = false;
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
      optional.checked = dpiConsent.checked = consent.checked = false;
      guidance();
      if (currentJob.status === "inspected")
        saveRecentJob(currentJob.job_id, currentToken, currentJob.filename,
          Object.fromEntries(draftFields.map(field => [field.id, field.value])));
    });
  }
  optional.addEventListener("change", () => { dpiConsent.checked = consent.checked = false; guidance(); });
  dpiConsent.addEventListener("change", guidance);
  consent.addEventListener("change", guidance);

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
    hide(existingOrder);
    show(uploadPanel);
    show(recoveryArea);
    renderRecentJobs();
    uploadPanel.scrollIntoView({block:"center"});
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

    renderFindings(pre);
    renderMetrics(pre);
    renderGuide(pre);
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
    form.append("preset", cfg.defaultPreset || "ingramspark_cover");
    form.append("touch", JSON.stringify(firstTouch()));
    if (viewedSample) form.append("after_sample", viewedSample);

    try {
      const resp = await fetch("/api/inspect", { method: "POST", body: form });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(data.detail || fmt(t.err_inspect_fallback || "Inspection failed (HTTP {status})", { status: resp.status }));
      }
      viewedSample = "";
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

  byId("demo-upload").addEventListener("click", () => {
    resetToUpload();
    uploadPanel.focus();
    fileInput.click();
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
      output.disabled = platform.disabled = optional.disabled = dpiConsent.disabled = consent.disabled = true;
      previewButton.disabled = btnNewFile.disabled = true;
      record("checkout_clicked", currentJob, currentToken);
      btnCheckout.disabled = true;
      btnCheckout.textContent = t.btn_creating_checkout || "Creating secure Creem checkout…";
      hide(errorPanel);
      try {
        const resp = await fetch(`/api/jobs/${encodeURIComponent(currentJob.job_id)}/checkout?token=${encodeURIComponent(currentToken)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preset: selectedPreset(), platform: platform.value,
            confirmed: consent.checked, acknowledged_low_dpi: dpiConsent.checked, optional_conversion: optional.checked }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(data.detail || fmt(t.err_checkout_fallback || "Checkout error (HTTP {status})", { status: resp.status }));
        if (data.download_url) {
          window.location.href = data.download_url;
          return;
        }
        window.location.href = data.checkout_url;
      } catch (err) {
        output.disabled = optional.disabled = consent.disabled = btnNewFile.disabled = false;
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

// The comparison and any pages mentioned in a notice live only in this tab.
window.inkCapLayout = function (zh, upload, onChange, record) {
  "use strict";
  const el = name => document.getElementById("layout-" + name);
  const panel = el("panel"), form = el("form"), picker = el("page"), filter = el("filter");
  const canvas = el("canvas"), image = el("image"), lines = el("lines");
  const edges = {left:zh("Left","左"), right:zh("Right","右"), top:zh("Top","上"), bottom:zh("Bottom","下")};
  const kinds = {margin:zh("Text","文字"), gutter:zh("Gutter","装订边"), bleed:zh("Bleed","出血"),
    edge:zh("Edge","贴边"), size:zh("Size","尺寸"), geometry:zh("Geometry","页面框"), manual:zh("Manual","人工核对")};
  const inches = points => Number((points / 72).toFixed(3));
  const dims = pair => pair.map(inches).join(" × ") + zh(" in"," 英寸");
  const settings = () => ({width:el("width").valueAsNumber, height:el("height").valueAsNumber, bleed:el("bleed").value === "yes"});
  let job, token, report, baseline, ranges, review, dirty = false, sequence = 0;
  let compared = false;
  function invalidate() {
    clear();
    dirty = true;
    review = null;
    onChange();
  }
  function clear() {
    sequence++;
    report = null;
    el("run").disabled = false;
    el("results").classList.add("hidden");
    el("status").textContent = el("comparison").textContent = el("render").textContent = "";
    picker.replaceChildren();
    lines.replaceChildren();
    image.removeAttribute("src");
    filter.checked = false;
  }
  function reset() {
    clear();
    job = token = baseline = ranges = review = null;
    dirty = false;
    form.reset();
    panel.open = false;
    panel.classList.add("hidden");
  }
  function bind(data, access, previous) {
    reset();
    if (data.status !== "inspected" || data.paid_at) return;
    job = data;
    token = access;
    baseline = previous;
    compared = false;
    ranges = (data.notice?.platform === "ingram" ? [] : data.notice?.issues || []).filter(i => i.part !== "cover" && ["margin","gutter","bleed"].includes(i.kind))
      .flatMap(i => i.pages.map(p => String(p).split(/[-–]/).map(Number)));
    panel.classList.remove("hidden");
    review = data.layout_review;
    panel.open = Boolean(previous || ranges.length || review);
    const spec = previous?.spec || review?.spec;
    if (spec) {
      el("width").value = spec.width;
      el("height").value = spec.height;
      el("bleed").value = spec.bleed ? "yes" : "no";
    }
    if (previous) {
      dirty = true;
      queueMicrotask(() => { if (job === data) run(); });
    } else if (review) {
      el("status").textContent = zh("Saved check · pages to review ","上次检查待核对页数 ") + review.flagged +
        " / " + data.page_count + zh(". Run again to see the page marks.", "。再次检查可查看页面标注。");
    }
  }
  async function request(spec) {
    const res = await fetch("/api/jobs/" + job.job_id + "/layout", {
      method:"POST", headers:{"Content-Type":"application/json", "X-Job-Token":token}, body:JSON.stringify(spec)
    });
    if (res.status === 429) throw Error(zh("Check limit reached. Try later.","本小时检查次数已用完，请稍后重试。"));
    if (!res.ok) throw Error(zh("Check the dimensions and job expiry, then retry.","请核对尺寸及任务有效期后重试。"));
    return res.json();
  }
  function compare() {
    if (!baseline) return "";
    const header = zh("Compared with ","对比原稿 ") + baseline.name + "\n";
    if (JSON.stringify(settings()) !== JSON.stringify(baseline.spec))
      return header + zh("Settings changed. Restore the original settings to compare.","设置已变更。恢复原开本和出血设置后再对比。");
    if (baseline.pages.length !== report.pages.length)
      return header + zh("Page count changed. Check page alignment manually. No fixes inferred.",
        "页数变化，请人工核对新旧页码，未自动判定问题消失。") + " (" + baseline.pages.length + " / " + report.pages.length + ")";
    const removed = [], kept = [], added = [], manual = [];
    const keys = (row, textComparable) => row.issues
      .filter(i => i.kind !== "manual" && (textComparable || !["margin","gutter"].includes(i.kind)))
      .map(i => kinds[i.kind] + (i.edge ? " · " + edges[i.edge] : ""));
    for (const row of report.pages) {
      const before = baseline.pages[row.page - 1];
      // Image-only pages still support edge comparisons. Never count lost text as fixed.
      const pair = [row,before];
      const textComparable = !pair.some(r => r.issues.some(i => i.kind === "manual"));
      if (!textComparable || pair.some(r => !r.has_ink)) manual.push(row.page);
      if (pair.some(r => !r.has_ink)) continue;
      const old = keys(before,textComparable), now = keys(row,textComparable), label = k => row.page + " " + k;
      for (const k of old) (now.includes(k) ? kept : removed).push(label(k));
      for (const k of now) if (!old.includes(k)) added.push(label(k));
    }
    // Report only the first comparison, without filenames, page numbers or issue text.
    if (!compared) {
      compared = true;
      const result = manual.length || !(removed.length + kept.length) ? "revision_inconclusive" :
        kept.length ? "revision_remaining" : "revision_clear";
      record(result, job, token);
      if (added.length) record("revision_new", job, token);
    }
    const group = (title, list) => title + " " + list.length + (list.length ? " · " + list.slice(0,6).join(", ") + (list.length>6 ? " …" : "") : "");
    return [header + zh("Matched by PDF page, issue and edge. Check page order manually.",
                         "按 PDF 页码、问题类型和方向匹配，请确认页面顺序未变化。"),
      group(zh("No longer detected","本次未检出"),removed), group(zh("Still detected","仍检出"),kept),
      group(zh("New","新增"),added), group(zh("Pages requiring manual comparison","需人工补充对比的页数"),manual)].join("\n");
  }
  function mentioned(n) {
    return ranges.some(([a,b]) => a <= n && n <= (b || a));
  }
  function populate(preferred) {
    picker.replaceChildren();
    for (const row of report.pages) {
      if (filter.checked && !row.issues.length) continue;
      const label = zh("Page ","第 ") + row.page + zh(""," 页") +
        (row.issues.length ? zh(" · Review"," · 待核对") : "") + (mentioned(row.page) ? zh(" · Notice"," · 通知提及") : "");
      picker.add(new Option(label, row.page));
    }
    if ([...picker.options].some(o => +o.value === preferred)) picker.value = preferred;
    draw();
  }
  async function run() {
    invalidate();
    const id = sequence;
    el("run").disabled = true;
    el("status").textContent = zh("Checking every page…","正在检查全部页面…");
    try {
      const result = await request(settings());
      if (id !== sequence) return;
      report = result;
      review = result.review;
      dirty = false;
      onChange();
      const flagged = result.pages.filter(p => p.issues.length);
      const count = result.pages.length;
      el("status").textContent = count < 24 || count > 828 ? zh("Outside the 24–828 page table. Gutter is illustrative only.",
        "页数超出 24–828 页参考表，装订边仅作示意。") : "";
      el("count").textContent = zh("Pages to review ","待核对页数 ") + flagged.length + " / " + count +
        zh(" · Expected PDF "," · 预期 PDF 尺寸 ") + dims(result.expected);
      el("comparison").textContent = compare();
      if (baseline && !compared) {
        compared = true;
        record("revision_inconclusive", job, token);
      }
      filter.disabled = !flagged.length;
      el("results").classList.remove("hidden");
      const target = result.pages.find(p => mentioned(p.page)) || flagged[0] || result.pages[0];
      populate(target.page);
      if (baseline) el("count").scrollIntoView({block:"nearest"});
    } catch (e) {
      if (id === sequence) el("status").textContent = e.message;
    } finally {
      if (id === sequence) el("run").disabled = false;
    }
  }
  function mark([x,y,right,bottom], color, dashed = false) {
    const rect = document.createElementNS("http://www.w3.org/2000/svg","rect");
    const attrs = {x, y, width:right-x, height:bottom-y, stroke:color, fill:color === "#dc2626" ? "#ef444450" : "none",
      "stroke-width":2, "vector-effect":"non-scaling-stroke", "stroke-dasharray":dashed ? "5 4" : "none"};
    for (const [key,value] of Object.entries(attrs)) rect.setAttribute(key,value);
    lines.append(rect);
  }
  function describe(i) {
    const prefix = i.edge ? edges[i.edge] + " · " : "";
    if (i.kind === "size" && review?.adjust)
      return zh("Source size differs. Preview the three-edge adjustment and check text and art manually. Guides are unavailable.",
                "原稿尺寸不同。请预览三边出血调整效果，人工检查文字和画面，本页不画参考线。");
    switch (i.kind) {
      case "size": return zh("Size mismatch. Check finished trim and bleed settings before using guides.",
                             "尺寸不符，请核对成品尺寸和出血设置，暂不画参考线。");
      case "geometry": return zh("Rotated or cropped page. Review manually before using guides.",
                                 "页面旋转或裁剪框异常，请人工核对，暂不画参考线。");
      case "manual": return zh("No readable text detected. Check artwork and image text manually. Blank pages may be intentional.",
                               "未检测到可读文字。请人工核对图形和图片中的文字，空白页可能是有意留白。");
      case "bleed": return prefix + zh("Possible white strip. Extend intended artwork 0.125 in past trim to the PDF edge.",
                                        "疑似出血留白。若要满版，请将画面延伸至裁切线外 3.175 毫米的页面边缘。");
      case "edge": return prefix + zh("Artwork touches the edge. Move it inward or export with bleed.",
                                       "画面贴边。请向内移动，或按有出血方式导出。");
      default: return prefix + kinds[i.kind] + zh(" · Move text inward by at least "," · 文字向内移动至少 ") +
        i.mm + zh(" mm, then check again."," 毫米后复核。");
    }
  }
  async function draw() {
    const id = ++sequence;
    const row = report.pages[Number(picker.value)-1];
    el("prev").disabled = picker.selectedIndex === 0;
    el("next").disabled = picker.selectedIndex === picker.length - 1;
    el("size").textContent = dims(row.size) + " · " + edges[row.inside] + zh(" gutter","侧装订");
    el("guide").textContent = !row.safe ? "" : zh("Margins from PDF edge · inside ","从 PDF 边缘算起，内侧 ") +
      inches(report.gutter) + zh(" in, other sides "," 英寸，其余三边 ") + inches(report.outer) + zh(" in"," 英寸");
    const list = el("issues");
    list.replaceChildren();
    for (const issue of row.issues) {
      const item = document.createElement("li");
      item.textContent = describe(issue);
      list.append(item);
    }
    if (!row.issues.length) list.textContent = zh("No risks detected in these checks.","本次检查范围内未发现风险。");
    image.classList.add("hidden");
    image.removeAttribute("src");
    lines.replaceChildren();
    canvas.style.aspectRatio = row.size.join(" / ");
    lines.setAttribute("viewBox","0 0 " + row.size.join(" "));
    el("render").textContent = zh("Loading page…","正在加载页面…");
    el("retry").classList.add("hidden");
    try {
      const response = await request({...settings(), page:row.page});
      if (id !== sequence) return;
      image.src = "data:image/jpeg;base64," + response.image;
      await image.decode();
      if (id !== sequence) return;
      image.classList.remove("hidden");
      if (row.trim) mark(row.trim,"#005bb8",true);
      if (row.safe) mark(row.safe,"#008653");
      for (const issue of row.issues) if (issue.box) mark(issue.box,"#dc2626");
      el("render").textContent = "";
    } catch (err) {
      if (id !== sequence) return;
      el("render").textContent = zh("Cannot load this page. ","页面加载失败。") + err.message;
      el("retry").classList.remove("hidden");
    }
  }
  form.addEventListener("submit", e => { e.preventDefault(); run(); });
  form.addEventListener("input",invalidate);
  picker.onchange = el("retry").onclick = draw;
  for (const [key,step] of [["next",1],["prev",-1]]) el(key).onclick = () => {
    picker.selectedIndex += step;
    draw();
  };
  filter.onchange = () => populate(+picker.value);
  el("revise").onclick = () => el("file").click();
  el("file").onchange = e => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file && report) upload(file,{spec:settings(), pages:report.pages, name:job.filename});
  };
  return {
    bind, reset,
    get review() { return review; },
    get dirty() { return dirty; },
    get comparable() {
      return Boolean(report && !review.blocked && (!baseline ||
        (baseline.pages.length === report.pages.length && JSON.stringify(settings()) === JSON.stringify(baseline.spec))));
    },
    get pages() { return report?.pages; },
    uploadError(message) { el("status").textContent = message; }
  };
};

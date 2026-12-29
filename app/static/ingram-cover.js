(() => {
  "use strict";
  const el = id => document.getElementById("ic-" + id);
  const root = document.querySelector('[data-tool="ingram-cover"]');
  const t = (en, zh) => document.documentElement.lang.startsWith("zh") ? zh : en;
  const inputs = ["width", "height", "spine-ref", "spine-art"].map(el);
  const limit = Number(root.dataset.limit) * 1048576;
  const tolerance = 0.1 / 25.4; // Internal dimensions are inches, including PDF box coordinates.
  const jobs = new Map();
  let unit = "in", cover = null, demo = false;
  const factor = () => unit === "mm" ? 25.4 : 1;
  const fmt = v => String(+((v * factor()).toFixed(unit === "mm" ? 2 : 4)));
  const size = pair => pair.map(fmt).join(" × ") + " " + unit;
  const close = (a,b) => Math.abs(a-b) <= tolerance + 1e-10;
  const value = field => field.valueAsNumber / factor();
  const valid = v => Number.isFinite(v) && v > 0 && v <= 1000;
  function note(id, text = "") {
    el(id).textContent = text;
    el(id).hidden = !text;
  }
  function row(label, result) {
    const entry = document.createElement("div");
    for (const [tag, text] of [["dt",label],["dd",result]]) {
      const cell = document.createElement(tag);
      cell.textContent = text;
      entry.append(cell);
    }
    el("readings").append(entry);
  }
  function delta(actual, target) {
    const diff = actual - target;
    return (diff > 0 && Number(fmt(diff)) ? "+" : "") + fmt(diff) + " " + unit;
  }
  function diagram(target, actual) {
    const example = !target && !actual;
    el("sketch").style.display = example ? "" : "none";
    el("key").textContent = example ? t("Full document · illustration","整张文档示意图") :
      [demo && t("Example","示例"),target && t("Solid · template","实线 · 模板"),
        actual && t("Dashed · cover","虚线 · 封面")].filter(Boolean).join("   /   ");
    const sheet = example ? [248,146] : target;
    const scale = example ? 1 : Math.min(298 / Math.max(sheet?.[0] || 0, actual?.[0] || 0),
                                         156 / Math.max(sheet?.[1] || 0, actual?.[1] || 0));
    for (const [id, pair] of [["sheet",sheet],["actual",actual]]) {
      const rect = el(id);
      rect.style.display = pair ? "" : "none";
      if (!pair) continue;
      const [w,h] = pair.map(v => v * scale);
      for (const [k,v] of Object.entries({x:170-w/2, y:92-h/2, width:w, height:h})) rect.setAttribute(k,v);
    }
  }
  function inspectBoxes(file, warnings) {
    const {media, crop, trim, bleed} = file.boxes;
    if (file.rotation % 360) warnings.push(t("Rotation","旋转角度")+" "+file.rotation+"°. "+t("Review the export orientation.","请核对导出方向。"));
    if (crop.some((n,i) => !close(n,media[i]))) {
      row("CropBox",size([crop[2]-crop[0],crop[3]-crop[1]]));
      warnings.push(t("CropBox differs from the full page. Check for hidden margins or marks.","裁切框与整页不同，请核对隐藏的边缘或标记。"));
    }
    if (!trim || !bleed) {
      row(t("Bleed","出血"),t("Check artwork manually","请人工核对画面"));
      return;
    }
    const edges = [trim[0]-bleed[0],bleed[3]-trim[3],bleed[2]-trim[2],trim[1]-bleed[1]];
    row(t("Bleed L/T/R/B","出血 左/上/右/下"),edges.map(fmt).join(" / ")+" "+unit);
    if (edges.some(v => v <= 0) || bleed.some((n,i) => i<2 ? n<media[i]-tolerance : n>media[i]+tolerance))
      warnings.push(t("Check the trim and bleed boxes against the template.","请对照模板复核成品框和出血框。"));
  }
  function render() {
    const [w,h,ref,art] = inputs.map(value);
    const target = valid(w) && valid(h) ? [w,h] : null;
    const warnings = [];
    el("next").hidden = true;
    el("readings").replaceChildren();
    diagram(target,cover?.first);
    if (target) row(t("Template","模板"),size(target));
    if (cover) row("PDF · MediaBox",size(cover.first));
    if (inputs.slice(2).some(f => f.value || f.validity.badInput)) {
      if (!valid(ref) || !valid(art) || (target && ref>=w) || (cover && art>=cover.first[0])) {
        warnings.push(t("Enter both spine widths. Each must fit its page.","请完整填写两项书脊宽度，且均应小于对应页面宽度。"));
      } else {
        row(t("Spine difference","书脊差值"),delta(art,ref));
        if (!close(art,ref)) warnings.push(t("Spine widths differ. Recheck the guides and page count.","书脊宽度不同，请核对参考线及页数。"));
      }
    }
    const status = (state,heading,help) => {
      el("state").dataset.state = state;
      el("state").textContent = (demo ? t("Example · ","示例 · ") : "") + heading;
      el("help").textContent = help;
      note("review",warnings.join(" "));
    };
    if (cover) inspectBoxes(cover,warnings);
    if (!target || !cover) return status("wait",t("Ready to compare","尚未比较"),
      !target ? t("Enter a positive template width and height in the selected units.","请按当前单位填写大于零的模板宽度和高度。") :
      t("Choose your exported single-page PDF.","请选择导出的单页整封 PDF。"));
    if (!el("verify").hidden && !el("confirm").checked)
      return status("wait",t("Confirm the template size","请确认模板尺寸"),t("Check the numbers against the template label in step 1.","请按第 1 步核对模板上的标注。"));
    const [x,y] = cover.first;
    const mismatch = !close(w,x) || !close(h,y);
    row(t("Width difference","宽度差值"),delta(x,w));
    row(t("Height difference","高度差值"),delta(y,h));
    if (mismatch) {
      const swapped = close(x,h) && close(y,w);
      return status("review",t("Page size differs","整页尺寸不符"),swapped ?
        t("Width and height appear reversed. Check the page orientation.","宽高似乎颠倒了，请核对页面方向。") :
        t("Minus means too small, plus means too large. Check the canvas, marks and export scale. Re-export at actual size.",
          "负数表示偏小，正数表示偏大。请检查画布、打印标记及缩放比例，并按原尺寸重新导出。"));
    }
    el("next").hidden = demo || warnings.length > 0;
    status(warnings.length ? "review" : "match",warnings.length ? t("Size matches · review needed","尺寸一致 · 仍需复核") :
      t("Page size matches","整页尺寸匹配"),t("Verify spine placement and bleed against the artwork. This is not a print approval.",
        "请对照画面核实书脊位置与出血。尺寸一致不代表印刷审核通过。"));
  }
  function stop(kind) {
    const job = jobs.get(kind);
    if (!job) return;
    clearTimeout(job.timer);
    job.worker.terminate();
    jobs.delete(kind);
  }
  function clearTemplate() {
    el("width").value = el("height").value = "";
    el("confirm").checked = false;
    el("verify").hidden = true;
    note("ref-note");
  }
  function reset() {
    for (const k of jobs.keys()) stop(k);
    clearTemplate();
    for (const f of inputs) f.value = "";
    el("spine").open = false;
    cover = null;
    demo = false;
    note("file-note");
    render();
  }
  function load(kind,file) {
    if (!file) return;
    if (demo) reset();
    stop(kind);
    const ref = kind === "reference";
    const label = ref ? "ref-note" : "file-note";
    if (ref) {
      if (!el("verify").hidden) el("spine-ref").value = "";
      clearTemplate();
    } else {
      if (cover) el("spine-art").value = "";
      cover = null;
    }
    render();
    if (file.size > limit) return note(label,t("File too large. Choose a smaller PDF.","文件过大，请选择较小的 PDF。"));
    note(label,t("Reading on this device…","本机读取中…"));
    try {
      const worker = new Worker("/static/local-check.js?v=ingram1");
      const finish = data => {
        if (jobs.get(kind)?.worker !== worker) return;
        stop(kind);
        if (data.error) {
          const messages = {
            pages:t("Use a single-page PDF.","请选择单页 PDF。"),
            locked:t("Export an unlocked PDF first.","请先导出未加密的 PDF。"),
            timeout:t("Local check timed out. Choose a smaller file.","本机检查超时，请换用较小的文件。")
          };
          return note(label,messages[data.error] || t("Could not read this PDF. Re-export and try again.","无法读取 PDF，请重新导出后再试。"));
        }
        if (ref) {
          if (data.rotation % 360 || data.boxes.crop.some((n,i)=>!close(n,data.boxes.media[i])))
            return note(label,t("Rotated or cropped template. Enter its printed dimensions manually.","模板有旋转或裁切，请手填标注尺寸。"));
          el("width").value = fmt(data.first[0]);
          el("height").value = fmt(data.first[1]);
          el("verify").hidden = false;
        } else cover = data;
        note(label,file.name);
        render();
      };
      jobs.set(kind,{worker,timer:setTimeout(()=>finish({error:"timeout"}),15000)});
      worker.onerror = () => finish({error:"unreadable"});
      worker.onmessage = e => finish(e.data);
      worker.postMessage({file,coverGeometry:true,maxPages:1});
    } catch {
      stop(kind);
      note(label,t("Local check unavailable. Reload and try again.","无法启动本机检查，请刷新重试。"));
    }
  }
  for (const kind of ["cover","reference"]) {
    const file = el(kind+"-file");
    el(kind).onclick = () => file.click();
    file.onchange = () => { load(kind,file.files[0]); file.value = ""; };
  }
  const drop = el("cover");
  drop.ondragover = e => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = e => {
    e.preventDefault();
    drop.classList.remove("over");
    if (e.dataTransfer.files.length === 1) load("cover",e.dataTransfer.files[0]);
    else note("file-note",t("Drop just one PDF. Selection unchanged.","请只拖入一个 PDF。原选择未变。"));
  };
  el("example").onclick = () => {
    reset();
    demo = true;
    el("width").value = fmt(23);
    el("height").value = fmt(14.5);
    cover = {first:[22.875,14.5], rotation:0, boxes:{media:[0,0,22.875,14.5], crop:[0,0,22.875,14.5]}};
    render();
  };
  el("unit").onchange = () => {
    const values = inputs.map(value);
    unit = el("unit").value;
    inputs.forEach((input,i) => {if (Number.isFinite(values[i])) input.value = String(+(values[i]*factor()).toFixed(8));});
    root.querySelectorAll("[data-unit]").forEach(n=>n.textContent=unit);
    render();
  };
  for (const input of inputs) input.oninput = () => {
    if (demo) {
      // Discard both sample dimensions before comparing the user's own files.
      demo = false;
      cover = null;
      for (const field of inputs) if (field !== input) field.value = "";
    }
    if (input===el("width") || input===el("height")) {
      if (jobs.has("reference")) {stop("reference");note("ref-note");}
      el("confirm").checked = false;
    }
    render();
  };
  el("confirm").onchange = render;
  el("reset").onclick = reset;
  window.addEventListener("pagehide",reset);
  render();
})();

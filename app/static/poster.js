// All dimensions in the calculation are millimetres, width first.
(() => {
  "use strict";
  const el = id => document.getElementById("po-" + id);
  const tr = (en, zh) => document.documentElement.lang.startsWith("zh") ? zh : en;
  const fmt = n => +n.toFixed(3);
  const sheet = {A0:[841,1189], A1:[594,841], A2:[420,594]};
  const root = document.getElementById("preflight-tool");
  let source, target, busy = false;
  const unit = () => el("unit").value === "mm" ? 1 : 25.4;
  function showTarget() {
    for (const [i,id] of ["w","h"].entries()) {
      el(id).value = Number.isFinite(target[i]) ? fmt(target[i]/unit()) : "";
    }
    update();
  }
  function preset() {
    const key = el("size").value;
    if (key === "custom") return;
    el("unit").value = sheet[key] ? "mm" : "in";
    target = sheet[key] || key.split(",").map(n => n*25.4);
    showTarget();
  }
  function update() {
    const [w,h] = target, [x,y] = source;
    const dims = (a,b) => fmt(a/unit()) + " × " + fmt(b/unit()) + " " + el("unit").value;
    el("original").textContent = dims(x,y);
    const valid = target.every(v => Number.isFinite(v) && v >= .01 && v <= 10000);
    el("paper").hidden = el("metrics").hidden = !valid;
    el("badge").hidden = !valid;
    el("own").hidden = !valid || el("example").hidden;
    if (!valid) {
      el("verdict").textContent = tr("Enter positive dimensions up to 10 m.","请填写大于零且不超过 10 米的尺寸。");
      el("quality").textContent = el("margin").textContent = el("width").textContent = el("fitted").textContent = "";
      return;
    }
    const scale = Math.min(w/x,h/y);
    const match = (a,b) => Math.abs(a-w) <= .25 && Math.abs(b-h) <= .25;
    el("verdict").textContent = match(x,y) ? tr("Size matches within 0.25 mm","原稿尺寸相符，误差不超过 0.25 mm")
      : match(y,x) ? tr("Width and height reversed · try ⇄","宽高相反，请尝试 ⇄")
      : tr("Size differs · confirm scaling","尺寸不一致，请确认缩放比例");
    el("scale").textContent = +((scale*100).toFixed(2)) + "%";
    el("badge").textContent = tr("Fit ","等比 ") + el("scale").textContent;
    const ppi = el("ppi").valueAsNumber;
    el("resolution").textContent = ppi > 0 && ppi <= 9999 ? Math.round(ppi/scale) : "—";
    el("quality").textContent = scale > 1.001
      ? tr("Enlargement reduces effective PPI. Check fine details.","放大后有效 PPI 降低，请复核图片细节。") : "";
    const roll = +el("roll").value;
    const over = roll && Math.min(w,h) > roll*25.4 + 1e-6;
    el("width").classList.toggle("warn",Boolean(over));
    el("width").textContent = !roll ? tr("Roll width not checked","未核对纸卷宽度")
      : over ? tr("Too wide for the selected roll","超出所选纸卷宽度")
      : tr("Fits the roll", "纸卷宽度足够") + (w > roll*25.4+1e-6 ? tr(" when turned 90°","，需旋转 90° 排纸") : "");
    const gapX = (w-x*scale)/2, gapY = (h-y*scale)/2;
    el("margin").textContent = Math.max(gapX,gapY) < .01 ? tr("No extra white space","无额外留白")
      : (gapX>gapY ? tr("Left and right, each ","左右各留白 ") : tr("Top and bottom, each ","上下各留白 ")) +
        fmt(Math.max(gapX,gapY)/unit()) + " " + el("unit").value;
    el("fitted").textContent = dims(x*scale,y*scale);
    const stage = root.querySelector(".po-stage");
    const px = Math.min((stage.clientWidth-12)/w,(stage.clientHeight-12)/h);
    for (const [id,a,b] of [["paper",w,h],["art",x*scale,y*scale]]) {
      el(id).style.width = a*px+"px";
      el(id).style.height = b*px+"px";
    }
  }
  function reset() {
    source = [18*25.4,24*25.4];
    el("name").textContent = tr("Sample · Changing tides","示例 · 潮汐变化");
    el("example").hidden = false;
    el("canvas").hidden = el("error").hidden = true;
    el("canvas").width = 0;
    el("size").value = "36,48";
    el("roll").value = "36";
    el("ppi").value = "300";
    preset();
  }
  async function load(file) {
    if (busy || !file) return;
    busy = true;
    el("file").value = "";
    el("own").disabled = el("reset").disabled = el("choose").disabled = true;
    el("error").hidden = false;
    el("error").textContent = tr("Reading locally…","正在本机读取…");
    let job, timeout;
    try {
      if (file.size > 50*1024*1024) throw new Error("limit");
      const pdf = await import("/static/pdfjs-5.4.624/pdf.min.mjs");
      pdf.GlobalWorkerOptions.workerSrc = "/static/pdfjs-5.4.624/pdf.worker.min.mjs";
      job = pdf.getDocument({data:await file.arrayBuffer(),isEvalSupported:false,useWasm:false,enableXfa:false});
      timeout = setTimeout(() => job.destroy(),20000);
      const doc = await job.promise;
      if (doc.numPages !== 1) throw new Error("pages");
      const page = await doc.getPage(1);
      const {width,height} = page.getViewport({scale:1});
      if (![width,height].every(v=>Number.isFinite(v) && v>=1 && v<1e6)) throw new Error("invalid");
      const viewport = page.getViewport({scale:900/Math.max(width,height)});
      const canvas = document.createElement("canvas");
      canvas.width = Math.ceil(viewport.width);
      canvas.height = Math.ceil(viewport.height);
      await page.render({canvasContext:canvas.getContext("2d"),viewport}).promise;
      canvas.id = "po-canvas";
      el("canvas").replaceWith(canvas);
      source = [width*25.4/72,height*25.4/72];
      el("example").hidden = el("error").hidden = true;
      el("name").textContent = file.name;
      el("ppi").value = "";
      update();
      root.querySelector(".po-sheet").scrollIntoView({block:"nearest"});
    } catch {
      reset();
      el("error").hidden = false;
      el("error").textContent = tr("Choose an unlocked, single-page PDF up to 50 MB. Showing the sample.","请选择未加密的单页 PDF，最大 50 MB。当前显示示例。");
    } finally {
      clearTimeout(timeout);
      busy = false;
      el("own").disabled = el("reset").disabled = el("choose").disabled = false;
      await job?.destroy();
    }
  }
  el("native").onclick = () => {
    target = [...source];
    el("size").value = "custom";
    showTarget();
  };
  el("own").onclick = () => el("file").click();
  el("choose").onclick = () => el("file").click();
  el("file").onchange = e => load(e.target.files[0]);
  el("reset").onclick = reset;
  root.ondragover = e => {e.preventDefault();root.classList.add("over");};
  root.ondragleave = () => root.classList.remove("over");
  root.ondrop = e => {
    e.preventDefault();
    root.classList.remove("over");
    if (e.dataTransfer.files.length === 1) load(e.dataTransfer.files[0]);
    else {
      el("error").hidden = false;
      el("error").textContent = tr("Drop one PDF at a time.","请每次拖入一个 PDF。");
    }
  };
  el("size").onchange = preset;
  el("unit").onchange = showTarget;
  el("swap").onclick = () => {
    target = [target[1],target[0]];
    el("size").value = "custom";
    showTarget();
  };
  for (const [i,id] of ["w","h"].entries()) el(id).oninput = () => {
    target = [...target];
    target[i] = el(id).valueAsNumber*unit();
    el("size").value = "custom";
    update();
  };
  el("roll").onchange = el("ppi").oninput = update;
  reset();
  new ResizeObserver(update).observe(root.querySelector(".po-stage"));
})();

(() => {
  "use strict";
  const root=document.querySelector('[data-tool="ink-detail"]');
  const el=k=>document.getElementById("id-"+k);
  const t=(en,zh)=>document.documentElement.lang.startsWith("zh") ? zh : en;
  const labels={
    rich:t("Mixed CMYK black","多色叠印黑"), rgb:t("RGB black","RGB 黑"),
    gray:t("Gray text","灰色文字"), line:t("Thin stroke","极细描边"),
    white:t("White or reversed text","白色或反白文字"),
    design:t("Design color","彩色设计文字"), unknown:t("Other color space","其他色彩空间"),
    opacity:t("Translucent text","半透明文字")
  };
  const messages={
    locked:t("Unlock the PDF before checking.","请先解除 PDF 的密码保护。"),
    pages:t("Choose a PDF with up to 300 pages.","请选择不超过 300 页的 PDF。"),
    size:t("Choose a single PDF up to 30 MB.","请选择一个不超过 30 MB 的 PDF。"),
    invalid:t("Could not check this PDF. Re-export a simpler copy and try again.","无法完整检查此 PDF，请重新导出较简单的版本再试。"),
    unavailable:t("The local reader could not start. Reload the page to try again.","本机解析器未能启动，请刷新页面再试。"),
    timeout:t("Check timed out. Try a smaller document.","检查超时，请换用更小的文件。"),
    preview:t("Preview unavailable for this page. Use the page number below.","此页无法预览，请按报告中的页码手动复核。")
  };
  let worker, timer, url, controller, requested, current, selected, version=0;
  function message(s,error=false) {
    el("message").textContent=s;
    el("message").dataset.error=String(error);
    el("message").hidden=!s;
  }
  function clearPage() {
    current=null;
    el("paper").hidden=true;
    el("image").onload=el("image").onerror=null;
    el("image").removeAttribute("src");
    if (url) URL.revokeObjectURL(url);
    url=null;
  }
  const choices=new Set();
  let ticket=0,proofTimer,pending=false;
  const chosen=()=>Array.from(choices).filter(item=>item.page===selected?.page);
  function refreshPanel() {
    const items=chosen();
    el("selection").hidden=!items.length && !Number.isInteger(selected?.slot);
    el("page-count").textContent=pageLabel(selected?.page)+" · "+
      t(items.length+" selected","已勾选 "+items.length+" 处");
    el("uncheck").disabled=!items.length;
    el("apply").disabled=pending || !items.length || current!==selected?.page;
  }
  function invalidate() {
    ticket++;
    clearTimeout(proofTimer);
    pending=false;
    el("compare").hidden=true;
    el("pairs").replaceChildren();
    el("feedback").textContent="";
  }
  function checkOption(item,button) {
    const option=document.createElement("label");
    option.className="id-choice";
    const box=document.createElement("input");
    box.type="checkbox";
    box.item=item;
    box.checked=choices.has(item);
    box.setAttribute("aria-label",pageLabel(item.page)+" · "+item.ink+" · "+(item.slot+1));
    box.onchange=()=>{
      button.click();
      if (box.checked && chosen().length>=12) {
        box.checked=false;
        el("feedback").textContent=t("Select up to 12 locations per page.","每页最多勾选 12 处。");
        return;
      }
      if (box.checked) choices.add(item); else choices.delete(item);
      invalidate();
      refreshPanel();
    };
    option.append(box,t("Change to 100% K","改成纯 K"));
    return option;
  }
  el("uncheck").onclick=()=>{
    for (const item of chosen()) choices.delete(item);
    for (const box of el("list").querySelectorAll("input")) box.checked=choices.has(box.item);
    invalidate();
    refreshPanel();
  };
  el("hide").onclick=()=>{invalidate();el("apply").focus();};
  el("apply").onclick=()=>{
    if (!chosen().length || current!==selected?.page || pending) return;
    invalidate();
    pending=true;
    refreshPanel();
    el("feedback").textContent=t("Verifying page and ink values…","正在复核本页位置和色值…");
    proofTimer=setTimeout(()=>fail("timeout"),20000);
    worker.postMessage({page:current,chosen:chosen().map(x=>x.slot),ticket});
  };
  function crop(image,box) {
    const [l,t,r,b]=box, w=image.naturalWidth, h=image.naturalHeight;
    const pad=Math.max(9,(b-t)*h*.38);
    const x=Math.max(0,Math.floor(l*w-pad)),y=Math.max(0,Math.floor(t*h-pad));
    const width=Math.min(w-x,Math.ceil((r-l)*w+2*pad)),height=Math.min(h-y,Math.ceil((b-t)*h+2*pad));
    const canvas=document.createElement("canvas");
    canvas.width=width; canvas.height=height;
    canvas.getContext("2d").drawImage(image,x,y,width,height,0,0,width,height);
    return canvas;
  }
  async function compare(data) {
    if (ticket!==data.ticket) return;
    let link;
    try {
      const items=chosen();
      if (data.error || current!==data.page || data.count!==items.length) throw Error("mismatch");
      const image=new Image();
      link=URL.createObjectURL(new Blob([data.fixed],{type:"image/png"}));
      image.src=link;
      await image.decode();
      if (ticket!==data.ticket) return;
      for (const item of items) {
        const pair=document.createElement("div");
        pair.className="id-pair";
        for (const [label,source,ink] of [[t("Original","原始"),el("image"),item.ink],
          [t("Corrected","修复后"),image,"CMYK 0% / 0% / 0% / 100%"]]) {
          const cell=document.createElement("div"), title=document.createElement("strong");
          const total=source===image ? 100 : item.total;
          title.textContent=label+t(" · Text ink "," · 文字墨量 ")+total+"%";
          const value=document.createElement("small");
          value.textContent=ink;
          cell.append(title,crop(source,item.box),value);
          pair.append(cell);
        }
        el("pairs").append(pair);
      }
      el("comp-title").textContent=pageLabel(current)+t(" · Pure K preview"," · 纯 K 修复预览");
      el("compare").hidden=false;
      el("feedback").textContent=t("Verified "+items.length+" in the page copy.","已在本页副本中验证 "+items.length+" 处。");
      el("compare").scrollIntoView({block:"nearest"});
    } catch {
      if (ticket===data.ticket) {
        el("pairs").replaceChildren();
        el("feedback").textContent=t("Could not isolate this selection. Review it in your design file.","无法安全分离这组文字，请在设计源文件中核对。");
      }
    } finally {
      if (link) URL.revokeObjectURL(link);
      if (ticket===data.ticket) {clearTimeout(proofTimer);pending=false;refreshPanel();}
    }
  }
  function reset() {
    choices.clear();
    invalidate();
    el("selection").hidden=true;
    version++;
    clearTimeout(timer);
    controller?.abort();
    worker?.terminate();
    worker=null;
    clearPage();
    requested=selected=null;
    for (const k of ["list","filters","page","render","notes","title","help"]) el(k).replaceChildren();
    el("results").hidden=el("clear").hidden=true;
    el("start").hidden=false;
    message("");
  }
  function fail(code) {
    reset();
    message(messages[code] || messages.invalid,true);
  }
  const pageLabel=p=>t("Page "+p,"第 "+p+" 页");
  function mark() {
    el("mark").hidden=!selected;
    if (!selected) return;
    const [l,y,r,b]=selected.box;
    const x0=Math.max(0,l-.012), y0=Math.max(0,y-.008);
    const x1=Math.min(1,r+.012), y1=Math.min(1,b+.012);
    Object.assign(el("mark").style,{
      left:x0*100+"%",top:y0*100+"%",width:(x1-x0)*100+"%",height:(y1-y0)*100+"%"
    });
  }
  function show(item) {
    if (item?.page!==selected?.page) invalidate();
    selected=item;
    refreshPanel();
    const page=item?.page || 1;
    el("page").textContent=pageLabel(page);
    if (current===page) return mark();
    if (requested===page) return;
    clearPage();
    requested=page;
    el("render").textContent=t("Rendering…","生成预览中…");
    worker.postMessage({page});
    clearTimeout(timer);
    timer=setTimeout(()=>fail("timeout"),20000);
  }
  function receive(data) {
    if (data.page!==requested) return;
    clearTimeout(timer);
    requested=null;
    if (data.error) {
      el("render").textContent=messages.preview;
      return;
    }
    clearPage();
    const image=el("image");
    image.onload=()=>{
      el("render").textContent="";
      current=data.page;
      refreshPanel();
      mark();
      el("paper").hidden=false;
    };
    image.onerror=()=>{el("render").textContent=messages.preview;};
    url=URL.createObjectURL(new Blob([data.png],{type:"image/png"}));
    image.src=url;
  }
  function category(kind) {
    if (kind==="line") return "line";
    return ["rich","rgb","gray"].includes(kind) ? "type" : "manual";
  }
  function results(r,name) {
    const counts={all:0,type:0,line:0,manual:0};
    for (const [k,v] of Object.entries(r.counts)) {counts[category(k)]+=v; counts.all+=v;}
    message(name+" · "+t(r.pages+(r.pages===1?" page":" pages"),r.pages+" 页"));
    el("results").hidden=false;
    el("title").textContent=counts.all ? t(counts.all+" to review",counts.all+" 处待复核") :
      t("No matching flags","未发现符合条件的标记");
    el("notes").textContent=[
      !r.text && t("No eligible text up to 24 pt was detected.","未检测到可检查的 24 pt 及以下文字。"),
      r.pure && t("Pure K text detected.","检测到纯 K 文字。"),
      r.mono && t("Solid DeviceGray black detected separately.","另检测到灰度空间的实黑。"),
      r.noText && t("Pages without readable type: "+r.noText+".",r.noText+" 页未读到可检查文字。"),
      r.images && t("Image content excluded.","未检查图片内部内容。"),
      counts.all>r.items.length && t("Only the first 600 locations are shown.","仅展示前 600 个位置。"),
      t("Verify artwork and output separations before print.","印刷前请复核画面和最终分色。")
    ].filter(Boolean).join(" ");
    function filter(key,button) {
      for (const f of el("filters").children) f.setAttribute("aria-pressed",String(f===button));
      const list=el("list");
      list.replaceChildren();
      const items=r.items.filter(x=>key==="all" || category(x.kind)===key);
      el("help").textContent=!items.length ? t("Check the source PDF manually.","请人工复核源文件。") :
        key==="line" ? t("Increase thin rules to at least 0.125 pt at final size.","建议将过细的实黑线加粗至成品尺寸下至少 0.125 pt。") :
        key==="manual" ? t("Keep intentional colors. Check profiles and opacity in the source.","请保留有意使用的配色，核实源文件中的色彩配置及透明度。") :
        items.some(x=>Number.isInteger(x.slot)) ?
          t("Tick only text intended to print black. Leave design colors unchanged.","仅勾选应印成实黑的正文，保留有意使用的设计色。") :
          t("Select a location. Use 100% K for intended black body text. Review reversed text separately.","点击条目定位。需要实黑的正文建议使用纯 K，反白文字请单独判断。");
      for (const x of items) {
        const b=document.createElement("button");
        b.type="button";
        b.dataset.kind=x.kind;
        b.setAttribute("aria-pressed","false");
        const size=x.kind==="line" && !x.pt ? t("0 pt · hairline","0 pt · 发丝线") :
          (x.approx?"≈ ":"") + (+x.pt.toFixed(5)) + " pt";
        for (const [tag,s] of [["span",pageLabel(x.page)+"  ·  "+size],["strong",labels[x.kind]],["small",x.ink]]) {
          const e=document.createElement(tag);
          e.textContent=s;
          b.append(e);
        }
        b.onclick=()=>{
          list.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed","false");
          b.setAttribute("aria-pressed","true");
          show(x);
        };
        if (Number.isInteger(x.slot)) {
          const row=document.createElement("div");
          row.className="id-row";
          row.append(b,checkOption(x,b));
          list.append(row);
        } else {
          if (x.kind==="rich") b.append(t("Review only","仅供复核"));
          list.append(b);
        }
      }
      list.scrollTop=0;
      if (items.length) list.querySelector("button").click();
      else show(null);
    }
    if (!counts.all) return filter("all",null);
    for (const [key,label] of [["all",t("All","全部")],["type",t("Text","文字")],["line",t("Lines","细线")],["manual",t("Manual","人工核对")]]) {
      if (!counts[key]) continue;
      const b=document.createElement("button");
      b.type="button";
      b.dataset.filter=key;
      b.textContent=label+" "+counts[key];
      b.onclick=()=>filter(key,b);
      el("filters").append(b);
    }
    el("filters").firstChild.click();
  }
  async function start(file,demo=false) {
    reset();
    const id=version;
    el("start").hidden=true;
    el("clear").hidden=false;
    controller=new AbortController();
    message(t("Loading the local PDF reader…","正在加载本机 PDF 解析器…"));
    timer=setTimeout(()=>fail("timeout"),60000);
    try {
      if (demo) {
        const res=await fetch("/static/ink-detail-sample.pdf",{signal:controller.signal});
        if (!res.ok) throw Error();
        file=await res.blob();
      }
      if (id!==version) return;
      if (!file || file.size>30*1048576) return fail("size");
      worker=new Worker("/static/ink-detail-worker.js?v=2",{type:"module"});
      worker.onerror=()=>{if (id===version) fail("unavailable");};
      worker.onmessage=({data})=>{
        if (id!==version) return;
        if (data.ticket!==undefined) return compare(data);
        if (data.progress) return message(t("Checking ","检查中 ")+data.progress+" / "+data.pages);
        if (data.png || data.error==="preview") return receive(data);
        clearTimeout(timer);
        if (data.error) return fail(data.error);
        results(data.report,demo?t("Sample PDF","示例 PDF"):file.name);
      };
      worker.postMessage({file});
    } catch {if (id===version) fail("unavailable");}
  }
  el("file").onchange=e=>{
    const file=e.target.files[0];
    e.target.value="";
    if (file) start(file);
  };
  el("open").onclick=()=>el("file").click();
  el("demo").onclick=()=>start(null,true);
  el("clear").onclick=reset;
  root.ondragover=e=>{e.preventDefault();root.classList.add("over");};
  root.ondragleave=()=>root.classList.remove("over");
  root.ondrop=e=>{
    e.preventDefault();
    root.classList.remove("over");
    const files=e.dataTransfer.files;
    if (files.length===1) start(files[0]); else fail("size");
  };
  window.addEventListener("pagehide",reset);
})();

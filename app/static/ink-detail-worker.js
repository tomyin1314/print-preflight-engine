// Read the paint operators before conversion to a monitor's RGB profile.
import {matchSlots,proofCopy,verifyGlyphs} from "./ink-selection.js?v=1";
// Register onmessage synchronously. Loading WASM uses top-level await, so
// a static import can lose the first file while the module initializes.
let pdf, Matrix, ColorSpace;
let documentPDF;
const maxItems = 600;
const precision = 1e-6;
function paint(space, values) {
  const [c, m, y, k] = values;
  const device = ["Gray", "RGB", "CMYK"].find(key =>
    space.pointer === ColorSpace["Device" + key].pointer);
  if (!device) return {kind:"unknown", ink:"ICC / Spot / Other"};
  const ink = device + " " + values.map(x => +(x * 100).toFixed(2) + "%").join(" / ");
  const neutral = Math.max(c,m,y) - Math.min(c,m,y) < 0.015;
  let kind;
  if (device === "CMYK") {
    if (c+m+y+k <= precision) kind = "white";
    else if (c+m+y <= precision) kind = k >= 1-precision ? "pure" : "gray";
    else if (k >= 1-precision || (k >= 0.75 && Math.max(c,m,y)-Math.min(c,m,y)<.45)
             || (neutral && c >= 0.5)) kind = "rich";
    else kind = neutral ? "gray" : "design";
  } else if (device === "RGB") {
    if (Math.min(c,m,y) >= 1-precision) kind = "white";
    else kind = Math.max(c,m,y) <= precision ? "rgb" : neutral ? "gray" : "design";
  } else kind = c <= precision ? "mono" : c >= 1-precision ? "white" : "gray";
  return {kind, ink};
}

// A stroke scales perpendicular to its tangent. Curves use a conservative
// lower bound under a nonuniform transform and are labelled approximate.
function strokeWidth(path, stroke, matrix) {
  const [a,b,c,d] = matrix;
  const det = Math.abs(a*d-b*c);
  const hi = (Math.hypot(a+d,b-c) + Math.hypot(a-d,b+c)) / 2;
  const lo = hi ? det / hi : 0;
  const width = stroke.getLineWidth();
  if (!width || hi-lo < precision) return {pt:width*lo};
  let min = Infinity, curved = false, start, last;
  const lineTo = (x,y) => {
    if (last) {
      const dx = x-last[0], dy = y-last[1];
      const length = Math.hypot(a*dx+c*dy,b*dx+d*dy);
      if (length) min = Math.min(min,det*Math.hypot(dx,dy)/length);
    }
    last = [x,y];
  };
  path.walk({
    moveTo(x,y) {start = last = [x,y];},
    lineTo,
    curveTo(x1,y1,x2,y2,x,y) {curved = true; last = [x,y];},
    closePath() {if (start) lineTo(...start);}
  });
  return {pt:width*(curved ? lo : min), approx:curved};
}

function inspect(page, number, report, audit=null) {
  const [x0,y0,x1,y1] = page.getBounds();
  if (!(x1>x0 && y1>y0)) throw Error("bounds");
  let mask = 0, groups = [1], glyphs = 0, position=0;
  const opacity = alpha => mask ? 0 : groups.at(-1)*alpha;
  const hit = (item, [l,t,r,b]) => {
    if (l>x1 || t>y1 || r<x0 || b<y0 || r<l || b<t) return;
    report.counts[item.kind]++;
    if (report.items.length >= maxItems) return;
    const box = [(l-x0)/(x1-x0),(t-y0)/(y1-y0),(r-x0)/(x1-x0),(b-y0)/(y1-y0)];
    report.items.push({...item, page:number, box:box.map(v=>Math.min(1,Math.max(0,v)))});
  };
  function textPaint(text,matrix,space,values,alpha) {
    try {
      if (opacity(alpha)<=0) return;
      const color = paint(space,values);
      if (opacity(alpha)<0.99999) color.kind = "opacity";
      let run;
      function flush() {
        if (run) {
          const item={...color,pt:run.pt};
          if (color.kind==="rich") {
            item.range=[run.first,run.last];
            item.inkValues=values;
            const cmy=values.slice(0,3);
            item.eligible=values[3]>=.75 && Math.min(...cmy)>0 &&
              Math.max(...cmy)-Math.min(...cmy)<=.35;
            item.total=+(values.reduce((sum,v)=>sum+v,0)*100).toFixed(2);
          }
          hit(item,run.bounds);
        }
        run = null;
      }
      text.walk({
        showGlyph(font,trm,gid,unicode,vertical) {
          if (++glyphs > 300000) throw Error("complex");
          if (gid < 0 || unicode === 32 || unicode === 160) return;
          const [a,b,c,d,x,y] = Matrix.concat(trm,matrix);
          const index=position++;
          if (audit) {
            if (index>=50000) throw Error("audit limit");
            audit.push({geom:[gid,unicode,vertical,a,b,c,d,x,y].join(","),
              kind:color.kind,ink:color.kind+":"+values.join(",")+":"+alpha});
          }
          const pt = Math.hypot(c,d);
          if (!(pt > 0 && pt <= 24 + precision)) {report.large = true; return;}
          report.text = true;
          if (color.kind === "pure" || color.kind === "mono") {
            report[color.kind] = true;
            return;
          }
          // Locate a text run using the transformed em box and glyph advances.
          const w = vertical ? 1 : Math.max(.2,font.advanceGlyph(gid));
          const xs = [x,x+a*w,x+c,x+a*w+c], ys = [y,y+b*w,y+d,y+b*w+d];
          const left=Math.min(...xs), right=Math.max(...xs), top=Math.min(...ys), bottom=Math.max(...ys);
          if (right<x0 || bottom<y0 || left>x1 || top>y1) return;
          if (run && (Math.abs(run.pt-pt)>.01 || Math.hypot(x-run.x,y-run.y)>pt*1.2)) flush();
          if (!run) run = {pt,bounds:[left,top,right,bottom],first:index};
          run.last=index;
          run.x=x+a*w; run.y=y+b*w;
          const box=run.bounds;
          box[0]=Math.min(box[0],left); box[1]=Math.min(box[1],top);
          box[2]=Math.max(box[2],right); box[3]=Math.max(box[3],bottom);
        },
        endSpan:flush
      });
      flush();
    } finally { text.destroy(); space.destroy(); }
  }
  const device = new pdf.Device({
    beginMask(){mask++;}, endMask(){mask--;},
    beginGroup(area,cs,isolated,knockout,mode,alpha){groups.push(groups.at(-1)*alpha);},
    endGroup(){groups.pop();},
    fillImage(image){report.images=true; image.destroy();},
    fillImageMask(image){report.images=true; image.destroy();},
    fillText:textPaint,
    strokeText(text,stroke,...args) {
      try {textPaint(text,...args);} finally {stroke.destroy();}
    },
    strokePath(path,stroke,matrix,space,values,alpha) {
      try {
        if (opacity(alpha)<=0) return;
        const width = strokeWidth(path,stroke,matrix);
        if (width.pt < .125-precision) {
          hit({...width,kind:"line",ink:paint(space,values).ink},path.getBounds(null,matrix));
        }
      } finally { path.destroy(); stroke.destroy(); space.destroy(); }
    }
  });
  try {page.runPageContents(device,Matrix.identity); device.close();}
  finally {device.destroy();}
  if (!glyphs) report.noText++;
}

function scan(buffer) {
  const file = documentPDF = pdf.Document.openDocument(buffer,"application/pdf");
  if (file.needsPassword()) return {error:"locked"};
  const pages = file.countPages();
  if (pages>300) return {error:"pages"};
  if (!pages) return {error:"invalid"};
  const counts = {rich:0,rgb:0,gray:0,white:0,design:0,unknown:0,opacity:0,line:0};
  const report = {pages,counts,items:[],noText:0};
  for (let i=0;i<pages;i++) {
    const page=file.loadPage(i);
    try {
      const start=report.items.length;
      inspect(page,i+1,report);
      const rich=report.items.slice(start).filter(x=>x.kind==="rich");
      const plan=matchSlots(page,rich,v=>paint(ColorSpace.DeviceCMYK,v).kind);
      rich.forEach((item,index)=>{
        if (plan && item.eligible) item.slot=index;
        delete item.eligible;
        delete item.inkValues;
        delete item.range;
      });
    } finally {page.destroy();}
    if (i%10===9) postMessage({progress:i+1,pages});
  }
  return {report};
}

function paper(page) {
  const [l,t,r,b]=page.getBounds();
  const scale=1350/Math.max(r-l,b-t);
  return page.toPixmap(Matrix.scale(scale,scale),ColorSpace.DeviceRGB,false,false);
}

function checkPixels(before,after,items) {
  const w=before.getWidth(), h=before.getHeight();
  if (after.getWidth()!==w || after.getHeight()!==h) throw Error("dimensions");
  const mask=new Uint8Array(w*h);
  for (const {box:[l,t,r,b]} of items) {
    const pad=Math.ceil((b-t)*h*.4)+2;
    for (let y=Math.max(0,Math.floor(t*h)-pad);y<Math.min(h,Math.ceil(b*h)+pad);y++)
      mask.fill(1,y*w+Math.max(0,Math.floor(l*w)-pad),y*w+Math.min(w,Math.ceil(r*w)+pad));
  }
  const a=before.getPixels(), b=after.getPixels();
  for (let i=0;i<a.length;i++) {
    if (a[i]!==b[i] && !mask[Math.floor(i/3)]) throw Error("unexpected artwork change");
  }
}

function corrected(number,chosen) {
  const ids=[...new Set(chosen)].sort((a,b)=>a-b);
  if (!ids.length || ids.length>12) throw Error("selection");
  const page=documentPDF.loadPage(number-1);
  let proof,output,before,after;
  try {
    const report={items:[],counts:{},noText:0}, original=[], changed=[];
    inspect(page,number,report,original);
    const rich=report.items.filter(x=>x.kind==="rich");
    const plan=matchSlots(page,rich,v=>paint(ColorSpace.DeviceCMYK,v).kind);
    if (!plan || ids.some(id=>!Number.isInteger(id) || !rich[id]?.eligible)) throw Error("unsafe");
    const items=ids.map(i=>rich[i]);
    proof=proofCopy(pdf,documentPDF,number,plan,ids);
    output=proof.loadPage(0);
    inspect(output,number,{items:[],counts:{},noText:0},changed);
    verifyGlyphs(original,changed,items);
    before=paper(page);
    after=paper(output);
    checkPixels(before,after,items);
    return {fixed:after.asPNG().slice(),page:number,count:items.length};
  } finally {
    after?.destroy(); before?.destroy(); output?.destroy(); proof?.destroy(); page.destroy();
  }
}

function preview(number) {
  const page=documentPDF.loadPage(number-1);
  try {
    const pix=paper(page);
    try {return {png:pix.asPNG().slice(),page:number};} finally {pix.destroy();}
  } finally {page.destroy();}
}

self.onmessage = async ({data}) => {
  if (data.chosen) {
    try {postMessage({...corrected(data.page,data.chosen),ticket:data.ticket});}
    catch {postMessage({ticket:data.ticket,error:"unsafe"});}
    return;
  }
  try {
    if (data.file) {
      try {
        pdf = await import("./mupdf-1.28.6/mupdf.js");
        ({Matrix,ColorSpace} = pdf);
      } catch {
        return postMessage({error:"unavailable"});
      }
      const bytes = new Uint8Array(await data.file.arrayBuffer());
      if (!new TextDecoder().decode(bytes.subarray(0,1024)).includes("%PDF-"))
        return postMessage({error:"invalid"});
      postMessage(scan(bytes));
    } else postMessage(preview(data.page));
  } catch {
    postMessage({error:data.file ? "invalid" : "preview", page:data.page});
  }
};

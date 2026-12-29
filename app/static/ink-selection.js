// Narrow PDF content-stream editor for an in-memory, single-page proof.
// Parse bytes (not decoded PDF text). Leave all glyph operands and positions intact.
function slotsOnPage(page,paint) {
  const obj=page.getObject(), res=obj.getInheritable("Resources");
  if (!obj.get("Group").isNull() || !res.get("ColorSpace","DefaultCMYK").isNull()) return;
  const contents=obj.get("Contents");
  const stream=contents.isArray() && contents.length===1 ? contents.get(0) : contents;
  if (!stream.isStream()) return;
  const buffer=stream.readStream();
  let bytes;
  try {
    if (buffer.length>1500000) return;
    bytes=buffer.asUint8Array().slice();
  } finally { buffer.destroy(); }
  // Latin-1 byte offsets are preserved, including non-ASCII font codes.
  let s="";
  for (let n=0;n<bytes.length;n+=8192) s+=String.fromCharCode(...bytes.subarray(n,n+8192));
  const num=/^[+-]?(?:\d+\.?\d*|\.\d+)$/;
  const token=/[^\x00\t\n\f\r ()<>\[\]{}\/%]+/y;
  const stack=[],slots=[],arg=[];
  let pos=0, inText=false, start=-1, state={ink:null,font:null};
  const plain=new Set(("cm w J j M d ri i m l c v y h re S s f F f* B B* b b* n K G RG "+
    "Tc Tw Tz TL Ts Td TD Tm T*").split(" "));
  while (pos<s.length) {
    const at=pos, ch=s[pos++];
    if (/[\x00\t\n\f\r ]/.test(ch)) continue;
    if (ch==="%") {while (pos<s.length && !/[\r\n]/.test(s[pos])) pos++;continue;}
    if (ch==="(") {
      let depth=1;
      while (pos<s.length && depth) {
        const c=s[pos++];
        if (c==="\\") pos++;
        else if (c==="(") depth++;
        else if (c===")") depth--;
      }
      if (depth) return;
      if (start<0) arg.push({at,str:true});
      continue;
    }
    if (ch==="<") {
      const end=s.indexOf(">",pos);
      if (end<0 || !/^[\s\da-fA-F]*$/.test(s.slice(pos,end))) return;
      pos=end+1;
      if (start<0) arg.push({at,str:true});
      continue;
    }
    if (ch==="[") {if (start>=0) return;start=at;continue;}
    if (ch==="]") {if (start<0) return;arg.push({at:start,array:true});start=-1;continue;}
    token.lastIndex=ch==="/" ? pos : at;
    const match=token.exec(s);
    if (!match) return;
    pos=token.lastIndex;
    const op=s.slice(at,pos);
    if (num.test(op) || ch==="/") {
      if (arg.length>32 || (start>=0 && ch==="/")) return;
      if (start<0) arg.push({at,value:op});
      continue;
    }
    if (start>=0) return;
    if (op==="q") {
      if (inText || stack.length>=64) return;
      stack.push({...state});
    } else if (op==="Q") {
      if (inText || !stack.length) return;
      state=stack.pop();
    } else if (op==="W" || op==="W*") state.clip=true;
    else if (op==="BT") {if (inText || state.clip) return;inText=true;}
    else if (op==="ET") {if (!inText) return;inText=false;}
    else if (op==="Tf") {
      const name=arg[0]?.value;
      if (!name?.startsWith("/") || name.includes("#")) return;
      state.font=res.get("Font",name.slice(1),"Subtype").asName();
    } else if (op==="k") {
      const v=arg.map(a=>Number(a.value));
      if (v.length!==4 || !v.every(x=>x>=0 && x<=1)) return;
      state.ink={v,restore:arg.map(a=>a.value).join(" ")+" k"};
    } else if (op==="g" || op==="rg") state.ink=null;
    else if (op==="Tr") {if (arg[0]?.value!=="0") return;}
    else if (op==="Tj" || op==="TJ") {
      if (!inText || state.clip || !state.font || state.font==="Type3" || arg.length!==1 ||
          !(op==="Tj" ? arg[0].str : arg[0].array)) return;
      const ink=state.ink;
      if (ink && paint(ink.v)==="rich") slots.push({from:arg[0].at,to:pos,...ink});
    } else if (op==="Do") {
      const name=arg[0]?.value;
      if (!name?.startsWith("/") || name.includes("#") ||
          res.get("XObject",name.slice(1),"Subtype").asName()!=="Image") return;
    } else if (!plain.has(op)) return; // Includes gs, inline images, clipping and marked content.
    arg.length=0;
  }
  if (stack.length || inText || start>=0 || arg.length) return;
  return {bytes,slots};
}

export function matchSlots(page,items,paint) {
  if (!items.length) return;
  try {
    const plan=slotsOnPage(page,paint);
    if (!plan || plan.slots.length!==items.length) return;
    for (const [i,x] of items.entries()) {
      const v=plan.slots[i].v;
      if (!x.range || v.some((n,j)=>Math.abs(n-x.inkValues[j])>1e-6)) return;
    }
    return plan;
  } catch { return; }
}

function patched({bytes,slots},ids) {
  const parts=[];
  let last=0;
  const add=s=>parts.push(new TextEncoder().encode(s));
  for (const index of ids) {
    const {from,to,restore}=slots[index];
    parts.push(bytes.subarray(last,from));
    add(" 0 0 0 1 k ");
    parts.push(bytes.subarray(from,to));
    add(" "+restore+" ");
    last=to;
  }
  parts.push(bytes.subarray(last));
  const out=new Uint8Array(parts.reduce((n,p)=>n+p.length,0));
  let cursor=0;
  for (const p of parts) {out.set(p,cursor);cursor+=p.length;}
  return out;
}

// Save and reopen the repaired page, so verification sees serialized PDF operators.
export function proofCopy(pdf,source,number,plan,ids) {
  const copy=new pdf.PDFDocument();
  try {
    copy.graftPage(-1,source,number-1);
    const page=copy.loadPage(0);
    try {page.getObject().put("Contents",copy.addStream(patched(plan,ids),{}));}
    finally {page.destroy();}
    const saved=copy.saveToBuffer("compress");
    try {return pdf.Document.openDocument(saved.asUint8Array().slice(),"application/pdf");}
    finally {saved.destroy();}
  } finally {copy.destroy();}
}

// A position or paint mismatch anywhere, even in another text run, cancels the proof.
export function verifyGlyphs(before,after,items) {
  if (!before.length || before.length!==after.length) throw Error("glyph count");
  const mask=new Uint8Array(before.length);
  for (const item of items) {
    const [first,last]=item.range;
    if (first>last || last>=before.length) throw Error("range");
    mask.fill(1,first,last+1);
  }
  for (let i=0;i<before.length;i++) {
    const a=before[i], b=after[i];
    if (a.geom!==b.geom || (mask[i] ? a.kind!=="rich" || b.kind!=="pure" : a.ink!==b.ink))
      throw Error("paint mismatch");
  }
}

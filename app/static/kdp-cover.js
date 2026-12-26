// KDP US paperback measurements, inches. Use the printer's full dimensions for case wraps.
window.inkCapCover = (() => {
  const get = name => document.getElementById("cover-" + name);
  const zh = document.documentElement.lang.startsWith("zh");
  const say = (en, cn) => zh ? cn : en;
  const round = n => +n.toFixed(6);
  const pair = size => size.map(round).join(" × ") + " in";
  const stocks = {
    // Inches per page, then page ceilings by trim group (see KDP submission guidelines).
    white:    [0.002252, 828, 800, 590, 780],
    cream:    [0.0025,   776, 750, 550, 730],
    ground:   [0.00235,  812, 784, 578, 764],
    standard: [0.002252, 600, 600, 600,   0],
    premium:  [0.002347, 828, 800, 590, 590]
  };
  const panel = document.getElementById("kdp-cover");
  let measured, lastState = "empty";
  const listeners = [];

  function target() {
    const exact = get("mode").value === "exact";
    get("paperback").hidden = exact;
    get("exact").hidden = !exact;
    if (exact) {
      const fields = [get("width"), get("height")];
      if (fields.some(f => !f.value || !f.validity.valid))
        return {note:say("Enter both full dimensions in inches (0.001 to 24).", "请填写整封宽高，单位为英寸（0.001 至 24）。")};
      return {size:fields.map(f => f.valueAsNumber), note:say("Using KDP’s full dimensions.", "按输入的 KDP 整封尺寸核对。")};
    }
    const [w,h] = get("trim").value.split("x").map(Number);
    const stock = get("stock").value;
    const group = w === 8.27 ? 4 : w === 8.5 ? 3 : w === 8.25 ? 2 : 1;
    const min = stock === "standard" ? 72 : 24;
    const max = stocks[stock][group];
    const input = get("pages");
    input.min = min;
    input.max = max;
    if (!max) return {note:say("Standard color is unavailable for this trim. Check your print settings.", "该开本不支持标准彩色，请核对印刷选项。")};
    const n = input.valueAsNumber;
    if (!Number.isInteger(n) || n < min || n > max)
      return {note:say("Enter the final interior count, including blanks", "请填写含空白页的最终内页数") + " (" + min + "–" + max + ")."};
    // https://kdp.amazon.com/en_US/help/topic/G201953020 distinguishes standard and premium color.
    const pages = n + n % 2;
    const spine = pages * stocks[stock][0];
    const note = (pages !== n ? say("Rounded up to " + pages + " pages. ", "已向上补至 " + pages + " 页。") : "") +
      say("Includes 0.125 in bleed on each outer edge.", "外围每边已含 0.125 英寸出血。");
    return {size:[w * 2 + spine + 0.25, h + 0.25], spine, note};
  }

  function compare({size, note}) {
    const {count, first, rotated, cropped} = measured;
    if (count !== 1)
      return {state:"multipage", text:say("Found " + count + " pages. Export the entire cover as one page.", "检测到 " + count + " 页。请将整封合并导出为一页。")};
    if (!size) return {state:"no_target", text:note};
    if (rotated.length || cropped.length)
      return {state:"mismatch", text:say("Expected ", "目标 ") + pair(size) + ". " + say("Check rotation and cropping. Export a flat page without rotation or a different CropBox before comparing.",
        "页面含旋转或裁切设置，请先导出未旋转且裁切范围与纸张一致的单页，再进行核对。")};
    return compareSizes(first, size, get("mode").value === "paper");
  }

  function compareSizes(first, size, checkBleed) {
    const prefix = say("Expected ", "目标 ") + pair(size) + ". ";
    // A display threshold for rounded PDF coordinates, not a KDP tolerance.
    const [dw,dh] = first.map((n,i) => n - size[i]);
    const same = d => Math.abs(d) < 0.001 - 1e-9;
    if (same(dw) && same(dh))
      return {state:"match", text:prefix + say("Both dimensions match within 0.001 in. Size alone does not catch low-DPI photos, unembedded fonts, or live transparency — run a free check before KDP Previewer.",
        "宽高偏差均小于 0.001 英寸。尺寸一致还不够，上传 KDP 前建议先免费检查图片清晰度、字体嵌入、透明层与总墨量。")};
    const diff = (delta, axis) => {
      const amount = +Math.abs(delta).toFixed(4) + " in";
      if (same(delta)) return say(axis ? "Height matches" : "Width matches", axis ? "高度一致" : "宽度一致");
      return say((axis ? "Height" : "Width") + (delta > 0 ? " over by " : " short by ") + amount,
                 (axis ? "高度" : "宽度") + (delta > 0 ? "多 " : "少 ") + amount);
    };
    let hint = say("Resize your canvas in the source file.", "请在源文件调整画布大小。");
    if (same(first[0] - size[1]) && same(first[1] - size[0]))
      hint = say("Width and height are reversed. Check orientation.", "宽高颠倒，请检查导出方向。");
    else if (checkBleed && same(dw + 0.25) && same(dh + 0.25))
      hint = say("For a paperback, check for missing 0.125 in bleed on each outer edge.", "若是平装书，请核对是否漏加四周各 0.125 英寸的出血。");
    else if (same(dh))
      hint = say("Check the spine, final page count and paper type.", "请核对书脊、最终页数和纸张。");
    return {state:"mismatch", text:prefix + diff(dw,0) + " · " + diff(dh,1) + ". " + hint};
  }

  function refresh(inDialog = false) {
    const plan = target();
    get("target").textContent = plan.size ? pair(plan.size) : "—";
    get("spine").textContent = plan.spine ? say("Spine ", "书脊 ") + round(plan.spine) + " in" : "";
    get("note").textContent = plan.note;
    panel.style.setProperty("--spine", plan.spine ? (100 * plan.spine / plan.size[0]) + "%" : "5%");
    const result = get("result");
    const evaluated = measured ? compare(plan) : {state:"empty", text:""};
    lastState = evaluated.state;
    const message = evaluated.text;
    result.hidden = !measured;
    result.textContent = measured ? say("Last PDF ", "上次所选 PDF ") + pair(measured.first) + ". " + message : "";
    for (const fn of listeners) fn(lastState);
    if (inDialog === true && measured?.count === 1 && !plan.size)
      return message + say(" Close this dialog to edit the settings — your PDF stays ready below for a one-click free check.", " 关闭弹窗填写页数即可自动比对；所选 PDF 会暂留在下方，无需重选即可一键免费检查。");
    return message;
  }
  // A pasted rejection is never a measured PDF. Only copy its target on request.
  const message = get("error");
  const apply = get("apply");
  const sample = "Your expected cover size is 12.750 x 9.250 but the submitted file size is 12.500 x 9.000.";
  const value = String.raw`(\d{1,2}(?:[.,]\d{1,6})?)`;
  const unit = String.raw`(?:["″”]|inches\b|in\b\.?)?`;
  const dimensions = new RegExp(
    String.raw`\b(expected cover|submitted file) size\s*(?:is\s*)?:?\s*` +
    value + String.raw`\s*` + unit + String.raw`\s*(?:x|×|by)\s*` +
    value + String.raw`(?!\d|[.,]\d)(?:\s*(?:["″”]|inches\b|in\b\.?))?(?!\s*(?:mm|cm|px|millimeters?|centimeters?|pixels?)\b)`, "gi");
  function parseMessage() {
    const text = message.value.trim();
    get("reset").hidden = !text;
    get("example").hidden = !!text;
    const matches = Array.from(text.matchAll(dimensions));
    const valid = matches.length === 2 && /^expected/i.test(matches[0][1]) && /^submitted/i.test(matches[1][1]);
    const sizes = matches.map(m => m.slice(2).map(v => Number(v.replace(",", "."))));
    const result = get("analysis");
    apply.hidden = true;
    if (!valid || sizes.some(size => size.some(n => n < 0.001 || n > 24))) {
      result.textContent = text ? say("Paste one complete KDP message with the expected cover size and submitted file size in inches, or enter the target below.",
        "请粘贴一条完整的英文报错，包含目标和提交尺寸（英寸），或在下方手动填写目标。") : "";
      return;
    }
    const [expected, submitted] = sizes;
    const comparison = compareSizes(submitted, expected, true);
    result.textContent = say("Submitted ", "提交尺寸 ") + pair(submitted) + "\n" + comparison.text;
    apply.hidden = false;
    return expected;
  }
  message.addEventListener("input", parseMessage);
  get("example").addEventListener("click", () => {
    message.value = sample;
    parseMessage();
  });
  get("reset").addEventListener("click", () => {
    message.value = "";
    parseMessage();
    message.focus();
  });
  apply.addEventListener("click", () => {
    const expected = parseMessage();
    if (!expected) return;
    get("mode").value = "exact";
    get("width").value = expected[0];
    get("height").value = expected[1];
    refresh();
    get("width").focus();
  });
  window.addEventListener("pageshow", parseMessage);
  panel.addEventListener("input", event => {
    if (event.target !== message) refresh();
  });
  window.addEventListener("pageshow", refresh);
  refresh();
  const api = data => {
    measured = data;
    return refresh(true);
  };
  api.state = () => lastState;
  api.onUpdate = fn => { if (typeof fn === "function") listeners.push(fn); };
  return api;
})();

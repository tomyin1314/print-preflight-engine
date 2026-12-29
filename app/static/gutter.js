(() => {
  "use strict";
  const el = id => document.getElementById("kg-" + id);
  const cn = document.documentElement.lang.startsWith("zh");
  const tiers = JSON.parse(document.getElementById("gutter-check").dataset.tiers);
  const unit = el("unit"), gap = el("gap");
  const fmt = n => Number(n.toFixed(6));
  let previous = unit.value;
  function show() {
    const count = el("count").valueAsNumber, page = el("page").valueAsNumber;
    const result = el("result");
    el("edge").textContent = "";
    if (!Number.isInteger(count) || count < 24 || count > tiers.at(-1)[0]) {
      result.textContent = cn ? "请输入 24–828 之间的内页总数。" : "Enter a total of 24–828 pages.";
      return;
    }
    if (!Number.isInteger(page) || page < 1 || page > count) {
      result.textContent = cn ? "请输入书稿范围内的 PDF 页码。" : "Enter a PDF page within this book.";
      return;
    }
    const inch = tiers.find(([end]) => count <= end)[1] / 72;
    const mm = Math.ceil(inch * 254 - 1e-8) / 10;
    const metric = unit.value === "mm";
    const side = page % 2 ? (cn ? "左侧" : "Left") : (cn ? "右侧" : "Right");
    el("edge").textContent = (cn ? "第 " + page + " 页 · " + side + "装订 · 最少 " :
      "Page " + page + " · " + side + " gutter · Minimum ") + (metric ? mm + " mm" : inch + " in");
    if (!gap.validity.valid) {
      result.textContent = cn ? "请输入非负距离。" : "Use a non-negative distance.";
    } else if (!gap.value) {
      result.textContent = cn ? "填入实测距离即可计算差额。" : "Enter the measured gap to calculate the shortfall.";
    } else {
      const delta = fmt((metric ? mm : inch) - gap.valueAsNumber);
      result.textContent = delta > 0 ?
        (cn ? "文字向外移至少 " : "Move text away from the spine by at least ") +
        delta + " " + unit.value + (metric ? "" : " (≈ " + fmt(delta * 25.4) + " mm)") :
        (cn ? "输入值已达到该侧最低要求，请复核其他元素。" : "This gap meets the minimum. Check other elements on the page.");
    }
  }
  unit.onchange = () => {
    if (gap.value && unit.value !== previous) gap.value = fmt(gap.valueAsNumber * (previous === "in" ? 25.4 : 1 / 25.4));
    previous = unit.value;
    show();
  };
  for (const key of ["count","page","gap"]) el(key).oninput = show;
  el("demo").onclick = () => {
    el("count").value = 538;
    el("page").value = 42;
    gap.value = unit.value === "mm" ? 12.7 : 0.5;
    show();
  };
  show();
})();

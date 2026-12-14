// Run with node --test tests/rejection.test.cjs
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { parse, matches } = require("../app/static/rejection.js");

test("processing errors guide separate file checks without offering conversion", () => {
  const both = parse("Error processing interior. Error processing cover.", "kdp");
  assert.deepEqual(both.issues.map(i => [i.kind, i.part]), [
    ["processing", "interior"], ["processing", "cover"]
  ]);
  assert.equal(both.unknown.length, 0);
  const mixed = parse("KDP\nCover: Error processing your file. Live transparency detected.");
  assert.ok(mixed.issues.some(i => i.kind === "transparency"));
  assert.equal(matches(mixed, {transparency_issue_count:1}, "kdp", "cover"), false);
  assert.equal(parse("No error processing cover.").issues.length, 0);
});

test("18 and 44: each instruction keeps its own pages, including wrapped lines", () => {
  const result = parse("KDP\nInterior\nAdd 0.125 inches to your book's page width. See examples PDF page(s) 57.\nIncrease your inside margins. See examples PDF page(s) 56.\nIncrease your outside margins. See examples PDF page(s) 2, 27 - 29,\n55–56.");
  assert.equal(result.platform, "kdp");
  assert.deepEqual(result.issues.map(i => [i.kind, i.part, i.pages]), [
    ["bleed", "interior", ["57"]], ["gutter", "interior", ["56"]],
    ["margin", "interior", ["2", "27–29", "55–56"]]
  ]);
  const next = parse("Interior: Add 0.125 inches to the page width. See examples PDF page(s) 9. Increase your outside margins. See examples PDF page(s) 15.");
  assert.deepEqual(next.issues.map(i => i.pages), [["9"],["15"]]);
});

test("26: inline headings split cover, spine and interior", () => {
  const r = parse("Amazon KDP\nCover Reduce the size of your spine text. Make sure all text on your front cover is at least 0.375 inches from the edge. Interior Your file contains insufficient bleed. See examples PDF page(s) 3, 8, 102 - 103, 105, 107, 109, 209.");
  assert.deepEqual(r.issues.map(i=>[i.kind,i.part]),[["spine","cover"],["margin","cover"],["bleed","interior"]]);
  assert.deepEqual(r.issues[2].pages,["3","8","102–103","105","107","109","209"]);
  assert.equal(matches(r, {transparency_issue_count:1}, "kdp", "cover"),false);
});

test("36: conditional bleed advice does not create a second rejection", () => {
  const r = parse("### Interior\nYour file contains insufficient bleed. See examples PDF page(s) 49.\n1. Ensure the page(s) are sized correctly for bleed.\n2. If the pages are already sized for bleed, extend the background.\n3. If there is content that is not intended to bleed, keep it within the margins.");
  assert.deepEqual(r.issues.map(i=>[i.kind,i.pages]),[["bleed",["49"]]]);
});

test("Ingram cover specs, manual findings and unknown instructions stay separate", () => {
  const r=parse("IngramSpark\nCOVER: BIND TYPE/TRIM SIZE OF THE COVER FILE SUBMITTED DOES NOT MATCH THE METADATA\nCOVER: TEMPLATE BOXES VISIBLE ON COVER FILE\nINTERIOR: PDF CONTAINS ICC COLOR PROFILES\nSpecial review of the foldout is required.");
  assert.equal(r.platform,"ingram");
  assert.deepEqual(r.issues.map(i=>i.kind),["size","template","icc"]);
  assert.ok(r.unknown.some(x=>x.includes("foldout")));
  assert.equal(matches(r,{object_icc_count:3},"ingram","interior"),false);
});

test("Do not recommend a purchase for a different platform, file, unmatched defect or missing pages", () => {
  const r=parse("IngramSpark\nCOVER: PDF CONTAINS ICC COLOR PROFILES");
  const file={object_icc_count:1,page_count:1};
  assert.ok(matches(r,file,"ingram","cover"));
  assert.ok(!matches(r,file,"kdp","cover"));
  assert.ok(!matches(r,file,"ingram","interior"));
  assert.ok(!matches(r,{max_tac_pct:340},"ingram","cover"));
  assert.ok(!matches(parse("KDP\nInterior: Live transparency on pages 1–9"),{transparency_issue_count:1,page_count:4},"kdp","interior"));
  assert.ok(!matches(parse("An unrecognized print error."),file,"ingram","cover"));
  assert.ok(!matches(parse("IngramSpark\nCover: PDF contains ICC color profiles.\nCheck the binding by hand."),file,"ingram","cover"));
});

test("Unknown platform, warnings and file-only checks", () => {
  assert.equal(parse("KDP and IngramSpark").platform,"other");
  assert.equal(parse("No fonts are missing.").issues.length,0);
  assert.equal(parse("Ingram Spark\nTotal ink coverage exceeds 240%").issues[0].kind,"ink");
  assert.equal(parse("KDP\nInterior\nYour manuscript file contains illegible text. See example(s) on page(s) 8 - 9.").issues[0].kind,"legibility");
  assert.equal(parse("Cover: PDF document size is incorrect.").issues[0].kind,"size");
  assert.equal(parse("IngramSpark\nInterior: Fonts are not properly embedded.").issues[0].kind,"font");
  assert.equal(parse("KDP\nInterior: Remove excessive blank pages.").issues[0].kind,"blank");
  assert.equal(parse("IngramSpark\nPDF CONTAINS ICC COLOR PROFILES","kdp").platform,"kdp");
});

test("Skip positive, conditional or ambiguous signals and keep manual review", () => {
  for (const msg of ["This file contains no ICC profiles.", "Your file does not contain ICC profiles.",
      "If needed, flatten all transparency.", "Your PDF/X file is compliant.", "ICC profiles are permitted."]) {
    const r = parse("IngramSpark\nInterior: " + msg);
    assert.equal(r.issues.length, 0, msg);
    assert.ok(!matches(r, {object_icc_count:5,pdfx_checks_passed:false}, "ingram", "interior"));
  }
  assert.equal(parse("IngramSpark\nPDF/X-1a compliance required").issues[0].kind, "pdfx");
  assert.equal(parse("IngramSpark\nUNSUPPORTED INTERIOR FILE").issues[0].kind, "format");
});

test("Handle bullets, run-in headings and KDP margin wording", () => {
  const notice = parse("KDP: Cover: Your barcode is too close to the edge. INTERIOR: Insufficient gutter. See examples on pages 12 and 16.\n• Text outside the margins on PDF page(s) 3–4.");
  assert.deepEqual(notice.issues.map(i=>[i.kind,i.part,i.pages]), [
    ["barcode","cover",[]],["margin","cover",[]],["gutter","interior",["12","16"]],["margin","interior",["3–4"]]
  ]);
});

test("Do not match invalid ranges or treat fresh instructions as page references", () => {
  const file = {object_icc_count:4,page_count:5};
  assert.ok(!matches(parse("IngramSpark\nInterior: ICC profiles on pages 4–2."), file,"ingram","interior"));
  assert.ok(!matches(parse("IngramSpark\nInterior: ICC profiles on page 1. Page 2 requires a manual check."),file,"ingram","interior"));
});

// Public excerpts from the 2026-12-12 review. Cases 1 and 27 have two rounds.
// A missing file or platform in an excerpt may require user confirmation.
const cases = require("./rejection-cases.json");
const unique = items => [...new Set(items)].sort();
test("50 sources, 52 messages, no source metadata supplied to the auto parser", t => {
  assert.equal(new Set(cases.map(c => c.source)).size, 50);
  assert.equal(cases.flatMap(c => c.messages).length, 52);
  const scores = cases.map(({id, group, platform, messages}) => {
    const results = messages.map(m => parse(m.text));
    const expected = messages.flatMap(m => m.expected);
    const actual = results.flatMap(r => r.issues);
    const kinds = items => unique(items.map(i => i.kind));
    const exact = kinds(actual).join() === kinds(expected).join();
    const complete = messages.every(({expected}, i) =>
      results[i].issues.length === expected.length && expected.every(e =>
        results[i].issues.some(a => a.kind === e.kind && (!e.part || a.part === e.part) &&
          a.pages.join() === (e.pages || []).join())));
    const identified = results.some(r => r.platform === platform);
    return {id, group, exact, complete, identified, results, expected, actual};
  });
  const notices = scores.filter(r=>r.group === "notice");
  const descriptions = scores.filter(r=>r.group === "description");
  const paged = scores.filter(r=>r.expected.some(i=>i.pages));
  const pagesRight = paged.filter(r => r.expected.filter(i=>i.pages).every(e =>
    r.actual.some(a=>a.kind===e.kind && a.pages.join()===e.pages.join())));
  const correct = rows => rows.filter(r=>r.exact).length;
  t.diagnostic("Exact types: notices "+correct(notices)+"/33, descriptions "+correct(descriptions)+
    "/15, page lists "+pagesRight.length+"/13");
  t.diagnostic("Notices: exact with file and pages "+notices.filter(r=>r.complete).length+
    "/33, including platform "+notices.filter(r=>r.complete && r.identified).length+"/33");
  t.diagnostic("Cases with type differences: "+(scores.filter(r=>!r.exact).map(r=>r.id).join(", ") || "none"));
  assert.equal(notices.length, 33);
  assert.equal(descriptions.length, 15);
  assert.equal(paged.length, 13);
  for (const {id, group, actual, expected, results} of scores) {
    const row = cases[id - 1];
    assert.equal(row.id, id);
    for (const [i, result] of results.entries()) {
      assert.ok(["other",row.platform].includes(result.platform), "wrong platform #"+id);
      const expectedHere = row.messages[i].expected;
      for (const a of result.issues) {
        assert.ok(expectedHere.some(e=>e.kind===a.kind && (!e.part || a.part==="unknown" || a.part===e.part)),
          "extra issue or wrong file #"+id+" "+JSON.stringify(a));
      }
      if (group !== "description") {
        assert.deepEqual(result.issues.map(a=>a.kind).sort(),expectedHere.map(e=>e.kind).sort(),"#"+id);
      }
    }
    for (const e of expected.filter(x=>x.pages)) {
      assert.ok(actual.some(a=>a.kind===e.kind && a.pages.join()===e.pages.join()),"lost pages #"+id);
    }
  }
  assert.equal(correct(descriptions),15);
  assert.ok(notices.filter(r=>r.complete).length >= 28);
  assert.ok(notices.filter(r=>r.complete && r.identified).length >= 16);
  assert.ok(notices.filter(r=>r.results.some(v=>v.unknown.length)).length <= 2);
  assert.equal(scores[42].results[0].issues.length, 0);
  assert.equal(scores[35].results[0].unknown.length, 0);
  assert.ok(scores[35].results[0].issues[0].notes.length >= 3);
  assert.ok(scores[39].complete);
});

test("Separate advice from defects without losing a second independent instruction", () => {
  const r = parse("KDP\nCover: Move the spine text inward because it is too close to the edge. Front cover text is too close to the edge.\nInterior: Your file contains insufficient bleed. See examples PDF page(s) 3, 21.1. Ensure the pages are sized correctly for bleed.\n2. Increase your outside margins. See examples PDF page(s) 12.");
  assert.deepEqual(r.issues.map(i=>[i.kind,i.part,i.pages]),[
    ["spine","cover",[]],["margin","cover",[]],["bleed","interior",["3","21"]],["margin","interior",["12"]]]);
  const clean = parse("IngramSpark\nCover: PDF contains ICC profiles.\nWhere possible, we give page numbers with examples. To make sure your entire book meets our guidelines, please review your entire manuscript file and fix all issues.");
  assert.ok(matches(clean,{object_icc_count:1},"ingram","cover"));
  assert.ok(!matches(parse("IngramSpark\nCover: PDF contains ICC profiles.\nCheck the binding by hand."),{object_icc_count:1},"ingram","cover"));
});

test("Short descriptions never unlock a purchase or assign an unsupported file", () => {
  const r = parse("I tried to embed my fonts but my upload was rejected.", "ingram", "interior", "description");
  assert.equal(r.issues[0].part,"interior");
  assert.ok(!matches(r,{unembedded_fonts:["Arial"]},"ingram","interior"));
  assert.equal(parse("Your file contains insufficient bleed").issues[0].part,"unknown");
  assert.equal(parse("Cover: PDF contains ICC profiles", "ingram", "interior").issues[0].part,"cover");
  for (const msg of ["My cover size is correct.", "My fonts are embedded.", "There is no issue with the bleed.", "The spine looks fine.", "This is a book about the spine."]) {
    assert.deepEqual(parse(msg).issues,[],msg);
  }
});

// Wave two was previously held out. "adapted" means a shortened or paraphrased excerpt.
// File/platform labels come from the source context, not necessarily the pasted text.
const wave = require("./rejection-wave2.json");
test("100 distinct sources plus four warning controls", () => {
  const sources = [...cases,...wave.cases,...wave.controls];
  const key = c => c.source.match(/comments\/([^/]+)/)?.[1] || c.source;
  assert.equal(wave.cases.length,50);
  assert.equal(wave.controls.length,4);
  assert.equal(new Set(sources.map(key)).size,104);
});

test("Wave two: issue types, file boundaries, page lists and manual guidance", t => {
  const failures = [];
  let types = 0, complete = 0, withPlatform = 0, pageLists = 0;
  for (const {id,platform,messages:[{text,expected}]} of wave.cases) {
    const r = parse(text);
    const kinds = items => unique(items.map(i=>i.kind)).join();
    const ok = kinds(expected)===kinds(r.issues);
    if (ok) types++;
    const full = ok && expected.length===r.issues.length && expected.every(e =>
      r.issues.some(a=>a.kind===e.kind && (!e.part || a.part===e.part) && a.pages.join()===(e.pages||[]).join()));
    if (full) complete++;
    if (full && r.platform===platform) withPlatform++;
    if (!ok || r.issues.length!==expected.length || (r.platform!=="other" && r.platform!==platform))
      failures.push([id,kinds(expected),kinds(r.issues),r.platform]);
    for (const a of r.issues) {
      if (!expected.some(e=>e.kind===a.kind && (!e.part || a.part==="unknown" || e.part===a.part)))
        failures.push([id,"wrong file",a.kind,a.part]);
    }
    for (const e of expected.filter(e=>e.pages)) {
      if (r.issues.some(a=>a.kind===e.kind && a.pages.join()===e.pages.join())) pageLists++;
      else failures.push([id,"pages",e.pages]);
    }
    if ([1,3,6,24,25].includes(id) && !full) failures.push([id,"lost file boundary"]);
  }
  t.diagnostic("Wave 2 types "+types+"/50, with files and pages "+complete+"/50, including platform "+withPlatform+"/50, page lists "+pageLists+"/5");
  assert.deepEqual(failures,[]);
  assert.equal(pageLists,5);
  assert.ok(complete>=36);
  assert.ok(withPlatform>=12);
});

test("An ICC warning or excerpt never implies a mandatory purchase", () => {
  for (const {id,messages:[{text}]} of wave.controls) {
    const r=parse(text, "ingram","cover");
    assert.deepEqual(unique(r.issues.map(i=>i.kind)),["icc"],"control "+id);
    assert.equal(r.issues.length,1);
    assert.equal(r.issues[0].part,"cover");
    assert.equal(r.optional,true,"control "+id);
    assert.equal(parse(text).issues[0].part,"unknown","example is not a file heading #"+id);
  }
  assert.equal(parse("IngramSpark\nCover: PDF contains ICC profiles").optional,true);
  assert.equal(parse("IngramSpark\nCover: PDF contains ICC profiles. You cannot proceed until this is fixed.").optional,false);
  assert.equal(parse("Warning: You may proceed. Cover: PDF contains ICC profiles").optional,true);
  assert.equal(parse("IngramSpark\nCover: PDF contains ICC profiles. Your file was rejected. You may proceed anyway.").optional,true);
});

test("Respect conflicting platforms, instructions and negation", () => {
  assert.equal(parse("Published on KDP. Now Ingram reports missing fonts.").platform,"other");
  assert.equal(parse("Published on KDP. Now Ingram reports missing fonts.","ingram").platform,"ingram");
  assert.equal(parse("KDP: No live transparency was found. All fonts are embedded.").issues.length,0);
  assert.equal(parse("No issues with the embedded color profile.").issues.length,0);
  assert.equal(parse("Your file contains no transparency groups.").issues.length,0);
  assert.equal(parse("Please do not flatten the document.").issues.length,0);
  const both=parse("Insufficient gutter. Books with 215 pages require at least 0.5 inches for the gutter and at least 0.25 for the top and bottom margins. Text outside the margins on page 18.");
  assert.deepEqual(both.issues.map(i=>[i.kind,i.pages]),[["gutter",[]],["margin",["18"]]]);
  assert.equal(parse("Cover: Flatten the file before uploading.").issues[0].kind,"flatten");
  assert.deepEqual(parse("Interior: Transparencies and layers must be flattened.").issues.map(x=>x.kind),["transparency"]);
  assert.equal(parse("The file contains ICC profiles. Save as PDF/X-1a:2001 to correct the issue.").issues.length,1);
});

test("Only technical findings for the chosen file can match a PDF", () => {
  const report={page_count:4,object_icc_count:2,transparency_issue_count:1,
    unembedded_fonts:["Helvetica"],max_tac_pct:268,device_rgb_object_count:1,pdfx_checks_passed:false};
  const blocked=parse("KDP\nInterior: Your file contains transparencies and there are fonts not completely embedded. Your file was rejected.");
  assert.equal(blocked.level,"blocking");
  assert.ok(matches(blocked,report,"kdp","interior"));
  assert.ok(!matches(blocked,{...report,transparency_issue_count:0},"kdp","interior"));
  assert.ok(!matches(blocked,{...report,unembedded_nonstandard_fonts:["Custom"]},"kdp","interior"));
  for (const id of [20,21,22,23,24,25,29,30,49,50]) {
    const c=wave.cases[id-1];
    for (const file of ["interior","cover"])
      assert.ok(!matches(parse(c.messages[0].text,c.platform,file),report,c.platform,file),"manual #"+id);
  }
});

test("Verified interior pages can clear a mixed KDP notice only for the residual technical issue", () => {
  const notice = parse("KDP\nInterior: Your file contains insufficient bleed. See examples PDF page(s) 1.\nYour file contains live transparency.");
  const pre = {transparency_issue_count:1, page_count:2};
  const pages = [{page:1,has_ink:true,issues:[]}, {page:2,has_ink:true,issues:[]}];
  assert.equal(matches(notice, pre, "kdp", "interior"), false);
  assert.equal(matches(notice, pre, "kdp", "interior", pages), true);
  assert.equal(matches(notice, {...pre, transparency_issue_count:0}, "kdp", "interior", pages), false);
  assert.equal(matches({...notice, unknown:["Other issue"]}, pre, "kdp", "interior", pages), false);
  assert.equal(matches(notice, pre, "kdp", "cover", pages), false);
  assert.equal(matches(notice, pre, "ingram", "interior", pages), false);
  assert.equal(matches(notice, pre, "kdp", "interior", pages.slice(0,1)), false);
  pages[0].issues.push({kind:"bleed"});
  assert.equal(matches(notice, pre, "kdp", "interior", pages), false);
  pages[0].issues = [];
  pages[0].has_ink = false;
  assert.equal(matches(notice, pre, "kdp", "interior", pages), false);
});

// Local, conservative interpretation of English print notices. No network or storage.
const InkCapNotice = (() => {
  const rules = [
    ["processing", /\b(?:error (?:while )?processing|(?:could not|couldn't|unable to) process) (?:the |your |my )?(?:book )?(?:interior|cover|manuscript|pdf|file)\b/i],
    ["empty", /\b(?:file|document) (?:is |appears (?:to be )?)?empty\b|empty (?:file|PDF)\b/i],
    ["pixelwidth", /(?:image|pixel) width.*(?:minimum|too small|too narrow|at least \d+)|minimum width of \d+ pixels/i],
    ["pagecount", /(?:number of pages|page count).*(?:falls? outside|out of range|too (?:low|high)|must be)|simplex covers? require (?:a )?(?:1|one)[ -]page|too (?:few|many) pages\b/i],
    ["complexity", /too (?:much complexity|many vectors)|complex (?:vector|graphic)|(?:vector|graphic).{0,40}too complex/i],
    ["license", /(?:licen[cs](?:e|ing)|usage rights).{0,65}\bfonts?\b|\bfonts?\b.{0,65}(?:licen[cs](?:e|ing)|usage rights)/i],
    ["flatten", /(?:document|file|pdf|layers?) (?:needs? (?:to be )?|must be |should be |requires? )(?:flattened|flattening)|(?:please |must |to )?flatten (?:the |your |all )?(?:file|pdf|document|layers?)\b/i],
    ["template", /template (?:boxes|lines|guides|marks).*visible|visible (?:pink|blue|template)|remove (?:all )?(?:crop|printer|registration) marks/i],
    ["barcode", /bar\s*code/i],
    ["spine", /spine (?:text|width|size|area|margin|overlap)|text (?:on|across) (?:the |your )?spine|overlap.*spine/i],
    ["gutter", /insufficient gutter|(?:increase|adjust|insufficient).*?(?:inside|inner|binding) margins?/i],
    ["margin", /outside (?:the |your )?margins?|(?:insufficient|outer|top|bottom|safe(?:ty)?) margins?|too close to (?:the |your )?(?:outside )?edge|(?:text|graphics?).*(?:from (?:your |the )?(?:cover.s )?edge|trim line|safe (?:zone|area)|cut off)|increase your margins/i],
    ["wrap", /(?:0?\.59|15\s*mm).*wrap|wrap on all sides/i],
    ["bleed", /insufficient bleed|(?:add|increase).*0?\.125.*(?:width|height|page|cover)|(?:background|image|artwork).*extend.*(?:trim|beyond|edge)|missing bleed|bleed (?:error|issue|is insufficient|area is too small)/i],
    ["size", /(?:trim|document|cover|page|file|interior) (?:size|dimensions?).*(?:incorrect|match|wrong|big|expected|small|large|submitted)|(?:expected|incorrect|wrong|invalid) (?:cover|page|trim|file) size|bind type|not correctly formatted as a casebound|cover layout submitted|cover (?:is |was )?(?:the )?(?:wrong|incorrect) size/i],
    ["legibility", /illegible|unreadable|text is too small/i],
    ["resolution", /resolution\b.{0,70}(?:higher|lower|greater|less) than \d+ (?:pixels per inch|ppi|dpi)|(?:low|poor|insufficient|high)[ -]resolution|resolution (?:is )?too (?:high|low)|below \d+ (?:ppi|dpi)/i],
    ["blank", /excessive blank pages|too many blank pages/i],
    ["metadata", /(?:change|correct|replace|update) (?:the |your |my )?isbn\b|misspelled|(?:author|contributor|book title|isbn).*(?:mismatch|does not match|incorrect)/i],
    ["policy", /binding type other than|trademark|book format is not supported|bundled (?:set|item)|unauthorized (?:usage|references)/i],
    ["font", /font embedding (?:problem|error|issue)|fonts? (?:weren['’]t|aren['’]t) embedded|(?:not |un)embedded (?:custom )?fonts?|fonts?.*(?:not .*embedded|must be embedded|need to be embedded|missing)|missing (?:custom )?fonts?|embed all fonts/i],
    ["icc", /embedded colou?r profiles?|\bICC\b(?: color| colour)? profiles?|ICCBased/i],
    ["ink", /(?:total )?ink (?:coverage|density|limit)|\bTAC\b.*240%/i],
    ["transparency", /transparency (?:used|group)|(?:contains?|found|detected|has) (?:live )?transparenc(?:y|ies)\b|transparenc(?:y|ies)(?: and layers)? (?:that )?(?:need|must|should|are adding|not flattened)|live transparenc|flatten (?:all )?transparen|unflattened transparen/i],
    ["color", /(?:contains?|found|convert) (?:device)?RGB|RGB (?:objects|images|colou?rs?|elements)|must be (?:in )?CMYK/i],
    ["format", /(?:file|pdf) format (?:is )?(?:wrong|incorrect|not supported)|unsupported (?:cover|interior) file/i],
    ["pdfx", /(?:not|require[sd]?|must|invalid).*PDF\/X|PDF\/X.*(?:required|not compliant|missing|failed)/i],
  ];

  // Less specific wording signals a possible cause, never a payment recommendation.
  const descriptions = [
    ["size", /(?:wrong|incorrect) (?:width|height|dimensions?)|(?:doesn['’]t|does not) match (?:the )?['"“]?document size|(?:cover|interior|file) (?:for )?size (?:issues?|problems?)|size (?:issues?|problems?) with (?:the |my )?(?:cover|interior|file)/i],
    ["spine", /\bspine (?:is |was )?(?:far )?too (?:small|narrow|wide|short|large)|(?:wraps?|across|overlap)(?: around)? (?:the |my )?spine|(?:problem|issue) with (?:the |my )?spine|(?:then|first) it was (?:the |my )?spine|(?:letters?|words?|text).*over the fold lines/i],
    ["margin", /(?:chapter|page|a) number.*cut off|outside of (?:the |my )?margins|(?:rejected|refused).*?(?:trim )?margins/i],
    ["bleed", /(?:issues?|problems?|errors?|error messages?) (?:with|on|about) (?:my |the )?bleed|bleed (?:was|is) insufficient|doesn['’]t meet (?:the )?bleed standards/i],
    ["font", /embed (?:my |the )?fonts?.*(?:reject|won['’]t accept|refus)|(?:reject|won['’]t accept).*embed(?:ded|ding)? (?:my |the )?fonts?/i],
  ];

  // Keep numbered instructions separate from page lists before splitting sentences.
  function lines(text) {
    return text.replace(/\r\n?/g, "\n").replace(/[*#•\t \u00a0\u202f]+/g, " ")
      .replace(/(ICC colou?r profiles?): *(?=we request files with no colou?r profiles)/gi, "$1\n")
      .replace(/\bpdf[ -]*x(?=[ -]?\d|\b)/gi, "PDF/X")
      .replace(/^(?:amazon kdp|kdp|ingram *spark) *[:–-] */gim, "")
      .replace(/^ *(?:[-–>]+ *)?(?:reason *: *)?["“]?(?=(?:cover|interior|nterior|manuscript)\b)/gim, "")
      .replace(/^nterior(?= *:| *$| +(?:Your|Add|Increase)\b)/gim, "Interior")
      .replace(/ +(?=(?:Cover|Interior|Manuscript):)/gi, "\n")
      .replace(/(error processing (?:interior|cover|manuscript)[.,;]?) +(?=error processing\b)/gi, "$1\n")
      .replace(/(\d[,–—-]) *\n *(?=\d)/g, "$1 ")
      .replace(/(\d)\. *(?=\d{1,2}[.)] *(?:Ensure|If|Check|Make|Increase|Add|Remove)\b)/gi, "$1.\n")
      .replace(/^ *\d{1,2}[.)] +(?=[a-z])/gim, "")
      .replace(/ +(?=(?:Cover|Interior) *:? +(?:Add|Your|Reduce|Make|Increase|Correct|Remove|The|Resize|PDF)\b)/g, "\n")
      .replace(/([.!?]) +(?=[A-Z])/g, "$1\n")
      .split("\n");
  }

  // These follow-ups explain an existing finding. Keep them visible with that finding.
  const adviceLines = {
    gutter: /^books with (?:with )?[\d,]+ pages require at least .+? (?:for the )?gutter\b/i,
    barcode: /^to ensure your barcode is scannable/i,
    resolution: /^(?:we recommend (?:color|images)|for line art|to correct, you will need to open the original images|excessively high resolution images)/i,
    icc: /^(?:choosing to proceed|note: ICC color accuracy|in addition, files containing ICC|for example, black text on an interior page|if proceeding with these files|save as PDF\/X)/i,
    bleed: /^(?:ensure the page.*sized correctly for bleed|if (?:the pages are already sized for bleed|there is content that is not intended to bleed)|interiors with bleed|all covers must be sized for bleed|to fix this, please make your cover image|this extra space ensures)/i,
    wrap: /^resize your cover.*(?:0?\.59|15 *mm)/i,
    legibility: /^(?:check all body and image text|check for these common errors|fix the errors in your manuscript and then re-upload)/i,
    size: /^(?:verify which bind type and trim size|the (?:pdf document size is noted|pdf has been resized|file submissions template document size|correct templates? document size|file has been reduced)|please (?:do not scale|submit a new file|correct and resubmit)|if the metadata is correct|a template can be downloaded)/i,
    margin: /^please ensure all elements intended to be viewable/i,
    blank: /^we allow no more than .*blank pages/i,
    template: /^these should be removed or covered up/i,
    policy: /^(?:if this ISBN was previously used|KDP offers paperback|content designed for other formats)/i,
    format: /^(?:the PDF was created in|Canva is only useful|please create your submitted PDF|if this is not an option)/i,
  };

  function noticeLevel(text) {
    if (/\bwarnings?\b|(?:may|can|choose to|choosing to) (?:still )?(?:proceed|continue)|if proceeding|optional (?:fix|correction)|can (?:be )?(?:ignore|skip)/i.test(text))
      return "warning";
    if (/\b(?:cannot|can['’]t|unable to) (?:proceed|continue|publish|process|use)|(?:was|is|has been) rejected|must (?:be corrected|fix|resolve|correct)|before (?:your book can be published|you can (?:publish|proceed))/i.test(text))
      return "blocking";
    return "unconfirmed";
  }

  function fileHeading(line) {
    if (/^\[?(?:cover(?:-spine-back cover)?|(?:content|interior|manuscript)) file error\]?:?$/i.test(line))
      return /cover/i.test(line) ? "cover" : "interior";
    if (/(?:error|issues?|messages?) (?:for|pertains to|pertains) (?:the |my |your )?(?:book['’]s )?(?:cover|interior|manuscript)\b|(?:manuscript|cover|interior) returns (?:this|an) error|^(?:and )?(?:these|this) for the (?:cover|interior)/i.test(line))
      return /\bcover\b/i.test(line) ? "cover" : "interior";
    return null;
  }

  function parse(text, choice = "auto", fileChoice = "unknown", mode = "notice") {
    const kdp = /\bKDP\b|kindle direct publishing|KDP bookshelf/i.test(text);
    const ingram = /\bingram(?:\s*sparks?)?\b|\blightning source\b/i.test(text);
    const level = noticeLevel(text);
    const platform = choice !== "auto" ? choice : kdp === ingram ? "other" : kdp ? "kdp" : "ingram";
    const issues = [], unknown = [];
    let part = "unknown", last = [];
    const mentions = new Set();
    let tentative = mode === "description";
    for (const raw of lines(text)) {
      let line = raw.trim().replace(/^[-–>]+\s*/, "").trim();
      if (!line) continue;
      const section = fileHeading(line);
      if (section) {
        part = section;
        mentions.add(section);
        last = [];
        // A lead-in may also contain the first error on the same line.
        if (!rules.some(([, pattern]) => pattern.test(line)) && !descriptions.some(([, pattern]) => pattern.test(line))) continue;
      }
      const heading = line.match(/^(?:book )?(cover|interior|manuscript)(?:\s*[:–-]\s*|\s+(?=Add|Your|Reduce|Make|Increase|Correct|Remove|The|Resize|PDF)|$)/i);
      if (heading) {
        part = heading[1].toLowerCase() === "cover" ? "cover" : "interior";
        mentions.add(part);
        last = [];
        line = line.slice(heading[0].length).trim();
      }
      if (!line || /^(?:amazon kdp|kdp|ingram *spark|kindle direct publishing|title processing error)[ .:!]*$/i.test(line)) continue;
      if (/^(?:hi|hello|dear|thanks|thank you|hope this helps|please review the (?:following )?information|to make sure your entire book meets our guidelines, please review your entire manuscript file and fix all issues|we checked your files|we have encountered an error while processing your title|we.ll review your book|learn (?:more|how)|watch our video|where possible|to update book details|if you update|for best results|you may refer|this (?:helps|prevents)|once you have|saving a new pdf|we request files with no color profiles|please convert all colors to|please address the following errors|https?:\/\/)\b/i.test(line)) continue;
      if (/^(?:you (?:may|can) (?:still )?(?:proceed|continue)(?: anyway)?|you cannot (?:proceed|continue) until this is fixed|your file was rejected)[.!]?$/i.test(line)) continue;
      const parent = last.find(i => adviceLines[i.kind]?.test(line));
      if (parent) {
        (parent.notes ??= []).push(line);
        continue;
      }
      // Suggestions and warning examples above are not evidence of a file's identity.
      if (/\b(?:cover|spine)\b/i.test(line)) mentions.add("cover");
      if (/\b(?:interior|manuscript|title page)\b/i.test(line)) mentions.add("interior");
      const refs = [...line.matchAll(/\bpages?(?:\(s\))?\s*[:#]?\s*(\d+(?![.\d]\d)(?:\s*(?:,|and|[-–—])\s*\d+)*)/gi)];
      const pages = refs.flatMap(m=>m[1].replace(/\s*[-–—]\s*/g,"–").split(/\s*(?:,|and)\s*/i));
      const diagnosticPage = last.some(i=>i.kind==="transparency") && /^page \d+: (?:black|cyan|magenta|yellow)\b.*overprint:/i.test(line);
      const pageLine = diagnosticPage || refs.length === 1 &&
        /^(?:see )?(?:examples?(?:\(s\))? (?:on )?)?(?:pdf )?$/i.test(line.slice(0, refs[0].index)) &&
        /^[.,: ]*$/.test(line.slice(refs[0].index + refs[0][0].length));
      if (!pageLine) {
        last = [];
        if (/\b(?:do not|don['’]t|never) (?:flatten|embed|convert|remove)|\b(?:does not contain|contains? no|no (?:live )?transparenc(?:y|ies)|no (?:embedded )?colou?r profiles?)\b/i.test(line) ||
            /^(?:if|no|without)\b|\b(?:no (?:issues?|errors?|problems?) with|contains? no|does not contain|not found|are permitted|are allowed|is compliant|is correct|are correct|is fine)\b/i.test(line)) {
          unknown.push(line);
          continue;
        }
        const kinds = new Set(rules.filter(([,pattern]) => pattern.test(line)).map(([kind]) => kind));
        for (const [kind, pattern] of descriptions) {
          if (!kinds.has(kind) && pattern.test(line)) {
            kinds.add(kind);
            tentative = true;
          }
        }
        if (kinds.has("transparency")) kinds.delete("flatten");
        // A spine clearance instruction isn't a separate general margin warning.
        if (kinds.has("spine") && !/(?:front|back) cover (?:text|graphics?)|text on (?:your |the )?(?:front|back) cover|outside margins?/i.test(line))
          kinds.delete("margin");
        const explicit = /\b(?:interior|manuscript)\b/i.test(line) ? "interior" :
          /\bcover\b/i.test(line) ? "cover" : part;
        for (const kind of kinds) {
          const coverOnly = ["spine","wrap"].includes(kind) || (kind==="pagecount" && /simplex covers?/i.test(line));
          const interiorOnly = kind==="gutter" || kind==="blank";
          const file = coverOnly ? "cover" : interiorOnly ? "interior" :
            explicit;
          let issue = issues.find(i=>i.kind===kind && i.part===file);
          if (!issue) {
            issue = {kind,part:file,pages:[]};
            issues.push(issue);
          }
          if (kind==="resolution" && /high[ -]resolution|(?:higher|greater) than|too high/i.test(line)) issue.high = true;
          last.push(issue);
        }
      }
      if (!last.length) unknown.push(line);
      for (const issue of last) for (const page of pages) if (!issue.pages.includes(page)) issue.pages.push(page);
    }
    // Only use an unambiguous file reference. Never infer a single file from a combined notice.
    const fallback = mentions.size === 1 ? [...mentions][0] : fileChoice;
    for (const issue of issues) {
      if (issue.part === "unknown") issue.part = fallback;
    }
    // A later heading may resolve a previously unlabelled finding for the same file.
    for (let idx = issues.length - 1; idx > 0; idx--) {
      const item = issues[idx];
      const first = issues.find(i => i.kind === item.kind && i.part === item.part);
      if (first === item) continue;
      first.pages = [...new Set([...first.pages,...item.pages])];
      if (item.notes) first.notes = [...new Set([...(first.notes || []),...item.notes])];
      if (item.high) first.high = true;
      issues.splice(idx,1);
    }
    // An isolated colour-profile alert may still allow submission.
    const optional = level === "warning" || (level !== "blocking" && issues.some(i=>i.kind==="icc"));
    return {platform, issues, unknown, tentative, level, optional, conflict:kdp && ingram && choice==="auto"};
  }

  function matches(notice, pre, platform, part, checkedPages = null) {
    if (notice.tentative || !part || notice.platform === "other" || platform !== notice.platform || notice.unknown.length || !notice.issues.length) return false;
    const signals = {
      ink: pre.max_tac_pct > 240, icc: pre.object_icc_count > 0,
      transparency: pre.transparency_issue_count > 0, color: pre.device_rgb_object_count > 0,
      font: pre.unembedded_fonts?.length > 0 && !pre.unembedded_nonstandard_fonts?.length,
      pdfx: pre.pdfx_checks_passed === false,
    };
    // A layout check alone never justifies selling a technical conversion.
    if (!notice.issues.some(i => signals[i.kind])) return false;
    return notice.issues.every(i => {
      if (i.part !== part) return false;
      const ranges = i.pages.map(p => {
        const [first, end = first] = p.split("–").map(Number);
        return [first,end];
      });
      if (!ranges.every(([a,b]) => a >= 1 && a <= b && b <= pre.page_count)) return false;
      if (signals[i.kind]) return true;
      if (platform !== "kdp" || part !== "interior" || !["bleed","margin","gutter"].includes(i.kind) ||
          checkedPages?.length !== pre.page_count) return false;
      return checkedPages.every(row => {
        if (ranges.length && !ranges.some(([a,b]) => row.page >= a && row.page <= b)) return true;
        return row.has_ink && !row.issues.some(item => item.kind !== "manual" || i.kind !== "bleed");
      });
    });
  }

  // Recommendations are attached to a finding, never inferred from the price or offer.
  function render(target, notice, zh, example = "") {
    const advice = {
      processing: zh("Open the exported PDF. Compare its actual page size and bleed with the selected trim size. Use the final page count and paper type to verify the cover dimensions.",
        "打开导出的 PDF，按成品尺寸核对实际页面尺寸和出血。请按最终页数和纸张类型核实封面尺寸。"),
      empty: zh("Empty file — reopen the exported PDF and check that its pages are visible. Export again and retry the upload.", "文件为空 · 打开导出的 PDF 确认页面可见，重新导出并上传。"),
      pagecount: zh("Page count — compare the interior count with the selected binding. For a simplex cover, export one full spread as a single page.", "页数 · 对照装订方式核对内页总数。单面封套应将完整展开图导出为一页。"),
      pixelwidth: zh("Image width — check the required pixel width and export from a sufficiently large original.", "图片宽度 · 按平台要求核对像素宽度，使用尺寸足够的原图重新导出。"),
      complexity: zh("Complex artwork — simplify vector paths or layers in a copy of the source. Check text and artwork in the proof.", "图形过于复杂 · 在源稿副本里简化矢量路径或图层，并复核样张的文字和图形。"),
      license: zh("Font permissions — confirm the permitted uses with the type provider and publisher. Conversion cannot grant rights.", "字体授权 · 向字体提供方和平台核实使用范围。格式转换无法解决授权问题。"),
      flatten: zh("Flattening requested — check which objects or layers need flattening and re-export a copy. The message does not identify a specific transparency fault.", "文件拼合 · 核实平台要求拼合哪些对象或图层，在副本上重新导出。原文未明确具体透明度问题。"),
      template: zh("Template marks — remove guides and printer marks before exporting.", "模板痕迹 · 导出前移除辅助线及印刷标记。"),
      barcode: zh("Barcode — check the ISBN and leave the template’s barcode area clear.", "条码 · 核对 ISBN，按模板留出条码区。"),
      spine: zh("Spine — get the template for the final page count and paper. Fit the lettering inside the guides.", "书脊 · 按最终页数和纸张获取模板，将文字放在书脊安全线内。"),
      gutter: zh("Gutter — check the inside margin against the final page count on both left and right pages.", "装订边 · 按最终页数核对奇偶页内侧边距。"),
      margin: zh("Safe area — move important text and artwork inside the safe lines in the original layout.", "安全区 · 在源稿中将文字及重要图形移到安全线内。"),
      wrap: zh("Hardcover wrap — check the turn-in area on the binding template.", "精装包边 · 按装订模板检查包边区域。"),
      bleed: zh("Bleed — check trim size and the upload setting. Extend edge artwork in the source where needed. Extra page area alone may leave white edges.", "出血 · 核对开本和上传选项。贴边画面需在源稿中延伸到出血线，只扩大页面仍可能留白。"),
      size: zh("Dimensions — compare the PDF to the selected trim size, binding and current template before resizing.", "尺寸 · 先按开本、装订和最新模板核对 PDF 尺寸，再决定是否调整。"),
      legibility: zh("Readability — check type size, contrast and overlapping objects in the original.", "可读性 · 检查源稿字号、对比度和遮挡。"),
      resolution: zh("Resolution — check original image quality at print size and export settings. Replace blurry images.", "分辨率 · 按印刷尺寸检查原图和导出参数，替换模糊图片。"),
      blank: zh("Blank pages — review blank runs and section breaks, then recheck page count.", "空白页 · 核对连续空页和分节符，修改后复核页数。"),
      metadata: zh("Book details — compare the title, author and ISBN across the listing, cover and interior.", "书目信息 · 逐项比对平台、封面及内页的书名、作者和 ISBN。"),
      policy: zh("Publishing rules — check the platform’s instructions directly before resubmitting.", "平台规则 · 重新提交前向平台核实具体要求。"),
      font: zh("Fonts — inspect embedding. If a custom font is missing, embed it in the source and export again.", "字体 · 检查嵌入情况。缺少自定义字体时需要从源稿嵌入并重新导出。"),
      icc: zh("ICC profiles — check for embedded object profiles and review colour changes in the proof.", "ICC 配置 · 检查对象的颜色配置，并在样张上核对色差。"),
      ink: zh("Ink coverage — compare the measured total with the printer’s limit.", "总墨量 · 将检测值与印刷方的限值比较。"),
      transparency: zh("Transparency — inspect live effects and preview the flattened output.", "透明度 · 检查透明效果，预览拼合后的画面。"),
      color: zh("Colour space — check RGB objects and confirm the intended print colours.", "色彩空间 · 检查 RGB 对象并确认目标印刷色彩。"),
      format: zh("Unsupported file — verify the accepted file types and export settings with the printer.", "文件不受支持 · 先核对平台接受的文件类型及导出设置。"),
      pdfx: zh("PDF format — confirm the requested PDF/X version before converting.", "PDF 格式 · 转换前先确认平台要求的 PDF/X 版本。"),
    };
    const files = {cover:zh("Cover","封面"),interior:zh("Interior","内页"),unknown:zh("File unspecified","文件未指明")};
    const names = {kdp:"Amazon KDP",ingram:"IngramSpark",other:zh("Platform unclear","平台未确定")};
    function add(parent, tag, text) {
      const el = document.createElement(tag);
      el.textContent = text;
      parent.append(el);
      return el;
    }
    target.replaceChildren();
    target.classList.remove("hidden");
    if (example) {
      add(target, "strong", zh("Example only · not linked to your PDF","仅为示例，不会关联你的 PDF"));
      add(target, "blockquote", example);
    }
    add(target, "strong", names[notice.platform] + " · " +
      zh(notice.issues.length + (notice.issues.length === 1 ? " finding" : " findings") + " to review", "识别到 " + notice.issues.length + " 项待核对问题"));
    if (notice.level === "warning") {
      add(target, "p", zh("Warning detected. Check whether the platform lets you proceed and review a proof before choosing a conversion.",
        "检测到警告。请先确认平台是否允许继续提交，并核对样张后再决定是否转换。"));
    } else if (notice.optional) {
      add(target, "p", zh("An ICC notice alone does not confirm a rejection. Check whether you can proceed and review print colours first.",
        "仅凭 ICC 提示无法确定已被拒稿。请先确认能否继续提交，并核对印刷色彩。"));
    } else if (notice.level === "blocking" && !notice.tentative) {
      add(target, "p", zh("The message indicates a submission block. Review every finding before resubmitting.",
        "通知显示提交受阻，请逐项核实后再提交。"));
    }
    if (notice.conflict && notice.platform === "other") {
      add(target, "p", zh("Multiple platforms are mentioned. Choose the one that sent this message.", "原文涉及多个平台，请选择本次发出通知的平台。"));
    }
    if (notice.tentative) {
      add(target, "p", zh("Possible causes only. Compare them with the original message before paying.",
        "以下为可能原因。请先与平台原文核对，暂不建议购买。"));
    }
    const list = add(target, "ol", "");
    for (const i of notice.issues) {
      const row = add(list, "li", "");
      const pages = i.pages.length ? zh(" · PDF pp. "," · PDF 页码 ") + i.pages.join(", ") : "";
      add(row, "strong", files[i.part] + pages);
      if (i.kind === "processing" && (i.part === "interior" || i.part === "cover")) {
        add(row, "p", i.part === "interior"
          ? zh("Open the interior PDF. Compare the actual page size with the trim and bleed settings, then confirm the final page count.",
            "打开内页 PDF，按成品尺寸和出血设置核对实际页面尺寸，再确认最终页数。")
          : zh("Get a new cover template for the trim size, paper type and final page count. Check the full PDF width and height, including the spine and bleed.",
            "按成品尺寸、纸张类型和最终页数获取新封面模板。核对含书脊和出血的封面 PDF 展开宽度及高度。"));
      } else add(row, "p", i.high
        ? zh("High resolution — check the printer’s upper limit and downsampling settings. Keep the original images.",
          "分辨率过高 · 核对平台上限及导出时的降采样设置，保留原图。")
        : advice[i.kind]);
      if (i.notes?.length) {
        const more = add(row, "details", "");
        add(more, "summary", zh("Related instructions","相关处理说明"));
        for (const note of i.notes) add(more, "p", note);
      }
    }
    if (notice.unknown.length) {
      const extra = add(target, "details", "");
      add(extra, "summary", zh("Check unmatched text manually","请人工核对未识别内容") + " ("+notice.unknown.length+")");
      for (const line of notice.unknown) add(extra, "p", line);
    }
    if (!notice.conflict && notice.platform === "other" && target.id === "notice-result")
      add(target, "p", zh("Choose the platform above before uploading.", "上传前请先在上方指定平台。"));
    if (notice.issues.some(i=>i.part==="unknown") && target.id==="notice-result")
      add(target, "p", zh("Choose cover or interior above for any unspecified file.", "请在上方为未指明文件的问题选择封面或内页。"));
    if (notice.issues.some(i=>i.kind==="processing")) {
      add(target, "p", zh("A processing error alone does not explain why the upload failed. Check each PDF separately for free. Hold off on payment until you know the cause.",
        "处理失败提示本身无法确定原因。请分别免费检查内页和封面 PDF，确认原因前暂缓付费。"));
    } else if (!notice.issues.length) {
      add(target, "p", zh("No specific issue identified. Check the original message with your printer before buying.", "未识别出具体问题。请先向印刷平台核实原通知，无需购买。"));
    } else {
      add(target, "p", zh("Fix layout and book details first. Check cover and interior PDFs separately. This checklist cannot confirm acceptance.", "先处理排版和书目信息，再分别检查封面与内页 PDF。此清单不能保证过审。"));
    }
  }

  return {parse, matches, render};
})();
if (typeof module !== "undefined") module.exports = InkCapNotice;

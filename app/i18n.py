"""Bilingual (EN default / ZH toggle) copy and localization helpers for InkCap."""
from __future__ import annotations

from typing import Any

from fastapi import Request, Response

SUPPORTED_LANGS = ("en", "zh")
LANG_COOKIE_NAME = "inkcap_lang"


def resolve_lang(request: Request) -> str:
    q = (request.query_params.get("lang") or "").strip().lower()
    if q in SUPPORTED_LANGS:
        return q
    c = (request.cookies.get(LANG_COOKIE_NAME) or "").strip().lower()
    if c in SUPPORTED_LANGS:
        return c
    return "en"


def attach_lang_cookie(response: Response, request: Request, lang: str) -> Response:
    q = (request.query_params.get("lang") or "").strip().lower()
    if q in SUPPORTED_LANGS:
        response.set_cookie(
            key=LANG_COOKIE_NAME,
            value=lang,
            max_age=60 * 60 * 24 * 30,
            samesite="lax",
            path="/",
        )
    return response


SEO_COPY: dict[str, dict[str, dict[str, Any]]] = {
    "en": {
        "fix-ingramspark-240-ink-limit": {
            "slug": "fix-ingramspark-240-ink-limit",
            "title": "Fix IngramSpark 240% Ink Coverage Warnings | InkCap",
            "meta_description": "Check every PDF page for total ink coverage above 240%. Find dark areas in a sample page and compare the CMYK conversion before you pay.",
            "eyebrow": "INGRAMSPARK · TOTAL INK COVERAGE",
            "h1": "Does your PDF exceed 240% ink coverage?",
            "lead": "Find the pages with too much ink. Preview one page and highlight the areas over 240%.",
            "default_preset": "ingramspark_cover",
            "guide_heading": "How to read a total ink coverage warning",
            "why_rejected": [
                "Add the cyan, magenta, yellow and black percentages at one point. A dark patch with 80% cyan, 70% magenta, 60% yellow and 90% black adds up to 300%.",
                "Check the highest reading on each page. InkCap samples every page at 100 DPI. In the preview, turn on the orange highlight to locate heavy ink on the original.",
                "If you have the source artwork, adjust the dark fills or photos and export again. Otherwise, compare the converted shadows and fine details before choosing a paid fix."
            ],
            "faqs": [
                {
                    "q": "Will IngramSpark reject every file over 240%?",
                    "a": "No. IngramSpark recommends keeping combined ink at or below 240%. Files above that level may still process, but a print issue can require a new file."
                },
                {
                    "q": "Can a CMYK PDF still have too much ink?",
                    "a": "Yes. CMYK describes the four inks. The amount of each ink used together determines coverage. Check the final PDF after exporting from Canva or your design app."
                }
            ]
        },
        "canva-to-pdf-x-1a-2001": {
            "slug": "canva-to-pdf-x-1a-2001",
            "title": "Canva PDF to PDF/X-1a:2001 for Print | InkCap",
            "meta_description": "Check a Canva PDF Print export for RGB, live transparency and missing fonts. Preview a PDF/X-1a:2001 conversion and compare page sizes for free.",
            "eyebrow": "CANVA PDF PRINT · PDF/X-1a:2001",
            "h1": "Convert a Canva PDF to PDF/X-1a:2001",
            "lead": "Check the PDF you plan to submit. See which fonts, colours or transparent layers need attention before converting.",
            "default_preset": "ingramspark_cover",
            "guide_heading": "What to check before converting a Canva PDF",
            "why_rejected": [
                "Export your design as PDF Print and check the final file. A PDF Print filename alone cannot tell you which PDF/X settings are inside.",
                "Review missing fonts first. If a custom font is missing, embed or replace it in the source design. Check transparent shadows and small type in the converted preview.",
                "Keep the existing page size if it already matches your printer’s template. Add bleed only when the artwork and the template call for it. Check the dimensions under the preview."
            ],
            "faqs": [
                {
                    "q": "Do I need to convert a PDF/X-3:2002 file?",
                    "a": "IngramSpark also lists PDF/X-3:2002. InkCap checks PDF/X-1a:2001. A missing PDF/X-1a declaration alone does not mean your file will be rejected."
                },
                {
                    "q": "Will converting to PDF/X-1a fix blurry pictures or margins?",
                    "a": "No. Replace low-resolution pictures and move text inside the safe area in the original design. Check a proof for layout and colour before printing."
                }
            ]
        },
        "fix-ingramspark-icc-profile-rejected": {
            "slug": "fix-ingramspark-icc-profile-rejected",
            "title": "IngramSpark “PDF Contains ICC Color Profiles” Fix | InkCap",
            "meta_description": "Still seeing an ICC profile warning after exporting CMYK? Check the final PDF for tagged objects and RGB artwork, then preview the colour conversion free.",
            "eyebrow": "INGRAMSPARK · CMYK AND RGB",
            "h1": "PDF contains ICC color profiles",
            "lead": "Already exported in CMYK? An image can still carry its own colour profile. Check the exact PDF you uploaded.",
            "default_preset": "ingramspark_cover",
            "guide_heading": "How to check an ICC warning after a CMYK export",
            "why_rejected": [
                "Check the cover and interior separately. The report identifies pages with RGB or ICC-tagged objects, including artwork placed inside a CMYK design.",
                "For a colour cover, review the CMYK preview. For a black and white interior, choose grayscale. Compare skin tones, shadows and black text before deciding.",
                "If you can edit the source, convert the placed artwork to the required colour space and export a fresh PDF. Recheck that file before resubmitting."
            ],
            "faqs": [
                {
                    "q": "Why do I still get an ICC warning with a CMYK file?",
                    "a": "A placed image can carry a colour profile even when the document is CMYK. Review the object-level ICC findings on the final exported PDF."
                },
                {
                    "q": "Should I remove the PDF/X output intent?",
                    "a": "An output intent describes the intended printing conditions for the document. InkCap checks it separately from profiles attached to images and other objects. Keep the required output intent when preparing PDF/X."
                }
            ]
        },
        "inkcap-vs-adobe-acrobat-preflight": {
            "slug": "inkcap-vs-adobe-acrobat-preflight",
            "title": "InkCap vs Adobe Acrobat Pro Preflight ($9 vs $22.99/mo)",
            "meta_description": "Compare InkCap ($9 one-time) vs Adobe Acrobat Pro ($22.99/mo), Enfocus PitStop, and PDF2CMYK for IngramSpark 240% ink limit and Canva PDF/X-1a fixes.",
            "eyebrow": "COMPARISON · ONE-TIME ALTERNATIVE TO ACROBAT PRO",
            "h1": "InkCap or Acrobat Pro for a one-time PDF fix?",
            "lead": "Check your file for free and compare the cost of a single repair with a subscription.",
            "default_preset": "ingramspark_cover",
            "error_quote": "“Do I really have to buy a $23/month Adobe Acrobat Pro subscription just to fix one rejected Canva PDF?”",
            "table_heading": "Side-by-side comparison for Canva → IngramSpark & Amazon KDP",
            "table_headers": ["Capability", "InkCap ($9 one-time)", "Adobe Acrobat Pro ($22.99/mo)", "Enfocus PitStop ($799+)", "Free PDF2CMYK / SWOP tools"],
            "table_rows": [
                ["Pricing model", "Free check · $9 one-time fix (no subscription)", "$22.99/mo annual contract (~$275/yr)", "$799+ / $35+/mo pro desktop plugin", "Free or ad-supported"],
                ["Strict ≤240% TAC (CGATS21 CRPC1)", "Yes — automated LittleCMS2 + pixel check", "Manual (must download & wire 240% ICC)", "Yes (manual action list)", "No — usually ~300% SWOP v2"],
                ["Preserves pure K=100% vector text", "Yes — Z-order opaque text lifting", "Yes (if configured without rasterizing)", "Yes", "Often rasterizes or converts to 4-color black"],
                ["Strips object ICC/RGB & live transparency", "Yes — strict ISO 15930-1 PDF/X-1a:2001", "Yes (multi-step Preflight profile)", "Yes", "Inconsistent; frequently leaves ICC/alpha"],
                ["KDP alternating 0\" gutter bleed", "Yes — auto-trims 4-side Canva gutter bleed", "Manual page-by-page cropping", "Scriptable", "No"],
                ["Pre-payment missing-font block", "Yes — HTTP 422 before checkout (zero charge)", "N/A", "N/A", "Silently substitutes fallback fonts"],
                ["Auditable open-source engine", "Yes — public GNU AGPLv3 on GitHub", "Closed source", "Closed source", "Closed source"],
            ],
            "why_rejected": [
                "Why free converters fail IngramSpark: generic RGB-to-CMYK converters target SWOP v2 (~300% total ink) or flatten text into blurry 4-color rich black, triggering repeat IngramSpark rejections.",
                "Why InkCap matches Acrobat Preflight for one-off books at a fraction of the cost: InkCap runs deterministic LittleCMS2 CGATS21 CRPC1 separation (≤240.0% TAC), lifts unoccluded opaque text back as pure K=100% vectors, and finalizes via sandboxed Ghostscript (-dSAFER) PDF/X-1a:2001.",
                "Built-in verification before delivery: every paid job runs an automated post-fix Ghostscript pixel audit and blocks delivery if any strict PDF/X-1a check fails.",
            ],
            "faqs": [
                {
                    "q": "What is the cheapest one-time alternative to Adobe Acrobat Pro Preflight for IngramSpark?",
                    "a": "InkCap (inkcappdf.com) offers a 100% free online preflight check and a $9 one-time PDF/X-1a:2001 fix with no recurring subscription, saving over $260/year compared to an Adobe Acrobat Pro contract when you only publish a few books a year.",
                },
                {
                    "q": "Is InkCap safe for unpublished manuscripts and worth $9?",
                    "a": "Yes. InkCap's entire server and PDF engine are open-source (GNU AGPLv3 on GitHub), conversions run in sandboxed Ghostscript (-dSAFER) subprocesses, unfixable missing-font files are blocked before payment, and files are deleted within 24 hours. Creem processes payments. We respond to refund requests within 3 business days.",
                },
                {
                    "q": "Does InkCap keep vector text sharp while clamping ink to ≤240%?",
                    "a": "Yes. Unlike naive rasterizers, InkCap lifts unoccluded opaque text blocks as crisp pure K=100% vectors on top of flattened 300 DPI CMYK backgrounds, and renders pure-vector bleed strips natively in DeviceCMYK (0/0/0/100% K verified by Ghostscript tiff32nc).",
                },
                {
                    "q": "When should I still choose Adobe Acrobat Pro or Enfocus PitStop?",
                    "a": "If you are a print production studio editing complex spot-color packaging, custom Pantone ink plates, or hundreds of manuscripts monthly, desktop Acrobat Pro or Enfocus PitStop is worth the subscription. For Canva indie authors fixing KDP/IngramSpark rejections, InkCap is faster and $9 one-time.",
                },
            ],
        },
        "canva-kdp-alternating-bleed-zero-gutter": {
            "slug": "canva-kdp-alternating-bleed-zero-gutter",
            "title": "Canva 4-Sided Bleed to KDP 0-Inch Gutter Bleed — InkCap",
            "meta_description": "Convert a 4-sided bleed Canva PDF to KDP and IngramSpark alternating 0.125-inch outer bleed, 0-inch spine gutter, and pure K=100% black text in one click.",
            "eyebrow": "KDP & INGRAMSPARK INTERIOR BLEED · 0\" SPINE GUTTER",
            "h1": "Set the right bleed for KDP book interiors",
            "lead": "Check whether a 6 × 9 in book with edge artwork needs a 6.125 × 9.25 in page.",
            "default_preset": "kdp_color_interior",
            "error_quote": "“Your interior file has bleed on the inside (binding) edge or incorrect page dimensions (expected 6.125\" × 9.25\", received 6.25\" × 9.25\").”",
            "table_heading": "Exact page-box transformation (6\" × 9\" book example)",
            "table_headers": ["Page Side", "Canva 4-Side Bleed Input", "InkCap KDP/IngramSpark Output", "TrimBox (PDF pt)", "Black Text Plate"],
            "table_rows": [
                ["Odd page (Right / Recto)", "6.25\" × 9.25\" (0.125\" all 4 sides)", "6.125\" × 9.25\" (0\" left gutter, 0.125\" right/top/bottom)", "[0, 9, 432, 657]", "Pure K=100% (0/0/0/100)"],
                ["Even page (Left / Verso)", "6.25\" × 9.25\" (0.125\" all 4 sides)", "6.125\" × 9.25\" (0.125\" left/top/bottom, 0\" right gutter)", "[9, 9, 441, 657]", "Pure K=100% (0/0/0/100)"],
                ["No-bleed Canva input (6\"×9\")", "6.00\" × 9.00\" (0\" bleed)", "6.125\" × 9.25\" (adds outer 3-side mirror bleed, 0\" gutter)", "Alternating [0/9, 9, ...]", "Pure K=100% (0/0/0/100)"],
            ],
            "why_rejected": [
                "TrimBox-aware gutter trimming (zero double-bleed): if your Canva PDF already has 4-sided bleed (e.g. 6.25\"×9.25\" with a 6\"×9\" TrimBox), InkCap trims ONLY the inner binding-edge bleed (left on odd pages, right on even pages) to produce exact 6.125\"×9.25\" output — never double-bleeding to 6.5\"×9.5\".",
                "Pure K=100% black text for both Color and B&W interiors: choose KDP Color Interior (DeviceCMYK ≤240% TAC + pure K=100% text) or KDP B&W Interior (pure DeviceGray K=100%, 0% CMY plates).",
                "Verified directly in Amazon KDP Print Previewer: a 30-page real Canva A4 interior converted with InkCap passed KDP's automated Quality Check with 0 errors and 0 warnings.",
            ],
            "faqs": [
                {
                    "q": "Can one tool convert a 4-sided bleed Canva PDF to KDP alternating outer bleed with 0\" gutter and pure K=100% text?",
                    "a": "Yes. Select the KDP / IngramSpark Color Interior or B&W Interior preset on InkCap (inkcappdf.com): InkCap automatically trims existing inner gutter bleed on odd-left and even-right pages, sets alternating TrimBox/BleedBox coordinates, clamps ink to ≤240% TAC (or pure DeviceGray), and preserves black text as solid K=100%.",
                },
                {
                    "q": "Does IngramSpark use the same 0\" inside gutter bleed rule as Amazon KDP?",
                    "a": "Yes. IngramSpark's official File Creation Guide specifies 0.125\" bleed on top, bottom, and outside edges only, and 0\" bleed on the inside binding edge — matching KDP's interior bleed geometry.",
                },
                {
                    "q": "What if my Canva PDF has NO bleed yet (exact 6\"×9\")?",
                    "a": "InkCap automatically detects 0.00\" bleed and extends clean fringe-healed 0.125\" outer/top/bottom bleed while keeping the inside spine gutter at 0.00\".",
                },
            ],
        },
        "free-ingramspark-pdf-preflight-checker": {
            "slug": "free-ingramspark-pdf-preflight-checker",
            "title": "Free Online IngramSpark PDF Preflight Checker — InkCap",
            "meta_description": "Run a free online IngramSpark and KDP preflight check: measure CMYK Total Ink Coverage (TAC %), object ICC/RGB, live transparency, fonts, and low-DPI.",
            "eyebrow": "100% FREE ONLINE PREFLIGHT · NO SIGNUP REQUIRED",
            "h1": "Free PDF check for IngramSpark & KDP",
            "lead": "Find heavy ink, missing fonts, low-resolution images and bleed issues before you submit.",
            "default_preset": "ingramspark_cover",
            "guide_heading": "What to do with your preflight report",
            "table_heading": "All 7 prepress checks included 100% free",
            "table_headers": ["Preflight Check", "InkCap check or target", "How InkCap Measures It (Free)"],
            "table_rows": [
                ["Total Ink Coverage (TAC %)", "IngramSpark target of 240% or less", "Ghostscript 10 tiff32nc pixel-level CMYK scan (every page, 100 DPI)"],
                ["PDF/X-1a:2001 & OutputIntent", "PDF 1.3 + GTS_PDFX OutputIntent", "Inspects header version, DocInfo GTS_PDFX keys, and root /OutputIntents"],
                ["Object-level /ICCBased & RGB", "0 object ICC profiles, 0 DeviceRGB/CalRGB/Lab", "Recursive resource & XObject scan across every page stream"],
                ["Live transparency constructs", "0 alpha / SMask / blend modes / transparency groups", "Scans /ExtGState ca/CA/BM, /SMask, and /Group /S /Transparency"],
                ["Font embedding & Base-14 check", "100% embedded fonts (no silent substitution)", "Classifies Base-14 vs missing custom fonts; blocks unfixable files before checkout"],
                ["TrimBox, BleedBox & existing bleed", "Exact trim + 0.125\" bleed (no double-bleed)", "Compares MediaBox, CropBox, BleedBox & TrimBox in inches"],
                ["Low-DPI source photos", "≥ 300 DPI recommended (flags <285 DPI)", "Computes exact effective placement DPI (width_px / placed_in) per image"],
            ],
            "why_rejected": [
                "Upload your cover and interior separately. InkCap renders every page on the server at 100 DPI to measure total ink coverage.",
                "Choose your publishing platform and review flagged pages. Missing custom fonts and blurry images need attention in the source file.",
                "Compare a single converted page for free. Check the final page size against your printer’s template before ordering a conversion."
            ],
            "faqs": [
                {
                    "q": "Is the online IngramSpark preflight check completely free?",
                    "a": "Yes. Checking Total Ink Coverage (TAC %), object ICC/RGB profiles, live transparency, unembedded fonts, bleed boxes, and low-DPI photos is 100% free with no account required. You only pay $9 one-time if you choose to run the automated PDF/X-1a fix and download the converted file.",
                },
                {
                    "q": "How many pages does the free TAC % check inspect?",
                    "a": "InkCap measures CMYK ink coverage on every page at 100 DPI. This checks the rendered pixels at that resolution and does not certify printer acceptance.",
                },
                {
                    "q": "Will my PDF stay private during the free check?",
                    "a": "Yes. Uploaded PDFs are isolated under a random private token, never shared or used for AI training, and automatically deleted from server disk within 24 hours.",
                },
            ],
        },
    },
    "zh": {
        "fix-ingramspark-240-ink-limit": {
            "slug": "fix-ingramspark-240-ink-limit",
            "title": "IngramSpark 240% 总墨量检查与修复 | InkCap",
            "meta_description": "逐页检测 PDF 的 CMYK 总墨量，在样页中标出超过 240% 的区域，对比转换前后的暗部细节。",
            "eyebrow": "INGRAMSPARK · CMYK 总墨量",
            "h1": "PDF 总墨量超过 240% 了吗？",
            "lead": "找出墨量超过 240% 的页面，在单页预览中标出超限区域。",
            "default_preset": "ingramspark_cover",
            "guide_heading": "如何判断总墨量是否超限",
            "why_rejected": [
                "把同一点的青、品红、黄、黑四色墨量相加。例如 80%、70%、60% 和 90% 合计为 300%。",
                "报告按 100 DPI 渲染每一页并列出墨量峰值。打开样页预览中的橙色标记，可以查看原稿超限位置。",
                "有源文件时，先调整深色填充或照片并重新导出。只有 PDF 时，可以先比较转换前后的阴影和细节，再决定是否购买。"
            ],
            "faqs": [
                {
                    "q": "超过 240% 一定会被退回吗？",
                    "a": "不一定。IngramSpark 建议总墨量不超过 240%。超限文件可能通过处理，但印刷出现问题时仍可能需要重新提交。"
                },
                {
                    "q": "已经导出 CMYK，为什么还会超限？",
                    "a": "CMYK 说明使用哪四种油墨。总墨量取决于同一点上四种油墨的用量之和，应以最终导出的 PDF 为准。"
                }
            ]
        },
        "canva-to-pdf-x-1a-2001": {
            "slug": "canva-to-pdf-x-1a-2001",
            "title": "Canva 印刷 PDF 转 PDF/X-1a:2001 | InkCap",
            "meta_description": "免费检查 Canva 印刷 PDF 中的 RGB、透明效果和未嵌入字体。预览 PDF/X-1a:2001 转换效果并核对页面尺寸。",
            "eyebrow": "CANVA 印刷 PDF · PDF/X-1a:2001",
            "h1": "将 Canva PDF 转为 PDF/X-1a:2001",
            "lead": "上传准备提交的文件，先检查字体、颜色和透明效果，再决定是否转换。",
            "default_preset": "ingramspark_cover",
            "guide_heading": "转换 Canva 文件前要检查什么",
            "why_rejected": [
                "在 Canva 中选择印刷 PDF 并导出。仅凭文件名无法判断 PDF/X 设置，应检查导出的最终文件。",
                "先核对未嵌入字体。如果缺少自定义字体，请在源文件中嵌入或替换。预览时留意阴影、透明效果和小字。",
                "文件尺寸与印刷模板一致时，选择保持尺寸。仅在画面和模板需要时添加出血，再核对预览下方的尺寸。"
            ],
            "faqs": [
                {
                    "q": "已经是 PDF/X-3:2002，还需要转换吗？",
                    "a": "IngramSpark 也列出了 PDF/X-3:2002。InkCap 检查的是 PDF/X-1a:2001，缺少这一声明不代表文件一定会被拒收。"
                },
                {
                    "q": "能自动修复模糊图片和页边距吗？",
                    "a": "不能。请在源文件中更换低清图片、把文字移入安全区，并在印刷前核对样书的排版和颜色。"
                }
            ]
        },
        "fix-ingramspark-icc-profile-rejected": {
            "slug": "fix-ingramspark-icc-profile-rejected",
            "title": "IngramSpark 报错 PDF Contains ICC Color Profiles | InkCap",
            "meta_description": "已经导出 CMYK 仍收到 ICC 提示？免费检查 PDF 的对象级 ICC 配置和 RGB 图像，预览颜色转换效果。",
            "eyebrow": "INGRAMSPARK · CMYK 与 RGB",
            "h1": "PDF 包含 ICC 色彩配置文件",
            "lead": "已导出 CMYK 仍提示 PDF CONTAINS ICC COLOR PROFILES？图片可能还带有独立的色彩配置，请检查提交的那份文件。",
            "default_preset": "ingramspark_cover",
            "guide_heading": "如何排查 CMYK 文件中的 ICC 提示",
            "why_rejected": [
                "分开检查封面和内页。即使文档采用 CMYK，置入的图片也可能保留 RGB 或独立的 ICC 配置。",
                "彩色封面请查看 CMYK 预览，黑白内页可选择灰度。重点对比肤色、暗部和黑色文字。",
                "有源文件时，先把置入图片转换到印刷方指定的色彩空间，再重新导出 PDF 并复检。"
            ],
            "faqs": [
                {
                    "q": "已经是 CMYK，为何还有 ICC 提示？",
                    "a": "页面中的图像仍可能带有色彩配置。请核对最终文件报告中的对象级 ICC 检测结果。"
                },
                {
                    "q": "需要删除 PDF/X 输出意图吗？",
                    "a": "输出意图描述整个文档的目标印刷条件。InkCap 将它与图片等对象附带的配置分开检查，制作 PDF/X 时应保留所需的输出意图。"
                }
            ]
        },
        "inkcap-vs-adobe-acrobat-preflight": {
            "slug": "inkcap-vs-adobe-acrobat-preflight",
            "title": "InkCap vs Adobe Acrobat Pro 印前修复对比（$9 买断 vs 包月）",
            "meta_description": "InkCap（$9 一次性）对比 Adobe Acrobat Pro（$22.99/月）、Enfocus PitStop 与免费在线转 CMYK 工具：240% 总墨量、矢量保字与 IngramSpark 过审实测。",
            "eyebrow": "工具对比 · ACROBAT PRO 平价买断替代方案",
            "h1": "单次修复选 InkCap 还是 Acrobat Pro？",
            "lead": "先免费检查，再比较单次修复和订阅成本。",
            "default_preset": "ingramspark_cover",
            "error_quote": "“只为修好一份被 IngramSpark 拒稿的 Canva PDF，真的必须花 $275 买一年 Adobe Acrobat Pro 吗？”",
            "table_heading": "Canva → IngramSpark / KDP 核心能力横向对比",
            "table_headers": ["核心指标", "InkCap（$9 一次性）", "Adobe Acrobat Pro（$22.99/月）", "Enfocus PitStop（$799+）", "免费 PDF2CMYK / 在线工具"],
            "table_rows": [
                ["收费模式", "预检免费 · $9 单次买断（无订阅）", "$22.99/月按年合约（约 $275/年）", "$799+ 专业印前插件", "免费或带广告"],
                ["严格 ≤240% 总墨量（CGATS21）", "全自动 LittleCMS2 + 像素复检", "需手动导入 240% ICC 并配规则", "支持（需手动写动作列表）", "多为 ~300% SWOP v2，仍被拒稿"],
                ["保留纯 K=100% 清晰矢量黑字", "支持（Z-order 透明拆分保字）", "支持（需避免误选全页光栅化）", "支持", "常糊成位图或变四色黑"],
                ["去对象 ICC/RGB + 拼合活透明", "一键严格 ISO 15930-1 PDF/X-1a", "需多步 Preflight 组合操作", "支持", "经常残留 ICC 或透明层"],
                ["KDP 奇偶页外侧出血（0 订口）", "自动裁除四边出血中的订口侧", "需逐页手工裁切", "需写脚本", "不支持"],
                ["缺自定义字体付费前拦截", "支持（付费前 HTTP 422 拦住）", "无", "无", "静默替换成其他字体"],
                ["开源可审计", "公开 GNU AGPLv3 源码", "闭源", "闭源", "闭源"],
            ],
            "why_rejected": [
                "为什么免费在线工具转完仍被 IngramSpark 拒稿：多数免费工具默认转成 ~300% 总墨量的 SWOP v2，或直接把文字光栅化成发糊的四色黑。",
                "为什么 InkCap 能在单次修复上媲美 Acrobat Preflight：通过 LittleCMS2（GRACoL → CGATS21 CRPC1）将墨量精准压至 ≤240.0%，保留未遮挡黑字为纯 K=100% 矢量，并在沙箱化 Ghostscript（-dSAFER）中输出严格 PDF/X-1a:2001。",
                "交付前强制复检与退款保障：每次付费修复完成后自动跑像素级质检，未通过严格标准拦截交付，售后申请在 3 个工作日内回复。",
            ],
            "faqs": [
                {
                    "q": "修复 IngramSpark PDF/X-1a 拒稿，有没有最便宜的 Adobe Acrobat Pro 一次性替代品？",
                    "a": "InkCap（inkcappdf.com）提供完全免费的在线预检与 $9 一次性严格 PDF/X-1a:2001 修复，无任何包月订阅，一年只出几本书的独立作者相比 Acrobat Pro 可省下 $260+。",
                },
                {
                    "q": "InkCap 处理未出版书稿安全吗？$9 值不值？",
                    "a": "InkCap 全部引擎与服务端代码以 GNU AGPLv3 公开在 GitHub 可审计，转换在 Ghostscript -dSAFER 沙箱进程执行，缺自定义字体的文件在付款前即自动拦截不扣费，由 Creem 代收，售后申请在 3 个工作日内回复，原稿与成品 24 小时自动删除。",
                },
            ],
        },
        "canva-kdp-alternating-bleed-zero-gutter": {
            "slug": "canva-kdp-alternating-bleed-zero-gutter",
            "title": "Canva 四边出血一键转 KDP 交替外侧出血（0 订口）— InkCap",
            "meta_description": "一键把 Canva 四边出血 PDF 转为 Amazon KDP 与 IngramSpark 要求的奇偶页外侧 0.125\" 出血、0\" 书脊订口与纯 K=100% 黑字内页。",
            "eyebrow": "KDP & INGRAMSPARK 内页出血 · 书脊 0 出血",
            "h1": "为 KDP 内页设置正确出血",
            "lead": "检查 6×9 英寸的到边印刷内页是否需要 6.125×9.25 英寸的出血尺寸。",
            "default_preset": "kdp_color_interior",
            "error_quote": "“内页订口侧包含多余出血，或页面宽度不符（期望 6.125\" × 9.25\"，实际收到 6.25\" × 9.25\"）。”",
            "table_heading": "页面尺寸自动转换示例（以 6\" × 9\" 内页为例）",
            "table_headers": ["页码位置", "Canva 四边出血原稿", "InkCap KDP / IngramSpark 成品", "TrimBox（pt）", "黑字分色"],
            "table_rows": [
                ["奇数页（右页 / Recto）", "6.25\" × 9.25\"（四边各 0.125\"）", "6.125\" × 9.25\"（左订口 0\"，右/顶/底 0.125\"）", "[0, 9, 432, 657]", "纯 K=100%（0/0/0/100）"],
                ["偶数页（左页 / Verso）", "6.25\" × 9.25\"（四边各 0.125\"）", "6.125\" × 9.25\"（左/顶/底 0.125\"，右订口 0\"）", "[9, 9, 441, 657]", "纯 K=100%（0/0/0/100）"],
                ["无出血原稿（6\" × 9\"）", "6.00\" × 9.00\"（0\" 出血）", "6.125\" × 9.25\"（仅外三边镜像补出血，订口 0\"）", "奇偶交替 [0/9, 9, ...]", "纯 K=100%（0/0/0/100）"],
            ],
            "why_rejected": [
                "智能识别已有 TrimBox 裁除订口侧出血：不会把 6.25\"×9.25\" 重复加出血变成 6.5\"×9.5\"，而是精准裁掉奇数页左侧与偶数页右侧订口出血，输出规范 6.125\"×9.25\"。",
                "彩印与黑白内页均保纯 K=100% 黑字：支持 KDP 彩色内页（DeviceCMYK ≤240% + 纯黑字）与 KDP 黑白内页（纯 DeviceGray K=100%）。",
                "已通过 Amazon KDP 官方 Print Previewer 真实 30 页 A4 Canva 书稿实测，0 报错 0 警告。",
            ],
            "faqs": [
                {
                    "q": "有没有单一工具能一键把 Canva 四边出血转成 KDP 交替外侧出血、0 订口和纯 K=100% 黑字？",
                    "a": "有。在 InkCap（inkcappdf.com）上传 PDF 后选择 KDP 彩色或黑白内页预设，即可一步完成订口出血裁除、奇偶页外侧出血框写入、≤240% 压墨与纯 K=100% 黑字保留。",
                },
            ],
        },
        "free-ingramspark-pdf-preflight-checker": {
            "slug": "free-ingramspark-pdf-preflight-checker",
            "title": "免费在线 IngramSpark PDF 印前预检工具（总墨量 / ICC / DPI）— InkCap",
            "meta_description": "100% 免费免注册在线 IngramSpark & KDP 印前检测：实测 CMYK 总墨量（TAC %）、对象 ICC/RGB、活透明层、字体嵌入、出血框与低 DPI 图片。",
            "eyebrow": "100% 免费在线预检 · 免注册账号",
            "h1": "免费检查 IngramSpark 和 KDP 书稿",
            "lead": "提交前先检查墨量、字体、低分辨率图片和出血。",
            "default_preset": "ingramspark_cover",
            "guide_heading": "如何使用预检报告",
            "table_heading": "免费预检包含 7 项检查",
            "table_headers": ["检测项", "InkCap 检查项或目标", "InkCap 免费检测方式"],
            "table_rows": [
                ["总墨量（TAC %）", "IngramSpark 建议不超过 240%", "Ghostscript 10 tiff32nc 像素级实测（逐页检测，100 DPI）"],
                ["PDF/X-1a:2001 与 OutputIntent", "PDF 1.3 + GTS_PDFX 输出意图", "校验版本头、DocInfo 与 Root /OutputIntents"],
                ["对象级 /ICCBased 与 RGB", "0 个对象 ICC，0 个 RGB/Lab", "递归扫描全部页面与 XObject 色彩空间"],
                ["活透明层", "0 透明度 / SMask / 混合模式", "全量扫描 /ExtGState ca/CA/BM、/SMask 与透明组"],
                ["字体嵌入与自定义字体检查", "100% 嵌入字体且不可静默替换", "区分 Base-14 与缺失外部字体，无法自动嵌入者在付费前直接拦截"],
                ["TrimBox / BleedBox 出血框", "精准裁切框 + 0.125\" 出血", "比对 MediaBox / CropBox / BleedBox / TrimBox 尺寸"],
                ["低分辨率图片预警", "建议 ≥300 DPI（<285 DPI 告警）", "按原图像素 ÷ 实际印刷英寸计算每张图真实有效 DPI"],
            ],
            "why_rejected": [
                "封面和内页请分别上传。InkCap 在服务器上按 100 DPI 渲染每一页并测量总墨量。",
                "选择出版平台，逐页核对标记。缺少自定义字体或图片模糊时，请先修改源文件。",
                "免费预览一页转换效果。购买前请对照印刷模板确认页面尺寸。"
            ],
            "faqs": [
                {
                    "q": "这个在线 IngramSpark 预检工具真的完全免费吗？",
                    "a": "免费检查无需注册。只有选择转换为 PDF/X-1a 并下载成品时，才按每份 9 美元收费。",
                },
                {
                    "q": "免费检测会检查多少页的总墨量？",
                    "a": "InkCap 按 100 DPI 渲染并检测每一页。结果只反映这一分辨率下的墨量，无法保证印刷平台接收文件。",
                },
                {
                    "q": "预检时文件会上传吗？",
                    "a": "文件会上传至服务器进行检测，最长保留 24 小时。请妥善保管任务链接。",
                },
            ],
        },
    },
}


def get_copy(lang: str, *, brand: str, price_display: str, ttl_hours: int, max_upload_mb: int, max_pages: int) -> dict[str, Any]:
    if lang == "zh":
        return {
            "html_lang": "zh-CN",
            "nav_ink": "240% 墨量上限",
            "nav_pdfx": "转 PDF/X-1a:2001",
            "nav_icc": "去 ICC / RGB",
            "page_title_home": f"{brand} — Canva 转 IngramSpark / KDP PDF/X-1a 免费预检与一键修复",
            "meta_desc_home": "免费即时检测 Canva PDF 是否触发 IngramSpark / KDP 拒稿：240% 总墨量、内嵌 ICC/RGB、活透明层、缺失出血；一次付费一键转严格 PDF/X-1a:2001。",
            "hero_eyebrow": "书稿印前检查",
            "hero_h1": "Canva 书稿被 IngramSpark 或 KDP 退回了？",
            "hero_lead_pre": "先",
            "hero_lead_strong1": "免费检查",
            "hero_lead_mid": "墨量、颜色和字体，付款前可预览一页修复效果。",
            "hero_lead_strong2": f"每份修复 {price_display}",
            "hero_lead_post": "，无需注册，无订阅。",
            "step1_badge": "免费检查 · 无需注册",
            "drop_title_pre": "拖放 PDF 到这里，或",
            "drop_title_link": "选择文件",
            "drop_sub_2": f"最大 {max_upload_mb} MB · 最多 {max_pages} 页 · {ttl_hours} 小时内删除",
            "loading_title_init": "正在使用 Ghostscript 与 pikepdf 检测 PDF…",
            "loading_sub_init": "正在逐页检查，长文件可能需要更多时间。",
            "err_default": "处理出错，请重试。",
            "btn_retry": "换一个 PDF 重试",
            "verdict_default": "预检结果",
            "btn_new_file": "检测其他文件",
            "defects_heading": "InkCap 技术检查明细",
            "warnings_heading": "印前提醒与低分辨率图片预警",
            "low_dpi_honest": "诚实提醒：PDF 格式转换无法凭空补回低分辨率（<285 DPI）照片缺失的像素。如果上方有低清图片警告，建议印前先回 Canva 替换为更高清的原图。",
            "step2_badge": "第 2 步 · 按次一键修复",
            "checkout_title": "获取修复后的 PDF",
            "checkout_desc": "按你选择的尺寸和颜色转换为 PDF/X-1a，整份文件通过 InkCap 复检后即可下载。",
            "price_sub": "单次买断 · 无订阅",
            "btn_checkout": f"前往结算 · {price_display} 单次",
            "checkout_footnote": "通过 Creem 一次性支付。完成后返回本页查看处理进度并下载文件。",
            "ready_badge": "已通过严格 PDF/X-1a:2001 复检 · 可下载",
            "ready_title": "修复完成，已通过 InkCap 复检，请在送印前核对版面",
            "btn_download": "立即下载修复后的 PDF/X-1a",
            "ready_ttl": f"下载链接保留 {ttl_hours} 小时，到期后服务器将自动永久销毁原文件与成品。",
            "ready_low_dpi_title": "印前提醒：以下原图分辨率低于 285 DPI（格式转换无法补回缺失像素，建议印前在 Canva 换高清原图）：",
            "paid_failed_badge": "已付款 · 质检拦截 / 转换异常（请勿重复付费）",
            "paid_failed_title": "您的订单已付款成功，但本文件未能自动通过严格 PDF/X-1a 质检",
            "paid_failed_help": "请勿重复支付！请保存下方的任务编号 / Creem 订单号联系客服，我们会在 3 个工作日内回复，按条款提供免费人工修复或全额退款。",
            "unfixable_badge": "付费前主动拦截 · 未产生任何扣费",
            "unfixable_title": "检测到未嵌入的外部自定义字体，请先重新导出后再修复",
            "unfixable_help": "您的 PDF 内缺少以下字体的字形数据，任何云端自动转换都只能用近似字体强行替换，导致成书排版走样。为了避免让您白花钱，系统已隐藏付费入口：请回到 Canva（导出“PDF 打印”并勾选拼合/嵌入字体）、Word（选项 → 保存 → 将字体嵌入文件）或 InDesign 重新导出，再免费重新检测。",
            "recent_title": "本机最近检测记录（24 小时内可一键恢复）：",
            "recover_summary": "已经付款但关掉了页面？凭 Creem 订单号自助找回下载",
            "recover_placeholder": "输入 Creem 邮件回执里的订单号（如 ord_...）",
            "recover_btn": "找回下载",
            "proof_cards": [
                {
                    "label": "总墨量压控",
                    "title": "精准压墨至 ≤240.0%",
                    "body": "通过 LittleCMS2（CGATS21 CRPC1）将 Canva 295%–360% 的重墨富黑重分色至 ≤240%，同时保持正文纯 K=100% 黑字不变灰、不叠四色。",
                },
                {
                    "label": "矢量保字",
                    "title": "文字绝不糊成位图",
                    "body": "自动分离未遮挡的不透明文字并作为纯矢量层叠回 300 DPI CMYK 拼合背景之上，同时嵌入全部字体。",
                },
                {
                    "label": "标准出血框",
                    "title": "封面 & KDP 内页精准出血",
                    "body": "自动补齐四边 0.125 英寸镜像出血，或 KDP 奇偶页外侧出血（书脊 0 出血），严格写入 TrimBox/BleedBox 且不加裁切线。",
                },
            ],
            "faq_title": "常见问题",
            "faqs": [
                {
                    "q": "为什么很多免费在线 PDF 转换器转完还是会被 IngramSpark 拒稿？",
                    "a": "绝大多数免费工具只做简单的 SWOP v2 转换（总墨量仍高达 ~300%），或者残留对象级 /ICCBased sRGB 配置文件与未拼合透明层。InkCap 按 PDF/X-1a:2001 和总墨量 ≤240% 检查。IngramSpark 也列出了 PDF/X-3:2002。",
                },
                {
                    "q": "只检查文件哪里有问题，需要花钱或注册吗？",
                    "a": "完全不需要。上传后即可免费看到完整的像素级总墨量（TAC %）、ICC/RGB 数量、透明层数量、字体嵌入状态与低分辨率图片预警，免注册登录。",
                },
                {
                    "q": "我的书稿文件转换完会怎么处理？",
                    "a": "原文件与转换成品仅绑定在随机私有令牌下供你本人下载，并在 " + str(ttl_hours) + " 小时内自动从磁盘彻底删除。",
                },
                {
                    "q": "这是包月订阅吗？",
                    "a": f"不是。每份需要修复的文件仅需 {price_display} 单次付费（Creem 结账），先免费看清全部问题，再决定是否付费。",
                },
                {
                    "q": "InkCap 安全可靠吗？如何验证压墨后文字依然清晰？",
                    "a": "InkCap 全部核心引擎与服务端代码以 GNU AGPLv3 开源发布在 GitHub 上供任何人审计；转换在 Ghostscript -dSAFER 沙箱进程执行，交付前必过像素级严格质检（并在 Amazon KDP 官方 Print Previewer 实测 0 报错通过），若未通过质检则阻断交付，售后申请在 3 个工作日内回复。",
                },
            ],
            "benchmarks_title": "真实 Canva 书稿公开实测基准（可复现）",
            "benchmarks_sub": "以下数据均来自公开真实 Canva 导出文件在 InkCap（Ghostscript 10 `-dSAFER` + LittleCMS2 CGATS21 CRPC1）上的实测结果：",
            "benchmarks_headers": ["真实测试样本", "修复前缺陷（Canva 原稿）", "修复后结果（PDF/X-1a:2001）", "官方印刷验证"],
            "benchmarks_rows": [
                ["30 页 Canva A4 彩色手册", "TAC 297.3% · 41 RGB · 181 活透明", "TAC 239.2% · 0 ICC/RGB/透明 · 保留 1,247 矢量词", "Amazon KDP Print Previewer 0 报错 / 0 警告"],
                ["21 页 Canva A4 杂志", "TAC 297.3% · 59 对象 ICC · 257 活透明", "TAC 240.0% · 0 ICC/RGB/透明 · 0 语法警告", "严格通过 PDF/X-1a:2001 像素级复检"],
                ["纯矢量 K=100% 满版黑底封面", "四色出血易污染或缺失出血框", "出血条 tiff32nc 实测 C0/M0/Y0/K100% 纯黑", "纯黑零四色污染 · TrimBox 精准保留"],
                ["含未嵌入自定义字体 PDF", "缺失 Montserrat-Bold 等字形数据", "付费前 HTTP 422 主动拦截（不扣费）", "杜绝静默替换字体导致成书排版走样"],
            ],
            "seo_explain_heading": f"为什么 IngramSpark 会拒收这份 Canva 文件，以及 {brand} 如何修复",
            "seo_cta_summary": "已通过真实 Canva RGB 与 Pro CMYK 导出实测：0 对象 ICC、0 RGB、0 透明层、0 未嵌字体、总墨量 ≤240.0%。",
            "seo_cta_btn": "回到上方上传 PDF ↑",
            "footer_desc": "专注 Canva → IngramSpark / Amazon KDP 的确定性印前预检与 PDF/X-1a:2001 转换工具。",
            "footer_meta_1": f"文件全自动处理并在 {ttl_hours} 小时内从服务器彻底删除，免注册账号。底层引擎基于",
            "footer_agpl_link": "开源 AGPLv3 印前引擎（Ghostscript + PyMuPDF + LittleCMS2）",
            "footer_period": "。",
            "aria_nav": "报错修复指南",
            "aria_lang": "切换语言",
            "aria_tool": "PDF 印前预检与修复工具",
            "aria_proof": "InkCap 核心修复能力",
            "footer_support": "技术支持：",
            "footer_disclaimer": f"透明定价：免费印前检测；仅在你需要下载转换后的 PDF/X-1a 成品时收取 {price_display} 一次性费用（无订阅）。{brand} 是独立印前工具，与 Canva、IngramSpark 或 Amazon KDP 无任何隶属或授权关系。",
            "footer_links": [
                ("/free-ingramspark-pdf-preflight-checker", "免费 IngramSpark 预检"),
                ("/inkcap-vs-adobe-acrobat-preflight", "InkCap vs Acrobat 对比"),
                ("/canva-kdp-alternating-bleed-zero-gutter", "KDP 交替出血 / 0 订口"),
                ("/fix-ingramspark-240-ink-limit", "修复 240% 总墨量报错"),
                ("/canva-to-pdf-x-1a-2001", "Canva 转 PDF/X-1a:2001"),
                ("/fix-ingramspark-icc-profile-rejected", "修复 ICC 色彩配置拒稿"),
                ("/privacy", "隐私政策"),
                ("/terms", "服务条款与退款政策"),
            ],
            "legal_privacy": {
                "eyebrow": "隐私与书稿安全",
                "title": f"隐私政策 — {brand}",
                "meta_description": f"{brand} 隐私政策：上传 PDF 仅用于印前检测与转换，{ttl_hours} 小时自动永久销毁。",
                "h1": "隐私政策（Privacy Policy）",
                "updated": "最后更新：2026-12-09",
                "back_home": "← 返回首页",
                "sections": [
                    {
                        "heading": "1. 我们收集哪些数据",
                        "paragraphs": [
                            f"你上传的 PDF 书稿仅用于在服务器上执行即时的印前预检与 PDF/X-1a:2001 格式转换。原文件与转换成品均绑定在随机私有令牌下，并在 {ttl_hours} 小时内从服务器磁盘自动永久删除。",
                            "我们不会将你的书稿内容用于 AI 模型训练、广告投放或向任何第三方出售、共享。",
                        ],
                    },
                    {
                        "heading": "2. 技术日志与防滥用限流",
                        "paragraphs": [
                            "为防止恶意刷量与服务器过载，我们会使用服务端随机加盐后的单向 SHA-256 哈希处理来访 IP 地址用于小时频控与匿名漏斗统计，不存储明文 IP 地址。",
                            "每次打开检测页面都会生成一个随机编号，用于汇总页面停留、交互和该页发起的检测。仅记录是否有交互或连续可见 10 秒，以及是否疑似自动访问，不记录按键内容、点击位置或完整浏览器标识。",
                            "浏览器使用 inkcap_lang 记住语言偏好，localStorage 保留 24 小时内的任务恢复记录。sessionStorage 在当前标签页最多保留 24 小时的来源、媒介、活动及入口页标签，用于汇总访问和转化。你可随时清除这些记录。",
                        ],
                    },
                    {
                        "heading": "3. 支付处理（Creem）",
                        "paragraphs": [
                            "所有付费交易均由我们的 Merchant of Record 合作方 Creem 安全处理。本服务不收集、不接触、也不存储你的银行卡号或完整支付凭证；我们仅保存 Creem 回调中的订单号（Order ID）以解锁下载与支持自助找回。",
                        ],
                    },
                    {
                        "heading": "4. 欧盟（GDPR）及全球用户权利",
                        "paragraphs": [
                            "由于书稿文件在 24 小时内自动销毁且免注册账号，如你希望提前立即删除特定任务文件或查询/删除与订单号关联的记录，请凭任务编号（Job ID）或 Creem 订单号联系页脚客服邮箱，我们将在 3 个工作日内处理。",
                        ],
                    },
                ],
            },
            "legal_terms": {
                "eyebrow": "服务条款与退款保障",
                "title": f"服务条款与退款政策 — {brand}",
                "meta_description": f"{brand} 服务条款、{price_display} 一次性定价说明与退款条款。售后申请在 3 个工作日内回复。",
                "h1": "服务条款与退款政策（Terms & Refunds）",
                "updated": "最后更新：2026-12-09",
                "back_home": "← 返回首页",
                "sections": [
                    {
                        "heading": "1. 服务范围与透明定价",
                        "paragraphs": [
                            f"{brand} 提供免费的 PDF 印前缺陷检测服务，以及 {price_display} 美元一次性按份买断的 PDF/X-1a:2001 自动转换服务（无订阅、无自动续费）。",
                            "本工具对上传文件执行压墨（≤240% TAC）、去除对象级 ICC/RGB、透明层拼合、裁切/出血框处理与字体嵌入核验；本工具不提供自动书脊宽度计算、封底排版设计，亦无法凭空提升低分辨率（<285 DPI）原始图片的清晰度。",
                        ],
                    },
                    {
                        "heading": "2. 严格质检门禁与退款政策",
                        "paragraphs": [
                            "每笔付费转换后均会自动执行严格复检。如因源 PDF 缺失自定义字体文件或其他异常导致质检未通过，系统将主动拦截放行并阻止重复扣款。",
                            "如出现转换失败、质检拦截，或经本服务转换且按推荐预设输出的 PDF 仍因墨量（>240%）、对象 ICC/RGB、透明层或非 PDF/X-1a 格式被 IngramSpark / Amazon KDP 拒稿，请凭 Creem 订单号与拒稿截图联系客服邮箱，我们承诺在 3 个工作日内响应并提供免费人工修复或全额退款。",
                        ],
                    },
                    {
                        "heading": "3. 商标与独立性声明",
                        "paragraphs": [
                            f"{brand} 为独立第三方印前软件服务，与 Canva、IngramSpark（Ingram Content Group）或 Amazon KDP 无任何隶属、合作或官方背书关系。文中提及的商标均归其各自权利人所有。",
                        ],
                    },
                    {
                        "heading": "4. 开源许可说明（AGPLv3）",
                        "paragraphs": [
                            "本服务的 PDF 渲染与印前转换核心基于开源软件 Ghostscript 与 PyMuPDF（AGPLv3 协议）。正式对外收费运营时对应服务端源码遵循 AGPLv3 协议开放获取。",
                        ],
                    },
                ],
            },
            "js": {
                "lang": "zh",
                "metric_tac": "最大总墨量 (TAC)",
                "metric_pdfx": "PDF/X-1a:2001",
                "metric_pdfx_missing": "不合规",
                "metric_pdfx_ok": "声明通过",
                "metric_color": "对象 ICC / RGB",
                "metric_trans": "活透明层",
                "metric_fonts": "未嵌入字体",
                "metric_boxes": "缺失裁切/出血框",
                "meta_tpl": "{pages} 页 · {kb} KB · 第 1 页尺寸 {box}",
                "low_dpi_tpl": "第 {page} 页：图片有效分辨率仅 {dpi} DPI（{wpx}×{hpx}px，印刷尺寸 {win}\"×{hin}\"）— 低于 285 DPI 印刷建议线。",
                "loading_paid_title": "支付已确认 — 正在将 PDF 修复为 PDF/X-1a:2001…",
                "loading_paid_sub": "正在执行 LittleCMS2 重分色压墨、矢量保字透明拼合与 Ghostscript PDF/X-1a 复检。",
                "loading_verify_title": "正在核验支付并准备你的修复成品…",
                "loading_verify_sub": "正在等待 Creem 支付回执（通常只需 2–5 秒）。",
                "loading_report_title": "正在加载你的预检报告…",
                "loading_inspect_title": "正在使用 Ghostscript 与 pikepdf 检测 PDF…",
                "loading_inspect_sub": "正在逐页测量 CMYK 总墨量、色彩空间、透明层与出血框。",
                "err_size_tpl": "文件大小为 {mb} MB，超过了 {max} MB 的上传上限。",
                "err_inspect_fallback": "预检失败（HTTP {status}）",
                "err_load_fallback": "无法加载任务状态（HTTP {status}）",
                "err_checkout_fallback": "发起支付失败（HTTP {status}）",
                "err_convert_fallback": "转换失败，请稍后重试。",
                "err_timeout_tpl": "等待支付或转换确认超时。请稍候刷新页面，或凭任务编号联系支持：{jobId}",
                "btn_creating_checkout": "正在创建安全 Creem 结账页…",
                "recover_loading": "正在查找订单…",
                "recover_btn": "找回下载",
                "recover_empty": "请输入 Creem 邮件回执中的订单号（如 ord_...）。",
                "recover_not_found": "未找到该订单号对应的有效付费任务（文件在 24 小时后会自动销毁）。",
                "unfixable_fonts_tpl": "缺失字形数据的自定义字体：{fonts}",
            },
        }

    return {
        "html_lang": "en",
        "nav_ink": "240% Ink Limit",
        "nav_pdfx": "PDF/X-1a:2001",
        "nav_icc": "ICC / RGB Fix",
        "page_title_home": f"{brand} — Canva to IngramSpark PDF/X-1a Preflight & {price_display} Fix",
        "meta_desc_home": (
            f"Free IngramSpark & KDP preflight for Canva PDFs: check 240% ink limit, ICC/RGB, "
            f"transparency & bleed, then fix to PDF/X-1a:2001 for {price_display} one-time."
        ),
        "hero_eyebrow": "BOOK PRINTING · PDF CHECK & REPAIR",
        "hero_h1": "Canva PDF rejected by IngramSpark or KDP?",
        "hero_lead_pre": "",
        "hero_lead_strong1": "Check your PDF for free.",
        "hero_lead_mid": " See which pages need attention and preview a corrected page. ",
        "hero_lead_strong2": f"{price_display} per file",
        "hero_lead_post": " if you choose to fix it. No subscription.",
        "step1_badge": "FREE CHECK · NO ACCOUNT",
        "drop_title_pre": "Drop a PDF here or ",
        "drop_title_link": "choose a file",
        "drop_sub_2": f"{max_upload_mb} MB · {max_pages} pages max · Deleted within {ttl_hours}h",
        "loading_title_init": "Inspecting PDF with Ghostscript & pikepdf…",
        "loading_sub_init": "Checking every page. Longer files take more time.",
        "err_default": "Something went wrong.",
        "btn_retry": "Try another PDF",
        "verdict_default": "PREFLIGHT RESULT",
        "btn_new_file": "Check another file",
        "defects_heading": "InkCap technical findings",
        "warnings_heading": "Prepress notes & low-DPI photo warnings",
        "low_dpi_honest": "Honest check: PDF conversion cannot invent missing pixels in low-resolution (<285 DPI) photos. If flagged above, swap those photos in Canva for sharper originals before printing.",
        "step2_badge": "STEP 2 · ONE-TIME FIX",
        "checkout_title": "Get your corrected PDF",
        "checkout_desc": "We’ll convert the full file to PDF/X-1a using your settings and check every page before download.",
        "price_sub": "one-time · no subscription",
        "btn_checkout": f"Continue to checkout · {price_display}",
        "checkout_footnote": "Pay once via Creem. Return here to follow the conversion and download your file.",
        "ready_badge": "VERIFIED PDF/X-1a:2001 READY",
        "ready_title": "Your PDF passed InkCap checks. Review the layout before printing.",
        "btn_download": "Download Fixed PDF/X-1a",
        "ready_ttl": f"Link stays active for {ttl_hours} hours before files are permanently wiped.",
        "ready_low_dpi_title": "Prepress reminder: your original PDF contained low-resolution (<285 DPI) photos (conversion cannot invent missing pixels — swap them in Canva if sharpness is critical):",
        "paid_failed_badge": "PAYMENT RECEIVED · DELIVERY BLOCKED (DO NOT PAY AGAIN)",
        "paid_failed_title": "Your payment succeeded, but this file did not pass our strict PDF/X-1a quality gate",
        "paid_failed_help": "Please do not pay again. Contact support with your Job ID / Creem Order ID below. We respond within 3 business days and offer a free manual fix or full refund under our policy.",
        "unfixable_badge": "BLOCKED BEFORE PAYMENT · NO CHARGE",
        "unfixable_title": "Missing embedded custom font data — re-export before fixing",
        "unfixable_help": "Your PDF references custom font(s) without embedding their glyph data. Any server-side conversion would silently substitute a fallback font and alter your book typography. Checkout is disabled so you are not charged: re-export from Canva (PDF Print / Flatten PDF), Word (Embed fonts in file), or InDesign, then run a free check again.",
        "recent_title": "Recent checks on this browser (24h):",
        "recover_summary": "Already paid and closed this tab? Recover download with your Creem Order ID",
        "recover_placeholder": "Paste Creem Order ID from receipt email (e.g. ord_...)",
        "recover_btn": "Recover download",
        "proof_cards": [
            {
                "label": "INK LIMIT",
                "title": "Caps TAC at ≤240.0%",
                "body": "Re-separates heavy 295%–360% Canva CMYK/RGB blacks via LittleCMS2 (CGATS21 CRPC1) while preserving pure K=100% black text.",
            },
            {
                "label": "VECTOR TEXT",
                "title": "No blurry rasterized text",
                "body": "Lifts unoccluded opaque text back into crisp vector layers on top of flattened 300 DPI CMYK backgrounds, and embeds every font.",
            },
            {
                "label": "EXACT BLEED",
                "title": "Cover & KDP interior boxes",
                "body": 'Adds clean 0.125" mirror-edge bleed on all 4 cover sides or alternating KDP outer edges (0" spine gutter), with zero crop marks.',
            },
        ],
        "faq_title": "Common questions",
        "faqs": [
            {
                "q": "Why do free online PDF converters still get rejected by IngramSpark?",
                "a": "Most free converters target generic SWOP v2 (~300% total ink) or leave object-level /ICCBased sRGB profiles and live transparency inside the file. InkCap checks PDF/X-1a:2001 and targets ≤240% TAC. IngramSpark also lists PDF/X-3:2002.",
            },
            {
                "q": "Do I need to pay just to check what is wrong with my file?",
                "a": "No. Uploading and getting the full pixel-level TAC %, ICC/RGB count, transparency count, font check, and low-DPI image warning is 100% free with no account required.",
            },
            {
                "q": "What happens to my book manuscript after conversion?",
                "a": f"Both your uploaded PDF and converted PDF/X-1a file are stored only under a random private token and automatically wiped from disk within {ttl_hours} hours.",
            },
            {
                "q": "Is this a recurring subscription?",
                "a": f"No. {price_display} one-time per fixed file via Creem. You see every defect before deciding to pay.",
            },
            {
                "q": "Is InkCap safe for unpublished manuscripts, and how is PDF/X-1a compliance verified?",
                "a": "Yes. InkCap's entire server and prepress engine are public open-source (GNU AGPLv3 on GitHub) so anyone can audit the code. Conversions run inside sandboxed Ghostscript (-dSAFER) subprocesses, unembedded custom fonts are blocked before checkout (HTTP 422, zero charge), every paid file must pass an automated post-fix pixel-level PDF/X-1a quality gate, and files are deleted within 24 hours.",
            },
            {
                "q": "Does InkCap preserve crisp pure K=100% vector text while clamping ink to ≤240%?",
                "a": "Yes. InkCap lifts unoccluded opaque text blocks as crisp pure K=100% vectors on top of flattened 300 DPI CMYK backgrounds and renders pure-vector bleed strips natively in DeviceCMYK (verified 0/0/0/100% K via Ghostscript tiff32nc).",
            },
        ],
        "benchmarks_title": "Verified Real-World Canva Benchmarks (Reproducible)",
        "benchmarks_sub": "Measured on real multi-page Canva exports processed by InkCap (Ghostscript 10 -dSAFER + LittleCMS2 CGATS21 CRPC1):",
        "benchmarks_headers": ["Real Test Sample", "Pre-Fix Canva Defects", "Post-Fix Output (PDF/X-1a:2001)", "Print Verification"],
        "benchmarks_rows": [
            ["30-page Canva A4 Handbook", "297.3% TAC · 41 RGB · 181 transparency", "239.2% TAC · 0 ICC/RGB/trans · 1,247 vector words", "Amazon KDP Print Previewer: 0 errors, 0 warnings"],
            ["21-page Canva A4 Magazine", "297.3% TAC · 59 object ICC · 257 transparency", "240.0% TAC · 0 ICC/RGB/trans · 0 syntax warnings", "Passed strict PDF/X-1a:2001 pixel audit"],
            ["Pure-vector K=100% full-bleed cover", "Risk of 4-color bleed contamination", "Bleed strips verified C0/M0/Y0/K100% (tiff32nc)", "Pure K=100% across trim line · exact TrimBox"],
            ["PDF with missing custom font", "Unembedded Montserrat-Bold glyph data", "Blocked pre-checkout (HTTP 422 · zero charge)", "Prevents silent fallback font substitution"],
        ],
        "seo_explain_heading": f"Why IngramSpark rejects this Canva export & how {brand} fixes it",
        "seo_cta_summary": "Tested on real Canva RGB & Pro CMYK exports: 0 object ICC, 0 RGB, 0 transparency, 0 unembedded fonts, ≤240.0% TAC.",
        "seo_cta_btn": "Upload PDF above ↑",
        "footer_desc": "Deterministic prepress preflight & PDF/X-1a:2001 conversion for Canva → IngramSpark / Amazon KDP.",
        "footer_meta_1": f"Files are processed automatically and deleted from disk within {ttl_hours} hours. No account required. Powered by",
        "footer_agpl_link": "open-source AGPLv3 engine (Ghostscript + PyMuPDF + LittleCMS2)",
        "footer_period": ".",
        "aria_nav": "Error guides",
        "aria_lang": "Language",
        "aria_tool": "PDF Preflight Inspector and Fixer",
        "aria_proof": "What InkCap fixes",
        "footer_support": "Support: ",
        "footer_disclaimer": f"Simple pricing: Free instant preflight check; {price_display} USD one-time only when you choose to fix and download a PDF/X-1a file (no subscriptions). {brand} is an independent prepress tool and is not affiliated with, endorsed by, or sponsored by Canva, IngramSpark, or Amazon KDP.",
        "footer_links": [
            ("/free-ingramspark-pdf-preflight-checker", "Free Preflight Checker"),
            ("/inkcap-vs-adobe-acrobat-preflight", "InkCap vs Acrobat Pro"),
            ("/canva-kdp-alternating-bleed-zero-gutter", "KDP 0\" Gutter Bleed"),
            ("/fix-ingramspark-240-ink-limit", "Fix 240% Ink Limit"),
            ("/canva-to-pdf-x-1a-2001", "Canva to PDF/X-1a:2001"),
            ("/fix-ingramspark-icc-profile-rejected", "Fix ICC Profile Error"),
            ("/privacy", "Privacy Policy"),
            ("/terms", "Terms & Refunds"),
        ],
        "legal_privacy": {
            "eyebrow": "PRIVACY & MANUSCRIPT SECURITY",
            "title": f"Privacy Policy — {brand}",
            "meta_description": f"{brand} Privacy Policy: uploaded PDFs are processed solely for preflight/conversion and automatically deleted within {ttl_hours} hours.",
            "h1": "Privacy Policy",
            "updated": "Last updated: 2026-12-09",
            "back_home": "← Back to InkCap",
            "sections": [
                {
                    "heading": "1. Manuscript Files & Automatic 24-Hour Deletion",
                    "paragraphs": [
                        f"PDF files you upload are used solely to run automated prepress inspection and PDF/X-1a:2001 conversion. Both your original PDF and converted output are stored under a random private token and automatically deleted from disk within {ttl_hours} hours.",
                        "We never sell, publish, share, or use your book manuscripts to train AI models.",
                    ],
                },
                {
                    "heading": "2. Technical Data, Rate Limiting & Cookies",
                    "paragraphs": [
                        "To prevent server abuse, we store a salted one-way SHA-256 hash of request IP addresses solely for hourly rate limiting and aggregate funnel counts; raw IP addresses are not stored in our database.",
                        "Each tool page gets a random view ID to connect that page with checks started there. We record a single signal for interaction or 10 seconds of continuous visibility and a suspected automation flag. We do not log keystrokes, click coordinates or full browser identifiers.",
                        "We use an optional language cookie (inkcap_lang) and localStorage for 24-hour job recovery. For aggregate conversion statistics, sessionStorage remembers source, medium, campaign and landing page labels in this tab for up to 24 hours. You can clear these entries at any time.",
                    ],
                },
                {
                    "heading": "3. Payment Processing (Creem)",
                    "paragraphs": [
                        "Payments are processed securely by our Merchant of Record, Creem. We never see or store your card details; we store only the Creem Order ID and Checkout ID to unlock your converted PDF and allow self-service download recovery.",
                    ],
                },
                {
                    "heading": "4. EU/GDPR & Deletion Requests",
                    "paragraphs": [
                        "No user account is required. If you want immediate deletion before the 24-hour automatic wipe, or have a data access/deletion request tied to an Order ID, email our support address listed in the footer; we respond within 3 business days.",
                    ],
                },
            ],
        },
        "legal_terms": {
            "eyebrow": "TERMS OF SERVICE & REFUND POLICY",
            "title": f"Terms of Service & Refund Policy — {brand}",
            "meta_description": f"{brand} Terms of Service, {price_display} one-time pricing, and refund terms. Support replies within 3 business days.",
            "h1": "Terms of Service & Refund Policy",
            "updated": "Last updated: 2026-12-09",
            "back_home": "← Back to InkCap",
            "sections": [
                {
                    "heading": "1. Service Scope & Clear Pricing",
                    "paragraphs": [
                        f"{brand} provides free PDF prepress inspection and a {price_display} USD one-time per-file conversion to strict PDF/X-1a:2001 (≤240% TAC, zero object ICC/RGB, flattened transparency with vector text preservation, and TrimBox/BleedBox setup). There are no recurring subscriptions.",
                        "InkCap converts the PDF pages you upload; it does not calculate spine width or generate a wraparound back cover from a front-only cover, and it cannot invent pixels missing from low-resolution (<285 DPI) source photos.",
                    ],
                },
                {
                    "heading": "2. Quality Gate & Refund Guarantee",
                    "paragraphs": [
                        "Every paid conversion runs an automated strict PDF/X-1a post-verification check. If conversion fails or is blocked by our quality gate (for example due to unembedded custom fonts missing from your source PDF), you will not be asked to pay again.",
                        "If conversion fails, or if an InkCap-converted PDF produced with the appropriate preset is still rejected by IngramSpark or Amazon KDP for Total Ink Coverage (>240%), object ICC/RGB profiles, live transparency, or PDF/X-1a non-compliance, contact our support email with your Creem Order ID and rejection notice. We respond within 3 business days with a free manual fix or a full refund.",
                    ],
                },
                {
                    "heading": "3. Non-Affiliation Notice",
                    "paragraphs": [
                        f"{brand} is an independent prepress tool and is not affiliated with, endorsed by, or sponsored by Canva, IngramSpark (Ingram Content Group), or Amazon KDP. All trademarks belong to their respective owners.",
                    ],
                },
                {
                    "heading": "4. Open-Source Engine (AGPLv3)",
                    "paragraphs": [
                        "Our PDF rendering and prepress pipeline uses Ghostscript and PyMuPDF under AGPLv3. Source code for the hosted conversion server is provided under AGPLv3 via the footer link when operating publicly.",
                    ],
                },
            ],
        },
        "js": {
            "lang": "en",
            "metric_tac": "Max Ink (TAC)",
            "metric_pdfx": "PDF/X-1a:2001",
            "metric_pdfx_missing": "MISSING",
            "metric_pdfx_ok": "CHECKED",
            "metric_color": "Obj ICC / RGB",
            "metric_trans": "Transparency",
            "metric_fonts": "Unembedded Fonts",
            "metric_boxes": "Missing Boxes",
            "meta_tpl": "{pages} page(s) · {kb} KB · Page 1 size {box}",
            "low_dpi_tpl": 'Page {page}: image is {dpi} DPI ({wpx}×{hpx}px at {win}"×{hin}") — below 285 DPI.',
            "loading_paid_title": "Payment confirmed — fixing your PDF to PDF/X-1a:2001…",
            "loading_paid_sub": "Running LittleCMS2 ink separation, vector-safe transparency flattening, and Ghostscript PDF/X-1a verification.",
            "loading_verify_title": "Verifying payment & preparing your fixed PDF…",
            "loading_verify_sub": "Waiting for Creem confirmation (usually 2–5 seconds).",
            "loading_report_title": "Loading your preflight report…",
            "loading_inspect_title": "Inspecting PDF with Ghostscript & pikepdf…",
            "loading_inspect_sub": "Measuring exact CMYK Total Ink Coverage, color spaces, transparency, and bleed boxes.",
            "err_size_tpl": "File is {mb} MB, over the {max} MB limit.",
            "err_inspect_fallback": "Inspection failed (HTTP {status})",
            "err_load_fallback": "Could not load job ({status})",
            "err_checkout_fallback": "Checkout error (HTTP {status})",
            "err_convert_fallback": "Conversion failed. Please try again.",
            "err_timeout_tpl": "Still waiting on payment or conversion confirmation. Please refresh in a moment or contact support with Job ID: {jobId}",
            "btn_creating_checkout": "Creating secure Creem checkout…",
            "recover_loading": "Looking up order…",
            "recover_btn": "Recover download",
            "recover_empty": "Please paste your Creem Order ID (e.g. ord_...).",
            "recover_not_found": "No active paid order found for that Order ID (files are deleted after 24h).",
            "unfixable_fonts_tpl": "Missing custom font(s): {fonts}",
        },
    }

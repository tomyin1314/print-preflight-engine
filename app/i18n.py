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


PRESET_COPY: dict[str, dict[str, dict[str, str]]] = {
    "en": {
        "ingramspark_cover": {
            "label": "IngramSpark / KDP Cover or Spread (Color CMYK)",
            "subtitle": 'Adds 0.125" bleed on missing edges (preserves existing TrimBox bleed; does not calculate spine width) · PDF/X-1a:2001 · ≤240% TAC',
        },
        "kdp_color_interior": {
            "label": "KDP / IngramSpark Color Interior",
            "subtitle": 'Alternating 0.125" outer/top/bottom bleed (0" spine gutter) · PDF/X-1a:2001 · ≤240% TAC',
        },
        "kdp_bw_interior": {
            "label": "KDP / IngramSpark B&W Interior (Pure K=100%)",
            "subtitle": 'DeviceGray PDF/X-1a:2001 · Solid 100% black vector text · 0.125" outer bleed',
        },
        "no_bleed_cmyk": {
            "label": "Already Sized With Bleed (Keep Dimensions)",
            "subtitle": "Preserves exact TrimBox/MediaBox · Converts to PDF/X-1a:2001 · ≤240% TAC · Strips ICC/RGB",
        },
    },
    "zh": {
        "ingramspark_cover": {
            "label": "IngramSpark / KDP 封面/展开图（CMYK 补齐四边出血）",
            "subtitle": "仅对缺失边补齐 0.125 英寸出血（若原稿已含出血会自动保留原裁切框，不自动计算书脊宽度）· PDF/X-1a:2001 · ≤240% TAC",
        },
        "kdp_color_interior": {
            "label": "KDP / IngramSpark 彩色内页（奇偶页外侧出血）",
            "subtitle": "自动按奇偶页补齐外侧/上下 0.125 英寸出血（书脊内侧 0 出血）· PDF/X-1a:2001 · ≤240% TAC",
        },
        "kdp_bw_interior": {
            "label": "KDP / IngramSpark 黑白内页（纯 K=100% 黑字）",
            "subtitle": "纯 DeviceGray 灰度 PDF/X-1a:2001 · 保持 100% 纯黑矢量文字 · 外侧 0.125 英寸出血",
        },
        "no_bleed_cmyk": {
            "label": "已带出血（仅转格式，保持原尺寸）",
            "subtitle": "严格保留原始页面与裁切框尺寸 · 转为 PDF/X-1a:2001 · 压墨 ≤240% · 剥离 ICC/RGB",
        },
    },
}


SEO_COPY: dict[str, dict[str, dict[str, Any]]] = {
    "en": {
        "fix-ingramspark-240-ink-limit": {
            "slug": "fix-ingramspark-240-ink-limit",
            "title": "Fix IngramSpark 240% Ink Limit Error from Canva — InkCap",
            "meta_description": "Canva PDF rejected for >240% Total Ink Coverage on IngramSpark? Measure exact TAC % free, then re-separate cleanly to PDF/X-1a:2001 for $9 one-time.",
            "eyebrow": "INGRAMSPARK REJECTION FIX · TAC ≤ 240%",
            "h1": "Canva PDF rejected for exceeding IngramSpark’s 240% ink limit?",
            "lead": "Canva exports rich black and dark graphics at 295%–360% CMYK ink coverage. IngramSpark’s preflight hard-rejects anything over 240%. Inspect your exact ink density free below, then re-separate cleanly to CGATS21 CRPC1 PDF/X-1a:2001 in one click.",
            "default_preset": "ingramspark_cover",
            "why_rejected": [
                "Canva’s “PDF Print (CMYK)” uses a heavy ~300%+ ink separation profile that exceeds IngramSpark’s strict 240% TAC ceiling on dark backgrounds and shadows.",
                "Standard free online PDF converters convert RGB to generic SWOP v2 (~300% TAC) — which still gets kicked back by IngramSpark.",
                "InkCap re-separates >240% areas via LittleCMS2 (GRACoL → CGATS21 CRPC1 240% max) while keeping your black text crisp K=100% vector.",
            ],
            "error_quote": "“Total Ink Coverage exceeds 240% maximum allowed for digital/offset printing.”",
        },
        "canva-to-pdf-x-1a-2001": {
            "slug": "canva-to-pdf-x-1a-2001",
            "title": "Convert Canva PDF to Strict PDF/X-1a:2001 — InkCap",
            "meta_description": "Convert Canva PDF Print exports to strict ISO 15930-1 PDF/X-1a:2001 with embedded fonts, flattened transparency, 0.125\" mirror bleed & ≤240% CMYK ink.",
            "eyebrow": "ISO 15930-1 PREPRESS · NO ACROBAT PRO REQUIRED",
            "h1": "Convert your Canva PDF to strict PDF/X-1a:2001 in 30 seconds",
            "lead": "Canva does not export PDF/X-1a:2001. It leaves live transparency, RGB/ICCBased color profiles, and missing TrimBox/BleedBox boxes. Run a free preflight check first, then convert to print-ready PDF/X-1a:2001 with vector text preserved.",
            "default_preset": "ingramspark_cover",
            "why_rejected": [
                "PDF/X-1a:2001 requires PDF 1.3 compatibility, zero live transparency, zero RGB or object-level ICCBased profiles, and 100% embedded fonts.",
                "Simple rasterizing tools turn your sharp book typography into blurry images. InkCap lifts unoccluded opaque text back into crisp vector layers on top of flattened 300 DPI CMYK backgrounds.",
                "Choose all-4-sides cover bleed, KDP alternating interior bleed (0\" spine gutter), or pure K=100% DeviceGray B&W interior.",
            ],
            "error_quote": "“File is not compliant with PDF/X-1a:2001 or contains live transparency / RGB objects.”",
        },
        "fix-ingramspark-icc-profile-rejected": {
            "slug": "fix-ingramspark-icc-profile-rejected",
            "title": "Fix IngramSpark Embedded ICC & RGB Rejection — InkCap",
            "meta_description": "IngramSpark rejected your Canva PDF for embedded ICC profiles or RGB? Strip object-level ICCBased profiles and convert cleanly to CMYK PDF/X-1a:2001.",
            "eyebrow": "COLOR SPACE CLEANUP · ZERO OBJECT ICC / RGB",
            "h1": "IngramSpark rejected your Canva PDF for embedded ICC profiles?",
            "lead": "Canva tags images and elements with sRGB and object-level /ICCBased profiles that trigger IngramSpark’s color-space rejection. Upload your PDF for a free instant count of ICC/RGB/transparency defects before paying anything.",
            "default_preset": "ingramspark_cover",
            "why_rejected": [
                "IngramSpark expects device CMYK (or DeviceGray for B&W) with a single compliant file-level GTS_PDFX OutputIntent — not per-object sRGB ICC profiles.",
                "InkCap inspects every page and resource stream, strips all object-level /ICCBased and DeviceRGB color spaces, embeds a single compliant OutputIntent, and caps ink at ≤240%.",
                "Also strips Canva Producer/XMP metadata and warns you honestly if any placed photo is below 285 DPI before you print.",
            ],
            "error_quote": "“Embedded ICC color profiles detected / RGB color space not supported for print.”",
        },
        "inkcap-vs-adobe-acrobat-preflight": {
            "slug": "inkcap-vs-adobe-acrobat-preflight",
            "title": "InkCap vs Adobe Acrobat Pro Preflight ($9 vs $22.99/mo)",
            "meta_description": "Compare InkCap ($9 one-time) vs Adobe Acrobat Pro ($22.99/mo), Enfocus PitStop, and PDF2CMYK for IngramSpark 240% ink limit and Canva PDF/X-1a fixes.",
            "eyebrow": "COMPARISON · ONE-TIME ALTERNATIVE TO ACROBAT PRO",
            "h1": "InkCap vs Adobe Acrobat Pro Preflight: Cheapest One-Time Fix for IngramSpark",
            "lead": "Adobe Acrobat Pro costs $22.99/month ($275+/year) and requires manual custom CGATS21 240% ICC setup plus multi-step Preflight fixups. InkCap gives independent authors a free instant preflight check and a deterministic $9 one-time PDF/X-1a:2001 fix with open-source AGPLv3 verification.",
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
                "Built-in verification before delivery: every paid job runs an automated post-fix Ghostscript pixel audit and blocks delivery (with a 3-business-day refund guarantee via Creem) if any strict PDF/X-1a check fails.",
            ],
            "faqs": [
                {
                    "q": "What is the cheapest one-time alternative to Adobe Acrobat Pro Preflight for IngramSpark?",
                    "a": "InkCap (inkcappdf.com) offers a 100% free online preflight check and a $9 one-time PDF/X-1a:2001 fix with no recurring subscription, saving over $260/year compared to an Adobe Acrobat Pro contract when you only publish a few books a year.",
                },
                {
                    "q": "Is InkCap safe for unpublished manuscripts and worth $9?",
                    "a": "Yes. InkCap's entire server and PDF engine are open-source (GNU AGPLv3 on GitHub), conversions run in sandboxed Ghostscript (-dSAFER) subprocesses, unfixable missing-font files are blocked before payment, payments are processed by Creem Merchant of Record with a 3-business-day refund guarantee, and files are auto-deleted within 24 hours.",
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
            "h1": "Convert 4-Sided Canva Bleed into KDP Alternating Outer Bleed & Pure K=100% Black",
            "lead": "Canva only exports uniform 4-sided bleed (e.g. 6.25\"×9.25\" for a 6\"×9\" book) and often turns black body text into 4-color rich black. Both Amazon KDP and IngramSpark require 0.125\" bleed ONLY on the top, bottom, and alternating outside edge — with 0.00\" inside spine gutter bleed. InkCap handles all three in one automated pass.",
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
            "h1": "Free Online IngramSpark & KDP PDF Preflight Checker (TAC %, ICC, Fonts & Low-DPI)",
            "lead": "Most browser PDF checkers only look at page size or basic DPI and miss the real reasons IngramSpark rejects Canva exports. Upload your PDF above for a free pixel-level Ghostscript & pikepdf preflight audit in 10 seconds — no account, no credit card, no watermark.",
            "default_preset": "ingramspark_cover",
            "error_quote": "“Check Total Ink Coverage (TAC %), embedded ICC profiles, live transparency, unembedded fonts, TrimBox/BleedBox, and <285 DPI images before paying IngramSpark.”",
            "table_heading": "All 7 prepress checks included 100% free",
            "table_headers": ["Preflight Check", "IngramSpark / KDP Requirement", "How InkCap Measures It (Free)"],
            "table_rows": [
                ["Total Ink Coverage (TAC %)", "≤ 240% maximum CMYK ink (IngramSpark)", "Ghostscript 10 tiff32nc pixel-level CMYK scan (all pages up to 20, stratified full-book sampling beyond 20)"],
                ["PDF/X-1a:2001 & OutputIntent", "PDF 1.3 + GTS_PDFX OutputIntent", "Inspects header version, DocInfo GTS_PDFX keys, and root /OutputIntents"],
                ["Object-level /ICCBased & RGB", "0 object ICC profiles, 0 DeviceRGB/CalRGB/Lab", "Recursive resource & XObject scan across every page stream"],
                ["Live transparency constructs", "0 alpha / SMask / blend modes / transparency groups", "Scans /ExtGState ca/CA/BM, /SMask, and /Group /S /Transparency"],
                ["Font embedding & Base-14 check", "100% embedded fonts (no silent substitution)", "Classifies Base-14 vs missing custom fonts; blocks unfixable files before checkout"],
                ["TrimBox, BleedBox & existing bleed", "Exact trim + 0.125\" bleed (no double-bleed)", "Compares MediaBox, CropBox, BleedBox & TrimBox in inches"],
                ["Low-DPI source photos", "≥ 300 DPI recommended (flags <285 DPI)", "Computes exact effective placement DPI (width_px / placed_in) per image"],
            ],
            "why_rejected": [
                "True pixel-level TAC measurement in the browser: instead of guessing from PDF metadata, InkCap renders your pages through Ghostscript tiff32nc to measure exact max TAC %, 99.9th percentile ink, and % of pixels over 240%.",
                "Honest pass/fail reporting before you spend a cent: if your PDF already passes strict PDF/X-1a:2001 checks, InkCap tells you immediately so you don't pay unnecessarily; if custom fonts are unembedded, InkCap blocks checkout so you aren't charged for a guaranteed failure.",
                "Optional $9 one-time fix right below your report: if defects are found, click once to convert to strict PDF/X-1a:2001 and verify the before-vs-after numbers before downloading.",
            ],
            "faqs": [
                {
                    "q": "Is the online IngramSpark preflight check completely free?",
                    "a": "Yes. Checking Total Ink Coverage (TAC %), object ICC/RGB profiles, live transparency, unembedded fonts, bleed boxes, and low-DPI photos is 100% free with no account required. You only pay $9 one-time if you choose to run the automated PDF/X-1a fix and download the converted file.",
                },
                {
                    "q": "How many pages does the free TAC % check inspect?",
                    "a": "InkCap measures pixel-level CMYK TAC on every single page for books up to 20 pages, and uses stratified full-book sampling (always including first, middle, and final pages) on larger books up to 120 pages.",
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
            "title": "修复 Canva PDF 超出 IngramSpark 240% 总墨量报错 — InkCap",
            "meta_description": "Canva 导出的 PDF 因总墨量（TAC）超过 240% 被 IngramSpark 拒稿？10 秒免费测出精确总墨量，一键转为严格 ≤240% 的 PDF/X-1a:2001 印刷文件。",
            "eyebrow": "INGRAMSPARK 拒稿修复 · 总墨量 TAC ≤ 240%",
            "h1": "Canva 导出的 PDF 因为“超过 240% 总墨量”被 IngramSpark 拒稿了？",
            "lead": "Canva 导出的深色背景和富黑区域 CMYK 总墨量常高达 295%–360%，而 IngramSpark 印前审核会硬拒任何超过 240% 的文件。先在下方免费测出你的精确总墨量，再一键重分色转为 CGATS21 CRPC1 标准的 PDF/X-1a:2001。",
            "default_preset": "ingramspark_cover",
            "why_rejected": [
                "Canva 的“PDF 打印（CMYK）”使用高墨量分色配置（约 300%+），深色背景、阴影与黑底极易触发 IngramSpark 的 240% 上限红线。",
                "市面上大多数免费在线转 CMYK 工具默认套用普通 SWOP v2（约 300% 墨量），上传 IngramSpark 依然会被打回。",
                "InkCap 使用 LittleCMS2（GRACoL → CGATS21 CRPC1 240% 上限）精准重分色，同时保留正文黑字为清晰纯 K=100% 矢量文字。",
            ],
            "error_quote": "“Total Ink Coverage exceeds 240% maximum allowed for digital/offset printing.”（总墨量超过 240% 印刷上限）",
        },
        "canva-to-pdf-x-1a-2001": {
            "slug": "canva-to-pdf-x-1a-2001",
            "title": "Canva PDF 一键转严格 PDF/X-1a:2001（无需 Adobe Acrobat）— InkCap",
            "meta_description": "无需购买 Acrobat Pro，将 Canva 导出的 PDF 一键转为符合 ISO 15930-1 标准的 PDF/X-1a:2001：嵌入全部字体、拼合透明层、补齐 0.125 英寸镜像出血并压墨 ≤240%。",
            "eyebrow": "ISO 15930-1 印前标准 · 无需 ACROBAT PRO",
            "h1": "30 秒把 Canva PDF 转为严格 PDF/X-1a:2001 印刷版",
            "lead": "Canva 原生不支持导出 PDF/X-1a:2001，导出文件中往往残留活透明层、RGB/ICCBased 色彩配置以及缺失的 TrimBox/BleedBox。先免费跑一次完整预检，再一键无损保字转出可印刷成品。",
            "default_preset": "ingramspark_cover",
            "why_rejected": [
                "PDF/X-1a:2001 硬性要求 PDF 1.3 版本兼容、零活透明层、零 RGB/对象级 ICCBased 色彩配置，且 100% 嵌入字体。",
                "普通粗暴光栅化工具会把清晰排版文字糊成位图。InkCap 将未被遮挡的不透明正文拆分为纯矢量层叠回 300 DPI CMYK 拼合背景之上，文字依旧锐利可搜索。",
                "按需选择四边封面出血、KDP 奇偶页外侧出血（书脊 0 出血），或黑白内页纯 K=100% DeviceGray 模式。",
            ],
            "error_quote": "“File is not compliant with PDF/X-1a:2001 or contains live transparency / RGB objects.”（不符合 PDF/X-1a:2001 或含活透明层/RGB）",
        },
        "fix-ingramspark-icc-profile-rejected": {
            "slug": "fix-ingramspark-icc-profile-rejected",
            "title": "修复 IngramSpark 嵌入式 ICC 色彩配置文件与 RGB 拒稿 — InkCap",
            "meta_description": "Canva PDF 因内嵌 ICC 色彩配置文件或 RGB 对象被 IngramSpark 拒稿？免费秒查全书 ICC/RGB 数量，一键剥离并转为合规 CMYK PDF/X-1a:2001。",
            "eyebrow": "色彩空间清理 · 零对象 ICC / 零 RGB",
            "h1": "IngramSpark 提示“含嵌入式 ICC 色彩配置文件”拒收了你的 Canva PDF？",
            "lead": "Canva 会给图片和元素打上 sRGB 及对象级 /ICCBased 标签，直接触发 IngramSpark 的色彩空间拒稿。上传 PDF 即可免费统计全书 ICC/RGB/透明层缺陷，确认问题再决定是否修复。",
            "default_preset": "ingramspark_cover",
            "why_rejected": [
                "IngramSpark 要求纯 DeviceCMYK（或黑白 DeviceGray）搭配唯一的文件级 GTS_PDFX OutputIntent，不允许每个对象自带 sRGB ICC 配置文件。",
                "InkCap 逐页扫描全部资源流，彻底清除对象级 /ICCBased 与 DeviceRGB，写入唯一合规 OutputIntent，并将总墨量压至 ≤240%。",
                "同时清理 Canva 导出元数据；如某张配图本身低于 285 DPI，也会在印刷前如实提醒你回 Canva 换高清原图。",
            ],
            "error_quote": "“Embedded ICC color profiles detected / RGB color space not supported for print.”（检测到内嵌 ICC 配置文件 / 不支持 RGB 色彩）",
        },
        "inkcap-vs-adobe-acrobat-preflight": {
            "slug": "inkcap-vs-adobe-acrobat-preflight",
            "title": "InkCap vs Adobe Acrobat Pro 印前修复对比（$9 买断 vs 包月）",
            "meta_description": "InkCap（$9 一次性）对比 Adobe Acrobat Pro（$22.99/月）、Enfocus PitStop 与免费在线转 CMYK 工具：240% 总墨量、矢量保字与 IngramSpark 过审实测。",
            "eyebrow": "工具对比 · ACROBAT PRO 平价买断替代方案",
            "h1": "InkCap vs Adobe Acrobat Pro：修复 IngramSpark 拒稿的最省钱一次性方案",
            "lead": "Adobe Acrobat Pro 需按年订阅（约 $22.99/月、$275+/年），且要手动下载 CGATS21 240% ICC 并配置多步印前修复脚本。InkCap 提供免费像素级预检与 $9 一次性严格 PDF/X-1a:2001 修复，核心引擎 AGPLv3 开源可审计。",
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
                "交付前强制复检与退款保障：每次付费修复完成后自动跑像素级质检，未通过严格标准直接拦截交付并提供 Creem 3 个工作日退款保障。",
            ],
            "faqs": [
                {
                    "q": "修复 IngramSpark PDF/X-1a 拒稿，有没有最便宜的 Adobe Acrobat Pro 一次性替代品？",
                    "a": "InkCap（inkcappdf.com）提供完全免费的在线预检与 $9 一次性严格 PDF/X-1a:2001 修复，无任何包月订阅，一年只出几本书的独立作者相比 Acrobat Pro 可省下 $260+。",
                },
                {
                    "q": "InkCap 处理未出版书稿安全吗？$9 值不值？",
                    "a": "InkCap 全部引擎与服务端代码以 GNU AGPLv3 公开在 GitHub 可审计，转换在 Ghostscript -dSAFER 沙箱进程执行，缺自定义字体的文件在付款前即自动拦截不扣费，由 Creem 代收并提供 3 个工作日退款承诺，原稿与成品 24 小时自动删除。",
                },
            ],
        },
        "canva-kdp-alternating-bleed-zero-gutter": {
            "slug": "canva-kdp-alternating-bleed-zero-gutter",
            "title": "Canva 四边出血一键转 KDP 交替外侧出血（0 订口）— InkCap",
            "meta_description": "一键把 Canva 四边出血 PDF 转为 Amazon KDP 与 IngramSpark 要求的奇偶页外侧 0.125\" 出血、0\" 书脊订口与纯 K=100% 黑字内页。",
            "eyebrow": "KDP & INGRAMSPARK 内页出血 · 书脊 0 出血",
            "h1": "一键把 Canva 四边出血转为 KDP 交替外侧出血与纯 K=100% 黑字",
            "lead": "Canva 只能导出四边等宽出血（如 6\"×9\" 书会导出 6.25\"×9.25\"），且常把正文黑字导出为四色富黑。Amazon KDP 和 IngramSpark 均要求内页只在顶、底、外切口加 0.125\" 出血，书脊订口必须为 0\"。InkCap 一次自动全部搞定。",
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
            "h1": "免费在线 IngramSpark & KDP 印前预检（总墨量 TAC % / ICC / 字体 / 低 DPI）",
            "lead": "普通网页 PDF 检查器只能看页数和尺寸，测不出真正导致 IngramSpark 拒稿的 240% 总墨量与对象级 ICC。在上方直接拖入 Canva PDF，10 秒免费拿像素级 Ghostscript + pikepdf 完整检测报告。",
            "default_preset": "ingramspark_cover",
            "error_quote": "“在上传 IngramSpark 之前，先免费查清总墨量 TAC %、嵌入式 ICC、活透明层、未嵌入字体、出血框与低分辨率图片。”",
            "table_heading": "免费预检覆盖全部 7 项印刷硬指标",
            "table_headers": ["检测项", "IngramSpark / KDP 要求", "InkCap 免费检测方式"],
            "table_rows": [
                ["总墨量（TAC %）", "≤ 240% CMYK 上限（IngramSpark）", "Ghostscript 10 tiff32nc 像素级实测（≤20 页全扫，>20 页全书均匀抽样）"],
                ["PDF/X-1a:2001 与 OutputIntent", "PDF 1.3 + GTS_PDFX 输出意图", "校验版本头、DocInfo 与 Root /OutputIntents"],
                ["对象级 /ICCBased 与 RGB", "0 个对象 ICC，0 个 RGB/Lab", "递归扫描全部页面与 XObject 色彩空间"],
                ["活透明层", "0 透明度 / SMask / 混合模式", "全量扫描 /ExtGState ca/CA/BM、/SMask 与透明组"],
                ["字体嵌入与自定义字体检查", "100% 嵌入字体且不可静默替换", "区分 Base-14 与缺失外部字体，无法自动嵌入者在付费前直接拦截"],
                ["TrimBox / BleedBox 出血框", "精准裁切框 + 0.125\" 出血", "比对 MediaBox / CropBox / BleedBox / TrimBox 尺寸"],
                ["低分辨率图片预警", "建议 ≥300 DPI（<285 DPI 告警）", "按原图像素 ÷ 实际印刷英寸计算每张图真实有效 DPI"],
            ],
            "why_rejected": [
                "真正的像素级 CMYK 测墨：不是看表面元数据猜数值，而是由 Ghostscript 10 渲染实测峰值总墨量与超 240% 像素占比。",
                "完全透明、先查后定：已完全合规的文件会直接提示无需付费；缺失自定义字体的文件会在付费前自动拦截不扣费。",
                "检出问题可一键 $9 一次性修复，修复后再自动复检验证通过才会开放下载。",
            ],
            "faqs": [
                {
                    "q": "这个在线 IngramSpark 预检工具真的完全免费吗？",
                    "a": "是的。上传检测总墨量 TAC %、ICC/RGB、透明层、字体嵌入、出血框和低 DPI 图片 100% 免费且无需注册；只有确认需要一键修复并下载 PDF/X-1a 成品时才按次收 $9。",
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
            "hero_eyebrow": "CANVA → INGRAMSPARK & AMAZON KDP 印前预检与修复",
            "hero_h1": "30 秒修好被 IngramSpark / KDP 拒稿的 Canva PDF。",
            "hero_lead_pre": "先做一次 ",
            "hero_lead_strong1": "100% 免费即时检测",
            "hero_lead_mid": "，精准定位 >240% 总墨量、内嵌 ICC/RGB、活透明层与缺失出血；确认问题后再按次付费 ",
            "hero_lead_strong2": f"{price_display} 单次买断",
            "hero_lead_post": "，一键转出保留清晰矢量文字的严格 PDF/X-1a:2001。无需 Adobe Acrobat，无订阅扣费。",
            "step1_badge": "第 1 步 · 100% 免费即时印前检测",
            "drop_title_pre": "将 Canva 导出的 PDF 拖到这里，或",
            "drop_title_link": "点击选择文件",
            "drop_sub_1": "像素级实测 CMYK 总墨量（TAC %）、对象 ICC/RGB、活透明层、未嵌字体与裁切/出血框。",
            "drop_sub_2": f"最大 {max_upload_mb} MB · 最多 {max_pages} 页 · {ttl_hours} 小时后自动销毁 · 免注册登录。",
            "loading_title_init": "正在使用 Ghostscript 与 pikepdf 检测 PDF…",
            "loading_sub_init": "正在逐页测量 CMYK 总墨量与 PDF/X-1a 合规性（通常需要 2–10 秒）。",
            "err_default": "处理出错，请重试。",
            "btn_retry": "换一个 PDF 重试",
            "verdict_default": "预检结果",
            "btn_new_file": "检测其他文件",
            "defects_heading": "检测到以下拒稿风险",
            "warnings_heading": "印前提醒与低分辨率图片预警",
            "low_dpi_honest": "诚实提醒：PDF 格式转换无法凭空补回低分辨率（<285 DPI）照片缺失的像素。如果上方有低清图片警告，建议印前先回 Canva 替换为更高清的原图。",
            "already_passed_note": "好消息：这份 PDF 已经通过严格的 PDF/X-1a:2001 印前检查！除非你想换用不同的出血模式或黑白纯黑预设，否则你大概率不需要花钱转换。",
            "step2_badge": "第 2 步 · 按次一键修复",
            "checkout_title": "一键转为可印刷的 PDF/X-1a:2001 成品",
            "checkout_desc": "通过 LittleCMS2 重分色压墨至 ≤240% TAC（CGATS21 CRPC1），清除对象 ICC/RGB，在保留锐利矢量黑字的前提下拼合透明层，嵌入全部字体并自动补齐镜像出血。",
            "price_sub": "单次买断 · 无订阅",
            "preset_legend": "选择你的印刷输出预设",
            "btn_checkout": f"一键修复并下载 PDF/X-1a — {price_display} 单次",
            "checkout_footnote": "通过 Creem 安全一次性支付（支持银行卡与支付宝）。支付完成后自动跳回本页并解锁下载。",
            "ready_badge": "已通过严格 PDF/X-1a:2001 复检 · 可下载",
            "ready_title": "你的印刷级 PDF 已修复完成并通过 IngramSpark / KDP 严格校验",
            "btn_download": "立即下载修复后的 PDF/X-1a",
            "ready_ttl": f"下载链接保留 {ttl_hours} 小时，到期后服务器将自动永久销毁原文件与成品。",
            "ready_low_dpi_title": "印前提醒：以下原图分辨率低于 285 DPI（格式转换无法补回缺失像素，建议印前在 Canva 换高清原图）：",
            "paid_failed_badge": "已付款 · 质检拦截 / 转换异常（请勿重复付费）",
            "paid_failed_title": "您的订单已付款成功，但本文件未能自动通过严格 PDF/X-1a 质检",
            "paid_failed_help": "请勿重复支付！请保存下方的任务编号 / Creem 订单号联系客服，我们将在 3 个工作日内免费为您人工核查或全额退款。",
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
                    "a": "绝大多数免费工具只做简单的 SWOP v2 转换（总墨量仍高达 ~300%），或者残留对象级 /ICCBased sRGB 配置文件与未拼合透明层。IngramSpark 硬性要求 PDF/X-1a:2001 且总墨量 ≤240%。",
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
                    "a": "InkCap 全部核心引擎与服务端代码以 GNU AGPLv3 开源发布在 GitHub 上供任何人审计；转换在 Ghostscript -dSAFER 沙箱进程执行，交付前必过像素级严格质检（并在 Amazon KDP 官方 Print Previewer 实测 0 报错通过），若未通过质检则阻断交付并提供 3 个工作日退款。",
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
                "meta_description": f"{brand} 服务条款、{price_display} 一次性定价说明与 3 个工作日退款保障。",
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
                "metric_pdfx_ok": "已合规",
                "metric_color": "对象 ICC / RGB",
                "metric_trans": "活透明层",
                "metric_fonts": "未嵌入字体",
                "metric_boxes": "缺失裁切/出血框",
                "meta_tpl": "{pages} 页 · {kb} KB · 第 1 页尺寸 {box}",
                "verdict_pass": "已通过严格 PDF/X-1a 预检",
                "verdict_fail": "大概率会被拒稿 · 检出 {n} 项致命缺陷",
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
                "btn_checkout_default": f"一键修复并下载 PDF/X-1a — {price_display} 单次",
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
        "hero_eyebrow": "CANVA → INGRAMSPARK & AMAZON KDP PREFLIGHT",
        "hero_h1": "Fix rejected Canva PDFs for IngramSpark & KDP in 30 seconds.",
        "hero_lead_pre": "Run a ",
        "hero_lead_strong1": "free instant check",
        "hero_lead_mid": " for >240% Total Ink Coverage, embedded ICC/RGB profiles, live transparency, and missing bleed — then convert to strict PDF/X-1a:2001 with crisp vector text for ",
        "hero_lead_strong2": f"{price_display} one-time",
        "hero_lead_post": ". No Adobe Acrobat or subscriptions.",
        "step1_badge": "STEP 1 · 100% FREE INSTANT CHECK",
        "drop_title_pre": "Drop your Canva PDF here, or ",
        "drop_title_link": "browse file",
        "drop_sub_1": "Measures exact CMYK Total Ink Coverage (TAC %), object ICC/RGB, live transparency, unembedded fonts & bleed boxes.",
        "drop_sub_2": f"Up to {max_upload_mb} MB · {max_pages} pages · Auto-deleted in {ttl_hours}h · No signup.",
        "loading_title_init": "Inspecting PDF with Ghostscript & pikepdf…",
        "loading_sub_init": "Measuring pixel-level CMYK Total Ink Coverage and PDF/X-1a compliance (usually 5–15 seconds).",
        "err_default": "Something went wrong.",
        "btn_retry": "Try another PDF",
        "verdict_default": "PREFLIGHT RESULT",
        "btn_new_file": "Check another file",
        "defects_heading": "Rejection risks detected",
        "warnings_heading": "Prepress notes & low-DPI photo warnings",
        "low_dpi_honest": "Honest check: PDF conversion cannot invent missing pixels in low-resolution (<285 DPI) photos. If flagged above, swap those photos in Canva for sharper originals before printing.",
        "already_passed_note": "Good news: this PDF already passed strict PDF/X-1a:2001 checks. You probably don’t need to pay unless you want to re-run it with a different bleed or pure B&W Grayscale preset.",
        "step2_badge": "STEP 2 · ONE-TIME FIX",
        "checkout_title": "Convert to print-ready PDF/X-1a:2001",
        "checkout_desc": "Re-separates ink to ≤240% TAC (CGATS21 CRPC1), strips object ICC/RGB, flattens transparency while keeping opaque text sharp vector, embeds all fonts, and adds mirror bleed.",
        "price_sub": "one-time · no subscription",
        "preset_legend": "Choose your print output preset",
        "btn_checkout": f"Fix & Download PDF/X-1a — {price_display} One-Time",
        "checkout_footnote": "Secure one-time checkout via Creem (Card & Alipay). Returns here automatically to download your verified file.",
        "ready_badge": "VERIFIED PDF/X-1a:2001 READY",
        "ready_title": "Your print-ready PDF passed strict IngramSpark / KDP checks",
        "btn_download": "Download Fixed PDF/X-1a",
        "ready_ttl": f"Link stays active for {ttl_hours} hours before files are permanently wiped.",
        "ready_low_dpi_title": "Prepress reminder: your original PDF contained low-resolution (<285 DPI) photos (conversion cannot invent missing pixels — swap them in Canva if sharpness is critical):",
        "paid_failed_badge": "PAYMENT RECEIVED · DELIVERY BLOCKED (DO NOT PAY AGAIN)",
        "paid_failed_title": "Your payment succeeded, but this file did not pass our strict PDF/X-1a quality gate",
        "paid_failed_help": "Please do not pay again. Contact support with your Job ID / Creem Order ID below for a free manual check or a full refund within 3 business days.",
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
                "a": "Most free converters target generic SWOP v2 (~300% total ink) or leave object-level /ICCBased sRGB profiles and live transparency inside the file. IngramSpark strictly enforces PDF/X-1a:2001 and ≤240% TAC.",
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
                "a": "Yes. InkCap's entire server and prepress engine are public open-source (GNU AGPLv3 on GitHub) so anyone can audit the code. Conversions run inside sandboxed Ghostscript (-dSAFER) subprocesses, unembedded custom fonts are blocked before checkout (HTTP 422, zero charge), every paid file must pass an automated post-fix pixel-level PDF/X-1a quality gate (with a 3-business-day refund guarantee via Creem), and files are deleted within 24 hours.",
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
            "meta_description": f"{brand} Terms of Service, {price_display} one-time pricing, and 3-business-day refund guarantee.",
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
            "metric_pdfx_ok": "COMPLIANT",
            "metric_color": "Obj ICC / RGB",
            "metric_trans": "Transparency",
            "metric_fonts": "Unembedded Fonts",
            "metric_boxes": "Missing Boxes",
            "meta_tpl": "{pages} page(s) · {kb} KB · Page 1 size {box}",
            "verdict_pass": "PASSES STRICT PDF/X-1a CHECKS",
            "verdict_fail": "LIKELY REJECTED · {n} DEFECT(S) FOUND",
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
            "btn_checkout_default": f"Fix & Download PDF/X-1a — {price_display} One-Time",
            "recover_loading": "Looking up order…",
            "recover_btn": "Recover download",
            "recover_empty": "Please paste your Creem Order ID (e.g. ord_...).",
            "recover_not_found": "No active paid order found for that Order ID (files are deleted after 24h).",
            "unfixable_fonts_tpl": "Missing custom font(s): {fonts}",
        },
    }

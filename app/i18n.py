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
            "label": "IngramSpark / KDP Cover (Color CMYK)",
            "subtitle": 'Adds 0.125" mirror bleed on all 4 sides · PDF/X-1a:2001 · ≤240% TAC · No crop marks',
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
            "label": "IngramSpark / KDP 彩色封面（CMYK 四边出血）",
            "subtitle": "四边自动补齐 0.125 英寸镜像出血 · 严格 PDF/X-1a:2001 · 总墨量 ≤240% · 无裁切线",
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
            "title": "Fix IngramSpark 240% Total Ink Limit Error from Canva PDF — InkCap",
            "meta_description": "Canva PDF rejected by IngramSpark for exceeding 240% Total Ink Coverage (TAC)? Check exact ink % free in 10 seconds, then fix to strict PDF/X-1a:2001 for $9 one-time.",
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
            "title": "Convert Canva PDF to Strict PDF/X-1a:2001 (No Acrobat Needed) — InkCap",
            "meta_description": "Convert any Canva PDF Print export into strict ISO 15930-1 PDF/X-1a:2001 with embedded fonts, flattened transparency, 0.125\" mirror bleed, and ≤240% CMYK ink.",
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
            "title": "Fix IngramSpark ICC Profile & RGB Color Space Rejection from Canva — InkCap",
            "meta_description": "IngramSpark rejected your Canva PDF for embedded ICC color profiles or RGB elements? Strip object-level ICCBased profiles and convert cleanly to CMYK PDF/X-1a:2001.",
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
            "footer_links": [
                ("/fix-ingramspark-240-ink-limit", "修复 240% 总墨量报错"),
                ("/canva-to-pdf-x-1a-2001", "Canva 转 PDF/X-1a:2001"),
                ("/fix-ingramspark-icc-profile-rejected", "修复 ICC 色彩配置拒稿"),
            ],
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
            },
        }

    return {
        "html_lang": "en",
        "nav_ink": "240% Ink Limit",
        "nav_pdfx": "PDF/X-1a:2001",
        "nav_icc": "ICC / RGB Fix",
        "page_title_home": f"{brand} — Free Canva to IngramSpark / KDP PDF/X-1a Preflight & {price_display} Fix",
        "meta_desc_home": (
            f"Free instant IngramSpark & KDP preflight check for Canva PDFs. Detect >240% ink limit, "
            f"embedded ICC profiles, RGB, live transparency, and missing bleed — fix to PDF/X-1a:2001 for {price_display} one-time."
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
        "footer_links": [
            ("/fix-ingramspark-240-ink-limit", "Fix 240% Ink Limit"),
            ("/canva-to-pdf-x-1a-2001", "Canva to PDF/X-1a:2001"),
            ("/fix-ingramspark-icc-profile-rejected", "Fix ICC Profile Error"),
        ],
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
        },
    }

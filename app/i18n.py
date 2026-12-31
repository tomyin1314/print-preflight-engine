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
        "ingramspark-black-text-checker": {
            "slug": "ingramspark-black-text-checker",
            "tool": "ink-detail",
            "title": "IngramSpark Black Text Checker | 100% K & PDF Hairlines",
            "meta_description": "Check PDF text up to 24 pt for rich black, RGB and gray. Locate strokes under 0.125 pt on the page before printing with IngramSpark. Free, on your device.",
            "eyebrow": "IngramSpark · PDF preflight",
            "h1": "Is your black text really black ink only?",
            "lead": "Find mixed black text and fragile lines. Select eligible text to preview a pure K fix on your device.",
            "steps": "How to review your file",
            "why_rejected": [
                "Select a finding to see it on the page. Tick eligible black text and preview the change for free.",
                "For black body copy, set the source text to C0 M0 Y0 K100. Keep intentional colors separate.",
                "Check thin rules at final print size. Increase their weight in the source file and export again."
            ],
            "faqs": [
                {
                    "q": "Does IngramSpark require 24 pt text?",
                    "a": "No. For best results IngramSpark recommends 100% black for body text at 24 pt or below. You can use smaller type. Review intentional color and reversed text separately."
                },
                {
                    "q": "Why can RGB black look fine on screen?",
                    "a": "RGB 0/0/0 can separate into several inks during conversion. For CMYK type, 100% K with no cyan, magenta or yellow uses only the black plate. DeviceGray black is reported separately."
                },
                {
                    "q": "What counts as a hairline?",
                    "a": "IngramSpark recommends at least 0.125 pt at 100% black for rules. Here, thinner vector strokes and zero-width device hairlines are flagged. Light strokes and filled shapes still need a visual check."
                },
                {
                    "q": "Will a clean report guarantee print approval?",
                    "a": "No. This is a check of paint instructions, not a separation proof. It cannot identify body copy by intent or check outlined text, scans, clipping, overprinting or the appearance after flattening. Review a printed proof."
                }
            ],
            "default_preset": "ingramspark_cover"
        },
        "kdp-to-ingramspark-pdf-checker": {
            "slug": "kdp-to-ingramspark-pdf-checker",
            "tool": "transfer",
            "title": "KDP to IngramSpark PDF Checker | Cover & Interior",
            "meta_description": "Check a KDP paperback PDF against your IngramSpark dimensions. Find page size differences, font and ICC clues, then decide what to re-export. No upload.",
            "eyebrow": "KDP to IngramSpark · Paperback",
            "h1": "Can I reuse my KDP PDF on IngramSpark?",
            "lead": "Compare your existing paperback file with the new project. See which pages need layout changes and which need a closer technical check.",
            "default_preset": "no_bleed_cmyk",
            "steps": "Three checks before you switch printers",
            "why_rejected": [
                "Match the binding, paper, trim, final page count and bleed settings in your new project. Use its latest template.",
                "Overlay the cover on the new spine, barcode and safety guides even if the outer size matches. Check individual interior pages for binding clearance and artwork at the cut.",
                "If you received a notice, check whether you can proceed. Compare a proof after color changes. Resolve missing fonts and layout issues in the source."
            ],
            "faqs": [
                {
                    "q": "Can I reuse the spine width from KDP?",
                    "a": "Paper, binding and page count affect the spine. Use the new template. The outer PDF box alone cannot locate the spine."
                },
                {
                    "q": "Why did IngramSpark flag an ICC profile after KDP accepted my file?",
                    "a": "Images and other objects can carry their own profiles. Read the full notice to see which file it names and whether you can proceed."
                },
                {
                    "q": "Does this upload or convert my book?",
                    "a": "This page reads the PDF in your browser. A deeper scan requires a separate file selection and upload. Matching dimensions cannot guarantee acceptance."
                }
            ]
        },
            "bookvault-pdf-size-checker": {
                "slug": "bookvault-pdf-size-checker",
                "tool": "bookvault",
                "title": "Bookvault PDF Size Checker | Compare Cover & Interior to Template",
                "meta_description": "Compare paperback pages or a full cover to Bookvault template dimensions. Find mixed sizes, spreads and page differences in mm or inches locally.",
                "eyebrow": "Bookvault · Paperback",
                "h1": "Bookvault PDF size checker",
                "lead": "Use the full dimensions on your template to see which pages differ and by how much.",
                "default_preset": "no_bleed_cmyk",
                "steps": "What if Bookvault file validation failed on size?",
                "why_rejected": [
                    "Check trim, paper, binding and final page count. Get a new template if any of these changed.",
                    "Export individual interior pages and a single wraparound outer cover. Check for extra marks or scaling at export.",
                    "Correct the source file, export at actual size and compare again. Review bleed, spine placement and safe areas separately."
                ],
                "faqs": [
                    {
                        "q": "Can I enter the finished trim size?",
                        "a": "Use the full PDF dimensions on your template. Finished trim may exclude bleed. Check which measurement is the width."
                    },
                    {
                        "q": "Does a size match guarantee approval?",
                        "a": "A match only describes the page boundary. Check artwork, spine placement, bleed and fonts separately before Bookvault validation."
                    }
                ]
            },
        "ingramspark-cover-size-checker": {
            "slug": "ingramspark-cover-size-checker",
            "tool": "ingram-cover",
            "title": "IngramSpark Cover Size Checker | Compare PDF and Template",
            "meta_description": "Compare your cover PDF with the full IngramSpark template size. See width and height differences in inches or mm and review rotation, crop and bleed locally.",
            "eyebrow": "IngramSpark · Cover size checker",
            "h1": "Does your cover PDF fit the template?",
            "lead": "Compare the entire PDF page with your IngramSpark template, including the space around the artwork.",
            "default_preset": "ingramspark_cover",
            "steps": "How to fix “PDF Document Size is Incorrect”",
            "why_rejected": [
                "Get a fresh template if the page count, binding, paper or trim size has changed. Read the full document size at the lower left, including any marks and white space.",
                "Compare the exported single-page cover with that size. If the page is too small, check for automatic cropping. If it is too large, check for added printer marks or extra bleed.",
                "Correct the document in your design app, export at actual size and check again. Review artwork against the guides on the official template before submitting."
            ],
            "faqs": [
                {"q": "Can I use my book’s trim size as the target?", "a": "No. Trim describes a finished page. Use the complete document width and height specified on your IngramSpark cover template."},
                {"q": "Can you measure the printed spine from the PDF?", "a": "A page boundary does not identify the spine. Compare the template spine width with the distance between the spine guides in your source design."},
                {"q": "Does a size match confirm bleed or acceptance?", "a": "No. PDF boxes describe geometry. They do not prove that artwork reaches the bleed guides or that text and barcodes are safe."}
            ],
        },
        "make-pdf-pages-same-size": {
            "slug": "make-pdf-pages-same-size",
            "tool": "resize",
            "editor": True,
            "title": "Make All PDF Pages the Same Size Free | A4, Letter & Book Sizes",
            "meta_description": "Find mixed sizes, choose the most common size or set a new one. Preview the fit and download a uniform PDF with the original proportions.",
            "eyebrow": "Page size & scale",
            "h1": "Make PDF pages the same size",
            "lead": "Spot the odd page and fit every sheet to A4, Letter or a book size. Preview the margins before you download. Artwork stays in proportion.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How will resizing affect print quality?",
            "why_rejected": [
                "Compare the visible page sizes. A tie defaults to the first matching size in the document.",
                "Fit centers the entire page. Different proportions leave white margins. Choose a full page size including any required bleed.",
                "Enlarging a page to 125% reduces a 300 ppi image to 240 ppi. Check actual images separately before printing."
            ],
            "faqs": [
                {
                    "q": "Will this stretch my artwork?",
                    "a": "No. Width and height scale together. Output page boxes match the target sheet. Check margins and bleed again."
                },
                {
                    "q": "Can I resize a book to 6 × 9 inches?",
                    "a": "Yes, choose 6 × 9 for a book without bleed. For a full-bleed interior, enter your printer’s larger PDF dimensions."
                }
            ]
        },
        "remove-crop-marks-from-pdf": {
            "slug": "remove-crop-marks-from-pdf",
            "tool": "crop",
            "editor": True,
            "title": "Remove Crop Marks from PDF Free | Keep Bleed or Trim to Size",
            "meta_description": "Remove printer marks outside the artwork. Compare TrimBox and BleedBox or set four margins for Canva exports. Preview each page before downloading.",
            "eyebrow": "Crop marks & bleed",
            "h1": "Remove crop marks from a PDF",
            "lead": "Keep the bleed or trim to the finished size. If your Canva PDF has no usable page boxes, adjust each edge and preview the corners.",
            "default_preset": "no_bleed_cmyk",
            "steps": "Which edge should you keep?",
            "why_rejected": [
                "TrimBox is the finished edge. BleedBox can keep extra artwork for trimming. Inspect the corners before choosing either.",
                "If a Canva PDF has no usable boxes, measure the unwanted margins and enter them manually. The same settings apply to every page.",
                "Check the exported size at full zoom. Marks inside the retained area remain visible. Re-export from the original design if they overlap artwork."
            ],
            "faqs": [
                {
                    "q": "Can I keep bleed without the crop marks?",
                    "a": "Choose the bleed box if it ends before the marks. If the marks touch the trim, check the source design with your printer."
                },
                {
                    "q": "Is this permanent redaction?",
                    "a": "No. Changing the printable area can leave hidden content in the file. Do not use it to remove confidential information."
                }
            ]
        },
        "split-pdf-spreads": {
            "slug": "split-pdf-spreads",
            "tool": "split",
            "editor": True,
            "title": "Split PDF Spreads into Single Pages | A3 to A4, Books & Comics",
            "meta_description": "Split landscape A3 into two A4 pages or separate InDesign portfolio spreads. Preview reading order, keep single covers and download locally.",
            "eyebrow": "Books, magazines & comics",
            "h1": "Split PDF spreads into single pages",
            "lead": "Turn a landscape A3 spread into two A4 pages. Preview a portfolio in reading order and keep single covers intact.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to check a split book",
            "why_rejected": [
                "Keep the front and back covers intact if they are already single pages. Turn off the portrait exception for tall two-page layouts.",
                "Check the center fold and reading order. Each half is exactly half the visible width unless you add an overlap.",
                "Overlap repeats artwork from across the fold. It does not create new bleed on the outer edges. Check the dimensions against your printer’s template."
            ],
            "faqs": [
                {
                    "q": "How can I split an A3 PDF into two A4 pages?",
                    "a": "Use a 420 × 297 mm landscape page with no overlap. Each half measures 210 × 297 mm. Check for crop marks or extra bleed before splitting."
                },
                {
                    "q": "Can I split an imposed booklet or an InDesign portfolio?",
                    "a": "For an InDesign portfolio, export as Pages when the source is available. This tool splits adjacent reading pairs. Printer spreads such as 8 | 1 and 2 | 7 need reordering, so request the original single pages."
                },
                {
                    "q": "Can I split manga in right-to-left order?",
                    "a": "Yes. The right half is placed first within each pair. Single pages stay in sequence."
                },
                {
                    "q": "Does splitting delete the other half?",
                    "a": "The other half is clipped for viewing and printing. Text extraction may still find it. This is unsuitable for redaction."
                }
            ]
        },
        "pdf-to-pdf-x-1a-converter": {
            "slug": "pdf-to-pdf-x-1a-converter",
            "tool": "pdfx",
            "title": "PDF/X-1a:2001 Converter | Free PDF Check & Preview",
            "meta_description": "Check your PDF for free. If it qualifies, compare one page before and after conversion. Pay only if you want the full converted file.",
            "eyebrow": "PDF/X-1a converter",
            "h1": "Convert PDF to PDF/X-1a:2001",
            "lead": "Check what needs fixing and compare one page before and after conversion. Review color, transparency and page size before you pay.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to save your file as PDF/X-1a",
            "why_rejected": [
                "Confirm that your printer wants PDF/X-1a:2001. If they ask for PDF/X-4 or a specific press profile, check with them first.",
                "Upload the PDF for a source report. Review missing fonts, low-resolution images, transparency and color before choosing the print settings.",
                "Choose the file type, color and bleed. Compare the sample page for color shifts and changes at the edges before ordering the full PDF."
            ],
            "faqs": [
                {
                    "q": "Can I convert without Acrobat?",
                    "a": "Yes. Export a PDF from your design app, then check it here. The free preview covers one selected page. Full-file conversion is optional."
                },
                {
                    "q": "Will conversion fix every print issue?",
                    "a": "Missing glyphs, blurry images and incorrect artwork may need edits in the source file. Check the final proof with your printer."
                }
            ]
        },
        "canva-pdf-to-cmyk": {
            "slug": "canva-pdf-to-cmyk",
            "tool": "cmyk",
            "title": "Canva PDF Still RGB? Check & Convert to CMYK for Print",
            "meta_description": "Check your Canva PDF Print file for RGB and mixed colors. See affected pages, preview a page if eligible and decide whether you need CMYK conversion.",
            "eyebrow": "Canva PDF Print · Color check",
            "h1": "Does your Canva PDF need CMYK conversion?",
            "lead": "Find RGB artwork and mixed colors by page. If your printer accepts RGB or you can export CMYK from Canva, you may be ready to print without paying for conversion.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to check a Canva PDF before sending it to print",
            "why_rejected": [
                "Export PDF Print from Canva. Choose CMYK if available and required. Check the exported PDF, since the colors on your screen cannot tell you which color spaces the file uses.",
                "Choose the file to check its dimensions on your device. Confirm upload for the color report. In the sample above, page 1 uses both RGB and CMYK. Page 2 contains RGB and an ICC profile.",
                "Review the flagged pages against the print brief. If you need PDF/X-1a and the file qualifies, preview one page for free. Compare bright colors, shadows and small type before ordering the full file."
            ],
            "faqs": [
                {
                    "q": "Can I get a print PDF if Canva only offers RGB?",
                    "a": "Ask whether the shop converts RGB for its press. If it does, send the PDF Print export and request a proof. If it needs CMYK, ask which output profile and PDF standard it accepts."
                },
                {
                    "q": "Why does my Canva PDF still show ICC after a CMYK export?",
                    "a": "A CMYK image can carry an ICC profile too. Look for RGB separately in the report. If you see only an ICC warning, check the printer’s rules for embedded profiles."
                },
                {
                    "q": "Can InkCap match a custom press profile or brand color?",
                    "a": "InkCap uses preset conversion profiles. You cannot supply a custom ICC file. For critical colors, ask your printer for a physical proof on the intended paper."
                }
            ]
        },
        "pdf-cmyk-checker": {
            "slug": "pdf-cmyk-checker",
            "tool": "cmyk",
            "title": "Free PDF CMYK Checker | Find RGB and Mixed Color Pages",
            "meta_description": "Confirm upload to see where your PDF uses RGB, CMYK or grayscale. Find mixed pages and check for embedded ICC profiles before printing.",
            "eyebrow": "PDF color checker",
            "h1": "Is your PDF CMYK or RGB?",
            "lead": "Find the pages that use RGB, CMYK or both. See where ICC profiles appear and which pages to review before printing.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to read your PDF color report",
            "why_rejected": [
                "Look for RGB in photos and illustrations, even when the text is black. A single page can contain several color spaces.",
                "Check which color spaces your printer accepts. An embedded ICC profile can describe RGB, CMYK or gray. It does not automatically mean a problem.",
                "If CMYK is required, compare a converted page with the original. Check bright colors and ask your printer about spot inks."
            ],
            "faqs": [
                {
                    "q": "Does no RGB mean my PDF is CMYK?",
                    "a": "No. Gray, spot colors and unrecognized objects may be present. The scan looks for color instructions and image definitions, not the final printed appearance."
                },
                {
                    "q": "Do I need to upload the file?",
                    "a": "Only the size check runs locally. Confirm the upload to inspect page colors and get a free preflight report."
                }
            ]
        },
        "research-poster-size-checker": {
            "slug": "research-poster-size-checker",
            "tool": "poster",
            "title": "Research Poster Size Checker | Check PDF Dimensions Free",
            "meta_description": "Compare a research poster PDF with a conference size or print order. Preview scaling, white space, roll width and estimated image resolution locally.",
            "eyebrow": "Research poster size checker",
            "h1": "Will your poster fit the print order?",
            "lead": "Check the exported PDF against the size you ordered. Preview the fit before sending it to the print desk.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to check a conference poster",
            "why_rejected": [
                "Choose the final PDF exported from PowerPoint, Canva or InDesign. The preview uses its visible page area after rotation.",
                "Enter the print width first, then the height. Check your conference limits separately. Fit keeps the whole design in proportion.",
                "If the size differs, confirm scaling with the print desk or export again at the requested dimensions. The checker leaves your PDF unchanged."
            ],
            "faqs": [
                {
                    "q": "Can a 36 × 48 inch poster fit a 36 inch roll?",
                    "a": "The shorter side fits exactly if rotation is allowed. Leave room for any margins or bleed required by the printer."
                },
                {
                    "q": "What happens when a poster is printed at twice its size?",
                    "a": "Scaling 18 × 24 in to 36 × 48 in halves the effective image resolution. An image at 300 PPI becomes 150 PPI. Text and vector artwork behave differently."
                }
            ]
        },
        "pdf-page-size-checker": {
            "slug": "pdf-page-size-checker",
            "tool": "size",
            "title": "PDF Page Size Checker | Check A4, Letter & Mixed Pages",
            "meta_description": "Check all PDF pages against A4 or US Letter, allow rotation and set a tolerance in mm. Find wrong page numbers in a thesis or appendix without uploading.",
            "eyebrow": "PDF page size checker",
            "h1": "Check every page size in your PDF",
            "lead": "Check every page against A4 or US Letter. Find a mismatched appendix by page number, with dimensions in mm, inches and points.",
            "default_preset": "no_bleed_cmyk",
            "steps": "Which page size should you use?",
            "why_rejected": [
                "Start with the paper size (MediaBox). A cropped PDF can display a smaller area in a viewer.",
                "Compare each group with your printer’s required dimensions. Check the orientation of rotated pages separately.",
                "If a book has one odd page, check its export settings. For artwork that reaches the edge, allow for bleed before resizing."
            ],
            "faqs": [
                {
                    "q": "How do I check if all PDF pages are A4?",
                    "a": "Choose A4 and set your tolerance. A4 is 210 × 297 mm. If a merged appendix uses US Letter, the report lists its page numbers. Check binding margins separately."
                },
                {
                    "q": "Can I find a single page with a different size?",
                    "a": "Yes. Pages are grouped by their original paper dimensions before rotation. Each group lists its page numbers."
                },
                {
                    "q": "Is MediaBox the finished book size?",
                    "a": "It can include bleed and printer marks. Use the printer’s trim specification to confirm the finished size."
                }
            ]
        },
        "kdp-bleed-calculator": {
            "slug": "kdp-bleed-calculator",
            "tool": "bleed",
            "title": "KDP Bleed Calculator & Paperback Size Chart | InkCap",
            "meta_description": "Find the PDF size for 6 × 9, 8.5 × 11 and 14 other KDP paperback interiors. Compare trim and bleed in inches and mm, then check your PDF locally.",
            "eyebrow": "KDP · Paperback interiors",
            "h1": "KDP bleed calculator",
            "lead": "Choose the finished size of one page. Get the PDF size to enter in Canva or your layout editor, then check your export on this device.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to set up interior bleed",
            "why_rejected": [
                "Choose the trim size you selected in KDP. If any artwork runs to the edge, choose bleed for the entire manuscript.",
                "With bleed, add 0.125 in to the outside edge and 0.125 in each to the top and bottom. Keep the binding edge at the trim line and leave a separate inside margin for text.",
                "Export single pages in reading order. Compare the PDF size below and check the artwork and margins in KDP Print Previewer."
            ],
            "faqs": [
                {
                    "q": "What size is a 6 × 9 inch KDP page with bleed?",
                    "a": "Use 6.125 × 9.25 in for every interior page. Without bleed, keep the page at 6 × 9 in."
                },
                {
                    "q": "Can I use this for a book cover?",
                    "a": "Use the cover checker for the full spread. Cover width depends on the spine, page count and paper stock."
                },
                {
                    "q": "Does the right PDF size prove the bleed is correct?",
                    "a": "No. Page dimensions cannot show whether artwork reaches the edge or text is safely inside the margins."
                }
            ]
        },
        "pdf-font-embedding-checker": {
            "slug": "pdf-font-embedding-checker",
            "tool": "fonts",
            "title": "Free PDF Font Embedding Checker | InkCap",
            "meta_description": "Find unembedded fonts in a PDF before sending it to KDP or IngramSpark. See missing font names and which ones need a new export. Free report, no account.",
            "eyebrow": "PDF · Font embedding",
            "h1": "Are the fonts embedded in your PDF?",
            "lead": "Choose a PDF to check its size locally. Confirm the free upload to see which font names lack embedded data and which need attention in the source file.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to fix fonts that are not embedded",
            "why_rejected": [
                "Check the names in the original PDF report. A missing font can change line breaks or substitute glyphs on another computer.",
                "Open the source document and use an installed font licensed for PDF embedding. Replace restricted fonts or ask the designer for an embedded export.",
                "Enable font embedding when exporting a print PDF. Check the new file and compare headings, symbols and page breaks before printing."
            ],
            "faqs": [
                {
                    "q": "Does Embedded Subset mean a font is missing?",
                    "a": "No. A subset can include just the glyphs used in the document. That is different from a font reference without embedded data."
                },
                {
                    "q": "Can InkCap recover a missing custom font?",
                    "a": "No. Re-export from the original design with the font installed and embedding allowed. InkCap cannot reconstruct the original glyphs."
                },
                {
                    "q": "What if my pages contain only scans or outlined letters?",
                    "a": "Images and paths can look like text without using any PDF font. A clean font check cannot establish that text is searchable or sharp."
                }
            ]
        },
        "canva-300-dpi-checker": {
            "slug": "canva-300-dpi-checker",
            "tool": "dpi",
            "title": "Canva 300 DPI Checker & Print Size Calculator",
            "meta_description": "Check a Canva photo at its printed size. Calculate effective DPI and the pixels needed for 300 DPI, then find low-resolution images in an exported PDF.",
            "eyebrow": "Canva · Print size calculator",
            "h1": "Will your Canva image print at 300 DPI?",
            "lead": "Enter the pixels you kept after cropping and the size of the picture on the page. The calculator runs on this device.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to export sharper images from Canva",
            "why_rejected": [
                "Choose a larger original or make the photo smaller in your design. For a full-bleed image, include the part beyond the trim line.",
                "Download as PDF Print. Follow your printer’s instructions for bleed and crop marks. Check the exported PDF again if you resize or compress it.",
                "To check multiple images, choose the PDF below and confirm upload. The free report lists flagged placements by page."
            ],
            "faqs": [
                {
                    "q": "Why does Canva PDF Print still look blurry?",
                    "a": "A 1200 px photo prints at 300 DPI across 4 inches and at 200 DPI across 6 inches. Export settings cannot restore missing detail."
                },
                {
                    "q": "Can I calculate the pixels I need before I have a photo?",
                    "a": "Yes. Enter the printed width and height and leave both pixel fields blank. Allow extra pixels if you plan to crop."
                },
                {
                    "q": "Will the PDF scan flag every picture below 300 DPI?",
                    "a": "The scanner flags raster placements below 285 DPI and skips those under 0.25 in on either side. Review the 285–299 range separately. Text and vector paths have no fixed pixel resolution."
                }
            ]
        },
        "ingramspark-low-resolution-images": {
            "slug": "ingramspark-low-resolution-images",
            "tool": "dpi",
            "title": "IngramSpark Low Resolution Images in File | Find Affected Pages",
            "meta_description": "Read an IngramSpark image warning locally. Check a cover or interior PDF for low-resolution images by page and calculate replacement pixel dimensions.",
            "eyebrow": "IngramSpark · File warnings",
            "h1": "IngramSpark “Low Resolution Images in File”",
            "lead": "Paste the English notice to identify the issue on this device. To find affected pages, select the named PDF and confirm a free upload.",
            "default_preset": "no_bleed_cmyk",
            "steps": "Which images should I replace?",
            "why_rejected": [
                "Cover: aim for 300 PPI or higher at the full printed size. Check the background across the back, spine and front, including bleed.",
                "Interior: inspect each image at its placed size. Images below 72 PPI risk rejection. A warning alone does not tell you whether the upload is blocked.",
                "Use the page number and target pixels in the report to replace the original or reduce its size. Export again, recheck and inspect a printed proof."
            ],
            "faqs": [
                {
                    "q": "Why is my page missing from the report?",
                    "a": "InkCap flags placements below 285 DPI and excludes those smaller than 0.25 in on either side. Some lists are shortened. Review the printer’s warning even if the scan is clear."
                },
                {
                    "q": "Does 300 PPI apply to text too?",
                    "a": "The calculation applies to raster images. Live text and vector shapes scale differently. Check rasterized lettering and line art carefully on a proof."
                },
                {
                    "q": "Will conversion fix low resolution and ICC together?",
                    "a": "PDF/X conversion may address color profiles. Replace low-resolution artwork separately. There is no charge to recheck the new PDF."
                }
            ]
        },
        "pdf-dpi-checker": {
            "slug": "pdf-dpi-checker",
            "tool": "dpi",
            "title": "Free PDF DPI Checker | Scan up to 500 Pages",
            "meta_description": "Check up to 500 PDF pages for free. Find every flagged image below 285 effective DPI by page, see replacement sizes for 300 DPI and download the full CSV.",
            "eyebrow": "PDF · Image resolution",
            "h1": "Find low-resolution images in your PDF",
            "lead": "Scan up to 500 pages for images below 285 effective DPI. See each flagged placement and the pixels needed for 300 DPI.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to fix a low-resolution image",
            "why_rejected": [
                "Check the page and placed dimensions in the original PDF report. Effective DPI changes when you resize an image on the page.",
                "Multiply the printed width and height in inches by 300. A 4 × 6 inch photo needs at least 1200 × 1800 pixels at 300 DPI.",
                "Replace the image with a higher-resolution original or print it smaller. Re-export without aggressive downsampling and check again."
            ],
            "faqs": [
                {
                    "q": "Why does a 300 DPI file get a warning?",
                    "a": "A 900 pixel image placed 6 inches wide prints at 150 DPI. Changing its metadata alone does not add detail."
                },
                {
                    "q": "Does a clear result mean all images reach 300 DPI?",
                    "a": "No. The check flags placed raster images below 285 DPI and skips images narrower or shorter than 0.25 in. Images from 285 to under 300 DPI need a separate review."
                },
                {
                    "q": "Can PDF conversion make a blurry photo sharp?",
                    "a": "No. Use a better original or reduce the printed size. Vector paths and live text are not raster images."
                }
            ]
        },
        "kdp-cover-size-checker": {
            "slug": "kdp-cover-size-checker",
            "title": "KDP Cover Size Checker | Fix Expected Cover Size Errors",
            "meta_description": "Paste KDP’s expected cover size error to compare the submitted file size and find the difference. Check your PDF or calculate paperback spine width for free.",
            "eyebrow": "KDP · PRINT COVERS",
            "h1": "Fix a KDP cover size mismatch",
            "lead": "Paste the size error from KDP to see how much to adjust your cover. You can also calculate the spine width or check your PDF on this device.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to fix a KDP cover size mismatch",
            "why_rejected": [
                "Use the final interior page count, including blank pages. Match the trim, ink and paper to your KDP project. If KDP already gave you an expected size, use that instead.",
                "Export the back, spine and front as one page. For paperbacks the full width is twice the trim width plus the spine and 0.25 in. The height is the trim height plus 0.25 in.",
                "Adjust the canvas in the original design. Extend the artwork to the bleed edge, remove template guides and crop marks, then check the new PDF in KDP Print Previewer."
            ],
            "faqs": [
                {"q": "Why does KDP say “Your expected cover size is … but the submitted file size is …”?",
                 "a": "KDP compares the full cover PDF with your print settings. If it expects 12.75 × 9.25 in and your file is 12.50 × 9.00 in, both sides are 0.25 in short. For a paperback, check for 0.125 in bleed on all four outer edges. If only the width differs, check the page count and paper stock before resizing."},
                {"q": "What size is a 6 × 9 paperback cover with 200 pages?",
                 "a": "With black ink on white paper the spine is 0.4504 in and the complete spread is 12.7004 × 9.25 in. Cream paper changes the same book to 12.75 × 9.25 in."},
                {"q": "How do I check a hardcover or custom trim size?",
                 "a": "Choose the KDP dimensions option. Enter the full width and height in inches from the official calculator or error message. Hardcover wraps and hinges need their own template."},
                {"q": "Does a size match fix an error processing my cover?",
                 "a": "A match only checks the PDF sheet size. Review orientation, template layers, barcode, spine text and bleed separately. Conversion cannot resize a layout or guarantee acceptance."}
            ]
        },
        "inkcap-vs-printpdfx": {
            "slug": "inkcap-vs-printpdfx",
            "study": "comparison",
            "title": "InkCap vs PrintPDFX | Text, ink and PDF size compared",
            "meta_description": "Compare seven PDFs converted to PDF/X-1a. See how InkCap and PrintPDFX handled selectable text, 240% ink coverage and file size on the same 18 pages.",
            "eyebrow": "PDF/X-1a comparison · 7 files · 18 pages",
            "h1": "InkCap vs PrintPDFX for print PDFs",
            "lead": "Both tools kept peak ink at or below 240% in our tests. PrintPDFX made smaller files. InkCap kept more text selectable on pages with transparent artwork.",
            "default_preset": "no_bleed_cmyk",
            "steps": "Which PDF converter fits your book?",
            "why_rejected": [
                "For a text-only interior, try PrintPDFX first. Both tools retained all 590 words in our test. The free output was 34 KB, compared with 2.60 MB from InkCap.",
                "If you use shadows, translucent shapes or layered illustrations, search the converted file for a phrase on each affected page. Look at the small type and check the page size.",
                "If your result already meets the printer’s requirements, you can skip a paid fix. Otherwise, check your PDF here and preview one page before deciding."
            ],
            "faqs": [
                {
                    "q": "Is PrintPDFX free?",
                    "a": "Yes. We used its free browser converter. InkCap offers a free check and one-page preview on eligible files, then charges $9 for a full-file fix."
                },
                {
                    "q": "Did PrintPDFX remove the text?",
                    "a": "The letters were visible on the flattened pages. Our extraction test could no longer find them as text. On the two files without live transparency, both tools matched every word."
                },
                {
                    "q": "Does the test predict printer approval?",
                    "a": "No. These are software checks on seven files. Check your printer’s proof for page order, margins, colour and readability before you approve a print run."
                }
            ]
        },
        "flatten-pdf-transparency-keep-text": {
            "slug": "flatten-pdf-transparency-keep-text",
            "study": "layers",
            "title": "How to flatten PDF transparency and keep text selectable | InkCap",
            "meta_description": "Try two PDF pages with the same words above and below a translucent shape. Download both files and test which text stays selectable after PDF/X-1a conversion.",
            "eyebrow": "Print guide · Canva and PDF/X-1a",
            "h1": "How to flatten PDF transparency and keep text selectable",
            "lead": "When a translucent shape covers a word, flattening can turn both into a single image. Move the type above the effect in your design if the letters should print in a solid colour.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to check your Canva export",
            "why_rejected": [
                "Keep body text on a separate layer above the artwork when the design allows. Move translucent panels behind the text, then export a fresh print PDF.",
                "Open the exported PDF and search for a short phrase. If you cannot select it in the original, start with the editable design. Conversion cannot recover text already baked into an image.",
                "Check the final PDF again after conversion. Compare thin strokes, small lettering and tint placement at high zoom. Use the printer’s preview for trim and margins."
            ],
            "faqs": [
                {
                    "q": "Why can I see the words but not select them?",
                    "a": "A raster image can show perfectly legible letters. A PDF reader needs text objects to select or search those letters. A watermarked image preview cannot test selection, so use the downloadable PDFs above."
                },
                {
                    "q": "Can every word stay as vector text?",
                    "a": "No. InkCap can preserve uncovered, opaque text. Words behind tints or other artwork may need to become part of the image to preserve the design."
                },
                {
                    "q": "Should I flatten my entire file before checking it?",
                    "a": "Keep a copy with editable text. If your printer needs flattened artwork, compare the exported and converted PDFs before deciding which one to submit."
                }
            ]
        },
        "mixam-ink-coverage-checker": {
            "slug": "mixam-ink-coverage-checker",
            "title": "Mixam Ink Coverage Checker | Free CMYK Calculator & PDF Scan",
            "meta_description": "Worried your Mixam prints look too dark? Add CMYK percentages without uploading, or scan a PDF for pages above 250% total ink before ordering a proof.",
            "eyebrow": "MIXAM · PRINT PROOF",
            "h1": "Will my Mixam print look too dark?",
            "lead": "Check a dark color or scan your PDF for heavy ink. Mixam suggests 150% to 250% total ink for your darkest colors. Paper and color profiles also affect the result.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to investigate dark prints before a reprint",
            "why_rejected": [
                "In your design file, sample a shadow where details disappeared. Enter the four CMYK percentages above. For a layered illustration, also scan the exported print PDF.",
                "Review pages above 250% first. Look for dense backgrounds, stacked shadows and overlapping artwork. Preserve text and lighter areas when adjusting your source.",
                "Compare the next proof on the intended paper. If the total looks reasonable but shadows still merge, check tonal contrast and confirm the color profile with Mixam before ordering a full run."
            ],
            "faqs": [
                {
                    "q": "Is 250% a Mixam rejection limit?",
                    "a": "Mixam gives a recommendation for dark colors. Review areas above 250% before proofing. A small dark spot and a large background can have the same peak, and a peak alone cannot predict rejection."
                },
                {
                    "q": "Why does InkCap also mention 240%?",
                    "a": "The conversion and orange preview use InkCap’s separate 240% target. A 245% color is within Mixam’s suggested range. That reading alone does not call for a paid conversion."
                },
                {
                    "q": "Should I increase black text to 150%?",
                    "a": "No. Keep ordinary black text as a single black ink when appropriate. The range is for dark color choices. A lighter color or black-only document can be below 150%."
                },
                {
                    "q": "Can a PDF scan predict the printed color?",
                    "a": "The scan estimates peak total area coverage (TAC) on rendered pages at 100 dpi. RGB conversion, profiles, the stock and the press can change the result. A physical proof is the best check."
                }
            ]
        },
        "lulu-white-bleed-margin-checker": {
            "slug": "lulu-white-bleed-margin-checker",
            "title": "Lulu White Bleed Margin | Free PDF Size & Bleed Calculator",
            "meta_description": "Did Lulu add a white bleed margin? Calculate the full-bleed size for your book interior without uploading, or check page 1 of a PDF for free.",
            "eyebrow": "LULU · BOOK INTERIORS",
            "h1": "Why did Lulu add a white border?",
            "lead": "Lulu can fill missing bleed with white space. Check your PDF size first, then see whether the artwork reaches all four edges.",
            "default_preset": "no_bleed_cmyk",
            "steps": "How to fix a white bleed margin in Canva",
            "why_rejected": [
                "Use the trim size from your Lulu project. Add 0.125 in on each side, including the binding edge. A 6 × 9 in book needs a 6.25 × 9.25 in interior PDF.",
                "In Canva, create a document at the full PDF size above. Extend backgrounds to the outer edge. Keep text and faces inside the safe area shown in Lulu’s template.",
                "Export as PDF Print, with single pages in reading order. Leave crop marks and extra bleed off if you already sized the canvas for bleed. Check the export in Lulu’s preview and order a proof."
            ],
            "faqs": [
                {
                    "q": "Lulu says a white bleed margin was added. Will it print?",
                    "a": "It may trim away on pages with white margins. If your pictures reach the trim line, a small shift during cutting can leave a white strip. Extend the original artwork through the bleed area."
                },
                {
                    "q": "My dimensions match. Why is there still a border?",
                    "a": "A PDF can have the right page size and still contain white padding. Inspect every edge at high zoom. The free comparison reads the first page’s MediaBox. It cannot verify artwork coverage, trim placement or every page."
                },
                {
                    "q": "Can I use this for a Lulu cover or a KDP interior?",
                    "a": "Use Lulu’s cover template for your binding and page count. KDP interiors use a different bleed pattern. This calculator is for single Lulu interior pages only."
                },
                {
                    "q": "Do I need to pay to remove the border?",
                    "a": "No. Adjust the artwork in your source file and export again. Optional PDF conversion addresses separate technical issues. It cannot draw missing artwork or guarantee Lulu approval."
                }
            ]
        },
        "drivethrurpg-ink-coverage-checker": {
            "slug": "drivethrurpg-ink-coverage-checker",
            "title": "Free DriveThruRPG PDF Ink Coverage Checker | 240% Limit",
            "meta_description": "Check a DriveThruRPG map, cover or interior PDF for total ink over 240%. See page peaks and preview a dark area before ordering a print proof.",
            "eyebrow": "DRIVETHRURPG · PRINT ON DEMAND",
            "h1": "Does your map exceed 240% ink coverage?",
            "lead": "Try one dark map or illustrated page. Check the total CMYK ink in the exported PDF before ordering a print proof.",
            "default_preset": "no_bleed_cmyk",
            "steps": "Check the shadows before you order a proof",
            "why_rejected": [
                "Start with a page where shaded rooms, a textured background and black linework overlap. Use a print PDF exported with the same settings as the book.",
                "Read the peak ink value for each page. If the preview offers “Highlight ink over 240%”, turn it on to locate heavy ink on the original page.",
                "Adjust the dark fills or images in your source file, export again and recheck. Inspect fine labels and shadows on a physical proof."
            ],
            "faqs": [
                {
                    "q": "What does the 240% limit mean for a colour map?",
                    "a": "Add the cyan, magenta, yellow and black percentages at one spot. A shadow with 70% cyan, 60% magenta, 50% yellow and 80% black totals 260%, even if the rest of the page is white."
                },
                {
                    "q": "Can I check just one page without uploading my whole book?",
                    "a": "Yes. Export one non-sensitive page you have permission to upload. Only the submitted pages are checked. Check the final cover and interior as separate PDFs, up to 50 MB and 120 pages per file."
                },
                {
                    "q": "Will a full-size battle map fit?",
                    "a": "Each PDF page must be at most 24 inches on its longest side and at most 320 square inches in area. For a larger poster, export a book-sized section at the original scale. The report covers only that section."
                },
                {
                    "q": "Does a result below 240% guarantee DriveThruRPG approval?",
                    "a": "No. InkCap independently samples each page at 100 DPI. Tiny details can be missed, and changing the output profile can change the readings. Check the trim, bleed and cover template separately."
                }
            ]
        },
        "fix-ingramspark-240-ink-limit": {
            "slug": "fix-ingramspark-240-ink-limit",
            "title": "IngramSpark Ink Coverage Over 240%? Check & Fix Your Cover",
            "meta_description": "Check an IngramSpark PDF for ink over 240%. See the flagged areas on a cover, compare a free preview when eligible and keep your existing page size.",
            "eyebrow": "INGRAMSPARK · TOTAL INK COVERAGE",
            "h1": "Does your PDF exceed 240% ink coverage?",
            "lead": "Find pages over 240% total ink. If your cover already fits the template, keep its size and compare the shadows in a one-page preview when eligible.",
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
        "canva-to-ingramspark-pdf-checker": {
            "slug": "canva-to-ingramspark-pdf-checker",
            "tool": "canva-ingram",
            "title": "Canva to IngramSpark PDF Checker | Cover & Interior",
            "meta_description": "Check Canva PDF Print dimensions against your IngramSpark cover template or interior trim. Check ICC, RGB and ink coverage free after upload.",
            "eyebrow": "CANVA PDF PRINT · BOOK PREFLIGHT",
            "h1": "Check a Canva PDF for IngramSpark",
            "lead": "Compare a full cover or interior with your target size on this device. Confirm upload to check ICC profiles, RGB, transparency, fonts and ink peaks over 240%.",
            "default_preset": "no_bleed_cmyk",
            "guide_heading": "How to export a Canva book for IngramSpark",
            "why_rejected": [
                "Make two PDFs. Build the cover on the full IngramSpark template, including the back, spine and front. Hide the template layer before export.",
                "Use single pages for the interior. For bleed, add 0.125 in at the top, bottom and outside edge only. A 6 × 9 in book needs 6.125 × 9.25 in pages with bleed.",
                "Choose PDF Print in Canva. If your canvas already includes bleed, avoid adding it twice. Zoom in on the corners, remove crop marks and check the exported size."
            ],
            "faqs": [
                {
                    "q": "Why did IngramSpark reject my Canva PDF?",
                    "a": "Start with the file named in the message. Compare size errors with the template. For ICC, color or transparency warnings, check the exported PDF. Correct missing artwork or the wrong spine width in Canva."
                },
                {
                    "q": "Does every Canva export need PDF/X-1a conversion?",
                    "a": "Check your printer’s requirements and your report first. Eligible files have a free one-page preview. Conversion cannot recover lost image detail or guarantee acceptance."
                },
                {
                    "q": "Can I check the dimensions without uploading?",
                    "a": "Yes. The browser reads page sizes on your device. A full preflight starts only after you confirm the upload."
                }
            ]
        },
        "canva-to-pdf-x-1a-2001": {
            "slug": "canva-to-pdf-x-1a-2001",
            "title": "Canva PDF Print to PDF/X-1a:2001 | Free Check & Preview",
            "meta_description": "Does your printer require PDF/X-1a? Check a Canva PDF for RGB, fonts and transparency free. Preview one page if eligible. Full conversion is optional.",
            "eyebrow": "CANVA PDF PRINT · FREE CHECK",
            "h1": "Convert Canva PDF Print to PDF/X-1a:2001",
            "lead": "Export PDF Print from Canva. Check the page size on your device, then upload to see which colors, fonts or transparent layers may need conversion.",
            "default_preset": "no_bleed_cmyk",
            "guide_heading": "How to export from Canva for a PDF/X-1a printer",
            "why_rejected": [
                "In Canva, choose Share → Download → PDF Print. Select the pages for this job. Export the cover separately from the interior if the printer needs two files.",
                "Follow the printer’s template for bleed and crop marks. If it asks for bleed without marks, check the final dimensions and all four corners. A CMYK setting alone does not establish PDF/X compliance.",
                "Choose your PDF above and check its size locally. Confirm the upload for a free report. Select the correct print settings and, if available, preview one page. Compare small type, shadows, color and the edges before converting the full file."
            ],
            "faqs": [
                {
                    "q": "Is Canva PDF Print the same as PDF/X-1a?",
                    "a": "PDF Print is an export option. PDF/X-1a also has requirements for color, fonts and transparency. Check the exported file against your printer’s requirements before deciding to convert."
                },
                {
                    "q": "Can I convert a Canva PDF without changing its size?",
                    "a": "For a poster or flyer, choose General print to keep the current page size. For a book, select the full cover or interior and compare the dimensions with your printer’s template before adding bleed."
                },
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
            "title": "Fix IngramSpark’s “PDF Contains ICC Color Profiles” Error",
            "meta_description": "Still seeing an IngramSpark ICC error after exporting in CMYK? Find pages with embedded color profiles and check your PDF for free without Acrobat.",
            "eyebrow": "PDF contains ICC color profiles",
            "h1": "Find ICC profiles in your IngramSpark PDF",
            "lead": "An image can retain its own ICC profile after CMYK export. Check whether you can proceed before converting the cover or interior named in the notice.",
            "check_benefits": [
                "Find pages with ICC or RGB issues",
                "Get a free technical report",
                "Preview a converted page for free if eligible",
            ],
            "default_preset": "ingramspark_cover",
            "guide_heading": "How to fix an IngramSpark ICC warning after CMYK export",
            "why_rejected": [
                "Check the file named in the warning. Open Technical scan and look for ICC or RGB beside a page number. For shared images, also open View technical details and check Obj ICC / RGB.",
                "In the source design, convert the flagged artwork to CMYK for a color cover or grayscale for a black-and-white interior. Export again without embedding individual image profiles.",
                "Check the new PDF and compare dark photos and black text in the preview. IngramSpark warns that a profile can turn solid black type gray. Recheck the complete cover or interior before resubmitting."
            ],
            "faqs": [
                {
                    "q": "What does 1 / 0 under Obj ICC / RGB mean?",
                    "a": "InkCap flagged one ICC-based color space and reported no separate RGB warnings. A CMYK image can carry a profile, so a zero RGB count alone does not rule out an ICC warning."
                },
                {
                    "q": "Can I test one page without uploading my manuscript?",
                    "a": "Yes. Export a non-sensitive page with the same settings you used for the book. Check the sample locally, then confirm to upload just that PDF. The result covers only that file. IngramSpark requires the complete interior for a revision."
                },
                {
                    "q": "Should I remove the PDF/X output intent?",
                    "a": "An output intent describes the intended printing conditions for the document. InkCap checks it separately from profiles attached to images and other objects. Keep the required output intent when preparing PDF/X."
                }
            ]
        },
        "inkcap-vs-adobe-acrobat-preflight": {
            "slug": "inkcap-vs-adobe-acrobat-preflight",
            "title": "InkCap vs Adobe Acrobat Pro Preflight for print PDFs",
            "meta_description": "Compare a free PDF check and optional $9 InkCap fix with Acrobat Pro. See when a free converter is enough and when to edit the source.",
            "eyebrow": "PRINT PDF TOOLS",
            "h1": "InkCap or Acrobat Pro for a one-time PDF fix?",
            "lead": "Start with the free check. If your file already meets your printer’s requirements, there’s nothing to buy.",
            "default_preset": "ingramspark_cover",
            "table_heading": "What you pay for",
            "table_headers": [
                "Option",
                "Cost",
                "When it makes sense"
            ],
            "table_rows": [
                [
                    "Free conversion",
                    "$0",
                    "Try a free tool first. Check ink levels, trim size and whether the text is still selectable."
                ],
                [
                    "InkCap",
                    "Free check and sample page · $9 per file",
                    "Preview a problem page, then pay once for full PDF/X-1a conversion and a check of every page before download."
                ],
                [
                    "Acrobat Pro",
                    "US$19.99/month for individuals in the US, annual plan billed monthly",
                    "Use Preflight if you already subscribe or need to configure your own checks and corrections."
                ]
            ],
            "why_rejected": [
                "If you can still edit the book, fix missing fonts, low-resolution photos and margins in the source file first.",
                "Try the sample fixes to see ink coverage, tagged images and bleed before and after conversion. Check the printer’s proof before approving your book."
            ],
            "faqs": [
                {
                    "q": "Do I need a subscription for one PDF?",
                    "a": "InkCap charges $9 for one full-file fix. The report and a one-page preview on eligible files are free."
                },
                {
                    "q": "Can I use a free converter instead?",
                    "a": "Yes. Recheck the output. Some flattening modes turn text into an image, so try selecting a line of text and inspect small lettering at high zoom."
                }
            ]
        },
        "canva-kdp-alternating-bleed-zero-gutter": {
            "slug": "canva-kdp-alternating-bleed-zero-gutter",
            "title": "KDP Gutter Calculator for Canva | Fix Insufficient Gutter",
            "meta_description": "Find the minimum KDP inside margin by page count. Enter a flagged PDF page to see which side to adjust in Canva and how far to move the text.",
            "eyebrow": "KDP · BOOK INTERIORS",
            "h1": "Fix KDP’s “Insufficient gutter” error in Canva",
            "lead": "Enter your paperback’s total page count and the PDF page KDP flagged. See which edge faces the spine, then measure the gap to the nearest text in Canva.",
            "default_preset": "kdp_color_interior",
            "table_heading": "Example for a left-to-right book with a 6 × 9 in trim",
            "table_headers": [
                "Page",
                "Four-sided bleed",
                "Edge trimmed",
                "With KDP bleed"
            ],
            "table_rows": [
                [
                    "Odd (right page)",
                    "6.25 × 9.25 in",
                    "Left, 0.125 in",
                    "6.125 × 9.25 in"
                ],
                [
                    "Even (left page)",
                    "6.25 × 9.25 in",
                    "Right, 0.125 in",
                    "6.125 × 9.25 in"
                ]
            ],
            "why_rejected": [
                "Check that the PDF has a 6 × 9 in TrimBox. Without a reliable trim boundary, review the preview carefully before adding bleed.",
                "Keep 0.125 in of bleed at the top, bottom and outside. In the sample, zoom in on the right edge of page 2 to see the extra strip removed.",
                "The gutter is the inside margin between text and the binding. Set it in the source according to page count. InkCap adjusts page edges and cannot move text away from the spine."
            ],
            "faqs": [
                {
                    "q": "How do I fix a gutter error on alternating Canva pages?",
                    "a": "For a left-to-right paperback, leave the binding gap on the left of odd PDF pages and the right of even pages. Count blank pages too. Move any text or page numbers that fall inside the gap, then export the interior again."
                },
                {
                    "q": "Should I set the gutter to zero?",
                    "a": "No. Allow an inside margin for binding. Only the extra artwork beyond the trim stops at the inside edge."
                },
                {
                    "q": "Does every KDP book need bleed?",
                    "a": "No. If nothing reaches the edge, a 6 × 9 in interior can stay at its trim size. Select the matching no-bleed setting in KDP."
                }
            ]
        },
        "ingramspark-pdf-rejection-checker": {
            "slug": "ingramspark-pdf-rejection-checker",
            "title": "IngramSpark PDF Rejected? Check the Error for Free | InkCap",
            "meta_description": "Paste an IngramSpark rejection message to find out what to fix in your cover or interior. Check ICC profiles, ink limits and trim errors. No PDF needed to start.",
            "eyebrow": "BOOK COVERS & INTERIORS · NO SIGN-UP",
            "h1": "Why did IngramSpark reject my PDF?",
            "lead": "Paste the notice to separate cover and interior issues. Check which errors block submission before you re-export your book.",
            "default_preset": "ingramspark_cover",
            "guide_heading": "What to fix before resubmitting your book",
            "why_rejected": [
                "Read the file label first. If the notice names the cover and the interior, check each PDF separately. Keep page numbers in the message so you can find the affected pages.",
                "For “PDF contains ICC color profiles”, inspect placed images even if you exported in CMYK. For ink above 240%, check the darkest areas in the PDF preview. A warning may still allow you to order a proof.",
                "For a trim or binding mismatch, compare your title settings with the cover template for the final page count. Fix misplaced text, missing artwork and low-resolution images in the source before exporting again."
            ],
            "faqs": [
                {"q": "Does a title processing error mean I need a PDF conversion?",
                 "a": "The heading alone does not identify the cause. Paste the lines below it, including COVER or INTERIOR. If no issue is recognized, read the unmatched text and ask IngramSpark for the specific file requirement before paying."},
                {"q": "Can I check my rejection without sharing a manuscript?",
                 "a": "Yes. Remove names, email addresses, ISBNs and order numbers before pasting. Choosing or dropping a PDF checks it in your browser. Uploading requires a separate confirmation. You can export one non-sensitive page to check a color issue. A sample cannot verify the whole book or its gutter."},
                {"q": "What does the optional fix cover?",
                 "a": "For eligible PDFs you can preview a converted page before paying. Color conversion and transparency flattening cannot move text, redraw missing bleed or guarantee approval. Review a proof before printing."}
            ]
        },
        "free-ingramspark-pdf-preflight-checker": {
            "slug": "free-ingramspark-pdf-preflight-checker",
            "title": "Free IngramSpark PDF Checker for Covers and Interiors",
            "meta_description": "Check an IngramSpark cover or interior PDF for ink over 240%, unembedded fonts, bleed and low-resolution images. Free preflight report, no sign-up.",
            "eyebrow": "BOOK COVERS AND INTERIORS · NO SIGN-UP",
            "h1": "Free IngramSpark PDF preflight checker",
            "lead": "Check the cover and interior as separate PDFs. Find pages over 240% ink, check font embedding and see which images may print blurry.",
            "default_preset": "ingramspark_cover",
            "guide_heading": "How to check your book PDF before submitting to IngramSpark",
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
                "Check the cover and interior as separate PDFs. To try the tool, export one non-sensitive page with a dark photo and small text using your final print settings.",
                "Open Technical scan to see page numbers and peak ink coverage. For example, 260% is 20 percentage points above IngramSpark’s 240% recommendation. Inspect the darkest areas in the preview.",
                "Embed missing fonts and replace blurry images in the source. Export again, check the complete PDF and compare its dimensions with your printer’s template."
            ],
            "faqs": [
                {
                    "q": "Can I check my IngramSpark cover PDF for free?",
                    "a": "Yes. Select your exported cover PDF for a free report without an account. You can preview one converted page for free. An optional PDF/X-1a conversion costs $9 per file.",
                },
                {
                    "q": "Will one sample page tell me if the whole book will pass?",
                    "a": "No. A sample can reveal problems with your export settings. Other pages may use different fonts, images or colors. Check the complete PDF before submission.",
                },
                {
                    "q": "How many pages does the free TAC % check inspect?",
                    "a": "InkCap measures CMYK ink coverage on every page at 100 DPI. This checks the rendered pixels at that resolution and does not certify printer acceptance.",
                },
                {
                    "q": "Will my PDF stay private during the free check?",
                    "a": "Yes. Page count and size are checked in your browser before you decide whether to upload. Uploaded PDFs are isolated under a random private token, never shared or used for AI training, and automatically deleted from server disk within 24 hours.",
                },
            ],
        },
    },
    "zh": {
        "ingramspark-black-text-checker": {
            "slug": "ingramspark-black-text-checker",
            "tool": "ink-detail",
            "title": "IngramSpark 纯黑文字与极细线条检测 | InkCap",
            "meta_description": "在浏览器本地检查 PDF 中 24 pt 及以下的四色黑、RGB 黑和灰色文字，定位小于 0.125 pt 的矢量描边，逐页核对印刷风险。",
            "eyebrow": "IngramSpark · PDF 印前检查",
            "h1": "黑色文字只用了黑墨吗？",
            "lead": "找出多色叠印的黑字和可能印不清的细线。勾选可修复的文字，在本机免费预览纯 K 效果。",
            "steps": "如何复核和修改",
            "why_rejected": [
                "选择 PDF，点击结果核对原页位置。勾选需要改成纯黑的文字，免费预览本页修复。"
                "在源文件中把需要纯黑的正文设置为 C0 M0 Y0 K100，保留有意使用的彩色设计。",
                "按最终印刷尺寸核对线宽，在源文件中加粗过细的描边后重新导出。"
            ],
            "faqs": [
                {
                    "q": "IngramSpark 要求正文至少 24 pt 吗？",
                    "a": "没有这个最低字号要求。IngramSpark 建议 24 pt 及以下的正文使用 100% 黑。彩色设计和反白文字请结合画面单独判断。"
                },
                {
                    "q": "为什么 RGB 黑在屏幕上看起来没有问题？",
                    "a": "RGB 0/0/0 在印刷转换时可能分成多种油墨。CMYK 中只有 C0 M0 Y0 K100 是纯 K 黑。工具会单独说明是否检测到灰度空间的实黑。"
                },
                {
                    "q": "什么样的线会被标记？",
                    "a": "IngramSpark 建议使用至少 0.125 pt 的实黑线。本工具标记小于该宽度的矢量描边及零宽度的设备发丝线。浅色线和填充形状仍需目视复核。"
                },
                {
                    "q": "没有标记就能保证通过印刷审核吗？",
                    "a": "不能。本工具读取绘制指令，无法判断文字用途，也无法替代分色打样。转曲文字、扫描图、裁剪遮挡、叠印及透明度拼合后的外观仍要人工检查。"
                }
            ],
            "default_preset": "ingramspark_cover"
        },
        "kdp-to-ingramspark-pdf-checker": {
            "slug": "kdp-to-ingramspark-pdf-checker",
            "tool": "transfer",
            "title": "KDP 转 IngramSpark PDF 检查 | 封面与内页复用",
            "meta_description": "将 KDP 书稿与 IngramSpark 目标尺寸对比，查看每页宽高差、字体和 ICC 线索，区分源文件修改与技术预检。无需上传。",
            "eyebrow": "平装书 · 跨平台出版",
            "h1": "KDP 的 PDF 能直接用于 IngramSpark 吗？",
            "lead": "先选封面或内页，核对新项目的尺寸。再看哪些页面需要回到源文件修改，哪些需要进一步检查。",
            "default_preset": "no_bleed_cmyk",
            "steps": "转投前再确认三件事",
            "why_rejected": [
                "在 IngramSpark 确认装订、纸张、开本、最终页数和出血设置。使用该项目最新模板的完整文档尺寸。",
                "即使封面宽高相符，也要套用新模板查看书脊、条码及安全区。内页按单页导出，逐页查看靠近装订侧的文字和到边插图。",
                "收到通知时先看是否阻止提交。色彩转换前后核对样张，字体或排版问题优先在源文件修正。"
            ],
            "faqs": [
                {
                    "q": "能根据 KDP 的尺寸自动算出新书脊吗？",
                    "a": "纸张、装订和页数都会影响书脊。请用新项目的官方模板核对。PDF 外框无法确定书脊位置。"
                },
                {
                    "q": "KDP 能用，为什么还会提示 ICC？",
                    "a": "图片或其他对象可能带有独立色彩配置。请读取通知全文，确认涉及哪个文件，以及平台是否允许继续。"
                },
                {
                    "q": "检查会自动修改或上传文件吗？",
                    "a": "本页只在浏览器读取 PDF。更详细的预检需另行选择文件并确认上传。尺寸相符不保证出版平台接受。"
                }
            ]
        },
            "bookvault-pdf-size-checker": {
                "slug": "bookvault-pdf-size-checker",
                "tool": "bookvault",
                "title": "Bookvault PDF 尺寸检测 | 平装内页与整封模板对照",
                "meta_description": "在浏览器中对照 Bookvault 模板，逐页核对 PDF 宽高差，定位跨页、混合尺寸、旋转和裁切。",
                "eyebrow": "Bookvault · 平装书",
                "h1": "核对 Bookvault 内页与封面尺寸",
                "lead": "输入模板标注的完整宽高，找出尺寸不符的页面，查看每页相差多少。",
                "default_preset": "no_bleed_cmyk",
                "steps": "Bookvault 尺寸验证失败怎么办？",
                "why_rejected": [
                    "确认开本、纸张、装订和最终页数。规格变化时重新下载模板。",
                    "内页按单页导出。整封需将封底、书脊和封面排在同一张上。检查导出时是否额外加了标记或缩放。",
                    "修改源文件后按实际尺寸重新导出。对照模板核对出血、书脊位置和安全区。"
                ],
                "faqs": [
                    {
                        "q": "可以填写成品开本吗？",
                        "a": "请用模板标注的完整 PDF 尺寸。成品尺寸可能没有包含出血。注意分清宽度和高度。"
                    },
                    {
                        "q": "尺寸吻合就能通过验证吗？",
                        "a": "这里只比较页面外框，无法确认图稿、书脊、出血和字体是否合规。最终以平台验证为准。"
                    }
                ]
            },
        "ingramspark-cover-size-checker": {
            "slug": "ingramspark-cover-size-checker",
            "tool": "ingram-cover",
            "title": "IngramSpark 封面尺寸检测器 | PDF 与官方模板对照",
            "meta_description": "在浏览器内核对 IngramSpark 封面 PDF 与官方模板的整页尺寸，查看宽高差、旋转、裁切及出血框，支持毫米和英寸，无需上传。",
            "eyebrow": "IngramSpark · 封面尺寸检测",
            "h1": "封面 PDF 与模板尺寸一致吗？",
            "lead": "按 IngramSpark 模板标注的整张文档宽高核对，计入画面周围的标记与留白。",
            "default_preset": "ingramspark_cover",
            "steps": "如何排查 PDF Document Size is Incorrect 报错",
            "why_rejected": [
                "页数、装订、纸张或开本有变动时，请重新获取模板。查看模板左下角的整张文档尺寸，计入标记与留白。",
                "选择导出的单页整封 PDF。偏小时检查是否自动裁切，偏大时检查是否额外添加了打印标记或出血。",
                "在设计软件中修正画布，按原尺寸导出后再检查一次。提交前请对照官方模板检查画面与参考线。"
            ],
            "faqs": [
                {"q": "可以填书本的成品尺寸吗？", "a": "不可以。成品尺寸只描述裁切后的一页。请使用 IngramSpark 封面模板标注的整张文档宽高。"},
                {"q": "能从 PDF 中自动量出书脊吗？", "a": "页面边界不能确定书脊位置。请用模板标注的书脊宽度，与源稿中两条书脊参考线之间的距离比较。"},
                {"q": "尺寸匹配代表出血正确、一定能通过审核吗？", "a": "不能。PDF 页面框仅描述几何范围，仍需人工核对画面是否延伸至出血线、文字和条码是否位于安全区。"}
            ],
        },
        "make-pdf-pages-same-size": {
            "slug": "make-pdf-pages-same-size",
            "tool": "resize",
            "editor": True,
            "title": "免费统一 PDF 页面尺寸｜A4、Letter 和书籍开本",
            "meta_description": "找出尺寸不同的页面，按最常见尺寸或指定尺寸等比缩放。预览每页的留白与缩放比例，免费下载新 PDF。",
            "eyebrow": "尺寸与缩放",
            "h1": "统一 PDF 页面尺寸",
            "lead": "找出尺寸不一致的页面，统一为 A4、Letter 或书籍开本。等比缩放，下载前逐页看留白。",
            "default_preset": "no_bleed_cmyk",
            "steps": "缩放对印刷清晰度有什么影响？",
            "why_rejected": [
                "先比较各页的可见尺寸。出现次数相同时，默认选文档里最先出现的尺寸。",
                "内容等比居中，长宽比不同会留白。需要出血时，目标尺寸应包含出血。",
                "页面放大到 125% 后，原本 300 ppi 的图会降至 240 ppi。印刷前还需核对原图清晰度。"
            ],
            "faqs": [
                {
                    "q": "图案会变形吗？",
                    "a": "宽高按相同比例调整。输出页面框统一为目标纸张大小，请重新检查页边距和出血。"
                },
                {
                    "q": "可以调整成 6 × 9 英寸的书吗？",
                    "a": "无出血时可直接选 6 × 9。满版内页请按印厂要求填写含出血的 PDF 尺寸。"
                }
            ]
        },
        "remove-crop-marks-from-pdf": {
            "slug": "remove-crop-marks-from-pdf",
            "tool": "crop",
            "editor": True,
            "title": "免费去除 PDF 裁切标记｜保留出血或裁到成品尺寸",
            "meta_description": "对比成品框和出血框，裁掉画面外的印刷标记。Canva 文件也可手动调整四边，逐页预览后免费下载。",
            "eyebrow": "裁切标记与出血",
            "h1": "去掉 PDF 裁切标记",
            "lead": "按成品尺寸裁切，或保留出血。Canva 稿件没有可用的页面框时，可手动调整四边并放大核对四角。",
            "default_preset": "no_bleed_cmyk",
            "steps": "应该保留哪条边界？",
            "why_rejected": [
                "TrimBox 表示成品边界，BleedBox 可保留成品外的图案。选定前请检查四角的裁切线。",
                "如果 Canva 导出的 PDF 没有可用的页面框，请测量并填写四边要去掉的宽度。整份文件统一应用。",
                "下载后放大核对尺寸和四角。保留区内的标记仍会显示。如果标记压在图案上，请回到原设计重新导出。"
            ],
            "faqs": [
                {
                    "q": "保留出血还能去掉裁切线吗？",
                    "a": "如果标记完全位于出血框外，可以选保留出血。标记紧贴成品边时请和印厂核对源稿。"
                },
                {
                    "q": "能用它永久删除敏感内容吗？",
                    "a": "不能。裁切改变可见和可打印区域，框外内容可能仍在文件中。"
                }
            ]
        },
        "split-pdf-spreads": {
            "slug": "split-pdf-spreads",
            "tool": "split",
            "editor": True,
            "title": "PDF 跨页拆成单页｜A3 拆 A4、作品集和漫画",
            "meta_description": "将横向 A3 拆成两张 A4，或拆分 InDesign 作品集跨页。本机预览页序，保留单页封面并导出。",
            "eyebrow": "书籍、杂志与漫画",
            "h1": "将 PDF 跨页拆为单页",
            "lead": "将一张横向 A3 拆为两张 A4。预览作品集阅读顺序，保留单页封面和封底。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何检查拆页结果？",
            "why_rejected": [
                "独立封面和封底可以保留。遇到竖向双页稿，请取消保留竖版页的选项。",
                "核对中缝和阅读顺序。不加重叠时，每半页的宽度恰好是原可见宽度的一半。",
                "中缝重叠会借用对页的画面，外侧不会自动补出血。请按印厂模板核对成品和出血尺寸。"
            ],
            "faqs": [
                {
                    "q": "怎样把一页 A3 拆成两页 A4？",
                    "a": "使用 420 × 297 毫米的横向页面，重叠设为零。两半各为 210 × 297 毫米。先检查是否带有裁切标记或额外出血。"
                },
                {
                    "q": "已拼版的小册子和 InDesign 作品集都能拆吗？",
                    "a": "有 InDesign 源文件时优先按单页导出。本工具适用于连续阅读的对页。第 8 页与 1 页、第 2 页与 7 页拼在一起的印刷拼版需要重新排序，请索取原始单页。"
                },
                {
                    "q": "支持从右往左读的漫画吗？",
                    "a": "支持。选择从右到左后，每组先输出右半页，保留的单页仍在原位置。"
                },
                {
                    "q": "对页内容会彻底删除吗？",
                    "a": "对页在显示与打印时被裁掉，提取文字时可能仍会读到。请勿用于敏感信息遮盖。"
                }
            ]
        },
        "pdf-to-pdf-x-1a-converter": {
            "slug": "pdf-to-pdf-x-1a-converter",
            "tool": "pdfx",
            "title": "PDF/X-1a:2001 转换器｜免费检查与单页对比",
            "meta_description": "先免费检查原稿。符合条件时，可对比一页转换前后的效果，需要整份转换时再付费。",
            "eyebrow": "PDF/X-1a 转换器",
            "h1": "将 PDF 转为 PDF/X-1a:2001",
            "lead": "先查看原稿问题。符合转换条件时，可免费对比一页的颜色、透明效果和尺寸，再决定是否转换整份文件。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何生成印刷用 PDF/X-1a 文件",
            "why_rejected": [
                "先向印厂确认需要 PDF/X-1a:2001。如要求 PDF/X-4 或指定印刷配置，请先核对输出标准。",
                "确认上传后查看原稿报告，检查字体、低清图片、透明效果和颜色问题。",
                "选择文件类型、颜色和出血设置，对照样张检查偏色与边缘变化，再决定是否转换整份文件。"
            ],
            "faqs": [
                {
                    "q": "没有 Acrobat 也能转换吗？",
                    "a": "可以。从设计软件导出 PDF，先在这里预检。符合条件时可免费预览一页，整份转换另行收费。"
                },
                {
                    "q": "转换能解决所有印刷问题吗？",
                    "a": "缺字、图片模糊和排版错误可能需要回到源文件处理。请与印厂核对最终样张。"
                }
            ]
        },
        "canva-pdf-to-cmyk": {
            "slug": "canva-pdf-to-cmyk",
            "tool": "cmyk",
            "title": "Canva PDF 还有 RGB？免费查颜色，按印厂要求转 CMYK",
            "meta_description": "逐页检查 Canva 印刷版 PDF 中的 RGB、CMYK、混色和 ICC 配置。判断能否直接重导，符合条件时免费预览一页转换效果。",
            "eyebrow": "Canva 印刷版 PDF · 颜色检测",
            "h1": "Canva 导出的 PDF 需要转 CMYK 吗？",
            "lead": "逐页找出 RGB 和混色内容。如果印厂接受 RGB，或你能从 Canva 重新导出符合要求的 CMYK 文件，就可以省下转换费。",
            "default_preset": "no_bleed_cmyk",
            "steps": "交印前如何检查 Canva 导出的 PDF？",
            "why_rejected": [
                "在 Canva 选择 PDF 印刷版。印厂要求 CMYK 且导出时有该选项，就选 CMYK。仅凭屏幕颜色无法判断文件用了哪些色彩空间，请检查导出的 PDF。",
                "选文件后先在本机核对尺寸，确认上传再查看颜色报告。以上方样稿为例，第 1 页同时使用 RGB 和 CMYK，第 2 页含有 RGB 和 ICC 配置。",
                "对照印厂要求查看标记页。如果需要 PDF/X-1a，符合条件时可免费预览一页。先对比鲜艳色块、暗部和小字，再决定是否购买整份转换。"
            ],
            "faqs": [
                {
                    "q": "Canva 只有 RGB 选项，还能印刷吗？",
                    "a": "先问印厂能否按印刷机要求代转 RGB。如果可以，提交 PDF 印刷版并索取样张。如果必须交 CMYK，先确认输出配置和 PDF 标准。"
                },
                {
                    "q": "为什么从 Canva 导出 CMYK 后仍显示 ICC？",
                    "a": "CMYK 图片也能携带 ICC 配置。请单独查看报告中的 RGB 项。若只有 ICC 警告，先确认印厂是否允许嵌入配置。"
                },
                {
                    "q": "能用印厂指定的 ICC 文件或保证品牌色准确吗？",
                    "a": "InkCap 使用预设配置，无法导入自定义 ICC 文件。对颜色要求严格时，请让印厂用最终纸张打样。"
                }
            ]
        },
        "pdf-cmyk-checker": {
            "slug": "pdf-cmyk-checker",
            "tool": "cmyk",
            "title": "免费 PDF CMYK 检测｜定位 RGB 和混色页面",
            "meta_description": "确认上传后，逐页查看 RGB、CMYK 和灰度线索，定位混色页面，核对嵌入的 ICC 配置。",
            "eyebrow": "PDF 颜色检测",
            "h1": "PDF 是 CMYK 还是 RGB？",
            "lead": "找出使用 RGB、CMYK 或两者混用的页面，查看 ICC 配置所在页，印刷前有针对性地核对颜色。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何看懂颜色报告",
            "why_rejected": [
                "黑色文字旁边的照片或插图仍可能使用 RGB。同一页可以同时包含多种色彩空间。",
                "向印厂确认接受的颜色模式。ICC 配置可描述 RGB、CMYK 或灰度，检出配置本身不代表出错。",
                "如果印厂要求 CMYK，请用样张对照转换前后的鲜艳颜色，并向印厂核对专色处理方式。"
            ],
            "faqs": [
                {
                    "q": "没检出 RGB 就说明是 CMYK 吗？",
                    "a": "不能。还可能存在灰度、专色和未识别的对象。检查依据是颜色指令与图像定义，实际印刷效果请以打样为准。"
                },
                {
                    "q": "需要上传文件吗？",
                    "a": "尺寸在本机核对。确认上传后才会逐页检查颜色并生成免费预检报告。"
                }
            ]
        },
        "research-poster-size-checker": {
            "slug": "research-poster-size-checker",
            "tool": "poster",
            "title": "学术海报尺寸检测｜免费核对 PDF 尺寸与打印比例",
            "meta_description": "本地查看学术海报 PDF，将尺寸与会议或打印订单对照，预览缩放、留白、纸卷宽度和估算分辨率。",
            "eyebrow": "学术海报尺寸检测",
            "h1": "你的海报符合打印尺寸吗？",
            "lead": "把导出的 PDF 与订单尺寸对照，交印前先看打印比例、留白和纸卷能否容纳。",
            "default_preset": "no_bleed_cmyk",
            "steps": "学术会议海报如何核对尺寸",
            "why_rejected": [
                "选择 PowerPoint、Canva 或 InDesign 导出的最终 PDF。预览按旋转后的可见页面计算。",
                "先填打印宽度，再填高度。等比适配会保留整张海报，会议的展板上限还需另外核对。",
                "尺寸不一致时，请与印刷中心确认缩放要求，或按目标尺寸重新导出。本工具不会改动文件。"
            ],
            "faqs": [
                {
                    "q": "36 英寸纸卷能印 36 × 48 英寸的海报吗？",
                    "a": "允许旋转排纸时短边刚好可放下。请另行确认设备不可印区域及出血要求。"
                },
                {
                    "q": "海报尺寸放大一倍会发生什么？",
                    "a": "18 × 24 英寸放大到 36 × 48 英寸，位图有效分辨率减半，300 PPI 变为 150 PPI。文字和矢量图形不适用此估算。"
                }
            ]
        },
        "pdf-page-size-checker": {
            "slug": "pdf-page-size-checker",
            "tool": "size",
            "title": "PDF 页面尺寸检测｜检查 A4、Letter 和混合尺寸",
            "meta_description": "无需上传，检查 PDF 每页是否符合 A4 或 Letter，支持方向与毫米误差设置，找出论文及附录中的异常页码。",
            "eyebrow": "PDF 页面尺寸检测",
            "h1": "找出 PDF 里尺寸不同的页面",
            "lead": "按 A4 或美式 Letter 逐页核对，定位论文和附录中不符合要求的页码，查看毫米、英寸和点数。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何核对印刷尺寸",
            "why_rejected": [
                "先看纸张尺寸（MediaBox）。裁切后的 PDF 在阅读器里显示的区域可能更小。",
                "逐组与印厂要求比对。页面设置了旋转时，需要另外核对方向。",
                "若只有某一页尺寸不同，先检查该页导出设置。图案延伸到纸边时，应在调整尺寸前确认出血。"
            ],
            "faqs": [
                {
                    "q": "如何确认论文每一页都是 A4？",
                    "a": "选择 A4 并设定误差。A4 为 210 × 297 毫米。合并的附录若混有 Letter，结果会列出异常页码。装订边距需另外检查。"
                },
                {
                    "q": "能找出单独一页的尺寸问题吗？",
                    "a": "可以。按旋转前的原始纸张尺寸分组，每组列出对应页码。"
                },
                {
                    "q": "纸张尺寸就是书籍成品尺寸吗？",
                    "a": "纸张尺寸可能包含出血和印刷标记。成品尺寸请按印厂的裁切规格核对。"
                }
            ]
        },
        "kdp-bleed-calculator": {
            "slug": "kdp-bleed-calculator",
            "tool": "bleed",
            "title": "KDP 内页出血计算器与 16 种平装开本尺寸表 | InkCap",
            "meta_description": "查阅 6 × 9、8.5 × 11 等 16 种 KDP 平装书开本，计算有无出血的 PDF 页面宽高，支持英寸、毫米换算和本机核对。",
            "eyebrow": "KDP · 平装书内页",
            "h1": "KDP 内页出血计算器",
            "lead": "选择单页裁切后的成品尺寸，查看在 Canva 或排版软件中应填写的页面宽高。导出后可在本机核对 PDF。",
            "default_preset": "no_bleed_cmyk",
            "steps": "怎样设置内页出血",
            "why_rejected": [
                "选择与 KDP 一致的成品开本。只要有一页图案延伸到纸边，就为整本内页选择出血。",
                "出血模式下，上、下、外侧各加 0.125 英寸，靠书脊一侧不加出血。正文仍要留出装订边距。",
                "按阅读顺序逐页导出，不要导出跨页。核对 PDF 尺寸，再到 KDP 印刷预览器检查图案与文字边距。"
            ],
            "faqs": [
                {
                    "q": "6 × 9 英寸的内页加出血后多大？",
                    "a": "每页设置为 6.125 × 9.25 英寸。无出血时仍为 6 × 9 英寸。"
                },
                {
                    "q": "封面也能套用这个尺寸吗？",
                    "a": "封面需要计算整封，书脊宽度还取决于页数和纸张。请使用封面尺寸检查工具。"
                },
                {
                    "q": "页面尺寸正确就代表出血合格吗？",
                    "a": "不能据此判断。仍要确认图案延伸到纸边，文字处于安全边距内。"
                }
            ]
        },
        "pdf-font-embedding-checker": {
            "slug": "pdf-font-embedding-checker",
            "tool": "fonts",
            "title": "PDF 字体嵌入检查｜免费找出未嵌入字体 | InkCap",
            "meta_description": "检查 PDF 是否嵌入字体，列出未嵌入字体名称和需要从源文件重新导出的字体，适合 KDP 和 IngramSpark 印前检查。",
            "eyebrow": "PDF · 字体嵌入",
            "h1": "哪些字体没有嵌入 PDF？",
            "lead": "先在本机核对尺寸，确认上传后免费查看未嵌入的字体名称，以及需要回到源稿处理的字体。",
            "default_preset": "no_bleed_cmyk",
            "steps": "怎样处理未嵌入字体",
            "why_rejected": [
                "按报告中的名称在原稿里查找字体。缺少字形可能导致换行变化或字符被替换。",
                "使用已安装且许可嵌入 PDF 的字体。遇到嵌入限制时，更换字体或请设计师重新导出。",
                "导出印刷 PDF 时启用字体嵌入。复查新文件，核对标题、特殊符号和分页。"
            ],
            "faqs": [
                {
                    "q": "已嵌入子集是否等于缺字体？",
                    "a": "不等于。子集可只包含文件实际用到的字形，与完全没有嵌入字形数据不同。"
                },
                {
                    "q": "能恢复缺失的自定义字体吗？",
                    "a": "不能。请在安装了原字体且有嵌入授权的环境重新导出。"
                },
                {
                    "q": "扫描件或转曲文字怎么办？",
                    "a": "图片和路径可能不引用任何字体。未发现缺失字体不能证明文字可搜索或足够清晰。"
                }
            ]
        },
        "canva-300-dpi-checker": {
            "slug": "canva-300-dpi-checker",
            "tool": "dpi",
            "title": "Canva 300 DPI 检查器与印刷尺寸计算器",
            "meta_description": "按图片实际印刷尺寸核算有效 DPI，反推达到 300 DPI 所需的像素，并在 Canva 导出的 PDF 中定位低清图片。",
            "eyebrow": "Canva · 印刷尺寸计算",
            "h1": "Canva 图片印出来能达到 300 DPI 吗？",
            "lead": "输入裁剪后保留的像素和图片在纸上的实际尺寸。计算在本机完成。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何从 Canva 导出更清晰的图片",
            "why_rejected": [
                "核对原图，换用像素更高的版本，或在设计中缩小图片。满版图片要把裁切线外的出血算入尺寸。",
                "下载时选择 PDF 印刷版，按印厂要求设置出血和裁切标记。缩放或压缩后重新检查。",
                "批量排查时，在下方选择 PDF 并确认上传，免费报告将列出问题图片所在页。"
            ],
            "faqs": [
                {
                    "q": "为什么选了 PDF 印刷版仍然模糊？",
                    "a": "1200 像素宽的照片印 4 英寸宽时为 300 DPI，印 6 英寸宽时只有 200 DPI。调整导出选项无法补回原图细节。"
                },
                {
                    "q": "还没选好图片，怎样反推需要多少像素？",
                    "a": "只填印刷宽高，清空两个像素框即可。若需要裁剪，请为原图多留一些像素。"
                },
                {
                    "q": "报告会列出所有不足 300 DPI 的图片吗？",
                    "a": "报告标记低于 285 DPI 的位图，跳过任一边短于 0.25 英寸的图片。285 至不足 300 DPI 的图片需另行核对。文字和矢量路径没有固定像素分辨率。"
                }
            ]
        },
        "ingramspark-low-resolution-images": {
            "slug": "ingramspark-low-resolution-images",
            "tool": "dpi",
            "title": "IngramSpark 图片分辨率过低报错排查 | 定位问题页",
            "meta_description": "在本机解读 IngramSpark 英文报错，上传封面或内页 PDF 后查看低清图片位置并估算所需替换像素。",
            "eyebrow": "IngramSpark · 文件警告",
            "h1": "IngramSpark 提示图片分辨率过低？",
            "lead": "粘贴英文通知，在本机识别问题。要查找具体页码，请选择通知所指的 PDF，再确认免费上传。",
            "default_preset": "no_bleed_cmyk",
            "steps": "应该换掉哪些图片？",
            "why_rejected": [
                "封面按实际印刷尺寸至少准备 300 PPI，核对封底、书脊、封面及出血区域的整幅背景图。",
                "内页按图片在页面上占用的尺寸核算。低于 72 PPI 有被拒风险。能否继续提交应以平台通知为准。",
                "根据页码和目标像素替换原图或缩小版面中的图片，重新导出、复检，并核对实物打样。"
            ],
            "faqs": [
                {
                    "q": "为什么报告里没有通知提到的页面？",
                    "a": "InkCap 标记低于 285 DPI 的图片，跳过任一边小于 0.25 英寸的图片。报告列表可能截短，请同时核对平台原文。"
                },
                {
                    "q": "文字也要达到 300 PPI 吗？",
                    "a": "像素计算适用于位图。可编辑文字和矢量图形可缩放。已转为图片的小字和线稿需重点核对打样。"
                },
                {
                    "q": "转换能同时修复低清和 ICC 吗？",
                    "a": "PDF/X 转换可能解决颜色配置问题。低清图片需要更换原图。修改后的 PDF 可以免费复检。"
                }
            ]
        },
        "pdf-dpi-checker": {
            "slug": "pdf-dpi-checker",
            "tool": "dpi",
            "title": "免费 PDF 图片 DPI 检测｜最多 500 页 | InkCap",
            "meta_description": "免费检测最多 500 页 PDF，列出低于 285 DPI 的图片、页码和达到 300 DPI 所需像素，支持下载完整 CSV 清单。",
            "eyebrow": "PDF · 图片清晰度",
            "h1": "找出 PDF 中的低清图片",
            "lead": "一次检查最多 500 页，定位有效分辨率低于 285 DPI 的图片，并查看达到 300 DPI 所需的像素尺寸。",
            "default_preset": "no_bleed_cmyk",
            "steps": "怎样处理低清图片",
            "why_rejected": [
                "按报告定位页码和图片放置尺寸。同一张图在页面上放得越大，有效 DPI 越低。",
                "将印刷宽高的英寸数分别乘以 300。例如 4 × 6 英寸的照片要达到 300 DPI，至少需要 1200 × 1800 像素。",
                "更换高分辨率原图，或缩小印刷尺寸。导出时避免过度降采样，再检查新文件。"
            ],
            "faqs": [
                {
                    "q": "为什么标为 300 DPI 的图片仍会报警？",
                    "a": "900 像素宽的图片放到 6 英寸宽时，实际只有 150 DPI。只修改分辨率标记不会增加细节。"
                },
                {
                    "q": "没有报警就都达到 300 DPI 了吗？",
                    "a": "不能这样判断。检测针对低于 285 DPI 的位图，会跳过宽或高不足 0.25 英寸的图片。285 到不足 300 DPI 的图片仍需单独复核。"
                },
                {
                    "q": "转换 PDF 能让模糊的图片变清晰吗？",
                    "a": "不能。请更换原图或缩小放置尺寸。矢量路径和原生文字不属于位图。"
                }
            ]
        },
        "kdp-cover-size-checker": {
            "slug": "kdp-cover-size-checker",
            "title": "KDP 封面尺寸检查｜解析尺寸不符报错，计算书脊宽度",
            "meta_description": "粘贴 KDP 封面尺寸英文报错，核对目标和提交文件的宽高差值，排查出血与书脊问题。也可在本机检查 PDF 尺寸，免费计算平装书脊宽度。",
            "eyebrow": "KDP · 纸质书封面",
            "h1": "排查 KDP 封面尺寸不符",
            "lead": "粘贴 KDP 英文报错，查看封面宽高要调整多少。也可以计算书脊宽度，或在本机核对 PDF 尺寸。",
            "default_preset": "no_bleed_cmyk",
            "steps": "怎样处理 KDP 封面尺寸不符",
            "why_rejected": [
                "按最终内页总页数计算，包括空白页。开本、油墨和纸张须与 KDP 项目一致。已有 KDP 提示的目标尺寸时，请优先使用该尺寸。",
                "封底、书脊、封面应导出为一页。平装整封宽度为两倍成品宽度加书脊宽度，再加 0.25 英寸。高度为成品高度加 0.25 英寸。",
                "在源文件中调整画布，背景延伸至出血边缘，移除模板辅助线及裁切标记。重新导出后请在 KDP 印刷预览器中核对。"
            ],
            "faqs": [
                {"q": "KDP 提示目标尺寸与上传的封面不符，应该改哪里？",
                 "a": "例如 KDP 要求 12.75 × 9.25 英寸，提交文件为 12.50 × 9.00 英寸，宽高各少 0.25 英寸。平装书先核对整封外围四边是否各留了 0.125 英寸出血。若只有宽度不符，先核对内页数和纸张类型，再调整画布。"},
                {"q": "6 × 9 英寸、200 页的平装书，整封多大？",
                 "a": "黑白白纸的书脊宽度为 0.4504 英寸，整封为 12.7004 × 9.25 英寸。改用米色纸后，整封为 12.75 × 9.25 英寸。"},
                {"q": "怎样检查精装书或自定义开本？",
                 "a": "选择按 KDP 尺寸核对，填写官方计算器或报错中整封的英寸宽高。精装需要单独考虑包边和铰链，请使用对应模板。"},
                {"q": "尺寸一致就能解决封面处理失败吗？",
                 "a": "尺寸一致只说明纸张宽高匹配。请另行检查方向、模板图层、条形码、书脊文字和出血。技术转换无法替你调整排版或保证通过审核。"}
            ]
        },
        "inkcap-vs-printpdfx": {
            "slug": "inkcap-vs-printpdfx",
            "study": "comparison",
            "title": "InkCap 与 PrintPDFX 实测对比｜文字保留、墨量与文件大小",
            "meta_description": "同一批 7 份 PDF、18 页文件转成 PDF/X-1a，逐份核对 InkCap 与 PrintPDFX 的文字保留、240% 总墨量和文件大小。",
            "eyebrow": "PDF/X-1a 实测对比 · 7 份文件 · 18 页",
            "h1": "印刷 PDF 用 InkCap 还是 PrintPDFX？",
            "lead": "两款工具的成品峰值墨量均未超过 240%。PrintPDFX 的文件更小，InkCap 在含透明效果的样稿中保留了更多可选文字。",
            "default_preset": "no_bleed_cmyk",
            "steps": "怎样选择适合这本书的转换工具？",
            "why_rejected": [
                "纯文字内页可以先试 PrintPDFX。本次两款工具都保留了全部 590 个词。免费工具的成品约 34 KB，InkCap 的成品约 2.60 MB。",
                "有阴影、半透明图形或多层插画时，在转换后的每个相关页面搜索一句原文，并核对小字与页面尺寸。",
                "成品已满足印刷要求时无需付费。仍有问题时，可在这里免费检查 PDF，先预览一页再决定。"
            ],
            "faqs": [
                {
                    "q": "PrintPDFX 可以免费使用吗？",
                    "a": "可以。本次使用其免费浏览器转换功能。InkCap 免费检查，符合条件的文件可预览一页，整份修复每份 $9。"
                },
                {
                    "q": "PrintPDFX 把文字删掉了吗？",
                    "a": "拼合后的页面仍可看到字形，但测试工具无法再将它们作为文字提取。两份不含透明效果的稿件中，两款工具都匹配了原稿的全部词。"
                },
                {
                    "q": "复检通过能保证印刷平台接收吗？",
                    "a": "不能。结果仅代表这 7 份文件的软件检查。批准印刷前请在平台校样中检查页序、边距、颜色和可读性。"
                }
            ]
        },
        "flatten-pdf-transparency-keep-text": {
            "slug": "flatten-pdf-transparency-keep-text",
            "study": "layers",
            "title": "PDF 拼合透明图层后如何保留可选文字｜InkCap",
            "meta_description": "下载两页 PDF 原稿及 PDF/X-1a 转换稿，检查同一行文字在半透明色块上方和下方时，能否继续选中和搜索。",
            "eyebrow": "印前指南 · Canva 与 PDF/X-1a",
            "h1": "拼合 PDF 透明图层时，怎样保留可选文字？",
            "lead": "半透明色块盖住文字时，拼合可能把两者合成一张图片。如果希望文字按纯色印刷，请先在设计稿中把文字移到效果层上方。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何核对 Canva 导出的文件",
            "why_rejected": [
                "版式允许时，将正文单独放在插画上方，把半透明色块移到文字下方，再重新导出印刷 PDF。",
                "打开导出的 PDF，搜索一小段文字。原稿中已经无法选中的文字，请回到设计文件修改。转换无法还原已成为图片的文字。",
                "转换后再次搜索同一句话，放大核对细笔画、小字与色块位置，再用印刷平台预览检查裁切和边距。"
            ],
            "faqs": [
                {
                    "q": "为什么字还看得见，却选不中？",
                    "a": "图片也能显示清楚的字形，但 PDF 阅读器需要文字对象才能搜索或选中它们。带水印的图片预览无法验证这一点，请下载上面的 PDF 试选。"
                },
                {
                    "q": "所有文字都能保留为矢量吗？",
                    "a": "不能。InkCap 可保留未被遮挡的不透明文字。被色块或其他图形覆盖的文字可能需要与背景一起拼合，才能保持原有画面。"
                },
                {
                    "q": "检查前要先拼合整份 PDF 吗？",
                    "a": "请保留一份文字可编辑的版本。印刷方要求拼合图层时，先比较原稿与转换稿，再决定提交哪一份。"
                }
            ]
        },
        "mixam-ink-coverage-checker": {
            "slug": "mixam-ink-coverage-checker",
            "title": "Mixam 印刷过暗？免费 CMYK 总墨量计算与 PDF 逐页检测",
            "meta_description": "无需上传即可计算 CMYK 总墨量，也可上传 PDF 查找超过 250% 的页面。了解 Mixam 深色配色建议与打样注意事项。",
            "eyebrow": "MIXAM · 印刷打样",
            "h1": "Mixam 印出来会太暗吗？",
            "lead": "先算一处深色的墨量，或直接查 PDF。Mixam 建议最深色的总墨量在 150% 至 250% 之间。纸张和色彩配置也会影响印刷效果。",
            "default_preset": "no_bleed_cmyk",
            "steps": "印刷过暗，重印前如何排查？",
            "why_rejected": [
                "在源文件中找到暗部细节消失的位置，输入该处的 CMYK 百分比。图层有叠加时，再检查导出的印刷 PDF。",
                "优先查看峰值超过 250% 的页面，检查大面积深色背景、叠加阴影和插图重叠处。调整源稿时保留正文和亮部。",
                "选用计划印刷的纸张打样。若墨量合理但暗部仍然糊成一片，请检查明暗对比，并向 Mixam 核实色彩配置后再批量印刷。"
            ],
            "faqs": [
                {
                    "q": "超过 250% 就会被 Mixam 拒稿吗？",
                    "a": "250% 是最深色建议范围的上限。一个小黑点和一大片深色背景可能有相同的峰值，仅凭峰值无法判断是否会拒稿。"
                },
                {
                    "q": "为什么 InkCap 还会提示 240%？",
                    "a": "可选转换和橙色预览使用 InkCap 自己的 240% 目标。245% 仍在 Mixam 的建议范围内，仅凭这个数字无需付费转换。"
                },
                {
                    "q": "黑色正文需要提高到 150% 吗？",
                    "a": "不需要。普通黑色正文可以保持单黑。此范围针对深色配色，浅色或黑白文档可以低于 150%。"
                },
                {
                    "q": "PDF 检测能预测印刷颜色吗？",
                    "a": "检测按 100 dpi 渲染页面，估算总墨量峰值。RGB 转换、色彩配置、纸张和印刷设备都会影响结果，请以实物打样为准。"
                }
            ]
        },
        "lulu-white-bleed-margin-checker": {
            "slug": "lulu-white-bleed-margin-checker",
            "title": "Lulu 内页白边诊断与 PDF 出血尺寸计算器 | 免费检查",
            "meta_description": "Lulu 提示自动添加白色出血边？无需上传即可计算内页 PDF 尺寸，也可以免费比对第 1 页，查看 Canva 导出方法。",
            "eyebrow": "LULU · 书籍内页",
            "h1": "Lulu 为什么自动补了白边？",
            "lead": "出血尺寸不足时，Lulu 可能用白色填补空缺。先核对 PDF 尺寸，再看背景是否铺满四边。",
            "default_preset": "no_bleed_cmyk",
            "steps": "如何在 Canva 里修正 Lulu 内页白边",
            "why_rejected": [
                "按 Lulu 项目中的成品尺寸计算，含装订侧在内，四边各加 0.125 英寸。6 × 9 英寸的书需要 6.25 × 9.25 英寸的内页 PDF。",
                "在 Canva 里按含出血的 PDF 尺寸创建画布。背景铺到画布边缘，文字和人物面部保留在 Lulu 模板的安全区内。",
                "按阅读顺序导出为 PDF 打印版，每张 PDF 页面只放一个内页。画布已含出血时，关闭裁切标记和额外出血。检查 Lulu 预览并订购样书。"
            ],
            "faqs": [
                {
                    "q": "Lulu 自动补的白边会印出来吗？",
                    "a": "原本留白的页面通常影响较小。图片贴着裁切线时，裁切的轻微偏移可能露出白条。请将原图延伸到出血区外缘。"
                },
                {
                    "q": "尺寸符合要求，为什么仍有白边？",
                    "a": "PDF 尺寸正确也可能含有白色填充。请逐页放大检查四边。免费比对只读取第 1 页的 MediaBox，无法验证图像覆盖、裁切位置或全书每页。"
                },
                {
                    "q": "封面或 KDP 内页能用这个算法吗？",
                    "a": "本计算器只适用于 Lulu 单页内页。封面应根据装订方式和页数使用 Lulu 封面模板。KDP 内页的出血位置不同。"
                },
                {
                    "q": "修正白边需要付费吗？",
                    "a": "可以免费修改源文件并重新导出。可选的 PDF 转换用于其他技术问题，不能补画缺失图像，也不保证通过 Lulu 审核。"
                }
            ]
        },
        "drivethrurpg-ink-coverage-checker": {
            "slug": "drivethrurpg-ink-coverage-checker",
            "title": "DriveThruRPG 免费 PDF 墨量检测 | 240% 总墨量上限",
            "meta_description": "免费检查 DriveThruRPG 地图、封面或插图内页的 CMYK 总墨量。查看每页峰值，在预览中定位超过 240% 的暗部，再决定是否打样。",
            "eyebrow": "DRIVETHRURPG · 按需印刷",
            "h1": "地图总墨量超过 240% 了吗？",
            "lead": "先试一页深色地图或插图。打样前，用导出的印刷 PDF 检查暗部的 CMYK 总墨量。",
            "default_preset": "no_bleed_cmyk",
            "steps": "打样前，先检查暗部",
            "why_rejected": [
                "找一页同时有房间阴影、背景纹理和黑色线条的地图，使用与整书相同的印刷设置导出 PDF。",
                "查看报告中的每页总墨量峰值。如果预览提供“标出超过 240% 的墨量区域”，打开后即可在原稿上定位超限位置。",
                "在源文件中调整深色填充或图片，重新导出并复查。拿到纸质样书后，再看小字和阴影细节是否清晰。"
            ],
            "faqs": [
                {
                    "q": "彩色地图的 240% 上限怎么算？",
                    "a": "把同一点的青、品红、黄、黑四色墨量相加。即使页面其他部分都是白色，某处阴影使用 70% 青、60% 品红、50% 黄和 80% 黑，该处总墨量仍有 260%。"
                },
                {
                    "q": "可以只试查一页吗？",
                    "a": "可以。只需导出一页有权上传的非敏感内容，结果仅覆盖提交的页面。定稿后，请分别检查封面和内页 PDF，每份上限 50 MB、120 页。"
                },
                {
                    "q": "整张战斗地图可以上传吗？",
                    "a": "每页最长边不能超过 24 英寸，面积不能超过 320 平方英寸。大幅海报可以按原比例截取书页大小的区域导出，检测结果仅覆盖该区域。"
                },
                {
                    "q": "低于 240% 就能通过 DriveThruRPG 审核吗？",
                    "a": "不能保证。InkCap 是独立工具，按 100 DPI 逐页采样，可能漏掉细小区域，更改输出色彩配置也会影响读数。请另外核对成品尺寸、出血和封面模板。"
                }
            ]
        },
        "fix-ingramspark-240-ink-limit": {
            "slug": "fix-ingramspark-240-ink-limit",
            "title": "IngramSpark 封面总墨量超过 240%？检查并修复 PDF",
            "meta_description": "逐页检测 PDF 的 CMYK 总墨量，在样页中标出超过 240% 的区域，对比转换前后的暗部细节。",
            "eyebrow": "INGRAMSPARK · CMYK 总墨量",
            "h1": "PDF 总墨量超过 240% 了吗？",
            "lead": "找出墨量超过 240% 的页面。如果整封已符合模板尺寸，选择保留尺寸，符合条件时可在单页预览中对比暗部。",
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
        "canva-to-ingramspark-pdf-checker": {
            "slug": "canva-to-ingramspark-pdf-checker",
            "tool": "canva-ingram",
            "title": "Canva 转 IngramSpark 印前检查 | 封面和内页 PDF",
            "meta_description": "核对 Canva 导出的完整封面或内页 PDF 尺寸与出血。确认上传后免费检查 ICC、RGB、透明度、字体和墨量，符合条件可预览一页修复效果。",
            "eyebrow": "CANVA PDF 印刷 · 图书印前检查",
            "h1": "检查 Canva 导出的 IngramSpark 印刷稿",
            "lead": "先在本机比对整张封面模板或内页开本。确认上传后，再查 ICC、RGB、透明度、字体和超过 240% 的墨量。",
            "default_preset": "no_bleed_cmyk",
            "guide_heading": "从 Canva 导出到 IngramSpark 的三个步骤",
            "why_rejected": [
                "把封面和内页分成两份 PDF。封面按 IngramSpark 官方模板整张尺寸制作，包含封底、书脊和封面。导出前隐藏模板图层。",
                "内页按单页排版。需要出血时，顶部、底部和外侧各留 0.125 英寸，装订边不加。6 × 9 英寸的内页加出血后应为 6.125 × 9.25 英寸。",
                "在 Canva 选择「PDF 印刷」。如画布已包含出血，不要重复添加。放大检查四角，去掉裁切标记，再核对导出尺寸。"
            ],
            "faqs": [
                {
                    "q": "IngramSpark 退回了 Canva 文件，先检查什么？",
                    "a": "先看通知指向封面还是内页。尺寸报错请对照模板，ICC、颜色或透明度提示请检查导出的 PDF。源稿缺少的画面和错误的书脊宽度需要回 Canva 修改。"
                },
                {
                    "q": "必须把每份 Canva PDF 都转成 PDF/X-1a 吗？",
                    "a": "请以印刷要求和检查结果为准。符合条件的文件可以先免费预览一页。技术转换不能恢复低清图片细节，也不能保证平台接收。"
                },
                {
                    "q": "只核对尺寸需要上传吗？",
                    "a": "不需要。浏览器先读取 PDF 纸张尺寸。只有确认上传后才会进行详细印前检测。"
                }
            ]
        },
        "canva-to-pdf-x-1a-2001": {
            "slug": "canva-to-pdf-x-1a-2001",
            "title": "Canva 转 PDF/X-1a:2001｜免费印前检查和单页预览",
            "meta_description": "从 Canva 导出印刷 PDF，免费检查字体、颜色和透明效果。符合条件时可免费预览转换后的一页，对比尺寸和画面后再决定是否转换整份文件。",
            "eyebrow": "CANVA 印刷 PDF · 印前检查",
            "h1": "将 Canva PDF 转为 PDF/X-1a:2001",
            "lead": "选择从 Canva 导出的印刷 PDF，检查字体、颜色和透明效果。先对比一页转换前后的画面，再决定是否付费转换整份文件。",
            "default_preset": "no_bleed_cmyk",
            "guide_heading": "印厂要求 PDF/X-1a 时，如何从 Canva 导出？",
            "why_rejected": [
                "在 Canva 中选择“分享 → 下载 → 印刷 PDF（PDF Print）”，勾选要交印的页面。如果印厂要求封面和内页分开，请分别导出。",
                "按印厂模板设置出血和裁切标记。若只需出血、不收裁切线，导出后要核对尺寸和四角。仅选择 CMYK 不能保证文件符合 PDF/X 要求。",
                "在上方选择文件，先在本机核对尺寸。确认上传后免费查看报告，选对印刷设置。符合条件时可预览一页，核对小字、阴影、颜色和边缘，再决定是否转换整份文件。"
            ],
            "faqs": [
                {
                    "q": "Canva 的印刷 PDF 就是 PDF/X-1a 吗？",
                    "a": "印刷 PDF 是 Canva 的导出选项。PDF/X-1a 另有颜色、字体和透明效果要求。请按印厂要求核对导出的文件，再决定是否转换。"
                },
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
            "lead": "导出 CMYK 后仍提示 PDF CONTAINS ICC COLOR PROFILES？图片可能保留了自己的色彩配置。先核对通知是否允许继续，再决定是否转换。",
            "default_preset": "ingramspark_cover",
            "guide_heading": "如何排查 CMYK 文件中的 ICC 提示",
            "why_rejected": [
                "检查通知中提到的文件。展开“技术检测”，查找页码旁的 ICC 或 RGB 标记。如有共享图片，再展开“查看技术明细”，核对“对象 ICC / RGB”。",
                "彩色封面请查看 CMYK 预览，黑白内页可选择灰度。重点对比肤色、暗部和黑色文字。",
                "有源文件时，先把置入图片转换到印刷方指定的色彩空间，再重新导出 PDF 并复检。"
            ],
            "faqs": [
                {
                    "q": "“对象 ICC / RGB”中的 1 / 0 是什么意思？",
                    "a": "检测到一处基于 ICC 的色彩空间，没有单独的 RGB 提示。CMYK 图片也可能保留配置，因此 RGB 数量为零仍可能收到 ICC 提示。"
                },
                {
                    "q": "可以只上传一页试查吗？",
                    "a": "可以。按成稿设置单独导出一页不敏感的内容，先在浏览器检查样页，确认后只上传这份 PDF。结果仅适用于这份文件，向 IngramSpark 提交修订稿时仍需提供完整内页。"
                },
                {
                    "q": "需要删除 PDF/X 输出意图吗？",
                    "a": "输出意图描述整个文档的目标印刷条件。InkCap 将它与图片等对象附带的配置分开检查，制作 PDF/X 时应保留所需的输出意图。"
                }
            ]
        },
        "inkcap-vs-adobe-acrobat-preflight": {
            "slug": "inkcap-vs-adobe-acrobat-preflight",
            "title": "InkCap 与 Adobe Acrobat Pro 印前检查对比",
            "meta_description": "比较免费转换、InkCap 每份 $9 修复与 Acrobat Pro 订阅的适用场景，了解哪些问题需要回到源文件修改。",
            "eyebrow": "印刷 PDF 工具对比",
            "h1": "单次修复选 InkCap 还是 Acrobat Pro？",
            "lead": "先免费检查。文件已满足印刷方要求时，无需购买修复。",
            "default_preset": "ingramspark_cover",
            "table_heading": "费用与适用场景",
            "table_headers": [
                "方案",
                "费用",
                "适用场景"
            ],
            "table_rows": [
                [
                    "免费转换",
                    "$0",
                    "可先试用免费工具，复核墨量、裁切尺寸和文字能否选中。"
                ],
                [
                    "InkCap",
                    "免费检查和单页预览，修复每份 $9",
                    "先预览问题页。付费后转换整份 PDF/X-1a，逐页复检通过后开放下载。"
                ],
                [
                    "Acrobat Pro",
                    "美国个人版年约按月付，每月 US$19.99",
                    "已有订阅，或需要自行配置印前检查和修复规则。"
                ]
            ],
            "why_rejected": [
                "缺少自定义字体、原图分辨率不足或页边距不够时，请先修改源文件。",
                "可用示例比较转换前后的墨量、图像色彩配置和出血。批准印刷前请核对平台提供的校样。"
            ],
            "faqs": [
                {
                    "q": "只修复一份 PDF 需要订阅吗？",
                    "a": "InkCap 每份修复收取 $9。检查报告和可修复文件的单页预览免费。"
                },
                {
                    "q": "能用免费转换工具吗？",
                    "a": "可以。建议复检成品。部分拼合模式会将文字转为图片，请尝试选中一行文字，并放大核对小字号的清晰度。"
                }
            ]
        },
        "canva-kdp-alternating-bleed-zero-gutter": {
            "slug": "canva-kdp-alternating-bleed-zero-gutter",
            "title": "KDP 装订边距不足 | 内侧边距计算与 Canva 出血排查",
            "meta_description": "遇到 KDP Insufficient gutter 报错时，按平装书页数和 PDF 页码查装订方向、最低内侧边距和差额，核对 Canva 内页出血。",
            "eyebrow": "KDP · 书籍内页",
            "h1": "KDP 提示装订边距不足怎么办？",
            "lead": "遇到 Insufficient gutter 时，先确认 KDP 开本和出血设置，再核对预览器标记的 PDF 页码与内侧边距。",
            "default_preset": "kdp_color_interior",
            "table_heading": "以从左向右翻阅、成品 6 × 9 英寸的书为例",
            "table_headers": [
                "页码",
                "四边出血原稿",
                "裁去的出血",
                "含 KDP 出血尺寸"
            ],
            "table_rows": [
                [
                    "奇数页（右页）",
                    "6.25 × 9.25 英寸",
                    "左侧 0.125 英寸",
                    "6.125 × 9.25 英寸"
                ],
                [
                    "偶数页（左页）",
                    "6.25 × 9.25 英寸",
                    "右侧 0.125 英寸",
                    "6.125 × 9.25 英寸"
                ]
            ],
            "why_rejected": [
                "核对 PDF 的 TrimBox 是否为 6 × 9 英寸。裁切边界不明确时，添加出血前请仔细核对预览。",
                "上、下、外侧各保留 0.125 英寸出血。打开内页示例，放大第 2 页右侧，查看多余色条的裁除效果。",
                "装订边距是文字与装订线之间的距离，请在源文件中按页数设置。InkCap 调整页面边缘，无法自动移动文字。"
            ],
            "faqs": [
                {
                    "q": "内侧边距要设成零吗？",
                    "a": "不能。装订侧无需向裁切线外延伸画面，但文字仍要留出装订空间。"
                },
                {
                    "q": "所有 KDP 内页都要加出血吗？",
                    "a": "不需要。图文均未延伸至纸边时，可保留 6 × 9 英寸的成品尺寸，在 KDP 中选择无出血。"
                }
            ]
        },
        "ingramspark-pdf-rejection-checker": {
            "slug": "ingramspark-pdf-rejection-checker",
            "title": "IngramSpark PDF 退稿原因免费诊断 | InkCap",
            "meta_description": "粘贴 IngramSpark 英文退稿通知，区分封面与内页问题，核对 ICC、总墨量和开本错误。无需先上传 PDF。",
            "eyebrow": "封面与内页 · 无需注册",
            "h1": "IngramSpark 为什么退回我的 PDF？",
            "lead": "粘贴平台通知，区分封面和内页问题。先确认哪些错误阻止提交，再决定是否重新导出。",
            "default_preset": "ingramspark_cover",
            "guide_heading": "重新提交前如何处理退稿问题",
            "why_rejected": [
                "先看文件标记。若同时提到封面和内页，请分开检查两份 PDF。粘贴时保留页码，便于定位。",
                "若提示 PDF 包含 ICC 配置，导出 CMYK 后仍需检查置入的图片。总墨量超过 240% 时，查看预览中最暗的区域。部分警告仍允许继续打样。",
                "如果开本或装订不匹配，请按最终页数生成封面模板，对照出版设置。文字位置、缺失的画面和低清图片需要在源文件中修改后重新导出。"
            ],
            "faqs": [
                {"q": "出现 Title Processing Error 就需要转换 PDF 吗？",
                 "a": "仅凭标题无法判断。请粘贴标题下方的具体原因，保留 COVER 或 INTERIOR 标记。若没有识别到问题，请核对未匹配原文，先向 IngramSpark 确认文件要求再决定是否付费。"},
                {"q": "可以不上传书稿就检查退稿原因吗？",
                 "a": "可以。粘贴前请删除姓名、邮箱、ISBN 和订单号。选择或拖入 PDF 只会在本机检查，另行确认后才上传。检查颜色时可单独导出一页非敏感样稿，无法据此验证整本书或装订边距。"},
                {"q": "可选修复能处理哪些问题？",
                 "a": "符合条件的 PDF 可以在付费前预览一页转换效果。颜色转换和透明层拼合无法移动文字、补绘出血或保证通过审核。建议印刷前核对样书。"}
            ]
        },
        "free-ingramspark-pdf-preflight-checker": {
            "slug": "free-ingramspark-pdf-preflight-checker",
            "title": "免费在线 IngramSpark PDF 印前预检工具（总墨量 / ICC / DPI）— InkCap",
            "meta_description": "100% 免费免注册在线 IngramSpark & KDP 印前检测：实测 CMYK 总墨量（TAC %）、对象 ICC/RGB、活透明层、字体嵌入、出血框与低 DPI 图片。",
            "eyebrow": "100% 免费在线预检 · 免注册账号",
            "h1": "免费检查 IngramSpark 和 KDP 书稿",
            "lead": "检查墨量、字体、出血和图片清晰度。可先单独导出一页非敏感内容试查，提交前再检查完整文件。",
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
                    "a": "页数和尺寸在浏览器内检查。只有你确认上传后，服务器才会进行详细检测，文件最长保留 24 小时。请妥善保管任务链接。",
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
            "page_title_home": f"{brand} — KDP 与 IngramSpark 退稿分析和 PDF 免费检查",
            "meta_desc_home": "免费分析英文退稿通知，定位 PDF 的印刷问题，逐页检查 KDP 平装内页并对比修改稿。可选购单份 PDF/X-1a 技术转换。",
            "hero_eyebrow": "书稿印前检查",
            "hero_h1": "书稿 PDF 被 KDP 或 IngramSpark 退回了？",
            "hero_lead_pre": "",
            "hero_lead_strong1": "先在本机免费核对页面尺寸。",
            "hero_lead_mid": "如需检查墨量、字体嵌入和 ICC 色彩配置，确认上传后即可",
            "hero_lead_strong2": "免费查看报告。",
            "hero_lead_post": "",
            "step1_badge": "免费检查 · 无需注册",
            "drop_title_pre": "拖放 PDF 到这里，或",
            "drop_title_link": "选择文件",
            "drop_sub_2": f"最大 {max_upload_mb} MB · 最多 {max_pages} 页 · 上传后 {ttl_hours} 小时内删除",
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
            "checkout_desc": "报告和单页预览免费。付费后整份转换为 PDF/X-1a，逐页通过 InkCap 复检后才能下载。",
            "price_sub": "单次买断 · 无订阅",
            "btn_checkout": f"前往结算 · {price_display} 单次",
            "checkout_footnote": "通过 Creem 一次性支付。完成后返回本页查看处理进度并下载文件。",
            "ready_badge": "已通过严格 PDF/X-1a:2001 复检 · 可下载",
            "ready_title": "修复完成，已通过 InkCap 复检，请在送印前核对版面",
            "btn_download": "立即下载修复后的 PDF/X-1a",
            "ready_ttl": f"任务有效期为 {ttl_hours} 小时，到期后链接失效，原文件与成品自动清理。",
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
                    "title": "尽量保留可选中的文字",
                    "body": "未被遮挡的不透明文字可保留为矢量。与透明效果重叠的文字可能被拼合成图片。",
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
                    "q": "用免费工具转换后，如何判断是否还要修复？",
                    "a": "复检成品的墨量、字体、透明层和页面尺寸，放大核对小字。文件已符合印刷要求时，无需购买修复。",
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
            "seo_explain_heading": f"为什么 IngramSpark 会拒收这份 Canva 文件，以及 {brand} 如何修复",
            "seo_cta_summary": "可查看示例或免费检查自己的 PDF。下单印刷前，请核对印刷方提供的校样。",
            "seo_cta_btn": "回到上方检查 PDF ↑",
            "footer_desc": "专注 Canva → IngramSpark / Amazon KDP 的确定性印前预检与 PDF/X-1a:2001 转换工具。",
            "footer_meta_1": f"上传的 PDF 保存期为 {ttl_hours} 小时，到期自动清理。免注册账号。底层引擎基于",
            "footer_agpl_link": "开源 AGPLv3 印前引擎（Ghostscript + PyMuPDF + LittleCMS2）",
            "footer_period": "。",
            "aria_nav": "报错修复指南",
            "aria_lang": "切换语言",
            "aria_tool": "PDF 印前预检与修复工具",
            "aria_proof": "InkCap 核心修复能力",
            "footer_support": "技术支持：",
            "footer_disclaimer": f"透明定价：免费印前检测；仅在你需要下载转换后的 PDF/X-1a 成品时收取 {price_display} 一次性费用（无订阅）。{brand} 是独立印前工具，与 Canva、IngramSpark 或 Amazon KDP 无任何隶属或授权关系。",
            "footer_links": [
                ("/ingramspark-pdf-rejection-checker", "IngramSpark 退稿诊断"),
                ("/drivethrurpg-ink-coverage-checker", "DriveThruRPG 免费墨量检测"),
                ("/kdp-cover-size-checker", "KDP 封面尺寸与书脊检查"),
                ("/lulu-white-bleed-margin-checker", "Lulu 白边与出血尺寸检查"),
                ("/mixam-ink-coverage-checker", "Mixam 墨量检测与 CMYK 计算器"),
                ("/free-ingramspark-pdf-preflight-checker", "免费 IngramSpark 预检"),
                ("/inkcap-vs-printpdfx", "InkCap 与 PrintPDFX 实测"),
                ("/flatten-pdf-transparency-keep-text", "透明图层与文字保留"),
                ("/inkcap-vs-adobe-acrobat-preflight", "InkCap vs Acrobat 对比"),
                ("/canva-kdp-alternating-bleed-zero-gutter", "KDP 内页出血与装订边距"),
                ("/fix-ingramspark-240-ink-limit", "修复 240% 总墨量报错"),
                ("/canva-to-pdf-x-1a-2001", "Canva 转 PDF/X-1a:2001"),
                ("/fix-ingramspark-icc-profile-rejected", "修复 ICC 色彩配置拒稿"),
                ("/pricing", "定价"),
                ("/privacy", "隐私政策"),
                ("/terms", "服务条款与退款政策"),
            ],
            "legal_privacy": {
                "eyebrow": "隐私与书稿安全",
                "title": f"隐私政策 — {brand}",
                "meta_description": f"{brand} 隐私政策，了解本地检测、上传 PDF 的 {ttl_hours} 小时保存期、任务记录和删除申请。",
                "h1": "隐私政策（Privacy Policy）",
                "updated": "最后更新：2026-12-29",
                "back_home": "← 返回首页",
                "sections": [
                    {
                        "heading": "1. 我们收集哪些数据",
                        "paragraphs": [
                            "选择或拖入 PDF 后，页数、页面尺寸和基础预检结果仅在浏览器中处理。只有明确点击上传按钮，文件及文件名才会发送到 InkCap。",
                            f"上传的 PDF 用于印前检测、预览和转换。报告和下载需要私有访问令牌，请妥善保管链接。原文件与转换成品随任务到期自动清理，任务有效期为 {ttl_hours} 小时。清理失败时系统会重试。",
                            "清理 PDF 文件后，数据库仍保留任务记录，包括原文件名、检测结果、任务状态以及适用的订单编号。这些记录不随 PDF 一同删除。需要删除记录时，请联系运营者。",
                            "我们不会将你的书稿内容用于 AI 模型训练、广告投放或向任何第三方出售、共享。",
                        ],
                    },
                    {
                        "heading": "2. 技术日志与防滥用限流",
                        "paragraphs": [
                            "为防止恶意刷量与服务器过载，我们会使用服务端随机加盐后的单向 SHA-256 哈希处理来访 IP 地址用于小时频控与匿名漏斗统计，不存储明文 IP 地址。",
                            "每次打开检测页面都会生成一个随机编号，用于汇总页面停留、交互和该页发起的检测。我们记录疑似自动访问、页面初始化、首次交互或连续可见 10 秒、上传区可见、选择或取消文件、拖放、打开通知分析、示例和隐私链接、本地预检结果类别、是否确认上传及上传错误类别。行为统计不记录文件名、通知原文、错误正文、按键内容、点击位置或完整浏览器标识。",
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
                            "如需提前删除文件或查询、删除任务记录，请邮件联系页脚所列的支持邮箱，注明上传时间和时区。如有订单，可附 Creem 订单号。我们将在 3 个工作日内回复。",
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
                            "本工具对上传文件执行压墨（≤240% TAC）、去除对象级 ICC/RGB、透明层拼合、裁切/出血框处理与字体嵌入核验；KDP 平装书脊估算仅供参考，技术转换不调整封面尺寸、不设计封底，亦无法凭空提升低分辨率（<285 DPI）原始图片的清晰度。",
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
        "page_title_home": f"{brand} — Free PDF Check for KDP & IngramSpark | Rejection Help",
        "meta_desc_home": (
            "Understand a rejection message, check your print PDF and compare revised KDP interior pages. "
            f"Free checks with optional PDF/X-1a conversion for {price_display} per file."
        ),
        "hero_eyebrow": "PRINT BOOKS  /  FREE PDF CHECK",
        "hero_h1": "KDP or IngramSpark rejected your PDF?",
        "hero_lead_pre": "",
        "hero_lead_strong1": "Check page sizes free on your device.",
        "hero_lead_mid": " For ink coverage, embedded fonts and ICC profiles, confirm upload to get a ",
        "hero_lead_strong2": "free report.",
        "hero_lead_post": "",
        "step1_badge": "FREE CHECK · NO ACCOUNT",
        "drop_title_pre": "Drop a PDF here or ",
        "drop_title_link": "choose a file",
        "drop_sub_2": f"{max_upload_mb} MB · {max_pages} pages max · Deleted within {ttl_hours}h of upload",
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
        "checkout_desc": "The report and one-page preview are free. Pay once to convert the full PDF to PDF/X-1a. Download opens only after every page passes InkCap checks.",
        "price_sub": "one-time · no subscription",
        "btn_checkout": f"Continue to checkout · {price_display}",
        "checkout_footnote": "Pay once via Creem. Return here to follow the conversion and download your file.",
        "ready_badge": "VERIFIED PDF/X-1a:2001 READY",
        "ready_title": "Your PDF passed InkCap checks. Review the layout before printing.",
        "btn_download": "Download Fixed PDF/X-1a",
        "ready_ttl": f"Jobs expire after {ttl_hours} hours. Links expire with the job and PDF files are cleaned up automatically.",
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
                "title": "Keep eligible text selectable",
                "body": "Uncovered, opaque text can stay selectable over a flattened background. Overlapping effects may turn lettering into an image.",
            },
            {
                "label": "EXACT BLEED",
                "title": "Cover & KDP interior boxes",
                "body": 'Adds clean 0.125" mirror-edge bleed on all 4 cover sides or alternating KDP outer edges (no bleed at the binding), with zero crop marks.',
            },
        ],
        "faq_title": "Common questions",
        "faqs": [
            {
                "q": "How do I check a PDF from a free converter?",
                "a": "Recheck ink, fonts, transparency and page size. Zoom in on small text. If the result meets your printer’s requirements, you can skip the paid fix.",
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
        "seo_explain_heading": f"Why IngramSpark rejects this Canva export & how {brand} fixes it",
        "seo_cta_summary": "Try a sample or check your own PDF for free. Review the printer’s proof before ordering.",
        "seo_cta_btn": "Check your PDF above ↑",
        "footer_desc": "Deterministic prepress preflight & PDF/X-1a:2001 conversion for Canva → IngramSpark / Amazon KDP.",
        "footer_meta_1": f"Uploaded PDFs expire after {ttl_hours} hours and are cleaned up automatically. No account required. Powered by",
        "footer_agpl_link": "open-source AGPLv3 engine (Ghostscript + PyMuPDF + LittleCMS2)",
        "footer_period": ".",
        "aria_nav": "Error guides",
        "aria_lang": "Language",
        "aria_tool": "PDF Preflight Inspector and Fixer",
        "aria_proof": "What InkCap fixes",
        "footer_support": "Support: ",
        "footer_disclaimer": f"Simple pricing: Free instant preflight check; {price_display} USD one-time only when you choose to fix and download a PDF/X-1a file (no subscriptions). {brand} is an independent prepress tool and is not affiliated with, endorsed by, or sponsored by Canva, IngramSpark, or Amazon KDP.",
        "footer_links": [
            ("/ingramspark-pdf-rejection-checker", "IngramSpark rejection checker"),
            ("/drivethrurpg-ink-coverage-checker", "DriveThruRPG ink coverage checker"),
            ("/kdp-cover-size-checker", "KDP cover size & spine calculator"),
            ("/lulu-white-bleed-margin-checker", "Lulu white margin & bleed calculator"),
            ("/mixam-ink-coverage-checker", "Mixam ink coverage checker"),
            ("/free-ingramspark-pdf-preflight-checker", "Free Preflight Checker"),
            ("/inkcap-vs-printpdfx", "InkCap vs PrintPDFX"),
            ("/flatten-pdf-transparency-keep-text", "Flatten PDF transparency and keep text"),
            ("/inkcap-vs-adobe-acrobat-preflight", "InkCap vs Acrobat Pro"),
            ("/canva-kdp-alternating-bleed-zero-gutter", "KDP bleed and inside margins"),
            ("/fix-ingramspark-240-ink-limit", "Fix 240% Ink Limit"),
            ("/canva-to-pdf-x-1a-2001", "Canva to PDF/X-1a:2001"),
            ("/fix-ingramspark-icc-profile-rejected", "Fix ICC Profile Error"),
            ("/pricing", "Pricing"),
            ("/privacy", "Privacy Policy"),
            ("/terms", "Terms & Refunds"),
        ],
        "legal_privacy": {
            "eyebrow": "PRIVACY & MANUSCRIPT SECURITY",
            "title": f"Privacy Policy — {brand}",
            "meta_description": f"How {brand} handles local checks, uploaded PDFs, the {ttl_hours}-hour file lifetime, job records and deletion requests.",
            "h1": "Privacy Policy",
            "updated": "Last updated: 2026-12-29",
            "back_home": "← Back to InkCap",
            "sections": [
                {
                    "heading": "1. PDF files and job records",
                    "paragraphs": [
                        "When you choose or drop a PDF, its page count, dimensions and local findings stay in your browser. Only clicking the upload button sends the file and its name to InkCap.",
                        f"Uploaded PDFs are used for inspection, preview and conversion. Reports and downloads require a private access token. Keep your links private. Jobs expire after {ttl_hours} hours. The service automatically removes the original and converted PDFs at expiry and retries if cleanup fails.",
                        "Job records remain in the database after PDF cleanup. They include the original filename, inspection results, job status and any applicable order references. Contact the operator to request deletion of these records.",
                        "We never sell, publish, share, or use your book manuscripts to train AI models.",
                    ],
                },
                {
                    "heading": "2. Technical Data, Rate Limiting & Cookies",
                    "paragraphs": [
                        "To prevent server abuse, we store a salted one-way SHA-256 hash of request IP addresses solely for hourly rate limiting and aggregate funnel counts; raw IP addresses are not stored in our database.",
                        "Each tool page gets a random view ID to connect that page with checks started there. We count suspected automated visits, tool initialization, first interaction or 10 seconds of visibility, upload area visibility, file picker opens, selections, cancellations, drops, use of the message checker, samples and privacy link, local check completion or failure category, upload confirmation and upload error categories. These events exclude filenames, rejection text, error messages, keystrokes, click coordinates and full browser identifiers.",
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
                        "To request early file deletion or access to or deletion of a job record, email the support address in the footer. Include the upload time, time zone and, if available, your Creem order ID. We respond within 3 business days.",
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
                        "The KDP paperback spine calculator provides estimates. Conversion cannot resize a cover or generate a wraparound back cover from a front-only cover, and it cannot invent pixels missing from low-resolution (<285 DPI) source photos.",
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

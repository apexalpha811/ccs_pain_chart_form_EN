"""
Build the fillable Pain Chart PDF from index.html (Approach 2 pipeline).

Pipeline:
  1. Playwright headless Chrome renders index.html → flat_print.pdf (visual identical
     to what the user gets when they "Save as PDF" in their browser).
  2. While the page is rendered, JS in the page extracts every <input>, <textarea>,
     and <select> bounding-box per page → field_coords.json
  3. pypdf opens flat_print.pdf and overlays AcroForm widgets at the captured
     coordinates. Same-named fields (patient_name, surgeon, etc.) are merged into
     ONE parent field with a /Kids array of widget annotations — Adobe respects
     this and auto-mirrors values across pages.

Result: browser save-as-PDF and the official fillable PDF are byte-identical
visually; the official one additionally has fillable form fields with proper
Adobe-compatible auto-mirror behavior.
"""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

# pypdf for AcroForm overlay
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    BooleanObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    TextStringObject,
    IndirectObject,
    StreamObject,
    ByteStringObject,
)
import zlib

# ---------- Paths ----------
HERE = Path(__file__).resolve().parent
HTML_PATH = HERE / "index.html"
HTML_URL = f"file:///{HTML_PATH.as_posix()}"
OUT_FLAT_PDF = HERE / "_flat_print.pdf"
OUT_COORDS = HERE / "_field_coords.json"
OUT_FINAL_PDF = HERE / "PAIN-CHART-FORM-2026-PI.pdf"

# Letter size in PDF points (1pt = 1/72 inch, Chrome prints to 8.5 x 11 in)
PAGE_W_PT = 612.0
PAGE_H_PT = 792.0
# Chrome prints CSS pixels at 96 DPI; PDF uses 72 DPI. So 1 CSS px = 0.75 pt.
PX_TO_PT = 72.0 / 96.0


# ============================================================
# STEP 1 + 2: Render HTML to PDF + extract field coordinates
# ============================================================
EXTRACT_FIELDS_JS = r"""
() => {
  // Pixel-coord bounding rect of every fillable element, broken into pages.
  // Pages = elements with .page class. Element coords are relative to the page
  // origin (top-left of the .page div).
  // page_h = pageEl.scrollHeight (true content height including any overflow
  // past the visible box) — used to count how many PDF pages this section
  // will span when Chrome paginates it.
  const pages = Array.from(document.querySelectorAll('.page'));
  const out = [];
  pages.forEach((pageEl, pageIdx) => {
    const pageRect = pageEl.getBoundingClientRect();
    const widgets = [];
    const selector = 'input, textarea, select';
    pageEl.querySelectorAll(selector).forEach(el => {
      const r = el.getBoundingClientRect();
      // skip zero-size (display:none, etc.)
      if (r.width < 2 || r.height < 2) return;
      const name = el.name || el.getAttribute('data-shared') || '';
      const shared = el.getAttribute('data-shared') || '';
      // canonical name: prefer data-shared if present (so all pages auto-mirror)
      const fieldName = shared || name;
      if (!fieldName) return;
      let type = 'text';
      if (el.tagName === 'TEXTAREA') type = 'textarea';
      else if (el.tagName === 'SELECT') type = 'select';
      else if (el.type === 'checkbox') type = 'checkbox';
      else if (el.type === 'radio') type = 'radio';
      else if (el.type === 'date') type = 'date';
      // signature heuristic: input is inside a .sig wrapper
      const isSig = !!el.closest('.sig') && type === 'text';
      const isReadonly = el.hasAttribute('readonly');
      // Options for selects
      let options = null;
      if (type === 'select') {
        options = Array.from(el.options).map(o => o.value || o.textContent);
      }
      widgets.push({
        name: fieldName,
        type: isSig ? 'signature' : type,
        readonly: isReadonly,
        // Coords RELATIVE to page (CSS pixels), top-left origin.
        x: r.left - pageRect.left,
        y: r.top - pageRect.top,
        w: r.width,
        h: r.height,
        options: options,
      });
    });
    out.push({
      page: pageIdx + 1,
      page_w: pageRect.width,
      page_h: pageRect.height,
      content_h: Math.max(pageEl.scrollHeight, pageRect.height),
      widgets
    });
  });
  return out;
}
"""


def render_html_and_extract():
    """Run Playwright: print HTML to PDF, extract widget coords per page.

    Critical: viewport MUST match Letter size at 96dpi (816 x 1056 CSS px)
    so that print layout in the browser matches the PDF page dimensions.
    Then 1 CSS px = 0.75 pt (612/816) on BOTH axes — clean linear mapping.
    """
    print(f"[1] Rendering {HTML_PATH.name} via headless Chromium...")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 816 x 1056 = 8.5in x 11in at 96 CSS dpi → matches print page exactly
        ctx = browser.new_context(viewport={"width": 816, "height": 1056})
        page = ctx.new_page()
        page.goto(HTML_URL, wait_until="networkidle")
        # Switch to print media so any @media print rules apply for both layout & coord extract
        page.emulate_media(media="print")
        # Extract coordinates with print layout already applied
        coords = page.evaluate(EXTRACT_FIELDS_JS)
        # Now emit PDF (same layout, same dimensions)
        page.pdf(
            path=str(OUT_FLAT_PDF),
            format="Letter",
            print_background=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
        ctx.close()
        browser.close()

    OUT_COORDS.write_text(json.dumps(coords, indent=2), encoding="utf-8")
    n_widgets = sum(len(p_["widgets"]) for p_ in coords)
    print(f"    flat PDF:    {OUT_FLAT_PDF.name}")
    print(f"    widgets:     {n_widgets} across {len(coords)} HTML pages")
    return coords


# ============================================================
# STEP 3: Overlay AcroForm fields on the flat PDF
# ============================================================
PAGE_H_CSS = 1056.0  # Letter at 96 dpi


def _make_form_xobject(writer, content_bytes, bbox=(0, 0, 10, 10)):
    """Build a PDF Form XObject (used for checkbox /AP appearance streams).
    The content_bytes is a raw PDF content stream (operators).
    Returns an IndirectObject reference.
    """
    stream = StreamObject()
    stream[NameObject("/Type")] = NameObject("/XObject")
    stream[NameObject("/Subtype")] = NameObject("/Form")
    stream[NameObject("/FormType")] = NumberObject(1)
    stream[NameObject("/BBox")] = ArrayObject(
        [FloatObject(v) for v in bbox]
    )
    stream[NameObject("/Resources")] = DictionaryObject({
        NameObject("/ProcSet"): ArrayObject([NameObject("/PDF"), NameObject("/Text")]),
    })
    # Compress the content stream
    compressed = zlib.compress(content_bytes)
    stream[NameObject("/Filter")] = NameObject("/FlateDecode")
    stream[NameObject("/Length")] = NumberObject(len(compressed))
    stream._data = compressed
    return writer._add_object(stream)


def overlay_form_fields(coords):
    """Open flat_print.pdf, build AcroForm overlay with /Kids merge for shared names.

    Fixes:
      1. Checkbox widgets get proper /AP /N /Off and /AP /N /Yes appearance streams
         (Adobe-compatible — without these, Adobe shows blank checkboxes).
      2. HTML page → PDF page mapping accounts for content overflow: a widget at
         CSS y > 1056px on HTML page N lands on PDF page N+1 (not N).
    """
    print(f"[2] Reading flat PDF and overlaying AcroForm widgets...")
    reader = PdfReader(str(OUT_FLAT_PDF))
    writer = PdfWriter(clone_from=reader)

    # ---- Build the two checkbox appearance XObjects (shared by all checkboxes) ----
    # Off state: empty thin-bordered square inside a 10x10 box
    # On state:  same box + a check mark glyph
    # Both are scaled by the widget /Rect when displayed (PDF Form XObject works that way).
    off_stream = (
        b"q\n"
        b"0.5 0.5 0.5 RG\n"   # gray stroke
        b"0.7 w\n"             # line width
        b"1 1 8 8 re S\n"      # rectangle 1,1 -> 9,9, stroke only
        b"Q\n"
    )
    on_stream = (
        b"q\n"
        b"0.5 0.5 0.5 RG\n"
        b"0.7 w\n"
        b"1 1 8 8 re S\n"
        b"0 0 0 RG\n"          # black stroke for the check
        b"1.6 w\n"
        b"2.2 5.0 m\n"         # check: start lower-left
        b"4.2 2.8 l\n"
        b"8.0 7.5 l\n"
        b"S\n"
        b"Q\n"
    )
    off_xobj = _make_form_xobject(writer, off_stream, bbox=(0, 0, 10, 10))
    on_xobj = _make_form_xobject(writer, on_stream, bbox=(0, 0, 10, 10))

    # Per-name parent field (so multiple widgets sharing a name become one logical field)
    parents = {}

    def make_parent(name, ftype):
        if name in parents:
            return parents[name]
        parent = DictionaryObject()
        parent[NameObject("/T")] = TextStringObject(name)
        parent[NameObject("/FT")] = NameObject("/" + ftype)
        parent[NameObject("/Kids")] = ArrayObject()
        if ftype != "Sig":
            parent[NameObject("/V")] = NameObject("/Off") if ftype == "Btn" else TextStringObject("")
            parent[NameObject("/DV")] = NameObject("/Off") if ftype == "Btn" else TextStringObject("")
        if ftype in ("Tx", "Ch"):
            parent[NameObject("/DA")] = TextStringObject("/Helv 10 Tf 0 g")
        if ftype == "Ch":
            parent[NameObject("/Ff")] = NumberObject(1 << 17)  # Combo flag
        ref = writer._add_object(parent)
        parents[name] = ref
        return ref

    # ---- Fix #2: compute PDF page mapping per HTML page (handle overflow) ----
    # For each HTML page i, count how many PDF pages it occupies based on its
    # true content height (scrollHeight, includes overflow even if no widgets there).
    # Chrome paginates at 1056 CSS px boundaries within a .page section that
    # exceeds 1056 in height; page-break-after forces a new PDF page between sections.
    hp_pdf_count = []
    for hp in coords:
        h = hp.get("content_h", hp.get("page_h", 0.0))
        n_pdf_pages = max(1, int((h + PAGE_H_CSS - 1) // PAGE_H_CSS))
        hp_pdf_count.append(n_pdf_pages)

    total_expected = sum(hp_pdf_count)
    if total_expected != len(reader.pages):
        # If we still miss, distribute the diff across pages whose content
        # is closest to a page boundary (just in case page-break behavior
        # adds extra blank space at the bottom).
        diff = len(reader.pages) - total_expected
        print(f"    !! computed {total_expected} PDF pages, actual is "
              f"{len(reader.pages)} — adjusting by {diff:+d}")
        if diff > 0:
            # Add extra pages to the HTML pages with content closest to overflowing
            # (largest content_h % PAGE_H_CSS first means closest to next break)
            ranking = sorted(
                range(len(coords)),
                key=lambda i: coords[i].get("content_h", 0) % PAGE_H_CSS,
                reverse=True,
            )
            for i in ranking[:diff]:
                hp_pdf_count[i] += 1

    # Cumulative PDF page index where each HTML page STARTS (0-based)
    hp_pdf_start = [0]
    for n in hp_pdf_count[:-1]:
        hp_pdf_start.append(hp_pdf_start[-1] + n)

    sx = sy = PX_TO_PT
    total_added = 0
    overflow_widgets_fixed = 0

    for hp_idx, html_page in enumerate(coords):
        for w in html_page["widgets"]:
            # Which physical PDF page within this HTML page does this widget land on?
            sub_page = int(w["y"] // PAGE_H_CSS)
            local_css_y = w["y"] - sub_page * PAGE_H_CSS
            if sub_page > 0:
                overflow_widgets_fixed += 1

            pdf_page_idx = hp_pdf_start[hp_idx] + sub_page
            pdf_page_idx = min(pdf_page_idx, len(reader.pages) - 1)
            pdf_page = writer.pages[pdf_page_idx]

            # Ensure /Annots array exists
            if "/Annots" not in pdf_page:
                pdf_page[NameObject("/Annots")] = ArrayObject()
            annots = pdf_page["/Annots"]
            if isinstance(annots, IndirectObject):
                annots = annots.get_object()
            page_ref = pdf_page.indirect_reference

            x_pt = w["x"] * sx
            y_pt = PAGE_H_PT - (local_css_y + w["h"]) * sy
            ww_pt = w["w"] * sx
            hh_pt = w["h"] * sy

            wtype = w["type"]
            if wtype == "checkbox":
                ftype = "Btn"
            elif wtype == "select":
                ftype = "Ch"
            elif wtype == "signature":
                ftype = "Sig"
            else:
                ftype = "Tx"

            name = w["name"]
            parent_ref = make_parent(name, ftype)
            parent_obj = parent_ref.get_object()

            widget = DictionaryObject()
            widget[NameObject("/Type")] = NameObject("/Annot")
            widget[NameObject("/Subtype")] = NameObject("/Widget")
            widget[NameObject("/Rect")] = ArrayObject([
                FloatObject(x_pt), FloatObject(y_pt),
                FloatObject(x_pt + ww_pt), FloatObject(y_pt + hh_pt)
            ])
            widget[NameObject("/F")] = NumberObject(4)  # PrintAnnot flag
            widget[NameObject("/Parent")] = parent_ref
            widget[NameObject("/P")] = page_ref
            widget[NameObject("/MK")] = DictionaryObject()
            widget[NameObject("/BS")] = DictionaryObject({
                NameObject("/W"): NumberObject(0),
                NameObject("/S"): NameObject("/S"),
            })

            if ftype == "Ch" and w.get("options"):
                opts = ArrayObject([TextStringObject(o) for o in w["options"] if o])
                parent_obj[NameObject("/Opt")] = opts

            if ftype == "Btn":
                # Fix #1: proper appearance dictionary — Adobe needs /AP /N /Off and /AP /N /Yes
                widget[NameObject("/AS")] = NameObject("/Off")
                ap_n = DictionaryObject()
                ap_n[NameObject("/Off")] = off_xobj
                ap_n[NameObject("/Yes")] = on_xobj
                ap = DictionaryObject()
                ap[NameObject("/N")] = ap_n
                widget[NameObject("/AP")] = ap

            widget_ref = writer._add_object(widget)
            parent_obj["/Kids"].append(widget_ref)
            annots.append(widget_ref)
            total_added += 1

    # Wire up /AcroForm at the root
    root = writer._root_object
    acroform = DictionaryObject()
    acroform[NameObject("/Fields")] = ArrayObject(list(parents.values()))
    acroform[NameObject("/NeedAppearances")] = BooleanObject(True)
    acroform[NameObject("/DA")] = TextStringObject("/Helv 10 Tf 0 g")
    root[NameObject("/AcroForm")] = acroform

    with open(OUT_FINAL_PDF, "wb") as f:
        writer.write(f)

    n_checkboxes = sum(
        1 for hp in coords for w in hp["widgets"] if w["type"] == "checkbox"
    )
    print(f"    overlaid:    {total_added} widget annotations")
    print(f"    checkboxes:  {n_checkboxes} with proper /AP appearance streams")
    print(f"    overflow:    {overflow_widgets_fixed} widgets routed to overflow PDF pages")
    print(f"    fields:      {len(parents)} unique field names (proper /Kids merge)")
    print(f"    output:      {OUT_FINAL_PDF}")
    return OUT_FINAL_PDF


# ============================================================
# Main
# ============================================================
def main():
    coords = render_html_and_extract()
    out = overlay_form_fields(coords)
    print(f"\nDone. Open {out.name} in Adobe Acrobat Reader to verify auto-fill.")


if __name__ == "__main__":
    main()

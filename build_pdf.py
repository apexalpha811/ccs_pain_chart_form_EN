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
)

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
    out.push({ page: pageIdx + 1, page_w: pageRect.width, page_h: pageRect.height, widgets });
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
def overlay_form_fields(coords):
    """Open flat_print.pdf, build AcroForm overlay with /Kids merge for shared names."""
    print(f"[2] Reading flat PDF and overlaying AcroForm widgets...")
    reader = PdfReader(str(OUT_FLAT_PDF))
    writer = PdfWriter(clone_from=reader)

    # Per-name parent field (so multiple widgets sharing a name become one logical field)
    # Map: field_name -> IndirectObject of the parent field dict
    parents = {}

    def make_parent(name, ftype):
        """Create (or return existing) parent field dictionary for `name`.
        ftype: 'Tx' (text), 'Btn' (checkbox/radio/pushbutton), 'Ch' (choice/select),
               'Sig' (signature).
        """
        if name in parents:
            return parents[name]
        parent = DictionaryObject()
        parent[NameObject("/T")] = TextStringObject(name)
        parent[NameObject("/FT")] = NameObject("/" + ftype)
        parent[NameObject("/Kids")] = ArrayObject()
        # signature fields don't need /V; everything else gets an empty default value
        if ftype != "Sig":
            parent[NameObject("/V")] = TextStringObject("")
            parent[NameObject("/DV")] = TextStringObject("")
        # Default appearance for text/choice fields
        if ftype in ("Tx", "Ch"):
            parent[NameObject("/DA")] = TextStringObject("/Helv 10 Tf 0 g")
        # Choice options (for /FT /Ch dropdown)
        if ftype == "Ch":
            # /Ff bit 18 (value 0x40000) = Combo (dropdown). Set Combo flag.
            parent[NameObject("/Ff")] = NumberObject(1 << 17)
        ref = writer._add_object(parent)
        parents[name] = ref
        return ref

    # Map HTML page count → PDF page count.
    # Chrome may have generated more PDF pages than HTML pages due to overflow.
    # Best correlation: assume the first N PDF pages correspond to HTML pages
    # if N == len(coords), else fall back to using coords[i].page directly.
    if len(reader.pages) < len(coords):
        print(f"    !! flat PDF has {len(reader.pages)} pages but HTML has "
              f"{len(coords)} — overflow expected, mapping 1:1 to first PDF pages")

    # For each page in coords, find matching PDF page and overlay widgets.
    # We use a "running" PDF page index because HTML page N might span multiple PDF pages.
    pdf_page_idx = 0
    total_added = 0

    for hp_idx, html_page in enumerate(coords):
        pdf_page_idx = min(hp_idx, len(reader.pages) - 1)
        pdf_page = writer.pages[pdf_page_idx]

        # Chrome prints CSS px at a fixed 96 DPI → PDF points at 72 DPI:
        # 1 CSS px = 72/96 = 0.75 pt on BOTH axes. We verified viewport is
        # 816x1056 = exactly letter-sized at 96 dpi, so the constant 0.75
        # scale is what Chrome's print actually applies.
        sx = sy = PX_TO_PT

        # Make sure the page has /Annots array
        if "/Annots" not in pdf_page:
            pdf_page[NameObject("/Annots")] = ArrayObject()
        annots = pdf_page["/Annots"]
        # If it's an indirect ref, resolve
        if isinstance(annots, IndirectObject):
            annots = annots.get_object()

        page_ref = pdf_page.indirect_reference

        for w in html_page["widgets"]:
            name = w["name"]
            wtype = w["type"]
            x_pt = w["x"] * sx
            # PDF coord origin = bottom-left; CSS = top-left. Flip Y.
            y_pt = PAGE_H_PT - (w["y"] + w["h"]) * sy
            ww_pt = w["w"] * sx
            hh_pt = w["h"] * sy

            # Determine field type (PDF FT)
            if wtype == "checkbox":
                ftype = "Btn"
            elif wtype == "select":
                ftype = "Ch"
            elif wtype == "signature":
                ftype = "Sig"
            else:
                ftype = "Tx"  # text, textarea, date all become text fields

            parent_ref = make_parent(name, ftype)
            parent_obj = parent_ref.get_object()

            # Create widget annotation
            widget = DictionaryObject()
            widget[NameObject("/Type")] = NameObject("/Annot")
            widget[NameObject("/Subtype")] = NameObject("/Widget")
            widget[NameObject("/Rect")] = ArrayObject([
                FloatObject(x_pt), FloatObject(y_pt),
                FloatObject(x_pt + ww_pt), FloatObject(y_pt + hh_pt)
            ])
            widget[NameObject("/F")] = NumberObject(4)  # PrintAnnot
            widget[NameObject("/Parent")] = parent_ref
            widget[NameObject("/P")] = page_ref
            # Visual: transparent border, no fill (we already drew the box via HTML/print)
            widget[NameObject("/MK")] = DictionaryObject()
            # Light border for click-target visibility in some readers
            widget[NameObject("/BS")] = DictionaryObject({
                NameObject("/W"): NumberObject(0),
                NameObject("/S"): NameObject("/S"),
            })

            # Type-specific extras
            if ftype == "Ch" and w.get("options"):
                # Embed dropdown options
                opts = ArrayObject([TextStringObject(o) for o in w["options"] if o])
                parent_obj[NameObject("/Opt")] = opts
            if ftype == "Btn":
                # Checkbox: needs /AS = /Off by default, /AP for on/off appearances
                widget[NameObject("/AS")] = NameObject("/Off")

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

    # Write out
    with open(OUT_FINAL_PDF, "wb") as f:
        writer.write(f)
    print(f"    overlaid:    {total_added} widget annotations")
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

# Culver City Surgical — Pain Chart Form 2026 (PI Cases, English)

A modernized 20-page pain chart form for Culver City Surgical Specialists, delivered as:

- **`index.html`** — the source of truth. Responsive, fillable, brand-styled. Open in any browser; deploy to Vercel for the online form.
- **`PAIN-CHART-FORM-2026-PI.pdf`** — the official fillable PDF. Built from `index.html` via Chrome + pypdf overlay. Patient identification fields (Patient Name, Surgeon, MED #, DOB, Date of Procedure) auto-mirror across all pages in **Adobe Acrobat** thanks to proper AcroForm `/Kids` structure.
- **`build_pdf.py`** — the build script. Regenerates the fillable PDF whenever `index.html` changes.

## Architecture (Approach 2 — HTML is the source)

```
index.html ──(Playwright headless Chrome)──► flat_print.pdf
                                            + field_coords.json
                                            ──(pypdf overlay /Kids merge)──►
                                            PAIN-CHART-FORM-2026-PI.pdf
```

The HTML is the single source of truth. Browser "Save as PDF" output and the official fillable PDF are visually identical because both come from the same Chrome renderer. The official PDF adds AcroForm fields on top with proper `/Kids` structure for Adobe-compatible auto-mirror.

## Why `/Kids` matters

Same-name fields (`patient_name`, `surgeon`, etc.) appear on every page. The trick is to register them as **one** AcroForm field with multiple widget annotations (a `/Kids` array), not as N separate fields that happen to share a name. Adobe respects the former and auto-syncs values; the latter only works in Chrome's PDF viewer (which is why the previous ReportLab-generated PDF didn't auto-fill in Adobe).

## Rebuilding the PDF

```bash
pip install playwright pypdf python-docx pymupdf
playwright install chromium
python build_pdf.py
```

Outputs `PAIN-CHART-FORM-2026-PI.pdf` in the repo root.

## Deploying online (Vercel)

This is a static site — no build step needed.

1. Sign in to Vercel
2. **Add New Project** → import `ccs_pain_chart_form_EN` from GitHub
3. Default settings; no framework, no build command
4. Deploy

## Field structure

- **Auto-mirroring fields** (one logical field, N widget locations across pages):
  - `patient_name`, `surgeon`, `med_no`, `dob`, `dop` (header on every page, ~23 widgets each)
  - `procedure` (page 1 source, page 4 mirror)
- **Page-specific fields** use `pN_*` naming (e.g. `p2_attempts`, `p13_tol_comment`).
- **Dropdowns** (`<select>`) used for pain levels (0/10 to 10/10), pregnancy result (Negative/Positive/N/A), post-anesthesia meds.
- **Checkboxes** are real `<input type="checkbox">` — Joint Commission-compliant (blanks allowed, nothing required).

## Pages

| # | Section |
|---|---|
| 1 | Pre-Operative Phone Call |
| 2 | Post-Operative Patient Contact |
| 3 | Patient Information Face Sheet |
| 4 | Surgical / Procedure Consent and Authorization |
| 5 | Patient Consent to Anesthesia |
| 6 | Acknowledgement (Culver City Surgical) |
| 7 | Patient Discharge Instructions |
| 8 | My Medication Record (18 rows) |
| 9 | Insurance Verification Form |
| 10 | Short H&P / Pre-Op & Post-Op Orders / Same Day Op Report |
| 11 | Safe Surgical Checklist (3-column) |
| 12 | Pain Management Pre-Operative Procedure Record |
| 13 | Intra-Operative Procedure Record |
| 14 | Recovery Room Record |
| 15 | Pre-Anesthesia Evaluation |
| 16 | Anesthesia Record |
| 17 | Post-Anesthesia Order Sheet |
| 18 | Operative Case Summary |
| 19 | Patient Rights & Responsibilities (combined; super-large body) |
| 20 | Notice of Privacy Practices (HIPAA) |

## Browser behavior

- Fill the page-1 header → values appear on every subsequent page header automatically (via JS `data-shared` attributes for the live HTML; via AcroForm `/Kids` in the PDF).
- Click **Print / Save PDF** at the bottom of the screen — Chrome's "Save as PDF" produces output that visually matches `PAIN-CHART-FORM-2026-PI.pdf` (same Chrome renderer).
- **Clear Form** wipes every input on every page.

## Assets

- `assets/fonts/` — Fraunces (display) + Inter (body), woff2 format
- `assets/logo/` — Culver City Surgical logo (PNG)

# Culver City Surgical — Pain Chart Form 2026 (PI cases, English)

A modernized, responsive web version of the 21-page Pain Chart Form 2026 (Personal Injury cases). Deploy on Vercel as a static site — `index.html` is the only entry point.

## What's in this repo

| File | Purpose |
|---|---|
| `index.html` | The form — 21 pages, fully fillable, responsive (320px → 4K). Auto-fills Patient Name / Surgeon / MED # / DOB / DOP across every page from the page-1 header. |
| `PAIN-CHART-FORM-2026-PI-modernized.pdf` | True AcroForm PDF version with 669 fillable fields. Same auto-mirror behavior via shared field names. |
| `create_pain_chart_pdf.py` | Python (reportlab + pypdf) script to regenerate the PDF after content changes. |
| `assets/fonts/` | Fraunces + Inter web fonts (CCS brand). |
| `assets/logo/` | Culver City Surgical Specialists logo. |

## Layout

- **Top of every page**: Patient identification header — Patient Name + Date of Birth on row 1; Surgeon + MED # + Date of Procedure on row 2.
  - Page 1 fields are editable (source of truth).
  - Pages 2-21 fields are readonly and mirror page 1 in real time via JS (`data-shared` attributes).
- **Bottom of every page**: Culver City Surgical Specialists logo + clinic name + address (3831 Hughes Ave # 702, Culver City, CA 90232) + phone (310) 837-3834.

## Deployment (Vercel)

This is a static site — no build step required.

1. Sign in to Vercel.
2. **Add New Project** → import `ccs_pain_chart_form_EN` from GitHub.
3. Default settings are fine (no framework, no build command).
4. Deploy.

## Browser behavior

- Fill the page-1 header → values appear on every subsequent page header automatically.
- Click **Print / Save PDF** at the bottom of the screen — Chrome's "Save as PDF" produces output that matches the desktop HTML view.
- **Clear Form** wipes every input on every page.

## Regenerating the fillable PDF

```bash
pip install reportlab pypdf pymupdf
python create_pain_chart_pdf.py
```

The script writes `PAIN-CHART-FORM-2026-PI-modernized.pdf`. The shared field names (`patient_name`, `surgeon`, `med_no`, `dob`, `dop`) tell PDF readers to auto-mirror values across all pages — Adobe Acrobat handles this natively.

## Pages

1. Pre-Operative Phone Call
2. Post-Operative Patient Contact
3. Patient Information Face Sheet
4. Surgical / Procedure Consent and Authorization
5. Patient Consent to Anesthesia
6. Acknowledgement
7. Patient Discharge Instructions
8. My Medication Record
9. Insurance Verification Form
10. Short H&P / Pre-Op & Post-Op Orders / Same Day Op Report
11. Safe Surgical Checklist
12. Pain Management Pre-Operative Procedure Record
13. Intra-Operative Procedure Record
14. Recovery Room Record
15. Pre-Anesthesia Evaluation
16. Anesthesia Record
17. Post-Anesthesia Order Sheet
18. Operative Case Summary
19. Patient Rights
20. Patient Responsibilities & Center Policies
21. Notice of Privacy Practices

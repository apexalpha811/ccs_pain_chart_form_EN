"""
Generate the modernized 21-page fillable Pain Chart Form 2026 PDF.

Uses ReportLab to build a true AcroForm PDF where shared field names
(patient_name, surgeon, med_no, dob, dop) auto-mirror across all pages —
the same behavior as the HTML form's data-shared JS.
"""

import os
import re
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, white, black, Color
from reportlab.lib.units import inch


# ============== BRAND TOKENS (mirror the HTML CSS variables) ==============
PELOROUS = HexColor("#4bbec6")
PELOROUS_DARKER = HexColor("#1e4c4f")
PELOROUS_DARKEST = HexColor("#16393b")
TAN = HexColor("#d4af8a")
TAN_LIGHT = HexColor("#e0c7ad")
SPRING_WOOD = HexColor("#f9f7f4")
NEUTRAL_DARKEST = HexColor("#020304")
NEUTRAL_DARK = HexColor("#4d4e4f")
NEUTRAL = HexColor("#808181")
NEUTRAL_LIGHT = HexColor("#b3b3b3")
BORDER = HexColor("#cccccc")
BORDER_LIGHT = HexColor("#e6e6e6")

# Use Helvetica + Times as system-safe fallbacks for Inter / Fraunces.
# Embedding the woff2 fonts into PDF requires TTF conversion; we keep
# distribution simple and let the brand show through color + layout.
FONT_BODY = "Helvetica"
FONT_BODY_B = "Helvetica-Bold"
FONT_BODY_I = "Helvetica-Oblique"
FONT_DISPLAY = "Times-Bold"
FONT_DISPLAY_I = "Times-BoldItalic"

# ============== PAGE LAYOUT ==============
PAGE_W, PAGE_H = letter             # 612 x 792 pts
M_L = 0.4 * inch
M_R = 0.4 * inch
M_T = 0.4 * inch
M_B = 0.5 * inch
CONTENT_W = PAGE_W - M_L - M_R


# ============== BUILDER ==============
class FormBuilder:
    def __init__(self, output_path, logo_path=None):
        self.c = canvas.Canvas(output_path, pagesize=letter)
        self.c.setTitle("Pain Chart Form 2026 — Culver City Surgical Specialists")
        self.c.setAuthor("Culver City Surgical Specialists")
        self.logo_path = logo_path
        self.page_num = 1
        self.total_pages = 21
        self.y = PAGE_H - M_T
        self._fields_used = set()
        self._page_started = False  # flips True after first new_page; controls flush

    # ---------- low-level drawing ----------
    def _set_color(self, fg):
        self.c.setFillColor(fg)
        self.c.setStrokeColor(fg)

    def _text(self, x, y, text, font=FONT_BODY, size=9, color=NEUTRAL_DARKEST):
        self.c.setFillColor(color)
        self.c.setFont(font, size)
        self.c.drawString(x, y, text)

    def _wrap_text(self, text, max_width, font, size):
        """Manual word-wrap; returns a list of lines."""
        words = text.split()
        if not words:
            return [""]
        lines, line = [], []
        for w in words:
            test = " ".join(line + [w])
            if self.c.stringWidth(test, font, size) > max_width and line:
                lines.append(" ".join(line))
                line = [w]
            else:
                line.append(w)
        if line:
            lines.append(" ".join(line))
        return lines

    def paragraph(self, text, font=FONT_BODY, size=8.5, color=NEUTRAL_DARKEST,
                  line_height=11, indent=0):
        lines = self._wrap_text(text, CONTENT_W - indent, font, size)
        for ln in lines:
            self.check_break(line_height + 2)
            self._text(M_L + indent, self.y - size, ln, font, size, color)
            self.y -= line_height
        self.y -= 2  # tiny gap after paragraph

    # ---------- page management ----------
    def check_break(self, needed):
        # reserve room for the bottom masthead footer (~50pt)
        if self.y - needed < M_B + 55:
            self.draw_page_footer()
            self.c.showPage()
            self.page_num += 1
            self.y = PAGE_H - M_T
            self.draw_page_header(readonly=True)

    def new_page(self, title=None, subtitle=None, page_label=True):
        # If a page has already been started, flush it (with footer) before starting new
        if self._page_started:
            self.draw_page_footer()
            self.c.showPage()
            self.page_num += 1
        self._page_started = True
        self.y = PAGE_H - M_T
        # Page 1 = editable header (source of truth). Pages 2+ = readonly mirror.
        self.draw_page_header(readonly=(self.page_num > 1))
        if page_label:
            self._text(PAGE_W - M_R - 80, self.y - 4,
                       f"Page {self.page_num} of {self.total_pages}",
                       FONT_BODY, 7, NEUTRAL)
        if title:
            self.y -= 14
            self.page_title(title, subtitle=subtitle)

    def draw_page_footer(self):
        """Logo (left) + clinic name + address (right) at the bottom of every page.

        Drawn from absolute Y at M_B+~50 — does NOT use self.y so it always sits at
        the bottom regardless of where content ended.
        """
        bottom_y = M_B
        h = 42
        # Teal divider line above the footer
        line_y = bottom_y + h + 6
        self.c.setStrokeColor(PELOROUS)
        self.c.setLineWidth(1)
        self.c.line(M_L, line_y, PAGE_W - M_R, line_y)
        # Logo (left)
        if self.logo_path and os.path.exists(self.logo_path):
            try:
                self.c.drawImage(self.logo_path, M_L, bottom_y,
                                 width=110, height=h, mask='auto',
                                 preserveAspectRatio=True)
            except Exception:
                pass
        # Clinic info (right-aligned)
        contact = [
            ("Culver City Surgical Specialists", FONT_DISPLAY, 10, PELOROUS_DARKER),
            ("3831 Hughes Ave # 702, Culver City, CA 90232", FONT_BODY, 7.5, NEUTRAL_DARK),
            ("(310) 837-3834", FONT_BODY, 7.5, NEUTRAL_DARK),
        ]
        line_h = 11
        cy = bottom_y + h - 5
        for line, font, size, color in contact:
            self.c.setFillColor(color)
            self.c.setFont(font, size)
            w = self.c.stringWidth(line, font, size)
            self.c.drawString(PAGE_W - M_R - w, cy, line)
            cy -= line_h

    def draw_page_header(self, readonly=False):
        """Patient identification block at the top of every page.

        Row 1: Patient Name | Date of Birth
        Row 2: Surgeon | MED # | Date of Procedure
        Horizontal divider below.

        Same field names across all pages → AcroForm auto-mirrors values.
        Page 1 = editable; pages 2-21 = readonly.
        """
        top = PAGE_H - M_T
        row_h = 14
        label_size = 9
        gap = 8

        # ROW 1: Patient Name (left half) | Date of Birth (right half)
        col_w = (CONTENT_W - gap) / 2
        y1 = top - row_h
        self._header_field(M_L, y1, col_w, "Patient Name:", "patient_name", readonly)
        self._header_field(M_L + col_w + gap, y1, col_w,
                           "Date of Birth:", "dob", readonly)

        # ROW 2: Surgeon | MED # | Date of Procedure (3 equal cols)
        col_w3 = (CONTENT_W - 2 * gap) / 3
        y2 = y1 - row_h - 4
        self._header_field(M_L, y2, col_w3, "Surgeon:", "surgeon", readonly)
        self._header_field(M_L + col_w3 + gap, y2, col_w3,
                           "MED #:", "med_no", readonly)
        self._header_field(M_L + 2 * (col_w3 + gap), y2, col_w3,
                           "Date of Procedure:", "dop", readonly)

        # Horizontal divider line
        div_y = y2 - 4
        self.c.setStrokeColor(NEUTRAL_DARKEST)
        self.c.setLineWidth(0.7)
        self.c.line(M_L, div_y, PAGE_W - M_R, div_y)

        # Update y cursor for content below header
        self.y = div_y - 6

    def _header_field(self, x, y, total_w, label, name, readonly):
        """Draw 'Label: [underlined input]' inline.

        Note: `readonly` is intentionally NOT applied as an AcroForm field flag.
        Shared-name fields in AcroForm have one logical definition; the readonly
        flag applies to all widgets at once, which would lock out the source-of-
        truth widget too. AcroForm's name-based auto-mirror already enforces a
        single value across all widgets, so making all 5 patient ID fields
        editable everywhere is safe — type on any page, mirrors to all.
        """
        label_w = self.c.stringWidth(label, FONT_BODY_B, 9) + 4
        self._text(x, y + 3, label, FONT_BODY_B, 9, NEUTRAL_DARKEST)
        ix = x + label_w
        iw = total_w - label_w
        self.c.acroForm.textfield(
            name=self._unique_name(name),
            tooltip=label.rstrip(":"),
            x=ix, y=y, width=iw, height=12,
            borderStyle='underlined',
            borderColor=NEUTRAL_DARKEST, borderWidth=0.6,
            fillColor=None,
            textColor=NEUTRAL_DARKEST,
            forceBorder=True, fontSize=9,
        )

    # ---------- helpers: titles, sections ----------
    def page_title(self, text, subtitle=None):
        self.check_break(28)
        self._text(M_L, self.y - 12, text, FONT_DISPLAY, 15, PELOROUS_DARKER)
        self.c.setStrokeColor(PELOROUS)
        self.c.setLineWidth(1.2)
        self.c.line(M_L, self.y - 16, PAGE_W - M_R, self.y - 16)
        self.y -= 18
        if subtitle:
            self._text(M_L, self.y - 8, subtitle, FONT_BODY_I, 8.5, TAN)
            self.y -= 12

    def section_title(self, text):
        self.check_break(14)
        self.y -= 4
        self._text(M_L, self.y - 8, text.upper(), FONT_DISPLAY, 8.5, PELOROUS_DARKER)
        self.c.setStrokeColor(BORDER_LIGHT)
        self.c.setLineWidth(0.4)
        self.c.line(M_L, self.y - 11, PAGE_W - M_R, self.y - 11)
        self.y -= 14

    # ---------- helpers: form fields ----------
    def _unique_name(self, name):
        """If a field name is unique to a page, suffix it to avoid acroform errors."""
        if name in self._fields_used:
            # treat as shared — same name, reportlab will merge them into one logical field
            return name
        self._fields_used.add(name)
        return name

    def _draw_labeled_input(self, x, y, w, label, name, readonly=False,
                            footer=False, h=12):
        """Tiny label above a text field."""
        lbl_size = 6 if footer else 6.5
        self._text(x, y + h + 1, label.upper(), FONT_BODY_B, lbl_size, NEUTRAL_DARK)
        fill = HexColor("#f0f0ec") if readonly else SPRING_WOOD
        self.c.acroForm.textfield(
            name=self._unique_name(name),
            tooltip=label,
            x=x, y=y, width=w, height=h,
            borderStyle='solid', borderColor=BORDER, borderWidth=0.5,
            fillColor=fill, textColor=NEUTRAL_DARKEST,
            forceBorder=True, fontSize=8,
        )

    def inline_label_input(self, x, y, label_text, name, width, label_font_size=8,
                           input_h=13, readonly=False, value=None):
        """A 'Label: [input]' pattern on one line; returns x advanced past the input."""
        lbl_w = self.c.stringWidth(label_text, FONT_BODY_B, label_font_size)
        self._text(x, y + 3, label_text, FONT_BODY_B, label_font_size, NEUTRAL_DARKEST)
        ix = x + lbl_w + 4
        iw = width - lbl_w - 4
        fill = HexColor("#f0f0ec") if readonly else SPRING_WOOD
        self.c.acroForm.textfield(
            name=self._unique_name(name),
            tooltip=label_text.replace(":", "").strip(),
            x=ix, y=y, width=iw, height=input_h,
            borderStyle='solid', borderColor=BORDER, borderWidth=0.5,
            fillColor=fill, textColor=NEUTRAL_DARKEST,
            forceBorder=True, fontSize=8,
            value=value or "",
        )
        return ix + iw

    def line_input(self, x, y, w, name, h=13, value=""):
        """A field that looks like writing on a line (underline only)."""
        self.c.acroForm.textfield(
            name=self._unique_name(name),
            tooltip=name,
            x=x, y=y, width=w, height=h,
            borderStyle='underlined', borderColor=NEUTRAL_DARKEST, borderWidth=0.5,
            fillColor=None, textColor=NEUTRAL_DARKEST,
            forceBorder=True, fontSize=8,
            value=value,
        )

    def checkbox(self, x, y, label, name, size=8, indent=10):
        """Inline checkbox + label. Returns x advanced past the label."""
        self.c.acroForm.checkbox(
            name=self._unique_name(name),
            tooltip=label,
            x=x, y=y, size=size,
            borderColor=PELOROUS, fillColor=white,
            textColor=PELOROUS_DARKER,
        )
        lw = self.c.stringWidth(label, FONT_BODY, 8)
        self._text(x + size + 2, y + 1, label, FONT_BODY, 8, NEUTRAL_DARKEST)
        return x + size + 4 + lw + indent

    def chk_row(self, items, indent=0, line_h=12):
        """Row of checkboxes — wraps if too wide.
        items = [(label, name), ...]
        """
        x = M_L + indent
        for label, name in items:
            w = self.c.stringWidth(label, FONT_BODY, 8) + 16
            if x + w > PAGE_W - M_R:
                self.y -= line_h
                self.check_break(line_h)
                x = M_L + indent
            x = self.checkbox(x, self.y - 8, label, name)
        self.y -= line_h

    # ---------- helpers: signatures ----------
    def sig_row(self, items, gap=10):
        """items = [(label, name), ...] — equal-width signatures w/ underline."""
        n = len(items)
        if n == 0:
            return
        self.check_break(32)
        w = (CONTENT_W - gap * (n - 1)) / n
        for i, (label, name) in enumerate(items):
            x = M_L + i * (w + gap)
            self.c.acroForm.textfield(
                name=self._unique_name(name),
                tooltip=label,
                x=x, y=self.y - 16, width=w, height=16,
                borderStyle='underlined', borderColor=NEUTRAL_DARKEST, borderWidth=0.6,
                fillColor=None, textColor=NEUTRAL_DARKEST,
                forceBorder=True, fontSize=9,
            )
            self._text(x + w / 2 - self.c.stringWidth(label, FONT_BODY, 6.5) / 2,
                       self.y - 25, label, FONT_BODY, 6.5, NEUTRAL_DARK)
        self.y -= 32

    # ---------- helpers: table ----------
    def table(self, headers, rows, col_widths=None, h_row=14, h_head=14):
        """Simple table with header row in pelorous darker; cells are fillable text fields.

        rows: list of (n_cols) lists. If a list element is a string starting
              with 'name=', it's used as the field name; otherwise it's static text.
        """
        n = len(headers)
        if col_widths is None:
            col_widths = [CONTENT_W / n] * n

        self.check_break(h_head + len(rows) * h_row + 6)

        # Header
        x = M_L
        self.c.setFillColor(PELOROUS_DARKER)
        self.c.rect(M_L, self.y - h_head, CONTENT_W, h_head, stroke=0, fill=1)
        for i, head in enumerate(headers):
            cw = col_widths[i]
            self._text(x + 3, self.y - h_head + 4, head, FONT_BODY_B, 7, white)
            x += cw
        self.y -= h_head

        # Body
        for r_idx, row in enumerate(rows):
            x = M_L
            for c_idx, cell in enumerate(row):
                cw = col_widths[c_idx]
                # background
                self.c.setFillColor(SPRING_WOOD)
                self.c.setStrokeColor(BORDER)
                self.c.setLineWidth(0.4)
                self.c.rect(x, self.y - h_row, cw, h_row, stroke=1, fill=1)
                if isinstance(cell, dict) and cell.get("field"):
                    self.c.acroForm.textfield(
                        name=self._unique_name(cell["field"]),
                        tooltip=cell.get("tooltip", cell["field"]),
                        x=x + 1, y=self.y - h_row + 1,
                        width=cw - 2, height=h_row - 2,
                        borderStyle='solid', borderColor=SPRING_WOOD, borderWidth=0,
                        fillColor=SPRING_WOOD, textColor=NEUTRAL_DARKEST,
                        forceBorder=False, fontSize=7.5,
                        value=cell.get("value", ""),
                    )
                elif isinstance(cell, dict) and cell.get("checkbox"):
                    self.c.acroForm.checkbox(
                        name=self._unique_name(cell["checkbox"]),
                        tooltip=cell.get("tooltip", cell["checkbox"]),
                        x=x + cw / 2 - 4, y=self.y - h_row / 2 - 3, size=7,
                        borderColor=PELOROUS, fillColor=white,
                    )
                else:
                    # static label
                    self._text(x + 3, self.y - h_row + 3, str(cell),
                               FONT_BODY, 7, NEUTRAL_DARKEST)
                x += cw
            self.y -= h_row
        self.y -= 3

    # ---------- helpers: legal box ----------
    def legal_box(self, paragraphs):
        """A pelorous-bordered light box with one or more paragraphs."""
        # Pre-compute total height
        size, lh = 7.5, 10
        all_lines = []
        for p in paragraphs:
            lines = self._wrap_text(p, CONTENT_W - 16, FONT_BODY, size)
            all_lines.append(lines)
        total_h = sum(len(ls) * lh for ls in all_lines) + 6 * len(paragraphs) + 8

        self.check_break(total_h + 4)
        # Background + left border
        self.c.setFillColor(SPRING_WOOD)
        self.c.setStrokeColor(PELOROUS)
        self.c.setLineWidth(2)
        # left border only — fake it with a fill rect
        self.c.rect(M_L, self.y - total_h, CONTENT_W, total_h, stroke=0, fill=1)
        self.c.setFillColor(PELOROUS)
        self.c.rect(M_L, self.y - total_h, 2.5, total_h, stroke=0, fill=1)

        # Text
        y = self.y - 8
        for lines in all_lines:
            for ln in lines:
                self._text(M_L + 8, y, ln, FONT_BODY, size, NEUTRAL_DARKEST)
                y -= lh
            y -= 6
        self.y -= total_h + 2

    def numbered_list(self, items, indent=12, size=8, line_h=10):
        for i, txt in enumerate(items, 1):
            prefix = f"{i}. "
            lines = self._wrap_text(prefix + txt, CONTENT_W - indent, FONT_BODY, size)
            for j, ln in enumerate(lines):
                self.check_break(line_h + 2)
                self._text(M_L + indent, self.y - size, ln, FONT_BODY, size,
                           NEUTRAL_DARKEST)
                self.y -= line_h
            self.y -= 2

    def bullets(self, items, indent=12, size=8, line_h=10):
        for txt in items:
            lines = self._wrap_text("• " + txt, CONTENT_W - indent, FONT_BODY, size)
            for ln in lines:
                self.check_break(line_h + 2)
                self._text(M_L + indent, self.y - size, ln, FONT_BODY, size,
                           NEUTRAL_DARKEST)
                self.y -= line_h
            self.y -= 2

    def save(self):
        self.draw_page_footer()
        self.c.save()


# ============== PAGE BUILDERS ==============
def build_form(output_pdf, logo_path):
    fb = FormBuilder(output_pdf, logo_path=logo_path)

    # ---------- PAGE 1 ----------
    # Patient ID fields are drawn by draw_page_header() at the top of every page.
    # Page 1's header has editable inputs (source of truth); pages 2-21 are readonly.
    fb.new_page(title="Pre-Operative Phone Call")

    # Inline page-1 specifics
    half = (CONTENT_W - 8) / 2
    fb.inline_label_input(M_L, fb.y - 13, "Patient Phone #:", "p1_patient_phone", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Anesthesia Type:", "p1_anesthesia_type", half)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Procedure:", "p1_procedure", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Procedure Date:", "p1_procedure_date", half)
    fb.y -= 18

    fb.section_title("Ride Home / Aftercare")
    fb._text(M_L, fb.y - 8, "Do you have a ride home / aftercare?", FONT_BODY, 8, NEUTRAL_DARKEST)
    x = M_L + 165
    x = fb.checkbox(x, fb.y - 9, "Yes", "p1_ride_yes")
    x = fb.checkbox(x, fb.y - 9, "No", "p1_ride_no")
    x = fb.checkbox(x, fb.y - 9, "N/A (Local Only)", "p1_ride_na")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Ride Contact Phone #:", "p1_ride_phone", CONTENT_W)
    fb.y -= 18

    fb.section_title("Advance Directive")
    fb._text(M_L, fb.y - 8, "Do you have an Advance Directive?", FONT_BODY, 8, NEUTRAL_DARKEST)
    x = M_L + 180
    x = fb.checkbox(x, fb.y - 9, "YES", "p1_advdir_yes")
    x = fb.checkbox(x, fb.y - 9, "NO", "p1_advdir_no")
    fb.y -= 14
    fb._text(M_L, fb.y - 8, 'If Yes, does it include a "Do Not Resuscitate" Order?',
             FONT_BODY, 8, NEUTRAL_DARKEST)
    x = M_L + 240
    x = fb.checkbox(x, fb.y - 9, "YES", "p1_dnr_yes")
    x = fb.checkbox(x, fb.y - 9, "NO", "p1_dnr_no")
    fb.y -= 14
    fb.paragraph(
        "If you have a DNR order, please note this facility requires consent for "
        "resuscitative measures. Procedures may need to be performed in a hospital "
        "setting if you decline.", size=7.5, color=NEUTRAL_DARK)

    fb.section_title("Patient Rights Acknowledgement")
    fb.paragraph(
        "I have received or been offered information regarding my rights as a "
        "patient, including the grievance process and the facility's advance "
        "directive policy, and understand how to access this information.")

    fb.section_title("Prescriptions")
    fb.paragraph(
        "Bring a list of your current medications, including prescription "
        "medications, over-the-counter medications, vitamins, and supplements, "
        "as well as any medications prescribed for after your procedure, if applicable.")

    fb.section_title("Clothing")
    fb.paragraph(
        "Wear comfortable clothing (e.g., button-up shirt, loose pants, and flat "
        "shoes). Do not wear jewelry, contact lenses, or body piercings. Bring "
        "glasses if needed and a sweater or jacket for comfort.")

    fb.section_title("Contact After Surgery")
    fb.paragraph(
        "You must provide us with a telephone number that you can be reached at "
        "for 24 hours after surgery.")

    fb.section_title("Arrival Time")
    fb.paragraph("It is of the utmost importance that you arrive on time.")
    fb._text(M_L, fb.y - 8, "Arrival Time:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.line_input(M_L + 65, fb.y - 12, 60, "p1_arrival_time")
    x = M_L + 135
    x = fb.checkbox(x, fb.y - 9, "AM", "p1_arrival_am")
    x = fb.checkbox(x, fb.y - 9, "PM", "p1_arrival_pm")
    fb.y -= 16

    fb.section_title("Leave All Valuables at Home")
    fb.paragraph(
        "Including handbags, jewelry, and watch, or leave them with a responsible adult.")

    fb.section_title("Do Not Eat or Drink Anything")
    fb.paragraph(
        "Do not eat or drink 8 hours prior to your procedure if you are undergoing "
        "sedation. Failure to follow instructions may result in cancellation.")

    fb.section_title("Oral Hygiene")
    fb.paragraph(
        "It is fine to brush your teeth, but do not swallow the water. (Local patients exempt.)")

    fb.section_title("Health Screening")
    fb.paragraph(
        "Have you had any of the following in the past 10–14 days: fever, cough, "
        "shortness of breath, vomiting, diarrhea, or known exposure to a contagious illness?")
    x = M_L
    x = fb.checkbox(x, fb.y - 9, "YES", "p1_health_yes")
    x = fb.checkbox(x, fb.y - 9, "NO", "p1_health_no")
    x = fb.checkbox(x, fb.y - 9, "Local Patient", "p1_local_patient")
    fb.y -= 18

    fb.inline_label_input(M_L, fb.y - 13, "Interviewed by:", "p1_interviewed_by", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Date:", "p1_interview_date", half)
    fb.y -= 18

    # ---------- PAGE 2 ----------
    fb.new_page(title="Post-Operative Patient Contact")
    fb.inline_label_input(M_L, fb.y - 13, "Phone call made by:", "p2_call_by", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "# of attempts:", "p2_attempts", half)
    fb.y -= 18
    # Time slots (4 across)
    fb._text(M_L, fb.y - 8, "Times:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    tw = (CONTENT_W - 30 - 24) / 4
    for i in range(4):
        fb.line_input(M_L + 40 + i * (tw + 8), fb.y - 12, tw, f"p2_time{i+1}")
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Patient Phone Number:", "p2_patient_phone", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Date of Call:", "p2_date_call", half)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Procedure(s):", "p2_procedures", CONTENT_W)
    fb.y -= 18

    fb.section_title("Patient Experiencing")
    # Symptom rows w/ Yes/No checkboxes + comments
    symptoms = [
        ("Nausea", "p2_nausea"), ("Fever", "p2_fever"), ("Swelling", "p2_swelling"),
        ("Bleeding", "p2_bleeding"), ("Drainage", "p2_drainage"),
        ("Sore Throat", "p2_throat"), ("Rapid heartbeat", "p2_heart"),
        ("Is patient drinking plenty of fluids?", "p2_fluids"),
        ("Has patient eaten since surgery?", "p2_eaten"),
    ]
    for sym, key in symptoms:
        fb.check_break(14)
        fb._text(M_L, fb.y - 8, sym, FONT_BODY, 8, NEUTRAL_DARKEST)
        fb.checkbox(M_L + 200, fb.y - 9, "Y", f"{key}_y", indent=0)
        fb.checkbox(M_L + 225, fb.y - 9, "N", f"{key}_n", indent=0)
        fb.line_input(M_L + 250, fb.y - 12, CONTENT_W - 250, f"{key}_c")
        fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "If yes, what?", "p2_eaten_what", CONTENT_W)
    fb.y -= 16
    fb.check_break(14)
    fb._text(M_L, fb.y - 8, "Is patient taking pain medication?", FONT_BODY, 8, NEUTRAL_DARKEST)
    fb.checkbox(M_L + 200, fb.y - 9, "Y", "p2_pain_med_y", indent=0)
    fb.checkbox(M_L + 225, fb.y - 9, "N", "p2_pain_med_n", indent=0)
    fb.line_input(M_L + 250, fb.y - 12, CONTENT_W - 250, "p2_pain_med_c")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "If yes, what?", "p2_pain_med_what", CONTENT_W)
    fb.y -= 18

    fb._text(M_L, fb.y - 8, "Effect:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    x = M_L + 40
    x = fb.checkbox(x, fb.y - 9, "Minimal Relief", "p2_effect_minimal")
    x = fb.checkbox(x, fb.y - 9, "Adequate Relief", "p2_effect_adequate")
    x = fb.checkbox(x, fb.y - 9, "No Relief", "p2_effect_none")
    fb.y -= 14
    fb._text(M_L, fb.y - 8, "If no relief, was Physician notified?", FONT_BODY, 8, NEUTRAL_DARKEST)
    x = M_L + 200
    x = fb.checkbox(x, fb.y - 9, "Yes", "p2_md_notify_y")
    x = fb.checkbox(x, fb.y - 9, "No", "p2_md_notify_n")
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Caller's Comments:", "p2_caller_comments", CONTENT_W)

    # ---------- PAGE 3 ----------
    fb.new_page(title="Patient Information Face Sheet")
    fb.inline_label_input(M_L, fb.y - 13, "Patient Name (Last, First, Middle):", "p3_name", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Social Security No.:", "p3_ssn", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Date of Birth:", "p3_dob", half)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Address:", "p3_address", CONTENT_W)
    fb.y -= 16
    third = (CONTENT_W - 16) / 3
    fb.inline_label_input(M_L, fb.y - 13, "City:", "p3_city", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "State:", "p3_state", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Zip:", "p3_zip", third)
    fb.y -= 18
    fb.section_title("Gender")
    x = M_L
    x = fb.checkbox(x, fb.y - 9, "Male", "p3_male")
    x = fb.checkbox(x, fb.y - 9, "Female", "p3_female")
    x = fb.checkbox(x, fb.y - 9, "Other", "p3_other_gender")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Age:", "p3_age", half / 2)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Home Phone:", "p3_home_phone", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Cell Phone:", "p3_cell_phone", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Email:", "p3_email", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Allergies / Sensitivities (drug, Latex, food):",
                          "p3_allergies", CONTENT_W)
    fb.y -= 18

    fb.section_title("Emergency Contact")
    fb.inline_label_input(M_L, fb.y - 13, "Name:", "p3_ec_name", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Phone:", "p3_ec_phone", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Rel:", "p3_ec_rel", third)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Person Taking You Home:", "p3_ride_name", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Phone:", "p3_ride_phone", half)

    # ---------- PAGE 4 ----------
    fb.new_page(title="Surgical / Procedure Consent and Authorization",
                page_label=True)
    fb.inline_label_input(M_L, fb.y - 13, "Patient Name:", "p4_patient_name", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Physician / Surgeon:", "p4_surgeon", half)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Procedure / Operation:", "p4_procedure", CONTENT_W)
    fb.y -= 18

    fb.legal_box([
        "Authorization for Procedure: I authorize the physician named above and such assistants, associates, or designees as may be selected to perform the procedure or operation described above. I understand that during the course of the procedure unforeseen conditions may be discovered that require additional or different procedures than those originally planned. I therefore authorize my physician and assistants to perform such procedures as are necessary and advisable in the exercise of their professional judgment.",
        "Explanation of Procedure, Risks, and Alternatives: My physician has explained to me the nature and purpose of the proposed procedure, the expected benefits, and reasonable alternatives. I understand that surgical procedures involve risks including bleeding, infection, injury to surrounding tissues, adverse reactions, and in rare circumstances serious injury or death. All my questions have been answered.",
        "Consent for Anesthesia: I understand that anesthesia or sedation may be required and may include general, deep sedation, moderate sedation, regional, or local/topical anesthesia. I consent to the administration of anesthesia as deemed appropriate by the anesthesia provider.",
        "Post-Anesthesia Transportation: A responsible adult will accompany me and drive me home following my procedure.",
        "Outpatient Status and Transfer: I understand this facility does not provide overnight inpatient care. If my condition requires services beyond capabilities, I authorize transfer to a hospital.",
        "Advance Directives and Resuscitative Measures: This facility requires all patients undergoing procedures consent to resuscitative measures if medically necessary. Patients with a DNR order are not eligible for procedures at this facility.",
        "Use and Disclosure of Health Information: My protected health information may be used and disclosed for treatment, payment, and healthcare operations per applicable privacy laws.",
        "Patient Acknowledgment: By signing below, I acknowledge that I have read this form, understand the information, have had the opportunity to ask questions, and voluntarily consent to the procedure described above.",
    ])

    fb.sig_row([("Patient / Legal Rep Signature", "p4_patient_sig"),
                ("Printed Name", "p4_printed_name")])
    fb.sig_row([("Relationship (if applicable)", "p4_relationship"),
                ("Date / Time", "p4_date_time")])
    fb.paragraph(
        "Physician Statement: I certify that I have discussed the nature of the "
        "procedure, its risks, benefits, and alternatives with the patient and "
        "have answered all questions.", size=7.5)
    fb.sig_row([("Physician Signature", "p4_physician_sig"),
                ("Date / Time", "p4_physician_date")])
    fb.sig_row([("Witness", "p4_witness_sig"),
                ("Date / Time", "p4_witness_date")])

    # ---------- PAGE 5 ----------
    fb.new_page(title="Patient Consent to Anesthesia")
    fb.section_title("Anesthesia Consent")
    fb.legal_box([
        "I understand that anesthesia or sedation will be used for my procedure, and the type will depend on the procedure and my medical condition.",
        "I understand that anesthesia is a medical service that may reduce pain, awareness, or consciousness during a procedure.",
        "I understand that conditions during the procedure may require changes in the type of anesthesia or monitoring, and I consent to such changes as deemed necessary.",
        "I understand that my anesthesia care may be provided by the anesthesiologist named above or another qualified anesthesia provider.",
        "I understand that no guarantees have been made regarding the anesthesia services or outcomes.",
        "I understand that my airway may be managed with a mask, tube, or other device as needed for safety.",
    ])
    fb.section_title("Types of Anesthesia")
    fb.chk_row([
        ("General Anesthesia (unconscious)", "p5_anes_general"),
        ("Regional (spinal, epidural, extremity)", "p5_anes_regional"),
    ])
    fb.chk_row([
        ("Nerve Block", "p5_anes_nerve"),
        ("Monitored Anesthesia Care", "p5_anes_mac"),
        ("Local / Topical", "p5_anes_local"),
    ])
    fb.section_title("Risks of Anesthesia")
    fb.legal_box([
        "I understand that anesthesia carries risks, including allergic reactions, breathing difficulties, nausea, headache, pain, nerve injury, infection, awareness during anesthesia, and in rare cases serious complications or death.",
        "I have had the opportunity to ask questions about anesthesia and have received satisfactory answers.",
    ])
    fb.sig_row([("Patient's Signature", "p5_patient_sig"),
                ("Time", "p5_patient_time"),
                ("Witness Signature", "p5_witness_sig")])
    fb.sig_row([("Anesthesia Provider's Signature", "p5_anes_sig"),
                ("Time", "p5_anes_time")])

    # ---------- PAGE 6 ----------
    fb.new_page(title="Acknowledgement", )
    fb._text(M_L, fb.y - 8, "Culver City Surgical Specialists", FONT_BODY_I, 9, TAN)
    fb.y -= 14
    fb.paragraph("I have received verbally and in writing:")
    fb.bullets([
        "My Patient Rights",
        "My Responsibilities",
        "Physician Ownership Information",
        "Compliments / Grievance Policy",
        "Advance Directive Policy with Authority to Resuscitate",
    ])
    fb.y -= 6
    fb._text(M_L, fb.y - 8, "I wish to receive a copy of the California Health Care Directive form:",
             FONT_BODY, 8, NEUTRAL_DARKEST)
    x = M_L + 290
    fb.checkbox(x, fb.y - 9, "Yes", "p6_directive_y")
    fb.checkbox(x + 40, fb.y - 9, "No", "p6_directive_n")
    fb.y -= 24
    fb.sig_row([("Signature", "p6_signature"), ("Date", "p6_date")])

    # ---------- PAGE 7 ----------
    fb.new_page(title="Patient Discharge Instructions")
    fb.numbered_list([
        "Do not sign any legal documents or make any important decisions in the next 24 hours.",
        "You may NOT operate any machinery or drive a vehicle for 24 hours after your surgery.",
        "You may NOT drink any alcoholic beverages for 24 hours after your surgery.",
        "You may eat anything you like. Start with something light such as chicken and veggies, soup, light meals.",
        "Rest today; stay off your feet. Resume normal activity in 1–2 days if you feel up to it.",
        "Take medications ONLY as directed. Resume previously prescribed medications at home.",
        "Call your doctor if your temperature reaches 101°F or higher, or if signs of infection appear (redness, swelling, drainage).",
        "We suggest a responsible adult be with you for the rest of the day and during the night.",
        "You may shower / bathe / wash your hair tomorrow. Do not get any bandage / garment wet.",
        "Special instructions: Rest and relax. Apply ice for no longer than 30 minutes at a time. Tylenol for first 2 days, then Advil/Motrin if needed.",
    ], size=7.5, line_h=9)
    fb.y -= 8

    fb._text(M_L, fb.y - 8, "Prescription:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.checkbox(M_L + 70, fb.y - 9, "Yes", "p7_rx_y")
    fb.checkbox(M_L + 110, fb.y - 9, "No", "p7_rx_n")
    fb.line_input(M_L + 145, fb.y - 12, CONTENT_W - 145, "p7_rx_text")
    fb.y -= 18

    fb.inline_label_input(M_L, fb.y - 13, "Follow-up appt. date:", "p7_followup_date", half)
    fb.checkbox(M_L + half + 8, fb.y - 9, "Contact office for confirmation", "p7_contact_office")
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Doctor:", "p7_doctor", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Phone:", "p7_doctor_phone", half)
    fb.y -= 18

    fb.paragraph(
        "If you experience excessive bleeding, persistent nausea/vomiting, unusual "
        "pain, swelling, or fever, call your physician. If unable to reach your "
        "physician, go to the nearest hospital emergency room.", size=7.5)

    fb.sig_row([("Patient Signature", "p7_patient_sig"),
                ("Witness Signature", "p7_witness_sig"),
                ("Date", "p7_date"), ("Time", "p7_time")])

    # ---------- PAGE 8 ----------
    fb.new_page(title="My Medication Record",
                subtitle="Mi Registro de Medicamentos")
    fb.inline_label_input(M_L, fb.y - 13, "Allergies / Alergias:", "p8_allergies", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Materials, Latex / Materiales:", "p8_materials", CONTENT_W)
    fb.y -= 18
    fb.paragraph(
        "List any prescription medications, sample medications, herbal remedies, "
        "vitamins, OTC drugs, vaccines, or any FDA-designated drug.", size=7.5)
    fb.inline_label_input(M_L, fb.y - 13, "Preferred Pharmacy:", "p8_pharm_name", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Phone #:", "p8_pharm_phone", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Address or Cross Street:", "p8_pharm_addr", CONTENT_W)
    fb.y -= 18

    # Medication table - 7 rows, 7 cols
    fb.section_title("Current Medications")
    cw = CONTENT_W / 7
    medication_rows = []
    for i in range(1, 8):
        medication_rows.append([
            {"field": f"p8_m{i}_name"},
            {"field": f"p8_m{i}_for"},
            {"field": f"p8_m{i}_dose"},
            {"field": f"p8_m{i}_freq"},
            {"field": f"p8_m{i}_md"},
            {"field": f"p8_m{i}_disc"},
            {"field": f"p8_m{i}_resume"},
        ])
    fb.table(
        ["Medication", "What For?", "Dose", "How Often", "Prescribed By (Phone)",
         "Disc. Date", "Resume Date"],
        medication_rows,
        col_widths=[cw, cw, cw * 0.7, cw, cw * 1.3, cw, cw],
        h_row=18,
    )
    fb.y -= 4
    fb.sig_row([("Patient Signature", "p8_patient_sig"),
                ("Reviewed By", "p8_reviewed_by")])
    fb.checkbox(M_L, fb.y - 6, "Copy given to Patient", "p8_copy_patient")

    # ---------- PAGE 9 ----------
    fb.new_page(title="Insurance Verification Form",
                subtitle="Attorney / Workers Comp Info")
    fb.inline_label_input(M_L, fb.y - 13, "Type:", "p9_type", half, value="PI Lien")
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Tel:", "p9_tel", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Fax:", "p9_fax", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Email:", "p9_email", third)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Case Manager Name:", "p9_case_mgr", CONTENT_W)
    fb.y -= 18

    fb.section_title("If Work Comp")
    fb.inline_label_input(M_L, fb.y - 13, "Date of Injury:", "p9_wc_date", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Claim Number:", "p9_wc_claim", half)
    fb.y -= 18

    fb.section_title("Personal Injury")
    fb.inline_label_input(M_L, fb.y - 13, "Date of Injury:", "p9_pi_date", half)
    fb.y -= 18

    fb.section_title("Billing Information")
    fb.inline_label_input(M_L, fb.y - 13, "Billing Address:", "p9_bill_addr", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "City:", "p9_bill_city", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "State:", "p9_bill_state", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Zip:", "p9_bill_zip", third)
    fb.y -= 18

    fb.section_title("Surgical Information")
    fb.inline_label_input(M_L, fb.y - 13, "Dx:", "p9_dx", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "CPT codes:", "p9_cpt", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Surgery Scheduled Date:", "p9_surg_date", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Surgeon:", "surgeon", half, readonly=True)
    fb.y -= 18

    fb.section_title("Anesthesiologist, Tech, Nurses")
    # Pattern: [input] , MD     [input] , RN  ... etc
    label_suffixes = [(", MD", "p9_md_name"), (", RN", "p9_rn1_name"),
                      (", RN", "p9_rn2_name"), (", ST", "p9_st_name")]
    for suffix, fname in label_suffixes:
        fb.check_break(14)
        fb.line_input(M_L, fb.y - 12, CONTENT_W - 40, fname)
        fb._text(M_L + CONTENT_W - 36, fb.y - 9, suffix, FONT_BODY_B, 9, NEUTRAL_DARKEST)
        fb.y -= 14
    fb.y -= 4
    fb.inline_label_input(M_L, fb.y - 13, "Your Name:", "p9_your_name", CONTENT_W)

    # ---------- PAGE 10 ----------
    fb.new_page(title="Short H&P / Pre-Op & Post-Op Orders / Same Day Op Report")
    fb.section_title("Patient Complaint")
    for i in range(1, 3):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p10_complaint_{i}")
        fb.y -= 16

    fb.section_title("Vital Signs")
    fb.inline_label_input(M_L, fb.y - 13, "Temp:", "p10_temp", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "P:", "p10_pulse", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "R:", "p10_resp", third)
    fb.y -= 18

    fb.section_title("History & Physical Notes")
    for i in range(1, 6):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p10_hp_{i}")
        fb.y -= 14

    fb.section_title("Same Day Short Operative Report")
    fb.inline_label_input(M_L, fb.y - 13, "Procedure:", "p10_op_procedure_1", CONTENT_W)
    fb.y -= 14
    fb.line_input(M_L, fb.y - 12, CONTENT_W, "p10_op_procedure_2")
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Pre-Op Diagnosis:", "p10_op_preop_dx", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Post-Op Diagnosis:", "p10_op_postop_dx", half)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Universal Protocol Followed:", "p10_universal_protocol", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Estimated Blood Loss:", "p10_ebl", half)
    fb.y -= 18

    fb.section_title("Surgeon Post-Op Orders")
    fb.paragraph("Discharge Patient when discharge criteria is met:", size=7.5)
    fb.chk_row([("To PACU", "p10_to_pacu"),
                ("Clear Liquids — Advance as Tolerated", "p10_clear_liquids")])
    fb.chk_row([("D/C to Home once criteria met", "p10_dc_home"),
                ("Avoid NSAIDs for 3 days", "p10_avoid_nsaids")])
    fb.sig_row([("Surgeon's Signature", "p10_surgeon_sig"),
                ("Time", "p10_surgeon_time")])
    fb.sig_row([("Nurse Initials", "p10_nurse_initials"),
                ("Time", "p10_nurse_time")])

    # ---------- PAGE 11 ----------
    fb.new_page(title="Safe Surgical Checklist")
    fb.inline_label_input(M_L, fb.y - 13, "Patient Name:", "patient_name", third, readonly=True)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Birthdate:", "dob", third, readonly=True)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Date:", "p11_date", third)
    fb.y -= 18

    # 3-column layout — we'll process all three vertically since reportlab doesn't have CSS columns
    fb.section_title("1 — Before Induction of Anesthesia")
    fb.paragraph("(with at least nurse and anesthetist)", size=7, color=NEUTRAL)
    for label, key in [
        ("Patient confirmed identity, language, site, procedure, and consent", "p11_a_identity"),
        ("Surgical consent signed by Surgeon", "p11_a_consent"),
        ("H & P present", "p11_a_hp"),
        ("Pre-Anesthesia assessment completed", "p11_a_preanes"),
        ("Site marked?", "p11_a_site_marked"),
        ("Anesthesia machine checked?", "p11_a_machine"),
        ("Medication Record reviewed", "p11_a_med_rec"),
        ("Pulse oximeter on patient and functioning", "p11_a_pulse_ox"),
    ]:
        fb.check_break(12)
        fb.checkbox(M_L, fb.y - 8, label, key)
        fb.y -= 12
    fb._text(M_L, fb.y - 8, "Does patient have a known allergy?", FONT_BODY, 8, NEUTRAL_DARKEST)
    fb.checkbox(M_L + 195, fb.y - 9, "Yes", "p11_a_allergy_y")
    fb.checkbox(M_L + 230, fb.y - 9, "No", "p11_a_allergy_n")
    fb.y -= 14
    fb._text(M_L, fb.y - 8, "Difficult airway or aspiration risk?", FONT_BODY, 8, NEUTRAL_DARKEST)
    fb.y -= 12
    fb.checkbox(M_L + 12, fb.y - 8, "No", "p11_a_airway_no")
    fb.y -= 12
    fb.checkbox(M_L + 12, fb.y - 8, "Yes, and equipment/assistance available", "p11_a_airway_yes")
    fb.y -= 16

    fb.section_title("2 — Before Skin Incision")
    fb.paragraph("(with nurse, anesthetist, and surgeon)", size=7, color=NEUTRAL)
    for label, key in [
        ("Special equipment, devices, implants present", "p11_b_equipment"),
        ("Diagnostic / radiologic test results present", "p11_b_diagnostic"),
        ("Antibiotic prophylaxis given within guidelines", "p11_b_antibiotic"),
        ("Universal Protocol / Time Out taken (correct pt, site, procedure, position)", "p11_b_universal"),
        ("Sterilization / High-Level disinfection indicator results confirmed", "p11_b_sterilization"),
        ("Relevant images labeled and displayed", "p11_b_images"),
    ]:
        fb.check_break(12)
        fb.checkbox(M_L, fb.y - 8, label, key)
        fb.y -= 12
    fb._text(M_L, fb.y - 8, "Time Out:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.line_input(M_L + 50, fb.y - 12, 60, "p11_b_timeout")
    fb.checkbox(M_L + 115, fb.y - 9, "AM", "p11_b_timeout_am")
    fb.checkbox(M_L + 145, fb.y - 9, "PM", "p11_b_timeout_pm")
    fb.y -= 16
    fb._text(M_L, fb.y - 8, "Surgical Fire Risk:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.checkbox(M_L + 100, fb.y - 9, "YES", "p11_b_fire_yes")
    fb.checkbox(M_L + 135, fb.y - 9, "NO", "p11_b_fire_no")
    fb.y -= 14
    x = M_L
    x = fb.checkbox(x, fb.y - 8, "O2", "p11_b_o2")
    x = fb.checkbox(x, fb.y - 8, "Bovie", "p11_b_bovie")
    x = fb.checkbox(x, fb.y - 8, "Chloraprep / Alcohol", "p11_b_chloraprep")
    fb.y -= 16
    fb._text(M_L, fb.y - 8, "Surgical Tray Name / Packs Used:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.y -= 12
    fb.line_input(M_L + 12, fb.y - 12, CONTENT_W - 24, "p11_b_tray_1")
    fb.y -= 14
    fb.line_input(M_L + 12, fb.y - 12, CONTENT_W - 24, "p11_b_tray_2")
    fb.y -= 16

    fb.section_title("3 — Before Patient Leaves OR")
    fb.paragraph("(Circulator verbally confirms — with nurse, anesthetist, and surgeon)",
                 size=7, color=NEUTRAL)
    for label, key in [
        ("Name of procedure", "p11_c_procedure_name"),
        ("Correct instrument, sponge, and needle counts", "p11_c_counts"),
        ("Specimens identified and labeled in presence of patient", "p11_c_specimens"),
        ("Any equipment problems to be addressed?", "p11_c_equipment_issue"),
    ]:
        fb.check_break(12)
        fb.checkbox(M_L, fb.y - 8, label, key)
        fb.y -= 12
    fb.inline_label_input(M_L, fb.y - 13, "Equipment notes:", "p11_c_equipment_notes", CONTENT_W)
    fb.y -= 16
    fb._text(M_L, fb.y - 8, "Time Out Anesthesia Block:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.line_input(M_L + 145, fb.y - 12, 60, "p11_c_block_time")
    fb.checkbox(M_L + 210, fb.y - 9, "AM", "p11_c_block_am")
    fb.checkbox(M_L + 240, fb.y - 9, "PM", "p11_c_block_pm")
    fb.y -= 16
    fb._text(M_L, fb.y - 8, "Load Number #:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.y -= 12
    fb.line_input(M_L + 12, fb.y - 12, CONTENT_W - 24, "p11_c_load_1")
    fb.y -= 14
    fb.line_input(M_L + 12, fb.y - 12, CONTENT_W - 24, "p11_c_load_2")
    fb.y -= 16

    fb.sig_row([("Nurse's Signature", "p11_nurse_sig"),
                ("Anesthesiologist Signature", "p11_anes_sig")])

    # ---------- PAGES 12-21 (similar density - condensed bodies) ----------
    # ---------- PAGE 12 ----------
    fb.new_page(title="Pain Management Pre-Operative Procedure Record")
    fb.inline_label_input(M_L, fb.y - 13, "Pre-Procedure:", "p12_preproc", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Admit Time:", "p12_admit_time", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Height:", "p12_height", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Weight:", "p12_weight", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Allergies:", "p12_allergies", third)
    fb.y -= 18

    fb.section_title("Patient Identification")
    fb.chk_row([("Verbal", "p12_id_verbal"), ("Chart", "p12_id_chart"), ("ID Band", "p12_id_band")])
    fb.section_title("Consciousness")
    fb.chk_row([("Alert / oriented", "p12_cons_alert"),
                ("Confused / agitated", "p12_cons_confused")])
    fb.inline_label_input(M_L, fb.y - 13, "Other:", "p12_cons_other_text", CONTENT_W)
    fb.y -= 18
    fb.section_title("Color")
    fb.chk_row([("Normal", "p12_color_normal"), ("Pale", "p12_color_pale"),
                ("Dusky", "p12_color_dusky"), ("Blotchy", "p12_color_blotchy"),
                ("Jaundiced", "p12_color_jaundiced")])
    fb.inline_label_input(M_L, fb.y - 13, "Other:", "p12_color_other_text", CONTENT_W)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Pre-Op Pain Level (0–10):", "p12_pain", half)
    fb.y -= 18
    fb.section_title("Respiration")
    fb.chk_row([("Able to deep breath", "p12_resp_deep"),
                ("Shallow / limited", "p12_resp_shallow"),
                ("Dyspnea", "p12_resp_dyspnea")])
    fb.inline_label_input(M_L, fb.y - 13, "Consent and site confirmed:", "p12_consent_site", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Patient verbalized understanding:", "p12_verbalized", CONTENT_W)
    fb.y -= 18
    fb.section_title("Physical Limitations")
    fb.chk_row([("None", "p12_lim_none"), ("Visual", "p12_lim_visual"),
                ("Mobility", "p12_lim_mobility"), ("Auditory", "p12_lim_auditory"),
                ("Learning", "p12_lim_learning")])
    fb.inline_label_input(M_L, fb.y - 13, "Barrier:", "p12_barrier", CONTENT_W)
    fb.y -= 18
    fb.section_title("Vital Signs")
    cw5 = (CONTENT_W - 32) / 5
    fb.inline_label_input(M_L, fb.y - 13, "BP:", "p12_bp", cw5)
    fb.inline_label_input(M_L + cw5 + 8, fb.y - 13, "HR:", "p12_hr", cw5)
    fb.inline_label_input(M_L + 2 * (cw5 + 8), fb.y - 13, "R:", "p12_r", cw5)
    fb.inline_label_input(M_L + 3 * (cw5 + 8), fb.y - 13, "T:", "p12_t", cw5)
    fb.inline_label_input(M_L + 4 * (cw5 + 8), fb.y - 13, "O2 %:", "p12_o2", cw5)
    fb.y -= 18

    fb._text(M_L, fb.y - 8, "Pregnancy test:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    x = M_L + 100
    x = fb.checkbox(x, fb.y - 9, "Positive", "p12_preg_pos")
    x = fb.checkbox(x, fb.y - 9, "Negative", "p12_preg_neg")
    x = fb.checkbox(x, fb.y - 9, "N/A", "p12_preg_na")
    fb.y -= 14
    fb.checkbox(M_L, fb.y - 8, "Universal Protocol Followed: Operative site marked",
                "p12_universal_protocol")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Surgical History:", "p12_surg_hx", CONTENT_W - 110)
    fb.checkbox(M_L + CONTENT_W - 105, fb.y - 4, "No Previous Surgeries", "p12_no_prev_surg")
    fb.y -= 18
    fb.sig_row([("Nurse Name", "p12_nurse_name"),
                ("Signature", "p12_nurse_sig"),
                ("Time", "p12_nurse_time")])

    # ---------- PAGE 13 ----------
    fb.new_page(title="Intra-Operative Procedure Record")
    fb._text(M_L, fb.y - 8, "Procedure:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.y -= 14
    fb.line_input(M_L, fb.y - 12, CONTENT_W, "p13_procedure_1")
    fb.y -= 14
    fb.line_input(M_L, fb.y - 12, CONTENT_W, "p13_procedure_2")
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Time Out:", "p13_timeout", half)
    fb.y -= 18

    fb.section_title("Procedure Type")
    fb.chk_row([("Caudal Epidural", "p13_caudal_epi"),
                ("Facet Injection", "p13_facet"),
                ("Lumbar Sympathetic Block", "p13_lumbar_symp"),
                ("Stellate Ganglion Block", "p13_stellate")])
    fb._text(M_L, fb.y - 8, "Epidural Steroid Injection:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.checkbox(M_L + 145, fb.y - 9, "ESI", "p13_esi")
    x = M_L + 180
    x = fb.checkbox(x, fb.y - 9, "Caudal", "p13_esi_caudal")
    x = fb.checkbox(x, fb.y - 9, "Cervical", "p13_esi_cervical")
    x = fb.checkbox(x, fb.y - 9, "Lumbar", "p13_esi_lumbar")
    x = fb.checkbox(x, fb.y - 9, "Thoracic", "p13_esi_thoracic")
    fb.y -= 14
    fb.checkbox(M_L, fb.y - 8, "Injection Greater Occipital Nerve", "p13_occipital")
    fb.inline_label_input(M_L + 200, fb.y - 13, "Comments:", "p13_occipital_comments", CONTENT_W - 200)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Other:", "p13_other_text", CONTENT_W)
    fb.y -= 18

    fb.section_title("Position")
    fb.chk_row([("Fluoroscopy table", "p13_pos_fluoro"),
                ("Lateral Right", "p13_pos_lat_r"),
                ("Lateral Left", "p13_pos_lat_l"),
                ("Prone", "p13_pos_prone"),
                ("Supine", "p13_pos_supine")])
    fb.section_title("Pillow Supports")
    fb.chk_row([("Cervical", "p13_pillow_cervical"),
                ("Lumbar", "p13_pillow_lumbar"),
                ("Head-rest (donut)", "p13_pillow_headrest")])
    fb.inline_label_input(M_L, fb.y - 13, "Other:", "p13_pillow_other_text", CONTENT_W)
    fb.y -= 18

    fb.section_title("Medications")
    fb.chk_row([("Celestone", "p13_med_celestone"),
                ("Omnipaque", "p13_med_omnipaque"),
                ("Lidocaine 1%", "p13_med_lido"),
                ("Marcaine 0.25%", "p13_med_marcaine"),
                ("Kenelog", "p13_med_kenelog")])
    fb.inline_label_input(M_L, fb.y - 13, "Needle:", "p13_needle", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Dexamethasone:", "p13_med_dex_text", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "PRP:", "p13_prp", CONTENT_W)
    fb.y -= 18

    fb.section_title("Safety Precautions")
    fb.chk_row([("Goggles", "p13_goggles"),
                ("Lead Aprons", "p13_lead"),
                ("Sign on door", "p13_sign"),
                ("Universal Protocol — Time Out Taken", "p13_universal"),
                ("All supplies present", "p13_supplies"),
                ("Skin prep allowed to dry", "p13_skin_dry")])

    fb.section_title("Post Procedure Status")
    fb._text(M_L, fb.y - 8, "Tolerated:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    x = M_L + 70
    x = fb.checkbox(x, fb.y - 9, "Well", "p13_tol_well")
    x = fb.checkbox(x, fb.y - 9, "Fair", "p13_tol_fair")
    x = fb.checkbox(x, fb.y - 9, "Poor", "p13_tol_poor")
    fb.line_input(x + 4, fb.y - 12, CONTENT_W - (x + 4 - M_L) - 60, "p13_tol_comment")
    fb._text(x + CONTENT_W - (x + 4 - M_L) - 60 + 6, fb.y - 9, "Pain:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.line_input(PAGE_W - M_R - 30, fb.y - 12, 30, "p13_pain_level")
    fb.y -= 16
    fb._text(M_L, fb.y - 8, "Transferred to PACU:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.checkbox(M_L + 130, fb.y - 9, "per gurney with rails up", "p13_pacu_gurney")
    fb.checkbox(M_L + 295, fb.y - 9, "ambulatory with assistance", "p13_pacu_ambulatory")
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Handoff report to:", "p13_handoff", CONTENT_W)
    fb.y -= 18

    fb.inline_label_input(M_L, fb.y - 13, "Anesthetist Name:", "p13_anesthetist", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Surgeon Name:", "p13_surgeon_name", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Time to OR:", "p13_time_or", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Anes Start:", "p13_anes_start", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Surg Start:", "p13_surg_start", third)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "OR Room #:", "p13_or_room", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Anes End:", "p13_anes_end", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Surg End:", "p13_surg_end", third)
    fb.y -= 18
    fb.sig_row([("Print Name", "p13_print_name"),
                ("Signature", "p13_signature"),
                ("Time", "p13_time")])

    # ---------- PAGE 14 ----------
    fb.new_page(title="Recovery Room Record")
    fb.inline_label_input(M_L, fb.y - 13, "Time Admitted:", "p14_time_admitted", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Handoff By:", "p14_handoff_by", half)
    fb.y -= 16
    fb.section_title("Admit Condition")
    cw5b = (CONTENT_W - 32) / 5
    fb.inline_label_input(M_L, fb.y - 13, "O2 Sat:", "p14_admit_o2", cw5b)
    fb.inline_label_input(M_L + cw5b + 8, fb.y - 13, "Temp:", "p14_admit_temp", cw5b)
    fb.inline_label_input(M_L + 2 * (cw5b + 8), fb.y - 13, "BP:", "p14_admit_bp", cw5b)
    fb.inline_label_input(M_L + 3 * (cw5b + 8), fb.y - 13, "P:", "p14_admit_p", cw5b)
    fb.inline_label_input(M_L + 4 * (cw5b + 8), fb.y - 13, "R:", "p14_admit_r", cw5b)
    fb.y -= 18

    fb.section_title("Aldrete Evaluation Score")
    fb.table(
        ["Category", "In", "30 min", "1 hr", "Out"],
        [
            ["Activity", {"field": "p14_act_in"}, {"field": "p14_act_30"},
             {"field": "p14_act_1h"}, {"field": "p14_act_out"}],
            ["Respiration", {"field": "p14_resp_in"}, {"field": "p14_resp_30"},
             {"field": "p14_resp_1h"}, {"field": "p14_resp_out"}],
            ["Circulation", {"field": "p14_circ_in"}, {"field": "p14_circ_30"},
             {"field": "p14_circ_1h"}, {"field": "p14_circ_out"}],
            ["Consciousness", {"field": "p14_cons_in"}, {"field": "p14_cons_30"},
             {"field": "p14_cons_1h"}, {"field": "p14_cons_out"}],
            ["O2 Saturation", {"field": "p14_o2_in"}, {"field": "p14_o2_30"},
             {"field": "p14_o2_1h"}, {"field": "p14_o2_out"}],
            ["Total Score", {"field": "p14_total_in"}, {"field": "p14_total_30"},
             {"field": "p14_total_1h"}, {"field": "p14_total_out"}],
            ["Pain Level (0-10)", {"field": "p14_pain_in"}, {"field": "p14_pain_30"},
             {"field": "p14_pain_1h"}, {"field": "p14_pain_out"}],
        ],
        col_widths=[CONTENT_W * 0.28] + [CONTENT_W * 0.18] * 4,
        h_row=15,
    )
    fb.paragraph("Policy: Score must be 8–10 to discharge.", size=7, color=NEUTRAL)

    fb.section_title("Initial Assessment")
    fb.inline_label_input(M_L, fb.y - 13, "O2 Time:", "p14_o2_time", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Via:", "p14_o2_via", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "@ L/M:", "p14_o2_lm", third)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "O2 D/C Time:", "p14_o2_dc_time", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "% Mist:", "p14_o2_mist", half)
    fb.y -= 18

    fb.section_title("Airway")
    fb.chk_row([("Oral", "p14_airway_oral"), ("Nasal", "p14_airway_nasal")])
    fb.inline_label_input(M_L, fb.y - 13, "Removed @ Time:", "p14_airway_time", half)
    fb.y -= 18

    fb.section_title("Status")
    fb.chk_row([("Pink", "p14_color_pink"), ("Pale", "p14_color_pale"),
                ("Dusky", "p14_color_dusky"), ("Ruddy", "p14_color_ruddy")])
    fb.chk_row([("Dressing Dry/Intact", "p14_dress_dry"),
                ("Drainage", "p14_dress_drainage")])
    fb.chk_row([("IV Healthy", "p14_iv_healthy"),
                ("Infiltrated", "p14_iv_infiltrated"),
                ("Reddened", "p14_iv_reddened")])
    fb.chk_row([("Skin Warm/Dry", "p14_skin_warm"),
                ("Skin Cold/Clammy", "p14_skin_cold")])

    fb.section_title("IV Therapy")
    fb.inline_label_input(M_L, fb.y - 13, "Fluid:", "p14_iv_fluid", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "BTL#:", "p14_iv_btl", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "IV D/C Time:", "p14_iv_dc_time", half)
    fb.checkbox(M_L + half + 8, fb.y - 9, "Site Clear: Yes", "p14_iv_clear_y")
    fb.checkbox(M_L + half + 8 + 100, fb.y - 9, "No**", "p14_iv_clear_n")
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Comment:", "p14_iv_explain", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Urine output:", "p14_urine", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "IV Intake OR (cc):", "p14_iv_or", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "PACU (cc):", "p14_iv_pacu", third)
    fb.y -= 18

    fb.section_title("Intake")
    for i in range(1, 4):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p14_intake_{i}")
        fb.y -= 14
    fb.y -= 4

    fb.section_title("Discharge Criteria")
    fb.chk_row([("Vitals Stable 30 min", "p14_disc_vitals"),
                ("Alert / Oriented", "p14_disc_alert"),
                ("No Dizziness/Vomiting 30 min", "p14_disc_no_dizzy"),
                ("Patient Voided", "p14_disc_voided"),
                ("MD Post-op Orders given", "p14_disc_md_orders"),
                ("Able to Ambulate", "p14_disc_ambulate")])
    fb.sig_row([("Physician Signature", "p14_md_sig"), ("Time", "p14_md_time")])
    fb._text(M_L, fb.y - 8, "Discharged at:", FONT_BODY_B, 8, NEUTRAL_DARKEST)
    fb.line_input(M_L + 80, fb.y - 12, 60, "p14_disc_time")
    fb.checkbox(M_L + 145, fb.y - 9, "AM", "p14_disc_am")
    fb.checkbox(M_L + 175, fb.y - 9, "PM", "p14_disc_pm")
    fb.checkbox(M_L + 205, fb.y - 9, "Ambulatory", "p14_disc_ambulatory")
    fb.checkbox(M_L + 280, fb.y - 9, "Wheelchair", "p14_disc_wheelchair")
    fb.checkbox(M_L + 350, fb.y - 9, "Home", "p14_disc_home")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Via:", "p14_disc_via", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Name of Accompanying Adult:", "p14_accompany_name", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Relationship:", "p14_accompany_rel", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Valuables given to/received by:", "p14_valuables", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Received by:", "p14_received_by", CONTENT_W)
    fb.y -= 18

    fb.section_title("Comments")
    for i in range(1, 4):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p14_comments_{i}")
        fb.y -= 14
    fb.sig_row([("Discharge Nurse Signature", "p14_disc_nurse_sig")])

    # ---------- PAGE 15 ----------
    fb.new_page(title="Pre-Anesthesia Evaluation")
    fb.paragraph("The following may be completed by preoperative nursing personnel:",
                 size=7.5, color=NEUTRAL_DARK)
    fb.inline_label_input(M_L, fb.y - 13, "Proposed Surgical Procedure(s):", "p15_proposed_proc", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Anesthesia Provider:", "p15_anes_provider", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Allergies / Sensitivities:", "p15_allergies", CONTENT_W - 200)
    fb.checkbox(M_L + CONTENT_W - 195, fb.y - 4, "Patient denies allergies", "p15_no_allergies")
    fb.y -= 16
    fb.checkbox(M_L, fb.y - 9, "Patient denies medication use", "p15_no_meds")
    fb.y -= 16

    fb.section_title("Pre-Op Testing")
    fb.chk_row([("No abnormal findings", "p15_no_abnormal"),
                ("No pre-op testing ordered", "p15_no_testing")])
    fb.chk_row([("Labs", "p15_abn_labs"), ("ECG", "p15_abn_ecg"),
                ("Radiology", "p15_abn_rad"), ("Other", "p15_abn_other"),
                ("Reported to surgeon/anes", "p15_abn_reported")])
    fb.inline_label_input(M_L, fb.y - 13, "Blood Glucose:", "p15_glucose", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Low:", "p15_glucose_low", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "High:", "p15_glucose_high", third)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Height:", "p15_height", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Weight:", "p15_weight", third)
    fb.checkbox(M_L + 2 * (third + 8), fb.y - 4, "Smoker Yes", "p15_smoker_y")
    fb.checkbox(M_L + 2 * (third + 8) + 80, fb.y - 4, "No", "p15_smoker_n")
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Other Observations:", "p15_observations", CONTENT_W)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Recorded by:", "p15_recorded_by", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Time:", "p15_recorded_time", half)
    fb.y -= 18

    fb.paragraph("The following MUST be completed by Anesthesia Provider:",
                 size=7.5, color=NEUTRAL_DARK)
    fb.inline_label_input(M_L, fb.y - 13, "Previous Anesthesia / Surgical History:", "p15_prev_anes", CONTENT_W)
    fb.y -= 14
    fb.checkbox(M_L, fb.y - 9, "Patient denies past anesthesia complications", "p15_no_anes_problems")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Relevant Medical History:", "p15_med_hx", CONTENT_W)
    fb.y -= 16

    fb.section_title("Physical Exam")
    fb.checkbox(M_L, fb.y - 9, "Healthy Patient", "p15_healthy")
    fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Dental Assessment:", "p15_dental", half)
    fb.checkbox(M_L + half + 8, fb.y - 4, "Normal airway", "p15_airway_normal")
    fb.line_input(M_L + half + 8 + 90, fb.y - 12, CONTENT_W - half - 90 - 16, "p15_airway_text")
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Cardiac:", "p15_cardiac", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Lungs:", "p15_lungs", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Other:", "p15_other_exam", third)
    fb.y -= 18

    fb.section_title("ASA Status")
    fb.chk_row([("I", "p15_asa_1"), ("II", "p15_asa_2"), ("III (req approval)", "p15_asa_3"),
                ("Other", "p15_asa_other")])

    fb.section_title("Proposed Anesthesia Plan")
    fb.chk_row([("General", "p15_plan_general"), ("MAC", "p15_plan_mac"),
                ("IV Sedation", "p15_plan_iv"), ("Epidural", "p15_plan_epidural"),
                ("Spinal", "p15_plan_spinal"), ("Local Stand By", "p15_plan_local")])
    fb.inline_label_input(M_L, fb.y - 13, "Other:", "p15_plan_other_text", CONTENT_W)
    fb.y -= 18

    fb.section_title("Verification of Informed Consent")
    fb.checkbox(M_L, fb.y - 9, "Anesthesia risks, benefits, alternatives discussed", "p15_risks_discussed")
    fb.y -= 12
    fb.checkbox(M_L, fb.y - 9, "Patient agrees to proceed", "p15_agrees")
    fb.y -= 14
    fb.sig_row([("Signed (Anesthesia Provider)", "p15_anes_sig"), ("Time", "p15_anes_time")])

    fb.section_title("Post-Anesthesia Evaluation")
    fb.chk_row([("Patient Awake", "p15_post_awake"),
                ("Vital signs stable", "p15_post_stable"),
                ("Ready for discharge", "p15_post_discharge")])
    fb.inline_label_input(M_L, fb.y - 13, "Complications:", "p15_complications", CONTENT_W - 100)
    fb.checkbox(M_L + CONTENT_W - 95, fb.y - 4, "None apparent", "p15_no_complications")
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Post Anesthesia Notes:", "p15_post_notes", CONTENT_W)
    fb.y -= 14
    fb.sig_row([("Signed (Anesthesia Provider)", "p15_post_anes_sig"), ("Time", "p15_post_anes_time")])

    # ---------- PAGE 16 ----------
    fb.new_page(title="Anesthesia Record")
    fb.inline_label_input(M_L, fb.y - 13, "Page:", "p16_page_n", 60)
    fb.inline_label_input(M_L + 80, fb.y - 13, "of:", "p16_page_of", 60)
    fb.inline_label_input(M_L + 160, fb.y - 13, "Assistant Surgeon:", "p16_asst_surgeon", CONTENT_W - 240)
    fb.checkbox(M_L + CONTENT_W - 50, fb.y - 4, "None", "p16_no_asst")
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Start:", "p16_start", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Stop:", "p16_stop", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "OR No.:", "p16_or_no", third)
    fb.y -= 14
    fb.checkbox(M_L, fb.y - 9, "Machine Checked", "p16_machine_checked")
    fb.y -= 16

    fb.section_title("Patient Information")
    fb.inline_label_input(M_L, fb.y - 13, "Procedure(s):", "p16_procedures", CONTENT_W)
    fb.y -= 16
    cw4 = (CONTENT_W - 24) / 4
    fb.inline_label_input(M_L, fb.y - 13, "Age:", "p16_age", cw4)
    fb.inline_label_input(M_L + cw4 + 8, fb.y - 13, "Sex:", "p16_sex", cw4)
    fb.inline_label_input(M_L + 2 * (cw4 + 8), fb.y - 13, "Ht:", "p16_ht", cw4)
    fb.inline_label_input(M_L + 3 * (cw4 + 8), fb.y - 13, "Wt:", "p16_wt", cw4)
    fb.y -= 18

    fb.section_title("Monitors & Equipment")
    fb.chk_row([("Pulse Oximeter", "p16_pulse_ox"),
                ("Continuous EKG", "p16_ekg_cont"),
                ("Temp", "p16_temp"),
                ("End Tidal CO2", "p16_etco2"),
                ("NG/OG Tube", "p16_ng_og"),
                ("Foley Catheter", "p16_foley")])

    fb.section_title("Anesthetic Technique")
    fb.chk_row([("General-IV", "p16_gen_iv"), ("General-Inh", "p16_gen_inh"),
                ("Pre-Oxygenation", "p16_gen_preox"),
                ("Spinal", "p16_reg_spinal"), ("Epidural", "p16_reg_epi"),
                ("MAC", "p16_other_mac")])

    fb.section_title("Airway Management")
    fb.chk_row([("Oral", "p16_intub_oral"), ("Nasal", "p16_intub_nasal"),
                ("Direct", "p16_intub_direct"), ("Stylet Used", "p16_intub_stylet"),
                ("Difficult", "p16_difficult")])
    fb.inline_label_input(M_L, fb.y - 13, "Tube & Size:", "p16_tube_size", third)
    fb.inline_label_input(M_L + third + 8, fb.y - 13, "Blade:", "p16_blade", third)
    fb.inline_label_input(M_L + 2 * (third + 8), fb.y - 13, "Secured at (cm):", "p16_secured", third)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Breath Sounds:", "p16_breath_sounds", CONTENT_W)
    fb.y -= 18

    fb.section_title("Patient Safety")
    fb.chk_row([("Pressure points padded", "p16_safe_pressure"),
                ("Safety Belt On", "p16_safe_belt"),
                ("Arms tucked", "p16_safe_arms"),
                ("Eye Ointment", "p16_eye_oint"),
                ("Eye Taped", "p16_eye_taped")])

    fb.section_title("Agents")
    fb.table(
        ["Agent", "T1", "T2", "T3", "T4", "Totals"],
        [
            ["Oxygen (L/min)", {"field": "p16_ag_o2_1"}, {"field": "p16_ag_o2_2"},
             {"field": "p16_ag_o2_3"}, {"field": "p16_ag_o2_4"}, {"field": "p16_ag_o2_t"}],
            ["Propofol (mg)", {"field": "p16_ag_prop_1"}, {"field": "p16_ag_prop_2"},
             {"field": "p16_ag_prop_3"}, {"field": "p16_ag_prop_4"}, {"field": "p16_ag_prop_t"}],
            ["Versed (mg)", {"field": "p16_ag_ver_1"}, {"field": "p16_ag_ver_2"},
             {"field": "p16_ag_ver_3"}, {"field": "p16_ag_ver_4"}, {"field": "p16_ag_ver_t"}],
            ["Fentanyl (mcg)", {"field": "p16_ag_fen_1"}, {"field": "p16_ag_fen_2"},
             {"field": "p16_ag_fen_3"}, {"field": "p16_ag_fen_4"}, {"field": "p16_ag_fen_t"}],
            ["Lidocaine (mg)", {"field": "p16_ag_lid_1"}, {"field": "p16_ag_lid_2"},
             {"field": "p16_ag_lid_3"}, {"field": "p16_ag_lid_4"}, {"field": "p16_ag_lid_t"}],
            ["Ancef (g)", {"field": "p16_ag_anc_1"}, {"field": "p16_ag_anc_2"},
             {"field": "p16_ag_anc_3"}, {"field": "p16_ag_anc_4"}, {"field": "p16_ag_anc_t"}],
        ],
        col_widths=[CONTENT_W * 0.28] + [CONTENT_W * 0.12] * 5,
        h_row=14,
    )

    fb.section_title("Vital Signs")
    fb.table(
        ["Reading", "Baseline", "T1", "T2", "T3", "T4"],
        [
            ["B/P", {"field": "p16_bp_base"}, {"field": "p16_bp_1"}, {"field": "p16_bp_2"},
             {"field": "p16_bp_3"}, {"field": "p16_bp_4"}],
            ["P", {"field": "p16_p_base"}, {"field": "p16_p_1"}, {"field": "p16_p_2"},
             {"field": "p16_p_3"}, {"field": "p16_p_4"}],
            ["R", {"field": "p16_r_base"}, {"field": "p16_r_1"}, {"field": "p16_r_2"},
             {"field": "p16_r_3"}, {"field": "p16_r_4"}],
            ["T", {"field": "p16_t_base"}, {"field": "p16_t_1"}, {"field": "p16_t_2"},
             {"field": "p16_t_3"}, {"field": "p16_t_4"}],
            ["O2 Sat", "", {"field": "p16_o2sat_1"}, {"field": "p16_o2sat_2"},
             {"field": "p16_o2sat_3"}, {"field": "p16_o2sat_4"}],
        ],
        col_widths=[CONTENT_W * 0.20] + [CONTENT_W * 0.16] * 5,
        h_row=14,
    )

    fb.section_title("Intra-Operative Remarks")
    for i in range(1, 4):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p16_remarks_{i}")
        fb.y -= 14

    fb.sig_row([("Anesthesia Provider Print Name", "p16_anes_print"),
                ("Anesthesia Provider Signature", "p16_anes_sig")])

    # ---------- PAGE 17 ----------
    fb.new_page(title="Post-Anesthesia Order Sheet")
    fb.section_title("Routine PACU Orders")
    for label, key in [
        ("Vital signs per PACU Routine", "p17_vitals"),
        ("Routine PACU Monitors: BP, Pulse Ox, ECG, Temp", "p17_monitors"),
        ("Administer Oxygen", "p17_o2"),
        ("via facemask @ 6 L/min", "p17_o2_face"),
        ("via nasal cannula @ 3 L/min", "p17_o2_nasal"),
        ("PRN if SAO2 < 92% @ 6 L/min", "p17_prn"),
        ("Suction nasopharynx PRN", "p17_suction"),
        ("Encourage patient to void", "p17_void"),
        ("DC IV prior to discharge", "p17_dc_iv"),
        ("Warming Blanket", "p17_warming"),
        ("Ancef 1G IV", "p17_ancef"),
        ("Rocephin 1G or 500mg IV", "p17_rocephin"),
        ("Lactated Ringers 1000cc IV", "p17_lr"),
        ("Normal Saline 0.9% 100cc/hr", "p17_ns"),
    ]:
        fb.check_break(12)
        fb.checkbox(M_L, fb.y - 8, label, key)
        fb.y -= 12
    fb.y -= 4

    fb.section_title("Medication for Pain Control")
    fb.paragraph("Pain scale must be 1–10 with no duplication of numbers in the range for each drug.",
                 size=7, color=NEUTRAL)
    for label, key, q, total in [
        ("Demerol 12.5 mg IVP", "p17_demerol", "p17_demerol_q", "p17_demerol_total"),
        ("Dilaudid 0.2 mg IVP", "p17_dilaudid", None, "p17_dilaudid_total"),
        ("Toradol IM/IV", "p17_toradol", None, "p17_toradol_total"),
        ("Fentanyl 25 mcg", "p17_fentanyl", None, "p17_fentanyl_total"),
    ]:
        fb.check_break(14)
        fb.checkbox(M_L, fb.y - 8, label, key)
        fb.inline_label_input(M_L + 200, fb.y - 13, "Total:", total, CONTENT_W - 250)
        fb.y -= 14
    fb.inline_label_input(M_L, fb.y - 13, "Other Pain Control:", "p17_pain_other_1", CONTENT_W)
    fb.y -= 18

    fb.section_title("Medication for Nausea / Vomiting")
    fb.checkbox(M_L, fb.y - 9, "Compazine IV push PRN", "p17_compazine")
    fb.inline_label_input(M_L + 180, fb.y - 13, "mg:", "p17_compazine_mg", 60)
    fb.inline_label_input(M_L + 250, fb.y - 13, "x:", "p17_compazine_x", 60)
    fb.y -= 14
    fb.checkbox(M_L, fb.y - 9, "Zofran (Ondansetron) IV", "p17_zofran")
    fb.inline_label_input(M_L + 180, fb.y - 13, "mg:", "p17_zofran_mg", 60)
    fb.y -= 14
    fb.checkbox(M_L, fb.y - 9, "Droperidol 1.25 mg IVP PRN", "p17_droperidol")
    fb.inline_label_input(M_L + 180, fb.y - 13, "x:", "p17_droperidol_x", 60)
    fb.y -= 18
    fb.inline_label_input(M_L, fb.y - 13, "Additional Orders:", "p17_additional", CONTENT_W)
    fb.y -= 18

    fb.sig_row([("Anesthesiologist Signature, MD", "p17_anes_sig"),
                ("Date / Time", "p17_anes_time")])
    fb.sig_row([("Nurse Signature, RN", "p17_nurse_sig"), ("Time", "p17_nurse_time")])

    # ---------- PAGE 18 ----------
    fb.new_page(title="Operative Case Summary")
    fb.inline_label_input(M_L, fb.y - 13, "Date:", "dop", half, readonly=True)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Case #:", "p18_case_no", half)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Patient Name:", "patient_name", half, readonly=True)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "DOB:", "dob", half, readonly=True)
    fb.y -= 16
    fb.inline_label_input(M_L, fb.y - 13, "Sex:", "p18_sex", half)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "MED #:", "med_no", half, readonly=True)
    fb.y -= 18

    fb.section_title("Pre-Procedure Verification")
    fb.chk_row([("Allergies", "p18_allergies"),
                ("Pregnancy Test", "p18_pregnancy"),
                ("Antibiotics Administered", "p18_antibiotics"),
                ("Consent and H&P signed", "p18_consent_hp")])

    fb.section_title("Procedure")
    for i in range(1, 4):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p18_proc_{i}")
        fb.y -= 14
    fb.y -= 4

    fb.section_title("Diagnosis")
    for i in range(1, 4):
        fb.line_input(M_L, fb.y - 12, CONTENT_W, f"p18_dx_{i}")
        fb.y -= 14
    fb.y -= 6

    fb.inline_label_input(M_L, fb.y - 13, "Surgeon:", "surgeon", half, readonly=True)
    fb.inline_label_input(M_L + half + 8, fb.y - 13, "Surgeon's Phone:", "p18_surgeon_phone", half)

    # ---------- PAGE 19 ----------
    fb.new_page(title="Patient Rights", subtitle="Culver City Surgical Specialists")
    fb.paragraph("Our patients have the right to:", size=8)
    fb.numbered_list([
        "Exercise these rights without regard to sex or cultural, economic, educational or religious background or the source of payment for his/her care.",
        "Receive information from his/her physician about his/her illness, course of treatment and prospects for recovery in terms that he/she can understand.",
        "Receive as much information about any proposed treatment or procedure as he/she may need, in order to give informed consent or to refuse this course of treatment.",
        "Participate actively in decisions regarding his/her medical care. To the extent permitted by law, this includes the right to refuse treatment.",
        "Full consideration of privacy concerning his/her medical care program.",
        "Confidential treatment of all communications and records pertaining to his/her care and stay in the center.",
        "Reasonable responses to any reasonable request he/she may make for service.",
        "Leave the surgery center even against the advice of his/her physician.",
        "Be advised if the surgery center proposes to engage in human experimentation affecting care.",
        "Be informed by his/her physician of the continuing health care requirements following discharge.",
        "Receive information regarding fees and payment schedule.",
        "Examine and receive an explanation of his/her bill regardless of source of payment.",
        "Know which surgery center rules and policies apply to his/her conduct while a patient.",
        "Have all patient rights apply to the person who may have legal responsibility to make decisions regarding medical care on behalf of the patient.",
        "Have the right to refuse care, treatment, and services in accordance with law and regulation.",
        "Have the right to be informed, and when appropriate their families, about the outcomes of care, treatment, and services, including unanticipated outcomes.",
        "Have the right to be free from mental, physical, sexual, and verbal abuse, neglect and exploitation.",
        "All personnel shall observe these patient rights.",
    ], size=7.5, line_h=9)
    fb.paragraph(
        "Our center is dedicated to the provision of quality care. If you feel "
        "you have been treated unfairly, please contact the administrative office at "
        "310-837-3834 or the Joint Commission at 1-800-994-6610.", size=7.5)

    fb.section_title("Acknowledgement")
    fb.paragraph("I have read and understand the Patient Rights as described above.", size=7.5)
    fb.sig_row([("Patient Initials", "p19_initials"),
                ("Date", "p19_date"),
                ("Witness Initials", "p19_witness")])

    # ---------- PAGE 20 ----------
    fb.new_page(title="Patient Responsibilities & Center Policies")
    fb.section_title("Patient Responsibilities")
    fb.numbered_list([
        "Provide accurate and complete information concerning his/her present complaints, past medical history and any medications, including over-the-counter products and dietary supplements, allergies or sensitivities and other matters relating to his/her health.",
        "Inform the center about any living will, medical power of attorney or other directive that could affect the patient's care.",
        "Make it known whether he/she clearly comprehends the course of his/her medical treatment and what is expected of him/her.",
        "Follow the treatment plan established by his/her physician.",
        "His/her actions should he/she refuse treatment or not follow his/her physician's orders.",
        "Accept financial obligations.",
        "Have a responsible adult to transport him/her home from the facility and remain with him/her for 24 hours, if required by his/her provider.",
        "Be respectful and considerate of all the rights of other patients and facility personnel.",
    ], size=7.5, line_h=9)

    fb.section_title("Ownership Information")
    fb.paragraph("Dr. Paul Brody has an ownership interest in this center.", size=7.5)

    fb.section_title("Compliments and/or Complaints")
    fb.paragraph(
        "Dr. Paul Brody serves as the Medical Director. To speak with Dr. Brody, "
        "contact #310-837-3834.", size=7.5)
    fb.paragraph(
        "If you feel you have been treated unfairly, contact the administrative "
        "office at 310-837-3834 — they will direct your compliment-complaint or "
        "observation to the appropriate individual/committee for resolution "
        "within 60 days.", size=7.5)
    fb.paragraph(
        "You can also notify Joint Commission Dept. of Quality Monitoring at "
        "800-994-6610 or visit jointcommission.org.", size=7.5)

    fb.section_title("Advanced Directive Policy")
    fb.paragraph(
        "It is the policy of the center to advise the patient in writing prior to "
        "the day of surgery and to ask the patient if they have an advanced "
        "directive during the preadmission phone call. If the patient has an "
        'advanced directive, we ask if it contains a "DO NOT RESUSCITATE" (DNR) '
        "clause. If yes, they are advised the center does not honor DNR's.", size=7.5)
    fb.paragraph(
        "The patient is advised they will waive the DNR portion when they sign "
        "the consent prior to the procedure. The center will not perform surgery "
        "on patients with advanced directives unless they agree to be resuscitated.",
        size=7.5)
    fb.paragraph(
        "If the patient does not waive the DNR, the procedure will be scheduled "
        "at the hospital.", size=7.5)

    fb.section_title("Acknowledgement")
    fb.paragraph("I have read and understand the Patient Responsibilities and Center "
                 "Policies described above.", size=7.5)
    fb.sig_row([("Patient Initials", "p20_initials"),
                ("Date", "p20_date"),
                ("Witness Initials", "p20_witness")])

    # ---------- PAGE 21 ----------
    fb.new_page(title="Notice of Privacy Practices")
    fb.paragraph(
        "THIS NOTICE DESCRIBES HOW MEDICAL INFORMATION ABOUT YOU MAY BE USED "
        "AND DISCLOSED AND HOW YOU CAN GET ACCESS TO THIS INFORMATION. PLEASE "
        "REVIEW IT CAREFULLY.", font=FONT_BODY_B, size=8)
    fb.paragraph(
        "The Health Insurance Portability and Accountability Act (HIPAA) of "
        "1996 is a federal program that requires all medical records and other "
        "individually identifiable health information used or disclosed by us "
        "in any form be kept properly confidential. This Act, effective "
        "4/13/2003, gives you, the patient, significant rights to understand "
        "and control how your health information is used.", size=7.5)
    fb.paragraph(
        "As required by HIPAA, we may use and disclose your medical records "
        "only for treatment, payment, and health care operations:", size=7.5)
    fb.bullets([
        "Treatment means providing, coordinating, or managing health care and related services. Example: a physical examination.",
        "Payment means activities such as obtaining reimbursement, confirming coverage, billing or collection activities, and utilization review. Example: sending a bill to your insurance company.",
        "Health care operations include business aspects such as quality assessment, auditing, cost-management analysis, and customer service.",
        "We may also create and distribute de-identified health information.",
    ], size=7.5, line_h=9)
    fb.paragraph(
        "We may contact you to provide appointment reminders or information "
        "about treatment alternatives or other health-related benefits and "
        "services. Any other uses and disclosures will be made only with your "
        "written authorization, which you may revoke in writing.", size=7.5)
    fb.paragraph(
        "You have the following rights regarding your protected health "
        "information, which you can exercise by presenting a written request to "
        "the Privacy Officer:", size=7.5)
    fb.bullets([
        "The right to request restrictions on certain uses and disclosures of protected health information.",
        "The right to receive confidential communications by alternative means or at alternative locations.",
        "The right to inspect and copy your protected health information.",
        "The right to amend your protected health information.",
        "The right to receive an accounting of disclosures of protected health information.",
        "The right to obtain a paper copy of this notice from us upon request.",
        "The right to lodge a complaint with the Privacy Officer.",
    ], size=7.5, line_h=9)

    fb.section_title("Acknowledgement")
    fb.paragraph("I acknowledge that I have read and received the Notice of Privacy Practices.", size=7.5)
    fb.sig_row([("Patient Initials", "p21_initials"),
                ("Date", "p21_date"),
                ("Witness Initials", "p21_witness")])

    fb.save()


# ============== ENTRY POINT ==============
if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    output = os.path.join(here, "PAIN-CHART-FORM-2026-PI-modernized.pdf")
    logo = os.path.join(here, "assets", "logo", "culver-city-logo.png")
    build_form(output, logo)
    print(f"Created: {output}")

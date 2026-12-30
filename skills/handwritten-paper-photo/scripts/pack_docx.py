#!/usr/bin/env python3
"""Pack one or more images into a clean A4 image-only .docx (zero text/headers/footers/tables)."""

import argparse
import os

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt


def pack_docx(images, out_path, width_in=7.35, margin_in=0.4):
    if not images:
        raise ValueError("Provide at least one image path.")
    for img in images:
        if not os.path.isfile(img):
            raise FileNotFoundError(f"Image not found: {img}")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.top_margin = Inches(margin_in)
    sec.bottom_margin = Inches(margin_in)
    sec.left_margin = Inches(margin_in)
    sec.right_margin = Inches(margin_in)
    sec.header_distance = Inches(0)
    sec.footer_distance = Inches(0)

    for idx, img in enumerate(images):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        if idx > 0:
            p.paragraph_format.page_break_before = True
        p.add_run().add_picture(img, width=Inches(width_in))

    doc.save(out_path)

    # Verify by reopening
    check = Document(out_path)
    body_txt = "".join(p.text for p in check.paragraphs).strip()
    hdr_txt = "".join(p.text for s in check.sections for p in s.header.paragraphs).strip()
    ftr_txt = "".join(p.text for s in check.sections for p in s.footer.paragraphs).strip()
    assert len(check.inline_shapes) == len(images), (
        f"Expected {len(images)} images, got {len(check.inline_shapes)}"
    )
    assert len(check.paragraphs) == len(images)
    assert len(check.tables) == 0
    assert body_txt == "" and hdr_txt == "" and ftr_txt == ""

    size = os.path.getsize(out_path)
    print(f"Packed: {out_path} | pages={len(images)} | size={size} bytes | text_chars=0 | OK")
    for i, sh in enumerate(check.inline_shapes, start=1):
        print(f"  Page {i}: {sh.width.inches:.2f}\" x {sh.height.inches:.2f}\"")


def main():
    parser = argparse.ArgumentParser(description="Pack images into a clean A4 image-only Word (.docx) file.")
    parser.add_argument("--images", nargs="+", required=True, help="Ordered image paths (one per page).")
    parser.add_argument("--out", required=True, help="Output .docx file path.")
    parser.add_argument("--width", type=float, default=7.35, help="Image width in inches (default: 7.35).")
    parser.add_argument("--margin", type=float, default=0.4, help="Page margin in inches (default: 0.4).")
    args = parser.parse_args()
    pack_docx(args.images, args.out, width_in=args.width, margin_in=args.margin)


if __name__ == "__main__":
    main()

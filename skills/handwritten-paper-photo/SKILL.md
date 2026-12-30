---
name: handwritten-paper-photo
description: >-
  Generate realistic smartphone photographs of handwritten homework, code, math,
  or recursion traces on Vietnamese dotted exam paper ("Trang......") or blank A4
  paper, with authentic ballpoint pen variation, staggered human alignment,
  strikethrough corrections, freehand Stack/diagram drawings, floor-tile shadows,
  and pack the resulting pages into a clean image-only A4 Word (.docx) file.
  Use when the user asks to create handwritten-on-paper photos, convert code or
  step-by-step traces into handwritten pages ("tạo ảnh viết tay", "chép tay ra giấy",
  "ảnh chụp bài làm viết tay", "nhét ảnh vào file docx"), or pack paper photos
  into a submission Word document.
---

# Handwritten Paper Photo Skill

Render multi-page realistic handwritten smartphone photos (`.jpg`) from a JSON
layout spec using local Python (`Pillow` + `numpy`) — guaranteeing 100% verbatim
accuracy for code, formulas, and digits — and optionally pack them into a clean
A4 image-only `.docx`.

## Bundled Assets

- `./scripts/render_handwritten.py`: Multi-page JSON → realistic smartphone JPG renderer.
- `./scripts/pack_docx.py`: Clean image-only A4 `.docx` packer (zero text, headers, footers, or blank pages).
- `./resources/paper_exam_dotted.png`: Pre-cleaned `836×1200` Vietnamese dotted exam paper (`Trang......`, bottom-right icon removed, right edge trimmed, illumination flat-fielded).
- `./resources/paper_exam_meta.json`: Exact measured dotted-line Y coordinates (`lines 1..32`), margins, and `Trang` baseline.
- `./resources/bg_floor_tiles.jpg`: Real cream ceramic floor-tile background photo.
- `./examples/ex17_sample.json`: Verified 2-page reference spec (Python code + recursion trace with `STACK (LIFO)`).

## Workflow

### 1. Author a JSON Layout Spec

Start from [ex17_sample.json](./examples/ex17_sample.json) and adapt the pages and
`elements`.

**Paper & coordinate guardrails (`paper: "exam"`):**
- Working canvas: `1480 × 2124`.
- Dotted lines: `line` numbered `1`–`32` (leave `line: 1` blank; keep main content within `2`–`30`).
- Safe horizontal bounds: `x` from `158` to `1365` (left/right printed dotted ends).
- Set `"trang": "1"`, `"trang": "2"`, etc. to fill handwritten numbers on the printed `Trang......` dots.

**Top-level / per-page options:**
- `paper`: `"exam"` (default), `"blank"` (synthetic unruled A4), or custom image path (optionally `"flat_field": true`).
- `bg`: `"tiles"` (default), `"wood"`, or custom image path.
- `ink`: `"blue"` (default Thiên Long dark blue), `"black"`, `"red"`, or `"#RRGGBB"`.
- Framing: `crop_top_px`, `tilt_deg`, `keystone`, `scale_w`, `max_h`, `offset` (`[dx, dy]`), `lifted_corner` (`"br"` | `"bl"` | `"none"`), `peek_sheet` (`true` adds a dimmer second sheet peeking from underneath).

**Supported `elements` types:**
- `line`: Single-style text on `line` (or `y` on blank paper). Options: `size`, `bold`, `underline`, `double_underline`, `wave_amp`, `dy_bias`, `slope`, `comment` (`{"text": "# (1)", "gap": 85, "size": 37}`).
- `segments`: Inline styled runs `[[text, mode], ...]` where `mode` is `"normal"`, `"bold"`, `"sub"`, `"sup"`, `"strike"` (quick overlapping pen cross-out strokes), `"arrow"` (`->`), or `"darrow"` (`=>`). Optional `underline_indices`, `box`, `box_pad`, `comment`.
- `stack_box`: Freehand open-top U-shaped stack container (`x1`, `x2`, `top_line`, `bottom_line`, `cells` with `line`/`x_off`/`text`/`bold`/`top_pointer`, optional `label`).
- `curved_arrow`: Quadratic Bezier freehand arrow using `p0`, `p1`, `p2` as `[x, line_num, dy_px]` (or `[x, y]`).
- `freehand_line`: Custom freehand line between `p1` and `p2` (useful for division ladders and diagrams).
- `freehand_rect`: Custom freehand rectangle (`x1`, `y1`, `x2`, `y2`, `width`).

### 2. Render Smartphone JPEGs

```powershell
python "C:\Users\LENOVO\.gemini\config\skills\handwritten-paper-photo\scripts\render_handwritten.py" `
  --spec "<path-to-spec.json>" `
  --out-dir "<output-folder>"
```

Optional overrides: `--paper`, `--bg`, `--ink`, `--font <ttf-path>`, `--quality 86`.

### 3. Visual Verification (Mandatory)

Inspect **every** rendered `.jpg` with `read_file`:
- Verify every digit, keyword, symbol, and formula matches the solution with zero typos.
- Confirm baselines sit cleanly on the printed dotted lines (`paper: "exam"`).
- Confirm zero text overflow past `x = 1365`, zero overlapping labels/arrows, and realistic lighting/shadows.
- Fix any layout issue in the JSON spec and re-render before packing.

### 4. Pack into Clean Word `.docx` (When Requested)

```powershell
python "C:\Users\LENOVO\.gemini\config\skills\handwritten-paper-photo\scripts\pack_docx.py" `
  --images "<page1.jpg>" "<page2.jpg>" `
  --out "<output.docx>" `
  --width 7.35 `
  --margin 0.4
```

The script automatically reopens the `.docx` and asserts exact page count,
`inline_shapes == len(images)`, zero tables, and zero text/headers/footers.

## Human-Realism Tips

- **Keep one ink color** per assignment (default `"blue"`) unless the user requests multiple pens.
- **Avoid vertical laser alignment:** stagger `elif`/`return`, step headings, calculation lines, and comments by `±10` to `±20 px`.
- **Add 2–3 natural `"strike"` corrections** per page (realistic slip-ups like a wrong variable name or intermediate digit) with the correction right beside it.
- **Vary framing between pages:** alternate tilt (e.g. `-3.1°` vs `+2.5°`), zoom (`scale_w` `0.855` vs `0.795`), `crop_top_px`, and set `peek_sheet: true` on page 2+.
- **Skip redundant headers** unless the user explicitly asks for Name/MSSV/Title on the handwritten sheets.
- **Use JPEG output** (`quality=86`): looks authentic like a real phone camera and keeps a 2-page `.docx` under `1 MB`.

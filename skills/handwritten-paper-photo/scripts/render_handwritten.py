#!/usr/bin/env python3
"""
Reusable realistic handwritten-paper-photo renderer.
Reads a JSON multi-page spec and renders authentic smartphone JPEG photos of
handwritten notes/code/traces on Vietnamese dotted exam paper, blank A4 paper,
or any custom paper image, composited onto a real floor-tile photo, procedural
wood desk, or any custom background image.
"""

import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_DIR = SKILL_ROOT / "resources"
DEFAULT_EXAM_PAPER = RESOURCES_DIR / "paper_exam_dotted.png"
DEFAULT_EXAM_META = RESOURCES_DIR / "paper_exam_meta.json"
DEFAULT_TILE_BG = RESOURCES_DIR / "bg_floor_tiles.jpg"

DEFAULT_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\Inkfree.ttf",
    r"C:\Windows\Fonts\segoepr.ttf",
    r"C:\Windows\Fonts\LHANDW.TTF",
]

INK_PRESETS = {
    "blue": np.array([10, 30, 112], dtype=np.float32),
    "black": np.array([26, 28, 34], dtype=np.float32),
    "red": np.array([168, 24, 34], dtype=np.float32),
}

CANVAS_W, CANVAS_H = 1350, 1800  # 3:4 portrait smartphone frame


def resolve_font_path(font_arg=None):
    if font_arg and os.path.isfile(font_arg):
        return font_arg
    for candidate in DEFAULT_FONT_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError(
        f"No handwriting font found. Tried: {font_arg or DEFAULT_FONT_CANDIDATES}. "
        "Pass --font <path-to-ttf>."
    )


def parse_ink_rgb(ink_spec):
    if ink_spec is None:
        return INK_PRESETS["blue"]
    key = str(ink_spec).strip().lower()
    if key in INK_PRESETS:
        return INK_PRESETS[key]
    if key.startswith("#") and len(key) == 7:
        return np.array([int(key[1:3], 16), int(key[3:5], 16), int(key[5:7], 16)], dtype=np.float32)
    raise ValueError(f"Unknown ink '{ink_spec}'. Use blue, black, red, or #RRGGBB.")


def make_smooth_noise(h, w, rng, sigma):
    """Smooth Gaussian-filtered random field without requiring scipy."""
    small_h = max(8, int(h / max(1.0, sigma * 0.6)))
    small_w = max(8, int(w / max(1.0, sigma * 0.6)))
    raw = rng.standard_normal((small_h, small_w)).astype(np.float32)
    mn, mx = raw.min(), raw.max()
    u8 = ((raw - mn) / (mx - mn + 1e-6) * 255.0).clip(0, 255).astype(np.uint8)
    img = Image.fromarray(u8, mode="L").resize((w, h), Image.Resampling.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(radius=max(1.5, sigma * 0.35)))
    arr = np.asarray(img, dtype=np.float32)
    return (arr - arr.mean()) / (arr.std() + 1e-6)


def make_blank_a4_paper(w, h, rng):
    """Synthetic blank unruled off-white A4 printer paper matched to indoor lighting."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / w) - 0.5
    ny = (yy / h) - 0.5
    base = np.empty((h, w, 3), dtype=np.float32)
    base[..., 0] = 220.0
    base[..., 1] = 218.0
    base[..., 2] = 214.0

    vert_grad = 5.0 - 12.0 * (yy / h)
    side_grad = -nx * 4.5
    radial = -((nx * 1.0) ** 2 + (ny * 0.9) ** 2) * 5.0
    warm_shift = (0.5 - ny) * 1.5
    wave_low = make_smooth_noise(h, w, rng, sigma=180.0) * 3.2
    wave_mid = make_smooth_noise(h, w, rng, sigma=65.0) * 1.5
    fiber = rng.normal(0.0, 1.6, (h, w)).astype(np.float32)
    fiber_soft = np.asarray(
        Image.fromarray(np.clip(fiber * 12 + 128, 0, 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(radius=0.6)),
        dtype=np.float32,
    )
    fiber_soft = (fiber_soft - 128.0) / 12.0
    fold_y = h * rng.uniform(0.49, 0.52)
    dist = yy - fold_y
    fold = np.exp(-((dist / 16.0) ** 2)) * (-2.2) + np.exp(-(((dist - 10.0) / 16.0) ** 2)) * 1.8

    delta = vert_grad + side_grad + radial + wave_low + wave_mid + fiber_soft + fold
    base[..., 0] += delta + warm_shift
    base[..., 1] += delta + warm_shift * 0.4
    base[..., 2] += delta - warm_shift * 0.6
    return np.clip(base, 0, 255).astype(np.float32)


def load_paper(paper_spec, rng, flat_field=False):
    """Return (paper_rgb_float32, work_w, work_h, meta_or_None)."""
    if paper_spec == "exam":
        with open(DEFAULT_EXAM_META, "r", encoding="utf-8") as f:
            meta = json.load(f)
        w, h = int(meta["work_width"]), int(meta["work_height"])
        with Image.open(DEFAULT_EXAM_PAPER) as im:
            resized = im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        out = np.asarray(resized, dtype=np.float32)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (xx / w) - 0.5
        vert_grad = 4.5 - 11.0 * (yy / h)
        side_grad = -nx * 3.0
        wave_low = make_smooth_noise(h, w, rng, sigma=180.0) * 2.2
        out += (vert_grad + side_grad + wave_low)[..., None]
        return np.clip(out, 0, 255).astype(np.float32), w, h, meta

    if paper_spec == "blank":
        w, h = 1480, 2093
        return make_blank_a4_paper(w, h, rng), w, h, None

    if not os.path.isfile(paper_spec):
        raise FileNotFoundError(f"Paper image not found: {paper_spec}")
    with Image.open(paper_spec) as im:
        im = im.convert("RGB")
        rw, rh = im.size
        w = 1480
        h = int(round(w * (rh / rw)))
        arr = np.asarray(im, dtype=np.float32)
        if flat_field:
            bg_est = im.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(radius=58))
            bg_arr = np.maximum(np.asarray(bg_est, dtype=np.float32), 60.0)
            arr = np.clip((arr / bg_arr) * np.array([224.0, 222.0, 217.0], dtype=np.float32), 0, 255)
        resized = Image.fromarray(arr.astype(np.uint8), "RGB").resize((w, h), Image.Resampling.LANCZOS)
    return np.asarray(resized, dtype=np.float32), w, h, None


def make_wood_desk(w, h, rng):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g_raw = make_smooth_noise(h, max(8, w // 4), rng, sigma=18.0)
    g_img = Image.fromarray(np.clip(g_raw * 36 + 128, 0, 255).astype(np.uint8), "L").resize(
        (w, h), Image.Resampling.BICUBIC
    )
    grain1 = (np.asarray(g_img, dtype=np.float32) - 128.0) / 36.0
    warp = make_smooth_noise(h, w, rng, sigma=140.0) * 18.0
    rings = np.sin((yy + warp) * 0.048) * 0.5 + np.sin((yy + warp * 0.6) * 0.115) * 0.25
    streaks = rng.normal(0.0, 1.0, (max(8, h // 2), max(8, w // 12))).astype(np.float32)
    s_img = Image.fromarray(np.clip(streaks * 35 + 128, 0, 255).astype(np.uint8), "L").resize(
        (w, h), Image.Resampling.BILINEAR
    )
    fine = (np.asarray(s_img, dtype=np.float32) - 128.0) / 35.0
    seam_y1 = int(h * rng.uniform(0.22, 0.30))
    seam_y2 = int(h * rng.uniform(0.70, 0.78))
    seam = np.exp(-(((yy - seam_y1) / 3.0) ** 2)) * (-28.0) + np.exp(-(((yy - seam_y2) / 3.0) ** 2)) * (-28.0)
    nx = (xx / w) - 0.5
    ny = (yy / h) - 0.5
    lamp = -(nx * -0.55 + ny * -0.75) * 26.0 - ((nx * 1.1) ** 2 + (ny * 1.0) ** 2) * 32.0
    v = rings * 7.5 + grain1 * 8.5 + fine * 5.0 + seam + lamp
    desk = np.empty((h, w, 3), dtype=np.float32)
    desk[..., 0] = 145.0 + v * 1.0
    desk[..., 1] = 110.0 + v * 0.82
    desk[..., 2] = 79.0 + v * 0.60
    return np.clip(desk, 0, 255).astype(np.float32)


def load_background(bg_spec, w, h, rng, crop_top_px=10):
    if bg_spec == "wood":
        return make_wood_desk(w, h, rng)
    path = str(DEFAULT_TILE_BG) if bg_spec == "tiles" else bg_spec
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Background image not found: {path}")
    with Image.open(path) as bg:
        bg = bg.convert("RGB")
        bw, bh = bg.size
        target_ratio = h / w
        if bh / bw >= target_ratio:
            crop_h = int(round(bw * target_ratio))
            top = max(0, min(int(crop_top_px), bh - crop_h))
            cropped = bg.crop((0, top, bw, top + crop_h))
        else:
            crop_w = int(round(bh / target_ratio))
            left = max(0, (bw - crop_w) // 2)
            cropped = bg.crop((left, 0, left + crop_w, bh))
        resized = cropped.resize((w, h), Image.Resampling.LANCZOS)
    return np.asarray(resized, dtype=np.float32)


def solve_persp_coeffs(dst_pts, src_pts):
    matrix = []
    for (dx, dy), (sx, sy) in zip(dst_pts, src_pts):
        matrix.append([dx, dy, 1, 0, 0, 0, -sx * dx, -sx * dy])
        matrix.append([0, 0, 0, dx, dy, 1, -sy * dx, -sy * dy])
    a = np.asarray(matrix, dtype=np.float64)
    b = np.asarray(src_pts, dtype=np.float64).reshape(8)
    return tuple(np.linalg.solve(a, b).tolist())


def apply_elastic_warp(rgba_img, rng, sigma=34.0, amp=1.85):
    arr = np.asarray(rgba_img, dtype=np.float32)
    h, w, _ = arr.shape
    dx = make_smooth_noise(h, w, rng, sigma=sigma) * amp
    dy = make_smooth_noise(h, w, rng, sigma=sigma) * amp
    dx += make_smooth_noise(h, w, rng, sigma=18.0) * 0.50
    dy += make_smooth_noise(h, w, rng, sigma=18.0) * 0.50

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = np.clip(xx + dx, 0.0, w - 1.001)
    sy = np.clip(yy + dy, 0.0, h - 1.001)
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    fx = (sx - x0)[..., None]
    fy = (sy - y0)[..., None]
    p00 = arr[y0, x0]
    p01 = arr[y0, x0 + 1]
    p10 = arr[y0 + 1, x0]
    p11 = arr[y0 + 1, x0 + 1]
    out = (p00 * (1 - fx) + p01 * fx) * (1 - fy) + (p10 * (1 - fx) + p11 * fx) * fy
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def add_ballpoint_texture(ink_rgba, rng):
    arr = np.asarray(ink_rgba, dtype=np.float32)
    h, w, _ = arr.shape
    grain = rng.normal(1.0, 0.055, (h, w)).astype(np.float32)
    grain_soft = np.asarray(
        Image.fromarray(np.clip(grain * 128.0, 0, 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(radius=0.35)),
        dtype=np.float32,
    ) / 128.0
    pressure = 0.96 + 0.06 * np.clip(make_smooth_noise(h, w, rng, sigma=75.0), -1.5, 1.5)
    alpha_mod = np.clip(grain_soft * pressure, 0.86, 1.08)
    arr[..., 3] = np.clip(arr[..., 3] * alpha_mod, 0, 255)
    return arr


def multiply_ink_on_paper(paper_rgb, ink_rgba_arr):
    ink_rgb = ink_rgba_arr[..., :3]
    alpha = ink_rgba_arr[..., 3:4] / 255.0
    multiplied = (paper_rgb / 255.0) * (ink_rgb / 255.0) * 255.0
    return np.clip(paper_rgb * (1.0 - alpha) + multiplied * alpha, 0, 255).astype(np.float32)


class HandwritingEngine:
    def __init__(self, w, h, seed, font_path, ink_rgb, paper_meta=None):
        self.w = w
        self.h = h
        self.rng = np.random.default_rng(seed)
        self.font_path = font_path
        self.ink_rgb = ink_rgb
        self.paper_meta = paper_meta
        self.ink = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self._font_cache = {}
        self.base_slant = float(self.rng.uniform(0.13, 0.16))

    def _get_font(self, size):
        sz = max(14, int(round(size)))
        if sz not in self._font_cache:
            self._font_cache[sz] = ImageFont.truetype(self.font_path, sz)
        return self._font_cache[sz]

    def line_y(self, line_num):
        if self.paper_meta is None:
            # Reasonable fallback grid for blank paper
            return 140.0 + (line_num - 1) * 60.0
        raw_ys = self.paper_meta["raw_line_ys"]
        raw_h = self.paper_meta["raw_height"]
        return raw_ys[line_num - 1] * (self.h / raw_h)

    def resolve_pt(self, pt):
        """Convert [x, y] or [x, line_num, dy_px] to (x, y) on working paper canvas."""
        if len(pt) == 3:
            return (float(pt[0]), self.line_y(int(pt[1])) + float(pt[2]))
        return (float(pt[0]), float(pt[1]))

    def _ink_color(self, pressure=1.0):
        jitter = self.rng.uniform(-6, 6, 3)
        darken = 1.0 - (pressure - 1.0) * 0.22
        rgb = np.clip((self.ink_rgb + jitter) * darken, 0, 255).astype(int)
        alpha = int(np.clip(242 * pressure + self.rng.uniform(-7, 7), 198, 255))
        return (int(rgb[0]), int(rgb[1]), int(rgb[2]), alpha)

    def draw_hand_line(self, p1, p2, width=2.8, bow_amp=2.6, wobble=0.32, overshoot=0.0):
        x1, y1 = p1
        x2, y2 = p2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < 1:
            return
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        if overshoot > 0:
            x1 -= ux * self.rng.uniform(0, overshoot)
            y1 -= uy * self.rng.uniform(0, overshoot)
            x2 += ux * self.rng.uniform(0, overshoot)
            y2 += uy * self.rng.uniform(0, overshoot)
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)

        steps = max(8, int(length / 22.0))
        bow = self.rng.uniform(-bow_amp, bow_amp)
        phase = self.rng.uniform(0, math.pi * 2)
        pts = []
        for i in range(steps + 1):
            t = i / steps
            curve = bow * math.sin(math.pi * t)
            jitter = self.rng.normal(0.0, wobble) * (0.3 + 0.7 * math.sin(math.pi * t))
            micro_wave = math.sin(t * 4.5 + phase) * (wobble * 0.65)
            off = curve + jitter + micro_wave
            pts.append((x1 + dx * t + nx * off, y1 + dy * t + ny * off))

        draw = ImageDraw.Draw(self.ink)
        col = self._ink_color(pressure=float(self.rng.uniform(0.96, 1.06)))
        w_main = max(3, int(round(max(2.6, width))))
        draw.line(pts, fill=col, width=w_main, joint="curve")
        col2 = (col[0], col[1], col[2], int(col[3] * 0.44))
        draw.line([(px + 0.5, py + 0.45) for (px, py) in pts], fill=col2,
                  width=max(2, int(round(w_main * 0.78))), joint="curve")

    def draw_hand_arrow(self, x, y, double=False, size=36, scale_w=1.0):
        shaft_len = size * 0.92 * scale_w
        y_mid = y + size * 0.52
        y_end = y_mid + self.rng.uniform(-1.5, 1.5)
        if double:
            self.draw_hand_line((x + 2, y_mid - 4.5), (x + shaft_len - 4, y_end - 4.0), width=2.4, bow_amp=0.8, wobble=0.18)
            self.draw_hand_line((x + 1, y_mid + 3.5), (x + shaft_len - 5, y_end + 3.8), width=2.4, bow_amp=0.8, wobble=0.18)
            tip_x = x + shaft_len + 2
            self.draw_hand_line((tip_x - 11, y_end - 9.0), (tip_x, y_end), width=2.5, bow_amp=0.5, wobble=0.15)
            self.draw_hand_line((tip_x - 11, y_end + 9.0), (tip_x, y_end), width=2.5, bow_amp=0.5, wobble=0.15)
        else:
            self.draw_hand_line((x + 2, y_mid), (x + shaft_len, y_end), width=2.3, bow_amp=1.0, wobble=0.18)
            self.draw_hand_line((x + shaft_len - 9.5, y_end - 6.8), (x + shaft_len + 1.0, y_end), width=2.3, bow_amp=0.4, wobble=0.15)
            self.draw_hand_line((x + shaft_len - 9.0, y_end + 7.2), (x + shaft_len + 1.0, y_end), width=2.3, bow_amp=0.4, wobble=0.15)
        return x + shaft_len + (10 if double else 8)

    def draw_hand_rect(self, x1, y1, x2, y2, width=3.0):
        self.draw_hand_line((x1, y1 + self.rng.uniform(-1.5, 1.5)), (x2, y1 + self.rng.uniform(-2, 2)), width=width, bow_amp=2.2, wobble=0.28, overshoot=4)
        self.draw_hand_line((x2 + self.rng.uniform(-1.5, 1.5), y1), (x2 + self.rng.uniform(-2, 2), y2), width=width, bow_amp=1.8, wobble=0.28, overshoot=3)
        self.draw_hand_line((x2, y2 + self.rng.uniform(-1.5, 1.5)), (x1, y2 + self.rng.uniform(-2, 2)), width=width, bow_amp=2.2, wobble=0.28, overshoot=4)
        self.draw_hand_line((x1 + self.rng.uniform(-1.5, 1.5), y2), (x1 + self.rng.uniform(-2, 2), y1), width=width, bow_amp=1.8, wobble=0.28, overshoot=3)

    def draw_hand_strike(self, x1, x2, y_mid):
        self.draw_hand_line((x1 - 3, y_mid + self.rng.uniform(2, 5)), (x2 + 3, y_mid - self.rng.uniform(3, 6)),
                            width=2.7, bow_amp=2.2, wobble=0.55, overshoot=2)
        self.draw_hand_line((x1 - 2, y_mid - self.rng.uniform(2, 5)), (x2 + 2, y_mid + self.rng.uniform(2, 6)),
                            width=2.4, bow_amp=1.8, wobble=0.50, overshoot=2)
        if (x2 - x1) > 42 or self.rng.random() < 0.65:
            self.draw_hand_line((x1 - 1, y_mid + self.rng.uniform(-2, 2)), (x2 + 1, y_mid + self.rng.uniform(-2, 2)),
                                width=2.2, bow_amp=1.5, wobble=0.45, overshoot=1)

    def draw_curved_arrow(self, p0, p1, p2, width=2.7, wobble=0.45):
        x0, y0 = p0
        x1, y1 = p1
        x2, y2 = p2
        steps = 44
        phase = self.rng.uniform(0, math.pi * 2)
        pts = []
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            bx = mt * mt * x0 + 2 * mt * t * x1 + t * t * x2
            by = mt * mt * y0 + 2 * mt * t * y1 + t * t * y2
            tx = 2 * mt * (x1 - x0) + 2 * t * (x2 - x1)
            ty = 2 * mt * (y1 - y0) + 2 * t * (y2 - y1)
            tl = max(1e-5, math.hypot(tx, ty))
            nx, ny = -ty / tl, tx / tl
            env = math.sin(math.pi * t)
            off = (self.rng.normal(0.0, wobble) + math.sin(t * 9.0 + phase) * wobble * 0.5) * env
            pts.append((bx + nx * off, by + ny * off))

        draw = ImageDraw.Draw(self.ink)
        col = self._ink_color(pressure=float(self.rng.uniform(0.95, 1.05)))
        w_main = max(3, int(round(width)))
        draw.line(pts, fill=col, width=w_main, joint="curve")
        col2 = (col[0], col[1], col[2], int(col[3] * 0.42))
        draw.line([(px + 0.5, py + 0.45) for (px, py) in pts], fill=col2,
                  width=max(2, int(round(w_main * 0.75))), joint="curve")

        etx, ety = x2 - x1, y2 - y1
        el = max(1e-5, math.hypot(etx, ety))
        ux, uy = etx / el, ety / el
        px_n, py_n = -uy, ux
        head_len, head_w = 19.0, 10.5
        self.draw_hand_line((x2 - ux * head_len + px_n * head_w, y2 - uy * head_len + py_n * head_w),
                            (x2, y2), width=width, bow_amp=0.8, wobble=0.22)
        self.draw_hand_line((x2 - ux * head_len - px_n * head_w, y2 - uy * head_len - py_n * head_w),
                            (x2, y2), width=width, bow_amp=0.8, wobble=0.22)

    def _render_char(self, ch, font_size, slant, bold_extra=0, pressure_override=None):
        font = self._get_font(font_size)
        pad = 22
        bbox = font.getbbox(ch)
        tw = max(12, bbox[2] - bbox[0]) + pad * 2
        th = max(20, bbox[3] - bbox[1]) + pad * 2
        draw_y = pad
        patch = Image.new("RGBA", (tw + 14, th + 12), (0, 0, 0, 0))
        d = ImageDraw.Draw(patch)
        if pressure_override is None:
            pressure = float(self.rng.uniform(0.90, 1.09))
        else:
            pressure = float(np.clip(pressure_override + self.rng.uniform(-0.04, 0.04), 0.84, 1.12))
        col = self._ink_color(pressure=pressure)
        ox = pad + 5
        d.text((ox, draw_y), ch, font=font, fill=col)
        sub_col = (col[0], col[1], col[2], int(col[3] * 0.62))
        d.text((ox + 0.75, draw_y + 0.25), ch, font=font, fill=sub_col)
        d.text((ox + 0.25, draw_y + 0.75), ch, font=font, fill=(col[0], col[1], col[2], int(col[3] * 0.45)))
        if bold_extra > 0:
            d.text((ox + 1.15, draw_y + 0.1), ch, font=font, fill=(col[0], col[1], col[2], int(col[3] * 0.58)))
            d.text((ox + 0.4, draw_y + 1.05), ch, font=font, fill=(col[0], col[1], col[2], int(col[3] * 0.48)))

        s = slant + float(self.rng.uniform(-0.028, 0.028))
        pw, ph = patch.size
        patch = patch.transform(
            (pw, ph),
            Image.Transform.AFFINE,
            (1.0, s, -s * ph * 0.45, 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )
        sc_x = float(self.rng.uniform(0.94, 1.06))
        sc_y = float(self.rng.uniform(0.94, 1.06))
        patch = patch.resize((max(4, int(round(pw * sc_x))), max(4, int(round(ph * sc_y)))), Image.Resampling.BICUBIC)
        patch = patch.rotate(float(self.rng.uniform(-2.1, 2.1)), resample=Image.Resampling.BICUBIC, expand=True)
        return patch, font.getlength(ch) * sc_x, int(round(pad * sc_y)), int(round((pad + 5) * sc_x))

    def write_segments(self, x, y, runs, size=40, wave_amp=1.2, line_slope=None):
        """
        runs: list of [text, mode] where mode in normal/bold/sub/sup/strike/arrow/darrow.
        Returns (end_x, whole_bounds, run_bounds_list).
        """
        if line_slope is None:
            line_slope = float(self.rng.uniform(-0.0025, 0.0025))
        phase = float(self.rng.uniform(0, math.pi * 2))
        freq = float(self.rng.uniform(0.0032, 0.0055))
        cur_x = float(x) + float(self.rng.uniform(-3.0, 3.0))
        base_y = float(y) + float(self.rng.uniform(-1.5, 1.5))
        min_x, min_y, max_x, max_y = cur_x, base_y, cur_x, base_y + size
        line_slant = self.base_slant + float(self.rng.uniform(-0.032, 0.042))
        word_y_drift = 0.0
        run_bounds = []

        for item in runs:
            text, mode = item[0], item[1]
            rx1 = cur_x
            r_min_y, r_max_y = base_y + size, base_y
            if mode == "arrow":
                y_off = (cur_x - x) * line_slope + math.sin(cur_x * freq + phase) * wave_amp + word_y_drift
                cur_y = base_y + y_off
                cur_x = self.draw_hand_arrow(cur_x, cur_y, double=False, size=size) + 4
                max_x = max(max_x, cur_x)
                run_bounds.append((rx1, cur_y, cur_x, cur_y + size))
                continue
            if mode == "darrow":
                y_off = (cur_x - x) * line_slope + math.sin(cur_x * freq + phase) * wave_amp + word_y_drift
                cur_y = base_y + y_off
                cur_x = self.draw_hand_arrow(cur_x, cur_y, double=True, size=size, scale_w=1.1) + 5
                max_x = max(max_x, cur_x)
                run_bounds.append((rx1, cur_y, cur_x, cur_y + size))
                continue

            is_sub = (mode == "sub")
            is_sup = (mode == "sup")
            is_strike = (mode == "strike")
            bold_extra = 1 if mode == "bold" else 0
            cur_size = size * 0.66 if (is_sub or is_sup) else size
            y_shift = size * 0.44 if is_sub else (-size * 0.22 if is_sup else 0.0)
            strike_y_samples = []
            word_idx = 0
            word_tail_p = float(self.rng.uniform(0.86, 0.97))

            for ch in text:
                y_off = (cur_x - x) * line_slope + math.sin(cur_x * freq + phase) * wave_amp + word_y_drift
                if ch == " ":
                    cur_x += cur_size * float(self.rng.uniform(0.32, 0.43))
                    word_y_drift = float(np.clip(word_y_drift + self.rng.uniform(-0.7, 0.7), -2.5, 2.5))
                    word_idx = 0
                    word_tail_p = float(self.rng.uniform(0.86, 0.97))
                    continue
                p_cur = max(word_tail_p, 1.08 - word_idx * 0.036)
                patch, adv, p_top, p_left = self._render_char(
                    ch, cur_size, line_slant, bold_extra=bold_extra, pressure_override=p_cur
                )
                word_idx += 1
                cy = base_y + y_off + y_shift + float(self.rng.uniform(-1.15, 1.15))
                px = int(round(cur_x - p_left - 4))
                py = int(round(cy - p_top - 4))
                self.ink.alpha_composite(patch, dest=(px, py))
                if is_strike:
                    strike_y_samples.append(cy + cur_size * 0.50)

                kerning = float(self.rng.uniform(-1.1, 1.3))
                cur_x += adv * 0.93 + kerning
                min_x = min(min_x, cur_x - adv)
                max_x = max(max_x, cur_x + 4)
                min_y = min(min_y, cy)
                max_y = max(max_y, cy + cur_size * 1.05)
                r_min_y = min(r_min_y, cy)
                r_max_y = max(r_max_y, cy + cur_size * 1.05)

            if is_strike and cur_x > rx1 + 2:
                y_mid = float(np.mean(strike_y_samples)) if strike_y_samples else (base_y + size * 0.50)
                self.draw_hand_strike(rx1, cur_x - 2, y_mid)
            run_bounds.append((rx1, r_min_y, cur_x, r_max_y))

        return cur_x, (min_x, min_y, max_x, max_y), run_bounds

    def baseline_top_y(self, line_num, size, dy_bias=0.0):
        # Measured Inkfree visual baseline sits at ~0.79*size from top draw anchor
        return self.line_y(line_num) - (size * 0.79) + 3.0 + dy_bias

    def underline_bounds(self, x1, x2, y, double=False):
        self.draw_hand_line((x1, y + self.rng.uniform(-1, 1.5)), (x2, y + self.rng.uniform(-1.5, 2)),
                            width=2.8, bow_amp=2.0, wobble=0.28, overshoot=5)
        if double:
            self.draw_hand_line((x1 + 3, y + 7.5 + self.rng.uniform(-1, 1)),
                                (x2 - 4, y + 8.0 + self.rng.uniform(-1.5, 1.5)),
                                width=2.6, bow_amp=1.8, wobble=0.24, overshoot=3)

    def render_element(self, el):
        etype = el["type"]
        if etype in ("line", "segments"):
            size = float(el.get("size", 42))
            x = float(el.get("x", 170))
            wave_amp = float(el.get("wave_amp", 1.2))
            slope = el.get("slope")
            if slope is None:
                slope = float(self.rng.uniform(-0.0022, 0.0022))
            dy_bias = float(el.get("dy_bias", 0.0))
            line_num = el.get("line")
            if line_num is not None:
                y = self.baseline_top_y(int(line_num), size, dy_bias=dy_bias + float(self.rng.uniform(-1.8, 1.8)))
            else:
                y = float(el["y"]) + dy_bias

            if etype == "line":
                mode = "bold" if el.get("bold", False) else "normal"
                runs = [[el["text"], mode]]
            else:
                runs = el["runs"]

            end_x, bounds, run_bounds = self.write_segments(x, y, runs, size=size, wave_amp=wave_amp, line_slope=slope)

            if el.get("underline") or el.get("double_underline"):
                uy = self.line_y(int(line_num)) + 4.0 if line_num is not None else bounds[3] + 4.0
                self.underline_bounds(bounds[0] - 2, bounds[2] + 4, uy, double=bool(el.get("double_underline")))

            u_idx = el.get("underline_indices")
            if u_idx:
                ux1 = min(run_bounds[i][0] for i in u_idx)
                ux2 = max(run_bounds[i][2] for i in u_idx)
                uy = self.line_y(int(line_num)) + 4.0 if line_num is not None else bounds[3] + 4.0
                self.underline_bounds(ux1 - 2, ux2 + 4, uy, double=False)

            if el.get("box"):
                pl, pt, pr, pb = el.get("box_pad", [24, 10, 22, 10])
                self.draw_hand_rect(bounds[0] - pl, bounds[1] - pt, bounds[2] + pr, bounds[3] + pb, width=3.0)

            cmt = el.get("comment")
            if cmt:
                c_size = float(cmt.get("size", 37.5))
                c_gap = float(cmt.get("gap", 90))
                if line_num is not None:
                    cy = self.baseline_top_y(int(line_num), c_size, dy_bias=dy_bias + float(self.rng.uniform(-1.5, 1.5)))
                else:
                    cy = y + float(self.rng.uniform(-2, 3))
                self.write_segments(end_x + c_gap + float(self.rng.uniform(-12, 14)), cy,
                                    [[cmt["text"], "normal"]], size=c_size, wave_amp=0.8, line_slope=slope)

        elif etype == "stack_box":
            x1 = float(el["x1"])
            x2 = float(el["x2"])
            top_y = self.line_y(int(el["top_line"])) - 6.0
            bot_y = self.line_y(int(el["bottom_line"])) + 12.0
            self.draw_hand_line((x1 - 3, top_y - 4), (x1 + 4, bot_y + 4), width=3.0, bow_amp=2.6, wobble=0.40, overshoot=3)
            self.draw_hand_line((x2 + 3, top_y + 7), (x2 - 3, bot_y + 3), width=3.0, bow_amp=2.4, wobble=0.40, overshoot=3)
            self.draw_hand_line((x1 - 5, bot_y), (x2 + 5, bot_y + 2), width=3.1, bow_amp=2.2, wobble=0.36, overshoot=6)

            for idx, cell in enumerate(el["cells"]):
                lnum = int(cell["line"])
                if idx > 0:
                    div_y = self.line_y(lnum - 1) + 13.0
                    self.draw_hand_line(
                        (x1 - float(self.rng.uniform(-2, 4)), div_y + float(self.rng.uniform(-1.5, 1.5))),
                        (x2 + float(self.rng.uniform(-2, 4)), div_y + float(self.rng.uniform(-1.5, 1.5))),
                        width=2.4, bow_amp=1.6, wobble=0.28, overshoot=2,
                    )
                c_size = float(cell.get("size", 38))
                c_mode = "bold" if cell.get("bold", False) else "normal"
                cx = x1 + float(cell.get("x_off", 30))
                cy = self.baseline_top_y(lnum, c_size, dy_bias=-1.5 + float(self.rng.uniform(-2.5, 2.5)))
                self.write_segments(cx, cy, [[cell["text"], c_mode]], size=c_size, wave_amp=1.2)
                ptr = cell.get("top_pointer")
                if ptr:
                    ay = self.line_y(lnum) - 18.0
                    ax1, ax2 = x2 + 64.0, x2 + 12.0
                    self.draw_hand_line((ax1, ay), (ax2, ay + 1), width=2.8, bow_amp=1.0, wobble=0.20)
                    self.draw_hand_line((ax2 + 11, ay - 8), (ax2, ay + 1), width=2.8, bow_amp=0.4, wobble=0.15)
                    self.draw_hand_line((ax2 + 11, ay + 9), (ax2, ay + 1), width=2.8, bow_amp=0.4, wobble=0.15)
                    p_size = float(cell.get("pointer_size", 36))
                    self.write_segments(ax1 + 10, self.baseline_top_y(lnum, p_size, dy_bias=-1.5),
                                        [[ptr, "bold"]], size=p_size, wave_amp=0.8)

            lbl = el.get("label")
            if lbl:
                l_size = float(lbl.get("size", 40))
                l_mode = "bold" if lbl.get("bold", True) else "normal"
                ly = self.baseline_top_y(int(lbl["line"]), l_size, dy_bias=float(self.rng.uniform(-2.0, 2.0)))
                self.write_segments(x1 + float(lbl.get("x_off", 48)), ly, [[lbl["text"], l_mode]], size=l_size, wave_amp=1.2)

        elif etype == "curved_arrow":
            self.draw_curved_arrow(
                self.resolve_pt(el["p0"]),
                self.resolve_pt(el["p1"]),
                self.resolve_pt(el["p2"]),
                width=float(el.get("width", 2.7)),
                wobble=float(el.get("wobble", 0.45)),
            )

        elif etype == "freehand_line":
            self.draw_hand_line(
                self.resolve_pt(el["p1"]),
                self.resolve_pt(el["p2"]),
                width=float(el.get("width", 2.8)),
                bow_amp=float(el.get("bow_amp", 2.0)),
                wobble=float(el.get("wobble", 0.30)),
                overshoot=float(el.get("overshoot", 0.0)),
            )

        elif etype == "freehand_rect":
            self.draw_hand_rect(
                float(el["x1"]), float(el["y1"]), float(el["x2"]), float(el["y2"]),
                width=float(el.get("width", 3.0)),
            )

        else:
            raise ValueError(f"Unsupported element type: {etype}")


def compose_smartphone_photo(paper_rgb, ink_rgba, paper_w, paper_h, bg_arr, seed,
                             tilt_deg=-2.5, keystone=32.0, scale_w=0.84, max_h=0.87,
                             offset=(0.0, 0.0), lifted_corner="br", peek_sheet=False):
    rng = np.random.default_rng(seed)
    ink_warped = apply_elastic_warp(ink_rgba, rng, sigma=34.0, amp=1.85)
    ink_arr = add_ballpoint_texture(ink_warped, rng)
    sheet_rgb = multiply_ink_on_paper(paper_rgb, ink_arr)

    py_grid, px_grid = np.mgrid[0:paper_h, 0:paper_w].astype(np.float32)
    if lifted_corner == "br":
        dist_c = np.hypot(paper_w - px_grid, paper_h - py_grid)
    elif lifted_corner == "bl":
        dist_c = np.hypot(px_grid, paper_h - py_grid)
    else:
        dist_c = np.full((paper_h, paper_w), 9999.0, dtype=np.float32)
    curl_w = np.clip(1.0 - dist_c / 380.0, 0.0, 1.0) ** 2.0
    curl_shade = curl_w * 7.0 - np.exp(-(((dist_c - 260.0) / 85.0) ** 2)) * 3.8
    sheet_img = Image.fromarray(np.clip(sheet_rgb + curl_shade[..., None], 0, 255).astype(np.uint8), "RGB")

    pw_draw = CANVAS_W * scale_w
    ph_draw = pw_draw * (paper_h / paper_w)
    if ph_draw > CANVAS_H * max_h:
        ph_draw = CANVAS_H * max_h
        pw_draw = ph_draw * (paper_w / paper_h)

    cx = CANVAS_W * 0.5 + offset[0]
    cy = CANVAS_H * 0.5 + offset[1]
    src_pts = [(0, 0), (paper_w - 1, 0), (paper_w - 1, paper_h - 1), (0, paper_h - 1)]

    def make_quad(c_x, c_y, a_deg):
        ar = math.radians(a_deg)
        ca, sa = math.cos(ar), math.sin(ar)
        cl = [
            (-pw_draw / 2 + keystone * 0.55, -ph_draw / 2),
            (pw_draw / 2 - keystone * 0.50, -ph_draw / 2 + keystone * 0.12),
            (pw_draw / 2 + keystone * 0.50, ph_draw / 2),
            (-pw_draw / 2 - keystone * 0.45, ph_draw / 2 - keystone * 0.12),
        ]
        return [(c_x + lx * ca - ly * sa, c_y + lx * sa + ly * ca) for (lx, ly) in cl]

    bg = bg_arr.copy()
    if peek_sheet:
        under_pts = make_quad(cx - 26.0, cy + 18.0, tilt_deg - 2.3)
        under_coeffs = solve_persp_coeffs(under_pts, src_pts)
        u_sh = Image.new("L", (CANVAS_W, CANVAS_H), 0)
        ImageDraw.Draw(u_sh).polygon([(px + 2.0, py + 3.0) for (px, py) in under_pts], fill=255)
        u_sh = u_sh.filter(ImageFilter.GaussianBlur(radius=6.0))
        bg *= 1.0 - (np.asarray(u_sh, dtype=np.float32)[..., None] / 255.0) * 0.25
        under_rgb = np.clip(paper_rgb * 0.93, 0, 255).astype(np.uint8)
        warped_under = Image.fromarray(under_rgb, "RGB").convert("RGBA").transform(
            (CANVAS_W, CANVAS_H), Image.Transform.PERSPECTIVE, under_coeffs,
            resample=Image.Resampling.BICUBIC, fillcolor=(0, 0, 0, 0),
        )
        uw = np.asarray(warped_under, dtype=np.float32)
        ua = uw[..., 3:4] / 255.0
        bg = bg * (1.0 - ua) + uw[..., :3] * ua

    dst_pts = make_quad(cx, cy, tilt_deg)
    coeffs = solve_persp_coeffs(dst_pts, src_pts)

    contact_ao = Image.new("L", (CANVAS_W, CANVAS_H), 0)
    ImageDraw.Draw(contact_ao).polygon([(px + 1.0, py + 2.0) for (px, py) in dst_pts], fill=255)
    contact_ao = contact_ao.filter(ImageFilter.GaussianBlur(radius=4.5))
    soft_shadow = Image.new("L", (CANVAS_W, CANVAS_H), 0)
    ImageDraw.Draw(soft_shadow).polygon([(px + 4.0, py + 6.5) for (px, py) in dst_pts], fill=255)
    soft_shadow = soft_shadow.filter(ImageFilter.GaussianBlur(radius=12.0))

    lifted_pts = list(dst_pts)
    if lifted_corner == "br":
        lifted_pts[2] = (lifted_pts[2][0] + 15.0, lifted_pts[2][1] + 17.0)
    elif lifted_corner == "bl":
        lifted_pts[3] = (lifted_pts[3][0] - 14.0, lifted_pts[3][1] + 16.0)
    curl_shadow = Image.new("L", (CANVAS_W, CANVAS_H), 0)
    ImageDraw.Draw(curl_shadow).polygon(lifted_pts, fill=255)
    curl_shadow = curl_shadow.filter(ImageFilter.GaussianBlur(radius=22.0))

    sh_factor = 1.0 - (np.asarray(soft_shadow, dtype=np.float32)[..., None] / 255.0) * 0.16
    sh_factor *= 1.0 - (np.asarray(contact_ao, dtype=np.float32)[..., None] / 255.0) * 0.28
    sh_factor *= 1.0 - (np.asarray(curl_shadow, dtype=np.float32)[..., None] / 255.0) * 0.20
    bg *= sh_factor

    warped_sheet = sheet_img.convert("RGBA").transform(
        (CANVAS_W, CANVAS_H), Image.Transform.PERSPECTIVE, coeffs,
        resample=Image.Resampling.BICUBIC, fillcolor=(0, 0, 0, 0),
    )
    wa_arr = np.asarray(warped_sheet, dtype=np.float32)
    wa = wa_arr[..., 3:4] / 255.0
    comp = bg * (1.0 - wa) + wa_arr[..., :3] * wa

    # Continuous broad overhead phone-photographer cast shadow across both background and sheet
    person_mask = Image.new("L", (CANVAS_W, CANVAS_H), 0)
    pm_draw = ImageDraw.Draw(person_mask)
    top_y_ratio = 0.50 if lifted_corner == "br" else 0.58
    left_x_ratio = 0.34 if lifted_corner == "br" else 0.28
    pm_draw.polygon([
        (CANVAS_W * left_x_ratio, CANVAS_H + 120),
        (CANVAS_W + 180, CANVAS_H * top_y_ratio),
        (CANVAS_W + 180, CANVAS_H + 180),
    ], fill=255)
    person_mask = person_mask.filter(ImageFilter.GaussianBlur(radius=120.0))
    comp *= 1.0 - (np.asarray(person_mask, dtype=np.float32)[..., None] / 255.0) * 0.125

    comp_img = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8), "RGB")
    comp_img = comp_img.filter(ImageFilter.GaussianBlur(radius=0.35))
    comp_img = comp_img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=36, threshold=4))
    arr = np.asarray(comp_img, dtype=np.float32)

    yy, xx = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
    nx = (xx / CANVAS_W) - 0.5
    ny = (yy / CANVAS_H) - 0.5
    vignette = 1.0 - np.clip((nx ** 2 + ny ** 2) * 0.12, 0.0, 0.055)
    arr *= vignette[..., None]

    luma_noise = rng.normal(0.0, 2.2, (CANVAS_H, CANVAS_W, 1)).astype(np.float32)
    chroma_noise = rng.normal(0.0, 0.85, (CANVAS_H, CANVAS_W, 3)).astype(np.float32)
    return Image.fromarray(np.clip(arr + luma_noise + chroma_noise, 0, 255).astype(np.uint8), "RGB")


def render_spec(spec_path, out_dir, paper_override=None, bg_override=None,
                ink_override=None, font_arg=None, quality=86):
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    font_path = resolve_font_path(font_arg or spec.get("font"))
    os.makedirs(out_dir, exist_ok=True)
    rendered = []

    for idx, page in enumerate(spec["pages"], start=1):
        paper_spec = paper_override or page.get("paper") or spec.get("paper", "exam")
        bg_spec = bg_override or page.get("bg") or spec.get("bg", "tiles")
        ink_spec = ink_override or page.get("ink") or spec.get("ink", "blue")
        ink_rgb = parse_ink_rgb(ink_spec)

        p_rng = np.random.default_rng(int(page.get("paper_seed", 1700 + idx)))
        c_rng = np.random.default_rng(int(page.get("seed", 9100 + idx)))
        paper_rgb, pw, ph, meta = load_paper(paper_spec, p_rng, flat_field=bool(page.get("flat_field", False)))
        bg_arr = load_background(bg_spec, CANVAS_W, CANVAS_H, c_rng, crop_top_px=int(page.get("crop_top_px", 10 if idx == 1 else 110)))

        hw = HandwritingEngine(
            pw, ph, seed=int(page.get("ink_seed", 202600 + idx)),
            font_path=font_path, ink_rgb=ink_rgb, paper_meta=meta,
        )
        for el in page["elements"]:
            hw.render_element(el)

        trang = page.get("trang")
        if trang is not None and meta is not None:
            t_base_y = float(meta["trang_baseline_raw_y"]) * (ph / float(meta["raw_height"]))
            t_x = float(meta["trang_x_work"]) * (pw / float(meta["work_width"]))
            hw.write_segments(t_x, t_base_y - (34 * 0.79) + 3.0, [[str(trang), "bold"]],
                              size=34, wave_amp=0.5, line_slope=0.0)

        default_tilt = -3.1 if idx % 2 == 1 else 2.5
        default_scale = 0.855 if idx % 2 == 1 else 0.795
        default_max_h = 0.885 if idx % 2 == 1 else 0.825
        default_offset = (-16.0, 12.0) if idx % 2 == 1 else (20.0, -14.0)
        default_corner = "br" if idx % 2 == 1 else "bl"
        default_peek = (idx > 1)

        final = compose_smartphone_photo(
            paper_rgb, hw.ink, pw, ph, bg_arr,
            seed=int(page.get("seed", 9100 + idx)),
            tilt_deg=float(page.get("tilt_deg", default_tilt)),
            keystone=float(page.get("keystone", 32.0)),
            scale_w=float(page.get("scale_w", default_scale)),
            max_h=float(page.get("max_h", default_max_h)),
            offset=tuple(page.get("offset", default_offset)),
            lifted_corner=page.get("lifted_corner", default_corner),
            peek_sheet=bool(page.get("peek_sheet", default_peek)),
        )

        fname = page.get("filename", f"page_{idx}.jpg")
        out_path = os.path.join(out_dir, fname)
        final.save(out_path, "JPEG", quality=int(quality), subsampling=2, optimize=True)
        print(f"Rendered: {out_path} | {final.size} | {os.path.getsize(out_path)} bytes")
        rendered.append(out_path)

    return rendered


def main():
    parser = argparse.ArgumentParser(description="Render realistic handwritten-paper smartphone photos from JSON spec.")
    parser.add_argument("--spec", required=True, help="Path to JSON multi-page layout spec.")
    parser.add_argument("--out-dir", required=True, help="Output directory for rendered JPGs.")
    parser.add_argument("--paper", default=None, help="Override paper: exam | blank | <image-path>.")
    parser.add_argument("--bg", default=None, help="Override background: tiles | wood | <image-path>.")
    parser.add_argument("--ink", default=None, help="Override ink: blue | black | red | #RRGGBB.")
    parser.add_argument("--font", default=None, help="Path to handwriting TTF font.")
    parser.add_argument("--quality", type=int, default=86, help="JPEG quality (default: 86).")
    args = parser.parse_args()
    render_spec(args.spec, args.out_dir, args.paper, args.bg, args.ink, args.font, args.quality)


if __name__ == "__main__":
    main()

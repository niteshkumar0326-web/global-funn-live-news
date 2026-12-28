"""High-CTR YouTube thumbnail compositor for @JulieBhakti.

Composites Julie ji's real portrait (assets/julie_bhakti.jpg) smoothly over the
story-related devotional artwork (temple, deity, sunrise, diya) with:
  - Warm golden rim-light aura behind Julie ji
  - Soft feathered oval portrait mask (zero harsh box cutout)
  - Subtle dark-to-transparent left gradient for crisp Hindi typography readability
  - Bold golden-yellow outlined Devanagari headline + 4K BHAKTI / @JulieBhakti badge
"""
from __future__ import annotations

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:
    import numpy as np
    import cv2
except Exception:
    np = None
    cv2 = None

APP = Path(os.environ.get("GF_APP", os.path.dirname(os.path.abspath(__file__))))
JULIE_PHOTO = APP / "assets" / "julie_bhakti.jpg"
FONTS_DIR = APP / "fonts"


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    p = FONTS_DIR / name
    if not p.exists():
        p = FONTS_DIR / "Mukta-ExtraBold.ttf"
    if not p.exists():
        for fallback in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        ):
            if os.path.exists(fallback):
                p = Path(fallback)
                break
    try:
        return ImageFont.truetype(str(p), size, layout_engine=ImageFont.Layout.RAQM)
    except Exception:
        return ImageFont.truetype(str(p), size)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int, max_lines: int = 3) -> list[str]:
    words = (text or "").strip().split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=font) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def _prepare_julie_portrait(target_h: int = 650, photo_path: Path | None = None) -> Image.Image | None:
    """Verified upper-body portrait crop of Julie ji with tight head+shoulders feathered silhouette mask."""
    src = photo_path or JULIE_PHOTO
    if not src.exists():
        return None
    im = Image.open(src).convert("RGB")
    w, h = im.size
    # Exact verified framing of Julie ji's face, smile, and Banarasi saree
    x0, x1 = int(w * 0.24), int(w * 0.72)
    y0, y1 = int(h * 0.23), int(h * 0.73)
    crop = im.crop((x0, y0, x1, y1))

    new_h = target_h
    new_w = int(crop.width * (new_h / crop.height))
    crop = crop.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Warm devotional studio grade
    crop = ImageEnhance.Color(crop).enhance(1.15)
    crop = ImageEnhance.Contrast(crop).enhance(1.08)
    crop = ImageEnhance.Brightness(crop).enhance(1.03)

    # Head + shoulders silhouette mask so almost zero background curtain leaks out
    mask = Image.new("L", (new_w, new_h), 0)
    md = ImageDraw.Draw(mask)
    # Head oval (tight around hair & face, slightly right-of-center matching photo pose)
    md.ellipse(
        (int(new_w * 0.34), int(new_h * 0.04), int(new_w * 0.90), int(new_h * 0.50)),
        fill=255,
    )
    # Shoulders & saree torso oval
    md.ellipse(
        (int(new_w * 0.08), int(new_h * 0.36), int(new_w * 0.96), int(new_h * 1.18)),
        fill=255,
    )
    mask = mask.filter(ImageFilter.GaussianBlur(radius=22))
    rgba = crop.convert("RGBA")
    rgba.putalpha(mask)
    return rgba


def _to_pil_rgb(bg_input) -> Image.Image:
    if isinstance(bg_input, Image.Image):
        return bg_input.convert("RGB")
    if isinstance(bg_input, (str, Path)):
        return Image.open(bg_input).convert("RGB")
    if np is not None and isinstance(bg_input, np.ndarray):
        if cv2 is not None:
            return Image.fromarray(cv2.cvtColor(bg_input, cv2.COLOR_BGR2RGB), "RGB")
        return Image.fromarray(bg_input[..., ::-1], "RGB")
    raise TypeError(f"Unsupported bg_input type: {type(bg_input)}")


def compose_julie_thumbnail(
    bg_bgr,
    headline: str,
    subtitle: str = "",
    channel_badge: str = "@JulieBhakti  •  4K BHAKTI",
    out_path: str | Path | None = None,
    photo_path: Path | None = None,
):
    """Compose a 1280x720 high-CTR devotional thumbnail featuring related art + Julie ji.
    Accepts either a cv2 BGR ndarray, PIL Image, or image file path.
    """
    W, H = 1280, 720
    is_ndarray = np is not None and isinstance(bg_bgr, np.ndarray)

    # 1. Cover-crop vibrant related devotional background
    bg_pil = _to_pil_rgb(bg_bgr)
    bw, bh = bg_pil.size
    scale = max(W / bw, H / bh)
    nw, nh = int(bw * scale), int(bh * scale)
    bg_pil = bg_pil.resize((nw, nh), Image.Resampling.LANCZOS)
    x0, y0 = (nw - W) // 2, (nh - H) // 2
    bg_pil = bg_pil.crop((x0, y0, x0 + W, y0 + H))
    bg_pil = ImageEnhance.Color(bg_pil).enhance(1.18)
    bg_pil = ImageEnhance.Contrast(bg_pil).enhance(1.06)
    canvas = bg_pil.convert("RGBA")

    # 2. Left-side dark cinematic maroon-obsidian vignette for mobile readability
    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    for x in range(0, int(W * 0.72), 4):
        t = max(0.0, (0.72 - x / W) / 0.72) ** 1.35
        vd.rectangle((x, 0, x + 4, H), fill=(26, 7, 6, int(195 * t)))
    for y in range(int(H * 0.66), H, 4):
        t = max(0.0, (y / H - 0.66) / 0.34) ** 1.4
        vd.rectangle((0, y, W, y + 4), fill=(18, 5, 5, int(170 * t)))
    canvas.alpha_composite(vignette)

    # 3. Warm golden divine aura + Julie ji portrait on the right third
    portrait = _prepare_julie_portrait(target_h=660, photo_path=photo_path)
    if portrait is not None:
        pw, ph = portrait.size
        px = W - pw + 24
        py = H - ph + 14

        aura = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ad = ImageDraw.Draw(aura)
        ad.ellipse(
            (px - 35, py + 15, px + pw + 35, py + ph + 35),
            fill=(255, 196, 54, 165),
        )
        aura = aura.filter(ImageFilter.GaussianBlur(radius=60))
        canvas.alpha_composite(aura)
        canvas.alpha_composite(portrait, (px, py))

    draw = ImageDraw.Draw(canvas)

    # 4. Top-left radiant devotional pill badge
    bf = _font("Mukta-ExtraBold.ttf", 30)
    btxt = channel_badge.strip()
    bw_px = int(draw.textlength(btxt, font=bf) + 46)
    draw.rounded_rectangle(
        (42, 34, 42 + bw_px, 92),
        radius=29,
        fill=(185, 28, 28, 238),
        outline=(253, 224, 71, 255),
        width=3,
    )
    draw.text((65, 41), btxt, font=bf, fill=(255, 251, 235, 255))

    # 5. Massive high-CTR golden Hindi/English headline on the left 60%
    max_text_w = 720 if portrait is not None else 1160
    h_size = 94
    hf = _font("RozhaOne-Regular.ttf", h_size)
    lines = _wrap_text(draw, headline, hf, max_text_w, max_lines=3)
    while len(lines) >= 3 and any(draw.textlength(ln, font=hf) > max_text_w for ln in lines) and h_size > 60:
        h_size -= 6
        hf = _font("RozhaOne-Regular.ttf", h_size)
        lines = _wrap_text(draw, headline, hf, max_text_w, max_lines=3)

    line_h = int(h_size * 1.15)
    block_h = line_h * len(lines)
    y_start = max(122, (H - 110 - block_h) // 2 + 10)
    for i, ln in enumerate(lines):
        yy = y_start + i * line_h
        draw.text((52, yy + 7), ln, font=hf, fill=(20, 4, 2, 230), stroke_width=12, stroke_fill=(20, 4, 2, 230))
        fill_col = (255, 224, 92, 255) if i % 2 == 0 else (255, 255, 255, 255)
        draw.text((46, yy), ln, font=hf, fill=fill_col, stroke_width=10, stroke_fill=(92, 14, 6, 255))

    # 6. Crisp subtitle bar at bottom-left
    sub = (subtitle or "").strip()
    if sub:
        sf = _font("Mukta-ExtraBold.ttf", 38)
        sw = int(min(max_text_w, draw.textlength(sub, font=sf) + 48))
        sy = H - 100
        draw.rounded_rectangle(
            (42, sy, 42 + sw, sy + 62),
            radius=16,
            fill=(15, 10, 20, 218),
            outline=(251, 191, 36, 225),
            width=2,
        )
        draw.text((64, sy + 6), sub[:42], font=sf, fill=(255, 240, 190, 255))

    # Subtle golden broadcast border
    draw.rectangle((4, 4, W - 5, H - 5), outline=(251, 191, 36, 155), width=4)

    final_rgb = canvas.convert("RGB")
    if out_path is not None:
        final_rgb.save(str(out_path), "JPEG", quality=94, subsampling=0)

    if is_ndarray and np is not None:
        if cv2 is not None:
            return cv2.cvtColor(np.array(final_rgb), cv2.COLOR_RGB2BGR)
        return np.array(final_rgb)[..., ::-1].copy()
    return final_rgb


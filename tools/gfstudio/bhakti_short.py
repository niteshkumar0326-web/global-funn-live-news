"""Bhakti 9:16 Shorts engine (1080x1920): golden mandala, light rays, diyas, marigold petals,
tanpura drone + temple bells. Usage: python3 bhakti_short.py <content_module> [--stills]"""
import os, sys, math, importlib, subprocess
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W, H, FPS, SR = 1080, 1920, 30, 24000
FD = os.environ.get("GF_APP", "/app") + "/fonts/"
FONTS = {"rozha": FD + "RozhaOne-Regular.ttf", "mukta": FD + "Mukta-ExtraBold.ttf",
         "muktab": FD + "Mukta-Bold.ttf", "yatra": FD + "YatraOne-Regular.ttf"}
COL = {"gold": (255, 206, 84), "saffron": (255, 140, 30), "white": (255, 248, 235),
       "cream": (255, 236, 200), "red": (200, 30, 40), "maroon": (90, 10, 25)}
_fc = {}


def font(name, size):
    k = (name, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONTS[name], size)
    return _fc[k]


def ctext(t, size, color="gold", fname="rozha", glow=True, maxw=W - 100, stroke=None):
    """Render (multi-line) text to RGBA with a soft warm glow."""
    color = COL.get(color, color) if isinstance(color, str) else color
    if stroke is None:
        stroke = max(3, size // 30) if fname == "rozha" else (max(2, size // 40) if glow else 0)
    f = font(fname, size)
    while True:
        lines = t.split("\n")
        boxes = [f.getbbox(l) for l in lines]
        wmax = max(b[2] - b[0] for b in boxes)
        if wmax <= maxw or size < 30:
            break
        size = int(size * 0.92); f = font(fname, size)
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * 1.05)
    pad = 40 + stroke
    im = Image.new("RGBA", (wmax + 2 * pad, lh * len(lines) + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        b = f.getbbox(l)
        x = pad + (wmax - (b[2] - b[0])) // 2 - b[0]
        d.text((x, pad + i * lh), l, font=f, fill=color + (255,), stroke_width=stroke, stroke_fill=(45, 6, 10, 255))
    if glow:
        a = im.split()[3]
        g = a.resize((im.width // 4, im.height // 4)).filter(ImageFilter.GaussianBlur(6)).resize(im.size)
        gl = Image.new("RGBA", im.size, (255, 150, 40, 0)); gl.putalpha(g.point(lambda v: int(v * 0.85)))
        out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(gl); out.alpha_composite(im)
        im = out
    return np.array(im)


def blit(dst, src, cx, cy, a=1.0, scale=1.0):
    if a <= 0.01:
        return
    if abs(scale - 1) > 0.01:
        src = cv2.resize(src, (max(1, int(src.shape[1] * scale)), max(1, int(src.shape[0] * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = src.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(W, x0 + w), min(H, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return
    s = src[y1 - y0:y2 - y0, x1 - x0:x2 - x0]
    al = (s[:, :, 3:4].astype(np.uint16) * int(a * 255)) // 255
    roi = dst[y1:y2, x1:x2]
    roi[:] = ((s[:, :, :3].astype(np.uint16) * al + roi.astype(np.uint16) * (255 - al)) // 255).astype(np.uint8)


def add(dst, src_rgb, a=1.0):
    cv2.addWeighted(dst, 1.0, src_rgb, a, 0, dst)


def ease(t):
    t = min(max(t, 0), 1); return 1 - (1 - t) ** 3


def back(t):
    t = min(max(t, 0), 1); c = 1.6; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


# ---------------- static layers ----------------
def make_bg(tint, glow=(85, 45, 10), top=(25, 4, 12), bot=(18, 3, 8)):
    y = np.linspace(0, 1, H)[:, None]
    top, mid, bot = np.array(top), np.array(tint), np.array(bot)
    c = np.where(y < 0.45, top + (mid - top) * (y / 0.45), mid + (bot - mid) * ((y - 0.45) / 0.55))
    img = np.repeat(c[:, None, :], W, axis=1).reshape(H, W, 3)
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt((xx - W / 2) ** 2 + ((yy - 760) * 0.8) ** 2) / 900
    img = img + (np.clip(1 - r, 0, 1) ** 2)[:, :, None] * np.array(glow)
    v = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    img = img * np.clip(1.25 - v * 1.1, 0.35, 1)[:, :, None]
    return np.clip(img, 0, 255).astype(np.uint8)[:, :, ::-1].copy()[:, :, ::-1]


def make_mandala(S=1000, col=(230, 160, 50)):
    im = Image.new("L", (S * 2, S * 2), 0); d = ImageDraw.Draw(im); C = S
    for ring, (n, r1, r2, wdt) in enumerate([(12, 200, 330, 6), (24, 360, 520, 5), (36, 560, 760, 4), (48, 800, 960, 3)]):
        for i in range(n):
            a = 2 * math.pi * i / n
            pts = []
            for s in np.linspace(-1, 1, 30):
                rr = r1 + (r2 - r1) * (1 - s * s)
                aa = a + s * math.pi / n * 0.9
                pts.append((C + math.cos(aa) * (r1 + (rr - r1)), C + math.sin(aa) * (r1 + (rr - r1))))
            d.line(pts + [pts[0]], fill=255, width=wdt)
            d.ellipse([C + math.cos(a) * r2 - 10, C + math.sin(a) * r2 - 10, C + math.cos(a) * r2 + 10, C + math.sin(a) * r2 + 10], outline=200, width=3)
        d.ellipse([C - r1, C - r1, C + r1, C + r1], outline=180, width=3)
    for rr in (120, 150, 980):
        d.ellipse([C - rr, C - rr, C + rr, C + rr], outline=220, width=4)
    im = im.resize((S, S), Image.LANCZOS)
    a = np.array(im).astype(np.float32) / 255
    rgb = np.zeros((S, S, 3), np.float32); rgb[:] = (40, 150, 230)  # BGR-ish order handled later -> we keep RGB
    rgb[:] = col
    return (rgb * a[:, :, None] * 0.55).astype(np.uint8)


def make_rays(col=(255, 190, 90)):
    im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im); cx, cy = W // 2, 700
    for i in range(18):
        a = 2 * math.pi * i / 18
        d.polygon([(cx, cy), (cx + math.cos(a - 0.06) * 2200, cy + math.sin(a - 0.06) * 2200),
                   (cx + math.cos(a + 0.06) * 2200, cy + math.sin(a + 0.06) * 2200)], fill=40)
    im = im.filter(ImageFilter.GaussianBlur(30))
    a = np.array(im).astype(np.float32) / 255
    return (np.array(col, np.float32) * a[:, :, None]).astype(np.uint8)


def make_diya(scale=1.0):
    w, h = int(260 * scale), int(330 * scale)
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); s = 2 * scale
    base_y = 230 * s
    d.chord([20 * s, base_y - 70 * s, 240 * s, base_y + 90 * s], 0, 180, fill=(170, 70, 20, 255), outline=(255, 190, 80, 255), width=int(4 * s))
    d.ellipse([20 * s, base_y - 30 * s, 240 * s, base_y + 20 * s], fill=(120, 45, 15, 255), outline=(255, 200, 90, 255), width=int(4 * s))
    for i in range(7):
        x = 45 * s + i * 28 * s
        d.ellipse([x, base_y + 30 * s, x + 12 * s, base_y + 42 * s], fill=(255, 210, 110, 255))
    return np.array(im.resize((w, h), Image.LANCZOS))


def flame(sz, t, seed):
    f = 0.85 + 0.15 * math.sin(t * 11 + seed) + 0.05 * math.sin(t * 23 + seed * 2)
    w, h = int(60 * sz), int(140 * sz * f)
    im = Image.new("RGBA", (w * 3, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); cx = w * 1.5
    sway = math.sin(t * 7 + seed) * 6 * sz
    d.polygon([(cx - w / 2, h * 1.6), (cx + sway, h * 0.4), (cx + w / 2, h * 1.6)], fill=(255, 150, 30, 255))
    d.ellipse([cx - w / 2, h * 1.25, cx + w / 2, h * 1.9], fill=(255, 150, 30, 255))
    d.polygon([(cx - w / 4, h * 1.65), (cx + sway * 0.6, h * 0.9), (cx + w / 4, h * 1.65)], fill=(255, 245, 190, 255))
    d.ellipse([cx - w / 4, h * 1.45, cx + w / 4, h * 1.85], fill=(255, 245, 190, 255))
    g = im.filter(ImageFilter.GaussianBlur(int(12 * sz)))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(g); out.alpha_composite(g); out.alpha_composite(im)
    return np.array(out)


def icon(kind, s=150):
    im = Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); S2 = s * 2
    gold = (255, 206, 84, 255)
    d.ellipse([8, 8, S2 - 8, S2 - 8], fill=(90, 15, 25, 230), outline=gold, width=8)
    if kind == "diya":
        d.chord([S2 * .2, S2 * .45, S2 * .8, S2 * .85], 0, 180, fill=(220, 110, 30, 255), outline=gold, width=6)
        d.polygon([(S2 * .43, S2 * .62), (S2 * .5, S2 * .22), (S2 * .57, S2 * .62)], fill=(255, 220, 120, 255))
    elif kind == "tulsi":
        for ang, ln in ((-35, .3), (35, .3), (-70, .22), (70, .22), (0, .32)):
            a = math.radians(ang - 90); cx, cy = S2 * .5 + math.cos(a) * S2 * .14, S2 * .62 + math.sin(a) * S2 * .14
            box = [cx - S2 * .09, cy - S2 * ln / 2, cx + S2 * .09, cy + S2 * ln / 2]
            leaf = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(leaf).ellipse(box, fill=(80, 190, 90, 255))
            im.alpha_composite(leaf.rotate(-ang, center=(cx, cy)))
        d = ImageDraw.Draw(im); d.line([(S2 * .5, S2 * .85), (S2 * .5, S2 * .55)], fill=(60, 140, 60, 255), width=8)
    elif kind == "book":
        d.polygon([(S2 * .18, S2 * .3), (S2 * .5, S2 * .38), (S2 * .5, S2 * .78), (S2 * .18, S2 * .7)], fill=(255, 236, 200, 255), outline=gold)
        d.polygon([(S2 * .82, S2 * .3), (S2 * .5, S2 * .38), (S2 * .5, S2 * .78), (S2 * .82, S2 * .7)], fill=(255, 226, 180, 255), outline=gold)
        for i in range(4):
            y = S2 * (.42 + i * .07)
            d.line([(S2 * .24, y), (S2 * .44, y + S2 * .02)], fill=(150, 60, 20, 255), width=4)
            d.line([(S2 * .56, y + S2 * .02), (S2 * .76, y)], fill=(150, 60, 20, 255), width=4)
    elif kind == "lota":
        d.ellipse([S2 * .25, S2 * .38, S2 * .75, S2 * .82], fill=(210, 140, 50, 255), outline=gold, width=6)
        d.rectangle([S2 * .4, S2 * .26, S2 * .6, S2 * .42], fill=(210, 140, 50, 255), outline=gold, width=6)
        for i in range(3):
            x = S2 * (.36 + i * .14); d.ellipse([x - 10, S2 * .12, x + 10, S2 * .2], fill=(120, 190, 255, 255))
    elif kind == "bowl":
        d.chord([S2 * .18, S2 * .3, S2 * .82, S2 * .82], 0, 180, fill=(200, 130, 50, 255), outline=gold, width=6)
        for i in range(14):
            x = S2 * (.3 + (i % 7) * .07); y = S2 * (.5 - (i // 7) * .05 - abs(i % 7 - 3) * .015)
            d.ellipse([x - 10, y - 6, x + 10, y + 6], fill=(255, 250, 235, 255))
    elif kind == "fruit":
        for cx, cy, r, c in ((.38, .58, .17, (220, 50, 40, 255)), (.62, .58, .17, (250, 170, 30, 255)), (.5, .42, .15, (120, 190, 60, 255))):
            d.ellipse([S2 * (cx - r), S2 * (cy - r), S2 * (cx + r), S2 * (cy + r)], fill=c, outline=gold, width=4)
    elif kind == "mala":
        for i in range(24):
            a = 2 * math.pi * i / 24; x, y = S2 * (.5 + .27 * math.cos(a)), S2 * (.46 + .27 * math.sin(a))
            d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=(170, 90, 40, 255))
        d.polygon([(S2 * .45, S2 * .74), (S2 * .55, S2 * .74), (S2 * .5, S2 * .9)], fill=(230, 60, 40, 255))
    elif kind == "peepal":
        pts = []
        for k in range(181):
            th = math.pi * 2 * k / 180
            x = 16 * math.sin(th) ** 3
            y = (13 * math.cos(th) - 5 * math.cos(2 * th) - 2 * math.cos(3 * th) - math.cos(4 * th))
            pts.append((x, y))
        sc = S2 * .023
        P = [(S2 * .5 + x * sc, S2 * .42 - y * sc * 1.05) for x, y in pts]
        tipi = max(range(len(P)), key=lambda j: P[j][1])
        P = P[:tipi] + [(S2 * .5, S2 * .88)] + P[tipi + 1:]
        d.polygon(P, fill=(90, 185, 80, 255), outline=(40, 120, 40, 255))
        d.line([(S2 * .5, S2 * .3), (S2 * .5, S2 * .86)], fill=(40, 120, 40, 255), width=6)
        for j in range(4):
            y = S2 * (.36 + j * .1); w = .2 - j * .04
            d.line([(S2 * .5, y + S2 * .06), (S2 * (.5 - w), y)], fill=(40, 120, 40, 255), width=4)
            d.line([(S2 * .5, y + S2 * .06), (S2 * (.5 + w), y)], fill=(40, 120, 40, 255), width=4)
        d.line([(S2 * .5, S2 * .3), (S2 * .5, S2 * .14)], fill=(60, 140, 60, 255), width=8)
    elif kind == "sun":
        for i in range(12):
            a = 2 * math.pi * i / 12
            d.polygon([(S2 * (.5 + .3 * math.cos(a - .12)), S2 * (.5 + .3 * math.sin(a - .12))), (S2 * (.5 + .42 * math.cos(a)), S2 * (.5 + .42 * math.sin(a))),
                       (S2 * (.5 + .3 * math.cos(a + .12)), S2 * (.5 + .3 * math.sin(a + .12)))], fill=(255, 170, 30, 255))
        d.ellipse([S2 * .26, S2 * .26, S2 * .74, S2 * .74], fill=(255, 200, 50, 255), outline=(255, 240, 150, 255), width=6)
    elif kind == "kite":
        d.polygon([(S2 * .5, S2 * .14), (S2 * .78, S2 * .44), (S2 * .5, S2 * .74), (S2 * .22, S2 * .44)], fill=(230, 50, 70, 255), outline=gold)
        d.line([(S2 * .5, S2 * .14), (S2 * .5, S2 * .74)], fill=(255, 255, 255, 255), width=5); d.line([(S2 * .22, S2 * .44), (S2 * .78, S2 * .44)], fill=(255, 255, 255, 255), width=5)
        d.line([(S2 * .5, S2 * .74), (S2 * .44, S2 * .82), (S2 * .54, S2 * .9)], fill=(255, 255, 255, 255), width=5)
    elif kind == "moon":
        d.ellipse([S2 * .22, S2 * .22, S2 * .78, S2 * .78], fill=(245, 245, 230, 255))
        d.ellipse([S2 * .36, S2 * .36, S2 * .46, S2 * .46], fill=(215, 215, 200, 255))
        d.ellipse([S2 * .52, S2 * .55, S2 * .6, S2 * .63], fill=(215, 215, 200, 255))
    return np.array(im.resize((s, s), Image.LANCZOS))


def big_book(s=520):
    """open Gita with om, flute and peacock feather."""
    im = Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); S2 = s * 2
    gold = (255, 206, 84, 255)
    d.polygon([(S2 * .06, S2 * .42), (S2 * .5, S2 * .5), (S2 * .5, S2 * .92), (S2 * .06, S2 * .82)], fill=(255, 236, 200, 255), outline=gold, width=8)
    d.polygon([(S2 * .94, S2 * .42), (S2 * .5, S2 * .5), (S2 * .5, S2 * .92), (S2 * .94, S2 * .82)], fill=(255, 226, 180, 255), outline=gold, width=8)
    for i in range(6):
        y = S2 * (.56 + i * .05)
        d.line([(S2 * .12, y), (S2 * .44, y + S2 * .025)], fill=(170, 80, 30, 255), width=5)
        d.line([(S2 * .56, y + S2 * .025), (S2 * .88, y)], fill=(170, 80, 30, 255), width=5)
    # flute
    d.line([(S2 * .12, S2 * .34), (S2 * .88, S2 * .22)], fill=(200, 120, 40, 255), width=int(S2 * .03))
    for i in range(6):
        x = S2 * (.3 + i * .08); y = S2 * .34 - (x - S2 * .12) * (.12 / .76)
        d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(60, 20, 10, 255))
    # peacock feather
    cx, cy = S2 * .74, S2 * .12
    d.line([(S2 * .62, S2 * .4), (cx, cy)], fill=(60, 140, 80, 255), width=6)
    for rr, c in ((70, (40, 150, 90, 255)), (48, (40, 110, 200, 255)), (28, (240, 200, 60, 255)), (14, (20, 30, 110, 255))):
        d.ellipse([cx - rr * .8, cy - rr, cx + rr * .8, cy + rr], fill=c)
    om = font("rozha", int(s * .28))
    d.text((S2 * .5, S2 * .66), "ॐ", font=om, fill=(200, 50, 30, 255), anchor="mm")
    return np.array(im.resize((s, s), Image.LANCZOS))


def card(w, h, fill=(80, 12, 22, 225), border=(255, 206, 84, 255), r=40, bw=6):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([bw, bw, w - bw, h - bw], r, fill=fill, outline=border, width=bw)
    d.rounded_rectangle([bw * 3, bw * 3, w - bw * 3, h - bw * 3], r - 10, outline=(255, 206, 84, 90), width=2)
    return np.array(im)


# ---------------- audio ----------------
def tanpura(dur, base=130.81):
    n = int(dur * SR); out = np.zeros(n, np.float32)
    notes = [base * 1.5 / 2 * 2, base * 2, base * 2, base]  # Pa, Sa', Sa', Sa
    period = 3.2
    t = 0.0; i = 0
    while t < dur:
        f = notes[i % 4]; L = int(min(4.0, dur - t) * SR); s = np.arange(L) / SR
        env = np.exp(-s * 0.9) * (1 - np.exp(-s * 40))
        sig = sum((0.6 / k) * np.sin(2 * np.pi * f * k * s + 0.3 * np.sin(2 * np.pi * 0.5 * s)) for k in range(1, 9))
        st = int(t * SR); out[st:st + L] += (sig * env * 0.18).astype(np.float32)[:len(out) - st]
        t += period / 4; i += 1
    return out


def bell(f0=880, dur=3.0):
    s = np.arange(int(dur * SR)) / SR
    parts = [(1, 1), (2.76, .5), (5.4, .3), (8.93, .15)]
    sig = sum(a * np.sin(2 * np.pi * f0 * r * s) * np.exp(-s * (1.2 + r * .4)) for r, a in parts)
    return (sig * 0.25).astype(np.float32)


# ---------------- scene ----------------
class Scene:
    def __init__(self, kind, d, dur, voice):
        self.k, self.d, self.dur = kind, d, dur
        k = kind
        self.L = {}
        if k == "title":
            self.L["badge"] = ctext(d["badge"], 58, "cream", "mukta", glow=False)
            self.L["badge_card"] = card(self.L["badge"].shape[1] + 40, 120, fill=(150, 25, 30, 235), r=60)
            self.L["lines"] = [ctext(t, sz, c, fn) for t, sz, c, fn in d["lines"]]
            self.L["sub"] = ctext(d["sub"], 64, "white", "mukta")
        elif k == "duo":
            self.L["a"] = ctext(d["a"], 110, "gold", "rozha"); self.L["b"] = ctext(d["b"], 110, "saffron", "rozha")
            self.L["card"] = card(880, 400); self.L["plus"] = ctext("+", 160, "white", "mukta")
            self.L["foot"] = ctext(d["foot"], 60, "cream", "mukta")
        elif k == "gita":
            self.L["book"] = big_book(640); self.L["t"] = ctext(d["title"], 120, "gold", "rozha")
            self.L["s"] = ctext(d["sub"], 56, "cream", "mukta")
        elif k == "katha":
            self.L["t"] = ctext(d["title"], 140, "gold", "rozha")
            self.L["card"] = card(960, 760, fill=(250, 230, 190, 240), border=(170, 90, 30, 255))
            self.L["ls"] = [ctext(l, 66, (110, 30, 10), "mukta", glow=False) for l in d["lines"]]
        elif k == "time":
            self.L["t"] = ctext(d["title"], 140, "gold", "rozha")
            self.L["rows"] = [(ctext(a, 52, "cream", "mukta", glow=False), ctext(b, 84, "gold", "rozha"), ctext(c, 92, "white", "mukta"))
                              for a, b, c in d["rows"]]
            self.L["card"] = card(920, 360)
        elif k == "parana":
            self.L["t"] = ctext(d["title"], 150, "gold", "rozha"); self.L["date"] = ctext(d["date"], 120, "saffron", "rozha")
            self.L["time"] = ctext(d["time"], 100, "white", "mukta"); self.L["note"] = ctext(d["note"], 40, "cream", "muktab", maxw=W - 140)
        elif k == "list":
            self.L["t"] = ctext(d["title"], 130, "gold", "rozha")
            self.L["items"] = [(icon(ic, 170), ctext(tx, 68, "white", "mukta", maxw=700)) for ic, tx in d["items"]]
            self.L["card"] = card(960, 220)
        elif k == "trinity":
            self.L["t"] = ctext(d["title"], 120, "gold", "rozha")
            self.L["names"] = [ctext(n, 62, "white", "mukta") for n in d["names"]]
            self.L["med"] = [ctext(g, 120, "gold", "rozha", glow=False) for g in d["glyphs"]]
            self.L["sub"] = ctext(d["sub"], 58, "cream", "mukta")
            self.L["ring"] = card(300, 300, fill=(40, 20, 60, 235), r=150)
        elif k == "feature":
            self.L["ic"] = icon(d["icon"], 420); self.L["t"] = ctext(d["title"], 130, "gold", "rozha")
            self.L["s"] = ctext(d["sub"], 60, "cream", "mukta")
        elif k == "outro":
            self.L["big"] = ctext(d["big"], 190, "gold", "rozha"); self.L["line"] = ctext(d["line"].replace("🙏", "").strip(), 66, "white", "mukta")
            self.L["ch"] = ctext(d.get("channel", "Julie Bhakti Sagar"), 70, "cream", "muktab")
            self.L["sub"] = ctext("SUBSCRIBE", 64, "white", "mukta", glow=False)
            self.L["subcard"] = card(520, 130, fill=(200, 25, 35, 255), border=(255, 255, 255, 255), r=65)
        # subtitles: split narration into chunks
        parts = [p.strip() for p in voice.replace("।", "।|").replace(",", ",|").split("|") if p.strip()]
        tot = sum(len(p) for p in parts); acc = 0; self.subs = []
        for p in parts:
            st = acc / tot; acc += len(p); self.subs.append((st, acc / tot, ctext(p.rstrip(",").strip(), 54, "white", "muktab", glow=False, maxw=W - 140)))

    def draw(self, img, f):
        t = f / FPS; d, L = self.d, self.L; k = self.k
        if k == "title":
            blit(img, L["badge_card"], W / 2, 330, ease(t / .4)); blit(img, L["badge"], W / 2, 330, ease(t / .4))
            for i, ln in enumerate(L["lines"]):
                sc = 1.0 + 0.03 * math.sin(t * 2.5)
                blit(img, ln, W / 2, 640 + i * 250, ease((t - .25 - i * .25) / .5), back((t - .25 - i * .25) / .6) * sc)
            blit(img, L["sub"], W / 2, 1180, ease((t - 1.0) / .5))
        elif k == "duo":
            for i, (key, y) in enumerate((("a", 520), ("b", 1000))):
                x = W / 2 + (1 - ease((t - i * .5) / .6)) * (-1 if i == 0 else 1) * 900
                blit(img, L["card"], x, y); blit(img, L[key], x, y)
            blit(img, L["plus"], W / 2, 760, ease((t - 1.0) / .4), back((t - 1.0) / .5))
            blit(img, L["foot"], W / 2, 1300, ease((t - 1.6) / .5))
        elif k == "gita":
            blit(img, L["book"], W / 2, 720 + 10 * math.sin(t * 2), ease(t / .6), 0.85 + 0.15 * back(t / .8))
            blit(img, L["t"], W / 2, 1160, ease((t - .6) / .5)); blit(img, L["s"], W / 2, 1290, ease((t - 1.1) / .5))
        elif k == "katha":
            blit(img, L["t"], W / 2, 330, ease(t / .4), back(t / .5))
            blit(img, L["card"], W / 2, 860, ease((t - .2) / .5))
            n = len(L["ls"])
            for i, l in enumerate(L["ls"]):
                st = .4 + i * (self.dur - 1.5) / n
                blit(img, l, W / 2 + (1 - ease((t - st) / .5)) * 60, 610 + i * 170, ease((t - st) / .5))
        elif k == "time":
            blit(img, L["t"], W / 2, 330, ease(t / .4), back(t / .5))
            for i, (a, b, c) in enumerate(L["rows"]):
                y = 680 + i * 420; st = .3 + i * 1.6; e = ease((t - st) / .5)
                blit(img, L["card"], W / 2, y, e, .9 + .1 * e)
                blit(img, a, W / 2, y - 120, e); blit(img, b, W / 2, y - 20, e); blit(img, c, W / 2, y + 100, e)
        elif k == "parana":
            cy = 700; r = int(180 + 10 * math.sin(t * 2))
            sun = np.zeros_like(img); cv2.circle(sun, (W // 2, cy), r, (255, 170, 60), -1, cv2.LINE_AA)
            sun = cv2.GaussianBlur(sun, (0, 0), 25); add(img, sun, ease(t / .8))
            cv2.circle(img, (W // 2, cy), int(r * .55), (255, 220, 130), -1, cv2.LINE_AA)
            blit(img, L["t"], W / 2, 320, ease(t / .4), back(t / .5))
            blit(img, L["date"], W / 2, 1000, ease((t - .5) / .5), back((t - .5) / .6))
            blit(img, L["time"], W / 2, 1160, ease((t - 1.0) / .5)); blit(img, L["note"], W / 2, 1300, ease((t - 2.0) / .5))
        elif k == "list":
            blit(img, L["t"], W / 2, 330, ease(t / .4), back(t / .5))
            for i, (ic, tx) in enumerate(L["items"]):
                n = len(L["items"]); st = .5 + i * (self.dur - 1.5) / n; e = ease((t - st) / .5); y = 620 + i * (270 if n <= 3 else 215)
                blit(img, L["card"], W / 2 + (1 - e) * 1000, y); blit(img, ic, 210 + (1 - e) * 1000, y, 1, back((t - st) / .6))
                blit(img, tx, 600 + (1 - e) * 1000, y)
        elif k == "trinity":
            blit(img, L["t"], W / 2, 330, ease(t / .4), back(t / .5))
            for i, (ring, nm, g) in enumerate(zip([L["ring"]] * 3, L["names"], L["med"])):
                x = (220, 540, 860)[i]; y = 760 if i != 1 else 680; st = .4 + i * .5; e = ease((t - st) / .5)
                blit(img, ring, x, y, e, back((t - st) / .6)); blit(img, g, x, y - 5, e, back((t - st) / .6))
                blit(img, nm, x, y + 210, e)
            blit(img, L["sub"], W / 2, 1220, ease((t - 2.0) / .5))
        elif k == "feature":
            blit(img, L["ic"], W / 2, 700 + 12 * math.sin(t * 2), ease(t / .5), back(t / .7))
            blit(img, L["t"], W / 2, 1060, ease((t - .5) / .5)); blit(img, L["s"], W / 2, 1210, ease((t - 1.0) / .5))
        elif k == "outro":
            blit(img, L["big"], W / 2, 600, ease(t / .5), back(t / .7) * (1 + .03 * math.sin(t * 3)))
            blit(img, L["ch"], W / 2, 820, ease((t - .6) / .5))
            blit(img, L["line"], W / 2, 980, ease((t - 1.0) / .5))
            pul = 1 + .05 * math.sin(t * 6)
            blit(img, L["subcard"], W / 2, 1200, ease((t - 1.5) / .4), pul); blit(img, L["sub"], W / 2, 1200, ease((t - 1.5) / .4), pul)
        # subtitle band
        p = t / self.dur
        for st, en, im in self.subs:
            if st <= p < en:
                h = im.shape[0]; y = 1560
                band = img[y - h // 2 - 10:y + h // 2 + 10]
                band[:] = (band.astype(np.uint16) * 90 // 255).astype(np.uint8)
                blit(img, im, W / 2, y)


def main(modname, stills=False):
    m = importlib.import_module(modname)
    os.makedirs(m.WORK, exist_ok=True)
    TH = getattr(m, "THEME", {})
    rng = np.random.default_rng(7)
    bg = make_bg(TH.get("tint", (150, 40, 20)), TH.get("glow", (85, 45, 10)), TH.get("top", (25, 4, 12)), TH.get("bot", (18, 3, 8)))
    kites = [(rng.uniform(80, W - 80), rng.uniform(120, 1300), rng.uniform(0, 6), c) for c in ((230, 40, 60), (40, 120, 230), (250, 190, 20), (40, 170, 90), (200, 60, 200), (250, 110, 30))] if TH.get("kites") else []
    mand = make_mandala(1000, TH.get("mandala", (230, 160, 50))); rays = make_rays(TH.get("rays", (255, 190, 90)))
    night = TH.get("night", False)
    if night:
        mw = np.zeros((H, W, 3), np.uint8); cv2.circle(mw, (W // 2, 760), 330, (200, 210, 255), -1, cv2.LINE_AA)
        moonglow = cv2.GaussianBlur(mw, (0, 0), 60)
        stars = [(rng_x, rng_y) for rng_x, rng_y in zip(np.random.default_rng(3).uniform(0, W, 140), np.random.default_rng(4).uniform(0, H * .75, 140))]
    diya = make_diya(1.0)
    sparks = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(20, 70), rng.uniform(1.5, 4), rng.uniform(0, 6)) for _ in range(70)]
    petals = [(rng.uniform(0, W), rng.uniform(-H, 0), rng.uniform(60, 140), rng.uniform(14, 26), rng.uniform(0, 6)) for _ in range(16)]
    voices, durs = [], []
    for i in range(len(m.S)):
        a, sr = sf.read(f"{m.WORK}/v{i:02d}.wav"); assert sr == SR
        voices.append(a.astype(np.float32)); durs.append(len(a) / SR + 0.45)
    durs[0] += 0.3; durs[-1] += 1.2
    scenes = [Scene(k, d, dur, v) for (v, k, d), dur in zip(m.S, durs)]
    total = sum(durs)
    # audio
    n = int(total * SR) + SR; mix = np.zeros(n, np.float32)
    mix += tanpura(total + 1)[:n] * 0.55
    t0 = 0.3
    for i, (a, dur) in enumerate(zip(voices, durs)):
        st = int((t0 + 0.15) * SR) if i == 0 else int(t0 * SR)
        mix[st:st + len(a)] += a * 1.0
        b = bell(880 if i % 2 == 0 else 1046, 3.0) * (0.9 if i in (0, len(voices) - 1) else 0.45)
        bs = int(max(0, t0 - 0.05) * SR); mix[bs:bs + len(b)] += b[:max(0, n - bs)]
        t0 += dur
    mix /= max(1e-6, np.abs(mix).max()) / 0.9
    wav = f"{m.WORK}/mix.wav"; sf.write(wav, mix, SR)
    # video
    out = os.environ.get("GF_OUT", "/data/out") + f"/{m.OUTNAME}.mp4"; os.makedirs(os.environ.get("GF_OUT", "/data/out"), exist_ok=True)
    if not stills:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                              stdin=subprocess.PIPE)
    gf = 0; MS = 1000
    for si, sc in enumerate(scenes):
        nf = int(sc.dur * FPS)
        frames = range(nf) if not stills else [int(nf * .15), int(nf * .7)]
        for f in frames:
            T = (gf + f) / FPS
            img = bg.copy()
            R = cv2.getRotationMatrix2D((W / 2, 1100), T * 4, 1.0)
            add(img, cv2.warpAffine(rays, R, (W, H)), 0.9)
            M = cv2.getRotationMatrix2D((MS / 2, MS / 2), T * 6, 1.0 + 0.02 * math.sin(T))
            mr = cv2.warpAffine(mand, M, (MS, MS))
            y0 = 760 - MS // 2 + 0; x0 = (W - MS) // 2
            if night:
                add(img, moonglow, 0.55)
                for j, (sx, sy) in enumerate(stars):
                    tw = 0.5 + 0.5 * math.sin(T * 2 + j)
                    c = int(150 + 105 * tw); cv2.circle(img, (int(sx), int(sy)), 1 + (j % 3 == 0), (c, c, 255), -1, cv2.LINE_AA)
            add(img[y0:y0 + MS, x0:x0 + MS], mr, 0.7)
            # sparks
            sp = np.zeros((H // 2, W // 2, 3), np.uint8)
            for x, y, vy, r, ph in sparks:
                yy = (y - T * vy) % H; xx = x + 18 * math.sin(T + ph)
                cv2.circle(sp, (int(xx / 2), int(yy / 2)), max(1, int(r / 2)), (255, int(200 + 40 * math.sin(T * 3 + ph)), 120), -1, cv2.LINE_AA)
            sp = cv2.GaussianBlur(sp, (0, 0), 1.2); add(img, cv2.resize(sp, (W, H)), 0.9)
            for kx, ky, ph, kc in kites:
                x = kx + 60 * math.sin(T * .5 + ph); y = ky + 40 * math.sin(T * .8 + ph * 2); r = 46
                a = math.sin(T * 1.3 + ph) * .25
                pts = [(x + r * math.sin(a + q) * (1 if q % 3.14 < 1 else .8), y - r * math.cos(a + q) * 1.2) for q in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
                cv2.fillPoly(img, [np.int32(pts)], kc, cv2.LINE_AA)
                cv2.line(img, np.int32(pts[0]).tolist(), np.int32(pts[2]).tolist(), (255, 255, 255), 2, cv2.LINE_AA)
                tail = [(int(pts[2][0] + 18 * math.sin(T * 3 + ph + i * .7) * i / 3), int(pts[2][1] + i * 22)) for i in range(8)]
                cv2.polylines(img, [np.int32(tail)], False, (255, 255, 255), 2, cv2.LINE_AA)
                for i in (3, 6):
                    cv2.circle(img, tail[i], 6, kc, -1, cv2.LINE_AA)
            # petals
            for x, y, vy, r, ph in petals:
                yy = (y + T * vy) % (H + 200) - 100; xx = x + 50 * math.sin(T * .8 + ph)
                ang = (T * 60 + ph * 50) % 360
                pc1, pc2 = ((250, 250, 245), (255, 220, 120)) if night else ((255, 140, 20), (255, 190, 60))
                cv2.ellipse(img, (int(xx), int(yy)), (int(r), int(r * .55)), ang, 0, 360, pc1, -1, cv2.LINE_AA)
                cv2.ellipse(img, (int(xx), int(yy)), (int(r * .5), int(r * .25)), ang, 0, 360, pc2, -1, cv2.LINE_AA)
            sc.draw(img, f)
            # diyas at bottom corners
            for dx in (150, W - 150):
                fl = flame(0.9, T, dx)
                blit(img, fl, dx, 1720, 1.0)
                blit(img, diya, dx, 1800)
            # scene fade
            if f < 6:
                img[:] = (img.astype(np.uint16) * (f + 4) // 10).astype(np.uint8)
            if stills:
                cv2.imwrite(f"{m.WORK}/still_{si:02d}_{f}.jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])
            else:
                ff.stdin.write(img.tobytes())
        gf += nf
    if not stills:
        ff.stdin.close(); ff.wait(); print("DONE", out, round(total, 1))
    else:
        print("STILLS", m.WORK)


if __name__ == "__main__":
    main(sys.argv[1], "--stills" in sys.argv)

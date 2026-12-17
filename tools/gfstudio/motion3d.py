"""GLOBAL FUNN 3D motion-graphics engine (16:9). Real perspective projection: orbit/dolly camera,
rotating globe with lat/lon markers, icosphere orbs, 3D boxes, textured 3D cards (warpPerspective),
extruded 3D text, perspective grid floor, depth particles, bloom, light sweeps, tech score + whooshes.
Renders at 1920x1080; final is upscaled to 3840x2160.  Usage: python3 motion3d.py <content> [--stills]"""
import os, sys, math, importlib, subprocess
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.environ.get("GF_APP", "/app")); sys.path.insert(0, os.environ.get("GF_TOPICS", "/app/topics"))
import bhakti_short as bs
W, H, FPS, SR = 1920, 1080, 30, 24000
bs.W, bs.H = W, H
bs.FONTS["inter"] = os.environ.get("GF_APP", "/app") + "/fonts/Inter-Black.otf"
bs.FONTS["interb"] = os.environ.get("GF_APP", "/app") + "/fonts/Inter-Bold.otf"
bs.COL.update({"cyan": (80, 220, 255), "mag": (255, 80, 200), "amber": (255, 190, 60), "red": (255, 70, 80), "green": (60, 230, 140)})
from bhakti_short import blit, add, ease, back, card
from bhakti_short import ctext as _ctext


def ctext(t, size, color="gold", fname="rozha", **kw):
    if fname in ("inter", "interb") and any('\u0900' <= ch <= '\u097f' for ch in t):
        fname = "mukta" if fname == "inter" else "muktab"
    return _ctext(t, size, color, fname, **kw)

CY, MAG, AMB, WHITE, RED, GRN = (80, 220, 255), (255, 80, 200), (255, 190, 60), (245, 248, 255), (255, 70, 80), (60, 230, 140)
FX = (W / 2) / math.tan(math.radians(50) / 2)


# ---------------- camera / projection ----------------
class Cam:
    def __init__(self, eye, target=(0, 0, 0)):
        self.set(eye, target)

    def set(self, eye, target=(0, 0, 0)):
        e, t = np.array(eye, float), np.array(target, float)
        f = t - e; f /= np.linalg.norm(f)
        r = np.cross([0, 1, 0], f); r /= np.linalg.norm(r)
        u = np.cross(f, r)
        self.e, self.R = e, np.stack([r, u, f])

    def proj(self, P):
        P = np.atleast_2d(np.asarray(P, float))
        C = (P - self.e) @ self.R.T
        z = np.maximum(C[:, 2], 1e-3)
        return np.stack([W / 2 + FX * C[:, 0] / z, H / 2 - FX * C[:, 1] / z], 1), C[:, 2]


def orbit(a, r=10, y=2.0, tgt=(0, 0, 0)):
    return Cam((tgt[0] + r * math.sin(a), tgt[1] + y, tgt[2] - r * math.cos(a)), tgt)


def rotY(P, a):
    c, s = math.cos(a), math.sin(a)
    return P @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]).T


def rotX(P, a):
    c, s = math.cos(a), math.sin(a)
    return P @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]]).T


# ---------------- primitives ----------------
def glow_layer():
    return np.zeros((H // 2, W // 2, 3), np.uint8)


def apply_glow(img, gl, amt=1.0, sig=6):
    add(img, cv2.resize(cv2.GaussianBlur(gl, (0, 0), sig), (W, H)), amt)


def draw_grid(img, cam, y=-2.2, col=(40, 120, 200), span=30, step=1.5, scroll=0.0):
    for i in np.arange(-span, span + .01, step):
        for a, b in (((i, y, -span + (scroll % step)), (i, y, span)), ((-span, y, i + (scroll % step)), (span, y, i + (scroll % step)))):
            p, z = cam.proj([a, b])
            if (z > .2).all():
                fade = max(0.0, 1 - min(z) / 40)
                c = tuple(int(v * (0.25 + 0.75 * fade)) for v in col)
                cv2.line(img, tuple(np.int32(p[0])), tuple(np.int32(p[1])), c, 1, cv2.LINE_AA)


def sphere_lines(r=2.4, nlat=9, nlon=14, seg=48):
    lines = []
    for la in np.linspace(-80, 80, nlat):
        th = np.linspace(0, 2 * np.pi, seg); phi = math.radians(la)
        lines.append(np.stack([r * math.cos(phi) * np.cos(th), np.full(seg, r * math.sin(phi)), r * math.cos(phi) * np.sin(th)], 1))
    for lo in np.linspace(0, 180, nlon, endpoint=False):
        ph = np.linspace(-np.pi / 2, np.pi / 2, seg); l = math.radians(lo)
        lines.append(np.stack([r * np.cos(ph) * math.cos(l), r * np.sin(ph), r * np.cos(ph) * math.sin(l)], 1))
    return lines


def latlon(la, lo, r):
    a, b = math.radians(la), math.radians(lo)
    return np.array([r * math.cos(a) * math.cos(b), r * math.sin(a), r * math.cos(a) * math.sin(b)])


def draw_globe(img, gl, cam, ang, r=2.4, center=(0, 0, 0), col=CY, tilt=0.35):
    c = np.array(center)
    for L in sphere_lines(r):
        P = rotX(rotY(L, ang), tilt) + c
        p, z = cam.proj(P)
        front = ((P - c) @ (cam.e - c)) > 0
        for i in range(len(p) - 1):
            k = 1.0 if front[i] else 0.25
            cc = tuple(int(v * k) for v in col)
            cv2.line(img, tuple(np.int32(p[i])), tuple(np.int32(p[i + 1])), cc, 1, cv2.LINE_AA)
            if front[i]:
                cv2.line(gl, tuple(np.int32(p[i] / 2)), tuple(np.int32(p[i + 1] / 2)), cc, 1, cv2.LINE_AA)
    pc, _ = cam.proj(c); rr = FX * r / np.linalg.norm(cam.e - c)
    cv2.circle(gl, tuple(np.int32(pc[0] / 2)), int(rr / 2), tuple(int(v * .35) for v in col), 2, cv2.LINE_AA)


def ico(sub=1, r=1.0):
    t = (1 + 5 ** .5) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    V = [np.array(v, float) / np.linalg.norm(v) for v in V]
    for _ in range(sub):
        mid = {}; NF = []
        def m(a, b):
            k = tuple(sorted((a, b)))
            if k not in mid:
                v = V[a] + V[b]; V.append(v / np.linalg.norm(v)); mid[k] = len(V) - 1
            return mid[k]
        for a, b, c in F:
            ab, bc, ca = m(a, b), m(b, c), m(c, a); NF += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        F = NF
    E = set()
    for a, b, c in F:
        for x, y in ((a, b), (b, c), (c, a)):
            E.add(tuple(sorted((x, y))))
    return np.array(V) * r, list(E)


ICO = ico(1)


def draw_orb(img, gl, cam, pos, r, ang, col, core=True):
    V, E = ICO
    P = rotX(rotY(V * r, ang), ang * .6) + np.array(pos)
    p, z = cam.proj(P)
    if (z < .3).any():
        return
    for a, b in E:
        cv2.line(img, tuple(np.int32(p[a])), tuple(np.int32(p[b])), col, 1, cv2.LINE_AA)
        cv2.line(gl, tuple(np.int32(p[a] / 2)), tuple(np.int32(p[b] / 2)), col, 1, cv2.LINE_AA)
    if core:
        pc, zc = cam.proj(pos); rr = max(2, int(FX * r * .45 / zc[0]))
        cv2.circle(gl, tuple(np.int32(pc[0] / 2)), max(1, rr // 2), col, -1, cv2.LINE_AA)
        cv2.circle(img, tuple(np.int32(pc[0])), max(1, rr // 3), WHITE, -1, cv2.LINE_AA)


def box_faces(c, s, ang, angx=0.0):
    x, y, z = s[0] / 2, s[1] / 2, s[2] / 2
    V = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z], [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]])
    V = rotX(rotY(V, ang), angx) + np.array(c)
    F = [(0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0)]
    return V, F


def draw_box(img, cam, c, s, ang, col, angx=0.0, edge=None):
    V, F = box_faces(c, s, ang, angx)
    p, z = cam.proj(V)
    L = np.array([-.4, .7, -.6]); L /= np.linalg.norm(L)
    faces = []
    for f in F:
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); n /= np.linalg.norm(n) + 1e-9
        cen = V[list(f)].mean(0)
        if n @ (cam.e - cen) <= 0:
            continue
        sh = .35 + .65 * max(0, n @ L)
        faces.append((np.linalg.norm(cam.e - cen), f, sh))
    for _, f, sh in sorted(faces, reverse=True):
        pts = np.int32(p[list(f)])
        cv2.fillPoly(img, [pts], tuple(int(v * sh) for v in col), cv2.LINE_AA)
        cv2.polylines(img, [pts], True, edge or tuple(min(255, int(v * 1.2)) for v in col), 1, cv2.LINE_AA)
    return V, F


def quad(img, rgba, cam, center, w, ang=0.0, angx=0.0, alpha=1.0):
    """Place an RGBA image on a 3D plane (width w world units) centred at center, rotated yaw ang / pitch angx."""
    if alpha <= 0.01:
        return
    h = w * rgba.shape[0] / rgba.shape[1]
    C = np.array([[-w / 2, h / 2, 0], [w / 2, h / 2, 0], [w / 2, -h / 2, 0], [-w / 2, -h / 2, 0]])
    C = rotX(rotY(C, ang), angx) + np.array(center)
    p, z = cam.proj(C)
    if (z < .3).any():
        return
    x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    src = np.float32([[0, 0], [rgba.shape[1], 0], [rgba.shape[1], rgba.shape[0]], [0, rgba.shape[0]]])
    M = cv2.getPerspectiveTransform(src, np.float32(p - [x0, y0]))
    wpd = cv2.warpPerspective(rgba, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = (wpd[:, :, 3:4].astype(np.uint16) * int(alpha * 255)) // 255
    roi = img[y0:y1, x0:x1]
    roi[:] = ((wpd[:, :, :3].astype(np.uint16) * a + roi.astype(np.uint16) * (255 - a)) // 255).astype(np.uint8)


def extrude(t, size, top=(255, 255, 255), bot=(120, 200, 255), side=(20, 60, 110), depth=14, fname="inter", maxw=1800):
    """3D extruded title text as RGBA."""
    base = ctext(t, size, (255, 255, 255), fname, glow=False, maxw=maxw, stroke=0)
    a = base[:, :, 3]
    h, w = a.shape; pad = depth + 30
    out = np.zeros((h + pad * 2, w + pad * 2, 4), np.uint8)
    for i in range(depth, 0, -1):
        k = 0.45 + 0.55 * (1 - i / depth)
        lay = np.zeros_like(out); sl = (slice(pad + i, pad + i + h), slice(pad + i // 2, pad + i // 2 + w))
        lay[sl][:, :, :3] = tuple(int(v * k) for v in side); lay[sl][:, :, 3] = a
        m = lay[:, :, 3:4].astype(np.uint16)
        out[:, :, :3] = ((lay[:, :, :3] * m + out[:, :, :3] * (255 - m)) // 255).astype(np.uint8)
        out[:, :, 3] = np.maximum(out[:, :, 3], lay[:, :, 3])
    g = np.linspace(0, 1, h)[:, None, None]
    face = (np.array(top) * (1 - g) + np.array(bot) * g).astype(np.uint8).repeat(w, 1)
    m = a[:, :, None].astype(np.uint16)
    sl = (slice(pad, pad + h), slice(pad, pad + w))
    out[sl][:, :, :3] = ((face * m + out[sl][:, :, :3] * (255 - m)) // 255).astype(np.uint8)
    out[sl][:, :, 3] = np.maximum(out[sl][:, :, 3], a)
    # specular line
    hl = np.zeros((h, w), np.uint8); hl[int(h * .18):int(h * .26)] = 120
    hl = cv2.GaussianBlur(hl, (0, 0), 4) * (a > 0)
    out[sl][:, :, :3] = np.minimum(255, out[sl][:, :, :3].astype(np.int16) + hl[:, :, None]).astype(np.uint8)
    return out


def panel(w, h, col, title=None, lines=(), date=None, tsz=74, lsz=54):
    parts = []
    if title:
        parts.append((ctext(title, tsz, WHITE, "inter", glow=False, maxw=w - 100, stroke=0), -30, -10))
    if date:
        parts.append((ctext(date, 40, col, "interb", glow=False, maxw=w - 100, stroke=0), -30, -25))
    for ln in lines:
        parts.append((ctext("•  " + ln, lsz, (225, 232, 245), "mukta", glow=False, maxw=w - 110, stroke=0), -20, -18))
    hh = 70 + sum(im.shape[0] + gap for im, _, gap in parts) + 30
    h = max(h if h else 0, hh) if False else hh
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 36, fill=(12, 16, 30, 232), outline=col + (255,), width=6)
    d.rounded_rectangle([0, 0, w - 1, 22], 12, fill=col + (255,))
    arr = np.array(im); y = 70
    for pim, off, gap in parts:
        _paste(arr, pim, 50, y + off); y += pim.shape[0] + gap
    return arr


def _paste(dst, src, x, y):
    h, w = src.shape[:2]; H2, W2 = dst.shape[:2]
    x1, y1 = max(0, x), max(0, y); x2, y2 = min(W2, x + w), min(H2, y + h)
    if x2 <= x1 or y2 <= y1:
        return
    s = src[y1 - y:y2 - y, x1 - x:x2 - x]; a = s[:, :, 3:4].astype(np.uint16)
    dst[y1:y2, x1:x2, :3] = ((s[:, :, :3] * a + dst[y1:y2, x1:x2, :3] * (255 - a)) // 255).astype(np.uint8)
    dst[y1:y2, x1:x2, 3] = np.maximum(dst[y1:y2, x1:x2, 3], s[:, :, 3])


def chip(t, col, sz=46):
    tx = ctext(t, sz, (10, 14, 24), "interb", glow=False, stroke=0)
    w, h = tx.shape[1] + 40, tx.shape[0] - 20
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=col + (255,))
    arr = np.array(im); _paste(arr, tx, 20, -10); return arr


# ---------------- scenes ----------------
class Scene:
    def __init__(self, kind, d, dur, voice, idx):
        self.k, self.d, self.dur, self.i = kind, d, dur, idx
        k, A = kind, {}
        if k == "hook":
            A["t1"] = extrude(d["t1"], 120, fname="mukta"); A["t2"] = extrude(d["t2"], 86, top=(255, 240, 200), bot=AMB, side=(90, 50, 0), fname="mukta")
            A["tag"] = chip(d["tag"], CY)
        elif k == "title":
            A["t1"] = extrude(d["t1"], 230, depth=22); A["t2"] = extrude(d["t2"], 230, top=(255, 230, 180), bot=(255, 120, 60), side=(100, 30, 10), depth=22)
            A["sub"] = ctext(d["sub"], 64, CY, "interb", maxw=1400)
        elif k == "compare":
            A["l"] = panel(760, 520, (140, 150, 170), d["l"], [d["lsub"], "सवाल पूछो, जवाब लो", "आप ही काम करें"])
            A["r"] = panel(760, 520, CY, d["r"], [d["rsub"], "Goal दो, काम पूरा", "Apps + Web + Calls"])
            A["tasks"] = [chip(t, c) for t, c in zip(d["tasks"], (CY, AMB, GRN, MAG))]
        elif k == "player":
            col = tuple(d["col"])
            A["p"] = panel(1100, 640, col, d["name"], d["pts"], d["date"], tsz=78, lsz=56)
        elif k == "phone":
            A["scr"] = self.phone_screen()
            A["p"] = panel(860, 520, GRN, "Gemini कॉल करे", d["lines"], lsz=56)
            A["note"] = ctext(d["note"], 44, AMB, "muktab", maxw=1700)
        elif k == "globe":
            A["head"] = ctext(d["head"], 84, WHITE, "mukta", maxw=1500)
            A["on"] = [ctext(n, 40, GRN, "interb", stroke=2) for n, _, _ in d["on"]]
            A["off"] = ctext(d["offtxt"], 52, RED, "mukta", stroke=3)
        elif k == "alert":
            A["p"] = panel(1050, 600, RED, d["head"], d["items"], lsz=52)
        elif k == "orbs":
            A["p"] = panel(900, 470, GRN, d["head"], d["lines"], lsz=56)
        elif k == "timeline":
            A["ev"] = [panel(560, 260, (CY, AMB, MAG, RED, GRN)[j % 5], a, [b], tsz=60, lsz=50) for j, (a, b) in enumerate(d["ev"])]
            A["head"] = ctext("TIMELINE", 90, WHITE, "inter")
        elif k == "table":
            A["tab"] = self.table_img(d)
        elif k == "shield":
            A["head"] = extrude(d["head"], 150, top=(255, 230, 230), bot=RED, side=(90, 10, 20), fname="mukta")
            A["sub"] = ctext(d["sub"], 64, WHITE, "mukta", maxw=1500)
        elif k == "tips":
            A["p"] = panel(1150, 660, GRN, d["head"], d["items"], lsz=56)
        elif k == "outro":
            A["g"] = extrude("GLOBAL FUNN", 200, depth=20); A["q"] = ctext(d["q"], 70, AMB, "mukta", maxw=1600)
            A["sub"] = chip("SUBSCRIBE", RED, 60); A["bell"] = ctext("Like • Share • Comment", 50, WHITE, "interb")
        self.A = A
        parts = [p.strip() for p in voice.replace("।", "।|").replace(",", ",|").split("|") if p.strip()]
        tot = sum(len(p) for p in parts); acc = 0; self.subs = []
        for p in parts:
            st = acc / tot; acc += len(p)
            self.subs.append((st, acc / tot, ctext(p.rstrip(",").strip(), 48, WHITE, "muktab", glow=False, maxw=1700)))

    def phone_screen(self):
        im = Image.new("RGBA", (600, 1200), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, 599, 1199], 70, fill=(14, 18, 32, 255), outline=(200, 210, 230, 255), width=10)
        arr = np.array(im)
        _paste(arr, ctext("Calling…", 80, WHITE, "inter", glow=False, stroke=0), 120, 260)
        _paste(arr, ctext("Repair Shop", 56, (180, 190, 210), "interb", glow=False, stroke=0), 140, 380)
        a2 = Image.fromarray(arr); d = ImageDraw.Draw(a2)
        d.ellipse([220, 780, 380, 940], fill=(230, 60, 70, 255))
        d.ellipse([200, 520, 400, 720], outline=(60, 230, 140, 255), width=10)
        return np.array(a2)

    def table_img(self, d):
        cols, rows = d["cols"], d["rows"]; cw, rh, lw = 520, 140, 320
        Wt, Ht = lw + cw * len(cols), rh * (len(rows) + 1)
        im = Image.new("RGBA", (Wt, Ht), (12, 16, 30, 235)); dr = ImageDraw.Draw(im)
        colc = [(66, 133, 244), (0, 129, 251), (16, 163, 127)]
        for j, c in enumerate(cols):
            dr.rectangle([lw + j * cw, 0, lw + (j + 1) * cw, rh], fill=colc[j] + (255,))
        for i in range(len(rows) + 2):
            dr.line([(0, i * rh), (Wt, i * rh)], fill=(60, 80, 120, 255), width=3)
        arr = np.array(im)
        for j, c in enumerate(cols):
            t = ctext(c, 54, WHITE, "inter", glow=False, maxw=cw - 30, stroke=0); _paste(arr, t, lw + j * cw + (cw - t.shape[1]) // 2, (rh - t.shape[0]) // 2)
        for i, (lab, vals) in enumerate(rows):
            y = (i + 1) * rh
            t = ctext(lab, 54, AMB, "mukta", glow=False, maxw=lw - 30, stroke=0); _paste(arr, t, 30, y + (rh - t.shape[0]) // 2)
            for j, v in enumerate(vals):
                t = ctext(v, 52, WHITE, "mukta", glow=False, maxw=cw - 30, stroke=0); _paste(arr, t, lw + j * cw + (cw - t.shape[1]) // 2, y + (rh - t.shape[0]) // 2)
        return arr

    def draw(self, f, ctx):
        t = f / FPS; p = t / self.dur; k, d, A = self.k, self.d, self.A
        img = ctx["bg"].copy(); gl = glow_layer()
        e = ease(t / 1.2)
        if k == "hook":
            cam = orbit(-.5 + .25 * p, 11, 1.5, (1.5, 0, 0)); draw_grid(img, cam, scroll=t * 2)
            draw_globe(img, gl, cam, t * .4, 2.6, (-2.2, .2, 0))
            for j in range(5):
                a = t * .8 + j * 1.26
                draw_orb(img, gl, cam, (-2.2 + 3.6 * math.cos(a), .2 + .8 * math.sin(a * 1.3), 3.6 * math.sin(a)), .28, t * 2 + j, (CY, AMB, GRN, MAG, WHITE)[j])
            quad(img, A["t1"], cam, (3.2, 1.2, -1), 5.6, -.25 + .25 * (1 - e), 0, ease((t - .4) / .6))
            quad(img, A["t2"], cam, (3.2, -.4, -1), 6.4, -.25, 0, ease((t - 1.8) / .6))
            blit(img, A["tag"], W / 2, 90, ease(t / .5))
        elif k == "title":
            cam = Cam((math.sin(t * .3) * 1.2, .6 + .3 * math.sin(t * .5), -9 + 1.5 * p), (0, .3, 0)); draw_grid(img, cam, scroll=t * 3, col=(60, 90, 200))
            for j in range(8):
                a = t * .6 + j * .785
                draw_orb(img, gl, cam, (6 * math.cos(a), -1 + .5 * math.sin(a * 2), 6 * math.sin(a) + 3), .3, t + j, (CY, MAG, AMB)[j % 3])
            sw = back((t - .2) / .9)
            quad(img, A["t1"], cam, (0, 1.5, 0), 7.2, (1 - sw) * 1.3, 0, ease((t - .2) / .4))
            quad(img, A["t2"], cam, (0, -.3, 0), 7.2, -(1 - back((t - .6) / .9)) * 1.3, 0, ease((t - .6) / .4))
            blit(img, A["sub"], W / 2, 900, ease((t - 1.4) / .5))
        elif k == "compare":
            cam = orbit(-.15 + .3 * p, 12, 1.2); draw_grid(img, cam, scroll=t)
            quad(img, A["l"], cam, (-3.1, .45, 0), 4.6, .35, 0, ease(t / .6))
            quad(img, A["r"], cam, (3.1, .45, 0), 4.6, -.35, 0, ease((t - 1.0) / .6))
            draw_orb(img, gl, cam, (3.3, -1.6, 0), .45, t * 1.5, CY)
            for j, ch in enumerate(A["tasks"]):
                a = t * 1.1 + j * 1.57
                quad(img, ch, cam, (3.3 + 3.2 * math.cos(a), .7 + .5 * math.sin(a * 2), 1.8 * math.sin(a) - .5), 1.8, 0, 0, ease((t - 2 - j * .4) / .4))
        elif k == "player":
            col = tuple(d["col"]); side = 1 if self.i % 2 else -1
            cam = orbit(.12 * side * (1 - 2 * p), 11, .8); draw_grid(img, cam, scroll=t * 1.5, col=tuple(int(c * .6) for c in col))
            draw_orb(img, gl, cam, (-4.6 * side, .3, .5), 1.4, t * .8, col)
            draw_orb(img, gl, cam, (-4.6 * side, .3, .5), 2.0, -t * .5, tuple(int(c * .5) for c in col), core=False)
            quad(img, A["p"], cam, (1.5 * side, .15, 0), 5.4, -.22 * side + (1 - back(t / .9)) * .9 * side, 0, ease(t / .5))
        elif k == "phone":
            cam = orbit(.2 - .3 * p, 10, .8); draw_grid(img, cam, scroll=t)
            ang = math.sin(t * .8) * .5 - .2
            draw_box(img, cam, (-3, .2, 0), (2.4, 4.8, .3), ang, (60, 66, 90))
            quad(img, A["scr"], cam, (-3 + .16 * math.sin(ang), .2, -.16 * math.cos(ang) - 0.01), 2.25, ang, 0)
            for j in range(3):
                rr = ((t * 1.2 + j / 3) % 1)
                pc, zc = cam.proj((-3, .2, 0)); R = int(FX * (1.5 + rr * 3) / zc[0])
                cv2.circle(gl, tuple(np.int32(pc[0] / 2)), R // 2, tuple(int(c * (1 - rr)) for c in GRN), 2, cv2.LINE_AA)
            quad(img, A["p"], cam, (2.4, .35, 0), 4.8, -.2, 0, ease((t - .5) / .6))
            blit(img, A["note"], W / 2, 905, ease((t - self.dur + 4) / .5))
        elif k == "globe":
            cam = orbit(.1 * math.sin(t * .4), 9.5, 1.4, (0, .2, 0))
            ga = -math.radians(30) + t * .12
            draw_globe(img, gl, cam, ga, 2.9, (0, 0, 0), (70, 160, 255))
            for j, (n, la, lo) in enumerate(d["on"]):
                P = rotX(rotY(latlon(la, lo, 2.9)[None], ga), .35)[0]
                pp, z = cam.proj(P); vis = P @ (cam.e) > 0
                if vis and t > .8 + j * .6:
                    cv2.circle(gl, tuple(np.int32(pp[0] / 2)), 9, GRN, -1, cv2.LINE_AA); cv2.circle(img, tuple(np.int32(pp[0])), 7, WHITE, -1, cv2.LINE_AA)
                    blit(img, A["on"][j], pp[0][0], pp[0][1] - 40, 1)
            n, la, lo = d["off"]
            P = rotX(rotY(latlon(la, lo, 2.9)[None], ga), .35)[0]; pp, z = cam.proj(P)
            if P @ cam.e > 0 and t > 3.5:
                bl = .5 + .5 * math.sin(t * 8)
                cv2.circle(gl, tuple(np.int32(pp[0] / 2)), int(8 + 6 * bl), RED, -1, cv2.LINE_AA)
                blit(img, A["off"], pp[0][0], pp[0][1] + 60, 1)
            blit(img, A["head"], W / 2, 110, ease(t / .5))
        elif k == "alert":
            cam = orbit(-.1 + .2 * p, 11, .8); draw_grid(img, cam, scroll=t, col=(150, 40, 50))
            tri = np.array([[0, 1.6, 0], [1.5, -1, 0], [-1.5, -1, 0]])
            for dz in (-.25, .25):
                P = rotY(tri + [0, 0, dz], t * .9) + [-4.2, .4, 0]; pp, _ = cam.proj(P)
                cv2.polylines(img, [np.int32(pp)], True, RED, 3, cv2.LINE_AA); cv2.polylines(gl, [np.int32(pp / 2)], True, RED, 2, cv2.LINE_AA)
            pc, _ = cam.proj(rotY(np.array([[0, .1, 0]]), 0) + [-4.2, .4, 0])
            blit(img, ctext("!", 150, RED, "inter", stroke=4), pc[0][0], pc[0][1], .6 + .4 * math.sin(t * 6))
            quad(img, A["p"], cam, (1.8, .35, 0), 5.6, -.18 + (1 - back(t / .9)) * .8, 0, ease(t / .5))
            if (f // 4) % 9 == 0:
                img[:, :, 0] = np.minimum(255, img[:, :, 0].astype(np.int16) + 30).astype(np.uint8)
        elif k == "orbs":
            cam = orbit(t * .1, 12, 1.5); draw_grid(img, cam, scroll=t)
            rng = np.random.default_rng(3); pts = rng.uniform([-6, -1.5, -4], [-1, 2.5, 3], (14, 3))
            pts = rotY(pts - [-3.5, 0, 0], t * .3) + [-3.5, 0, 0]
            pp, z = cam.proj(pts)
            for a in range(len(pts)):
                for b in range(a + 1, len(pts)):
                    if np.linalg.norm(pts[a] - pts[b]) < 2.6:
                        cv2.line(img, tuple(np.int32(pp[a])), tuple(np.int32(pp[b])), (40, 140, 110), 1, cv2.LINE_AA)
            for j, P in enumerate(pts):
                draw_orb(img, gl, cam, P, .22, t + j, GRN if j % 3 else CY)
            quad(img, A["p"], cam, (2.3, .4, 0), 4.8, -.08, 0, ease(t / .6))
        elif k == "timeline":
            n = len(A["ev"]); xs = np.linspace(-9, 9, n)
            fx = -9 + 18 * ease(p / .95)
            cam = Cam((fx - 1, 2.2, -7.5), (fx + 1.5, .2, 0)); draw_grid(img, cam, scroll=0)
            a0, _ = cam.proj([-11, -.5, 0]); a1, _ = cam.proj([11, -.5, 0])
            cv2.line(img, tuple(np.int32(a0[0])), tuple(np.int32(a1[0])), CY, 3, cv2.LINE_AA); cv2.line(gl, tuple(np.int32(a0[0] / 2)), tuple(np.int32(a1[0] / 2)), CY, 2, cv2.LINE_AA)
            for j, x in enumerate(xs):
                draw_orb(img, gl, cam, (x, -.5, 0), .25, t + j, (CY, AMB, MAG, RED, GRN)[j % 5])
                quad(img, A["ev"][j], cam, (x, .95, 0), 3.0, -.15, 0, ease((fx - x + 3) / 1.5))
        elif k == "table":
            cam = Cam((0, 1.5 - .8 * p, -11 + 2.0 * ease(p)), (0, .2, 0)); draw_grid(img, cam, scroll=t)
            quad(img, A["tab"], cam, (0, .4, 0), 8.2, 0, -.35 * (1 - ease(t / 1.5)) - .08, ease(t / .6))
        elif k == "shield":
            cam = orbit(.2 * math.sin(t * .5), 10, .6); draw_grid(img, cam, scroll=t, col=(150, 40, 50))
            sh = np.array([[0, 2.2, 0], [1.9, 1.5, 0], [1.6, -.6, 0], [0, -2.3, 0], [-1.6, -.6, 0], [-1.9, 1.5, 0]])
            for dz, cc in ((.35, (90, 20, 30)), (0, RED)):
                P = rotY(sh + [0, 0, dz], t * .7) + [0, .3, 1.5]; pp, _ = cam.proj(P)
                if dz:
                    cv2.fillPoly(img, [np.int32(pp)], cc, cv2.LINE_AA)
                else:
                    cv2.polylines(img, [np.int32(pp)], True, cc, 4, cv2.LINE_AA); cv2.polylines(gl, [np.int32(pp / 2)], True, cc, 3, cv2.LINE_AA)
            quad(img, A["head"], cam, (0, 2.9, -1.5), 6.5, 0, 0, ease((t - .3) / .5))
            blit(img, A["sub"], W / 2, 880, ease((t - 1.0) / .5))
        elif k == "tips":
            cam = orbit(-.12 + .24 * p, 11, .8); draw_grid(img, cam, scroll=t, col=(30, 140, 90))
            draw_orb(img, gl, cam, (-5, .2, .5), 1.2, t, GRN)
            quad(img, A["p"], cam, (1.3, .35, 0), 5.8, -.15, 0, ease(t / .5))
        elif k == "outro":
            cam = orbit(.15 * math.sin(t * .4), 10, 1.0); draw_grid(img, cam, scroll=t * 2)
            draw_globe(img, gl, cam, t * .5, 3.2, (0, -.5, 4), (60, 110, 220))
            quad(img, A["g"], cam, (0, 1.6, -1), 7.5, (1 - back(t / .9)) * 1.2, 0, ease(t / .5))
            blit(img, A["q"], W / 2, 640, ease((t - 1.0) / .5))
            pul = 1 + .05 * math.sin(t * 6)
            blit(img, A["sub"], W / 2, 770, ease((t - 1.6) / .4), pul); blit(img, A["bell"], W / 2, 860, ease((t - 2.0) / .4))
        # particles in 3D
        apply_glow(img, gl, 1.1, 5)
        # light sweep at scene start
        if t < .8:
            sx = int(-300 + (t / .8) * (W + 600)); sw = np.zeros((H // 4, W // 4, 3), np.uint8)
            cv2.line(sw, (sx // 4, 0), (sx // 4 - 80, H // 4), (180, 220, 255), 18); add(img, cv2.resize(cv2.GaussianBlur(sw, (0, 0), 8), (W, H)), .5)
        # subtitles
        for st, en, im in self.subs:
            if st <= p < en:
                hh = im.shape[0]; y = H - 70
                band = img[y - hh // 2 + 14:y + hh // 2 - 8]; band[:] = (band.astype(np.uint16) * 90 // 255).astype(np.uint8)
                blit(img, im, W / 2, y)
        return img


def make_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    img = np.array([6, 8, 18]) + (np.array([16, 22, 44]) - np.array([6, 8, 18])) * y
    img = np.repeat(img, W, 1)
    rng = np.random.default_rng(11); neb = np.zeros((H // 4, W // 4, 3))
    for c in ((40, 60, 160), (90, 30, 120), (20, 90, 120)):
        cv2.circle(neb, (int(rng.uniform(0, W // 4)), int(rng.uniform(0, H // 4))), int(rng.uniform(60, 140)), c, -1)
    neb = cv2.resize(cv2.GaussianBlur(neb, (0, 0), 40), (W, H))
    img = np.clip(img + neb * .6, 0, 255).astype(np.uint8)
    for _ in range(220):
        x, yy = int(rng.uniform(0, W)), int(rng.uniform(0, H * .6)); v = int(rng.uniform(80, 200))
        cv2.circle(img, (x, yy), 1, (v, v, min(255, v + 30)), -1)
    return img


def post(img, f, ctx):
    img[:] = (img.astype(np.uint16) * ctx["vig"] >> 8).astype(np.uint8)
    # subtle chromatic aberration on edges
    if f % 2 == 0:
        img[:, 2:, 0] = img[:, :-2, 0]


def music(T):
    s = np.arange(int(T * SR)) / SR; bpm = 100; beat = (s * bpm / 60)
    kick = np.sin(2 * np.pi * 50 * (beat % 1) / (bpm / 60)) * np.exp(-(beat % 1) * 14) * .55
    hat = np.random.default_rng(2).normal(0, 1, len(s)) * np.exp(-((beat * 2) % 1) * 40) * .05
    prog = [55, 55, 65.4, 49]; bar = (beat / 4).astype(int) % 4
    root = np.array(prog)[bar]
    bass = np.sin(2 * np.pi * root * s) * .22 * (0.6 + 0.4 * np.exp(-(beat % 1) * 4))
    pad = sum(np.sin(2 * np.pi * root * 4 * r * s + r) for r in (1, 1.26, 1.5)) * .05 * (0.7 + 0.3 * np.sin(2 * np.pi * s / 8))
    arp_n = (beat * 2).astype(int) % 4; arp = np.sin(2 * np.pi * root * 8 * np.array([1, 1.5, 2, 1.26])[arp_n] * s) * np.exp(-((beat * 2) % 1) * 9) * .06
    return (kick + hat + bass + pad + arp).astype(np.float32)


def whoosh(d=1.0):
    n = int(d * SR); x = np.random.default_rng(5).normal(0, 1, n).astype(np.float32)
    x = np.convolve(x, np.ones(25) / 25, "same"); return (x * np.sin(np.linspace(0, np.pi, n)) ** 2 * .9).astype(np.float32)


def main(modname, stills=False, only=None):
    m = importlib.import_module(modname)
    voices, durs = [], []
    for i in range(len(m.S)):
        a, sr = sf.read(f"{m.WORK}/v{i:02d}.wav"); voices.append(a.astype(np.float32))
        durs.append(len(a) / SR + (1.4 if m.S[i][1] == "title" else 0.7))
    durs[0] += .6; durs[-1] += 2.5
    scenes = [Scene(k, d, dur, v, i) for i, ((v, k, d), dur) in enumerate(zip(m.S, durs))]
    total = sum(durs)
    ctx = {"bg": make_bg()}
    yy, xx = np.mgrid[0:H, 0:W]; v = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    ctx["vig"] = (np.clip(1.2 - v * 1.1, .35, 1) * 256).astype(np.uint16)[:, :, None]
    n = int((total + 1) * SR); mix = music(total + 1)[:n] * .5
    t0 = 0.0
    for i, (a, dur) in enumerate(zip(voices, durs)):
        st = int((t0 + (.6 if i == 0 else .3)) * SR); mix[st:st + len(a)] += a * 1.25
        w = whoosh(); ws = max(0, int((t0 - .35) * SR)); mix[ws:ws + len(w)] += w[:max(0, n - ws)] * .35
        t0 += dur
    mix /= np.abs(mix).max() / .9
    wav = f"{m.WORK}/mix.wav"; sf.write(wav, mix, SR)
    out = os.environ.get("GF_OUT", "/data/out") + f"/{m.OUTNAME}_1080.mp4"
    if not stills:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-shortest", out], stdin=subprocess.PIPE)
    gf = 0
    for si, sc in enumerate(scenes):
        nf = int(sc.dur * FPS)
        frames = range(nf) if not stills else [int(nf * .6)]
        for f in frames:
            img = sc.draw(f, ctx); post(img, gf + f, ctx)
            fi = min(f, nf - 1 - f)
            if fi < 6:
                img[:] = (img.astype(np.uint16) * (fi + 4) // 10).astype(np.uint8)
            if stills:
                cv2.imwrite(f"{m.WORK}/S_{si:02d}.jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
            else:
                ff.stdin.write(img.tobytes())
        gf += nf
        if not stills:
            print("scene", si, flush=True)
    if not stills:
        ff.stdin.close(); ff.wait(); print("DONE", out, round(total, 1))


if __name__ == "__main__":
    main(sys.argv[1], "--stills" in sys.argv)

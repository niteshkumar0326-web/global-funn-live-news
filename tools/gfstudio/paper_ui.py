"""GLOBAL FUNN engine v7 - 'Newsroom Paper': warm newsprint desk, masthead with date, torn-paper cards with drop
shadows, red marker circles/underlines that draw themselves, rubber stamps, sticky notes, people-icon grids that
turn into robots, team shrink (12 -> 3 + AI), map pins with flight arc, split threat/opportunity board, highlighter
captions. Works 16:9 and 9:16 (content.VERT). Usage: python3 paper_ui.py <content> [--stills]"""
import sys, math, importlib, subprocess
import numpy as np, cv2, soundfile as sf
import os; sys.path.insert(0, os.environ.get("GF_APP", "/app")); sys.path.insert(0, os.environ.get("GF_TOPICS", "/app/topics"))
import motion3d as M
import bhakti_short as BS
from motion3d import ease, SR

m = importlib.import_module(sys.argv[1])
if not getattr(m, "WORK", None): m.WORK = os.path.join(os.environ.get("GF_WORK", "/data/work"), m.OUTNAME)
VERT = getattr(m, "VERT", False)
FPS = 30
W, H = (1080, 1920) if VERT else (1920, 1080)
MAXW = W - 200
PAPER, INK, RED, BLUE, YEL, GRN, GREY = (243, 236, 222), (28, 26, 30), (206, 38, 38), (30, 70, 160), (255, 214, 64), (36, 140, 80), (120, 114, 108)
rng = np.random.default_rng(11)


def blit(dst, src, cx, cy, a=1.0, scale=1.0):
    if a <= 0.01 or src is None:
        return
    a = min(1.0, a)
    if abs(scale - 1) > 0.01:
        src = cv2.resize(src, (max(1, int(src.shape[1] * scale)), max(1, int(src.shape[0] * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = src.shape[:2]; HH, WW = dst.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2); x1, y1 = max(0, x0), max(0, y0); x2, y2 = min(WW, x0 + w), min(HH, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return
    s = src[y1 - y0:y2 - y0, x1 - x0:x2 - x0]; roi = dst[y1:y2, x1:x2, :3]
    if s.shape[2] == 3:
        cv2.addWeighted(s, a, roi, 1 - a, 0, roi); return
    al = (s[:, :, 3:4].astype(np.uint16) * int(a * 255)) // 255
    roi[:] = ((s[:, :, :3].astype(np.uint16) * al + roi.astype(np.uint16) * (255 - al)) // 255).astype(np.uint8)
    if dst.shape[2] == 4:
        dst[y1:y2, x1:x2, 3] = np.maximum(dst[y1:y2, x1:x2, 3], s[:, :, 3])


def T(s, size, col=INK, font="muktab", maxw=None):
    return M.ctext(s, size, col, font, glow=False, stroke=0, maxw=maxw or MAXW)


def rot(src, ang):
    h, w = src.shape[:2]; D = int(math.hypot(w, h)) + 4
    pad = np.zeros((D, D, 4), np.uint8); pad[(D - h) // 2:(D - h) // 2 + h, (D - w) // 2:(D - w) // 2 + w] = src
    return cv2.warpAffine(pad, cv2.getRotationMatrix2D((D / 2, D / 2), ang, 1), (D, D))


def paper_card(w, h, col=(252, 249, 242), torn=True, seed=0):
    """card with torn top/bottom edges + soft shadow, RGBA"""
    w, h = int(w), int(h); pad = 36; r = np.random.default_rng(seed)
    im = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.uint8)
    pts_top = [(pad + x, pad + (r.integers(-6, 6) if torn else 0)) for x in range(0, w + 1, 18)]
    pts_bot = [(pad + x, pad + h + (r.integers(-6, 6) if torn else 0)) for x in range(w, -1, -18)]
    poly = np.int32(pts_top + pts_bot)
    sh = np.zeros(im.shape[:2], np.uint8); cv2.fillPoly(sh, [poly + np.int32([8, 12])], 140)
    sh = cv2.GaussianBlur(sh, (0, 0), 10)
    im[..., 3] = sh
    body = np.zeros(im.shape[:2], np.uint8); cv2.fillPoly(body, [poly], 255, cv2.LINE_AA)
    tex = (r.normal(0, 4, (h + 2 * pad, w + 2 * pad))).astype(np.int16)
    for c in range(3):
        ch = np.clip(col[c] + tex, 0, 255).astype(np.uint8)
        im[..., c] = np.where(body > 0, ch, 0)
    im[..., 3] = np.maximum(im[..., 3], body)
    return im


def sticky(w, h, col=(255, 236, 120), seed=0):
    im = paper_card(w, h, col, torn=False, seed=seed)
    cv2.rectangle(im, (36 + w // 2 - 50, 26), (36 + w // 2 + 50, 50), (230, 230, 220, 200), -1)  # tape
    return im


def stamp(text, col=RED, size=120):
    t = T(text, size, col, "muktab")
    pad = 30; h, w = t.shape[:2]
    im = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.uint8)
    cv2.rectangle(im, (12, 12), (w + 2 * pad - 12, h + 2 * pad - 12), (*col, 255), 10)
    blit(im, t, im.shape[1] / 2, im.shape[0] / 2)
    noise = (rng.random(im.shape[:2]) < .12)
    im[..., 3] = np.where(noise, (im[..., 3] * .4).astype(np.uint8), im[..., 3])
    return im


def person(sz, col=INK):
    im = np.zeros((sz, sz, 4), np.uint8)
    cv2.circle(im, (sz // 2, int(sz * .28)), int(sz * .16), (*col, 255), -1, cv2.LINE_AA)
    cv2.ellipse(im, (sz // 2, int(sz * .86)), (int(sz * .3), int(sz * .32)), 0, 180, 360, (*col, 255), -1, cv2.LINE_AA)
    return im


def robot(sz, col=BLUE):
    im = np.zeros((sz, sz, 4), np.uint8)
    cv2.rectangle(im, (int(sz * .28), int(sz * .14)), (int(sz * .72), int(sz * .44)), (*col, 255), -1)
    cv2.circle(im, (int(sz * .4), int(sz * .29)), max(2, sz // 18), (255, 255, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(im, (int(sz * .6), int(sz * .29)), max(2, sz // 18), (255, 255, 255, 255), -1, cv2.LINE_AA)
    cv2.line(im, (sz // 2, int(sz * .14)), (sz // 2, int(sz * .05)), (*col, 255), max(2, sz // 30)); cv2.circle(im, (sz // 2, int(sz * .05)), max(2, sz // 20), (*RED, 255), -1)
    cv2.rectangle(im, (int(sz * .22), int(sz * .5)), (int(sz * .78), int(sz * .95)), (*col, 255), -1)
    cv2.rectangle(im, (int(sz * .38), int(sz * .6)), (int(sz * .62), int(sz * .72)), (*YEL, 255), -1)
    return im


# ---------- static desk ----------
def make_bg():
    g = np.zeros((H, W, 3), np.float32); g[:] = PAPER
    g += rng.normal(0, 5, (H, W, 1))
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(0, 1, W)[None, :]
    g *= (1 - .22 * ((x - .5) ** 2 + (y - .5) ** 2))[..., None]
    img = np.clip(g, 0, 255).astype(np.uint8)
    for yy in range(140 if not VERT else 300, H, 46):  # faint ruled lines
        cv2.line(img, (0, yy), (W, yy), (226, 218, 204), 1)
    for _ in range(3):  # coffee rings
        cx, cy, r = int(rng.uniform(0, W)), int(rng.uniform(0, H)), int(rng.uniform(60, 120))
        cv2.circle(img, (cx, cy), r, (214, 196, 168), 3, cv2.LINE_AA)
    return img


BG = make_bg()
MAST_H = 110 if not VERT else 190


def masthead():
    im = np.zeros((MAST_H, W, 4), np.uint8); im[..., :3] = (250, 246, 236); im[..., 3] = 255
    cv2.line(im, (0, MAST_H - 8), (W, MAST_H - 8), (*INK, 255), 3); cv2.line(im, (0, MAST_H - 2), (W, MAST_H - 2), (*INK, 255), 1)
    t = T("GLOBAL FUNN EXPLAINS", 64 if not VERT else 70, INK, "rozha"); blit(im, t, W / 2, MAST_H * .42)
    import datetime as _dt; _n = _dt.datetime.utcnow() + _dt.timedelta(hours=5, minutes=30)
    _DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]; _MON = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
    d = T("%s, %d %s %d  •  टेक डेस्क" % (_DAYS[_n.weekday()], _n.day, _MON[_n.month - 1], _n.year), 26 if not VERT else 34, GREY, "muktab"); blit(im, d, W / 2, MAST_H * .82)
    return im


MAST = masthead()


def marker_circle(img, cx, cy, rx, ry, p, col=RED, th=6):
    if p <= 0: return
    cv2.ellipse(img, (int(cx), int(cy)), (int(rx), int(ry)), -6, -100, -100 + 370 * min(1, p), col, th, cv2.LINE_AA)


def marker_line(img, x0, y, x1, p, col=RED, th=8):
    if p <= 0: return
    xe = x0 + (x1 - x0) * min(1, p)
    pts = np.int32([(x, y + 4 * math.sin(x / 37)) for x in np.linspace(x0, xe, 30)])
    cv2.polylines(img, [pts], False, col, th, cv2.LINE_AA)


def highlight(img, cx, cy, w, h, p, col=YEL):
    if p <= 0: return
    x0 = int(cx - w / 2); x1 = int(x0 + w * min(1, p))
    roi = img[int(cy - h / 2):int(cy + h / 2), x0:x1]
    if roi.size:
        ov = np.empty_like(roi); ov[:] = col; cv2.addWeighted(roi, .45, ov, .55, 0, roi)


class Scene:
    def __init__(self, i, voice, k, d, dur):
        self.i, self.k, self.d, self.dur = i, k, d, dur; A = self.A = {}
        U = self.U = 1.0 if not VERT else 1.2
        if k == "hook":
            A["kick"] = T(d["kicker"], int(40 * U), RED); A["head"] = T(d["head"], int(118 * U), INK, "muktab", maxw=MAXW - 120)
            A["card"] = paper_card(MAXW - 40, A["head"].shape[0] + 220, seed=i); A["stamp"] = rot(stamp(d["stamp"], RED, int(150 * U)), 12)
            A["ppl"] = person(int(70 * U))
        elif k == "title":
            A["t1"] = T(d["t1"], int(170 * U), INK, "interb"); A["t2"] = T(d["t2"], int(100 * U), RED)
        elif k == "people":
            A["head"] = T(d["head"], int(78 * U), INK); A["p"] = person(int(54 * U)); A["p2"] = person(int(54 * U), GREY)
            A["a"] = (T(d["a"][0], int(120 * U), RED, "interb"), T(d["a"][1], int(48 * U), INK))
            A["b"] = (T(d["b"][0], int(120 * U), BLUE, "interb"), T(d["b"][1], int(48 * U), INK))
        elif k == "team":
            A["head"] = T(d["head"], int(78 * U), INK); A["p"] = person(int(110 * U)); A["r"] = robot(int(130 * U))
            A["n12"] = T("10–12 लोग", int(64 * U), GREY); A["n3"] = T("3 लोग + AI", int(76 * U), RED)
        elif k in ("notes", "facts"):
            A["head"] = T(d["head"], int(80 * U), INK)
            A["items"] = [T(s, int(50 * U), INK, maxw=(500 if not VERT else 800)) for s in d["items"]]
            A["cards"] = [sticky(570 if not VERT else 880, max(220, it.shape[0] + 80), [(255, 236, 120), (190, 230, 255), (255, 200, 200)][j % 3], j) for j, it in enumerate(A["items"])]
        elif k == "chapter":
            A["n"] = T(d["n"], int(60 * U), RED, "interb"); A["t"] = T(d["t"], int(116 * U), INK)
        elif k == "map":
            A["head"] = T(d["head"], int(78 * U), INK); A["tot"] = T(d["total"], int(90 * U), RED, "interb")
            A["pins"] = [T(p, int(46 * U), INK) for p in d["pins"]]; A["au"] = T("ऑस्ट्रेलिया", int(46 * U), BLUE)
        elif k == "stat":
            A["big"] = T(d["big"], int(260 * U), GRN, "interb"); A["head"] = T(d["head"], int(76 * U), INK); A["sub"] = T(d["sub"], int(52 * U), GREY)
        elif k == "split":
            A["head"] = T(d["head"], int(80 * U), INK)
            A["l"] = (T(d["l"][0], int(78 * U), RED), T(d["l"][1], int(46 * U), INK, maxw=(700 if not VERT else 820)))
            A["r"] = (T(d["r"][0], int(78 * U), GRN), T(d["r"][1], int(46 * U), INK, maxw=(700 if not VERT else 820)))
        elif k == "steps":
            A["head"] = T(d["head"], int(78 * U), INK)
            A["items"] = [T(s, int(54 * U), INK, maxw=MAXW - 260) for s in d["items"]]
            A["nums"] = [T(str(d["start"] + j), int(64 * U), (255, 255, 255), "interb") for j in range(len(d["items"]))]
        elif k == "outro":
            A["q"] = T(d["q"], int(76 * U), INK, maxw=MAXW - 160); A["gf"] = T("GLOBAL FUNN", int(150 if not VERT else 120), INK, "rozha", maxw=MAXW - 160)
            A["sub"] = rot(stamp("SUBSCRIBE", RED, int(70 * U)), -6)
        parts = [p.strip() for p in voice.replace("।", "।|").replace(",", ",|").replace("?", "?|").split("|") if p.strip()]
        tot = sum(len(p) for p in parts); acc = 0; self.subs = []
        speech = dur - (1.4 if k in ("title", "hook", "chapter") else .8)
        for p in parts:
            st = .4 + acc / tot * speech; acc += len(p); en = .4 + acc / tot * speech
            self.subs.append((st, en, T(p.rstrip(",").strip(), 44 if not VERT else 50, INK, maxw=W - 220)))

    def draw(self, f, gt, ctx):
        t = f / FPS; k, d, A, U = self.k, self.d, self.A, self.U
        # slow drift of the desk for life
        dx = int(6 * math.sin(gt * .2)); img = np.roll(BG, dx, axis=1).copy()
        cx, cy = W / 2, (H + MAST_H) / 2 - (40 if not VERT else 140)
        e = ease(t / .45); slide = (1 - e) * 80
        if k == "hook":
            c = A["card"]; blit(img, c, cx, cy + slide, e)
            blit(img, A["kick"], cx, cy - c.shape[0] / 2 + 110 + slide, e)
            blit(img, A["head"], cx, cy + 30 + slide, e)
            if t > 1.0:
                s_ = 1 + 1.5 * max(0, 1 - (t - 1.0) / .2)
                blit(img, A["stamp"], cx + (c.shape[1] / 2 - 260 if not VERT else 230), cy - c.shape[0] / 2 - (10 if not VERT else 60), min(1, (t - 1) * 5), s_)
            marker_line(img, cx - A["head"].shape[1] / 2 + 60, cy + 30 + A["head"].shape[0] / 2 - 30, cx + A["head"].shape[1] / 2 - 60, (t - 1.6) / .8)
        elif k == "title":
            c = ctx.setdefault(("tcard",), paper_card(MAXW - 200, 460, seed=3)); blit(img, c, cx, cy, e)
            blit(img, A["t1"], cx, cy - 80, ease((t - .2) / .4)); blit(img, A["t2"], cx, cy + 90, ease((t - .6) / .4))
            highlight(img, cx, cy + 90, A["t2"].shape[1] - 40, A["t2"].shape[0] * .45, (t - 1.0) / .6)
            blit(img, A["t2"], cx, cy + 90, ease((t - .6) / .4))
        elif k == "people":
            blit(img, A["head"], cx, MAST_H + 90, e)
            cols, rows = (20, 5) if not VERT else (12, 10); sp = (MAXW - 100) / cols
            n_show = int(cols * rows * ease((t - .3) / 2.0)); ox = cx - sp * (cols - 1) / 2; oy = MAST_H + (200 if not VERT else 260)
            for j in range(n_show):
                r_, c_ = divmod(j, cols); blit(img, A["p"] if r_ < rows * .7 else A["p2"], ox + c_ * sp, oy + r_ * sp * .95)
            yb = oy + rows * sp * .95 + (60 if not VERT else 100)
            if VERT:
                for j, key in enumerate(("a", "b")):
                    big, lab = A[key]; a_ = ease((t - 1.2 - j * .5) / .4); y_ = yb + j * 260
                    blit(img, big, cx - 160, y_, a_); blit(img, lab, cx + 200, y_, a_)
            else:
                for j, key in enumerate(("a", "b")):
                    big, lab = A[key]; a_ = ease((t - 1.2 - j * .5) / .4); x_ = cx + (-1 if j == 0 else 1) * 420
                    blit(img, big, x_, yb + 20, a_); blit(img, lab, x_ + big.shape[1] / 2 + lab.shape[1] / 2 - 30, yb + 30, a_)
                    marker_circle(img, x_, yb + 20, big.shape[1] / 2 + 10, big.shape[0] / 2 - 10, (t - 2.0 - j * .4) / .7, RED if j == 0 else BLUE)
        elif k == "team":
            blit(img, A["head"], cx, MAST_H + 90, e)
            n = d["from"]; p = ease((t - 1.5) / 1.6)  # shrink progress
            sz = A["p"].shape[1]; cols = 6 if not VERT else 4
            top = MAST_H + (230 if not VERT else 300)
            for j in range(n):
                r_, c_ = divmod(j, cols)
                x0 = cx - (cols - 1) * sz * .62 + c_ * sz * 1.24; y0 = top + r_ * sz * 1.2
                if j < 3:  # survivors slide to center row
                    x1 = cx - sz * 1.3 + j * sz * 1.3 - (sz * .9 if not VERT else 0); y1 = top + (sz * 2.6 if not VERT else sz * 3.6)
                    blit(img, A["p"], x0 + (x1 - x0) * p, y0 + (y1 - y0) * p, ease((t - .3 - j * .05) / .3))
                else:
                    blit(img, A["p"], x0, y0 - 40 * p, ease((t - .3 - j * .05) / .3) * (1 - p))
            if p > .6:
                rx = cx + (sz * 2.4 if not VERT else 0); ry = top + (sz * 2.6 if not VERT else sz * 5.0)
                blit(img, A["r"], rx, ry, ease((p - .6) / .4), 1 + .04 * math.sin(t * 6))
            blit(img, A["n12"], cx, top - 70 + 10, (1 - p) * ease(t / .5))
            ny = top + (sz * 4.1 if not VERT else sz * 6.4)
            blit(img, A["n3"], cx, ny, ease((t - 3.0) / .4)); marker_line(img, cx - A["n3"].shape[1] / 2 + 40, ny + 40, cx + A["n3"].shape[1] / 2 - 40, (t - 3.4) / .6)
        elif k in ("notes", "facts"):
            blit(img, A["head"], cx, MAST_H + 90, e)
            n = len(A["items"])
            for j, (it, cd) in enumerate(zip(A["items"], A["cards"])):
                st = .5 + j * (self.dur * .5 / n); a_ = ease((t - st) / .35)
                if a_ <= 0: continue
                if VERT:
                    x_, y_ = cx, MAST_H + 340 + j * (cd.shape[0] + 10)
                else:
                    x_, y_ = cx + (j - (n - 1) / 2) * 610, cy + 60
                ang = [-3, 2, -1.5][j % 3]
                c2 = cd.copy(); blit(c2, it, c2.shape[1] / 2, c2.shape[0] / 2 + 10)
                blit(img, rot(c2, ang), x_, y_ - (1 - a_) * 60, a_)
                if k == "facts" and t - st > .8:
                    q = min(1, (t - st - .8) / .3); s_ = 34 * q; bx, by = x_ + c2.shape[1] / 2 - 70, y_ - c2.shape[0] / 2 + 70
                    cv2.line(img, (int(bx - s_), int(by - s_)), (int(bx + s_), int(by + s_)), RED, 10, cv2.LINE_AA)
                    cv2.line(img, (int(bx - s_), int(by + s_)), (int(bx + s_), int(by - s_)), RED, 10, cv2.LINE_AA)
        elif k == "chapter":
            c = ctx.setdefault(("ccard",), paper_card(MAXW, 360, (30, 28, 34), seed=7)); blit(img, c, cx - (1 - e) * W, cy, 1)
            blit(img, A["n"], cx, cy - 80, ease((t - .4) / .3))
            tw = T(d["t"], int(116 * U), (250, 246, 236)) if ("tw",) not in ctx else None
            ctx.setdefault(("cht", self.i), T(d["t"], int(116 * U), (250, 246, 236)))
            blit(img, ctx[("cht", self.i)], cx, cy + 50, ease((t - .55) / .4))
        elif k == "map":
            blit(img, A["head"], cx, MAST_H + 90, e)
            # stylised map: India (left/top) pins and Australia (bottom right)
            if not VERT:
                pins = [(cx - 460, cy - 40), (cx - 120, cy - 140), (cx + 60, cy - 10)]; au = (cx + 520, cy + 240)
            else:
                pins = [(cx - 250, cy - 300), (cx + 150, cy - 420), (cx + 250, cy - 180)]; au = (cx, cy + 420)
            cv2.ellipse(img, (int(au[0]), int(au[1])), (170, 110), 0, 0, 360, (215, 200, 170), -1, cv2.LINE_AA)
            blit(img, A["au"], au[0], au[1], e)
            for j, ((px, py), lab) in enumerate(zip(pins, A["pins"])):
                a_ = ease((t - .5 - j * .5) / .35)
                if a_ <= 0: continue
                # arc from Australia
                pr = min(1, (t - .5 - j * .5) / .9); pts = []
                for s in np.linspace(0, pr, 30):
                    x = au[0] + (px - au[0]) * s; y = au[1] + (py - au[1]) * s - math.sin(math.pi * s) * 160
                    pts.append((x, y))
                cv2.polylines(img, [np.int32(pts)], False, BLUE, 4, cv2.LINE_AA)
                cv2.circle(img, (int(px), int(py - 30)), 26, RED, -1, cv2.LINE_AA); cv2.circle(img, (int(px), int(py - 30)), 10, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.line(img, (int(px), int(py - 8)), (int(px), int(py + 14)), RED, 6)
                blit(img, lab, px, py + 60, a_)
            blit(img, A["tot"], cx, H - (230 if not VERT else 460), ease((t - 2.2) / .4))
            marker_circle(img, cx, H - (230 if not VERT else 460), A["tot"].shape[1] / 2 + 10, A["tot"].shape[0] / 2 - 10, (t - 2.6) / .8)
        elif k == "stat":
            blit(img, A["head"], cx, MAST_H + 100, e)
            blit(img, A["big"], cx, cy + 10, ease((t - .3) / .4), 1.2 - .2 * ease((t - .3) / .4))
            marker_circle(img, cx, cy + 10, A["big"].shape[1] / 2 + 20, A["big"].shape[0] / 2 - 20, (t - .9) / .8, GRN)
            blit(img, A["sub"], cx, cy + (230 if not VERT else 260), ease((t - 1.3) / .4))
        elif k == "split":
            blit(img, A["head"], cx, MAST_H + 90, e)
            for j, key in enumerate(("l", "r")):
                lab, tx = A[key]; a_ = ease((t - .4 - j * .8) / .4)
                cw, ch = (760, 520) if not VERT else (900, 520)
                c = ctx.setdefault(("sp", j), paper_card(cw, ch, [(255, 228, 228), (226, 245, 230)][j], seed=20 + j))
                x_, y_ = (cx + (-1 if j == 0 else 1) * 430, cy + 60) if not VERT else (cx, cy - 280 + j * 600)
                blit(img, c, x_, y_ + (1 - a_) * 60, a_)
                blit(img, lab, x_, y_ - 150, a_); blit(img, tx, x_, y_ + 40, a_)
        elif k == "steps":
            blit(img, A["head"], cx, MAST_H + 90, e)
            n = len(A["items"]); gap = 230 if not VERT else 330
            for j, it in enumerate(A["items"]):
                st = .4 + j * (self.dur * .55 / n); a_ = ease((t - st) / .4)
                if a_ <= 0: continue
                y_ = cy - (n - 1) * gap / 2 + j * gap + 40; cw = MAXW - 60
                c = ctx.setdefault(("stp", j % 2), paper_card(cw, 180 if not VERT else 260, seed=30 + j))
                blit(img, c, cx + (1 - a_) * 100, y_, a_)
                L = cx - cw / 2
                cv2.circle(img, (int(L + 90), int(y_)), 46, RED, -1, cv2.LINE_AA); blit(img, A["nums"][j], L + 90, y_, a_)
                blit(img, it, L + 170 + it.shape[1] / 2 + (1 - a_) * 100, y_, a_)
                if t - st > 1.0:
                    tx = L + cw - 70
                    cv2.polylines(img, [np.int32([(tx - 22, y_), (tx - 4, y_ + 20), (tx + 28, y_ - 22)])], False, GRN, 10, cv2.LINE_AA)
        elif k == "outro":
            c = ctx.setdefault(("ocard",), paper_card(MAXW - 100, 640 if not VERT else 900, seed=9)); blit(img, c, cx, cy, e)
            blit(img, A["q"], cx, cy - (200 if not VERT else 300), ease((t - .2) / .4))
            blit(img, A["gf"], cx, cy + 10, ease((t - .6) / .4))
            blit(img, A["sub"], cx, cy + (200 if not VERT else 300), min(1, max(0, (t - 1.1) * 5)), 1 + 1.2 * max(0, 1 - (t - 1.1) / .2))
        # masthead + progress rule
        blit(img, MAST, W / 2, MAST_H / 2)
        cv2.rectangle(img, (0, MAST_H), (int(W * gt / ctx["total"]), MAST_H + 6), RED, -1)
        for st, en, tx in self.subs:
            if st <= t < en:
                y = H - (80 if not VERT else 300)
                highlight(img, W / 2, y + 4, tx.shape[1] - 30, tx.shape[0] * .55, 1.0)
                blit(img, tx, W / 2, y)
        fi = min(f, int(self.dur * FPS) - 1 - f)
        if fi < 5:
            img = (img.astype(np.uint16) * (fi + 3) // 8).astype(np.uint8)
        return img


def main(stills=False):
    voices, durs = [], []
    for i in range(len(m.S)):
        a, sr = sf.read(f"{m.WORK}/v{i:02d}.wav"); voices.append(a.astype(np.float32))
        durs.append(len(a) / SR + (1.4 if m.S[i][1] in ("title", "hook", "chapter") else .8))
    durs[-1] += 2.0
    scenes = [Scene(i, v, k, d, du) for i, ((v, k, d), du) in enumerate(zip(m.S, durs))]
    total = sum(durs)
    n = int((total + 1) * SR); mix = M.music(total + 1)[:n] * .38; t0 = 0.0
    for i, (a, du) in enumerate(zip(voices, durs)):
        s0 = int((t0 + .4) * SR); mix[s0:s0 + len(a)] += a[:max(0, n - s0)] * 1.25
        w = M.whoosh(); ws = max(0, int((t0 - .3) * SR)); mix[ws:ws + len(w)] += w[:max(0, n - ws)] * .3
        if m.S[i][1] in ("hook", "chapter"):  # paper slap / stamp thud
            ln = int(.5 * SR); tt = np.arange(ln) / SR
            thud = (np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 14) * .7 + rng.normal(0, 1, ln) * np.exp(-tt * 40) * .25).astype(np.float32)
            s1 = int((t0 + (1.0 if m.S[i][1] == "hook" else .1)) * SR); mix[s1:s1 + ln] += thud[:max(0, n - s1)]
        t0 += du
    mix /= np.abs(mix).max() / .9
    wav = f"{m.WORK}/mix.wav"; sf.write(wav, mix, SR)
    out = os.environ.get("GF_OUT", "/data/out") + f"/{m.OUTNAME}.mp4"
    if not stills:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    gt0 = 0.0; ctx = {"total": total}
    for si, sc in enumerate(scenes):
        nf = int(sc.dur * FPS)
        for f in (range(nf) if not stills else [int(nf * .8)]):
            img = sc.draw(f, gt0 + f / FPS, ctx)
            if stills:
                cv2.imwrite(f"{m.WORK}/S_{si:02d}.jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])
            else:
                ff.stdin.write(img.tobytes())
        gt0 += sc.dur
    if not stills:
        ff.stdin.close(); ff.wait(); print("DONE", out, round(total, 1))


if __name__ == "__main__":
    main("--stills" in sys.argv)

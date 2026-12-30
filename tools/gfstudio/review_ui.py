"""Movie-review renderer for Global Movie (rev 2, owner 25 Dec): made only for reviews, nothing shared with the bhakti engine.
Sound = the reviewer's clear voice and nothing else (no music, no effects). Every picture is about the film being talked
about: title, facts, cast cards, positives, negatives, critics' ratings, box office, verdict. When Nitesh has added the film's
trailer and cast photos on the Review page (project["kit"]), short muted trailer cuts and the real photos are used as well.
python review_ui.py <project.json> <out_dir> [--stills]"""
import os, sys, json, math, re, subprocess, datetime, colorsys, hashlib
import numpy as np, cv2, soundfile as sf
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
import toon

HERE = os.path.dirname(os.path.abspath(__file__)); SR = 24000; FPS = 30
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
VOICES = {"male": "hm_omega", "male2": "hm_psi", "female": "hf_alpha", "female2": "hf_beta"}
CLIP_MAX, CLIP_TOTAL, CLIP_GAP = 4.5, 110.0, 9.0  # a trailer cut stays short and always sits under our own commentary
WHITE, GREY, GOOD, BAD, GOLD = (246, 246, 248), (168, 174, 188), (62, 207, 142), (255, 92, 92), (255, 200, 60)
_F, _T = {}, {}


def font(n, s):
    if (n, s) not in _F: _F[(n, s)] = ImageFont.truetype(f"{HERE}/fonts/{n}", s)
    return _F[(n, s)]


def surf_rgba(im):
    a = np.array(im).astype(np.uint16); al = a[..., 3:4]; pre = (a[..., :3] * al // 255).astype(np.uint8)
    b = np.dstack([pre[..., 2], pre[..., 1], pre[..., 0], a[..., 3].astype(np.uint8)]).copy(order="C")
    return cairo.ImageSurface.create_for_data(bytearray(b.tobytes()), cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4)


def text(t, size, col=WHITE, maxw=1600, f="Mukta-Bold.ttf", align="left", lines=9):
    """cached text picture, wrapped to maxw"""
    k = (t, size, col, maxw, f, align, lines)
    if k in _T: return _T[k]
    fo = font(f, size); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); out, cur = [], ""
    for w in str(t).split():
        tt = (cur + " " + w).strip()
        if not cur or d0.textlength(tt, font=fo) <= maxw: cur = tt
        else: out.append(cur); cur = w
    out = (out + [cur])[:lines]; a, ds = fo.getmetrics(); lh = int((a + ds) * .92)
    w = int(max(d0.textlength(x, font=fo) for x in out)) + 12; im = Image.new("RGBA", (w, lh * len(out) + int(ds) + 8), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, x in enumerate(out):
        px = 4 if align == "left" else (w - d.textlength(x, font=fo)) / 2
        d.text((px, i * lh), x, font=fo, fill=col + (255,))
    bb = im.getbbox() or (0, 0, w, 8); im = im.crop((0, bb[1], w, bb[3]))  # exact ink height, so everything centres truly
    _T[k] = surf_rgba(im); return _T[k]


def fit(t, size, maxw, lines, **k):
    """largest size at which the text needs at most `lines` lines"""
    while size > 26:
        fo = font(k.get("f", "Mukta-Bold.ttf"), size); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); n, cur = 1, ""
        for w in str(t).split():
            tt = (cur + " " + w).strip()
            if not cur or d0.textlength(tt, font=fo) <= maxw: cur = tt
            else: n += 1; cur = w
        if n <= lines and d0.textlength(max(str(t).split() or [""], key=len), font=fo) <= maxw: break
        size -= 3
    return text(t, size, maxw=maxw, lines=lines, **k)


def ease(x): x = max(0., min(1., x)); return 1 - (1 - x) ** 3
def rgb(cr, c, a=1.): cr.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, a)


def rr(cr, x, y, w, h, r):
    cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()


def put(cr, s, x, y, a=1.):
    if a > .004: cr.set_source_surface(s, x, y); cr.paint_with_alpha(min(1., a))


def star(cr, cx, cy, r, fill, col):
    """five-point star filled from the left by `fill` (0..1)"""
    def path():
        for i in range(10):
            q = -math.pi / 2 + i * math.pi / 5; rad = r if i % 2 == 0 else r * .45
            (cr.move_to if i == 0 else cr.line_to)(cx + rad * math.cos(q), cy + rad * math.sin(q))
        cr.close_path()
    path(); rgb(cr, WHITE, .16); cr.fill()
    if fill > 0: cr.save(); cr.rectangle(cx - r, cy - r, 2 * r * fill, 2 * r); cr.clip(); path(); rgb(cr, col); cr.fill(); cr.restore()


class Clip:
    """muted cuts from the uploaded trailer, spread over its length; frames are read in order"""
    def __init__(self, path):
        self.path, self.cap = path, cv2.VideoCapture(path); self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.dur = self.cap.get(cv2.CAP_PROP_FRAME_COUNT) / self.fps; self.seg = None; self.i = -1; self.fr = None
    def shots(self):
        """start times of the trailer's own shots, without black frames, title cards (flat pictures) and the logos at both ends"""
        cap = cv2.VideoCapture(self.path); step = max(1, round(self.fps / 6)); prev, out, i, cur = None, [], 0, None
        while cap.grab():
            if i % step == 0:
                ok, fr = cap.retrieve()
                if not ok: break
                g = cv2.cvtColor(cv2.resize(fr, (96, 54), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32); t = i / self.fps
                if prev is None or np.abs(g - prev).mean() > 24: cur = {"t": t, "n": 0, "ok": 0}; out.append(cur)
                cur["n"] += 1; cur["ok"] += 28 < g.mean() < 225 and g.std() > 22; prev = g
            i += 1
        cap.release(); return [o["t"] + .08 for o in out if 6 < o["t"] < self.dur - 12 and o["n"] >= 5 and o["ok"] >= .8 * o["n"]]
    def frame(self, start, t):
        want = int(t * self.fps)
        if self.seg != start: self.cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000); self.seg, self.i = start, -1
        while self.i < want:
            ok, fr = self.cap.read()
            if not ok: break
            self.fr = fr; self.i += 1
        return self.fr


def cover(im, w, h):
    s = max(w / im.shape[1], h / im.shape[0]); r = cv2.resize(im, (math.ceil(im.shape[1] * s), math.ceil(im.shape[0] * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x, y = (r.shape[1] - w) // 2, (r.shape[0] - h) // 3 if h > w else (r.shape[0] - h) // 2; return r[y:y + h, x:x + w]


def bgra_surface(im):
    return cairo.ImageSurface.create_for_data(bytearray(cv2.cvtColor(im, cv2.COLOR_BGR2BGRA).tobytes()), cairo.FORMAT_RGB24, im.shape[1], im.shape[0], im.shape[1] * 4)


class Review:
    def __init__(self, p):
        self.p = p; self.film = p["film"]; full = str(p.get("review_of") or "")
        if len(full) > len(self.film["title"]) >= 38 and full.lower().startswith(self.film["title"].lower()): self.film["title"] = full[:70]  # older scripts cut long names at 40 letters
        self.scenes = p["scenes"]
        h = int(hashlib.md5(self.film["title"].encode()).hexdigest()[:4], 16) / 65535  # every film gets its own accent colour
        self.acc = tuple(int(255 * c) for c in colorsys.hsv_to_rgb(h, .72, .98)); self.dark = tuple(int(255 * c) for c in colorsys.hsv_to_rgb(h, .55, .20))
        kit = p.get("kit") or {}; self.clip = None; self.photos = {}; self.poster = None
        if kit:
            import aiart
            v = aiart.video(kit.get("trailer") or "")
            if v: self.clip = Clip(v)
            for n, ref in (kit.get("photos") or {}).items():
                f = aiart.fetch(ref, retries=1) if str(ref).startswith("media:") else None
                im = cv2.imread(f) if f else None
                if im is not None: self.photos[n] = im
        f = aiart.fetch(kit["poster"], retries=1) if str(kit.get("poster", "")).startswith("media:") else None; self.poster = cv2.imread(f) if f else None
        self.kitfail = bool(kit.get("trailer")) and self.clip is None
        self.ph = {}

    # ---------- sound: only the voice ----------
    def say(self, t):
        """one spoken text as (words, sound) pieces of a sentence each: the voice model cuts long texts off, and captions stay in sync"""
        out, cur = [], ""
        for x in re.findall(r"[^।?!]+[।?!]*", t):
            x = x.strip()
            if not x: continue
            if cur and len((cur + " " + x).split()) > 24: out.append(cur); cur = x
            else: cur = (cur + " " + x).strip()
        if cur: out.append(cur)
        res = []
        for x in out:
            w = x.split(); parts = [" ".join(w[i:i + 34]) for i in range(0, len(w), 34)]
            for y in parts:
                a = toon.tts(y, VOICES.get(self.p.get("voice"), "hm_omega"), float(self.p.get("speed") or 1.0)); res.append((y, a / max(1e-6, np.abs(a).max()) * .85))
        return res

    def voice(self, scenes):
        tl, t, parts = [], 0., []
        def add(x, gap):
            nonlocal t
            parts.append(x.astype(np.float32)); parts.append(np.zeros(int(gap * SR), np.float32)); d = (len(x) + int(gap * SR)) / SR; t += d; return d
        for s in scenes:
            e = {"s": s, "t0": t, "caps": [], "at": []}
            for y, a in self.say(s["say"]): e["caps"].append((t - e["t0"], len(a) / SR, y)); add(a, .20)
            for it in s.get("items") or []:
                if it.get("say"):
                    add(np.zeros(1), .16); e["at"].append(t - e["t0"])
                    for y, a in self.say(it["say"]): e["caps"].append((t - e["t0"], len(a) / SR, y)); add(a, .20)
                else: e["at"].append(None)
            add(np.zeros(1), .30); e["dur"] = t - e["t0"]; n = len(e["at"])
            if n and all(x is None for x in e["at"]): e["at"] = [.25 + i * e["dur"] * .7 / n for i in range(n)]
            else: e["at"] = [x if x is not None else (.25 if i == 0 else e["at"][i - 1] or .25) for i, x in enumerate(e["at"])]
            tl.append(e)
        parts.append(np.zeros(int(.6 * SR), np.float32)); return tl, t + .6, np.concatenate(parts)

    def cuts(self, tl):
        """trailer cuts under the commentary: at the start of a section and when a new point begins, each a few seconds long"""
        if not self.clip or self.clip.dur < 20: return
        if not hasattr(self, "_shots"): self._shots = self.clip.shots() or [8 + k * (self.clip.dur - 22) / 40 for k in range(40)]
        want, last = [], -99
        for e in tl:
            k = e["s"]["kind"]
            if k in ("critics", "boxoffice", "info"): continue
            marks = [0.] + ([] if k == "cast" else e["at"][1:])
            for m in marks:
                nxt = min([x for x in e["at"] if x > m + .5] + [e["dur"]]); n = min(CLIP_MAX, (nxt - m) * (.8 if m == 0 and k != "cast" else .5))
                if n >= 1.6 and e["t0"] + m - last >= CLIP_GAP * (.5 if m == 0 else 1): want.append((e, m, n)); last = e["t0"] + m + n
        tot = sum(w[2] for w in want); keep = min(1., CLIP_TOTAL / max(1e-6, tot))
        for i, (e, m, n) in enumerate(want):
            if keep < 1 and int((i + 1) * keep) == int(i * keep): continue
            e.setdefault("clips", []).append((m, self._shots[int(i * len(self._shots) / len(want))], n))

    # ---------- picture ----------
    def background(self, W, H):
        y, x = np.mgrid[0:H, 0:W].astype(np.float32); g = np.clip(1 - np.hypot((x - W * .78) / (W * .75), (y - H * .18) / (H * .9)), 0, 1)[..., None] ** 1.5
        base = np.array([20, 14, 12], np.float32); d = np.array(self.dark[::-1], np.float32) * 1.7
        rng = np.random.default_rng(3); im = base + g * d + rng.normal(0, 1.4, (H, W, 1)).astype(np.float32)
        return bgra_surface(np.clip(im, 0, 255).astype(np.uint8))

    def beams(self, cr, W, H, t):
        """slow projector light from the corner, so a card never sits still"""
        cr.save(); cr.translate(W * 1.02, -H * .06)
        for k in range(4):
            a = 2.2 + k * .2 + .06 * math.sin(t * .35 + k * 1.7); cr.move_to(0, 0); cr.arc(0, 0, W * 1.3, a, a + .085); cr.close_path(); rgb(cr, self.acc, .045); cr.fill()
        cr.restore()
        for k in range(18):
            q = (t * (.018 + .004 * (k % 5)) + k * .37) % 1; x = (k * 137.5 + 30 * math.sin(t * .4 + k)) % W
            rgb(cr, WHITE, .10 * math.sin(math.pi * q)); cr.arc(x, H * (1 - q), 2 + k % 3, 0, 7); cr.fill()

    def monogram(self, name, d):
        """cast picture: the photo Nitesh added, else a clean initials badge"""
        k = (name, d)
        if k in self.ph: return self.ph[k]
        im = Image.new("RGBA", (d, d), (0, 0, 0, 0)); m = Image.new("L", (d * 2, d * 2), 0); ImageDraw.Draw(m).ellipse((4, 4, d * 2 - 4, d * 2 - 4), fill=255); m = m.resize((d, d), Image.LANCZOS)
        src = next((v for n, v in self.photos.items() if n.lower() == name.lower()), None)
        if src is not None: face = Image.fromarray(cv2.cvtColor(cover(src, d, d), cv2.COLOR_BGR2RGB)).convert("RGBA")
        else:
            h = int(hashlib.md5(name.encode()).hexdigest()[:4], 16) / 65535; c1 = np.array(colorsys.hsv_to_rgb(h, .5, .62)) * 255; c2 = np.array(colorsys.hsv_to_rgb((h + .08) % 1, .6, .30)) * 255
            q = np.linspace(0, 1, d)[:, None, None]; face = Image.fromarray(np.broadcast_to(c1 * (1 - q) + c2 * q, (d, d, 3)).astype(np.uint8).copy()).convert("RGBA")
            ini = "".join(w[0] for w in name.split()[:2]).upper(); f = font("Inter-Bold.otf", int(d * .36)); ImageDraw.Draw(face).text((d / 2, d / 2), ini, font=f, fill=(255, 255, 255, 235), anchor="mm")
        im.paste(face, (0, 0), m); self.ph[k] = surf_rgba(im); return self.ph[k]

    def draw(self, cr, W, H, e, tt, bg, total, tl):
        s, lt = e["s"], tt - e["t0"]; P = H > W; L = 90 if not P else 64; CW = W - 2 * L; k = s["kind"]; acc = self.acc
        clip = next((c for c in e.get("clips", []) if c[0] <= lt < c[0] + c[2]), None); on = clip is not None; its = s.get("items") or []
        cur = max([i for i, x in enumerate(e["at"]) if lt >= x], default=-1)
        put(cr, bg, 0, 0)
        if on:
            fr = self.clip.frame(clip[1], lt - clip[0])
            if fr is not None:
                if P:
                    b = cv2.GaussianBlur(cv2.resize(cover(fr, W, H), (W // 8, H // 8)), (0, 0), 6); put(cr, bgra_surface((cv2.resize(b, (W, H)) * .45).astype(np.uint8)), 0, 0)
                    h = int(W * fr.shape[0] / fr.shape[1]); put(cr, bgra_surface(cv2.resize(fr, (W, h))), 0, H * .40 - h / 2)
                else: put(cr, bgra_surface(cover(fr, W, H)), 0, 0)
            g = cairo.LinearGradient(0, H * .5, 0, H); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, .88); cr.set_source(g); cr.paint()
            g = cairo.LinearGradient(0, 0, 0, H * .2); g.add_color_stop_rgba(0, 0, 0, 0, .7); g.add_color_stop_rgba(1, 0, 0, 0, 0); cr.set_source(g); cr.paint()
            c = text("क्लिप: आधिकारिक ट्रेलर", 26, WHITE); put(cr, c, W - c.get_width() - 40, H * .135 if P else 100, .75)
        else: self.beams(cr, W, H, tt)
        if self.poster is not None and not on and not P and k in ("hook", "info", "story", "boxoffice", "verdict"):  # the poster stands on the right, the words keep the left
            ph_, pw = H - 330, min(620, int((H - 330) * self.poster.shape[1] / self.poster.shape[0])); q = ease(lt / .5); z = 1 + .04 * min(1, lt / 12)
            if "poster" not in self.ph: self.ph["poster"] = bgra_surface(cover(self.poster, int(pw * 1.06), int(ph_ * 1.06)))
            px, py = W - L - pw + 50 * (1 - q), 120; cr.save(); rr(cr, px, py, pw, ph_, 22); cr.clip(); cr.translate(px + pw / 2, py + ph_ / 2); cr.scale(z / 1.06, z / 1.06); o = self.ph["poster"]; put(cr, o, -o.get_width() / 2, -o.get_height() / 2, q); cr.restore(); CW -= pw + 60
        elif self.poster is not None and P and k == "hook":
            ph_ = 700; pw = min(W - 2 * L, int(ph_ * self.poster.shape[1] / self.poster.shape[0]))
            if "poster" not in self.ph: self.ph["poster"] = bgra_surface(cover(self.poster, pw, ph_))
            cr.save(); rr(cr, (W - pw) / 2, 740, pw, ph_, 24); cr.clip(); put(cr, self.ph["poster"], (W - pw) / 2, 740, ease(lt / .5)); cr.restore()
        gt = lt; A = lambda d: ease((gt - d) / .45)
        # header: film name + section
        top = 150 if P else 44
        ft = text(self.film["title"], 40 if P else 34, WHITE, CW, "Mukta-ExtraBold.ttf"); rgb(cr, acc); rr(cr, L, top, 8, 40, 4); cr.fill(); put(cr, ft, L + 24, top + 20 - ft.get_height() / 2)
        tag = text("WEB SERIES REVIEW" if self.p.get("series") else "MOVIE REVIEW", 22, GREY, 500, "Inter-Bold.otf")
        if not P: put(cr, tag, W - L - tag.get_width(), top + 12, 0 if on else 1)
        # captions: the words being spoken
        cp = next((c for c in reversed(e["caps"]) if lt >= c[0] - .05), e["caps"][0]); ws = cp[2].split(); n = 6 if P else 9; ch = [" ".join(ws[i:i + n]) for i in range(0, len(ws), n)]
        if len(ch) > 1 and len(ch[-1].split()) < 3: ch[-2:] = [ch[-2] + " " + ch[-1]]
        ln = np.cumsum([len(c) for c in ch]); ci = min(int(np.searchsorted(ln, min(.999, max(0, (lt - cp[0]) / cp[1])) * ln[-1], side="right")), len(ch) - 1)
        c = fit(ch[ci], 50 if P else 44, W - 2 * L - 40, 2 if P else 1, align="center"); cy = H - (430 if P else 122); rr(cr, W / 2 - c.get_width() / 2 - 26, cy - 20, c.get_width() + 52, c.get_height() + 40, 18); rgb(cr, (0, 0, 0), .62); cr.fill(); put(cr, c, W / 2 - c.get_width() / 2, cy)
        rgb(cr, WHITE, .14); cr.rectangle(0, H - 8, W, 8); cr.fill(); rgb(cr, acc); cr.rectangle(0, H - 8, W * tt / total, 8); cr.fill()
        y0 = top + (120 if P else 86); y1 = cy - 40; big = text if on else None
        if on:
            q = ease((lt - clip[0]) / .4); pt = its[cur]["t"] if cur >= 0 and k != "cast" else ""
            ttl = fit(pt or s.get("title") or self.film["title"], 84 if P else 72, CW, 2, f="Mukta-ExtraBold.ttf"); yy = y1 - ttl.get_height() - (0 if not P else 40); put(cr, ttl, L, yy, q)
            if pt: hh = text(s.get("title") or "", 34, {"pros": GOOD, "cons": BAD}.get(k, acc), CW); put(cr, hh, L, yy - hh.get_height() - 22, q)
            return
        if k == "hook":
            nm = fit(self.film["title"], 230 if not P else 190, CW, 2, f="Mukta-ExtraBold.ttf"); z = 1 + .03 * min(1, gt / 6); y = y0 + (30 if not P else (120 if self.poster is None else 0))
            cr.save(); cr.translate(L, y); cr.scale(z, z); put(cr, nm, 0, 0, A(0)); cr.restore(); y += nm.get_height() + 56
            q = fit(s.get("title") or "देखें या छोड़ें?", 76, CW, 2, col=acc, f="Mukta-ExtraBold.ttf"); put(cr, q, L, y + 30 * (1 - A(.35)), A(.35)); y += q.get_height() + 46
            m = " • ".join(x for x in (self.film.get("director") and "निर्देशक: " + self.film["director"], self.film.get("release")) if x)
            if m: put(cr, text(m, 38, GREY, CW), L, y, A(.7))
            return
        hd = fit(s.get("title") or "", 84 if not P else 78, CW, 1 if not P else 2, f="Mukta-ExtraBold.ttf", col={"pros": GOOD, "cons": BAD}.get(k, WHITE)); put(cr, hd, L, y0 - 14 + 24 * (1 - A(0)), A(0)); y = y0 + hd.get_height() + (40 if not P else 56)
        dur = e["dur"]; st = lambda i, m=0: e["at"][i]  # a point arrives when the voice reaches it
        room = y1 - y; cap = 1.0 if not P else 1.45  # a phone screen has the height: larger rows
        if k == "cast" and cur >= 0 and any(i["en"].lower() == n.lower() for i in its for n in self.photos): return self.spotlight(cr, W, H, e, lt, its, cur, L, CW, y0, y1)
        if k == "cast":
            cols = 2 if P else (3 if len(its) > 4 or len(its) == 3 else 2); rows = math.ceil(len(its) / cols); cw = CW / cols; rh = min(room / rows, 330 if not P else 300)
            for i, it in enumerate(its):
                a = A(st(i, .6)); x = L + (i % cols) * cw; yy = y + (i // cols) * rh; r = int(min(rh * .66, 200 if not P else 170))
                rr(cr, x, yy + 6, cw - 26, rh - 26, 26); rgb(cr, WHITE, .075 * a); cr.fill(); put(cr, self.monogram(it["en"], r), x + 24, yy + (rh - 14 - r) / 2, a)
                tw = cw - r - 90; t1 = fit(it["t"], 44, tw, 2, f="Mukta-ExtraBold.ttf"); t2 = text(it.get("s", ""), 31, acc, tw, lines=2) if it.get("s") else None
                hh = t1.get_height() + (t2.get_height() + 16 if t2 else 0); ty = yy + (rh - 14 - hh) / 2; put(cr, t1, x + r + 46, ty, a)
                if t2: put(cr, t2, x + r + 46, ty + t1.get_height() + 16, a)
            return
        if k == "critics":
            rh = min(room / max(1, len(its)), 118)
            for i, it in enumerate(its):
                a = A(st(i, .6)); yy = y + i * rh; rgb(cr, WHITE, .07 * a); rr(cr, L, yy + 5, CW, rh - 12, 18); cr.fill(); t1 = fit(it["t"], 42, CW * .42, 1); put(cr, t1, L + 28, yy + (rh - t1.get_height()) / 2, a)
                v = float(it.get("n") or 0); R = 24 if not P else 21
                for j in range(5): star(cr, L + CW * .52 + j * R * 2.35, yy + rh / 2, R, max(0, min(1, v * a - j)), GOLD)
                n_ = text(f"{v:g}/5", 40, WHITE, 300, "Inter-Bold.otf"); put(cr, n_, L + CW - n_.get_width() - 28, yy + rh / 2 - n_.get_height() / 2, a)
            return
        if k == "boxoffice":
            rh = min(room / max(1, len(its)), 230)
            for i, it in enumerate(its):
                a = A(st(i, .6)); yy = y + i * rh; v = fit(it["t"], 150 if not P else 120, CW, 1, f="Mukta-ExtraBold.ttf", col=GOLD); put(cr, v, L, yy + 20 * (1 - a), a); put(cr, text(it.get("s", ""), 38, GREY, CW, lines=1), L + 4, yy + v.get_height() + 26, a)
            return
        if k == "verdict":
            v = float(s.get("rating") or 0); R = 70 if not P else 74; a = ease((gt - .3) / 1.4)
            for j in range(5): star(cr, L + R + j * R * 2.3, y + R + 14, R, max(0, min(1, v * a - j)), GOLD)
            n_ = text(f"{v:g}/5", 104, WHITE, 500, "Inter-Black.otf")
            if P: put(cr, n_, L, y + 2 * R + 50, a); y += 2 * R + 220
            else: put(cr, n_, L + R * 11.8 + 30, y + R + 8 - n_.get_height() / 2, a); y += 2 * R + 70
            for i, it in enumerate(its):
                a = A(max(1.2, st(i))); t1 = text(it["t"], 38 if not P else 46, acc, CW, lines=1); t2 = fit(it.get("s", ""), 54 if not P else 62, CW, 2); put(cr, t1, L, y, a); put(cr, t2, L, y + t1.get_height() + 20, a); y += t1.get_height() + t2.get_height() + 76
            return
        # story / info / pros / cons / acting / tech: points with a marker, one by one with the voice
        rh = min(room / max(1, len(its)), 190 * cap); col = {"pros": GOOD, "cons": BAD}.get(k, acc)
        for i, it in enumerate(its):
            a = A(st(i)); yy = y + i * rh; now = gt >= st(i) and (i + 1 >= len(its) or gt < st(i + 1)); rgb(cr, col if now else WHITE, (.17 if now else .07) * a); rr(cr, L, yy + 6, CW, rh - 16, 22); cr.fill()
            cx, cyy = L + 54, yy + rh / 2 - 2; rgb(cr, col, a); cr.arc(cx, cyy, 27, 0, 7); cr.fill(); cr.set_line_width(6); cr.set_line_cap(cairo.LINE_CAP_ROUND); rgb(cr, (14, 14, 18), a)
            if k == "pros": cr.move_to(cx - 11, cyy + 1); cr.line_to(cx - 3, cyy + 10); cr.line_to(cx + 12, cyy - 9); cr.stroke()
            elif k == "cons": cr.move_to(cx - 9, cyy - 9); cr.line_to(cx + 9, cyy + 9); cr.move_to(cx + 9, cyy - 9); cr.line_to(cx - 9, cyy + 9); cr.stroke()
            elif it.get("en") and any(n.lower() == it["en"].lower() for n in self.photos): put(cr, self.monogram(it["en"], 84), cx - 42, cyy - 42, a)
            else: n_ = text(str(i + 1), 34, (14, 14, 18), 80, "Inter-Black.otf"); put(cr, n_, cx - n_.get_width() / 2 + 1, cyy - n_.get_height() / 2, a)
            two = bool(it.get("s")); t1 = fit(it["t"], 54 if not P else 60, CW - 140, 1 if two and not P else 2, f="Mukta-ExtraBold.ttf"); t2 = fit(it["s"], 36 if not P else 42, CW - 140, 2 if P or rh > 150 else 1, col=GREY) if two else None
            hh = t1.get_height() + (t2.get_height() + 20 if two else 0); ty = cyy - hh / 2; put(cr, t1, L + 104, ty, a)
            if two: put(cr, t2, L + 104, ty + t1.get_height() + 20, a)

    def spotlight(self, cr, W, H, e, lt, its, cur, L, CW, y0, y1):
        """one actor at a time: large photo, name and role; the whole cast stays below as a strip"""
        P = H > W; it = its[cur]; q = ease((lt - e["at"][cur]) / .5); z = 1.0 + .06 * min(1, (lt - e["at"][cur]) / 9); sr = 108 if not P else 118
        ph = next((v for n, v in self.photos.items() if n.lower() == it["en"].lower()), None); bw, bh = (560, int(y1 - y0 - sr - 58)) if not P else (int(CW), int((y1 - y0) * .52))
        bx, by = (W - L - bw, y0 - 10) if not P else (L, y0)
        cr.save(); rr(cr, bx, by, bw, bh, 28); cr.clip()
        if ph is not None:
            k = ("big", it["en"], bw)
            if k not in self.ph: self.ph[k] = bgra_surface(cover(ph, int(bw * 1.08), int(bh * 1.08)))
            cr.translate(bx + bw / 2, by + bh / 2); cr.scale(z / 1.06, z / 1.06); put(cr, self.ph[k], -self.ph[k].get_width() / 2, -self.ph[k].get_height() / 2, q)
        else: rgb(cr, WHITE, .06); cr.paint(); d = int(min(bw, bh) * .6); put(cr, self.monogram(it["en"], d), bx + (bw - d) / 2, by + (bh - d) / 2, q)
        cr.restore(); tw = CW - bw - 70 if not P else CW; nm = fit(it["t"], 120 if not P else 92, tw, 2, f="Mukta-ExtraBold.ttf"); ty = y0 + (bh - nm.get_height()) * .32 if not P else by + bh + 44
        put(cr, nm, L - 40 * (1 - q), ty, q); ty += nm.get_height() + 34
        if it.get("s"): put(cr, fit(it["s"], 54, tw, 2, col=self.acc), L - 40 * (1 - q), ty, q)
        gap = min(sr + 26, CW / max(1, len(its)))
        for i, o in enumerate(its):
            x = L + i * gap; yy = y1 - sr - 12; put(cr, self.monogram(o["en"], sr), x, yy, 1 if i == cur else .38)
            if i == cur: rgb(cr, self.acc); cr.set_line_width(5); cr.arc(x + sr / 2, yy + sr / 2, sr / 2 + 5, 0, 7); cr.stroke()

    def render(self, path, scenes, W, H, stills=None):
        tl, total, v = self.voice(scenes); self.cuts(tl); self.marks = [(e["t0"], e["s"]) for e in tl]; bg = self.background(W, H); sfc = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(sfc)
        at = lambda t: next((e for e in tl if e["t0"] <= t < e["t0"] + e["dur"]), tl[-1])
        def shot(t):
            e = at(t); self.draw(cr, W, H, e, t, bg, total, tl); d = t - e["t0"]
            if d < .34 and e is not tl[0]: q = d / .34; rgb(cr, self.acc); cr.rectangle(W * (q * 1.25 - .25), 0, W * .25 * (1 - q) + 6, H); cr.fill()  # accent bar sweeps in every new section
            sfc.flush(); return np.ndarray((H, W, 4), np.uint8, sfc.get_data())
        if stills:
            for i, e in enumerate(tl):
                print(i, e["s"]["kind"], round(e["dur"], 1), [round(x, 1) for x in e["at"]], [(round(c[0], 1), round(c[1], 1), round(c[2], 1)) for c in e.get("clips", [])])
                for tag, f in (("a", .02), ("b", .55), ("c", .97)): cv2.imwrite(f"{stills}_{i:02d}{tag}_{e['s']['kind']}.jpg", shot(e["t0"] + e["dur"] * f)[..., :3])
            return total
        wav = path[:-4] + "_v.wav"; sf.write(wav, v, SR); toon._K = None
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-af",
                              "highpass=f=70,acompressor=threshold=0.16:ratio=2.2:attack=10:release=180,loudnorm=I=-14:TP=-1.5:LRA=8", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-x264-params", "rc-lookahead=10",
                              "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
        for f in range(int(total * FPS)): p.stdin.write(shot(f / FPS).tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError("ffmpeg failed")
        os.remove(wav); return total

    def thumb(self, path):
        W, H = 1280, 720; sfc = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(sfc); put(cr, self.background(W, H), 0, 0)
        if self.clip:
            fr = self.clip.frame(self.clip.dur * .45, .1)
            if fr is not None: put(cr, bgra_surface(cover(fr, W, H)), 0, 0)
            g = cairo.LinearGradient(0, 0, W, 0); g.add_color_stop_rgba(0, 0, 0, 0, .9); g.add_color_stop_rgba(.8, 0, 0, 0, .1); cr.set_source(g); cr.paint()
        else:
            self.beams(cr, W, H, 1)
        lead = [self.poster] if self.poster is not None else [self.photos[n] for s_ in self.scenes if s_["kind"] == "cast" for c in s_["items"] for n in self.photos if n.lower() == c["en"].lower()][:2]
        if lead:
            w = 560 if len(lead) == 1 else 330
            for i, im in enumerate(lead): put(cr, bgra_surface(cover(im, w, H)), W - w * (len(lead) - i), 0)
            g = cairo.LinearGradient(W - w * len(lead) - 4, 0, W - w * len(lead) + 220, 0); d = [c / 255 for c in self.dark]; g.add_color_stop_rgba(0, *d, 1); g.add_color_stop_rgba(1, *d, 0); cr.set_source(g); cr.rectangle(W - w * len(lead) - 4, 0, w * len(lead) + 4, H); cr.fill()
        room = W - 110 - (0 if not lead else (560 if len(lead) == 1 else 660) - 110)
        rgb(cr, (200, 24, 44)); cr.rectangle(0, 0, 14, H); cr.fill(); tg = text("WEB SERIES REVIEW" if self.p.get("series") else "MOVIE REVIEW", 34, WHITE, 600, "Inter-Black.otf")
        rr(cr, 56, 40, tg.get_width() + 44, 62, 12); rgb(cr, (200, 24, 44)); cr.fill(); put(cr, tg, 78, 71 - tg.get_height() / 2)
        q = fit(self.p.get("thumb_text") or "देखें या छोड़ें?", 120, room, 1, col=GOLD, f="Mukta-ExtraBold.ttf"); yq = H - 178 - q.get_height(); top = 128; high = yq - 30 - top; w_ = self.film["title"].split()
        two = min(([" ".join(w_[:i]), " ".join(w_[i:])] for i in range(1, len(w_))), key=lambda x: max(map(len, x)), default=None); best = None
        for ls in ([" ".join(w_)], two):  # one line or two balanced ones, whichever is larger; always between the tag and the gold line
            for size in range(230, 40, -6) if ls else ():
                pics = [text(x, size, WHITE, 9999, "Mukta-ExtraBold.ttf") for x in ls]; hh = sum(p_.get_height() for p_ in pics) + 24 * (len(pics) - 1)
                if hh <= high and max(p_.get_width() for p_ in pics) <= room:
                    if best is None or size > best[0]: best = (size, pics, hh)
                    break
        size, pics, hh = best or (40, [text(self.film["title"], 40, WHITE, room, "Mukta-ExtraBold.ttf")], 40); yy = top + (high - hh) / 2
        for p_ in pics: put(cr, p_, 56, yy); yy += p_.get_height() + 24
        put(cr, q, 56, yq)
        v = next((float(s.get("rating") or 0) for s in self.scenes if s["kind"] == "verdict"), 0)
        for j in range(5): star(cr, 110 + j * 118, H - 96, 52, max(0, min(1, v - j)), GOLD)
        if v and not lead:  # our rating large on the right, readable on a phone
            n_ = text(f"{v:g}", 112, (20, 14, 12), 400, "Inter-Black.otf"); o = text("/5", 48, (90, 50, 6), 200, "Inter-Black.otf"); bw = n_.get_width() + o.get_width() + 76
            rgb(cr, GOLD); rr(cr, W - bw - 170, H - 160, bw, 124, 22); cr.fill(); put(cr, n_, W - bw - 134, H - 98 - n_.get_height() / 2); put(cr, o, W - 170 - 28 - o.get_width(), H - 98 + n_.get_height() / 2 - o.get_height())
        sfc.flush(); cv2.imwrite(path, np.ndarray((H, W, 4), np.uint8, sfc.get_data())[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 92])


def with_chapters(desc, marks):
    """chapter times for YouTube: the first at 0:00, each at least 10 s long, three or more"""
    ch = []
    for t, s in marks:
        if not ch or t - ch[-1][0] >= 10: ch.append((0 if not ch else t, (s.get("title") or s["kind"]).strip()[:60]))
    if len(ch) < 3: return desc
    a, _, b = desc.partition("\n\n"); return a + "\n\n" + "\n".join(f"{int(t) // 60}:{int(t) % 60:02d} {n}" for t, n in ch) + "\n\n" + b


def build(p, out, stills=False):
    os.makedirs(out, exist_ok=True); r = Review(p)
    if r.kitfail: raise RuntimeError("trailer file nahi mila")
    sc = p["scenes"]; pick = [next((s for s in sc if s["kind"] == k), None) for k in ("hook", "pros", "cons", "verdict")]
    short = [dict(s, say=s.get("short") or s["say"] + (" " + "। ".join(i["t"] for i in (s.get("items") or [])[:3]) + "।" if any(i.get("say") for i in s.get("items") or []) and s["kind"] != "verdict" else ""), items=[{k: v for k, v in i.items() if k != "say"} for i in (s.get("items") or [])[:3]]) for s in pick if s]
    if stills: r.render(None, sc, 1920, 1080, f"{out}/L"); r.render(None, short, 1080, 1920, f"{out}/S"); r.thumb(f"{out}/thumbnail.jpg"); return 0
    r.thumb(f"{out}/thumbnail.jpg"); total = r.render(f"{out}/video.mp4", sc, 1920, 1080); p["desc"] = with_chapters(p["desc"], r.marks); r.ph = {}; r.render(f"{out}/short.mp4", short, 1080, 1920)
    return total


if __name__ == "__main__" and "--thumb" in sys.argv:  # only the thumbnail; sys.argv[2] is the picture's path
    d = json.load(open(sys.argv[1], encoding="utf-8")); Review(d.get("project", d)).thumb(sys.argv[2])
elif __name__ == "__main__":
    p = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]; total = build(p, out, "--stills" in sys.argv)
    if "--stills" not in sys.argv:
        json.dump({"id": os.path.basename(out.rstrip("/")), "kind": "show", "show": "review", "episode": p["id"], "title": p["title"][:100], "desc": p["desc"], "tags": p["tags"],
                   "short_title": p["short_title"][:100], "short_desc": p["desc"].split("\n")[0][:200] + "\n#Shorts", "short_tags": p["tags"], "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"},
                   "ai": True, "duration": round(total, 1), "made_at": datetime.datetime.now(IST).isoformat(timespec="minutes"), "note": "AI voice: 'Altered or synthetic content' = Yes."},
                  open(f"{out}/meta.json", "w"), ensure_ascii=False, indent=1)
        print("total", total)

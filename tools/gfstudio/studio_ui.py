"""GLOBAL FUNN engine v5 - 'Creator Studio Dark': dark analytics dashboard look, red accent, glowing view counter,
old-vs-new compare table with growing bars, progress rings, warning cards, good-news cards, numbered steps with
check animation, quote card, chapter wipes. Usage: python3 studio_ui.py <content> [--stills]"""
import sys, math, importlib, subprocess
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFilter
import os; sys.path.insert(0, os.environ.get("GF_APP", "/app")); sys.path.insert(0, os.environ.get("GF_TOPICS", "/app/topics"))
import motion3d as M
from motion3d import ctext, ease, back, SR

FPS = 30; W, H = 1920, 1080
RED, GRN, BLU, YEL = (255, 48, 64), (46, 204, 113), (62, 166, 255), (255, 196, 0)
TXT, SUB, PANEL, BG0 = (241, 241, 241), (170, 170, 170), (33, 33, 33), (15, 15, 15)
m = importlib.import_module(sys.argv[1])
if not getattr(m, "WORK", None): m.WORK = os.path.join(os.environ.get("GF_WORK", "/data/work"), m.OUTNAME)


def blit(dst, src, cx, cy, a=1.0, scale=1.0):
    if a <= 0.01:
        return
    if abs(scale - 1) > 0.01:
        src = cv2.resize(src, (max(1, int(src.shape[1] * scale)), max(1, int(src.shape[0] * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = src.shape[:2]; HH, WW = dst.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2); x1, y1 = max(0, x0), max(0, y0); x2, y2 = min(WW, x0 + w), min(HH, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return
    s = src[y1 - y0:y2 - y0, x1 - x0:x2 - x0]; al = (s[:, :, 3:4].astype(np.uint16) * int(a * 255)) // 255
    roi = dst[y1:y2, x1:x2]; roi[:] = ((s[:, :, :3].astype(np.uint16) * al + roi.astype(np.uint16) * (255 - al)) // 255).astype(np.uint8)


def rr(w, h, r, fill, border=None, shadow=True):
    pad = 40 if shadow else 0
    im = Image.new("RGBA", (int(w) + 2 * pad, int(h) + 2 * pad), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 12, pad + w, pad + h + 12], r, fill=(0, 0, 0, 160))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(18)))
    ImageDraw.Draw(im).rounded_rectangle([pad, pad, pad + w, pad + h], r, fill=fill, outline=border, width=3 if border else 0)
    return np.array(im)


def T(s, size, col=TXT, font="muktab", maxw=None):
    return ctext(s, size, col, font, glow=False, stroke=0, maxw=maxw or 1800)


def make_bg():
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(0, 1, W)[None, :]
    g = 15 + 10 * np.exp(-((x - .5) ** 2 / .18 + (y - .45) ** 2 / .25))
    img = np.repeat(g[..., None], 3, 2).astype(np.uint8)
    for gx in range(0, W, 80):
        cv2.line(img, (gx, 0), (gx, H), (24, 24, 24), 1)
    for gy in range(0, H, 80):
        cv2.line(img, (0, gy), (W, gy), (24, 24, 24), 1)
    # sidebar like a dashboard
    cv2.rectangle(img, (0, 0), (90, H), (22, 22, 22), -1)
    for k in range(6):
        cv2.rectangle(img, (28, 160 + k * 90), (62, 194 + k * 90), (55, 55, 55), -1)
    cv2.rectangle(img, (28, 160), (62, 194), RED, -1)
    return img


BG = make_bg()


def glow_spot(img, x, y, r, col, a):
    g = np.zeros((H // 4, W // 4, 3), np.uint8); cv2.circle(g, (int(x / 4), int(y / 4)), int(r / 4), col, -1)
    cv2.addWeighted(img, 1, cv2.resize(cv2.GaussianBlur(g, (0, 0), 18), (W, H)), a, 0, img)


def ring(img, cx, cy, r, frac, col, th=26):
    cv2.circle(img, (int(cx), int(cy)), r, (45, 45, 45), th, cv2.LINE_AA)
    if frac > 0:
        cv2.ellipse(img, (int(cx), int(cy)), (r, r), -90, 0, 360 * min(1, frac), col, th, cv2.LINE_AA)


def fmt(v):
    s = str(int(round(v)))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]; parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


class Scene:
    def __init__(self, i, voice, k, d, dur):
        self.i, self.k, self.d, self.dur = i, k, d, dur; A = {}
        if k == "hook":
            A["lbl"] = T("Views", 56, SUB, "interb"); A["line"] = T(d["line"], 86, TXT, maxw=1500)
            A["card"] = rr(760, 420, 36, PANEL + (255,))
        elif k == "title":
            A["t1"] = T(d["t1"], 200, RED, "rozha"); A["t2"] = T(d["t2"], 120, TXT, "rozha"); A["tag"] = M.chip(d["tag"], RED, 50)
        elif k == "compare":
            A["card"] = rr(1500, 170 + 150 * len(d["rows"]), 36, PANEL + (255,))
            A["head"] = T(d["head"], 64, TXT); A["a"] = T(d["a"], 50, SUB); A["b"] = T(d["b"], 50, RED)
            A["rows"] = [(T(r[0], 52, SUB), T(r[1], 62, TXT, "interb" if r[1][0].isdigit() else "muktab"), T(r[2], 66, RED, "interb" if r[2][0].isdigit() else "muktab")) for r in d["rows"]]
        elif k == "ring":
            A["head"] = T(d["head"], 62, TXT); A["lab"] = [T(it[1], 44, SUB, maxw=600) for it in d["items"]]
        elif k in ("note", "warn"):
            col = YEL if k == "warn" else BLU; self.col = col
            A["card"] = rr(1400, 180 + 115 * len(d["lines"]), 36, PANEL + (255,), border=col if k == "warn" else None)
            A["head"] = T(d["head"], 62, col, maxw=1250); A["lines"] = [T(s, 54, TXT, maxw=1150) for s in d["lines"]]
            A["ico"] = T("!" if k == "warn" else "i", 60, (20, 20, 20), "interb")
        elif k == "stat":
            A["big"] = T(d["big"], 220, RED, "interb" if d["big"][0].isdigit() else "muktab"); A["sub"] = T(d["sub"], 70, TXT)
        elif k == "chapter":
            A["n"] = T(d["n"], 60, RED, "interb"); A["t"] = T(d["t"], 150, TXT, "rozha", maxw=1600)
        elif k == "good":
            A["card"] = rr(1400, 360, 36, PANEL + (255,), border=GRN); A["head"] = T(d["head"], 80, GRN, maxw=1200); A["line"] = T(d["line"], 56, TXT, maxw=1200)
        elif k == "steps":
            A["head"] = T(d["head"], 60, RED); A["items"] = [T(s, 60, TXT, maxw=1200) for s in d["items"]]
            A["nums"] = [T(str(d["start"] + j), 54, (255, 255, 255), "interb") for j in range(len(d["items"]))]
            A["card"] = rr(1500, 170 + 140 * len(d["items"]), 36, PANEL + (255,))
        elif k == "quote":
            A["q"] = T(d["q"], 96, TXT, "rozha", maxw=1500); A["by"] = T(d["by"], 50, SUB, "interb")
        elif k == "outro":
            A["gf"] = T("GLOBAL FUNN", 150, TXT, "interb"); A["q"] = T(d["q"], 66, TXT, maxw=1600); A["sub"] = M.chip("SUBSCRIBE", RED, 64)
        self.A = A
        parts = [p.strip() for p in voice.replace("।", "।|").replace(",", ",|").replace("?", "?|").split("|") if p.strip()]
        tot = sum(len(p) for p in parts); acc = 0; self.subs = []
        for p in parts:
            st = acc / tot; acc += len(p)
            tx = T(p.rstrip(",").strip(), 46, (255, 255, 255), maxw=1700)
            pill = rr(tx.shape[1] + 70, tx.shape[0] + 24, (tx.shape[0] + 24) // 2, (0, 0, 0, 200), shadow=False)
            self.subs.append((st, acc / tot, tx, pill))

    def draw(self, f, ctx):
        k, d, A = self.k, self.d, self.A; t = f / FPS; p = t / self.dur
        img = BG.copy(); cx, cy = W / 2 + 45, H / 2 - 40
        glow_spot(img, cx + 300 * math.sin(t * .3), cy - 100, 420, (90, 10, 18), .6)
        if k == "hook":
            e = back(t / .6); blit(img, A["card"], cx, cy - 90, min(1, t * 4), max(.05, e))
            v = d["views"] if t > 1.2 else int(1000 * max(0, 1 - t / 1.2)) + d["views"]
            col = RED if t > 1.2 else TXT
            blit(img, T(str(v), 230, col, "interb"), cx, cy - 120, min(1, t * 4))
            blit(img, A["lbl"], cx, cy + 40, min(1, t * 4))
            if t > 1.2:
                fl = max(0, 1 - (t - 1.2) / .3); cv2.addWeighted(img, 1, np.full_like(img, 255), .25 * fl, 0, img)
            blit(img, A["line"], cx, cy + 260, ease((t - 1.4) / .5))
        elif k == "title":
            blit(img, A["tag"], cx, cy - 250, ease(t / .4))
            blit(img, A["t1"], cx, cy - 60, min(1, t * 3), max(.05, back(t / .7)))
            blit(img, A["t2"], cx, cy + 140, ease((t - .6) / .5))
            cv2.line(img, (int(cx - 500 * ease(t / .8)), int(cy + 50)), (int(cx + 500 * ease(t / .8)), int(cy + 50)), RED, 6)
        elif k == "compare":
            card = A["card"]; e = ease(t / .5); blit(img, card, cx, cy, e)
            top = cy - card.shape[0] / 2 + 40; L = cx - card.shape[1] / 2 + 40
            blit(img, A["head"], L + 60 + A["head"].shape[1] / 2, top + 75, e)
            xa, xb = L + 820, L + 1210
            blit(img, A["a"], xa, top + 75, e); blit(img, A["b"], xb, top + 75, e)
            for j, (lab, va, vb) in enumerate(A["rows"]):
                st = .6 + j * (self.dur * .55 / len(A["rows"])); a = ease((t - st) / .4)
                if a <= 0: continue
                y = top + 200 + j * 150
                cv2.line(img, (int(L + 50), int(y - 75)), (int(L + card.shape[1] - 130), int(y - 75)), (50, 50, 50), 2)
                blit(img, lab, L + 60 + lab.shape[1] / 2, y, a); blit(img, va, xa, y, a)
                b2 = ease((t - st - .35) / .4)
                if b2 > 0:
                    blit(img, vb, xb, y, b2, 1 + .3 * max(0, 1 - (t - st - .35) / .25))
                    if d["rows"][j][1] != d["rows"][j][2] and d.get("badge", "×2"):
                        bc = YEL if d.get("badge", "×2") == "×2" else (235, 60, 60); bt = d.get("badge", "×2")
                        cv2.circle(img, (int(xb + vb.shape[1] / 2 + 60), int(y)), 30, bc, -1, cv2.LINE_AA)
                        blit(img, T(bt, 36, (20, 20, 20) if bt == "×2" else (255, 255, 255), "interb"), xb + vb.shape[1] / 2 + 60, y, b2)
        elif k == "ring":
            blit(img, A["head"], cx, cy - 330, ease(t / .4))
            n = len(d["items"])
            for j, it in enumerate(d["items"]):
                val = it[0]; suf = it[2] if len(it) > 2 else ""
                x = cx + (j - (n - 1) / 2) * 640; q = ease((t - .4 - j * .5) / 1.4)
                ring(img, x, cy - 20, 190, q * .82, [RED, BLU][j % 2])
                txt = fmt(val * q) + suf
                blit(img, T(txt, 110 if len(txt) < 6 else 66, TXT, "interb"), x, cy - 20, min(1, q * 3))
                blit(img, A["lab"][j], x, cy + 260, min(1, q * 3))
        elif k in ("note", "warn"):
            card = A["card"]; e = ease(t / .5); blit(img, card, cx, cy + (1 - e) * 80, e)
            top = cy - card.shape[0] / 2 + 40; L = cx - card.shape[1] / 2 + 40
            cv2.circle(img, (int(L + 90), int(top + 85)), 40, self.col, -1, cv2.LINE_AA); blit(img, A["ico"], L + 90, top + 85, e)
            blit(img, A["head"], L + 160 + A["head"].shape[1] / 2, top + 85, e)
            for j, im in enumerate(A["lines"]):
                st = .5 + j * max(.5, self.dur * .55 / len(A["lines"])); a = ease((t - st) / .4)
                if a <= 0: continue
                y = top + 200 + j * 115
                cv2.circle(img, (int(L + 100), int(y)), 10, self.col, -1, cv2.LINE_AA)
                blit(img, im, L + 140 + im.shape[1] / 2 + (1 - a) * 30, y, a)
        elif k == "stat":
            q = ease(t / 1.0); blit(img, A["big"], cx, cy - 40, q, .6 + .4 * back(t / .8))
            blit(img, A["sub"], cx, cy + 170, ease((t - .6) / .5))
            for j in range(26):  # rising bars behind
                x = cx - 900 + j * 72; hgt = (40 + 300 * (j / 25) ** 2) * q
                cv2.rectangle(img, (int(x), int(H - 140 - hgt)), (int(x + 40), int(H - 140)), (60, 18, 24), -1)
        elif k == "chapter":
            wx = int(W * min(1, t / .35)); cv2.rectangle(img, (0, 0), (wx, H), (130, 18, 30), -1) if t < .5 else None
            blit(img, A["n"], cx, cy - 120, ease((t - .2) / .4)); blit(img, A["t"], cx, cy + 40, ease((t - .3) / .4), .8 + .2 * back((t - .3) / .6))
        elif k == "good":
            card = A["card"]; e = back(t / .6); blit(img, card, cx, cy, min(1, t * 3), max(.05, e))
            cv2.circle(img, (int(cx), int(cy - 240)), 60, GRN, -1, cv2.LINE_AA)
            if t > .4:
                q = min(1, (t - .4) / .3); p1, p2, p3 = (cx - 26, cy - 240), (cx - 6, cy - 218), (cx + 30, cy - 262)
                pts = [p1, p2] if q < .5 else [p1, p2, (p2[0] + (p3[0] - p2[0]) * (q - .5) * 2, p2[1] + (p3[1] - p2[1]) * (q - .5) * 2)]
                cv2.polylines(img, [np.int32(pts)], False, (255, 255, 255), 10, cv2.LINE_AA)
            blit(img, A["head"], cx, cy - 40, ease((t - .3) / .4)); blit(img, A["line"], cx, cy + 80, ease((t - .6) / .4))
        elif k == "steps":
            card = A["card"]; e = ease(t / .5); blit(img, card, cx, cy, e)
            top = cy - card.shape[0] / 2 + 40; L = cx - card.shape[1] / 2 + 40
            blit(img, A["head"], L + 60 + A["head"].shape[1] / 2, top + 75, e)
            for j, im in enumerate(A["items"]):
                st = .5 + j * (self.dur * .7 / len(A["items"])); a = ease((t - st) / .4)
                if a <= 0: continue
                y = top + 210 + j * 140
                cv2.circle(img, (int(L + 120), int(y)), 46, RED, -1, cv2.LINE_AA); blit(img, A["nums"][j], L + 120, y, a)
                blit(img, im, L + 200 + im.shape[1] / 2 + (1 - a) * 40, y, a)
                if t - st > 1.2:  # tick appears when "done"
                    tx = L + card.shape[1] - 170
                    cv2.circle(img, (int(tx), int(y)), 30, GRN, -1, cv2.LINE_AA)
                    cv2.polylines(img, [np.int32([(tx - 13, y), (tx - 3, y + 11), (tx + 15, y - 11)])], False, (255, 255, 255), 6, cv2.LINE_AA)
        elif k == "quote":
            cv2.putText(img, '"', (int(cx - 760), int(cy - 120)), cv2.FONT_HERSHEY_SIMPLEX, 9, RED, 26, cv2.LINE_AA)
            blit(img, A["q"], cx, cy - 20, ease(t / .6)); blit(img, A["by"], cx, cy + 230, ease((t - .8) / .5))
        elif k == "outro":
            blit(img, A["q"], cx, cy - 250, ease(t / .5)); blit(img, A["gf"], cx, cy - 20, ease((t - .4) / .5))
            blit(img, A["sub"], cx, cy + 170, ease((t - .8) / .4), 1 + .05 * math.sin(t * 6))
            cv2.circle(img, (int(cx + 330), int(cy + 170)), 18, (255, 255, 255), -1, cv2.LINE_AA) if int(t * 2) % 2 else None
        for st, en, tx, pill in self.subs:
            if st <= p < en:
                y = H - 70; blit(img, pill, W / 2 + 45, y); blit(img, tx, W / 2 + 45, y)
        blit(img, ctx["brand"], 110 + ctx["brand"].shape[1] / 2, 46)
        fi = min(f, int(self.dur * FPS) - 1 - f)
        if fi < 6:
            img = (img.astype(np.uint16) * (fi + 2) // 8).astype(np.uint8)
        return img


def main(stills=False):
    voices, durs = [], []
    for i in range(len(m.S)):
        a, sr = sf.read(f"{m.WORK}/v{i:02d}.wav"); voices.append(a.astype(np.float32))
        durs.append(len(a) / SR + (1.4 if m.S[i][1] in ("title", "hook", "chapter") else .8))
    durs[-1] += 2.0
    scenes = [Scene(i, v, k, d, du) for i, ((v, k, d), du) in enumerate(zip(m.S, durs))]
    total = sum(durs); brand = T("GLOBAL FUNN", 34, TXT, "interb")
    n = int((total + 1) * SR); mix = M.music(total + 1)[:n] * .45; t0 = 0.0
    for i, (a, du) in enumerate(zip(voices, durs)):
        s0 = int((t0 + .4) * SR); mix[s0:s0 + len(a)] += a[:max(0, n - s0)] * 1.25
        w = M.whoosh(); ws = max(0, int((t0 - .3) * SR)); mix[ws:ws + len(w)] += w[:max(0, n - ws)] * .35
        if m.S[i][1] in ("chapter", "title", "hook"):
            ln = int(.9 * SR); tt = np.arange(ln) / SR
            imp = (np.sin(2 * np.pi * (60 - 25 * tt) * tt) * np.exp(-tt * 5) * .7).astype(np.float32)
            s1 = int((t0 + (1.2 if m.S[i][1] == "hook" else 0)) * SR); mix[s1:s1 + ln] += imp[:max(0, n - s1)]
        t0 += du
    mix /= np.abs(mix).max() / .9
    wav = f"{m.WORK}/mix.wav"; sf.write(wav, mix, SR)
    out = os.environ.get("GF_OUT", "/data/out") + f"/{m.OUTNAME}.mp4"
    if not stills:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for si, sc in enumerate(scenes):
        nf = int(sc.dur * FPS); ctx = {"brand": brand}
        for f in (range(nf) if not stills else [int(nf * .7)]):
            img = sc.draw(f, ctx)
            if stills:
                cv2.imwrite(f"{m.WORK}/S_{si:02d}.jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
            else:
                ff.stdin.write(img.tobytes())
    if not stills:
        ff.stdin.close(); ff.wait(); print("DONE", out, round(total, 1))


if __name__ == "__main__":
    main("--stills" in sys.argv)

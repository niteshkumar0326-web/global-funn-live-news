"""GLOBAL FUNN film engine (30 Dec 2026): turns a FunnCut project into a film-like 4K video on a CPU, free.

What makes it look like film and not like a slideshow:
  * every AI picture is rebuilt at 4x detail (Real-ESRGAN, models/sr_x4.onnx) and the frame is drawn at 3840x2160, never stretched
  * depth is estimated (MiDaS), so near things move more than far things when the camera tracks, cranes or pushes in
  * lens: focus falls off with distance and racks inside a shot; soft halation on lights; light handheld motion; 24 fps
  * film grade per mood, thin cinema bars, dust and drifting haze that sit in the depth of the picture
  * sound: a score per mood (not one devotional bed for all), place ambience, hits, risers and whooshes on the cuts
  * a real vertical Short (reframed from the picture, not a small video inside a frame)
python film.py <project.json> <out_dir> [--stills]
"""
import os, sys, math, json, re, subprocess, zlib, time
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont
APP = os.environ.get("GF_APP", os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, APP)
FONTS = APP + "/fonts"; MODELS = os.environ.get("GF_MODELS") or os.path.join(os.environ.get("GF_DATA", "/data"), "models")
MIDAS = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"
FPS, SR = 24, 48000
_S = {}

# grade: (lift RGB, gain RGB, contrast, saturation); score: chords in semitones from the root
MOODS = {
    "tech":   dict(lift=(-2, 3, 9), gain=(1.02, 1.0, .99), con=1.12, sat=1.04, accent=(70, 200, 255), root=55.0, chords=[(0, 3, 7, 10), (-4, 0, 3, 7), (-7, -4, 0, 3), (-2, 2, 5, 10)], pulse=1, piano=.5, dust=(200, 225, 255)),
    "gaming": dict(lift=(4, -1, 10), gain=(1.03, .98, 1.03), con=1.15, sat=1.12, accent=(255, 80, 190), root=49.0, chords=[(0, 3, 7, 12), (-4, 0, 3, 8), (-2, 2, 5, 10), (-5, -2, 2, 7)], pulse=2, piano=.3, dust=(240, 190, 255)),
    "warm":   dict(lift=(5, 2, -3), gain=(1.04, 1.01, .95), con=1.05, sat=1.08, accent=(255, 176, 60), root=65.4, chords=[(0, 4, 7, 11), (-3, 0, 4, 9), (-7, -3, 0, 5), (-5, -1, 2, 7)], pulse=0, piano=1.0, dust=(255, 236, 205)),
    "travel": dict(lift=(3, 2, 4), gain=(1.05, 1.01, .94), con=1.09, sat=1.12, accent=(255, 190, 70), root=58.3, chords=[(0, 4, 7, 12), (-5, -1, 2, 7), (-3, 0, 4, 9), (-7, -3, 0, 5)], pulse=1, piano=.7, dust=(255, 230, 190)),
    "epic":   dict(lift=(0, 1, 6), gain=(1.05, 1.0, .94), con=1.14, sat=1.03, accent=(255, 200, 90), root=46.2, chords=[(0, 3, 7, 12), (-4, 0, 3, 8), (3, 7, 10, 15), (-2, 2, 5, 10)], pulse=1, piano=.5, dust=(255, 225, 185)),
    "bhakti": dict(lift=(6, 2, -2), gain=(1.06, 1.01, .92), con=1.08, sat=1.10, accent=(255, 196, 70), root=0, chords=[], pulse=0, piano=0, dust=(255, 205, 120)),
    "comedy": dict(lift=(3, 2, 0), gain=(1.03, 1.02, .98), con=1.05, sat=1.14, accent=(255, 214, 60), root=0, chords=[], pulse=0, piano=0, dust=(255, 240, 220)),
}


def mood_of(p):
    c, s = p.get("channel", "").lower(), p.get("style", "")
    if s == "stickman": return "comedy"
    if s in ("bhakti", "comedy"): return s
    for m, w in (("gaming", ("gaming",)), ("warm", ("kitchen", "health", "lifestyle")), ("travel", ("travel",)), ("epic", ("movie",)), ("bhakti", ("bhakti",)), ("comedy", ("comedy",))):
        if any(x in c for x in w): return m
    return "tech" if s in ("tech", "news") or "funn" in c else "epic"


# ---------------- picture preparation ----------------
def _sess(name, path):
    if name not in _S:
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = os.cpu_count() or 2
        _S[name] = ort.InferenceSession(path, o, providers=["CPUExecutionProvider"])
    return _S[name]


def sharpen4x(im):
    """4x detail in overlapping tiles; a little of the plain enlargement is mixed back, so skin does not look like plastic"""
    s = _sess("sr", APP + "/models/sr_x4.onnx"); h, w = im.shape[:2]; T, P = 256, 12; out = np.zeros((h * 4, w * 4, 3), np.uint8)
    pad = cv2.copyMakeBorder(im, P, P, P, P, cv2.BORDER_REFLECT_101)
    for y in range(0, h, T):
        for x in range(0, w, T):
            th, tw = min(T, h - y), min(T, w - x); a = pad[y:y + th + 2 * P, x:x + tw + 2 * P]
            r = s.run(None, {"input": cv2.cvtColor(a, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)[None].astype(np.float32) / 255})[0][0]
            r = cv2.cvtColor((r.clip(0, 1) * 255).astype(np.uint8).transpose(1, 2, 0), cv2.COLOR_RGB2BGR)
            out[y * 4:(y + th) * 4, x * 4:(x + tw) * 4] = r[P * 4:(P + th) * 4, P * 4:(P + tw) * 4]
    return cv2.addWeighted(out, .8, cv2.resize(im, (w * 4, h * 4), interpolation=cv2.INTER_CUBIC), .2, 0)


def big_of(img):
    """the 4x picture, kept next to the original so the Short does not compute it again"""
    p = img + ".x4.jpg"; b = cv2.imread(p) if os.path.exists(p) else None
    if b is None:
        b = sharpen4x(cv2.imread(img)); t = f"{p}.{os.getpid()}.jpg"; cv2.imwrite(t, b, [cv2.IMWRITE_JPEG_QUALITY, 96, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]); os.replace(t, p)
    return b


def depth_of(im):
    """0 = far, 1 = near, small and smooth. Flat 0.5 when the model cannot be loaded: the shot is then a plain camera move"""
    try:
        p = MODELS + "/midas_small.onnx"
        if not os.path.exists(p) or os.path.getsize(p) < 6e7:
            import urllib.request
            os.makedirs(MODELS, exist_ok=True); urllib.request.urlretrieve(MIDAS, p + ".tmp"); os.replace(p + ".tmp", p)
        x = cv2.cvtColor(cv2.resize(im, (256, 256), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        x = (x - (.485, .456, .406)) / (.229, .224, .225)
        d = _sess("midas", p).run(None, {"0": x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
        lo, hi = np.percentile(d, (2, 98)); d = np.clip((d - lo) / max(1e-6, hi - lo), 0, 1).astype(np.float32)
    except Exception as e:
        print("depth: flat,", str(e)[:120], flush=True); d = np.full((256, 256), .5, np.float32)
    d = cv2.resize(d, (480, 270), interpolation=cv2.INTER_CUBIC)
    return np.clip(cv2.GaussianBlur(cv2.dilate(d, np.ones((7, 7), np.uint8)), (0, 0), 4), 0, 1)


def grade(im, m):
    """film curve, tint and halation, once per picture (so it costs nothing per frame)"""
    M = MOODS[m]; mid = float(np.mean(cv2.cvtColor(cv2.resize(im, (192, 108), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)[16:92, 28:164])) / 255
    ex = min(1.0, max(.58, math.log(.40) / math.log(max(.02, mid)))) if mid < .40 else 1.0  # open up a dark picture, like a camera would, so faces stay visible on a phone
    t = np.arange(256, dtype=np.float32) / 255; lut = np.zeros((256, 1, 3), np.uint8)
    for c in range(3):  # BGR
        k = 2 - c; y = (t ** ex - .5) * M["con"] + .5; y = y + .035 * np.sin(2 * math.pi * (t - .5)) * -1
        y = np.where(y > .82, .82 + (y - .82) * .62, y) * M["gain"][k] + M["lift"][k] / 255 * (1 - t) ** 2 + .012
        lut[:, 0, c] = np.clip(y * 255, 0, 255)
    im = cv2.LUT(im, lut)
    g = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); im = cv2.addWeighted(im, M["sat"], g, 1 - M["sat"], 0)
    s = cv2.resize(im, (im.shape[1] // 8, im.shape[0] // 8), interpolation=cv2.INTER_AREA).astype(np.float32)
    hot = np.clip(s - 186, 0, None); hot = hot * min(1.0, .05 / max(.01, float((s.max(2) > 200).mean())));  # small lights glow, a bright wall does not
    glow = cv2.GaussianBlur(hot, (0, 0), 9) * (.55, .75, 1.15) + cv2.GaussianBlur(hot, (0, 0), 28) * .5
    return cv2.add(im, cv2.resize(np.clip(glow, 0, 255).astype(np.uint8), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR))


class Plate:
    """one picture ready for the camera: sharp and out-of-focus versions at about 1.12x the frame, plus depth"""
    def __init__(s, im, W, H, mood, big=None):
        flat = mood == "comedy"; big = big if big is not None else sharpen4x(im); PW, PH = int(W * 1.12), int(H * 1.12); h, w = big.shape[:2]
        k = max(PW / w, PH / h); d = depth_of(im)
        if W < H:  # vertical Short: keep the most important third of the wide picture in frame (nearest + most detailed)
            e = np.abs(cv2.Laplacian(cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (480, 270)), cv2.CV_32F)); col = (cv2.GaussianBlur(e, (0, 0), 6) * (.3 + d)).sum(0)
            cw = max(8, int(480 * (PW / PH) / (w / h))); run = np.convolve(col, np.ones(cw), "valid"); run = run * np.exp(-(np.linspace(-1, 1, len(run)) / .5) ** 2); x0 = int(run.argmax())
            big = big[:, int(x0 / 480 * w):int((x0 + cw) / 480 * w)]; d = d[:, x0:x0 + cw]
        big = cv2.resize(big, (max(PW, int(big.shape[1] * PH / big.shape[0])), PH) if W < H else (int(w * k + .5), int(h * k + .5)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        y0, x0 = (big.shape[0] - PH) // 4, (big.shape[1] - PW) // 2; big = grade(big[y0:y0 + PH, x0:x0 + PW], mood)
        s.d = cv2.resize(d, (max(8, W // 8), max(8, H // 8)), interpolation=cv2.INTER_LINEAR); s.W, s.H, s.PW, s.PH = W, H, PW, PH
        small = cv2.resize(big, (PW // 4, PH // 4), interpolation=cv2.INTER_AREA); r = 2.6 * H / 2160
        soft = cv2.resize(cv2.GaussianBlur(small, (0, 0), max(.8, r)), (PW, PH), interpolation=cv2.INTER_CUBIC); D = cv2.resize(d, (PW, PH), interpolation=cv2.INTER_LINEAR)
        def mix(mask):
            a = (np.clip(mask, 0, 1) * 255).astype(np.uint8); a = cv2.merge([a, a, a]); return cv2.add(cv2.multiply(big, 255 - a, scale=1 / 255), cv2.multiply(soft, a, scale=1 / 255))
        s.near = big if flat else mix((.45 - D) * 1.9)   # focus on the subject, background soft
        s.far = big if flat else mix((D - .62) * 2.2)    # focus on the distance, foreground soft
        s.flat = float(d.std()) < .05


LENS = ["wide establishing shot, 24mm lens, volumetric light", "medium shot, 50mm lens, natural window light, film still", "close-up, 85mm lens, shallow depth of field, film still",
        "low angle shot, 35mm lens, dramatic side light", "over the shoulder view, foreground out of focus, 50mm lens", "high angle wide shot, golden rim light, atmospheric haze"]
MOVES = [  # name, zoom from-to, track x from-to, crane y from-to (share of the spare picture), depth push, focus from-to (0 near, 1 far)
    ("push",   1.00, 1.09, 0, 0, 0, 0, .9, 0, 0), ("track_r", 1.05, 1.06, -.8, .8, 0, 0, .1, 0, 0), ("reveal", 1.10, 1.01, 0, 0, .5, -.2, -.7, 1, 0),
    ("crane",  1.04, 1.07, .1, -.1, .9, -.7, .2, 0, 0), ("track_l", 1.06, 1.05, .8, -.8, .1, -.1, .1, 0, 0), ("close", 1.24, 1.34, .3, -.1, -.2, .1, .5, 0, 0),
    ("rack",   1.08, 1.11, -.2, .2, 0, 0, .3, 1, 0), ("low",    1.16, 1.12, -.4, .4, .5, .2, .4, 0, 0)]


def shots_of(dur, seed):
    """a long line of narration is cut into shots of 3 to 5 s, each with another camera move, like an edited film"""
    n = max(1, round(dur / 4.2)); cuts = np.linspace(0, dur, n + 1)
    for i in range(1, n): cuts[i] += .5 * math.sin(seed * 1.7 + i * 2.1)
    k = seed % len(MOVES); return [(cuts[i], cuts[i + 1], MOVES[(k + i * 5 + (i > 0)) % len(MOVES)]) for i in range(n)]


def ease(u): u = min(1, max(0, u)); return u * u * (3 - 2 * u)


_G = {}


def grid(w, h):
    if (w, h) not in _G: _G[(w, h)] = np.meshgrid(np.linspace(-1, 1, w, dtype=np.float32), np.linspace(-1, 1, h, dtype=np.float32))
    return _G[(w, h)]


def noise_tile(seed=3, n=512):
    if ("n", seed) not in _G:
        r = np.random.default_rng(seed); a = np.zeros((n, n), np.float32)
        for k, g in ((4, 1), (8, .6), (16, .35), (32, .2)):
            t = r.random((k, k)).astype(np.float32); t = np.tile(t, (3, 3)); a += cv2.resize(t, (n * 3, n * 3), interpolation=cv2.INTER_CUBIC)[n:2 * n, n:2 * n] * g
        _G[("n", seed)] = (a - a.min()) / (a.max() - a.min())
    return _G[("n", seed)]


def camera(pl, mv, u, t, whip=0.0):
    """one frame through the virtual camera"""
    _, z0, z1, x0, x1, y0, y1, push, f0, f1 = mv; e = .5 * u + .5 * ease(u); W, H = pl.W, pl.H
    z = z0 + (z1 - z0) * e; sx, sy = (pl.PW - W / z) / 2 * .72, (pl.PH - H / z) / 2 * .72
    hx = (math.sin(t * .9) + .5 * math.sin(t * 2.3 + 1)) * W * .0011; hy = (math.cos(t * .7) + .5 * math.sin(t * 1.9)) * H * .0014  # a human hand holds the camera
    tx = sx * (x0 + (x1 - x0) * e) + hx + whip * W * .5; ty = sy * (y0 + (y1 - y0) * e) * .7 - (pl.PH - H / z) / 2 * .42 + hy  # head room: when the camera is close, crop from below, not through the head
    gx, gy = grid(W // 8, H // 8); d = pl.d - .45; par = 0 if pl.flat else 1
    zz = z * (1 + par * .05 * push * (e - .5) * d)
    k = par * W * .013
    mx = pl.PW / 2 + gx * (W / 2) / zz + tx - d * k * (x1 - x0) * (e - .5) * -2
    my = pl.PH / 2 + gy * (H / 2) / zz + ty - d * k * (y1 - y0) * (e - .5) * -2
    mx = cv2.resize(mx.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR); my = cv2.resize(my.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
    fo = f0 + (f1 - f0) * ease((u - .25) / .3)
    src = pl.near if fo <= .01 else pl.far if fo >= .99 else None
    if src is not None: fr = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    else: fr = cv2.addWeighted(cv2.remap(pl.near, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101), 1 - fo, cv2.remap(pl.far, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101), fo, 0)
    if abs(whip) > .01:
        q = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA); q = cv2.blur(q, (max(3, int(W / 4 * min(.25, abs(whip)))), 1)); fr = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)
    return fr


def air(fr, pl, mood, t, seed, leak=0.0):
    """dust, haze that thickens with distance, a slow light shaft and a light leak: drawn small, laid over the frame like light"""
    W, H = pl.W, pl.H; w, h = W // 8, H // 8
    if mood == "comedy": return fr  # cartoons stay clean
    col = np.array(MOODS[mood]["dust"][::-1], np.float32) / 255; L = np.zeros((h, w), np.float32)
    n = noise_tile(); ox, oy = int(t * 7 + seed * 31) % 512, int(t * 2.2 + seed * 17) % 512
    hz = np.roll(np.roll(n, -ox, 1), -oy, 0); hz = cv2.resize(hz[:256, :], (w, h), interpolation=cv2.INTER_LINEAR); L += np.clip(hz - .42, 0, 1) * (1 - pl.d) * 34
    gx, gy = grid(w, h); ray = np.exp(-((gx * .8 + gy * .55 + .55 + .06 * math.sin(t * .3)) / .16) ** 2) * np.clip(1 - (gy + 1) / 2.4, 0, 1); L += ray * 13
    r = np.random.default_rng(seed); q = r.random((46, 5))
    for a, b, c, s, f in q:
        x = (a + t * .012 * (c - .35) + .012 * math.sin(t * .6 + f * 9)) % 1.1 - .05; y = (b - t * .018 * (.3 + c)) % 1.1 - .05; R = (.6 + 2.6 * s * s) * max(w, h) / 480
        cv2.circle(L, (int(x * w * 8), int(y * h * 8)), int(R * 8), float(14 + 60 * c * (.55 + .45 * math.sin(t * (1 + f) + f * 20))) / (1 + s * 2.2), -1, cv2.LINE_AA, 3)
    L = cv2.GaussianBlur(L, (0, 0), .9)[..., None] * col
    if leak > 0: L = L + (np.exp(-((gx - 1.25 + leak) / .5) ** 2) * math.sin(math.pi * min(1, leak)) * 95)[..., None] * np.array([.25, .55, 1], np.float32)
    fr = cv2.add(fr, cv2.resize(np.clip(L, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR))
    if ("v", w, h) not in _G: _G[("v", w, h)] = cv2.cvtColor(cv2.resize((np.clip((gx ** 2 * .8 + gy ** 2 * .7) - .55, 0, 1) * 44).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR), cv2.COLOR_GRAY2BGR)
    fr = cv2.subtract(fr, _G[("v", w, h)])
    if ("g", W, H) not in _G:  # soft film grain, eight patterns in turn
        rr = np.random.default_rng(5); _G[("g", W, H)] = [cv2.cvtColor(np.clip(cv2.GaussianBlur(rr.normal(0, 5.5 if W > 2000 else 4, (H, W)).astype(np.float32), (0, 0), .9 if W > 2000 else .6) + 6, 0, 12).astype(np.uint8), cv2.COLOR_GRAY2BGR) for _ in range(4)]
    g = _G[("g", W, H)][int(t * FPS) % 4]; return cv2.subtract(cv2.add(fr, g), (6, 6, 6, 0))


# ---------------- words on screen ----------------
def font(size, name="Mukta-ExtraBold.ttf"): return ImageFont.truetype(f"{FONTS}/{name}", int(size))


def text_img(txt, size, color, maxw, name="Mukta-ExtraBold.ttf", align="center", lead=1.18, shadow=.75, stroke=0):
    """wrapped text -> (BGR, alpha) with a soft shadow, drawn at the final size"""
    f = font(size, name); lines, cur = [], ""
    for w in str(txt).split():
        if f.getlength((cur + " " + w).strip()) > maxw and cur: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    lines.append(cur); lh = int(size * lead); P = int(size * .5); w = int(max(f.getlength(x) for x in lines)) + 2 * P; h = lh * len(lines) + 2 * P
    a = Image.new("L", (w, h), 0); dr = ImageDraw.Draw(a)
    for i, x in enumerate(lines): dr.text((P if align == "left" else (w - f.getlength(x)) / 2, P + i * lh - size * .12), x, font=f, fill=255)
    a = np.array(a); sh = cv2.GaussianBlur(cv2.dilate(a, np.ones((max(1, int(size * .05)),) * 2, np.uint8)), (0, 0), size * .09)
    al = np.maximum(a, (np.clip(sh.astype(np.float32) * 1.5, 0, 255) * shadow).astype(np.uint8)); rgb = np.zeros((h, w, 3), np.uint8)
    for c in range(3): rgb[..., c] = (a.astype(np.float32) / 255 * color[2 - c]).astype(np.uint8)
    return rgb, al  # premultiplied


def put(fr, im, x, y, o=1.0):
    if o <= .01: return
    rgb, al = im; h, w = al.shape; H, W = fr.shape[:2]; x, y = int(x), int(y); x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    c = rgb[y0 - y:y1 - y, x0 - x:x1 - x]; a = al[y0 - y:y1 - y, x0 - x:x1 - x]
    if o < .99: c = cv2.convertScaleAbs(c, alpha=o); a = cv2.convertScaleAbs(a, alpha=o)
    R = fr[y0:y1, x0:x1]; R[:] = cv2.add(cv2.multiply(R, cv2.merge([255 - a] * 3), scale=1 / 255), c)


def phrases(say, dur, per=38):
    """narration in readable pieces, timed by their length"""
    out, cur = [], ""
    for w in say.split():
        if cur and (len(cur) + len(w) + 1 > per or cur[-1] in "।?!"): out.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    if cur: out.append(cur)
    n = sum(len(x) + 3 for x in out); t = 0; r = []
    for x in out: d = dur * (len(x) + 3) / n; r.append((t, t + d, x)); t += d
    return r


# ---------------- sound ----------------
def _lp(x, hz):
    k = max(1, int(SR / hz / 2.2)); y = np.convolve(x, np.ones(k, np.float32) / k, "same"); return np.convolve(y, np.ones(k, np.float32) / k, "same").astype(np.float32)


def _loop(x, n):
    k = SR // 2; f = np.linspace(0, 1, k, dtype=np.float32); x = x.copy(); x[:k] = x[:k] * f + x[-k:] * (1 - f); x = x[:-k]; return np.tile(x, n // len(x) + 1)[:n]


PLACES = [("rain", ("rain", "monsoon", "storm", "umbrella")), ("water", ("river", "sea", "ocean", "waterfall", "lake", "ghat", "beach", "water")), ("fire", ("fire", "stove", "kitchen", "cooking", "pan ", "tawa", "diya", "flame")),
          ("city", ("city", "street", "traffic", "market", "bazaar", "station", "shop", "crowd", "road")), ("birds", ("forest", "garden", "morning", "village", "field", "park", "jungle", "sunrise", "tree")),
          ("night", ("night", "moon", "bedroom", "dark")), ("wind", ("mountain", "desert", "ruin", "fort", "temple", "sky", "cliff", "snow", "hill")), ("room", ("",))]


def ambience(kind, n, seed):
    r = np.random.default_rng(seed); N = SR * 9; w = r.standard_normal(N).astype(np.float32); t = np.arange(N) / SR
    if kind == "rain": x = w - _lp(w, 2500); x *= .5; x += _lp(w, 400) * .8
    elif kind == "water": x = _lp(w, 900) * (1 + .5 * np.sin(2 * np.pi * t / 4.5)) + (w - _lp(w, 3000)) * .06
    elif kind == "fire":
        x = _lp(w, 250) * .6; c = np.zeros(N, np.float32); c[r.integers(0, N, 260)] = r.uniform(-1, 1, 260); x += np.convolve(c, np.exp(-np.arange(400) / 45).astype(np.float32), "same") * .5
    elif kind == "city": x = _lp(w, 180) * 2.2 + _lp(w, 700) * .3 * (1 + .6 * np.sin(2 * np.pi * t / 3.1))
    elif kind in ("birds", "night"):
        x = _lp(w, 500) * .35
        for _ in range(16 if kind == "birds" else 0):
            i = int(r.integers(0, N - SR)); m = int(SR * r.uniform(.06, .16)); f0 = r.uniform(2400, 4600); s = np.arange(m) / SR
            for k in range(int(r.integers(2, 5))): j = i + int(k * m * 1.35); x[j:j + m] += (np.sin(2 * np.pi * (f0 * s + 5200 * s * s * r.choice([-1, 1]))) * np.sin(np.pi * s / s[-1]) ** 2 * .10).astype(np.float32)[:max(0, N - j)]
        if kind == "night": x += (np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 17 * t) > .2) * (np.sin(2 * np.pi * .9 * t) > -.2) * .022).astype(np.float32)
    elif kind == "wind": x = _lp(w, 420) * (1 + .7 * np.sin(2 * np.pi * t / 9 * 2)) + _lp(w, 1200) * .15
    else: x = _lp(w, 240)
    x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9); return _loop(x.astype(np.float32), n)


def score(mood, dur, seed):
    """original film score: warm string-like pads over a low drone, sparse piano, a pulse that comes and goes"""
    n = int(dur * SR); M = MOODS[mood]
    if not M["chords"]:
        import bgm
        rng = np.random.default_rng(seed); names = list(bgm.RAGAS); cfg = {"scale": [0, 2, 4, 7, 9] if mood == "comedy" else list(bgm.RAGAS[names[seed % len(names)]][0]), "sa": 146.8, "bpm": 108 if mood == "comedy" else 60, "tabla": True, "rain": False}
        b = bgm.compose(mood, dur / 60 + .05, rng, cfg).mean(1); return np.interp(np.arange(n) / SR, np.arange(len(b)) / bgm.SR, b).astype(np.float32)
    r = np.random.default_rng(seed); x = np.zeros(n + SR * 12, np.float32); L = 7.2; cache = {}
    def tone(f, d, br):
        m = int(d * SR); t = np.arange(m) / SR; y = np.zeros(m, np.float32)
        for det in (-.35, 0, .4):
            for h in range(1, 9):
                if f * h < 5200: y += (np.sin(2 * np.pi * (f * h + det * h) * t + h * det * 3) / h ** (1.9 - br)).astype(np.float32)
        a = int(1.9 * SR); e = np.ones(m, np.float32); e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2; b = int(2.8 * SR); e[-b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2; return y * e * .1
    def key(f, d=3.2):
        t = np.arange(int(d * SR)) / SR; return sum(np.sin(2 * np.pi * f * h * t * (1 + .0004 * h * h)) * np.exp(-t * (1.3 + .8 * h)) / h ** 1.4 for h in range(1, 7)).astype(np.float32) * .3
    def drum(f, d):
        t = np.arange(int(d * SR)) / SR; return (np.sin(2 * np.pi * np.cumsum(f * (1 + 1.6 * np.exp(-t * 26))) / SR) * np.exp(-t * 7)).astype(np.float32)
    def lay(y, at, g):
        j = max(0, int(at * SR)); m = min(len(y), len(x) - j)
        if m > 0: x[j:j + m] += y[:m] * g
    i = 0; at = 0.0
    while at < dur:
        ch = M["chords"][i % 4]; inten = .55 + .45 * math.sin(math.pi * min(1, at / max(1, dur)) ** .8) + (.25 if at > dur * .82 else 0)
        for k, s in enumerate(ch):
            f = M["root"] * 2 ** (s / 12) * (2 if k else 1); kk = (round(f, 2), k > 1)
            if kk not in cache: cache[kk] = tone(f, L + 2.4, .25 + .25 * (k > 1))
            lay(cache[kk], at, (.8 if k == 0 else .5) * inten)
        for b in range(8):
            if r.random() < .5 * M["piano"]: lay(key(M["root"] * 4 * 2 ** (ch[int(r.integers(0, 4))] / 12) * (2 if r.random() < .25 else 1)), at + b * L / 8 + r.normal(0, .012), .34 * r.uniform(.6, 1))
            if M["pulse"] and i % 8 >= 2 and (b % 2 == 0 or M["pulse"] > 1): lay(drum(M["root"], .7), at + b * L / 8, .55 * inten * (1 if b % 4 == 0 else .55))
        i += 1; at += L
    x = x[:n]; d1, d2 = int(.061 * SR), int(.113 * SR); wet = _lp(np.pad(x, (d1, 0))[:n] * .5 + np.pad(x, (d2, 0))[:n] * .38, 2600); return x + wet * .7


def soundtrack(tl, total, mood, seed, out):
    """voice + score + place sound + effects -> one mastered wav"""
    import cine, voicefx, katha
    n = int(total * SR) + SR; v = np.zeros(n, np.float32); amb = np.zeros(n, np.float32); fx = np.zeros(n, np.float32); hit = lambda s, at, g: _add(fx, np.asarray(s, np.float32) * g, at)
    def _add(b, s, at): i = max(0, int(at * SR)); m = min(len(s), len(b) - i); b[i:i + m] += s[:m]
    last = None
    for i, e in enumerate(tl):
        if e["a"] is not None: _add(v, e["a"], e["t0"])
        k = next(p for p, w in PLACES if any(q in (e["sc"].get("art") or "").lower() for q in w)); m = int(e["dur"] * SR)
        a = ambience(k, m + SR // 2, 11 + len(k)); f = min(len(a) // 3, int(.35 * SR)); a[:f] *= np.linspace(0, 1, f); a[-f:] *= np.linspace(1, 0, f); _add(amb, a * (.013 if k != "room" else .006), e["t0"] - .2)
        if e["kind"] == "title": hit(cine.riser(1.5), e["t0"] - 1.5, .10); hit(cine.boom(1.6), e["t0"], .55)
        elif e["whip"]: hit(cine.whoosh(.5, i), e["t0"] - .26, .20)
        elif i and i % 5 == 0: hit(cine.boom(1.0), e["t0"], .22)
        for s0, _, _ in e["shots"][1:]: hit(cine.whoosh(.32, i + 9), e["t0"] + s0 - .16, .045)
        if e["kind"] == "card":
            for j in range(len(e["sc"].get("items") or [])): hit(_tick(), e["t0"] + e["dur"] * (.08 + .8 * j / max(1, len(e["sc"]["items"]))), .10)
    hit(cine.boom(1.8), .05, .6)
    v = voicefx.clean(v, SR); bed = score(mood, total + 1, seed)[:n]; bed = np.pad(bed, (0, n - len(bed))); f = int(2.5 * SR); bed[int(total * SR) - f:int(total * SR)] *= np.linspace(1, 0, f); bed[int(total * SR):] = 0
    peak = max(1e-6, np.abs(v).max()); v = v / peak * .8; mid = v + fx + amb + voicefx.mix_bed(v, bed, SR, 17 if mood != "comedy" else 21, 9)
    side = voicefx.mix_bed(v, np.pad(bed, (int(.017 * SR), 0))[:n] - bed, SR, 25, 17) + (np.roll(amb, 900) - amb) * .5 + (np.roll(fx, 500) - fx) * .25
    st = np.stack([mid + side, mid - side], 1); st = (st / max(1e-6, np.abs(st).max()) * .92).astype(np.float32); p = f"{out}/mix.wav"; sf.write(p, st, SR); return katha.master(p), st


def _tick():
    t = np.arange(int(.35 * SR)) / SR; return (np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 22) + .5 * np.sin(2 * np.pi * 1980 * t) * np.exp(-t * 30)).astype(np.float32)


# ---------------- the film ----------------
def fallback_plate(W, H, mood, seed):
    a = np.array(MOODS[mood]["accent"][::-1], np.float32); n = cv2.resize(noise_tile(seed % 5 + 1), (672, 384)); gx, gy = grid(672, 384)
    return np.clip((18 + 70 * n * np.exp(-(gx ** 2 + gy ** 2)))[..., None] * (a / 255 * .8 + .2), 0, 255).astype(np.uint8)


def render_scene(job):
    """one scene -> one silent h264 file (its own process, so all cores work)"""
    e, W, H, path, mood, img, meta = job; cv2.setNumThreads(2); t_in = time.time()
    im = cv2.imread(img) if img else None
    pl = Plate(im if im is not None else fallback_plate(W, H, mood, e["i"]), W, H, mood, big_of(img) if im is not None else None); vert = H > W; U = min(W, H) / 1080
    n = e["n"]; sc = e["sc"]; acc = MOODS[mood]["accent"]; wide = W * (.86 if vert else .78); T0 = e["t0"]
    dim = e["kind"] in ("title", "card", "quote")
    if dim:
        for k in ("near", "far"):
            x = cv2.resize(cv2.GaussianBlur(cv2.resize(getattr(pl, k), (pl.PW // 8, pl.PH // 8), interpolation=cv2.INTER_AREA), (0, 0), 1.2 if e["kind"] == "title" else 4), (pl.PW, pl.PH), interpolation=cv2.INTER_CUBIC)
            setattr(pl, k, cv2.convertScaleAbs(x, alpha=.55 if e["kind"] == "title" else .5))
    subs = [(a, b, text_img(x, (62 if vert else 46) * U, (255, 255, 255), wide, "Mukta-Bold.ttf" if not vert else "Mukta-ExtraBold.ttf")) for a, b, x in phrases(sc.get("say") or "", e["voice"], 24 if vert else 40)] if e["kind"] == "scene" else []
    head = items = sub = None
    if e["kind"] == "title":
        head = text_img(sc.get("title") or meta["title"], (112 if vert else 132) * U, (255, 255, 255), wide, "YatraOne-Regular.ttf" if mood == "bhakti" else "Mukta-ExtraBold.ttf", lead=1.12); sub = text_img(sc["sub"], 48 * U, acc, wide, "Mukta-Bold.ttf") if sc.get("sub") else None
    if e["kind"] in ("card", "quote"):
        head = text_img(sc.get("title") or "ज़रूरी बातें", (74 if vert else 84) * U, acc, W * .8, align="left"); items = [text_img(x, (52 if vert else 56) * U, (255, 255, 255), W * (.76 if vert else .72), "Mukta-Bold.ttf", "left", 1.25) for x in (sc.get("items") or phrases_only(sc.get("say") or ""))[:5]]
    brand = text_img(meta["channel"], 24 * U, (255, 255, 255), W, "Mukta-Bold.ttf", shadow=.5); hook = text_img(meta["head"], 84 * U, (255, 255, 255), wide) if vert and e["i"] == 0 else None
    cta = text_img("पूरा वीडियो चैनल पर देखिए", 58 * U, acc, wide) if vert and e.get("last") else None; bar = 0 if vert else int(H * .045)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", os.environ.get("FILM_PRESET", "veryfast"), "-crf", "23" if vert else "24", "-maxrate", "18M", "-bufsize", "36M",
                          "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-g", str(FPS * 2), "-threads", "2", path], stdin=subprocess.PIPE)
    for f in range(n) if not meta.get("still") else [int(n * .55)]:
        lt = f / FPS; t = T0 + lt; k = next((j for j, s in enumerate(e["shots"]) if s[0] <= lt < s[1]), len(e["shots"]) - 1); a, b, mv = e["shots"][k]
        w = 0.0
        if e["whip"] and lt < .17: w = -((1 - lt / .17) ** 2) * .7
        if e["whip_out"] and lt > n / FPS - .17: w = ((lt - (n / FPS - .17)) / .17) ** 2 * .7
        fr = camera(pl, mv, (lt - a) / max(.1, b - a), t, w); lk = min(1.6, lt / 1.1) if e["leak"] and lt < 1.7 else 0; fr = air(fr, pl, mood, t, e["i"] % 7 + 1, lk)
        o = 1.0
        if e["kind"] == "title":
            q = ease(lt / .7); s = 1.05 - .05 * ease(lt / max(1, n / FPS)); hh = head[1].shape[0]; y = H * .47 - hh / 2; put(fr, head, (W - head[1].shape[1]) / 2, y + (1 - q) * 26 * U, q)
            L = int(W * .11 * ease((lt - .35) / .6)); cv2.rectangle(fr, (W // 2 - L, int(y + hh)), (W // 2 + L, int(y + hh + 5 * U)), acc[::-1], -1) if L > 2 else None
            if sub: put(fr, sub, (W - sub[1].shape[1]) / 2, y + hh + 14 * U, ease((lt - .6) / .5))
        elif e["kind"] in ("card", "quote"):
            hs = sum(x[1].shape[0] - 26 * U for x in items) + head[1].shape[0]; x0 = W * (.1 if vert else .13); y = max(H * .1, (H - hs) / 2); put(fr, head, x0, y, ease(lt / .4)); y += head[1].shape[0] - 8 * U
            for j, it in enumerate(items):
                q = ease((lt - (n / FPS) * (.06 + .8 * j / max(1, len(items)))) / .45); ih = it[1].shape[0]
                if q > 0: cv2.rectangle(fr, (int(x0 + 28 * U), int(y + 34 * U)), (int(x0 + 34 * U), int(y + 34 * U + (ih - 68 * U) * q)), acc[::-1], -1); put(fr, it, x0 + 34 * U + (1 - q) * 30 * U, y, q)
                y += ih - 26 * U
        for a0, b0, im_ in subs:
            if a0 <= lt < b0: put(fr, im_, (W - im_[1].shape[1]) / 2, (H * .70 if vert else H - bar - im_[1].shape[0] - 6 * U), min(1, (lt - a0) / .12, max(.0, (b0 - lt) / .08)))
        if hook and lt < 3.2: put(fr, hook, (W - hook[1].shape[1]) / 2, H * .13, min(1, lt / .25 + .2, (3.2 - lt) / .4))
        if cta and lt > n / FPS - 2.4: put(fr, cta, (W - cta[1].shape[1]) / 2, H * .13, ease((lt - (n / FPS - 2.4)) / .4))
        if bar: fr[:bar] = 0; fr[-bar:] = 0
        put(fr, brand, W - brand[1].shape[1] - 18 * U, (bar + 6 * U) if not vert else H * .055, .62)
        if e["i"] == 0 and lt < .5 and not vert: fr = cv2.convertScaleAbs(fr, alpha=ease(lt / .5))
        if e.get("last") and n / FPS - lt < .9: fr = cv2.convertScaleAbs(fr, alpha=ease((n / FPS - lt) / .9))
        if meta.get("still"): cv2.imwrite(path + ".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 93])
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    if p.returncode: raise RuntimeError("encode failed " + path)
    print(f"scene {e['i']} {e['kind']} {W}x{H} {n} frames in {time.time() - t_in:.0f}s", flush=True); return path


def phrases_only(say): return [x for _, _, x in phrases(say, 1, 60)]


def assemble(tl, W, H, out, name, mood, imgs, meta, wav):
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    jobs = [(e, W, H, f"{out}/_{name}_{e['i']:03d}.mp4", mood, imgs[e["i"]], meta) for e in tl]
    with ProcessPoolExecutor(max(1, min(int(os.environ.get("FILM_JOBS", "0")) or (os.cpu_count() or 2) // 2, len(jobs))), mp_context=mp.get_context("spawn")) as ex: files = list(ex.map(render_scene, jobs))
    open(f"{out}/_{name}.txt", "w").write("".join(f"file '{os.path.abspath(f)}'\n" for f in files))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{out}/_{name}.txt", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", f"{out}/{name}.mp4"], check=True)
    for f in files + [f"{out}/_{name}.txt"]: os.remove(f)


def wanted(p):
    """film needs a real machine (the GitHub worker); the small server keeps the light renderer. Real moving clips also stay with the old one"""
    f = os.environ.get("FILM", "")
    return f != "0" and (f == "1" or (os.cpu_count() or 1) >= 4) and not any(str(s.get("art") or "").startswith("video:") for s in p["scenes"]) and sum(1 for s in p["scenes"] if s.get("art")) >= .5 * sum(1 for s in p["scenes"] if s.get("kind", "scene") == "scene")


def from_episode(ep):
    """a bhakti series episode (katha.py format) -> film project"""
    S = []
    for s in ep.SCENES:
        k = s.get("kind", "scene"); it = [str(i[-1]) if isinstance(i, (tuple, list)) else str(i) for i in (s.get("items") or [])]
        if k == "route": k = "card"
        S.append(dict(kind=k if k in ("scene", "title", "card", "quote") else "scene", say=s.get("say") or "", art=s.get("art") or "", title=s.get("title") or s.get("shloka") or "", sub=s.get("sub") or "", items=it, dur=float(s.get("dur") or 4), voice=s.get("voice") or ""))
    return dict(title=ep.TITLE, channel=ep.CHANNEL, style="bhakti", voice=getattr(ep, "VOICE", "hf_alpha"), speed=getattr(ep, "SPEED", .97), art_style=getattr(ep, "ART_STYLE", None), thumb_text=(getattr(ep, "THUMB", {}) or {}).get("text") or getattr(ep, "SHORT_HEAD", ""), scenes=S)


def timeline(p, speak):
    """project scenes -> timed scenes; speak(text, voice) returns 48 kHz speech or None"""
    tl = []; t = 0.0; order = [s for s in p["scenes"] if s["kind"] != "scene" or s["say"] or s["art"]]
    for i, s in enumerate(order):
        a = speak(s["say"], s.get("voice") or p["voice"]) if s["say"] and s["kind"] != "title" else None; v = len(a) / SR if a is not None else 0
        d = v + (.38 if i % 4 else .7) if a is not None else min(4.5, max(2.6, s["dur"])); nf = max(FPS, round(d * FPS)); seed = zlib.crc32((p["title"] + str(i)).encode()) % 997
        tl.append(dict(i=i, sc=s, kind=s["kind"], a=a, voice=max(.5, v), t0=t, dur=nf / FPS, n=nf, shots=shots_of(nf / FPS, seed) if s["kind"] == "scene" else [(0, nf / FPS, MOVES[0])], whip=False, whip_out=False, leak=False)); t += nf / FPS
    for i in range(1, len(tl)):
        if i % 6 == 3 and tl[i]["kind"] == tl[i - 1]["kind"] == "scene": tl[i]["whip"] = tl[i - 1]["whip_out"] = True
        if i % 7 == 5: tl[i]["leak"] = True
    if tl: tl[-1]["last"] = True
    return tl, t


def build(p, out, speak=None, fetch=None, stills=False, longres=(3840, 2160), shortres=None):
    import funncut
    os.makedirs(out, exist_ok=True); mood = mood_of(p); seed = zlib.crc32(p["title"].encode()) % 997 + 1
    if speak is None:
        import toon
        def speak(txt, voice):
            v = funncut.VOICES.get(voice, voice if voice[:3] in ("hf_", "hm_") else "hf_alpha"); sp = p["speed"] if not voice.startswith(("male", "hm_")) else p["speed"] * 1.02; a = toon.tts(txt, v, sp); return np.interp(np.arange(int(len(a) * 2)) / 2, np.arange(len(a)), a).astype(np.float32)
    if fetch is None:
        import aiart
        def fetch(pr, i): return aiart.fetch(f"{pr}, {p.get('art_style') or funncut.STYLES[p['style']]}" + ("" if p["style"] in ("comedy", "stickman") else ", " + LENS[i % len(LENS)]), 1344, 768, seed=seed * 100 + i)
    t0 = time.time(); tl, total = timeline(p, speak); print(f"film: {len(tl)} scenes, {total:.0f}s, mood {mood}", flush=True)
    try:
        import toon; toon._K = None
    except Exception: pass
    imgs, got = [], {}
    for e in tl:
        pr = e["sc"].get("art") or ""
        if pr and not pr.startswith("video:") and pr not in got: got[pr] = fetch(pr, e["i"])
        imgs.append(got.get(pr))
    real = [x for x in imgs if x]; print(f"film: {len(set(real))} pictures of {len({e['sc'].get('art') for e in tl if e['sc'].get('art')})}, {time.time() - t0:.0f}s", flush=True)
    if len(real) < max(1, sum(1 for e in tl if e["kind"] == "scene") * .5): raise RuntimeError("too few pictures for a film")
    for i in range(len(imgs)):  # a scene without its own picture (title, card) borrows the nearest one
        if not imgs[i]: imgs[i] = next((imgs[j] for k in range(1, len(imgs)) for j in (i + k, i - k) if 0 <= j < len(imgs) and imgs[j]), None)
    meta = {"title": p["title"].split("|")[0].strip(), "channel": p["channel"], "head": (p.get("thumb_text") or p["title"].split("|")[0]).strip()[:60], "still": stills}
    if stills:
        for e in tl: render_scene((e, *longres, f"{out}/s{e['i']:02d}.mp4", mood, imgs[e["i"]], meta))
        return total
    wav, st = soundtrack(tl, total, mood, seed, out); assemble(tl, *longres, out, "video", mood, imgs, meta, wav); print(f"film: long video done {time.time() - t0:.0f}s", flush=True)
    cut = []; s1 = 0.0
    for e in tl:
        if cut and s1 + e["dur"] > 56: break
        if e["kind"] == "title": continue  # a Short starts with the story, not with a name card
        c = dict(e, last=False, whip=False, whip_out=False); cut.append(c); s1 += e["dur"]
    cut[0]["i"] = 0; cut[-1]["last"] = True; parts = [st[int(c["t0"] * SR):int((c["t0"] + c["dur"]) * SR)] for c in cut]; idx = [e["i"] for e in tl if e["kind"] != "title"][:len(cut)]
    simg = [imgs[i] for i in idx]
    for k, c in enumerate(cut): c["i"] = k
    a = np.concatenate(parts); f = int(.6 * SR); a[-f:] *= np.linspace(1, 0, f)[:, None]; sf.write(f"{out}/_s.wav", a, SR)
    import katha
    swav = katha.master(f"{out}/_s.wav"); assemble(cut, *(shortres or (longres[1], longres[0])), out, "short", mood, simg, meta, swav)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{out}/short.mp4", "-vf", "scale=1080:1920:flags=area", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", f"{out}/short_1080.mp4"])  # Facebook and Instagram copy
    thumbnail(imgs, tl, p, mood, f"{out}/thumbnail.jpg")
    for x in ("mix.wav", "mix_m.wav", "_s.wav", "_s_m.wav"):
        try: os.remove(f"{out}/{x}")
        except OSError: pass
    print(f"film: done in {time.time() - t0:.0f}s", flush=True); return total


def thumbnail(imgs, tl, p, mood, path):
    """1280x720: the most striking picture, subject lit, three or four big words"""
    pool = [x for x in dict.fromkeys(imgs) if x]; best = max(pool[:max(3, len(pool) // 4)] if len(pool) > 3 else pool[:2], key=lambda x: (lambda m: float(m.std()) + float(cv2.cvtColor(m, cv2.COLOR_BGR2HSV)[..., 1].mean()) * .35)(cv2.resize(cv2.imread(x), (160, 90))))
    im = cv2.imread(best); im = cv2.resize(im, (1280, 720 if im.shape[1] / im.shape[0] < 1.8 else 720), interpolation=cv2.INTER_LANCZOS4) if abs(im.shape[1] / im.shape[0] - 16 / 9) < .1 else cv2.resize(im, (1280, 720))
    im = grade(im, mood); im = cv2.addWeighted(im, 1.06, im, 0, 2); im = cv2.addWeighted(im, 1.5, cv2.GaussianBlur(im, (0, 0), 3), -.5, 0)
    g = np.linspace(0, 1, 720, dtype=np.float32)[:, None, None]; im = (im * (1 - .72 * np.clip((g - .45) / .55, 0, 1))).astype(np.uint8)
    t = (p.get("thumb_text") or p["title"].split("|")[0]).strip()[:34]; size = 150
    while size > 70:
        x = text_img(t, size, (255, 255, 255), 1180, lead=1.05, shadow=1.0)
        if x[1].shape[0] < 400 and x[1].shape[1] <= 1290: break
        size -= 10
    put(im, x, 30 - size * .1, 720 - x[1].shape[0] + size * .22); cv2.rectangle(im, (0, 708), (1280, 720), MOODS[mood]["accent"][::-1], -1); cv2.imwrite(path, im, [cv2.IMWRITE_JPEG_QUALITY, 93])


if __name__ == "__main__":
    import funncut
    p = funncut.clean_project(json.load(open(sys.argv[1], encoding="utf-8"))); print("total", build(p, sys.argv[2], stills="--stills" in sys.argv))

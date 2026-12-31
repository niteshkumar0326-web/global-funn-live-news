"""Daily long video + Short for the bhakti and comedy channels (free, CPU, no AI keys).

python show.py <bhakti|comedy> <out_dir> <seed> <day_index> "<channel name>"
bhakti: long = mantra jaap (108/54/27/11 times) over a calm original bansuri bed, live jaap counter;
        Short = 'aaj ka mantra' card video (bhakti_short engine).
comedy: long = 8 original jokes acted by two cartoon characters with two AI voices; Short = first 2 jokes, vertical.
Writes out_dir/{video.mp4, short.mp4, thumbnail.jpg, meta.json}. Every day picks new content, palette and layout."""
import os, sys, json, math, random, subprocess, datetime, importlib, zlib
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont

APP = os.environ.get("GF_APP", os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
import bgm
from banks import jokes as JB, bhakti as BB

SR = 24000; FD = APP + "/fonts/"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
MODELS = os.environ.get("GF_MODELS", "/data/models")
_K = None; _F = {}


def tts(text, voice, speed=1.0):
    global _K
    if _K is None:
        from kokoro_onnx import Kokoro
        _K = Kokoro(MODELS + "/kokoro.onnx", MODELS + "/voices.bin")
    a, sr = _K.create(text, voice=voice, speed=speed, lang="hi")
    assert sr == SR
    a = a.astype(np.float32); nz = np.where(np.abs(a) > 0.01)[0]
    if len(nz): a = a[max(0, nz[0] - 200):nz[-1] + 1200]
    return a


def font(name, size):
    k = (name, size)
    if k not in _F: _F[k] = ImageFont.truetype(FD + name, size)
    return _F[k]


def text_rgba(txt, size, col, fname="Mukta-ExtraBold.ttf", maxw=1000, stroke=0, scol=(0, 0, 0), lh=1.15):
    f = font(fname, size); dr = ImageDraw.Draw(Image.new("L", (1, 1)))
    words = txt.split(); lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=f) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    asc, desc = f.getmetrics(); h1 = int((asc + desc) * lh)
    W = int(max(dr.textlength(l, font=f) for l in lines)) + 2 * stroke + 8; H = h1 * len(lines) + 2 * stroke + 8
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (W - d.textlength(l, font=f)) / 2
        d.text((x, stroke + 4 + i * h1), l, font=f, fill=tuple(col) + (255,), stroke_width=stroke, stroke_fill=tuple(scol) + (255,))
    return np.array(im)


def blit(dst, src, cx, cy, a=1.0, scale=1.0):
    if a <= 0.01 or src is None: return
    a = min(1.0, a)
    if abs(scale - 1) > 0.01:
        src = cv2.resize(src, (max(1, int(src.shape[1] * scale)), max(1, int(src.shape[0] * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = src.shape[:2]; HH, WW = dst.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2); x1, y1 = max(0, x0), max(0, y0); x2, y2 = min(WW, x0 + w), min(HH, y0 + h)
    if x2 <= x1 or y2 <= y1: return
    s = src[y1 - y0:y2 - y0, x1 - x0:x2 - x0]; roi = dst[y1:y2, x1:x2, :3]
    al = (s[:, :, 3:4].astype(np.uint16) * int(a * 255)) // 255
    rgb = s[:, :, :3] if dst.shape[2] == 4 else s[:, :, 2::-1]  # layers are RGBA; video frames are BGR
    roi[:] = ((rgb.astype(np.uint16) * al + roi.astype(np.uint16) * (255 - al)) // 255).astype(np.uint8)
    if dst.shape[2] == 4: dst[y1:y2, x1:x2, 3] = np.maximum(dst[y1:y2, x1:x2, 3], s[:, :, 3])


def ease(t): t = min(1, max(0, t)); return 1 - (1 - t) ** 3
def pop(t): t = min(1, max(0, t)); return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2 if t < 1 else 1.0


def music(preset, secs, rng):
    sc = [0, 2, 4, 7, 9] if preset == "comedy" else list(bgm.RAGAS[rng.choice(list(bgm.RAGAS))][0])
    cfg = {"scale": sc, "sa": float(rng.choice([138.6, 146.8, 155.6])), "bpm": int(rng.integers(104, 118) if preset == "comedy" else rng.integers(56, 66)),
           "tabla": False, "voice": True, "rain": False,
           "pal": bgm.PALETTES[preset][int(rng.integers(len(bgm.PALETTES[preset])))], "petals": int(rng.choice([8, 12, 16])),
           "vstyle": "mandala" if preset == "bhakti" else "bounce"}
    a = bgm.compose(preset, secs / 60 + .05, rng, cfg)
    if a.ndim > 1: a = a.mean(1)
    return a[:int(secs * SR)].astype(np.float32), cfg


def ffpipe(path, w, h, fps, wav=None, crf=22):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
    if wav: cmd += ["-i", wav, "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def norm(x, peak=.9):
    return (x / max(1e-6, np.abs(x).max()) * peak).astype(np.float32)


# ======================= COMEDY =======================
LOOKS = {  # skin, hair, shirt, extra
    "uncle": ((224, 172, 132), (40, 30, 25), (60, 110, 200), "moustache"), "aunty": ((232, 180, 140), (25, 20, 20), (220, 60, 120), "bun"),
    "teacher": ((230, 182, 142), (50, 30, 20), (130, 70, 180), "glasses"), "kid": ((236, 190, 150), (30, 25, 20), (250, 170, 30), "cap"),
    "doctor": ((220, 170, 130), (90, 90, 90), (245, 245, 245), "glasses"), "guy": ((210, 160, 120), (20, 20, 20), (40, 170, 120), ""),
    "guy2": ((228, 178, 138), (120, 60, 30), (230, 80, 60), "cap"), "shop": ((215, 165, 125), (30, 30, 30), (240, 200, 60), "moustache"),
    "boss": ((222, 175, 135), (70, 70, 70), (40, 50, 70), "tie"), "granny": ((225, 180, 145), (235, 235, 235), (200, 120, 60), "bun"),
    "grandpa": ((215, 168, 130), (230, 230, 230), (150, 120, 90), "moustache"),
}
VOICES = {"m": ["hm_omega", "hm_psi"], "f": ["hf_alpha", "hf_beta"]}
PAL = [((255, 214, 90), (255, 120, 150)), ((110, 210, 255), (180, 140, 255)), ((140, 230, 170), (255, 220, 110)),
       ((255, 170, 110), (255, 110, 120)), ((120, 180, 255), (120, 240, 220)), ((250, 200, 230), (160, 170, 255))]


def bgr(c): return (int(c[2]), int(c[1]), int(c[0]))


def draw_person(img, x, y, s, look, talk=0.0, laugh=0.0, bob=0.0, flip=False):
    skin, hair, shirt, extra = LOOKS[look]; y = int(y - bob * s * .06)
    cv2.ellipse(img, (x, int(y + s * 1.05)), (int(s * .75), int(s * .55)), 0, 180, 360, bgr(shirt), -1, cv2.LINE_AA)
    if extra == "tie": cv2.fillPoly(img, [np.int32([(x - s * .07, y + s * .55), (x + s * .07, y + s * .55), (x, y + s * .95)])], bgr((200, 40, 40)), cv2.LINE_AA)
    cv2.circle(img, (x, y), int(s * .5), bgr(skin), -1, cv2.LINE_AA)
    cv2.ellipse(img, (x, int(y - s * .12)), (int(s * .52), int(s * .42)), 0, 180, 360, bgr(hair), -1, cv2.LINE_AA)
    if extra == "bun": cv2.circle(img, (x + (-1 if flip else 1) * int(s * .38), int(y - s * .42)), int(s * .18), bgr(hair), -1, cv2.LINE_AA)
    if extra == "cap":
        cv2.ellipse(img, (x, int(y - s * .2)), (int(s * .54), int(s * .36)), 0, 180, 360, bgr((220, 50, 50)), -1, cv2.LINE_AA)
        cv2.ellipse(img, (x + (-1 if flip else 1) * int(s * .4), int(y - s * .2)), (int(s * .3), int(s * .07)), 0, 0, 360, bgr((200, 40, 40)), -1, cv2.LINE_AA)
    ey = int(y + s * .02)
    for dx in (-.18, .18):
        ex = int(x + dx * s)
        if laugh > .5: cv2.ellipse(img, (ex, ey), (int(s * .07), int(s * .05)), 0, 180, 360, (30, 30, 30), 4, cv2.LINE_AA)
        else:
            cv2.circle(img, (ex, ey), int(s * .075), (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(img, (ex + (-1 if flip else 1) * int(s * .02), ey), int(s * .04), (30, 30, 30), -1, cv2.LINE_AA)
    if extra == "glasses":
        for dx in (-.18, .18): cv2.circle(img, (int(x + dx * s), ey), int(s * .11), (40, 40, 40), 3, cv2.LINE_AA)
        cv2.line(img, (int(x - .07 * s), ey), (int(x + .07 * s), ey), (40, 40, 40), 3, cv2.LINE_AA)
    if extra == "moustache": cv2.ellipse(img, (x, int(y + s * .2)), (int(s * .16), int(s * .05)), 0, 180, 360, bgr(hair), -1, cv2.LINE_AA)
    my = int(y + s * .3)
    if laugh > .5: cv2.ellipse(img, (x, my - int(s * .03)), (int(s * .2), int(s * .15)), 0, 0, 180, (40, 20, 90), -1, cv2.LINE_AA)
    elif talk > .05: cv2.ellipse(img, (x, my), (int(s * .1), max(2, int(s * .02 + s * .1 * talk))), 0, 0, 360, (40, 20, 90), -1, cv2.LINE_AA)
    else: cv2.ellipse(img, (x, my), (int(s * .12), int(s * .05)), 0, 10, 170, (40, 20, 90), 4, cv2.LINE_AA)


def bubble(txt, maxw, size, col=(255, 255, 255), tail=0):
    t = text_rgba(txt, size, (25, 25, 35), maxw=maxw)
    w, h = t.shape[1] + 70, t.shape[0] + 50; pad = 40
    im = np.zeros((h + pad, w, 4), np.uint8)
    cv2.rectangle(im, (0, 0), (w - 1, h - 1), (*col, 255), -1); r = 34
    for cx, cy in ((r, r), (w - r, r), (r, h - r), (w - r, h - r)): pass
    im2 = Image.new("RGBA", (w, h + pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im2)
    d.rounded_rectangle([3, 3, w - 4, h - 4], 34, fill=col + (255,), outline=(30, 30, 40, 255), width=5)
    if tail:
        tx = w * (.25 if tail < 0 else .75)
        d.polygon([(tx - 26, h - 8), (tx + 26, h - 8), (tx + tail * 18, h + pad - 4)], fill=col + (255,), outline=(30, 30, 40, 255))
        d.line([(tx - 23, h - 7), (tx + 23, h - 7)], fill=col + (255,), width=7)
    im = np.array(im2); blit(im, t, w / 2, h / 2); return im


def comedy(out, seed, day, chname):
    rng = np.random.default_rng(seed); off = zlib.crc32(chname.encode()) % 997
    perm = np.random.default_rng(off).permutation(len(JB.JOKES)); N = 10
    picks = [JB.JOKES[perm[(day * N + i) % len(perm)]] for i in range(N)]
    vm = VOICES["m"][:] ; vf = VOICES["f"][:]
    if off % 2: vm.reverse(); vf.reverse()
    pal = PAL[(day + off) % len(PAL)]; layout = (day + off) % 3  # 0 stage, 1 park, 2 room
    # ---- audio script ----
    intro = f"नमस्ते दोस्तों! {chname} में आपका स्वागत है। आज सुनिए दस मज़ेदार चुटकुले। हँसी आए, तो लाइक ज़रूर कीजिए!"
    outro = "कौन सा चुटकुला सबसे मज़ेदार लगा? कमेंट में नंबर लिखिए। और ऐसे ही चुटकुलों के लिए चैनल को सब्सक्राइब कीजिए!"
    narr = vf[0] if off % 3 == 0 else vm[0]
    segs = [("intro", None, intro, narr)]
    for ji, jk in enumerate(picks):
        segs.append(("card", ji, f"चुटकुला नंबर {ji + 1}", narr))
        sp = []
        for s, line in jk:
            if s not in sp: sp.append(s)
        vmap = {}
        for k2, who in enumerate(sp):
            g = JB.CAST[who][1]; lst = vm if g == "m" else vf
            same = k2 > 0 and JB.CAST[sp[0]][1] == g
            vmap[who] = lst[1] if same else lst[0]
        for li, (s, line) in enumerate(jk):
            segs.append(("line", ji, (s, line, li == len(jk) - 1), vmap[s]))
    segs.append(("outro", None, outro, narr))
    clips = []
    for kind, ji, payload, v in segs:
        txt = payload if isinstance(payload, str) else payload[1]
        a = tts(txt, v, 1.0 if kind == "line" else 1.05)
        gap = .35 if kind == "line" else .5
        if kind == "line" and payload[2]: gap = 2.0
        if kind == "card": gap = .4
        clips.append((kind, ji, payload, a, len(a) / SR + gap))
    tl, t0 = [], .6
    for c in clips: tl.append((t0,) + c); t0 += c[4]
    total = t0 + .8
    voice = np.zeros(int(total * SR) + SR, np.float32)
    for st, kind, ji, payload, a, dur in tl:
        i = int(st * SR); voice[i:i + len(a)] += a
    bed, _ = music("comedy", total + 1, rng); bed = np.pad(bed, (0, max(0, len(voice) - len(bed))))[:len(voice)]
    import voicefx; voice = voicefx.clean(voice, SR)
    mix = norm(voice + voicefx.mix_bed(voice, bed, SR, 26, 22), .92); os.makedirs(out, exist_ok=True)
    sf.write(f"{out}/mix.wav", mix, SR)
    venv = np.abs(voice)

    def render(path, W, H, fps, segs_tl, t_off, t_end, wav):
        U = H / 720 if W > H else W / 720
        bg = np.zeros((H, W, 3), np.uint8); yy = np.linspace(0, 1, H)[:, None, None]
        bg[:] = (np.array(bgr(pal[0])) * (1 - yy) + np.array(bgr(pal[1])) * yy).astype(np.uint8)
        if layout == 0:
            cv2.rectangle(bg, (0, int(H * .8)), (W, H), (40, 60, 120), -1)
            for i in range(0, W, int(60 * U)): cv2.line(bg, (i, int(H * .8)), (i - int(40 * U), H), (55, 80, 150), 3)
            for k in range(2): cv2.ellipse(bg, (int(W * (.2 + .6 * k)), 0), (int(W * .16), int(H * .9)), 0, 0, 180, (255, 255, 255), -1)
            bg = cv2.addWeighted(bg, .85, np.full_like(bg, (255, 255, 255)), .15, 0)
        elif layout == 1:
            cv2.rectangle(bg, (0, int(H * .78)), (W, H), (70, 170, 90), -1)
            for k in range(5): cv2.circle(bg, (int(W * (.1 + .2 * k)), int(H * .78)), int(H * .12), (60, 150, 70), -1, cv2.LINE_AA)
            cv2.circle(bg, (int(W * .85), int(H * .15)), int(H * .07), (90, 230, 255), -1, cv2.LINE_AA)
        else:
            cv2.rectangle(bg, (0, int(H * .8)), (W, H), (60, 90, 150), -1)
            cv2.rectangle(bg, (int(W * .38), int(H * .12)), (int(W * .62), int(H * .42)), (255, 240, 220), -1); cv2.rectangle(bg, (int(W * .38), int(H * .12)), (int(W * .62), int(H * .42)), (90, 60, 40), 8)
            cv2.line(bg, (int(W * .5), int(H * .12)), (int(W * .5), int(H * .42)), (90, 60, 40), 6)
        dots = [(rng.uniform(0, W), rng.uniform(0, H * .7), rng.uniform(3, 9) * U, rng.uniform(0, 6)) for _ in range(26)]
        brand = text_rgba(chname, int(30 * U), (255, 255, 255), stroke=3, scol=(30, 30, 30))
        ff = ffpipe(path, W, H, fps, wav); n = int((t_end - t_off) * fps)
        cache = {}; conf = None
        for f in range(n):
            t = t_off + f / fps; img = bg.copy()
            for x, y, r, ph in dots: cv2.circle(img, (int(x), int((y + 20 * math.sin(t + ph)) % H)), int(r), (255, 255, 255), -1, cv2.LINE_AA)
            cur = None
            for seg in segs_tl:
                if seg[0] <= t < seg[0] + seg[5]: cur = seg; break
            blit(img, brand, W - brand.shape[1] / 2 - 20 * U, 30 * U, .9)
            if cur is None: ff.stdin.write(img.tobytes()); continue
            st, kind, ji, payload, a, dur = cur; lt = t - st
            amp = float(venv[int(t * SR):int(t * SR) + SR // fps].mean()) if int(t * SR) < len(venv) else 0
            talk = min(1, amp / .06)
            if kind in ("intro", "outro", "card"):
                key = (kind, ji)
                if key not in cache:
                    big = {"intro": f"आज के {N} मज़ेदार चुटकुले" if (t_end - t_off) > 60 else "2 मज़ेदार चुटकुले", "outro": "कौन सा नंबर बेस्ट?", "card": f"चुटकुला #{(ji or 0) + 1}"}[kind]
                    cache[key] = (text_rgba(big, int(78 * U), (255, 255, 255), stroke=int(6 * U), scol=(40, 20, 60), maxw=W * .85),
                                  text_rgba({"intro": "हँसी नहीं रुकेगी!", "outro": "कमेंट में बताइए • सब्सक्राइब कीजिए", "card": JB.TOPIC.get(JB.JOKES[0][0][0], "")}[kind] if kind != "card" else "", int(44 * U), (255, 240, 120), stroke=int(4 * U), scol=(40, 20, 60), maxw=W * .85) if kind != "card" else None)
                a1, a2 = cache[key]
                blit(img, a1, W / 2, H * .38, ease(lt / .3), pop(lt / .45) * (1 + .03 * math.sin(t * 4)))
                if a2 is not None: blit(img, a2, W / 2, H * .38 + a1.shape[0] / 2 + 50 * U, ease((lt - .4) / .4))
                draw_person(img, int(W * .2), int(H * .66), int(110 * U), "guy", talk * (kind != "card"), 0, abs(math.sin(t * 3)))
                draw_person(img, int(W * .8), int(H * .66), int(110 * U), "aunty", 0, 1 if kind == "intro" and lt > 1 else 0, abs(math.sin(t * 3 + 1)), True)
            else:
                jk = picks[ji]; sp = []
                for s, _ in jk:
                    if s not in sp: sp.append(s)
                s, line, last = payload; side = sp.index(s) if s in sp else 0
                xs = [int(W * .24), int(W * .76)] if W > H else [int(W * .27), int(W * .73)]
                endp = any(sg[1] == "line" and sg[2] == ji and sg[3][2] and t >= sg[0] + len(sg[4]) / SR for sg in segs_tl)
                for k2, who in enumerate(sp[:2]):
                    lk = JB.CAST[who][2]; me = who == s
                    draw_person(img, xs[k2], int(H * (.68 if W > H else .72)), int((120 if W > H else 150) * U), lk, talk if me and not endp else 0,
                                1 if endp else 0, (abs(math.sin(t * 9)) * talk if me else 0) + (abs(math.sin(t * 14)) if endp else 0), k2 == 1)
                    nm = cache.setdefault(("nm", who), text_rgba(JB.CAST[who][0], int(34 * U), (255, 255, 255), stroke=int(4 * U), scol=(30, 30, 30)))
                    blit(img, nm, xs[k2], H * (.9 if W > H else .88))
                key = ("b", ji, line)
                if key not in cache: cache[key] = bubble(line, int(W * (.55 if W > H else .78)), int(40 * U), (255, 255, 255), -1 if side == 0 else 1)
                bb = cache[key]
                bx = min(max(xs[side] + (W * .12 if side == 0 else -W * .12) if W > H else W / 2, bb.shape[1] / 2 + 15), W - bb.shape[1] / 2 - 15)
                blit(img, bb, bx, H * (.3 if W > H else .36), ease(lt / .2), .9 + .1 * ease(lt / .25))
                hdr = cache.setdefault(("h", ji), text_rgba(f"चुटकुला #{ji + 1}", int(36 * U), (255, 255, 255), stroke=int(4 * U), scol=(40, 20, 60)))
                blit(img, hdr, 20 * U + hdr.shape[1] / 2, 32 * U)
                if endp:
                    lt2 = t - (st + len(a) / SR)
                    if conf is None or conf[0] != ji:
                        conf = (ji, [(rng.uniform(0, W), rng.uniform(-H * .3, 0), rng.uniform(-60, 60), rng.uniform(150, 320), bgr(PAL[int(rng.integers(len(PAL)))][int(rng.integers(2))])) for _ in range(70)])
                    for x, y, vx, vy, c in conf[1]:
                        cv2.rectangle(img, (int(x + vx * lt2), int(y + vy * U * lt2)), (int(x + vx * lt2 + 10 * U), int(y + vy * U * lt2 + 16 * U)), c, -1)
                    ha = cache.setdefault("ha", text_rgba("हा हा हा!", int(92 * U), (255, 230, 60), stroke=int(8 * U), scol=(150, 20, 60)))
                    blit(img, ha, W / 2, H * (.12 if W > H else .18), ease(lt2 / .2), pop(lt2 / .35) * (1 + .05 * math.sin(t * 12)))
            ff.stdin.write(img.tobytes())
        ff.stdin.close(); ff.wait()

    render(f"{out}/video.mp4", 1920, 1080, 30, tl, 0, total, f"{out}/mix.wav")
    # Short: intro card (short) + first two jokes (1080x1920 Full HD)
    j2 = [x for x in tl if x[1] in ("line", "card") and x[2] in (0, 1)]
    s0 = j2[0][0] - .2; s1 = max(x[0] + x[5] for x in j2) + .3
    sf.write(f"{out}/short.wav", mix[int(s0 * SR):int(s1 * SR)], SR)
    render(f"{out}/short.mp4", 1080, 1920, 30, tl, s0, s1, f"{out}/short.wav")
    # thumbnail
    W, H = 1280, 720; im = np.zeros((H, W, 3), np.uint8); yy = np.linspace(0, 1, H)[:, None, None]
    im[:] = (np.array(bgr(pal[1])) * (1 - yy) + np.array(bgr(pal[0])) * yy).astype(np.uint8)
    for k in range(14): cv2.line(im, (W // 2, H // 2), (int(W / 2 + 1500 * math.cos(k * .45)), int(H / 2 + 1500 * math.sin(k * .45))), (255, 255, 255), 40)
    im = cv2.addWeighted(im, .8, np.full_like(im, bgr(pal[0])), .2, 0)
    a, b = picks[0][0][0], picks[0][-1][0]
    draw_person(im, 210, 470, 190, JB.CAST[a][2], 0, 1, 0); draw_person(im, 1070, 470, 190, JB.CAST[b][2], 0, 1, 0, True)
    blit(im, text_rgba(f"{N} मज़ेदार चुटकुले", 112, (255, 255, 255), stroke=10, scol=(120, 10, 60), maxw=820), W / 2, 190)
    blit(im, text_rgba("हँसी नहीं रुकेगी!", 84, (255, 236, 60), stroke=9, scol=(120, 10, 60), maxw=820), W / 2, 360)
    blit(im, text_rgba(chname, 44, (255, 255, 255), stroke=5, scol=(30, 30, 30)), W / 2, 650)
    cv2.imwrite(f"{out}/thumbnail.jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 90])
    tops = []
    for jk in picks:
        tp = JB.TOPIC.get(jk[0][0], "मज़ेदार")
        if tp not in tops: tops.append(tp)
    first = jk0 = picks[0][-1][1]
    titles = [f"{N} मज़ेदार चुटकुले 😂 | {tops[0]} के जोक्स | हँसी नहीं रुकेगी", f"हँस-हँस के पेट दुखेगा 😂 {N} नए चुटकुले | {tops[0]} Jokes",
              f"आज के {N} धमाकेदार चुटकुले 🤣 | {' • '.join(tops[:2])} | Hindi Jokes"]
    desc = (f"आज के {N} मज़ेदार चुटकुले — " + ", ".join(tops[:4]) + " और भी!\n"
            + "\n".join(f"{i + 1}. {JB.TOPIC.get(jk[0][0], 'चुटकुला')}" for i, jk in enumerate(picks))
            + f"\n\nकौन सा नंबर सबसे मज़ेदार लगा? कमेंट में लिखिए।\nयह वीडियो AI आवाज़ और एनिमेशन से बनाया गया है। चुटकुले {chname} के लिए लिखे गए हैं।\n#Chutkule #HindiJokes #Comedy")
    tags = ["hindi jokes", "chutkule", "funny jokes", "comedy", "majedar chutkule", "pati patni jokes", "teacher student jokes", "jokes in hindi", "hasi", chname]
    meta = {"id": os.path.basename(out), "kind": "show", "show": "comedy", "title": titles[(day + off) % 3][:100], "desc": desc, "tags": tags,
            "short_title": f"{JB.TOPIC.get(picks[0][0][0], 'मज़ेदार')} का चुटकुला 😂 #Shorts", "short_desc": "2 मज़ेदार चुटकुले — पूरा वीडियो चैनल पर!\nAI आवाज़ से बना वीडियो।\n#Shorts #Chutkule",
            "short_tags": tags, "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"}, "ai": True,
            "made_at": datetime.datetime.now(IST).isoformat(timespec="minutes"), "note": "AI voice: YouTube par 'Altered or synthetic content' = Yes."}
    for fn in ("mix.wav", "short.wav"):
        try: os.remove(f"{out}/{fn}")
        except FileNotFoundError: pass
    return meta


# ======================= BHAKTI =======================
IDOL = {"Hanuman": "Hanuman, the Hindu monkey god with a monkey face, orange sindoor body, long tail and a golden gada mace", "Ganesh": "Ganesha, the Hindu god with an elephant head, four arms and a modak",
        "Shiv": "a black Shiva lingam with three white tripundra lines, bilva leaves and a brass snake hood above it", "Krishna": "Krishna, playing a flute, peacock feather in the crown, yellow silk dhoti",
        "Ram": "Rama, standing, holding a bow, golden crown, yellow silk dhoti", "Durga": "goddess Durga with eight arms holding weapons, sitting on a lion, red sari, golden crown",
        "Lakshmi": "goddess Lakshmi with four arms, sitting on a pink lotus, red sari, golden crown", "Saraswati": "goddess Saraswati in a white sari playing a veena, with a white swan",
        "Gayatri": "goddess Gayatri sitting on a red lotus, golden crown, red sari", "Vishnu": "Vishnu with four arms holding a conch, a discus, a mace and a lotus, golden crown",
        "Shani": "Shani dev in black stone, dark blue cloth, holding a bow", "Surya": "Surya, the sun god, on a chariot with seven horses, golden halo disc"}
JAAP_ART = ["carved marble temple idol of {d}, fresh marigold garlands, front view, empty quiet sanctum",
            "empty ancient carved stone Hindu temple on a clear bright morning, blue sky, clean courtyard, orange flag on the spire, wide view",
            "still life: brass diya with a steady flame, marigold flowers and a rudraksha mala on carved stone, close view",
            "empty Himalayan stone temple, clear blue sky, snow peaks behind, pine trees, wide view",
            "large painted temple statue of {d}, flower decorated altar, front view, empty hall",
            "empty riverside ghat with white temple spires, clear morning, still blue water, stone steps, wide view",
            "small brass figure of {d} on a wooden home altar with fresh flowers, close view",
            "still life: brass puja thali with diya, flowers, incense and kumkum, everything in focus, top view"]
JAAP_STYLE = ", photorealistic, respectful, rich natural colours"


def jaap_prompts(deity, seed):
    """two pictures of the deity and two of places or puja things"""
    r = np.random.default_rng(seed); a, b = r.permutation([0, 4, 6])[:2], r.permutation([1, 2, 3, 5, 7])[:2]
    return [JAAP_ART[k].format(d=IDOL.get(deity, deity)) + JAAP_STYLE for k in (a[0], b[0], a[1], b[1])]


def mantra_of(day, chname):
    """the mantra of this video: by the weekday it is made for, or the next one in the bank. day = (days since 1 Dec 2026) * 2 + k"""
    off = zlib.crc32(chname.encode()) % 997
    if off % 2: return BB.MANTRAS[(day + off) % len(BB.MANTRAS)]
    wd = (datetime.date(2026, 12, 1) + datetime.timedelta(days=day // 2)).weekday(); return ([m for m in BB.MANTRAS if m[6] == wd] or BB.MANTRAS)[0]


def jaap_pictures(deity, seed):
    """four clear pictures for a mantra video; fewer than two -> [] and the drawn mandala is used"""
    if os.environ.get("GF_NO_AIART") == "1": return []
    out = []
    try:
        import aiart
        for i, pr in enumerate(jaap_prompts(deity, seed)):
            p = aiart.fetch(pr, 1344, 768, seed=seed % 9973 + i)
            im = cv2.imread(p) if p else None
            if im is not None: out.append(cv2.addWeighted(im, 1.35, cv2.GaussianBlur(im, (0, 0), 1.1), -.35, 0))
    except Exception as e: print("jaap pictures:", str(e)[:160], flush=True)
    return out if len(out) >= 2 else []


def picture_loop(path, arts, text, per=20, fps=24, W=1920, H=1080):
    """slow camera over each picture, soft silent change to the next, last one melts into the first: no visible seam. -> seconds"""
    import songvid
    n = per * fps; xf = 2 * fps; k = len(arts); tl = bgm.text_layer(W, H, [(t, f, int(z * 1.5), int(y * 1.5), c) for t, f, z, y, c in text])
    ys = np.arange(H, dtype=np.float32); sh = 1 - .72 * np.clip((ys - H * .60) / (H * .22), 0, 1); al = tl[..., 3:4].astype(np.float32) / 255; tx = tl[..., 2::-1].astype(np.float32) * al
    y0 = int(H * .60); band = sh[y0:, None, None]; p = ffpipe(path, W, H, fps, crf=18)
    for i in range(k * n):
        j, f = divmod(i, n); u = lambda q: (q + xf) / (n + xf)  # a picture is already moving while it fades in
        fr = songvid.frame_of(arts[j], W, H, u(f), j)
        if f >= n - xf: a = (f - (n - xf)) / xf; fr = cv2.addWeighted(fr, 1 - a, songvid.frame_of(arts[(j + 1) % k], W, H, u(f - n), j + 1 if j + 1 < k else 0), a, 0)
        fr[y0:] = (fr[y0:] * band * (1 - al[y0:]) + tx[y0:]).astype(np.uint8); fr[:80] = (fr[:80] * (1 - al[:80]) + tx[:80]).astype(np.uint8)  # words only stand below and on the top line
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait(); return k * per


def bhakti(out, seed, day, chname):
    rng = np.random.default_rng(seed); off = zlib.crc32(chname.encode()) % 997
    female = "julie" in chname.lower() or off % 2 == 0
    voice = "hf_alpha" if female else "hm_omega"
    mt = mantra_of(day, chname)
    deity, en, mdisp, mvoice, jay, meaning, _ = mt
    os.makedirs(out, exist_ok=True)
    clip = tts(mvoice, voice, .88)
    clen = len(clip) / SR; gap = .9 if clen < 4 else 1.4
    reps = next(r for r in (108, 54, 27, 21, 11) if r * (clen + gap) <= 11 * 60 or r == 11)
    intro = tts(f"{jay}! आज {deity} के मंत्र का {reps} बार जाप करेंगे। आँखें बंद कीजिए, मन शांत कीजिए, और मेरे साथ जपिए।", voice, .95)
    outro = tts(f"{reps} बार जाप पूरा हुआ। {jay}! वीडियो अच्छा लगे, तो {chname} को सब्सक्राइब कीजिए।", voice, .95)
    T0 = 2.0 + len(intro) / SR + 1.5; P = clen + gap
    total = T0 + reps * P + 1.0 + len(outro) / SR + 3
    v = np.zeros(int(total * SR) + SR, np.float32)
    v[int(2 * SR):int(2 * SR) + len(intro)] += intro
    for r in range(reps):
        i = int((T0 + r * P) * SR); v[i:i + len(clip)] += clip * (.95 + .05 * math.sin(r))
    i = int((T0 + reps * P + 1) * SR); v[i:i + len(outro)] += outro
    bed, cfg = music("bhakti", total + 1, rng); bed = np.pad(bed, (0, max(0, len(v) - len(bed))))[:len(v)]
    sf.write(f"{out}/mix.wav", norm(v + norm(bed, .9) * .16, .92), SR)
    W, H = 1280, 720; loop = f"{out}/loop.mp4"
    txt = [(mdisp, "RozhaOne-Regular.ttf", 64 if len(mdisp) < 22 else 52, 470, (255, 230, 150)),
           (f"{deity} मंत्र जाप • {reps} बार", "Mukta-Bold.ttf", 34, 565, (255, 255, 255)),
           (chname, "Mukta-Bold.ttf", 26, 22, (255, 255, 255))]
    arts = jaap_pictures(en, seed); lsec = 20
    if arts: lsec = picture_loop(loop, arts, txt)
    else: bgm.render_loop(loop, W, H, "bhakti", cfg, rng, txt)
    cnt = (f"drawtext=fontfile={FD}Inter-Bold.otf:fontsize=51:fontcolor=white@0.95:box=1:boxcolor=black@0.35:boxborderw=21:"
           f"x=(w-text_w)/2:y=960:enable='between(t,{T0:.2f},{T0 + reps * P:.2f})':"
           f"text='JAAP  %{{eif\\:min({reps}\\,floor((t-{T0:.3f})/{P:.4f})+1)\\:d}} / {reps}'")
    is_julie = "julie" in chname.lower()
    vf_bhakti = (f"{cnt},scale=3840:2160:flags=lanczos" if is_julie else cnt)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", str(int(total // lsec) + 1), "-i", loop, "-i", f"{out}/mix.wav", "-map", "0:v", "-map", "1:a",
                    "-vf", vf_bhakti, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18" if is_julie else "20", "-r", "24", "-c:a", "aac", "-b:a", "256k" if is_julie else "192k", "-t", f"{total:.2f}",
                    "-movflags", "+faststart", f"{out}/video.mp4"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "6", "-i", loop, "-frames:v", "1", f"{out}/_t.png"], check=True)
    th = cv2.imread(f"{out}/_t.png"); th = cv2.resize(th, (1280, 720))
    thumb_done = False
    if is_julie:
        try:
            import julie_thumb
            # Fetch deity/temple related AI art for the thumbnail background when available
            try:
                import aiart
                art_p = aiart.fetch(
                    f"divine {en} Indian temple golden sunrise radiant aura glowing diyas devotional painting realism, ultra detailed, no text, no watermark",
                    1344, 768, seed=(seed % 9999) + 7,
                )
                art_im = cv2.imread(art_p) if art_p else None
                if art_im is not None:
                    th = art_im
            except Exception:
                pass
            julie_thumb.compose_julie_thumbnail(
                th,
                headline=f"{mdisp}",
                subtitle=f"{deity} • {reps} बार मंत्र जाप",
                channel_badge="@JulieBhakti  •  4K BHAKTI",
                out_path=f"{out}/thumbnail.jpg",
            )
            thumb_done = True
        except Exception as e:
            print("show bhakti julie_thumb fallback:", e)
    if not thumb_done:
        th[430:] = (th[430:] * .1).astype(np.uint8); th[:430] = cv2.addWeighted(th[:430], .55, np.zeros_like(th[:430]), .45, 0)
        blit(th, text_rgba(mdisp, 104 if len(mdisp) < 16 else 78, (255, 220, 120), "RozhaOne-Regular.ttf", maxw=1180, stroke=8, scol=(70, 10, 10)), 640, 200)
        blit(th, text_rgba(f"{reps} बार जाप", 92, (255, 255, 255), maxw=1100, stroke=8, scol=(140, 20, 20)), 640, 410)
        blit(th, text_rgba(f"{deity} • {jay}", 52, (255, 230, 170), maxw=1100, stroke=5, scol=(40, 10, 10)), 640, 570)
        cv2.imwrite(f"{out}/thumbnail.jpg", th, [cv2.IMWRITE_JPEG_QUALITY, 94])
    # Short via bhakti_short engine
    gen = f"{out}/_gen"; os.makedirs(gen, exist_ok=True); mod = "bs_" + "".join(c for c in os.path.basename(out) if c.isalnum())
    S = [(f"आज का मंत्र। {mvoice}।", "title", {"badge": "आज का मंत्र", "lines": [(deity, 120, "gold", "rozha"), (mdisp, 84 if len(mdisp) < 20 else 66, "saffron", "rozha")], "sub": jay}),
         ("इसका अर्थ है, " + ", ".join(meaning[1:]) + "।", "katha", {"title": "अर्थ", "lines": meaning}),
         ("जाप ऐसे कीजिए। साफ़ जगह बैठिए, दीया जलाइए, और माला से शांत मन से जपिए।", "list", {"title": "जाप कैसे करें", "items": [("diya", "दीया जलाएँ"), ("mala", "माला से जाप"), ("lota", "शांत मन, साफ़ जगह")]}),
         (f"पूरा {reps} बार जाप चैनल पर है। {jay}!", "outro", {"big": jay.split()[-1] if len(jay) > 12 else jay, "line": f"पूरा {reps} बार जाप चैनल पर", "channel": chname})]
    tint = [(150, 40, 20), (40, 30, 140), (20, 100, 90), (140, 30, 90)][(day + off) % 4]
    with open(f"{gen}/{mod}.py", "w") as f:
        f.write(f"OUTNAME = {mod!r}\nWORK = {gen + '/w'!r}\nTHEME = {{'tint': {tint}}}\nS = {S!r}\n")
    os.makedirs(gen + "/w", exist_ok=True)
    for i, (txt_, _, _) in enumerate(S): sf.write(f"{gen}/w/v{i:02d}.wav", tts(txt_, voice, 1.0), SR)
    env = dict(os.environ, PYTHONPATH=gen, GF_OUT=gen, GF_APP=APP)
    subprocess.run([sys.executable, APP + "/bhakti_short.py", mod], cwd=APP, env=env, check=True)
    os.replace(f"{gen}/{mod}.mp4", f"{out}/short.mp4")
    subprocess.run(["rm", "-rf", gen, loop, f"{out}/_t.png", f"{out}/mix.wav"])
    mins = int(total // 60)
    titles = [f"{mdisp} | {reps} बार मंत्र जाप | {deity} मंत्र {mins} मिनट | {en} Mantra Jaap",
              f"{deity} का शक्तिशाली मंत्र {reps} बार 🙏 {mdisp} | शांत बांसुरी के साथ",
              f"{mdisp} {reps} Times | {en} Mantra Chanting | {deity} भक्ति"]
    desc = (f"{mdisp} — {deity} के मंत्र का {reps} बार जाप, शांत बांसुरी के साथ।\n"
            f"अर्थ: {' '.join(meaning)}\n\nजाप करते समय स्क्रीन पर गिनती चलती है, ताकि आप साथ-साथ जप सकें।\n"
            f"संगीत {chname} स्टूडियो में नया रचा गया है। आवाज़ AI से बनाई गई है।\n#{en}Mantra #MantraJaap #Bhakti")
    tags = [f"{en.lower()} mantra", f"{mdisp}", "mantra jaap", f"{reps} times mantra", "bhakti", "mantra chanting", f"{deity} mantra", "jaap", chname]
    meta = {"id": os.path.basename(out), "kind": "show", "show": "bhakti", "title": titles[(day + off) % 3][:100], "desc": desc, "tags": tags,
            "short_title": f"आज का मंत्र: {mdisp} 🙏 #Shorts"[:100], "short_desc": f"{deity} का मंत्र और उसका अर्थ। पूरा {reps} बार जाप चैनल पर।\nAI आवाज़।\n#Shorts #Bhakti",
            "short_tags": tags, "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"}, "ai": True,
            "made_at": datetime.datetime.now(IST).isoformat(timespec="minutes"), "note": "AI voice: 'Altered or synthetic content' = Yes."}
    return meta


if __name__ == "__main__":
    kind, out, seed, day, ch = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    meta = (comedy if kind == "comedy" else bhakti)(out, seed, day, ch)
    json.dump(meta, open(f"{out}/meta.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False)[:300])

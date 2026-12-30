"""GLOBAL FUNN BGM studio: original instrumental music videos, made by code (no samples, no copyright claims).

python bgm.py <preset> <out_dir> [seed] [minutes]
presets: bhakti (slow bansuri over a calm bed, raga based), focus (lofi study beats), comedy (light flute tune), gaming (synthwave / chiptune beats)
Writes out_dir/{video.mp4, short.mp4, thumbnail.jpg, meta.json, music.wav}
Every run picks a new raga/scale, tempo, instruments, palette and visual style from the seed, so videos differ.
"""
import os, re, sys, json, math, random, subprocess, datetime
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont

APP = os.environ.get("GF_APP", "/app"); FONTS = APP + "/fonts"
SR = 24000
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

RAGAS = {  # name: (scale semitones, Hindi name, mood/time)
    "Yaman": ([0, 2, 4, 6, 7, 9, 11], "यमन", "शाम"),
    "Bhupali": ([0, 2, 4, 7, 9], "भूपाली", "शाम"),
    "Bhairav": ([0, 1, 4, 5, 7, 8, 11], "भैरव", "सुबह"),
    "Kafi": ([0, 2, 3, 5, 7, 9, 10], "काफ़ी", "रात"),
    "Durga": ([0, 2, 5, 7, 9], "दुर्गा", "रात"),
    "Desh": ([0, 2, 5, 7, 11, 10], "देस", "रात"),
    "Bilawal": ([0, 2, 4, 5, 7, 9, 11], "बिलावल", "सुबह"),
}
DEITY = [("कृष्ण", "Krishna"), ("शिव", "Shiv"), ("राम", "Ram"), ("हनुमान", "Hanuman"), ("गणेश", "Ganesh"), ("माँ दुर्गा", "Maa Durga")]


def env(n, a, r):
    e = np.ones(n, np.float32); a = max(1, min(n, int(a * SR))); r = max(1, min(n - a, int(r * SR)))
    e[:a] = np.linspace(0, 1, a); e[n - r:] *= np.linspace(1, 0, r); return e


def add(buf, x, t):
    i = int(t * SR)
    if i >= len(buf) or i < 0: return
    j = min(len(buf), i + len(x)); buf[i:j] += x[:j - i]


def lp(x, k):  # cheap low-pass: moving average
    if k <= 1: return x
    return np.convolve(x, np.ones(k, np.float32) / k, mode="same").astype(np.float32)


# ---------------- instruments ----------------
def bansuri(f, dur, f_prev=None, rng=None):
    n = int(dur * SR); t = np.arange(n) / SR
    fr = np.full(n, f, np.float32)
    if f_prev:  # meend glide into the note
        g = min(n, int(.12 * SR)); fr[:g] = np.exp(np.linspace(np.log(f_prev), np.log(f), g))
    vib = 1 + .006 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - .35) / .4, 0, 1)
    ph = 2 * np.pi * np.cumsum(fr * vib) / SR
    w = np.sin(ph) + .22 * np.sin(2 * ph) + .06 * np.sin(3 * ph)
    breath = lp(rng.standard_normal(n).astype(np.float32), 6) * .09
    return ((w + breath) * env(n, .09, min(.35, dur * .4))).astype(np.float32)


def pluck(f, dur, bright=1.0, decay=1.6):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n, np.float32)
    for h in range(1, 14):
        x += (np.sin(2 * np.pi * f * h * t + h) * (bright / h ** 1.1) * np.exp(-t * decay * (1 + .25 * h))).astype(np.float32)
    return x * env(n, .004, .05)


def soft_bed(n, sa, rng, chords=((0, 7, 12), (0, 5, 12)), length=11.0):
    """calm bed without a single struck or plucked note (owner 30 Dec: no "tan tan"): low voices that swell in and out over seconds,
    each chord melting into the next. One minute is made and repeated with a long crossfade, so it is cheap for any length"""
    L = int(length * SR); hop = L // 2; k = 2 * max(3, len(chords)); m = hop * k; x = np.zeros(m + L, np.float32); t = np.arange(L) / SR
    win = np.sin(np.pi * np.arange(L) / L) ** 2  # equal overlap: the level never jumps
    for i in range(k + 1):
        y = np.zeros(L, np.float32)
        for st in chords[i % len(chords)]:
            f = sa * 2 ** (st / 12)
            while f > 330: f /= 2
            for det in (-.17, .19):
                for h, g in ((1, 1), (2, .34), (3, .12), (4, .04)): y += (np.sin(2 * np.pi * (f * h + det * h) * t + rng.uniform(0, 6.28)) * g).astype(np.float32)
        x[i * hop:i * hop + L] += (y * win)[:max(0, len(x) - i * hop)]
    x = x[hop:hop + (k - 1) * hop]; f = min(len(x) // 3, 3 * SR); r = np.linspace(0, 1, f, dtype=np.float32)
    seg = x[:-f].copy(); seg[:f] = seg[:f] * r + x[-f:] * (1 - r); seg = lp(seg, 5)
    y = np.tile(seg, n // len(seg) + 1)[:n]; return y / max(1e-6, float(np.abs(y).max()))


def flute(add_to, scale, sa, rng, t, end, beat, up=2.0, gain=.34, rest=(3, 8)):
    """slow bansuri phrases with air between them; every note swells in"""
    degs = [s + 12 * o for o in (-1, 0, 1) for s in scale if -5 <= s + 12 * o <= 14]; cur = len(degs) // 3; prev = None
    while t < end - 6:
        for _ in range(int(rng.integers(3, 7))):
            cur = int(np.clip(cur + rng.choice([-2, -1, -1, 1, 1, 2, 0]), 0, len(degs) - 1)); d = beat * float(rng.choice([2, 3, 4, 5]))
            f = sa * 2 ** (degs[cur] / 12) * up; y = bansuri(f, d + .5, prev, rng); a = min(len(y) // 2, int(.35 * SR)); y[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
            add(add_to, y * gain, t); prev = f; t += d
            if t > end - 6: return
        t += float(rng.uniform(*rest)); prev = None


def ep(f, dur):  # soft electric piano
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t + .8 * np.sin(2 * np.pi * f * t) * np.exp(-t * 3)) * np.exp(-t * 1.4)
    return (x * env(n, .01, .3)).astype(np.float32)


def synth(f, dur, bright=9, decay=2.0):  # soft square wave (odd harmonics), the retro game sound
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n, np.float32)
    for h in range(1, bright + 1, 2):
        if f * h < SR * .45: x += (np.sin(2 * np.pi * f * h * t) / h).astype(np.float32)
    return x * np.exp(-t * decay).astype(np.float32) * env(n, .004, .04)


def drum_bank(rng, sa):
    d = {}
    n = int(.45 * SR); t = np.arange(n) / SR
    d["ge"] = (np.sin(2 * np.pi * np.cumsum(55 + 50 * np.exp(-t * 12)) / SR) * np.exp(-t * 6)).astype(np.float32)
    n2 = int(.3 * SR); t2 = np.arange(n2) / SR; f = sa * 2
    na = sum(np.sin(2 * np.pi * f * k * t2) * a for k, a in ((1, 1), (2.0, .5), (3.0, .25))) * np.exp(-t2 * 11)
    d["na"] = (na + rng.standard_normal(n2) * np.exp(-t2 * 80) * .4).astype(np.float32)
    d["tin"] = (d["na"] * .55 * np.exp(-t2 * 6)).astype(np.float32)
    d["ka"] = (rng.standard_normal(int(.06 * SR)) * np.linspace(1, 0, int(.06 * SR)) * .35).astype(np.float32)
    m = max(len(d["na"]), len(d["ge"])); dha = np.zeros(m, np.float32); dha[:len(d["na"])] += d["na"]; dha[:len(d["ge"])] += d["ge"]; d["dha"] = dha
    # lofi kit
    nk = int(.35 * SR); tk = np.arange(nk) / SR
    d["kick"] = (np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tk * 25)) / SR) * np.exp(-tk * 9)).astype(np.float32)
    ns = int(.25 * SR); ts = np.arange(ns) / SR
    d["snare"] = (lp(rng.standard_normal(ns).astype(np.float32), 3) * np.exp(-ts * 16) * .6 + np.sin(2 * np.pi * 190 * ts) * np.exp(-ts * 20) * .4).astype(np.float32)
    nh = int(.05 * SR)
    hh = rng.standard_normal(nh).astype(np.float32); hh = hh - lp(hh, 4)
    d["hat"] = (hh * np.linspace(1, 0, nh) * .25).astype(np.float32)
    return d


def reverb(x, rng, secs=2.6, mix=.28):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = (rng.standard_normal(n) * np.exp(-t * 3.2 / secs * 2)).astype(np.float32); ir[0] = 0
    ir = lp(ir, 3); ir /= np.sqrt((ir ** 2).sum()) + 1e-9
    B = 1 << 19; L = B - n + 1; nf = B
    H = np.fft.rfft(ir, nf); out = np.zeros(len(x) + n, np.float32)
    for s in range(0, len(x), L):
        seg = x[s:s + L]; y = np.fft.irfft(np.fft.rfft(seg, nf) * H, nf)[:len(seg) + n - 1]
        out[s:s + len(y)] += y.astype(np.float32)
    out = out[:len(x)]; out *= mix * 3; out += x * (1 - mix); return out


def rain_bed(n, rng):
    base = rng.standard_normal(SR * 12).astype(np.float32); base = lp(base, 5) - lp(base, 60)
    k = SR // 2; fade = np.linspace(0, 1, k, dtype=np.float32)
    seg = base.copy(); seg[:k] = seg[:k] * fade + base[-k:] * (1 - fade); seg = seg[:-k]
    return np.tile(seg, n // len(seg) + 1)[:n] * .06


# ---------------- compositions ----------------
def compose(preset, minutes, rng, cfg):
    N = int(minutes * 60 * SR); mix = np.zeros(N, np.float32); mel = acc = mix  # one shared buffer keeps memory low
    dr = mix
    sa = cfg["sa"]; sc = cfg["scale"]; bpm = cfg["bpm"]; beat = 60 / bpm
    degs = [s + 12 * o for o in (-1, 0, 1) for s in sc if -5 <= s + 12 * o <= 19]
    hz = lambda st: sa * 2 ** (st / 12)
    if preset in ("bhakti", "comedy", "bed"):  # owner 30 Dec: no tanpura, tabla, plucks or drums anywhere; "bed" = under a voice, no melody
        ch = ((0, 7, 12), (0, 5, 12)) if preset != "comedy" else ((0, 4, 7), (5, 9, 12), (7, 11, 14), (0, 4, 7))
        if 7 not in sc: ch = ((0, 5, 12), (0, 12, 17))
        mix += soft_bed(N, sa, rng, ch) * (.5 if preset == "bhakti" else .6)
        if preset == "bhakti": flute(mel, sc, sa, rng, 5.0, minutes * 60, beat)
        elif preset == "comedy" and not cfg.get("voice"): flute(mel, sc, sa, rng, 2.0, minutes * 60, beat * .8, rest=(1, 3))
    elif preset == "focus":
        prog = [[0, 3, 7, 10], [8, 12, 15, 19], [3, 7, 10, 14], [10, 14, 17, 21]]
        t = 0.0; bar = beat * 4
        while t < minutes * 60:
            for ch in prog:
                for st in ch: add(acc, ep(hz(st - 12), bar + .5) * .16, t + rng.uniform(0, .03))
                t += bar
        bank = drum_bank(rng, sa); t = bar * 4; step = beat / 2; i = 0
        while t < minutes * 60 - 3:
            sw = .06 * beat if i % 2 else 0
            if i % 8 in (0, 5): add(dr, bank["kick"] * .9, t + sw)
            if i % 8 in (2, 6): add(dr, bank["snare"] * .45, t + sw)
            add(dr, bank["hat"] * (.6 if i % 2 else .35), t + sw); t += step; i += 1
        t = bar * 8; cur = 5
        while t < minutes * 60 - bar * 2:
            if rng.random() < .55:
                for _ in range(rng.integers(3, 6)):
                    cur = int(np.clip(cur + rng.choice([-2, -1, 1, 2]), 0, len(degs) - 1))
                    d = beat * rng.choice([.5, 1, 1, 1.5, 2]); add(mel, ep(hz(degs[cur]) * 2, d + .6) * .3, t); t += d
            t += bar * rng.choice([1, 2])
        if cfg["rain"]: mix += rain_bed(N, rng)
        crack = np.zeros(N, np.float32); idx = rng.integers(0, N, N // 900); crack[idx] = rng.uniform(-.25, .25, len(idx)); mix += lp(crack, 2); del crack
    elif preset == "gaming":
        # 8-bar blocks: calm, build, full, full - with a new melody phrase every 32 bars, so 30 minutes do not sound like one loop
        bar = beat * 4; bank = drum_bank(rng, sa); memo = {}
        def tone(st, d, b, dc):
            k = (st, round(d, 3), b)
            if k not in memo: memo[k] = synth(hz(st), d, b, dc)
            return memo[k]
        progs = [[0, 0, -4, -2], [0, -4, 3, -2], [0, 3, -2, -4], [0, -2, -4, -2]]
        prog, phrase, shape = progs[0], [], [0, 1, 2, 1]
        for b in range(int(minutes * 60 / bar)):
            t0 = b * bar; part = (b // 8) % 4
            if b % 32 == 0:
                prog = progs[int(rng.integers(len(progs)))]; shape = [int(v) for v in rng.permutation([0, 1, 2, 3])]
                phrase = [(int(q), int(rng.integers(len(sc))), float(rng.choice([.5, 1, 1.5]))) for q in sorted(rng.choice(32, int(rng.integers(9, 14)), replace=False))]
            root = prog[(b // 2) % 4]; chord = [root, root + 7, root + 12, root + 19]
            for q in range(8): add(acc, tone(root - 12, beat * .5, 5, 3.0) * (.34 if part else .2), t0 + q * beat / 2)
            if part != 0 or b % 2:
                for q in range(16): add(acc, tone(chord[shape[q % 4]] + (12 if q % 8 > 5 else 0), beat * .3, 7, 7.0) * .11, t0 + q * beat / 4)
            if part >= 1:
                for q in range(4):
                    add(dr, bank["kick"] * .8, t0 + q * beat)
                    if part >= 2: add(dr, bank["hat"] * .55, t0 + (q + .5) * beat)
                for q in (1, 3): add(dr, bank["snare"] * .4, t0 + q * beat)
            if part >= 2:
                for q, dg, ln in phrase:
                    if q // 16 == b % 2: add(mel, tone(sc[dg] + 12, beat * ln + .15, 9, 2.2) * .24, t0 + (q % 16) * beat / 4)
    L = reverb(mix, np.random.default_rng(rng.integers(1 << 30))); R = reverb(mix, np.random.default_rng(rng.integers(1 << 30)))
    del mix
    pk = max(np.abs(L).max(), np.abs(R).max()) + 1e-9; f = int(5 * SR)
    for ch in (L, R):
        ch *= .89 / pk; np.tanh(ch * 1.1, out=ch); ch /= np.tanh(1.1)
        ch[:f] *= np.linspace(0, 1, f, dtype=np.float32); ch[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return np.stack([L, R], 1)


# ---------------- visuals (seamless 20 s loop) ----------------
PALETTES = {
    "bhakti": [((40, 8, 60), (255, 140, 30)), ((10, 20, 60), (255, 200, 80)), ((60, 10, 20), (255, 170, 60)), ((5, 40, 45), (250, 220, 120))],
    "focus": [((12, 14, 40), (120, 150, 255)), ((20, 10, 35), (255, 120, 180)), ((8, 30, 30), (110, 230, 190))],
    "comedy": [((255, 210, 60), (255, 80, 120)), ((80, 200, 255), (255, 230, 80)), ((150, 90, 255), (60, 230, 160))],
    "gaming": [((18, 6, 48), (0, 230, 255)), ((40, 4, 40), (255, 60, 190)), ((4, 28, 30), (90, 255, 140)), ((30, 10, 6), (255, 150, 40))],
}

# One use per day in turn (preset: title, two lines on the video, thumbnail, Short title), so the daily videos are not copies of each other.
THEMES = {
    "focus": [
        ("रात की पढ़ाई के लिए Lofi Music {hrs} | Late Night Study Beats", "Late Night Study", "रात की पढ़ाई", ("रात की पढ़ाई", "Night Lofi"), "रात में पढ़ते हो? ये सुनो 🌙 #Shorts"),
        ("Coding करते समय सुनें | Lofi Beats {hrs} | No Lyrics Coding Music", "Code + Lofi", "काम में ध्यान", ("Coding Lofi", "No Lyrics"), "Coding के साथ ये धुन चलाओ 💻 #Shorts"),
        ("Exam की तैयारी Music {hrs} | Deep Focus Lofi, बिना गाने के", "Exam Focus", "एक बैठक, एक chapter", ("Exam Focus", "पढ़ाई का संगीत"), "Exam की तैयारी? पहले ये चलाओ 📚 #Shorts"),
        ("सुबह की पढ़ाई के लिए हल्का संगीत {hrs} | Morning Study Lofi", "Morning Study", "दिन की शांत शुरुआत", ("सुबह की पढ़ाई", "Morning Lofi"), "सुबह 5 बजे वाली पढ़ाई 🌅 #Shorts"),
        ("किताब पढ़ते समय का संगीत {hrs} | Soft Reading Music, No Lyrics", "Reading Time", "किताब और शांति", ("Reading Music", "किताब के साथ"), "किताब खोलो, ये धुन चलाओ 📖 #Shorts"),
        ("Office काम के लिए Focus Music {hrs} | Work Lofi Beats", "Work Mode", "काम जल्दी निपटेगा", ("Work Music", "Focus Beats"), "काम में मन नहीं लग रहा? 🎧 #Shorts"),
        ("एक Study Session {hrs} | Phone दूर, पढ़ाई शुरू | Lofi Focus Music", "Study Session", "Phone दूर, पढ़ाई शुरू", ("PHONE दूर", "पढ़ाई शुरू"), "Phone दूर रखो, ये धुन चलाओ 📵 #Shorts"),
    ],
    "gaming": [
        ("Gaming Music {hrs} | Synthwave Beats for Gaming, No Lyrics", "Game On", "Synthwave Beats", ("GAME ON", "Gaming Music"), "Game खोलो, ये beat चलाओ 🎮 #Shorts"),
        ("Rank Push Music {hrs} | Energetic Gaming Beats, बिना गाने के", "Rank Push", "पूरा ध्यान game पर", ("RANK PUSH", "Energy Beats"), "Rank push से पहले ये सुनो 🔥 #Shorts"),
        ("Retro 8-bit Gaming Music {hrs} | पुराने Video Game वाली Feel", "Retro 8-bit", "पुराने दिनों की याद", ("RETRO 8-BIT", "Game Music"), "पुराने video game वाली feel 👾 #Shorts"),
        ("Late Night Gaming Music {hrs} | Neon Synth Beats", "Night Gaming", "Neon Synth Beats", ("NIGHT GAMING", "Neon Beats"), "रात वाली gaming 🌃 #Shorts"),
        ("Boss Fight Music {hrs} | Original Epic Gaming Beats", "Boss Fight", "Original Gaming Beats", ("BOSS FIGHT", "Epic Beats"), "Boss fight वाला music ⚔️ #Shorts"),
        ("Racing Game Music {hrs} | Fast Synthwave Beats", "Full Speed", "Racing Beats", ("FULL SPEED", "Racing Music"), "Racing game + ये beat 🏎️ #Shorts"),
        ("Chill Gaming Music {hrs} | आराम से खेलने वाली धुन", "Chill Gaming", "आराम से खेलो", ("CHILL GAMING", "Soft Beats"), "आराम से खेलने वाली धुन 🎧 #Shorts"),
    ],
}


def font(name, size):
    return ImageFont.truetype(f"{FONTS}/{name}", size)


def text_layer(w, h, lines):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    for (txt, fnt, size, y, col) in lines:
        f = font(fnt, size); tw = dr.textlength(txt, font=f); x = (w - tw) / 2
        dr.text((x + 3, y + 3), txt, font=f, fill=(0, 0, 0, 150)); dr.text((x, y), txt, font=f, fill=col + (255,))
    return np.array(im)


def blend_rgba(img, rgba):
    a = rgba[..., 3:4].astype(np.float32) / 255
    img[:] = (img * (1 - a) + rgba[..., :3][..., ::-1] * a).astype(np.uint8)


def render_loop(path, w, h, preset, cfg, rng, text, secs=20, fps=24, big=1.5):
    """text places and sizes are written for a 720-line picture; big=1.5 draws it in real Full HD, so nothing is stretched later"""
    w, h = int(w * big) // 2 * 2, int(h * big) // 2 * 2; text = [(t, f, int(z * big), int(y * big), c) for t, f, z, y, c in text]
    c1, c2 = cfg["pal"]; n = secs * fps; style = cfg["vstyle"]
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    base = (np.array(c1[::-1], np.float32) * (1 - yy) * 1.0 + np.array(c1[::-1], np.float32) * .35 * yy)
    base = np.broadcast_to(base, (h, w, 3)).astype(np.float32)
    K = 70; px = rng.uniform(0, w, K); py = rng.uniform(0, h, K); ps = rng.uniform(1.2, 2.6, K) * big; pk = rng.integers(1, 3, K); pph = rng.uniform(0, 6.28, K)
    petals = cfg["petals"]; tl = text_layer(w, h, text)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-g", str(fps * secs), path], stdin=subprocess.PIPE)
    acc = np.array(c2[::-1], np.float32); cx, cy = w / 2, h * (.42 if h > w else .45); R = min(w, h) * (.30 if h > w else .36)
    for i in range(n):
        u = i / n; img = base.copy()
        glow = np.zeros((h // 4, w // 4, 3), np.float32)
        br = .75 + .25 * math.sin(2 * math.pi * u)
        cv2.circle(glow, (int(cx / 4), int(cy / 4)), int(R / 4 * 1.2), acc.tolist(), -1)
        glow = cv2.GaussianBlur(glow, (0, 0), 18) * .22 * br
        img += cv2.resize(glow, (w, h))
        lay = np.zeros((h, w, 3), np.uint8)
        if style == "mandala":
            for ring in range(3):
                k = petals * (ring + 1) // 2 if ring else petals
                rot = 2 * math.pi * u / k * (1 if ring % 2 == 0 else -1)
                rr = R * (.35 + .32 * ring)
                for j in range(k):
                    a = rot + 2 * math.pi * j / k
                    x = int(cx + rr * math.cos(a)); y = int(cy + rr * math.sin(a))
                    cv2.ellipse(lay, (x, y), (int(R * .16 / (ring * .4 + 1)), int(R * .06)), math.degrees(a), 0, 360, (int(acc[0]), int(acc[1]), int(acc[2])), 3, cv2.LINE_AA)
            cv2.circle(lay, (int(cx), int(cy)), int(R * .18 * (1 + .05 * math.sin(4 * math.pi * u))), acc.tolist(), -1, cv2.LINE_AA)
        elif style == "rings":
            for j in range(6):
                q = (u + j / 6) % 1; rr = R * .25 + q * R * 1.1
                col = acc * (1 - q)
                cv2.circle(lay, (int(cx), int(cy)), int(rr), col.tolist(), 3, cv2.LINE_AA)
            for j in range(48):  # equaliser petals breathing
                a = 2 * math.pi * j / 48; l = R * .2 * (1 + .6 * abs(math.sin(2 * math.pi * (u * 2 + j / 12))))
                p0 = (int(cx + R * .3 * math.cos(a)), int(cy + R * .3 * math.sin(a))); p1 = (int(cx + (R * .3 + l) * math.cos(a)), int(cy + (R * .3 + l) * math.sin(a)))
                cv2.line(lay, p0, p1, acc.tolist(), 3, cv2.LINE_AA)
        elif style == "neon":  # equaliser bars over a moving floor grid; every speed is a whole number, so the loop has no jump
            hy = int(cy + R * .5)
            for j in range(10): cv2.line(lay, (0, int(hy + (h - hy) * ((u * 4 + j) % 10 / 10) ** 2)), (w, int(hy + (h - hy) * ((u * 4 + j) % 10 / 10) ** 2)), (acc * .45).tolist(), 3, cv2.LINE_AA)
            for j in range(-8, 9): cv2.line(lay, (int(cx + j * w * .06), hy), (int(cx + j * w * .22), h), (acc * .35).tolist(), 3, cv2.LINE_AA)
            for j in range(24):
                bh = int(R * (.15 + .75 * abs(math.sin(2 * math.pi * (u * (3 + j % 4) + j * .13))))); x = int(cx + (j - 11.5) * w * .034); bw = int(w * .011)
                cv2.rectangle(lay, (x - bw, hy - bh), (x + bw, hy), (acc * (.55 + .45 * (j % 3) / 2)).tolist(), -1)
        else:  # bounce (comedy)
            cols = [acc, np.array(c1[::-1], np.float32) * .6 + 100, np.array([255, 255, 255], np.float32)]
            for j in range(9):
                ph = j / 9; x = int(w * (.1 + .8 * ((j + .5) / 9))); hh2 = abs(math.sin(2 * math.pi * (u * 2 + ph)))
                y = int(cy + R * .55 - hh2 * R * .9)
                cv2.circle(lay, (x, y), int(R * .09), cols[j % 3].tolist(), -1, cv2.LINE_AA)
        for j in range(K):
            y = (py[j] - h * pk[j] * u) % h; x = px[j] + 18 * math.sin(2 * math.pi * u * pk[j] + pph[j])
            cv2.circle(lay, (int(x), int(y)), int(ps[j]), (230, 240, 255), -1, cv2.LINE_AA)
        img = np.clip(img, 0, 255).astype(np.uint8)
        img = cv2.add(img, lay); blend_rgba(img, tl)
        p.stdin.write(img.tobytes())
    p.stdin.close(); p.wait()


# ---------------- package ----------------
def build(preset, out, seed, minutes):
    rng = np.random.default_rng(seed); random.seed(seed); os.makedirs(out, exist_ok=True)
    raga = rng.choice(list(RAGAS)); sc, raga_hi, when = RAGAS[raga]
    if preset == "focus": sc, raga, raga_hi = [0, 3, 5, 7, 10], "Lofi", "लोफ़ाई"
    if preset == "comedy": sc, raga, raga_hi = [0, 2, 4, 7, 9], "Comedy", "कॉमेडी"
    if preset == "gaming": sc, raga, raga_hi = [0, 3, 5, 7, 10], "Synthwave", "सिंथवेव"
    m = re.search(r"(\d{4}-\d\d-\d\d)-(\d+)$", os.path.basename(out)); turn = datetime.date.fromisoformat(m[1]).toordinal() + int(m[2]) if m else seed
    theme = THEMES[preset][turn % len(THEMES[preset])] if preset in THEMES else None
    cfg = {"scale": sc, "sa": float(rng.choice([138.6, 146.8, 155.6, 164.8])),
           "bpm": int(rng.integers(58, 72) if preset == "bhakti" else rng.integers(72, 86) if preset == "focus" else rng.integers(112, 132) if preset == "gaming" else rng.integers(104, 120)),
           "tabla": False, "rain": bool(rng.random() < .5),
           "pal": PALETTES[preset][turn % len(PALETTES[preset])], "petals": int(rng.choice([8, 10, 12, 16])),
           "vstyle": {"bhakti": "mandala", "focus": "rings", "comedy": "bounce", "gaming": "neon"}[preset]}
    deity_hi, deity_en = DEITY[int(rng.integers(len(DEITY)))]
    hrs = "1 घंटा" if minutes >= 55 else f"{int(minutes)} मिनट"
    if preset == "bhakti":
        title = f"शांत बांसुरी | राग {raga_hi} | {deity_hi} भक्ति ध्यान संगीत {hrs} | Flute Meditation Music"
        l1, l2 = f"राग {raga_hi} • बांसुरी", f"{deity_hi} भक्ति • ध्यान • पूजा"
        desc = (f"राग {raga_hi} पर आधारित शांत बांसुरी। पूजा, ध्यान, योग, पढ़ाई या नींद के समय चलाइए।\n"
                f"Raag {raga} ({when} का राग) • {cfg['bpm']} BPM\n\nयह संगीत GLOBAL FUNN स्टूडियो में कंप्यूटर से नया रचा गया है (original composition)।\n#BhaktiMusic #Bansuri #MeditationMusic")
        tags = f"bansuri music, flute meditation music, raag {raga.lower()}, {deity_en.lower()} bhakti music, dhyan music, puja music, shanti music, indian flute, relaxing music"
        thumb = (f"राग {raga_hi}", "शांत बांसुरी")
    elif preset == "focus":
        title = theme[0].format(hrs=hrs) + (" 🌧️" if cfg["rain"] else ""); l1, l2 = theme[1:3]
        desc = (f"बिना गाने के हल्की lofi धुन{' और बारिश की आवाज़' if cfg['rain'] else ''} — पढ़ाई, काम या कोडिंग के समय ध्यान लगाने के लिए।\n{cfg['bpm']} BPM\n\n"
                "यह संगीत GLOBAL FUNN स्टूडियो में कंप्यूटर से नया रचा गया है (original composition)।\n#LofiMusic #StudyMusic #FocusMusic")
        tags = "lofi study music, padhai ke liye music, focus music, study beats, no lyrics music, concentration music, lofi hindi, rain lofi"
        thumb = theme[3]
    elif preset == "gaming":
        title = theme[0].format(hrs=hrs); l1, l2 = theme[1:3]
        desc = (f"Gaming के साथ चलाने के लिए बिना गाने की synth धुन ({cfg['bpm']} BPM)। किसी भी game की recording या उसका असली music इसमें नहीं है।\n\n"
                "यह संगीत GLOBAL FUNN स्टूडियो में कंप्यूटर से नया रचा गया है (original composition)।\n#GamingMusic #Synthwave #GamingBeats")
        tags = "gaming music, gaming beats, synthwave, music for gaming, no lyrics gaming music, retro game music, 8 bit music, gaming background music"
        thumb = theme[3]
    else:
        title = f"Funny Background Music (No Copyright) | कॉमेडी BGM {hrs} | Comedy Music for Videos"
        l1, l2 = "Funny BGM", "कॉमेडी वीडियो के लिए"
        desc = (f"मज़ेदार, हल्की-फुल्की बैकग्राउंड धुन ({cfg['bpm']} BPM) — कॉमेडी रील, व्लॉग और बच्चों के वीडियो के लिए।\n"
                "Creators: अपने वीडियो में इस्तेमाल कर सकते हैं, बस डिस्क्रिप्शन में चैनल का नाम लिखें।\n\n"
                "यह संगीत GLOBAL FUNN स्टूडियो में कंप्यूटर से नया रचा गया है (original composition)।\n#FunnyMusic #ComedyBGM #NoCopyrightMusic")
        tags = "funny background music, comedy bgm, no copyright music, funny music for videos, comedy music hindi, cartoon music, vlog music"
        thumb = ("Funny BGM", "No Copyright")
    # audio
    audio = compose(preset, minutes, rng, cfg); sf.write(f"{out}/music.wav", audio, SR, subtype="PCM_16")
    # long video
    txt = [(l1, "Mukta-ExtraBold.ttf", 54, 590, (255, 255, 255)), (l2, "Mukta-Bold.ttf", 34, 655, (255, 230, 180)),
           ("GLOBAL FUNN", "Inter-Bold.otf", 26, 28, (255, 255, 255))]
    render_loop(f"{out}/loop.mp4", 1280, 720, preset, cfg, rng, txt)
    dur = len(audio) / SR
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", str(int(dur // 20) + 1), "-i", f"{out}/loop.mp4", "-i", f"{out}/music.wav",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", f"{out}/video.mp4"], check=True)
    # Short: best 40 s from the middle (tabla/beat section), vertical
    s0 = int(len(audio) * .45); clip = audio[s0:s0 + SR * 40].copy(); f = SR * 2
    clip[:f] *= np.linspace(0, 1, f)[:, None]; clip[-f:] *= np.linspace(1, 0, f)[:, None]; sf.write(f"{out}/short.wav", clip, SR, subtype="PCM_16")
    vtxt = [(l1, "Mukta-ExtraBold.ttf", 70, 1020, (255, 255, 255)), (l2, "Mukta-Bold.ttf", 44, 1105, (255, 230, 180)),
            ("पूरा वीडियो चैनल पर", "Mukta-Bold.ttf", 38, 1180, (255, 255, 255)), ("GLOBAL FUNN", "Inter-Bold.otf", 32, 60, (255, 255, 255))]
    render_loop(f"{out}/vloop.mp4", 720, 1280, preset, cfg, np.random.default_rng(seed + 7), vtxt)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "2", "-i", f"{out}/vloop.mp4", "-i", f"{out}/short.wav",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", "40", "-movflags", "+faststart", f"{out}/short.mp4"], check=True)
    # thumbnail
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "7", "-i", f"{out}/loop.mp4", "-frames:v", "1", f"{out}/_t.png"], check=True)
    im = Image.open(f"{out}/_t.png").convert("RGB").resize((1280, 720)); dr = ImageDraw.Draw(im)
    for txt_, fnt, size, y, col in ((thumb[0], "Mukta-ExtraBold.ttf", 120, 70, (255, 255, 255)), (thumb[1], "Mukta-ExtraBold.ttf", 80, 210, (255, 220, 120))):
        f_ = font(fnt, size); tw = dr.textlength(txt_, font=f_)
        dr.text(((1280 - tw) / 2, y), txt_, font=f_, fill=col, stroke_width=8, stroke_fill=(0, 0, 0))
    im.save(f"{out}/thumbnail.jpg", quality=90)
    for fn in ("loop.mp4", "vloop.mp4", "_t.png", "short.wav", "music.wav"):
        try: os.remove(f"{out}/{fn}")
        except FileNotFoundError: pass
    short_title = theme[4] if theme else {"bhakti": f"राग {raga_hi} की शांत बांसुरी 🪈 #Shorts", "comedy": "Funny BGM 😂 No Copyright #Shorts"}[preset]
    meta = {"id": os.path.basename(out), "kind": "bgm", "preset": preset, "title": title[:100], "desc": desc, "tags": tags,
            "short_title": short_title, "short_desc": desc.split("\n")[0] + "\n#Shorts", "topic": f"BGM {preset} {raga}",
            "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"},
            "made_at": datetime.datetime.now(IST).isoformat(timespec="minutes"), "config": {k: v for k, v in cfg.items() if k != "pal"},
            "note": "Original procedural music — no AI voice. Synthetic-content label not needed."}
    json.dump(meta, open(f"{out}/meta.json", "w"), ensure_ascii=False, indent=1)
    return meta


if __name__ == "__main__":
    pre = sys.argv[1]; out = sys.argv[2]; seed = int(sys.argv[3]) if len(sys.argv) > 3 else random.randrange(1 << 30)
    mins = float(sys.argv[4]) if len(sys.argv) > 4 else 30
    print(json.dumps(build(pre, out, seed, mins), ensure_ascii=False)[:300])

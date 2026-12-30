"""GLOBAL FUNN Katha: devotional series engine (Ramayan / Gita / Aao Mandir Ghumein ...). CPU, free.
Painted cairo sets (palace, forest, river, ashram, temple, battlefield, hills, town, station) with slow cinematic camera,
golden-rim silhouettes of characters, sacred symbols, diya/petal particles, info cards with icons (travel, stay, food,
timings), route cards, shloka cards, AI narration with subtitles and original bansuri/tanpura bed.
python katha.py <episode.py> <out_dir> [channel] [--stills]  -> video.mp4, short.mp4, thumbnail.jpg, meta.json"""
import os, sys, math, json, importlib, subprocess, datetime
import numpy as np, cv2, soundfile as sf
import cairocffi as cairo
APP = os.environ.get("GF_APP", os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, APP)
import toon
from toon import text_surface, tts, sfx, rrect, fill_ink, ellipse, ease, pop, hexc, INK
SR = 24000; W, H = 1280, 720; FPS = 30
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
GOLD = (1, .78, .25)


# ---------------- sets ----------------
def sky(cr, tod, t):
    cols = {"dawn": ((.98, .62, .45), (.99, .88, .62)), "day": ((.42, .72, .98), (.85, .94, 1)), "dusk": ((.45, .2, .45), (.98, .55, .3)),
            "night": ((.04, .05, .15), (.15, .15, .35))}[tod]
    g = cairo.LinearGradient(0, 0, 0, H * .75); g.add_color_stop_rgb(0, *cols[0]); g.add_color_stop_rgb(1, *cols[1]); cr.set_source(g); cr.paint()
    if tod == "night":
        rng = np.random.default_rng(1)
        for k in range(90):
            a = .4 + .6 * abs(math.sin(t * 1.5 + k)); cr.set_source_rgba(1, 1, .9, a); cr.arc(rng.uniform(0, 1800), rng.uniform(0, 380), rng.uniform(1, 2.5), 0, 6.3); cr.fill()
        cr.set_source_rgba(1, 1, .85, 1); cr.arc(1040, 110, 44, 0, 6.3); cr.fill(); cr.set_source_rgba(1, 1, .8, .12); cr.arc(1040, 110, 100, 0, 6.3); cr.fill()
    else:
        sy = {"dawn": 330, "day": 120, "dusk": 360}[tod]
        cr.set_source_rgba(1, .9, .55, .9); cr.arc(980, sy, 60, 0, 6.3); cr.fill(); cr.set_source_rgba(1, .85, .4, .18); cr.arc(980, sy, 150, 0, 6.3); cr.fill()


def hills(cr, y, col, amp, seed, off=0):
    cr.move_to(-300, H + 50); cr.line_to(-300, y)
    for k in range(16):
        x = -300 + k * 160; cr.curve_to(x + 40, y - amp * (1 + math.sin(seed + k)), x + 120, y - amp * (1 + math.cos(seed * 2 + k)), x + 160, y)
    cr.line_to(2300, H + 50); cr.close_path(); cr.set_source_rgb(*col); cr.fill()


def tree(cr, x, y, s, col=(.18, .45, .22)):
    cr.set_source_rgb(.35, .22, .12); cr.rectangle(x - 8 * s, y - 70 * s, 16 * s, 72 * s); cr.fill()
    for dx, dy, r in ((-30, -90, 45), (25, -100, 50), (0, -140, 48), (-50, -120, 35), (50, -130, 35)):
        cr.set_source_rgb(*col); cr.arc(x + dx * s, y + dy * s, r * s, 0, 6.3); cr.fill()


TEMPLES = True  # off for videos that are not devotional: no temple in a gaming or recipe video


def temple(cr, x, y, s, col=(.98, .85, .65), flag=True, t=0):
    if not TEMPLES: return tree(cr, x, y, 1.6)
    # nagara style shikhara with mandapa
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    rrect(cr, -160, -120, 320, 120, 6); fill_ink(cr, shade_(col, .92), 4)
    for k in range(5): rrect(cr, -140 + k * 62, -95, 34, 95, 14); fill_ink(cr, (.45, .28, .18), 3)
    cr.move_to(-150, -120); cr.curve_to(-120, -200, -60, -230, -55, -230); cr.line_to(55, -230); cr.curve_to(60, -230, 120, -200, 150, -120); cr.close_path(); fill_ink(cr, shade_(col, .97), 4)
    cr.move_to(-80, -230); cr.curve_to(-75, -380, -20, -450, 0, -470); cr.curve_to(20, -450, 75, -380, 80, -230); cr.close_path(); fill_ink(cr, col, 5)
    cr.set_source_rgba(0, 0, 0, .15)
    for k in range(1, 6): cr.move_to(-78 + k * 4, -230 - k * 40); cr.line_to(78 - k * 4, -230 - k * 40); cr.set_line_width(3); cr.stroke()
    cr.arc(0, -478, 14, 0, 6.3); fill_ink(cr, GOLD, 3); cr.move_to(0, -492); cr.line_to(0, -540); cr.set_source_rgb(*INK); cr.set_line_width(3); cr.stroke()
    if flag:
        w = math.sin(t * 4) * 6; cr.move_to(0, -540); cr.curve_to(30, -535 + w, 50, -525 - w, 70, -522); cr.line_to(0, -510); cr.close_path(); cr.set_source_rgb(1, .45, .05); cr.fill()
    cr.restore()


def shade_(c, k): return tuple(max(0, min(1, x * k)) for x in c)


def palace(cr, x, y, s):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    rrect(cr, -320, -220, 640, 220, 4); fill_ink(cr, (.98, .9, .75), 5)
    for k in range(7):
        ax = -270 + k * 90; cr.move_to(ax - 26, 0); cr.line_to(ax - 26, -110); cr.curve_to(ax - 26, -150, ax + 26, -150, ax + 26, -110); cr.line_to(ax + 26, 0); cr.close_path(); fill_ink(cr, (.55, .3, .2), 3)
    for dx, r in ((-250, 60), (0, 95), (250, 60)):
        cr.arc(dx, -220, r, math.pi, 2 * math.pi); cr.close_path(); fill_ink(cr, (1, .82, .4), 5)
        cr.move_to(dx, -220 - r); cr.line_to(dx, -220 - r - 40); cr.set_source_rgb(*INK); cr.set_line_width(4); cr.stroke()
    cr.restore()


def ashram(cr, x, y, s, t):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    for dx in (-180, 120):
        rrect(cr, dx - 90, -110, 180, 110, 4); fill_ink(cr, (.85, .68, .45), 4)
        cr.move_to(dx - 120, -100); cr.line_to(dx, -190); cr.line_to(dx + 120, -100); cr.close_path(); fill_ink(cr, (.72, .6, .3), 4)
    # havan kund fire
    rrect(cr, -40, -30, 80, 30, 4); fill_ink(cr, (.6, .4, .3), 4)
    for k in range(5):
        h = 50 + 20 * math.sin(t * 8 + k); cr.move_to(-30 + k * 15, -30); cr.curve_to(-35 + k * 15, -30 - h * .6, -20 + k * 15, -30 - h, -22 + k * 15, -30 - h); cr.curve_to(-15 + k * 15, -30 - h * .5, -12 + k * 15, -40, -15 + k * 15, -30)
        cr.set_source_rgba(1, .55 + .1 * (k % 2), .1, .9); cr.fill()
    for k in range(4):
        q = (t * .3 + k / 4) % 1; cr.set_source_rgba(.9, .9, .9, .35 * (1 - q)); cr.arc(math.sin(q * 6) * 20, -90 - q * 220, 18 + q * 40, 0, 6.3); cr.fill()
    cr.restore()


def river(cr, y, t):
    g = cairo.LinearGradient(0, y, 0, H); g.add_color_stop_rgb(0, .35, .6, .85); g.add_color_stop_rgb(1, .15, .35, .6); cr.set_source(g); cr.rectangle(-400, y, 2600, 400); cr.fill()
    cr.set_source_rgba(1, 1, 1, .35); cr.set_line_width(3)
    for k in range(14):
        yy = y + 20 + (k * 23) % 160; xx = (k * 173 + t * 30) % 1700 - 200; cr.move_to(xx, yy); cr.line_to(xx + 60, yy); cr.stroke()


def station(cr, t):
    rrect(cr, -100, 470, 1600, 40, 2); fill_ink(cr, (.7, .7, .72), 4)
    cr.set_source_rgb(.3, .3, .32); cr.rectangle(-100, 510, 1600, 20); cr.fill()
    x = (t * 80) % 400 - 200
    for k in range(4):
        rrect(cr, x + k * 330, 360, 310, 110, 14); fill_ink(cr, (.15, .35, .7) if k else (.85, .2, .15), 5)
        for w in range(5): rrect(cr, x + k * 330 + 20 + w * 58, 380, 40, 34, 5); fill_ink(cr, (.85, .95, 1), 3)
    rrect(cr, 380, 230, 520, 70, 8); fill_ink(cr, (1, .85, .2), 5)


def set_draw(cr, name, t, camx):
    tod = {"night": "night", "palace_night": "night", "dusk": "dusk", "river_dusk": "dusk", "dawn": "dawn"}.get(name, "day")
    sky(cr, tod, t)
    cr.save(); cr.translate(-camx * .2, 0); hills(cr, 430, (.45, .6, .55) if tod == "day" else (.25, .25, .35), 60, 1); cr.restore()
    cr.save(); cr.translate(-camx * .45, 0); hills(cr, 490, (.35, .55, .35) if tod != "night" else (.12, .18, .2), 40, 3); cr.restore()
    cr.save(); cr.translate(-camx * .8, 0)
    if name in ("forest", "dawn"):
        for k in range(12): tree(cr, -100 + k * 150, 560 + (k % 3) * 20, 1.1 + .3 * (k % 2))
    elif name in ("palace", "palace_night"):
        palace(cr, 640, 560, 1.15); [tree(cr, x, 580, 1.0) for x in (60, 1220)]
    elif name == "ashram":
        ashram(cr, 640, 580, 1.2, t); [tree(cr, x, 590, 1.2) for x in (100, 1180, 1400)]
    elif name in ("temple", "night", "dusk"):
        temple(cr, 640, 600, .82, t=t); [tree(cr, x, 600, 1.1) for x in (150, 1130)]
    elif name in ("river", "river_dusk"):
        river(cr, 520, t); [tree(cr, x, 520, .9) for x in (80, 300, 1050, 1250)]
    elif name == "battlefield":
        for k in range(6):
            cr.set_source_rgba(.3, .2, .15, .9); x = 100 + k * 220; rrect(cr, x, 470, 120, 50, 8); cr.fill(); cr.arc(x + 30, 525, 22, 0, 6.3); cr.arc(x + 90, 525, 22, 0, 6.3); cr.fill()
            cr.move_to(x + 60, 470); cr.line_to(x + 60, 380); cr.set_line_width(4); cr.stroke(); cr.set_source_rgb(1, .5, .1); cr.move_to(x + 60, 380); cr.line_to(x + 100, 392); cr.line_to(x + 60, 404); cr.fill()
    elif name == "town":
        for k in range(9):
            x = -60 + k * 160; h = 120 + (k * 37) % 80; rrect(cr, x, 560 - h, 140, h, 4); fill_ink(cr, [(.95, .8, .5), (.9, .6, .5), (.7, .8, .9)][k % 3], 4)
        temple(cr, 640, 600, .7, t=t)
    elif name == "station":
        station(cr, t)
    elif name == "hills":
        for k in range(8): tree(cr, k * 200, 600, 1.0)
    cr.restore()
    g = cairo.LinearGradient(0, 560, 0, H); g.add_color_stop_rgb(0, .55, .42, .28) if tod != "night" else g.add_color_stop_rgb(0, .15, .12, .1)
    g.add_color_stop_rgb(1, .4, .3, .2) if tod != "night" else g.add_color_stop_rgb(1, .08, .06, .05); cr.set_source(g); cr.rectangle(-500, 600, 3000, 200); cr.fill()


# ---------------- figures & symbols ----------------
def figure(cr, x, y, s, kind, face=1, t=0, rim=GOLD):
    cr.save(); cr.translate(x, y); cr.scale(s * face, s)
    sil = (.12, .07, .06)
    def body():
        cr.move_to(-55, 0); cr.curve_to(-60, -120, -50, -190, 0, -200); cr.curve_to(50, -190, 60, -120, 55, 0); cr.close_path()
        cr.arc(0, -235, 38, 0, 6.3)
        if kind in ("prince", "king", "princess"):
            cr.move_to(-30, -262); cr.line_to(-22, -300); cr.line_to(-8, -275); cr.line_to(0, -310); cr.line_to(8, -275); cr.line_to(22, -300); cr.line_to(30, -262); cr.close_path()
        if kind == "rishi":
            cr.move_to(-26, -220); cr.curve_to(-30, -160, 30, -160, 26, -220); cr.close_path(); cr.arc(0, -268, 20, 0, 6.3)
        if kind == "princess":
            cr.move_to(-40, -240); cr.curve_to(-70, -150, -80, -60, -75, 0); cr.line_to(-55, 0); cr.close_path()
        if kind == "demon":
            cr.move_to(-30, -258); cr.line_to(-48, -300); cr.line_to(-18, -268); cr.move_to(30, -258); cr.line_to(48, -300); cr.line_to(18, -268)
    cr.set_source_rgba(*rim, .9); cr.save(); cr.translate(5, -3); body(); cr.fill(); cr.restore()
    cr.set_source_rgb(*sil); body(); cr.fill()
    if kind == "prince":  # bow
        cr.set_source_rgb(*rim); cr.set_line_width(6); cr.arc(70, -130, 95, -1.25, 1.25); cr.stroke(); cr.set_line_width(2); cr.move_to(70 + 95 * math.cos(-1.25), -130 + 95 * math.sin(-1.25)); cr.line_to(70 + 95 * math.cos(1.25), -130 + 95 * math.sin(1.25)); cr.stroke()
    if kind == "rishi":
        cr.set_source_rgb(*rim); cr.set_line_width(7); cr.move_to(-70, 0); cr.line_to(-70, -250); cr.stroke()
    cr.restore()


def symbol(cr, kind, x, y, s, t):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    glow = cairo.RadialGradient(0, 0, 10, 0, 0, 160); glow.add_color_stop_rgba(0, 1, .9, .5, .55); glow.add_color_stop_rgba(1, 1, .8, .3, 0)
    cr.set_source(glow); cr.arc(0, 0, 160, 0, 6.3); cr.fill()
    if kind == "diya":
        cr.move_to(-70, 0); cr.curve_to(-60, 40, 60, 40, 70, 0); cr.close_path(); fill_ink(cr, (.85, .45, .2), 5)
        f = 1 + .08 * math.sin(t * 10); cr.move_to(0, -10); cr.curve_to(-22, -40 * f, -6, -80 * f, 0, -95 * f); cr.curve_to(6, -80 * f, 22, -40 * f, 0, -10); cr.set_source_rgb(1, .75, .2); cr.fill()
    elif kind == "lotus":
        for a in range(-3, 4):
            cr.save(); cr.rotate(a * .32); cr.move_to(0, 10); cr.curve_to(-30, -40, -20, -95, 0, -110); cr.curve_to(20, -95, 30, -40, 0, 10); fill_ink(cr, (1, .6 - abs(a) * .05, .75), 4); cr.restore()
    elif kind == "bow":
        cr.set_source_rgb(*GOLD); cr.set_line_width(12); cr.arc(-40, 0, 120, -1.2, 1.2); cr.stroke(); cr.set_line_width(3); cr.move_to(-40 + 120 * math.cos(-1.2), 120 * math.sin(-1.2)); cr.line_to(-40 + 120 * math.cos(1.2), 120 * math.sin(1.2)); cr.stroke()
        cr.set_line_width(6); cr.move_to(-30, 0); cr.line_to(120, 0); cr.stroke(); cr.move_to(140, 0); cr.line_to(110, -16); cr.line_to(110, 16); cr.close_path(); cr.fill()
    elif kind == "shivling":
        ellipse(cr, 0, 20, 120, 34); fill_ink(cr, (.25, .25, .3), 5); rrect(cr, -45, -110, 90, 130, 45); fill_ink(cr, (.3, .3, .36), 5)
        cr.set_source_rgb(1, 1, 1); cr.set_line_width(5)
        for k in range(3): cr.move_to(-30, -70 + k * 14); cr.line_to(30, -70 + k * 14); cr.stroke()
        cr.set_source_rgb(.9, .1, .1); cr.arc(0, -56, 6, 0, 6.3); cr.fill()
    elif kind == "trishul":
        cr.set_source_rgb(*GOLD); cr.set_line_width(10); cr.move_to(0, 120); cr.line_to(0, -110); cr.stroke()
        cr.move_to(-60, -60); cr.curve_to(-60, -10, 60, -10, 60, -60); cr.stroke(); cr.move_to(-60, -60); cr.line_to(-60, -110); cr.move_to(60, -60); cr.line_to(60, -110); cr.stroke()
    elif kind == "chariot":
        rrect(cr, -110, -60, 220, 70, 10); fill_ink(cr, GOLD, 5); cr.arc(-60, 20, 40, 0, 6.3); fill_ink(cr, (.6, .35, .15), 5); cr.arc(60, 20, 40, 0, 6.3); fill_ink(cr, (.6, .35, .15), 5)
        cr.move_to(0, -60); cr.line_to(0, -150); cr.set_line_width(5); cr.set_source_rgb(*INK); cr.stroke(); cr.set_source_rgb(1, .5, .1); cr.move_to(0, -150); cr.line_to(60, -135); cr.line_to(0, -120); cr.fill()
    elif kind in ("om", "ram"):
        ts = _S.setdefault(kind, text_surface("ॐ" if kind == "om" else "राम", 160, (255, 200, 60), 8, (120, 40, 10), "RozhaOne-Regular.ttf"))
        cr.set_source_surface(ts, -ts.get_width() / 2, -ts.get_height() / 2); cr.paint()
    cr.restore()


_S = {}
CH_NAME = [""]  # channel name for the watermark (set in build)
ICONS = {"train": "🚆", "plane": "✈", "bus": "🚌", "hotel": "🏨", "food": "🍲", "clock": "🕓", "temple": "🛕", "star": "⭐", "map": "📍", "tip": "💡", "money": "₹"}


def icon(cr, kind, x, y, s=1.0):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    cr.arc(0, 0, 30, 0, 6.3); fill_ink(cr, (1, .82, .35), 4); cr.set_source_rgb(*INK); cr.set_line_width(4)
    if kind == "train":
        rrect(cr, -16, -18, 32, 30, 6); cr.stroke(); cr.rectangle(-10, -12, 20, 10); cr.stroke(); cr.arc(-8, 18, 4, 0, 6.3); cr.fill(); cr.arc(8, 18, 4, 0, 6.3); cr.fill()
    elif kind == "plane":
        cr.move_to(-18, 4); cr.line_to(18, -4); cr.stroke(); cr.move_to(0, 0); cr.line_to(-6, -16); cr.move_to(0, 0); cr.line_to(-6, 16); cr.move_to(-14, 2); cr.line_to(-18, -8); cr.stroke()
    elif kind == "bus":
        rrect(cr, -18, -16, 36, 28, 6); cr.stroke(); cr.move_to(-18, -2); cr.line_to(18, -2); cr.stroke(); cr.arc(-9, 15, 4, 0, 6.3); cr.fill(); cr.arc(9, 15, 4, 0, 6.3); cr.fill()
    elif kind == "hotel":
        cr.rectangle(-16, -18, 32, 34); cr.stroke(); [cr.rectangle(-10 + i % 2 * 12, -12 + i // 2 * 10, 7, 6) for i in range(6)]; cr.fill()
    elif kind == "food":
        cr.arc(0, 2, 18, 0, math.pi); cr.close_path(); cr.stroke(); cr.move_to(-6, -6); cr.curve_to(-10, -14, -2, -16, -6, -22); cr.stroke(); cr.move_to(6, -6); cr.curve_to(2, -14, 10, -16, 6, -22); cr.stroke()
    elif kind == "clock":
        cr.arc(0, 0, 18, 0, 6.3); cr.stroke(); cr.move_to(0, 0); cr.line_to(0, -11); cr.move_to(0, 0); cr.line_to(9, 4); cr.stroke()
    elif kind == "temple":
        cr.move_to(-16, 16); cr.line_to(16, 16); cr.line_to(16, 2); cr.line_to(8, 2); cr.curve_to(8, -10, 2, -18, 0, -22); cr.curve_to(-2, -18, -8, -10, -8, 2); cr.line_to(-16, 2); cr.close_path(); cr.stroke()
    elif kind == "map":
        cr.move_to(0, 20); cr.curve_to(-20, -2, -14, -20, 0, -20); cr.curve_to(14, -20, 20, -2, 0, 20); cr.stroke(); cr.arc(0, -6, 5, 0, 6.3); cr.fill()
    elif kind == "money":
        ts = _S.setdefault("rs", text_surface("₹", 34, (40, 20, 10), 0, (0, 0, 0), "Mukta-ExtraBold.ttf")); cr.set_source_surface(ts, -ts.get_width() / 2, -ts.get_height() / 2); cr.paint()
    else:  # star / tip
        cr.move_to(0, -20)
        for k in range(1, 10): r = 20 if k % 2 == 0 else 8; a = -math.pi / 2 + k * math.pi / 5; cr.line_to(math.cos(a) * r, math.sin(a) * r)
        cr.close_path(); cr.fill()
    cr.restore()


# ---------------- build ----------------
def master(wav):
    """Broadcast-style finish like the reference channel: 48 kHz, gentle glue compression, two-pass loudnorm to YouTube's
    -14 LUFS with -1 dBTP so nothing clips and the voice sounds full and clear on phones. Falls back to the raw mix."""
    import json as _j, re as _re
    outp = wav[:-4] + "_m.wav"; pre = "highpass=f=40,acompressor=threshold=0.18:ratio=2:attack=15:release=200:makeup=1.3,aresample=48000"
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", pre + ",loudnorm=I=-14:TP=-2:LRA=9:print_format=json", "-f", "null", "-"], capture_output=True, text=True, timeout=1800)
        m = _j.loads(_re.findall(r"\{[^{}]*\}", r.stderr)[-1])
        af = (pre + f",loudnorm=I=-14:TP=-2:LRA=9:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
              f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,alimiter=limit=0.8:level=false")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af", af, "-ar", "48000", outp], check=True, timeout=1800)
        return outp
    except Exception as e:
        print("master skip", e); return wav


def build(ep, out, stills=False):
    CH_NAME[0] = getattr(ep, "CHANNEL", "")
    os.makedirs(out, exist_ok=True)
    voice = getattr(ep, "VOICE", "hf_alpha"); spd = getattr(ep, "SPEED", .98)
    tl, t = [], 0.0
    for sc in ep.SCENES:
        a = tts(sc["say"], sc.get("voice") or voice, sc.get("speed") or spd) if sc.get("say") else None  # a scene can have its own speaker
        dur = (len(a) / SR + sc.get("pad", .6)) if a is not None else sc.get("dur", 3)
        tl.append(dict(t0=t, dur=dur, sc=sc, a=a)); t += dur
    import gc; toon._K = None; gc.collect()  # all lines are spoken: give the voice model's memory back before the encode
    total = t + .5; n = int(total * SR) + SR
    v = np.zeros(n, np.float32); fx = np.zeros(n, np.float32)
    for e in tl:
        i = int(e["t0"] * SR)
        if e["a"] is not None: v[i:i + len(e["a"])] += e["a"]
        for k, at in e["sc"].get("sfx", []):
            s = sfx(k); j = int((e["t0"] + at) * SR); fx[j:j + len(s)] += s[:n - j]
    import bgm
    rng = np.random.default_rng(getattr(ep, "SEED", 1))
    cfg = {"scale": list(bgm.RAGAS[list(bgm.RAGAS)[getattr(ep, "SEED", 1) % len(bgm.RAGAS)]][0]), "sa": 146.8, "bpm": 60, "tabla": False, "rain": False,
           "pal": bgm.PALETTES["bhakti"][0], "petals": 12, "vstyle": "mandala"}
    bed = bgm.compose("bhakti", total / 60 + .05, rng, cfg).astype(np.float32)
    if bed.ndim > 1: bed = bed.mean(1)
    bed = np.pad(bed, (0, max(0, n - len(bed))))[:n]
    import voicefx; v = voicefx.clean(v, SR)  # clear documentary narration
    mix = v + fx * .5 + voicefx.mix_bed(v, bed, SR, 20, 12)
    mix = (mix / max(1e-6, np.abs(mix).max()) * .92).astype(np.float32); sf.write(f"{out}/mix.wav", mix, SR)
    series = getattr(ep, "SERIES", ""); subs = {}
    # Nano Banana bridge: AI scene art for scenes that carry an 'art' prompt (falls back to drawn sets)
    style = getattr(ep, "ART_STYLE", "cinematic, rich colors, volumetric light, highly detailed, no text, no watermark")
    arts = {}; vids = {}
    if os.environ.get("GF_NO_AIART") != "1":
        import aiart
        for i, e in enumerate(tl):
            pr = e["sc"].get("art")
            if pr and pr.startswith("video:") and pr not in vids:
                vp = aiart.video(pr)
                if vp: vids[pr] = {"cap": cv2.VideoCapture(vp), "path": vp}
                continue
            if pr and pr not in arts:
                p = aiart.fetch(f"{pr}, {style}", 1344, 768, seed=getattr(ep, "SEED", 1) * 100 + i)
                if p:
                    im = cv2.resize(cv2.imread(p), (1440, 810), interpolation=cv2.INTER_LANCZOS4)
                    im = cv2.convertScaleAbs(im, alpha=1.06, beta=4)  # light grade
                    bgra = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
                    arts[pr] = cairo.ImageSurface.create_for_data(bytearray(bgra.tobytes()), cairo.FORMAT_RGB24, 1440, 810, 1440 * 4)
        log_n = sum(1 for e in tl if e["sc"].get("art")); print(f"aiart {len(arts)} images for {log_n} art scenes", flush=True)

    def scene_frame(cr, e, tt):
        sc = e["sc"]; lt = tt - e["t0"]; u = lt / max(.01, e["dur"]); kind = sc.get("kind", "scene")
        if kind in ("scene", "title", "outro", "quote"):
            # retention: a new camera framing every ~4 s inside a long scene (like the owner's reference documentary)
            SHOTS = [((1.0, 1.1), 0, 0), ((1.35, 1.5), -180, -40), ((1.15, 1.2), 160, 0), ((1.5, 1.6), 140, -60), ((1.05, 1.18), -120, 20)]
            si = int(lt // 4) if kind == "scene" and e["dur"] > 6 else 0
            (z0, z1), sx0, sy0 = SHOTS[(si + hash(sc.get("say", "")) % 3 * (si > 0)) % len(SHOTS)] if si else (sc.get("zoom", (1.0, 1.12)), 0, 0)
            uu = ((lt - si * 4) / 4) if si or (kind == "scene" and e["dur"] > 6) else u
            z = z0 + (z1 - z0) * ease(min(1, uu)); px = sc.get("pan", 0) * (u - .5) + sx0 * (1 - .3 * uu)
            cr.save(); cr.translate(640, 360); cr.scale(z, z); cr.translate(-640 - px, -360 - sy0)
            art = arts.get(sc.get("art"))
            vd = vids.get(sc.get("art"))
            if vd is not None:  # own video clip: next frame (loops), like a moving camera shot
                ok, fr = vd["cap"].read()
                if not ok: vd["cap"].release(); vd["cap"] = cv2.VideoCapture(vd["path"]); ok, fr = vd["cap"].read()
                if ok:
                    fr = cv2.convertScaleAbs(cv2.resize(fr, (1440, 810)), alpha=1.05, beta=3)
                    vd["surf"] = cairo.ImageSurface.create_for_data(bytearray(cv2.cvtColor(fr, cv2.COLOR_BGR2BGRA).tobytes()), cairo.FORMAT_RGB24, 1440, 810, 1440 * 4)
                art = vd.get("surf")
            if art is not None:
                cr.save(); cr.translate(640 - 720, 360 - 405); cr.set_source_surface(art, 0, 0); cr.paint(); cr.restore()
            else:
                set_draw(cr, sc.get("set", "temple"), tt, px)
            for f in ([] if art is not None else sc.get("figures", [])):
                figure(cr, f[1], f[2] if len(f) > 2 else 600, f[3] if len(f) > 3 else 1.0, f[0], f[4] if len(f) > 4 else 1, tt)
            cr.restore()
            for k in range(14):  # floating petals / embers
                q = (tt * .08 + k / 14) % 1; x = (k * 97 + math.sin(tt + k) * 40) % W; y = q * (H + 80) - 40
                cr.set_source_rgba(1, .55 + .3 * (k % 2), .3, .55); ellipse(cr, x, y, 7, 4); cr.fill()
            if art is not None:  # cinematic light: slow god-rays + warm grade
                cr.save(); cr.translate(250 + 80 * math.sin(tt * .2), -80)
                for k in range(6):
                    a = -.9 + k * .32 + .05 * math.sin(tt * .5 + k); cr.move_to(0, 0); cr.arc(0, 0, 1300, a, a + .06); cr.close_path()
                    cr.set_source_rgba(1, .9, .65, .05 + .03 * math.sin(tt + k)); cr.fill()
                cr.restore(); cr.set_source_rgba(1, .75, .45, .07); cr.paint()
            if sc.get("symbol") and art is None:
                sx = 1010 if sc.get("set", "temple") in ("temple", "night", "dusk", "town", "palace", "palace_night", "ashram") else 640
                symbol(cr, sc["symbol"], sx, 300 if sx == 640 else 330, (.9 if sx == 640 else .75) + .05 * math.sin(tt * 2), tt)
        if kind in ("card", "route"):
            g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, .35, .08, .05); g.add_color_stop_rgb(1, .65, .25, .05); cr.set_source(g); cr.paint()
            cr.set_source_rgba(1, .85, .5, .08)
            for k in range(10): cr.arc(640, 360, 120 + k * 70, 0, 6.3); cr.set_line_width(2); cr.stroke()
            rrect(cr, 60, 40, 1160, 600, 30); cr.set_source_rgba(1, .97, .9, .95); cr.fill_preserve(); cr.set_source_rgb(*GOLD); cr.set_line_width(6); cr.stroke()
            ts = subs.setdefault(("ct", sc["title"]), text_surface(sc["title"], 56, (150, 30, 10), 0, (0, 0, 0), maxw=1000))
            cr.set_source_surface(ts, 640 - ts.get_width() / 2, 62); cr.paint_with_alpha(ease(lt / .3))
            items = sc.get("items", [])
            for i, it in enumerate(items):
                a = ease((lt - .3 - i * .35) / .4)
                if a <= 0: continue
                y = 160 + i * (440 / max(1, len(items)))
                icon(cr, it[0], 140, y + 22, .9 + .1 * pop((lt - .3 - i * .35) / .4))
                its = subs.setdefault(("ci", it[1]), text_surface(it[1], 34 if len(items) > 5 else 38, (40, 25, 20), 0, (0, 0, 0), "Mukta-Bold.ttf", maxw=960))
                cr.set_source_surface(its, 190, y); cr.paint_with_alpha(a)
        if kind == "title":
            cr.set_source_rgba(0, 0, 0, .35); cr.paint()
            ts = subs.setdefault(("tt", sc["title"]), text_surface(sc["title"], 92, (255, 215, 90), 9, (90, 20, 10), "RozhaOne-Regular.ttf", maxw=1100))
            s = pop(lt / .6); cr.save(); cr.translate(640, 300); cr.scale(s, s); cr.set_source_surface(ts, -ts.get_width() / 2, -ts.get_height() / 2); cr.paint(); cr.restore()
            if sc.get("sub"):
                ss = subs.setdefault(("ts", sc["sub"]), text_surface(sc["sub"], 46, (255, 255, 255), 6, (60, 20, 10), maxw=1100))
                cr.set_source_surface(ss, 640 - ss.get_width() / 2, 300 + ts.get_height() / 2 + 20); cr.paint_with_alpha(ease((lt - .6) / .5))
        if kind == "quote":
            rrect(cr, 120, 150, 1040, 300, 24); cr.set_source_rgba(.25, .05, .02, .72); cr.fill()
            qs = subs.setdefault(("q", sc["shloka"]), text_surface(sc["shloka"], 50, (255, 220, 120), 4, (60, 10, 0), "RozhaOne-Regular.ttf", maxw=980))
            cr.set_source_surface(qs, 640 - qs.get_width() / 2, 300 - qs.get_height() / 2); cr.paint_with_alpha(ease(lt / .5))
        cut = min(lt, (lt % 6) if (kind == "scene" and e["dur"] > 9 and lt > 6) else lt)
        if cut < .22:  # soft golden flash on every cut
            cr.set_source_rgba(1, .92, .7, .55 * (1 - cut / .22)); cr.paint()
        if sc.get("say") and kind not in ("title", "card", "route"):
            ss = subs.setdefault(("say", sc["say"]), text_surface(sc["say"], 32, (255, 255, 255), 5, (20, 10, 5), maxw=1180))
            yy = H - 20 - ss.get_height(); cr.set_source_rgba(0, 0, 0, .35); rrect(cr, 640 - ss.get_width() / 2 - 12, yy - 6, ss.get_width() + 24, ss.get_height() + 12, 14); cr.fill()
            cr.set_source_surface(ss, 640 - ss.get_width() / 2, yy); cr.paint()
        if series:
            bs = subs.setdefault("series", text_surface(series, 26, (255, 230, 150), 4, (60, 20, 10)))
            cr.set_source_surface(bs, 20, 12); cr.paint_with_alpha(.9)
        bb = subs.setdefault("brand", text_surface(ep.CHANNEL, 26, (255, 255, 255), 4, (30, 20, 10)))
        cr.set_source_surface(bb, W - bb.get_width() - 16, 12); cr.paint_with_alpha(.85)
        g = cairo.RadialGradient(640, 360, 260, 640, 360, 820); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, .4); cr.set_source(g); cr.paint()

    def at(tt): return next((x for x in tl if x["t0"] <= tt < x["t0"] + x["dur"]), tl[-1])
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(surf)
    if stills:
        for k, tt in enumerate(np.linspace(.5, total - .5, 12)):
            scene_frame(cr, at(tt), tt); surf.flush(); cv2.imwrite(f"{out}/still_{k:02d}.jpg", np.ndarray((H, W, 4), np.uint8, surf.get_data())[..., :3])
        return total

    def enc(path, w, h, wav, up=None, crf="18", ab="256k"):
        wav = master(wav)
        vf = ["-vf", f"scale={up[0]}:{up[1]}:flags=lanczos,unsharp=5:5:0.55"] if up else []
        return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-i", wav, *vf, "-c:v", "libx264",
                                 "-preset", "veryfast", "-crf", str(crf), "-x264-params", "rc-lookahead=10", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", ab, "-ar", "48000", "-shortest", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    global FPS
    FPS = 30 if total <= 25 * 60 else 24  # smooth 30 fps; very long films stay at 24 so the 5.5 h render limit holds
    is_julie_bhakti = "julie" in str(getattr(ep, "CHANNEL", "")).lower() and "bhakti" in str(getattr(ep, "CHANNEL", "")).lower()
    want_4k = is_julie_bhakti or os.environ.get("GF_4K", "0") == "1"
    out_res = (3840, 2160) if want_4k else (1920, 1080)
    p = enc(f"{out}/video.mp4", W, H, f"{out}/mix.wav", up=out_res, crf="18" if want_4k else "20", ab="256k" if want_4k else "192k")
    for f in range(int(total * FPS)):
        tt = f / FPS; scene_frame(cr, at(tt), tt); surf.flush(); p.stdin.write(bytes(surf.get_data()))
    p.stdin.close(); p.wait()
    # Short: first ~55 s, 16:9 picture framed in a vertical devotional layout (Full HD 1080x1920)
    s1 = min(total, getattr(ep, "SHORT_LEN", 55)); sf.write(f"{out}/_s.wav", mix[:int(s1 * SR)], SR)
    vs = cairo.ImageSurface(cairo.FORMAT_RGB24, 720, 1280); vc = cairo.Context(vs)
    head = text_surface(getattr(ep, "SHORT_HEAD", ep.TITLE.split("|")[0]), 54, (255, 220, 120), 6, (90, 20, 10), "RozhaOne-Regular.ttf", maxw=660)
    p = enc(f"{out}/short.mp4", 720, 1280, f"{out}/_s.wav", up=(1080, 1920) if want_4k else None, crf="19")
    for f in range(int(s1 * FPS)):
        tt = f / FPS; scene_frame(cr, at(tt), tt); surf.flush()
        g = cairo.LinearGradient(0, 0, 0, 1280); g.add_color_stop_rgb(0, .3, .05, .03); g.add_color_stop_rgb(1, .6, .22, .04); vc.set_source(g); vc.paint()
        vc.save(); vc.translate(0, 380); vc.scale(720 / W * 1.25, 720 / W * 1.25); vc.translate(-W * .1, 0); vc.set_source_surface(surf, 0, 0); vc.paint(); vc.restore()
        vc.set_source_surface(head, 360 - head.get_width() / 2, 120); vc.paint()
        cta = _S.setdefault("cta", text_surface("पूरा एपिसोड चैनल पर 🙏", 40, (255, 255, 255), 5, (60, 20, 10)))
        vc.set_source_surface(cta, 360 - cta.get_width() / 2, 1120); vc.paint()
        vs.flush(); p.stdin.write(bytes(vs.get_data()))
    p.stdin.close(); p.wait()
    # thumbnail: for @JulieBhakti use high-CTR Julie ji portrait + story-related devotional artwork
    th = ep.THUMB; tart = th.get("art") or next((e["sc"]["art"] for e in tl if e["sc"].get("art") in arts), None)
    scene_frame(cr, dict(t0=0, dur=4, sc=dict(kind="scene", set=th.get("set", "temple"), art=tart, symbol=th.get("symbol"), figures=th.get("figures", []))), 2.0)
    surf.flush()
    bg_frame = np.ndarray((H, W, 4), np.uint8, surf.get_data())[..., :3].copy()
    used_julie_thumb = False
    if is_julie_bhakti:
        try:
            import julie_thumb
            julie_thumb.compose_julie_thumbnail(
                bg_frame,
                headline=th.get("text") or ep.TITLE.split("|")[0].strip(),
                subtitle=th.get("sub") or ep.CHANNEL,
                channel_badge="@JulieBhakti  •  4K BHAKTI",
                out_path=f"{out}/thumbnail.jpg",
            )
            used_julie_thumb = True
        except Exception as e:
            print("julie_thumb fallback:", e)
    if not used_julie_thumb:
        cr.set_source_rgba(0, 0, 0, .35); cr.paint()
        ts = text_surface(th["text"], 110, (255, 220, 90), 12, (110, 15, 5), "RozhaOne-Regular.ttf", maxw=1150); cr.set_source_surface(ts, 640 - ts.get_width() / 2, 40); cr.paint()
        if th.get("sub"):
            ss = text_surface(th["sub"], 64, (255, 255, 255), 9, (140, 20, 10), maxw=1100); cr.set_source_surface(ss, 640 - ss.get_width() / 2, H - ss.get_height() - 40); cr.paint()
        surf.flush(); cv2.imwrite(f"{out}/thumbnail.jpg", np.ndarray((H, W, 4), np.uint8, surf.get_data())[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 92])
    for fn in ("mix.wav", "_s.wav"):
        try: os.remove(f"{out}/{fn}")
        except FileNotFoundError: pass
    return total


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
    ep = importlib.import_module(os.path.basename(sys.argv[1]).replace(".py", ""))
    args = [a for a in sys.argv[3:] if not a.startswith("--")]
    if args: ep.CHANNEL = args[0]
    total = None
    try:
        import film
        fp = film.from_episode(ep)
        if "--stills" not in sys.argv and film.wanted(fp): total = film.build(fp, sys.argv[2])
    except Exception as e: print("film engine failed, old renderer takes over:", repr(e)[:300], flush=True); total = None
    is_film = total is not None
    if not is_film: total = build(ep, sys.argv[2], "--stills" in sys.argv)
    if "--stills" not in sys.argv:
        meta = {"id": os.path.basename(sys.argv[2].rstrip("/")), "kind": "show", "show": "katha", "episode": os.path.basename(sys.argv[1]),
                "title": ep.TITLE[:100], "desc": ep.DESC + f"\n\n{ep.CHANNEL} की भक्ति श्रृंखला। आवाज़ AI से बनी है; चित्र और संगीत हमारे अपने हैं।",
                "tags": ep.TAGS + [ep.CHANNEL], "short_title": getattr(ep, "SHORT_TITLE", ep.TITLE.split("|")[0].strip() + " #Shorts")[:100],
                "short_desc": ep.DESC.split("\n")[0][:200] + "\nपूरा एपिसोड चैनल पर।\n#Shorts #Bhakti", "short_tags": ep.TAGS,
                "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"}, "ai": True, "film": is_film, "duration": round(total, 1),
                "made_at": datetime.datetime.now(IST).isoformat(timespec="minutes"), "note": "AI voice: 'Altered or synthetic content' = Yes."}
        json.dump(meta, open(f"{sys.argv[2]}/meta.json", "w"), ensure_ascii=False, indent=1)
    print("total", total)

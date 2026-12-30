"""GLOBAL FUNN Toons: 2D cartoon episode engine (CPU, free, original characters).
Vector characters drawn with cairo (outlines, cel shading, blinking, eyebrows, lip-flap from the voice, arm gestures,
walk bob, squash), cinematic camera (pan / zoom / shake per shot), parallax sets, VFX (speed lines, smoke puffs,
impact bursts, sparkles, anger steam, idea bulb, sweat), synthesized SFX and original background music.
python toon.py <episode_module> <out_dir> [--stills]   -> out_dir/{video.mp4, short.mp4, thumbnail.jpg}"""
import os, sys, math, importlib, subprocess, json
import numpy as np, cv2, soundfile as sf
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont

APP = os.environ.get("GF_APP", os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, APP)
FD = APP + "/fonts/"; SR = 24000; W, H = 1280, 720; FPS = 24
MODELS = os.environ.get("GF_MODELS", "/data/models")
INK = (0.17, 0.10, 0.08)


def hexc(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def shade(c, k=.78): return tuple(max(0, x * k) for x in c)
def ease(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)
def pop(t): t = min(1, max(0, t)); return max(.02, 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2)


# ---------------- cast (original characters) ----------------
CAST = {
    "golu": dict(name="गोलू", skin="#f2b98a", shirt="#ff8a1f", pants="#3b5ba8", hair="#22160f", fat=1.35, ht=1.0, hairstyle="puff",
                 voice="hm_omega", pitch=.9, speed=.98),
    "tinku": dict(name="टिंकू", skin="#e9ad7e", shirt="#2fb3e0", pants="#45464f", hair="#1b120c", fat=.8, ht=1.05, hairstyle="spike",
                  glasses=True, voice="hm_psi", pitch=1.12, speed=1.05),
    "mausi": dict(name="कमला मौसी", skin="#e7a77a", shirt="#d81b60", pants="#d81b60", hair="#120c0a", fat=1.2, ht=.98, hairstyle="bun",
                  saree="#ffc107", bindi=True, voice="hf_beta", pitch=1.0, speed=1.0),
    "chacha": dict(name="जुगाड़ू चाचा", skin="#d9976a", shirt="#f5f0e1", pants="#f5f0e1", hair="#9a9a9a", fat=1.1, ht=1.08, hairstyle="bald",
                   moustache=True, gamchha="#c62828", voice="hm_omega", pitch=.95, speed=1.0),
    # Pappu-Pinki: husband-wife comedy (original characters)
    "pappu": dict(name="पप्पू", skin="#e3a476", shirt="#5c6bc0", pants="#2e2f38", hair="#1a110b", fat=1.05, ht=1.04, hairstyle="spike",
                  moustache=True, voice="hm_psi", pitch=1.0, speed=1.02),
    "pinki": dict(name="पिंकी", skin="#f0b48c", shirt="#8e24aa", pants="#8e24aa", hair="#140d0a", fat=.95, ht=.97, hairstyle="bun",
                  saree="#ff5c8a", bindi=True, voice="hf_alpha", pitch=1.05, speed=1.03),
    "saasu": dict(name="सासू माँ", skin="#dda07a", shirt="#ffffff", pants="#ffffff", hair="#b8b8b8", fat=1.15, ht=.95, hairstyle="bun",
                  saree="#2e7d32", bindi=True, glasses=True, voice="hf_beta", pitch=.92, speed=.97),
}


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()


def fill_ink(cr, col, lw=6):
    cr.set_source_rgb(*col); cr.fill_preserve(); cr.set_source_rgb(*INK); cr.set_line_width(lw); cr.stroke()


def ellipse(cr, cx, cy, rx, ry):
    cr.save(); cr.translate(cx, cy); cr.scale(rx, ry); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore()


def draw_char(cr, c, st):
    """feet at (0,0); facing +1 right / -1 left. st: talk, expr, blink, arms (l,r) deg, bob, squash, look"""
    f = st.get("face", 1); fat = c["fat"]; ht = c["ht"]; t = st.get("t", 0)
    sq = st.get("squash", 0); bob = st.get("bob", 0)
    cr.save(); cr.scale(1 + sq * .15, (1 - sq * .15) * ht)
    # shadow
    cr.set_source_rgba(0, 0, 0, .22); ellipse(cr, 0, 0, 70 * fat, 14); cr.fill()
    cr.translate(0, -bob * 10)
    skin, shirt, pants = hexc(c["skin"]), hexc(c["shirt"]), hexc(c["pants"])
    walk = st.get("walk", 0)
    # legs
    for i, s in enumerate((-1, 1)):
        lx = s * 24 * fat; sw = math.sin(walk * 9 + i * math.pi) * 14 * (1 if walk else 0)
        cr.save(); cr.translate(lx, -70)
        rrect(cr, -17 + sw * .3, 0, 34, 64, 14); fill_ink(cr, pants, 5)
        ellipse(cr, sw * .3 + f * 10, 66, 28, 13); fill_ink(cr, hexc("#5a3a22"), 5)
        cr.restore()
    # body
    bw, bh = 82 * fat, 105
    if c.get("saree"):
        cr.move_to(-bw * 1.05, -60); cr.curve_to(-bw * 1.1, -150, -bw * .8, -205, 0, -210); cr.curve_to(bw * .8, -205, bw * 1.1, -150, bw * 1.05, -60)
        cr.line_to(bw * .9, 0); cr.line_to(-bw * .9, 0); cr.close_path(); fill_ink(cr, hexc(c["saree"]))
        cr.save(); cr.move_to(-bw * .2, -205); cr.line_to(bw * .55, -205); cr.line_to(bw * .9, -40); cr.line_to(bw * .4, -40); cr.close_path()
        fill_ink(cr, shirt, 5); cr.restore()
    else:
        ellipse(cr, 0, -128, bw, bh); fill_ink(cr, shirt)
        cr.save(); ellipse(cr, 0, -128, bw, bh); cr.clip(); cr.set_source_rgba(0, 0, 0, .12); ellipse(cr, f * bw * .55, -110, bw * .7, bh * 1.1); cr.fill(); cr.restore()
        if fat > 1.1:  # kurta buttons
            for k in range(3): cr.set_source_rgb(*INK); cr.arc(0, -200 + k * 26, 4, 0, 6.3); cr.fill()
    if c.get("gamchha"):
        cr.set_source_rgb(*hexc(c["gamchha"])); cr.set_line_width(16); cr.move_to(-bw * .7, -215); cr.curve_to(-bw * .2, -170, bw * .2, -170, bw * .7, -215); cr.stroke()
    # arms
    al, ar = st.get("arms", (12, 12)); hand = (0, 0)
    for s, ang in ((-1, al), (1, ar)):
        cr.save(); cr.translate(s * bw * .86, -200); cr.rotate(math.radians(-s * ang))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgb(*INK); cr.set_line_width(36); cr.move_to(0, 0); cr.line_to(s * 8, 86); cr.stroke()
        cr.set_source_rgb(*(hexc(c["saree"]) if c.get("saree") else shirt)); cr.set_line_width(26); cr.move_to(0, 0); cr.line_to(s * 8, 86); cr.stroke()
        cr.arc(s * 8, 96, 17, 0, 6.3); fill_ink(cr, skin, 5)
        if st.get("hold") and s == f: hand = cr.user_to_device(s * 8, 100)
        cr.restore()

    # head
    hr = 92; hy = -232 - hr * .78
    cr.save(); cr.translate(st.get("lean", 0) * f * 10, hy)
    if c["hairstyle"] == "bun":
        cr.arc(-f * 62, -62, 34, 0, 6.3); fill_ink(cr, hexc(c["hair"]))
    for s in (-1, 1):
        ellipse(cr, s * hr * .98, 8, 16, 22); fill_ink(cr, skin, 5)
    cr.arc(0, 0, hr, 0, 2 * math.pi); fill_ink(cr, skin)
    cr.save(); cr.arc(0, 0, hr, 0, 6.3); cr.clip(); cr.set_source_rgba(.6, .25, .1, .13); cr.arc(f * 60, 20, hr * .9, 0, 6.3); cr.fill(); cr.restore()
    hair = hexc(c["hair"])
    if c["hairstyle"] == "puff":
        for dx, dy, r in ((-55, -62, 40), (-10, -82, 44), (40, -70, 40), (70, -40, 28), (-80, -28, 26)): cr.arc(dx, dy, r, 0, 6.3); cr.set_source_rgb(*hair); cr.fill()
    elif c["hairstyle"] == "spike":
        cr.move_to(-hr, -20)
        for k in range(7): cr.line_to(-hr + k * hr / 3 + hr / 6, -hr - 22 + (k % 2) * 30)
        cr.line_to(hr, -20); cr.curve_to(hr * .6, -hr * .6, -hr * .6, -hr * .6, -hr, -20); cr.set_source_rgb(*hair); cr.fill()
    elif c["hairstyle"] == "bun":
        cr.arc(0, -10, hr * 1.02, math.pi * 1.05, math.pi * 1.95); cr.close_path(); cr.set_source_rgb(*hair); cr.fill()
    elif c["hairstyle"] == "bald":
        for s in (-1, 1): ellipse(cr, s * hr * .85, -10, 18, 30); cr.set_source_rgb(*hair); cr.fill()
        cr.set_source_rgba(1, 1, 1, .45); ellipse(cr, -20, -62, 22, 10); cr.fill()
    # face
    ex = st.get("expr", "neutral"); look = st.get("look", f)
    blink = st.get("blink", 0)
    for s in (-1, 1):
        x = s * 32 + look * 6
        if ex in ("laugh", "happy") and blink < .5:
            cr.set_source_rgb(*INK); cr.set_line_width(6); cr.arc(x, 2, 15, math.pi * 1.1, math.pi * 1.9); cr.stroke()
        else:
            ry = 22 * (1 - blink) + 1.5 if ex != "shock" else 27 * (1 - blink) + 1.5
            ellipse(cr, x, -2, 17 if ex != "shock" else 20, ry); fill_ink(cr, (1, 1, 1), 4)
            if blink < .6:
                cr.set_source_rgb(*INK); cr.arc(x + look * 6, 2, 8 if ex != "shock" else 6, 0, 6.3); cr.fill()
                cr.set_source_rgb(1, 1, 1); cr.arc(x + look * 6 + 3, -2, 2.6, 0, 6.3); cr.fill()
        brow = {"angry": -22 * s, "sad": 16 * s, "shock": -4 * s, "worry": 14 * s}.get(ex, 0)
        by = -36 - (10 if ex == "shock" else 0)
        cr.save(); cr.translate(x, by); cr.rotate(math.radians(brow)); cr.set_source_rgb(*INK); cr.set_line_width(7)
        cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.move_to(-14, 0); cr.line_to(14, 0); cr.stroke(); cr.restore()
    if c.get("glasses"):
        cr.set_source_rgb(*INK); cr.set_line_width(5)
        for s in (-1, 1): cr.arc(s * 32 + look * 6, -2, 26, 0, 6.3); cr.stroke()
        cr.move_to(-6 + look * 6, -4); cr.line_to(6 + look * 6, -4); cr.stroke()
    cr.set_source_rgba(1, .35, .35, .35)
    for s in (-1, 1): ellipse(cr, s * 55, 28, 15, 9); cr.fill()
    cr.set_source_rgb(*shade(skin, .72)); cr.set_line_width(5); cr.arc(look * 10, 18, 10, .2, 2.6); cr.stroke()
    if c.get("bindi"): cr.set_source_rgb(.85, .05, .1); cr.arc(0, -40, 6, 0, 6.3); cr.fill()
    if c.get("moustache"):
        cr.set_source_rgb(*hexc(c["hair"]))
        for s in (-1, 1): ellipse(cr, s * 22, 38, 26, 10); cr.fill()
    talk = st.get("talk", 0); my = 52
    if ex == "laugh":
        cr.move_to(-34, my - 8); cr.curve_to(-30, my + 36, 30, my + 36, 34, my - 8); cr.close_path(); fill_ink(cr, (.35, .05, .08), 5)
        cr.set_source_rgb(1, .45, .5); ellipse(cr, 0, my + 16, 16, 8); cr.fill()
    elif talk > .08 or ex == "shock":
        o = max(talk, .7 if ex == "shock" else 0)
        ellipse(cr, 0, my + 2, 16 + 6 * o, 5 + 20 * o); fill_ink(cr, (.35, .05, .08), 5)
        cr.set_source_rgb(1, .45, .5); ellipse(cr, 0, my + 8 + 8 * o, 9, 4 + 4 * o); cr.fill()
    else:
        cr.set_source_rgb(*INK); cr.set_line_width(6); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        if ex in ("sad", "worry", "angry"): cr.arc_negative(0, my + 18, 18, -.4, -2.7)
        else: cr.arc(0, my - 12, 22, .45, 2.7)
        cr.stroke()
    if st.get("chutney"):
        cr.set_source_rgb(.2, .7, .2); ellipse(cr, 26, my + 4, 12, 7); cr.fill()
    cr.restore()
    if st.get("hold"):
        hx, hy = cr.device_to_user(*hand); cr.save(); cr.translate(hx, hy - 10); draw_prop(cr, st["hold"]); cr.restore()
    cr.restore()


def draw_prop(cr, p):
    if p == "samosa_plate":
        ellipse(cr, 0, 0, 70, 18); fill_ink(cr, (.92, .92, .95), 5)
        for k, (dx, dy) in enumerate(((-34, -16), (0, -24), (34, -16), (-16, -38), (18, -40))):
            cr.move_to(dx - 20, dy + 12); cr.line_to(dx + 20, dy + 12); cr.line_to(dx, dy - 20); cr.close_path(); fill_ink(cr, hexc("#e0a03a"), 4)
    elif p == "samosa":
        cr.move_to(-22, 12); cr.line_to(22, 12); cr.line_to(0, -24); cr.close_path(); fill_ink(cr, hexc("#e0a03a"), 4)
    elif p == "phone":
        rrect(cr, -22, -40, 44, 80, 8); fill_ink(cr, (.15, .15, .2), 4); rrect(cr, -16, -32, 32, 60, 4); cr.set_source_rgb(.4, .8, 1); cr.fill()
    elif p == "laddoo":
        for dx, dy in ((-18, 0), (18, 0), (0, -26)): cr.arc(dx, dy, 18, 0, 6.3); fill_ink(cr, hexc("#ffb300"), 4)
    elif p == "book":
        cr.save(); cr.rotate(-.2); rrect(cr, -40, -30, 80, 60, 6); fill_ink(cr, hexc("#43a047"), 5)
        cr.set_source_rgb(1, 1, 1); cr.rectangle(-30, -20, 60, 8); cr.fill(); cr.restore()
    elif p == "umbrella":
        cr.set_source_rgb(*INK); cr.set_line_width(6); cr.move_to(0, 20); cr.line_to(0, -120); cr.stroke()
        cr.move_to(-90, -110); cr.curve_to(-80, -190, 80, -190, 90, -110); cr.close_path(); fill_ink(cr, hexc("#1e88e5"), 5)
        cr.set_source_rgb(1, 1, 1)
        for dx in (-40, 10, 45): cr.arc(dx, -140, 9, 0, 6.3); cr.fill()
    elif p == "belan":
        cr.save(); cr.rotate(-.5); rrect(cr, -70, -12, 140, 24, 12); fill_ink(cr, hexc("#c58b4f"), 5)
        for s in (-1, 1): rrect(cr, s * 70 - (22 if s > 0 else -0), -7, 22, 14, 6); fill_ink(cr, hexc("#8d5a2b"), 4)
        cr.restore()


# ---------------- sets ----------------
def set_village(cr, camx, t):
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .42, .74, .98); g.add_color_stop_rgb(1, .86, .95, 1); cr.set_source(g); cr.paint()
    cr.set_source_rgba(1, .93, .5, 1); cr.arc(1050 - camx * .05, 110, 52, 0, 6.3); cr.fill()
    cr.set_source_rgba(1, .95, .6, .25); cr.arc(1050 - camx * .05, 110, 90, 0, 6.3); cr.fill()
    for k, (x, y, s) in enumerate(((150, 90, 1), (520, 140, .8), (880, 70, 1.1), (1300, 120, .9))):
        xx = (x + t * 12 - camx * .1) % 1600 - 160; cr.set_source_rgb(1, 1, 1)
        for dx, dy, r in ((0, 0, 34), (36, -12, 40), (74, 0, 32), (36, 12, 30)): cr.arc(xx + dx * s, y + dy * s, r * s, 0, 6.3); cr.fill()
    cr.save(); cr.translate(-camx * .25, 0)
    cr.move_to(-200, 430)
    for k in range(12): cr.curve_to(k * 160 - 120, 330 + (k % 3) * 25, k * 160 - 40, 330 + (k % 2) * 30, k * 160 + 40, 420)
    cr.line_to(2000, 720); cr.line_to(-200, 720); cr.close_path(); cr.set_source_rgb(.55, .78, .52); cr.fill(); cr.restore()
    cr.save(); cr.translate(-camx * .6, 0)
    for k, (x, col, roof) in enumerate(((60, "#f6c453", "#c0392b"), (330, "#9fd3f0", "#8e44ad"), (930, "#f4a6b8", "#d35400"), (1210, "#c8e6a0", "#c0392b"))):
        rrect(cr, x, 330, 220, 170, 8); fill_ink(cr, hexc(col), 5)
        cr.move_to(x - 20, 335); cr.line_to(x + 110, 255); cr.line_to(x + 240, 335); cr.close_path(); fill_ink(cr, hexc(roof), 5)
        rrect(cr, x + 85, 410, 50, 90, 6); fill_ink(cr, hexc("#7b4a2a"), 4)
        rrect(cr, x + 22, 370, 44, 40, 4); fill_ink(cr, hexc("#fff3c4"), 4)
    # chai stall
    x = 620; rrect(cr, x, 380, 230, 120, 6); fill_ink(cr, hexc("#a0522d"), 5)
    cr.move_to(x - 25, 385); cr.line_to(x + 255, 385); cr.line_to(x + 225, 325); cr.line_to(x + 5, 325); cr.close_path()
    cr.set_source_rgb(*hexc("#e53935")); cr.fill_preserve(); cr.set_source_rgb(*INK); cr.set_line_width(5); cr.stroke()
    cr.restore()
    # peepal tree (fore-mid)
    cr.save(); cr.translate(-camx * .85, 0)
    rrect(cr, 1500, 300, 46, 230, 14); fill_ink(cr, hexc("#6d4c2f"), 5)
    for dx, dy, r in ((-60, -10, 90), (40, -50, 100), (110, 0, 80), (20, 40, 85)): cr.arc(1523 + dx, 280 + dy, r, 0, 6.3); cr.set_source_rgb(.27, .62, .3); cr.fill()
    cr.restore()
    g = cairo.LinearGradient(0, 500, 0, 720); g.add_color_stop_rgb(0, .86, .7, .45); g.add_color_stop_rgb(1, .74, .56, .33); cr.set_source(g); cr.rectangle(-500, 500, 3000, 300); cr.fill()
    cr.set_source_rgba(1, 1, 1, .15)
    for k in range(18): cr.arc((k * 137 - camx) % 1700 - 200, 560 + (k * 53) % 140, 6, 0, 6.3); cr.fill()


def set_home(cr, camx, t):
    cr.set_source_rgb(*hexc("#ffe0b2")); cr.paint()
    cr.set_source_rgba(1, 1, 1, .25)
    for k in range(0, 1800, 90): cr.rectangle(k - camx * .9, 0, 40, 520); cr.fill()
    cr.save(); cr.translate(-camx * .9, 0)
    rrect(cr, 180, 110, 260, 210, 10); fill_ink(cr, hexc("#b3e5fc"), 7)
    cr.set_source_rgb(*INK); cr.set_line_width(6); cr.move_to(310, 110); cr.line_to(310, 320); cr.move_to(180, 215); cr.line_to(440, 215); cr.stroke()
    rrect(cr, 760, 140, 150, 110, 6); fill_ink(cr, hexc("#ffcc80"), 6); cr.set_source_rgb(*hexc("#e65100")); cr.arc(835, 195, 30, 0, 6.3); cr.fill()
    rrect(cr, 980, 330, 260, 150, 30); fill_ink(cr, hexc("#8e24aa"), 6)  # sofa
    rrect(cr, 960, 400, 300, 90, 30); fill_ink(cr, hexc("#7b1fa2"), 6)
    rrect(cr, 560, 400, 240, 24, 8); fill_ink(cr, hexc("#8d6e63"), 5)  # table
    for s in (580, 760): rrect(cr, s, 420, 20, 90, 6); fill_ink(cr, hexc("#6d4c41"), 4)
    cr.restore()
    cr.set_source_rgb(*hexc("#d7a86e")); cr.rectangle(-200, 500, 3000, 300); cr.fill()
    cr.set_source_rgba(0, 0, 0, .08)
    for k in range(0, 2400, 120): cr.rectangle(k - camx, 500, 4, 300); cr.fill()


SETS = {"village": set_village, "home": set_home}


# ---------------- vfx ----------------
def vfx(cr, kind, x, y, lt, scale=1.0, txt=None, txtimg=None):
    if kind == "speed":
        cr.set_source_rgba(1, 1, 1, .8 * max(0, 1 - lt))
        for k in range(26):
            a = k * 2 * math.pi / 26 + lt; r0 = 260 + (k % 3) * 40
            cr.set_line_width(4 + k % 3 * 3); cr.move_to(x + math.cos(a) * r0, y + math.sin(a) * r0); cr.line_to(x + math.cos(a) * 900, y + math.sin(a) * 900); cr.stroke()
    elif kind == "smoke":
        for k in range(7):
            a = k * .9; r = (30 + 60 * ease(lt / .6)) * scale; d = 70 * ease(lt / .6) * scale
            cr.set_source_rgba(.95, .95, .95, max(0, .9 - lt * 1.1)); cr.arc(x + math.cos(a) * d, y + math.sin(a) * d * .5, r, 0, 6.3); cr.fill()
    elif kind == "burst":
        s = pop(lt / .3) * scale; cr.save(); cr.translate(x, y); cr.rotate(-.08); cr.scale(s, s)
        cr.move_to(150, 0)
        for k in range(1, 25): r = 150 if k % 2 == 0 else 95; a = k * math.pi / 12; cr.line_to(math.cos(a) * r * 1.5, math.sin(a) * r)
        cr.close_path(); fill_ink(cr, (1, .86, .1), 8)
        if txtimg is not None:
            cr.set_source_surface(txtimg, -txtimg.get_width() / 2, -txtimg.get_height() / 2); cr.paint()
        cr.restore()
    elif kind == "sparkle":
        for k in range(6):
            a = k + lt * 3; r = 80 + 30 * math.sin(lt * 5 + k); s = 10 + 8 * abs(math.sin(lt * 6 + k))
            cx, cy = x + math.cos(a) * r, y + math.sin(a) * r * .7; cr.set_source_rgb(1, .95, .4)
            cr.move_to(cx, cy - s); cr.line_to(cx + s * .3, cy - s * .3); cr.line_to(cx + s, cy); cr.line_to(cx + s * .3, cy + s * .3)
            cr.line_to(cx, cy + s); cr.line_to(cx - s * .3, cy + s * .3); cr.line_to(cx - s, cy); cr.line_to(cx - s * .3, cy - s * .3); cr.close_path(); cr.fill()
    elif kind == "steam":
        for k in range(3):
            q = (lt * 1.4 + k / 3) % 1; cr.set_source_rgba(1, 1, 1, .9 * (1 - q))
            for s in (-1, 1): cr.arc(x + s * (70 + 30 * q), y - 40 - q * 90, 18 + q * 22, 0, 6.3); cr.fill()
    elif kind == "bulb":
        s = pop(lt / .3); cr.save(); cr.translate(x, y - 10 * math.sin(lt * 4)); cr.scale(s, s)
        cr.set_source_rgba(1, .95, .4, .35); cr.arc(0, 0, 70, 0, 6.3); cr.fill()
        cr.arc(0, 0, 36, 0, 6.3); fill_ink(cr, (1, .93, .35), 6); rrect(cr, -16, 30, 32, 26, 6); fill_ink(cr, (.6, .6, .65), 5); cr.restore()
    elif kind == "sweat":
        q = (lt * 1.2) % 1; cr.save(); cr.translate(x, y + q * 50)
        cr.move_to(0, -24); cr.curve_to(18, 0, 14, 18, 0, 18); cr.curve_to(-14, 18, -18, 0, 0, -24); fill_ink(cr, (.6, .85, 1), 4); cr.restore()
    elif kind == "anger":
        s = 1 + .15 * math.sin(lt * 10); cr.save(); cr.translate(x, y); cr.scale(s, s); cr.set_source_rgb(.9, .1, .1); cr.set_line_width(9)
        for a in range(4): cr.save(); cr.rotate(a * math.pi / 2); cr.move_to(8, 8); cr.curve_to(8, 30, 30, 30, 30, 8); cr.stroke(); cr.restore()
        cr.restore()
    elif kind == "confetti":
        rng = np.random.default_rng(3)
        for k in range(80):
            cx = rng.uniform(0, W) + math.sin(lt * 3 + k) * 20; cy = rng.uniform(-H, 0) + lt * rng.uniform(250, 420)
            cr.set_source_rgb(*rng.uniform(.3, 1, 3)); cr.save(); cr.translate(cx, cy); cr.rotate(lt * 4 + k); cr.rectangle(-6, -9, 12, 18); cr.fill(); cr.restore()
    elif kind == "dust":
        for k in range(5):
            q = (lt * 2 + k / 5) % 1; cr.set_source_rgba(.85, .75, .6, .8 * (1 - q)); cr.arc(x - q * 120 * scale, y - q * 30, 14 + q * 24, 0, 6.3); cr.fill()


# ---------------- text ----------------
_F = {}
def font(n, s):
    if (n, s) not in _F: _F[(n, s)] = ImageFont.truetype(FD + n, s)
    return _F[(n, s)]


def text_surface(txt, size, col=(255, 255, 255), stroke=6, scol=(40, 20, 30), fname="Mukta-ExtraBold.ttf", maxw=1100):
    f = font(fname, size); d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    words, lines, cur = txt.split(), [], ""
    for w_ in words:
        tt = (cur + " " + w_).strip()
        if d0.textlength(tt, font=f) <= maxw or not cur: cur = tt
        else: lines.append(cur); cur = w_
    lines.append(cur); a, dsc = f.getmetrics(); lh = int((a + dsc) * 1.1)
    w = int(max(d0.textlength(l, font=f) for l in lines)) + 2 * stroke + 10; h = lh * len(lines) + 2 * stroke + 10
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text(((w - d.textlength(l, font=f)) / 2, stroke + 4 + i * lh), l, font=f, fill=col + (255,), stroke_width=stroke, stroke_fill=scol + (255,))
    arr = np.array(im).astype(np.uint16); al = arr[..., 3:4]
    pre = (arr[..., :3] * al // 255).astype(np.uint8)
    bgra = np.dstack([pre[..., 2], pre[..., 1], pre[..., 0], arr[..., 3].astype(np.uint8)]).copy()
    return cairo.ImageSurface.create_for_data(bytearray(bgra.tobytes()), cairo.FORMAT_ARGB32, w, h, w * 4)


# ---------------- audio ----------------
_K = None
def tts(text, voice, speed=1.0, pitch=1.0):
    global _K
    if _K is None:
        from kokoro_onnx import Kokoro
        _K = Kokoro(MODELS + "/kokoro.onnx", MODELS + "/voices.bin")
    a, sr = _K.create(text, voice=voice, speed=speed * pitch, lang="hi"); a = a.astype(np.float32)
    nz = np.where(np.abs(a) > .01)[0]
    if len(nz): a = a[max(0, nz[0] - 150):nz[-1] + 900]
    if abs(pitch - 1) > .01:  # resample: raises/lowers pitch (tempo pre-compensated via speed)
        n = int(len(a) / pitch); a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    return a


def sfx(kind):
    n = int(SR * {"whoosh": .6, "boing": .7, "thud": .5, "pop": .25, "slide": 1.0, "ding": 1.2, "badum": 1.3, "sting": 1.4}[kind]); t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    if kind == "whoosh":
        x = rng.uniform(-1, 1, n); k = np.convolve(x, np.ones(30) / 30, "same"); x = (x - k) * np.sin(np.pi * t / t[-1]) ** 2
    elif kind == "boing":
        f = 180 + 260 * np.exp(-t * 5) * (1 + .3 * np.sin(t * 60)); x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4)
    elif kind == "thud":
        x = np.sin(2 * np.pi * 70 * t) * np.exp(-t * 9) + rng.uniform(-1, 1, n) * np.exp(-t * 25) * .4
    elif kind == "pop":
        x = np.sin(2 * np.pi * (600 + 1500 * t) * t) * np.exp(-t * 25)
    elif kind == "slide":
        f = 400 + 900 * t / t[-1]; x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / t[-1]) * .8
    elif kind == "ding":
        x = (np.sin(2 * np.pi * 1320 * t) + .5 * np.sin(2 * np.pi * 2640 * t)) * np.exp(-t * 4)
    elif kind == "sting":
        x = sum(np.sin(2 * np.pi * f * t) for f in (220, 277, 330, 415)) * np.exp(-t * 2) * .4
    else:
        x = np.zeros(n)
        for at, f0, dec, nz in ((0, 180, 14, .5), (.16, 140, 10, .6), (.34, 6000, 3.5, .95)):
            i = int(at * SR); tt = t[:n - i]
            x[i:] += np.sin(2 * np.pi * f0 * tt) * np.exp(-tt * dec) * (1 - nz) + rng.uniform(-1, 1, n - i) * np.exp(-tt * dec * .6) * nz
    x = x.astype(np.float32); return x / max(1e-6, np.abs(x).max()) * .6


# ---------------- build ----------------
def build(ep, out, stills=False):
    os.makedirs(out, exist_ok=True)
    timeline = []  # (t0, dur, shot, beat, audio)
    t = 0.0; voice_track = []
    for shot in ep.SHOTS:
        s_t0 = t
        for b in shot["beats"]:
            a = None; who = b.get("who")
            if b.get("say"):
                c = CAST.get(who) if who != "narr" else dict(voice=ep.NARRATOR, pitch=1.0, speed=1.0)
                a = tts(b["say"], c["voice"], c.get("speed", 1.0), c.get("pitch", 1.0))
                dur = len(a) / SR + b.get("pad", .35)
            else:
                dur = b.get("dur", 1.0)
            timeline.append(dict(t0=t, dur=dur, shot=shot, beat=b, audio=a, s_t0=s_t0)); t += dur
        shot["_t0"], shot["_dur"] = s_t0, t - s_t0
    total = t + .5
    n = int(total * SR) + SR; voice = np.zeros(n, np.float32); fxa = np.zeros(n, np.float32)
    for e in timeline:
        i = int(e["t0"] * SR)
        if e["audio"] is not None: voice[i:i + len(e["audio"])] += e["audio"]
        for k, at in e["beat"].get("sfx", []):
            if k not in ("boing", "thud"): continue  # owner 30 Dec: no bell, whoosh or drum sounds; only what a character really does
            s = sfx(k); j = int((e["t0"] + at) * SR); fxa[j:j + len(s)] += s[:n - j]
    import bgm
    rng = np.random.default_rng(ep.SEED)
    cfg = {"scale": [0, 2, 4, 7, 9], "sa": 146.8, "bpm": 112, "tabla": False, "rain": False, "pal": bgm.PALETTES["comedy"][0], "petals": 8, "vstyle": "bounce"}
    bed = bgm.compose("bed", total / 60 + .05, rng, cfg).astype(np.float32)
    if bed.ndim > 1: bed = bed.mean(1)
    bed = np.pad(bed, (0, max(0, n - len(bed))))[:n]
    import voicefx; voice = voicefx.clean(voice, SR)  # clear dialogue
    mix = voice + fxa * .7 + voicefx.mix_bed(voice, bed, SR, 26, 22)
    mix = (mix / max(1e-6, np.abs(mix).max()) * .92).astype(np.float32)
    sf.write(f"{out}/mix.wav", mix, SR)
    venv = np.abs(voice)
    subs = {}

    def frame(tt, surf, cr, vert=False):
        e = next((x for x in timeline if x["t0"] <= tt < x["t0"] + x["dur"]), timeline[-1])
        shot = e["shot"]; b = e["beat"]; lt = tt - e["t0"]; st_ = tt - shot["_t0"]; u = st_ / max(.01, shot["_dur"])
        cam0 = shot.get("cam", (640, 360, 1.0)); cam1 = shot.get("cam2", cam0); k = ease(u)
        cx, cy, z = [a + (b_ - a) * k for a, b_ in zip(cam0, cam1)]
        cz = b.get("zoom")
        if cz: zz = ease(lt / .35); cx, cy, z = cx + (cz[0] - cx) * zz, cy + (cz[1] - cy) * zz, z + (cz[2] - z) * zz
        sh = b.get("shake", 0) * max(0, 1 - lt / .6)
        cr.save()
        if vert:  # 9:16 reframe: center on camera, crop
            cr.translate(360, 600); cr.scale(z * 1.25, z * 1.25)
        else:
            cr.translate(640, 360); cr.scale(z, z)
        cr.translate(-cx + math.sin(tt * 60) * sh * 12, -cy + math.cos(tt * 47) * sh * 9)
        SETS[shot["set"]](cr, cx - 640, tt)
        amp = float(venv[int(tt * SR):int(tt * SR) + SR // FPS].mean()) if int(tt * SR) < len(venv) else 0
        pos = shot["cast"]
        order = sorted(pos.items(), key=lambda kv: kv[1][1])
        for who, p in order:
            x, y, fc = p[0], p[1], p[2]
            mv = b.get("move", {}).get(who)
            if mv: q = ease(lt / max(.01, mv[2] if len(mv) > 2 else e["dur"])); x = mv[0] + (mv[1] - mv[0]) * q
            stt = dict(face=fc, t=tt, blink=1.0 if (tt * 1.0 + hash(who) % 7 * .37) % 3.4 < .12 else 0)
            stt.update(shot.get("pose", {}).get(who, {})); stt.update(b.get("pose", {}).get(who, {}))
            if b.get("who") == who and b.get("say"):
                stt["talk"] = min(1, amp / .05); stt.setdefault("arms", (12 + 30 * abs(math.sin(tt * 3)), 70 + 40 * math.sin(tt * 2.3))); stt["bob"] = abs(math.sin(tt * 6)) * min(1, amp / .05) * .6
            if mv: stt["walk"] = tt; stt["bob"] = abs(math.sin(tt * 18))
            cr.save(); cr.translate(x, y); s = p[3] if len(p) > 3 else 1.0; cr.scale(s, s); draw_char(cr, CAST[who], stt); cr.restore()
            for fk in stt.get("fx", []):
                vfx(cr, fk, x, y - 420 * s, lt, s)
        for fx in b.get("fx", []):
            kind = fx[0]; fx_x, fx_y = fx[1], fx[2]; txt = fx[3] if len(fx) > 3 else None
            ti = None
            if txt:
                ti = subs.setdefault(("fx", txt), text_surface(txt, 64, (220, 20, 40), 6, (255, 255, 255)))
            vfx(cr, kind, fx_x, fx_y, lt, 1.0, txt, ti)
        cr.restore()
        # overlay: title card / subtitles (screen space)
        if b.get("title"):
            q = lt
            cr.set_source_rgba(0, 0, 0, .35); cr.paint()
            vfx(cr, "burst", (360 if vert else 640), (560 if vert else 300), q, 1.5)
            ts = subs.setdefault(("t", b["title"], vert), text_surface(b["title"], 96, (255, 255, 255), 10, (160, 20, 60), maxw=620 if vert else 1100))
            s = pop(q / .4); cr.save(); cr.translate(360 if vert else 640, 560 if vert else 300); cr.scale(s, s); cr.set_source_surface(ts, -ts.get_width() / 2, -ts.get_height() / 2); cr.paint(); cr.restore()
            if b.get("sub"):
                ss = subs.setdefault(("s", b["sub"], vert), text_surface(b["sub"], 56, (255, 236, 60), 7, (60, 20, 80), maxw=620 if vert else 1100))
                cr.set_source_surface(ss, (360 if vert else 640) - ss.get_width() / 2, (760 if vert else 470)); cr.paint_with_alpha(ease((q - .5) / .4))
        if b.get("say"):
            nm = "" if b["who"] == "narr" else CAST[b["who"]]["name"] + ": "
            ss = subs.setdefault(("say", b["say"], vert), text_surface(nm + b["say"], 40 if not vert else 44, (255, 255, 255), 5, (20, 20, 30), maxw=1120 if not vert else 640))
            yy = (H - 30 - ss.get_height()) if not vert else 1040
            cr.set_source_rgba(0, 0, 0, .35); rrect(cr, (W if not vert else 720) / 2 - ss.get_width() / 2 - 12, yy - 6, ss.get_width() + 24, ss.get_height() + 12, 16); cr.fill()
            cr.set_source_surface(ss, (W if not vert else 720) / 2 - ss.get_width() / 2, yy); cr.paint()
        brand = subs.setdefault("brand", text_surface(ep.CHANNEL, 26, (255, 255, 255), 4, (30, 30, 30)))
        cr.set_source_surface(brand, (W if not vert else 720) - brand.get_width() - 14, 10); cr.paint_with_alpha(.85)
        # vignette (cinematic)
        g = cairo.RadialGradient((W if not vert else 720) / 2, (H if not vert else 1280) / 2, 200, (W if not vert else 720) / 2, (H if not vert else 1280) / 2, 900 if not vert else 1000)
        g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, .10); cr.set_source(g); cr.paint()

    def render(path, t0, t1, vert=False):
        w, h = (720, 1280) if vert else (W, H)
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w * 3 // 2, h * 3 // 2); cr = cairo.Context(surf); cr.scale(1.5, 1.5); w, h = w * 3 // 2, h * 3 // 2  # drawn in real Full HD
        wav = f"{out}/_a.wav"; sf.write(wav, mix[int(t0 * SR):int(t1 * SR)], SR)
        if stills:
            for k, tt in enumerate(np.linspace(t0 + .2, t1 - .2, 12)):
                frame(tt, surf, cr, vert); surf.flush()
                a = np.ndarray((h, w, 4), np.uint8, surf.get_data()); cv2.imwrite(f"{out}/still_{'v' if vert else 'h'}{k:02d}.jpg", a[..., :3])
            return
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-i", wav,
                              "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                              "-movflags", "+faststart", path], stdin=subprocess.PIPE)
        for f in range(int((t1 - t0) * FPS)):
            frame(t0 + f / FPS, surf, cr, vert); surf.flush(); p.stdin.write(bytes(surf.get_data()))
        p.stdin.close(); p.wait(); os.remove(wav)

    render(f"{out}/video.mp4", 0, total)
    s0, s1 = getattr(ep, "SHORT", (0, min(total, 58)))
    render(f"{out}/short.mp4", s0, min(s1, total), vert=True)
    # thumbnail
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(surf)
    g = cairo.RadialGradient(640, 360, 50, 640, 360, 800); g.add_color_stop_rgb(0, 1, .9, .3); g.add_color_stop_rgb(1, .95, .3, .2); cr.set_source(g); cr.paint()
    cr.set_source_rgba(1, 1, 1, .25)
    for k in range(16): cr.move_to(640, 360); cr.arc(640, 360, 1200, k * math.pi / 8, k * math.pi / 8 + math.pi / 16); cr.close_path(); cr.fill()
    for who, x, ex, extra in ep.THUMB["cast"]:
        cr.save(); cr.translate(x, 860); cr.scale(1.55, 1.55); draw_char(cr, CAST[who], dict(face=1 if x < 640 else -1, expr=ex, **extra)); cr.restore()
    ts = text_surface(ep.THUMB["text"], 110, (255, 255, 255), 12, (150, 10, 40), maxw=760); cr.set_source_surface(ts, 640 - ts.get_width() / 2, 30); cr.paint()
    if ep.THUMB.get("sub"):
        ss = text_surface(ep.THUMB["sub"], 70, (255, 236, 60), 9, (120, 10, 50), maxw=700); cr.set_source_surface(ss, 640 - ss.get_width() / 2, H - ss.get_height() - 20); cr.paint()
    surf.flush(); a = np.ndarray((H, W, 4), np.uint8, surf.get_data()); cv2.imwrite(f"{out}/thumbnail.jpg", a[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 90])
    os.remove(f"{out}/mix.wav")
    return total


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
    ep = importlib.import_module(os.path.basename(sys.argv[1]).replace(".py", ""))
    args = [a for a in sys.argv[3:] if not a.startswith("--")]
    if args: ep.CHANNEL = args[0]
    total = build(ep, sys.argv[2], "--stills" in sys.argv)
    import datetime
    IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    names = sorted({CAST[w]["name"] for sh in ep.SHOTS for w in sh["cast"]})
    meta = {"id": os.path.basename(sys.argv[2].rstrip("/")), "kind": "show", "show": "toon", "episode": os.path.basename(sys.argv[1]),
            "title": ep.TITLE[:100], "desc": getattr(ep, "DESC", "") + f"\n\nकिरदार: {', '.join(names)}\n{ep.CHANNEL} की ओरिजिनल कार्टून कॉमेडी। "
            "कहानी, किरदार और संगीत हमारे अपने हैं; आवाज़ें AI से बनी हैं।\n#HindiCartoon #CartoonComedy #GoluTinku",
            "tags": ["hindi cartoon", "cartoon comedy", "golu tinku", "funny cartoon hindi", "hindi kahani", "comedy video", "cartoon story", "desi cartoon", ep.CHANNEL],
            "short_title": getattr(ep, "SHORT_TITLE", ep.TITLE.split("|")[0].strip() + " #Shorts")[:100],
            "short_desc": "गोलू टिंकू की धमाल — पूरा एपिसोड चैनल पर!\nAI आवाज़।\n#Shorts #HindiCartoon",
            "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"}, "ai": True, "duration": round(total, 1),
            "made_at": datetime.datetime.now(IST).isoformat(timespec="minutes"), "note": "AI voice: 'Altered or synthetic content' = Yes."}
    json.dump(meta, open(f"{sys.argv[2]}/meta.json", "w"), ensure_ascii=False, indent=1)
    print("total", total)

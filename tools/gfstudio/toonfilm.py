"""Global Movie Studio — daily feature-length Hindi cartoon movie engine (CPU, free, original characters).

A screenplay JSON (written by toonfilm_mgr.py with the engine's own free AIs) becomes a ~1 hour 2D cartoon film:
new cast every film (people and animals, drawn with cairo), 14 sets with day / evening / night light and rain / snow /
fog, automatic film direction (establishing shots, close-ups, two-shots, reaction shots, cuts, camera moves),
character acting (walk, run, jump, dance, fight, point, cry, think, hug), VFX, synthesized SFX, a mood-scored music
track per sequence, opening titles, interval card, ending card with the moral, YouTube chapters, a 9:16 Short and a
thumbnail. Frames are rendered in parallel worker processes (one per CPU core) and joined.

python toonfilm.py <script.json> <out_dir> [--stills] [--minutes N]
  -> out_dir/{video.mp4, short.mp4, thumbnail.jpg, meta.json, progress.json}
"""
import os, sys, math, json, time, re, bisect, subprocess, shutil, random
import numpy as np, soundfile as sf
import cairocffi as cairo

APP = os.environ.get("GF_APP", os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, APP)
import toon
from toon import hexc, shade, ease, pop, rrect, fill_ink, ellipse, INK, text_surface, SR

FPS = 24
LW, LH = 1280, 720            # logical (world) frame; everything is drawn in these units
S = float(os.environ.get("TF_SCALE", "1.5"))   # 1.5 -> 1920x1080 output
OW, OH = int(LW * S), int(LH * S)
T0 = time.time()


def log(*a):
    print(f"[{int(time.time() - T0)}s]", *a, flush=True)


# =====================================================================================
# cast
# =====================================================================================
PALETTE = {  # colour names the writer may use -> hex
    "red": "#e53935", "maroon": "#8e1b1b", "orange": "#ff8a1f", "yellow": "#fdd835", "gold": "#ffb300", "green": "#43a047",
    "darkgreen": "#2e7d32", "lime": "#9ccc65", "teal": "#00897b", "cyan": "#26c6da", "sky": "#4fc3f7", "blue": "#1e88e5",
    "navy": "#283593", "purple": "#8e24aa", "violet": "#7e57c2", "pink": "#ec407a", "rose": "#f48fb1", "brown": "#8d6e63",
    "darkbrown": "#5d4037", "beige": "#d7ccc8", "cream": "#f5f0e1", "white": "#fafafa", "grey": "#9e9e9e", "black": "#2b2b2b",
}
SKINS = ["#f2b98a", "#e9ad7e", "#e3a476", "#d9976a", "#c98a5c", "#b97a4e", "#f0c39b"]
HAIRS = ["#22160f", "#1b120c", "#3b2416", "#140d0a"]
HAIRSTYLES = ("puff", "spike", "bun", "bald", "long", "plait", "short", "curly")
SPECIES = {  # fur, belly, ears, extras
    "lion": dict(fur="#e0a33a", belly="#f6d38a", ears="round", mane="#a0521d", tail=True, voice_m=True),
    "tiger": dict(fur="#f08a24", belly="#fff3e0", ears="round", stripes=True, tail=True),
    "monkey": dict(fur="#8d5a35", belly="#e9c29a", ears="big", tail=True, face="#e9c29a"),
    "elephant": dict(fur="#9ea7b3", belly="#b8c0ca", ears="elephant", trunk=True, big=1.25),
    "fox": dict(fur="#ef6c00", belly="#fff8e1", ears="pointy", tail=True, snout=True),
    "rabbit": dict(fur="#f5f5f5", belly="#ffe0ec", ears="long", small=.82),
    "bear": dict(fur="#7b5035", belly="#c9a27c", ears="round", big=1.15),
    "dog": dict(fur="#c8935a", belly="#f1d6b0", ears="floppy", tail=True, snout=True),
    "cat": dict(fur="#9e9e9e", belly="#eeeeee", ears="pointy", tail=True, whiskers=True),
    "deer": dict(fur="#b9773f", belly="#f3dcc0", ears="pointy", antlers=True, small=.95),
    "owl": dict(fur="#8d6e63", belly="#d7ccc8", ears="tuft", beak=True, small=.8),
    "crocodile": dict(fur="#558b2f", belly="#c5e1a5", ears="none", snout=True, long_snout=True, tail=True),
}
VOICES_M = ["hm_omega", "hm_psi"]
VOICES_F = ["hf_alpha", "hf_beta"]
BAD_NAMES = ["भीम", "bheem", "मोटू", "पतलू", "motu", "patlu", "डोरेमोन", "doraemon", "शिनचैन", "shinchan", "नोबिता", "nobita",
             "मोगली", "mowgli", "बगीरा", "बल्लू", "शेर खान", "शेरखान", "shere khan", "ninja hattori", "हटोरी", "पिकाचु", "टॉम", "जेरी", "मिकी"]


def colr(v, default):
    v = str(v or "").strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", v): return v
    return PALETTE.get(v, default)


def make_cast(raw):
    """writer's cast list -> engine characters (validated, every field optional). Voices spread so nobody sounds alike."""
    cast = {}; vm = vf = 0
    rnd = random.Random(len(raw or []))
    for i, c in enumerate((raw or [])[:9]):
        cid = re.sub(r"[^a-z0-9_]", "", str(c.get("id") or f"c{i}").lower())[:16] or f"c{i}"
        if cid in cast or cid == "narr": cid = f"{cid}{i}"
        name = str(c.get("name") or cid)[:24]
        for b in BAD_NAMES:
            if b.lower() in name.lower(): name = name.lower().replace(b.lower(), "").strip() or f"साथी {i + 1}"
        age = str(c.get("age") or "adult").lower(); gender = "f" if str(c.get("gender", "m")).lower().startswith("f") else "m"
        role = str(c.get("role") or "friend").lower()
        sp = str(c.get("species") or "").lower()
        sp = sp if sp in SPECIES else ""
        if gender == "m":
            voice = VOICES_M[vm % 2]; vm += 1
        else:
            voice = VOICES_F[vf % 2]; vf += 1
        pitch = {"kid": 1.14, "teen": 1.06, "adult": 1.0, "elder": .9}.get(age, 1.0)
        if gender == "m" and age == "kid": voice = VOICES_F[vf % 2]; vf += 1; pitch = 1.16  # child voices: lighter timbre
        if role == "villain": pitch *= .9
        if sp in ("elephant", "bear", "lion", "crocodile"): pitch *= .9
        if sp in ("rabbit", "owl", "monkey"): pitch *= 1.06
        pitch = round(pitch * (1 + rnd.uniform(-.03, .03)), 3)
        lk = c.get("look") or {}
        hs = str(lk.get("hairstyle") or "").lower()
        if hs not in HAIRSTYLES: hs = ("bun" if gender == "f" else "spike") if age != "elder" else ("bun" if gender == "f" else "bald")
        fat = float(np.clip(float(lk.get("fat") or 1.0), .75, 1.4)) if str(lk.get("fat", "")).replace(".", "", 1).isdigit() else \
            {"slim": .82, "thin": .8, "chubby": 1.25, "fat": 1.35, "big": 1.3}.get(str(lk.get("build", "")).lower(), 1.0)
        size = {"kid": .84, "teen": .93, "adult": 1.0, "elder": .97}.get(age, 1.0)
        ch = dict(id=cid, name=name, age=age, gender=gender, role=role, species=sp, voice=voice, pitch=pitch, speed=1.0,
                  size=size, fat=fat, ht=1.0,
                  skin=colr(lk.get("skin"), SKINS[i % len(SKINS)]), shirt=colr(lk.get("shirt"), list(PALETTE.values())[(i * 5) % 24]),
                  pants=colr(lk.get("pants"), ["#3b5ba8", "#45464f", "#2e2f38", "#5d4037"][i % 4]),
                  hair=colr(lk.get("hair"), HAIRS[i % 4]) if age != "elder" else "#b8b8b8", hairstyle=hs,
                  glasses=bool(lk.get("glasses")), moustache=bool(lk.get("moustache")), beard=bool(lk.get("beard")),
                  bindi=bool(lk.get("bindi")), cape=colr(lk.get("cape"), "") if lk.get("cape") else "",
                  cap=colr(lk.get("cap"), "") if lk.get("cap") else "", turban=colr(lk.get("turban"), "") if lk.get("turban") else "",
                  crown=bool(lk.get("crown")), scarf=colr(lk.get("scarf"), "") if lk.get("scarf") else "")
        if gender == "f" and age in ("adult", "elder") and not sp and lk.get("saree") is not False:
            ch["saree"] = colr(lk.get("saree"), ["#ffc107", "#ff5c8a", "#2e7d32", "#7e57c2"][i % 4])
        if sp:
            spd = SPECIES[sp]; ch["skin"] = colr(lk.get("fur"), spd["fur"]); ch["size"] *= spd.get("big", spd.get("small", 1.0))
            ch["hairstyle"] = "none"; ch["fat"] = max(ch["fat"], 1.15 if spd.get("big") else ch["fat"])
            if not lk.get("shirt"): ch["shirt"] = ch["skin"]; ch["pants"] = ch["skin"]; ch["belly"] = spd["belly"]
        if role == "villain" and not sp:
            ch["moustache"] = True if gender == "m" else ch["moustache"]
            if not ch["cape"] and gender == "m": ch["cape"] = "#3d1f4f"
        cast[cid] = ch
    if not cast:
        cast["raju"] = make_cast([{"id": "raju", "name": "राजू", "age": "kid"}])["raju"]
    return cast


# =====================================================================================
# drawing: people and animals (feet at 0,0)
# =====================================================================================
def _ears(cr, c, hr, f):
    sp = SPECIES[c["species"]]; e = sp.get("ears"); fur = hexc(c["skin"]); inner = hexc(sp.get("belly", "#ffd0d0"))
    if e == "round":
        for s in (-1, 1): cr.arc(s * hr * .72, -hr * .72, hr * .32, 0, 6.3); fill_ink(cr, fur, 5); cr.arc(s * hr * .72, -hr * .72, hr * .17, 0, 6.3); cr.set_source_rgb(*inner); cr.fill()
    elif e == "big":
        for s in (-1, 1): ellipse(cr, s * hr * 1.02, -4, hr * .32, hr * .4); fill_ink(cr, fur, 5); ellipse(cr, s * hr * 1.02, -4, hr * .18, hr * .25); cr.set_source_rgb(*inner); cr.fill()
    elif e in ("pointy", "tuft"):
        k = .55 if e == "tuft" else 1.0
        for s in (-1, 1):
            cr.move_to(s * hr * .35, -hr * .82); cr.line_to(s * hr * .82, -hr * (1.35 * k + .1)); cr.line_to(s * hr * .92, -hr * .4); cr.close_path(); fill_ink(cr, fur, 5)
    elif e == "long":
        for s in (-1, 1):
            cr.save(); cr.translate(s * hr * .38, -hr * .8); cr.rotate(s * .18); ellipse(cr, 0, -hr * .62, hr * .2, hr * .7); fill_ink(cr, fur, 5)
            ellipse(cr, 0, -hr * .6, hr * .1, hr * .5); cr.set_source_rgb(*inner); cr.fill(); cr.restore()
    elif e == "floppy":
        for s in (-1, 1):
            cr.save(); cr.translate(s * hr * .8, -hr * .5); cr.rotate(s * .35); ellipse(cr, 0, hr * .35, hr * .22, hr * .5); fill_ink(cr, shade(fur, .7), 5); cr.restore()
    elif e == "elephant":
        for s in (-1, 1): ellipse(cr, s * hr * 1.15, 0, hr * .62, hr * .78); fill_ink(cr, fur, 6); ellipse(cr, s * hr * 1.15, 0, hr * .4, hr * .55); cr.set_source_rgb(*hexc("#f2b8c6")); cr.fill()
    if sp.get("antlers"):
        cr.set_source_rgb(*hexc("#6d4c2f")); cr.set_line_width(9); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for s in (-1, 1):
            cr.move_to(s * hr * .3, -hr * .9); cr.line_to(s * hr * .55, -hr * 1.6); cr.move_to(s * hr * .45, -hr * 1.3); cr.line_to(s * hr * .85, -hr * 1.5); cr.stroke()


def draw_person(cr, c, st):
    """extended copy of toon.draw_char: people (hair styles, beard, cap, turban, crown, cape, scarf) and animals"""
    f = st.get("face", 1); fat = c["fat"]; ht = c["ht"]; sp = SPECIES.get(c.get("species") or "")
    sq = st.get("squash", 0); bob = st.get("bob", 0)
    cr.save(); cr.rotate(st.get("tilt", 0)); cr.scale(1 + sq * .15, (1 - sq * .15) * ht)
    cr.set_source_rgba(0, 0, 0, .22); ellipse(cr, 0, 0, 70 * fat, 14); cr.fill()
    cr.translate(0, -bob * 10 - st.get("lift", 0))
    skin, shirt, pants = hexc(c["skin"]), hexc(c["shirt"]), hexc(c["pants"])
    walk = st.get("walk", 0); wsp = st.get("wspeed", 9)
    bw, bh = 82 * fat, 105
    # cape and tail behind the body
    if c.get("cape"):
        cr.move_to(-bw * .7, -222); cr.curve_to(-bw * 1.25, -120, -bw * 1.3 - math.sin(st.get("t", 0) * 3) * 8, -20, -bw * 1.05, -6)
        cr.line_to(bw * 1.05, -6); cr.curve_to(bw * 1.3, -20, bw * 1.25, -120, bw * .7, -222); cr.close_path(); fill_ink(cr, hexc(c["cape"]), 5)
    if sp and sp.get("tail"):
        wag = math.sin(st.get("t", 0) * 4) * .3
        cr.save(); cr.translate(-f * bw * .8, -90); cr.rotate(-f * (.6 + wag)); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgb(*INK); cr.set_line_width(26 if c["species"] != "crocodile" else 44); cr.move_to(0, 0); cr.curve_to(-f * 40, -20, -f * 70, -70, -f * 50, -120); cr.stroke()
        cr.set_source_rgb(*skin); cr.set_line_width(16 if c["species"] != "crocodile" else 32); cr.move_to(0, 0); cr.curve_to(-f * 40, -20, -f * 70, -70, -f * 50, -120); cr.stroke()
        if c["species"] in ("lion",): cr.arc(-f * 50, -122, 16, 0, 6.3); fill_ink(cr, hexc(sp["mane"]), 4)
        if c["species"] in ("fox",): cr.arc(-f * 50, -122, 12, 0, 6.3); cr.set_source_rgb(1, 1, 1); cr.fill()
        cr.restore()
    for i, s in enumerate((-1, 1)):
        lx = s * 24 * fat; sw = math.sin(walk * wsp + i * math.pi) * 14 * (1 if walk else 0)
        cr.save(); cr.translate(lx, -70)
        rrect(cr, -17 + sw * .3, 0, 34, 64, 14); fill_ink(cr, pants, 5)
        ellipse(cr, sw * .3 + f * 10, 66, 28, 13); fill_ink(cr, hexc("#5a3a22") if not sp else shade(skin, .6), 5)
        cr.restore()
    if c.get("saree"):
        cr.move_to(-bw * 1.05, -60); cr.curve_to(-bw * 1.1, -150, -bw * .8, -205, 0, -210); cr.curve_to(bw * .8, -205, bw * 1.1, -150, bw * 1.05, -60)
        cr.line_to(bw * .9, 0); cr.line_to(-bw * .9, 0); cr.close_path(); fill_ink(cr, hexc(c["saree"]))
        cr.move_to(-bw * .2, -205); cr.line_to(bw * .55, -205); cr.line_to(bw * .9, -40); cr.line_to(bw * .4, -40); cr.close_path(); fill_ink(cr, shirt, 5)
    else:
        ellipse(cr, 0, -128, bw, bh); fill_ink(cr, shirt)
        cr.save(); ellipse(cr, 0, -128, bw, bh); cr.clip()
        if c.get("belly"): cr.set_source_rgb(*hexc(c["belly"])); ellipse(cr, f * 8, -112, bw * .62, bh * .72); cr.fill()
        if sp and sp.get("stripes"):
            cr.set_source_rgb(*INK); cr.set_line_width(9)
            for k in range(5): cr.move_to(-bw, -200 + k * 32); cr.curve_to(-bw * .5, -190 + k * 32, -bw * .3, -182 + k * 32, -bw * .1, -186 + k * 32); cr.stroke()
        cr.set_source_rgba(0, 0, 0, .12); ellipse(cr, f * bw * .55, -110, bw * .7, bh * 1.1); cr.fill(); cr.restore()
        if fat > 1.1 and not sp:
            for k in range(3): cr.set_source_rgb(*INK); cr.arc(0, -200 + k * 26, 4, 0, 6.3); cr.fill()
    if c.get("scarf"):
        cr.set_source_rgb(*hexc(c["scarf"])); cr.set_line_width(18); cr.move_to(-bw * .7, -215); cr.curve_to(-bw * .2, -168, bw * .2, -168, bw * .7, -215); cr.stroke()
    al, ar = st.get("arms", (12, 12)); hand = (0, 0)
    for s, ang in ((-1, al), (1, ar)):
        cr.save(); cr.translate(s * bw * .86, -200); cr.rotate(math.radians(-s * ang)); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgb(*INK); cr.set_line_width(36); cr.move_to(0, 0); cr.line_to(s * 8, 86); cr.stroke()
        cr.set_source_rgb(*(hexc(c["saree"]) if c.get("saree") else shirt)); cr.set_line_width(26); cr.move_to(0, 0); cr.line_to(s * 8, 86); cr.stroke()
        cr.arc(s * 8, 96, 17, 0, 6.3); fill_ink(cr, skin, 5)
        if st.get("hold") and s == f: hand = cr.user_to_device(s * 8, 100)
        cr.restore()
    hr = 92; hy = -232 - hr * .78
    cr.save(); cr.translate(st.get("lean", 0) * f * 10, hy)
    hair = hexc(c.get("hair") or "#22160f"); hs = c.get("hairstyle")
    if sp:
        if sp.get("mane"):
            for k in range(14):
                a = k * 2 * math.pi / 14; cr.arc(math.cos(a) * hr * 1.08, math.sin(a) * hr * 1.08, hr * .34, 0, 6.3)
                cr.set_source_rgb(*hexc(sp["mane"])); cr.fill()
        _ears(cr, c, hr, f)
    else:
        if hs in ("bun", "plait"): cr.arc(-f * 62, -62, 34, 0, 6.3); fill_ink(cr, hair)
        if hs == "long":
            rrect(cr, -hr * 1.05, -hr * .6, hr * 2.1, hr * 1.75, hr * .5); cr.set_source_rgb(*hair); cr.fill()
        if hs == "plait":
            cr.set_source_rgb(*hair)
            for k in range(5): ellipse(cr, -f * (hr * .85), hr * .2 + k * 30, 16, 18); cr.fill()
        for s in (-1, 1): ellipse(cr, s * hr * .98, 8, 16, 22); fill_ink(cr, skin, 5)
    cr.arc(0, 0, hr, 0, 2 * math.pi); fill_ink(cr, skin)
    if sp and sp.get("face"): cr.set_source_rgb(*hexc(sp["face"])); ellipse(cr, 0, 14, hr * .74, hr * .7); cr.fill()
    cr.save(); cr.arc(0, 0, hr, 0, 6.3); cr.clip(); cr.set_source_rgba(.6, .25, .1, .13); cr.arc(f * 60, 20, hr * .9, 0, 6.3); cr.fill()
    if sp and sp.get("stripes"):
        cr.set_source_rgb(*INK); cr.set_line_width(7)
        for s in (-1, 1):
            for k in range(3): cr.move_to(s * hr, -30 + k * 26); cr.line_to(s * hr * .7, -26 + k * 26); cr.stroke()
    cr.restore()
    if not sp:
        if hs == "puff":
            for dx, dy, r in ((-55, -62, 40), (-10, -82, 44), (40, -70, 40), (70, -40, 28), (-80, -28, 26)): cr.arc(dx, dy, r, 0, 6.3); cr.set_source_rgb(*hair); cr.fill()
        elif hs == "curly":
            for k in range(11):
                a = math.pi * (1.0 + k / 10); cr.arc(math.cos(a) * hr * .92, math.sin(a) * hr * .92 - 6, 24, 0, 6.3); cr.set_source_rgb(*hair); cr.fill()
        elif hs == "spike":
            cr.move_to(-hr, -20)
            for k in range(7): cr.line_to(-hr + k * hr / 3 + hr / 6, -hr - 22 + (k % 2) * 30)
            cr.line_to(hr, -20); cr.curve_to(hr * .6, -hr * .6, -hr * .6, -hr * .6, -hr, -20); cr.set_source_rgb(*hair); cr.fill()
        elif hs in ("bun", "plait", "long", "short"):
            cr.arc(0, -10, hr * 1.02, math.pi * 1.05, math.pi * 1.95); cr.close_path(); cr.set_source_rgb(*hair); cr.fill()
            if hs in ("long",):
                cr.move_to(-hr * .2, -hr * .95); cr.curve_to(-hr * .1, -hr * .5, hr * .3, -hr * .55, hr * .55, -hr * .7); cr.set_source_rgb(*shade(hair, 1.6)); cr.set_line_width(4); cr.stroke()
        elif hs == "bald":
            for s in (-1, 1): ellipse(cr, s * hr * .85, -10, 18, 30); cr.set_source_rgb(*hair); cr.fill()
            cr.set_source_rgba(1, 1, 1, .45); ellipse(cr, -20, -62, 22, 10); cr.fill()
    ex = st.get("expr", "neutral"); look = st.get("look", f); blink = st.get("blink", 0)
    if ex == "evil": ex_e, ex_m = "angry", "laugh"
    elif ex == "proud": ex_e, ex_m = "happy", "neutral"
    elif ex == "cry": ex_e, ex_m = "sad", "sad"
    else: ex_e = ex_m = ex
    for s in (-1, 1):
        x = s * 32 + look * 6
        if ex_e in ("laugh", "happy") and blink < .5:
            cr.set_source_rgb(*INK); cr.set_line_width(6); cr.arc(x, 2, 15, math.pi * 1.1, math.pi * 1.9); cr.stroke()
        else:
            ry = (22 if ex_e != "angry" or ex != "evil" else 15) * (1 - blink) + 1.5 if ex_e != "shock" else 27 * (1 - blink) + 1.5
            ellipse(cr, x, -2, 17 if ex_e != "shock" else 20, ry); fill_ink(cr, (1, 1, 1), 4)
            if blink < .6:
                cr.set_source_rgb(*INK); cr.arc(x + look * 6, 2, 8 if ex_e != "shock" else 6, 0, 6.3); cr.fill()
                cr.set_source_rgb(1, 1, 1); cr.arc(x + look * 6 + 3, -2, 2.6, 0, 6.3); cr.fill()
        brow = {"angry": -22 * s, "sad": 16 * s, "shock": -4 * s, "worry": 14 * s}.get(ex_e, 0)
        by = -36 - (10 if ex_e == "shock" else 0)
        cr.save(); cr.translate(x, by); cr.rotate(math.radians(brow)); cr.set_source_rgb(*INK); cr.set_line_width(7)
        cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.move_to(-14, 0); cr.line_to(14, 0); cr.stroke(); cr.restore()
    if ex == "cry":
        q = (st.get("t", 0) * 1.3) % 1
        for s in (-1, 1):
            cr.set_source_rgba(.45, .75, 1, .9); ellipse(cr, s * 36, 22 + q * 40, 7, 11); cr.fill()
    if c.get("glasses"):
        cr.set_source_rgb(*INK); cr.set_line_width(5)
        for s in (-1, 1): cr.arc(s * 32 + look * 6, -2, 26, 0, 6.3); cr.stroke()
        cr.move_to(-6 + look * 6, -4); cr.line_to(6 + look * 6, -4); cr.stroke()
    if not sp or c["species"] in ("monkey", "bear", "rabbit", "lion", "tiger", "cat"):
        cr.set_source_rgba(1, .35, .35, .35)
        for s in (-1, 1): ellipse(cr, s * 55, 28, 15, 9); cr.fill()
    my = 52
    if sp and (sp.get("snout") or sp.get("trunk") or sp.get("beak") or c["species"] in ("lion", "tiger", "bear", "cat", "rabbit", "monkey")):
        sx = look * 8
        if sp.get("trunk"):
            cr.set_line_cap(cairo.LINE_CAP_ROUND); sw_ = math.sin(st.get("t", 0) * 2) * 12
            cr.set_source_rgb(*INK); cr.set_line_width(46); cr.move_to(sx, 20); cr.curve_to(sx + f * 10, 90, sx + f * (40 + sw_), 120, sx + f * (70 + sw_), 100); cr.stroke()
            cr.set_source_rgb(*skin); cr.set_line_width(34); cr.move_to(sx, 20); cr.curve_to(sx + f * 10, 90, sx + f * (40 + sw_), 120, sx + f * (70 + sw_), 100); cr.stroke()
            my = 70
        elif sp.get("beak"):
            cr.move_to(sx - 16, 18); cr.line_to(sx + 16, 18); cr.line_to(sx, 46); cr.close_path(); fill_ink(cr, hexc("#ffb300"), 4); my = 999
        else:
            ln = 1.5 if sp.get("long_snout") else (1.0 if sp.get("snout") else .75)
            ellipse(cr, sx + f * 6 * ln, 34, 34 * ln, 24); fill_ink(cr, hexc(sp.get("belly", "#f5e0c8")), 5)
            cr.set_source_rgb(*INK); ellipse(cr, sx + f * 30 * (ln - .6), 20, 12, 9); cr.fill(); my = 58
        if sp.get("whiskers") or c["species"] in ("lion", "tiger", "cat", "rabbit"):
            cr.set_source_rgb(*INK); cr.set_line_width(3)
            for s in (-1, 1):
                for k in (-1, 0, 1): cr.move_to(sx + s * 30, 34 + k * 7); cr.line_to(sx + s * 72, 30 + k * 12); cr.stroke()
    elif not sp:
        cr.set_source_rgb(*shade(skin, .72)); cr.set_line_width(5); cr.arc(look * 10, 18, 10, .2, 2.6); cr.stroke()
    if c.get("bindi"): cr.set_source_rgb(.85, .05, .1); cr.arc(0, -40, 6, 0, 6.3); cr.fill()
    if c.get("beard"):
        bc = hexc(c.get("hair") or "#22160f")
        cr.move_to(-hr * .78, 24); cr.curve_to(-hr * .7, hr * 1.05, hr * .7, hr * 1.05, hr * .78, 24); cr.curve_to(hr * .4, 70, -hr * .4, 70, -hr * .78, 24)
        cr.set_source_rgb(*bc); cr.fill()
    if c.get("moustache"):
        cr.set_source_rgb(*hexc(c.get("hair") or "#22160f"))
        for s in (-1, 1): ellipse(cr, s * 22, 38, 26, 10); cr.fill()
    talk = st.get("talk", 0)
    if my < 900:
        if ex_m in ("laugh",):
            cr.move_to(-34, my - 8); cr.curve_to(-30, my + 36, 30, my + 36, 34, my - 8); cr.close_path(); fill_ink(cr, (.35, .05, .08), 5)
            cr.set_source_rgb(1, .45, .5); ellipse(cr, 0, my + 16, 16, 8); cr.fill()
            if ex == "evil": cr.set_source_rgb(1, 1, 1); cr.rectangle(-24, my - 6, 48, 9); cr.fill()
        elif talk > .08 or ex_m == "shock":
            o = max(talk, .7 if ex_m == "shock" else 0)
            ellipse(cr, 0, my + 2, 16 + 6 * o, 5 + 20 * o); fill_ink(cr, (.35, .05, .08), 5)
            cr.set_source_rgb(1, .45, .5); ellipse(cr, 0, my + 8 + 8 * o, 9, 4 + 4 * o); cr.fill()
        else:
            cr.set_source_rgb(*INK); cr.set_line_width(6); cr.set_line_cap(cairo.LINE_CAP_ROUND)
            if ex_m in ("sad", "worry", "angry"): cr.arc_negative(0, my + 18, 18, -.4, -2.7)
            else: cr.arc(0, my - 12, 22, .45, 2.7)
            cr.stroke()
    # headwear
    if c.get("cap") and not sp:
        cr.arc(0, -hr * .25, hr * .98, math.pi, 2 * math.pi); cr.close_path(); fill_ink(cr, hexc(c["cap"]), 5)
        ellipse(cr, f * hr * .7, -hr * .25, hr * .62, 13); fill_ink(cr, shade(hexc(c["cap"]), .75), 5)
    if c.get("turban") and not sp:
        col = hexc(c["turban"])
        for k in range(3): ellipse(cr, 0, -hr * .55 - k * 26, hr * (1.02 - k * .12), 30); fill_ink(cr, shade(col, 1 - k * .08), 5)
        cr.arc(f * 20, -hr * .62, 10, 0, 6.3); fill_ink(cr, hexc("#ffd54f"), 3)
    if c.get("crown"):
        cr.move_to(-hr * .6, -hr * .78)
        for k in range(5): cr.line_to(-hr * .6 + k * hr * .3, -hr * (1.35 if k % 2 == 0 else 1.05))
        cr.line_to(hr * .6, -hr * .78); cr.close_path(); fill_ink(cr, hexc("#ffc107"), 5)
        cr.set_source_rgb(.85, .1, .2); cr.arc(0, -hr * 1.0, 9, 0, 6.3); cr.fill()
    cr.restore()
    if st.get("hold"):
        hx, hy2 = cr.device_to_user(*hand); cr.save(); cr.translate(hx, hy2 - 10); draw_prop(cr, st["hold"], st.get("t", 0)); cr.restore()
    cr.restore()


def draw_prop(cr, p, t=0):
    if p in ("samosa_plate", "samosa", "phone", "laddoo", "book", "umbrella", "belan"): return toon.draw_prop(cr, p)
    if p == "map":
        cr.save(); cr.rotate(-.15); rrect(cr, -55, -38, 110, 76, 6); fill_ink(cr, hexc("#f3e0b5"), 5)
        cr.set_source_rgb(.75, .2, .15); cr.set_line_width(4); cr.move_to(-35, 15); cr.curve_to(-10, -20, 10, 25, 30, -15); cr.stroke()
        cr.move_to(24, -22); cr.line_to(36, -8); cr.move_to(36, -22); cr.line_to(24, -8); cr.stroke(); cr.restore()
    elif p == "lantern":
        cr.set_source_rgba(1, .85, .3, .25 + .1 * math.sin(t * 6)); cr.arc(0, -10, 70, 0, 6.3); cr.fill()
        rrect(cr, -20, -40, 40, 56, 8); fill_ink(cr, hexc("#ffd54f"), 5); cr.set_source_rgb(*INK); cr.set_line_width(4); cr.arc(0, -46, 12, math.pi, 0); cr.stroke()
    elif p == "key":
        cr.arc(-24, 0, 16, 0, 6.3); fill_ink(cr, hexc("#ffc107"), 4); rrect(cr, -10, -5, 48, 10, 3); fill_ink(cr, hexc("#ffc107"), 4)
        cr.rectangle(28, 4, 6, 10); cr.fill(); cr.rectangle(18, 4, 6, 8); cr.fill()
    elif p == "flower":
        cr.set_source_rgb(.2, .6, .2); cr.set_line_width(5); cr.move_to(0, 30); cr.line_to(0, -10); cr.stroke()
        for k in range(6): cr.arc(math.cos(k) * 14, -22 + math.sin(k) * 14, 10, 0, 6.3); cr.set_source_rgb(1, .4, .6); cr.fill()
        cr.arc(0, -22, 8, 0, 6.3); cr.set_source_rgb(1, .85, .2); cr.fill()
    elif p == "ball":
        cr.arc(0, 0, 24, 0, 6.3); fill_ink(cr, hexc("#e53935"), 4); cr.set_source_rgb(1, 1, 1); cr.set_line_width(3); cr.arc(0, 0, 24, 2.2, 4.0); cr.stroke()
    elif p == "gift":
        rrect(cr, -30, -30, 60, 54, 5); fill_ink(cr, hexc("#ab47bc"), 5); cr.set_source_rgb(1, .85, .2); cr.rectangle(-5, -30, 10, 54); cr.fill(); cr.rectangle(-30, -8, 60, 10); cr.fill()
    elif p == "wand":
        cr.set_source_rgb(*INK); cr.set_line_width(7); cr.move_to(0, 30); cr.line_to(0, -40); cr.stroke()
        cr.set_source_rgb(1, .9, .3); s = 18 + 4 * math.sin(t * 8)
        cr.move_to(0, -40 - s)
        for k in range(1, 10): r = s if k % 2 == 0 else s * .45; a = -math.pi / 2 + k * math.pi / 5; cr.line_to(math.cos(a) * r, -40 + math.sin(a) * r)
        cr.close_path(); cr.fill()
    elif p == "stick":
        cr.save(); cr.rotate(-.4); rrect(cr, -6, -70, 12, 130, 6); fill_ink(cr, hexc("#8d5a2b"), 4); cr.restore()
    elif p == "basket":
        cr.move_to(-40, -20); cr.line_to(40, -20); cr.line_to(30, 26); cr.line_to(-30, 26); cr.close_path(); fill_ink(cr, hexc("#c58b4f"), 5)
        for k in range(3): cr.arc(-20 + k * 20, -24, 12, 0, 6.3); fill_ink(cr, hexc(["#e53935", "#fdd835", "#43a047"][k]), 3)
    elif p == "letter":
        rrect(cr, -34, -24, 68, 48, 4); fill_ink(cr, (1, 1, 1), 4); cr.set_source_rgb(*INK); cr.set_line_width(3); cr.move_to(-34, -24); cr.line_to(0, 4); cr.line_to(34, -24); cr.stroke()


PROPS = ("samosa", "phone", "laddoo", "book", "umbrella", "belan", "map", "lantern", "key", "flower", "ball", "gift", "wand", "stick", "basket", "letter")


# =====================================================================================
# sets (world coords 1280x720, ground line ~500, feet at y 610)
# =====================================================================================
def sky(cr, tod, t, camx, top="#6bbdfa", bottom="#dff3ff"):
    g = cairo.LinearGradient(0, 0, 0, 520)
    if tod == "night": g.add_color_stop_rgb(0, .03, .05, .16); g.add_color_stop_rgb(1, .12, .14, .33)
    elif tod == "evening": g.add_color_stop_rgb(0, .32, .2, .45); g.add_color_stop_rgb(.6, .98, .52, .35); g.add_color_stop_rgb(1, 1, .8, .5)
    else: g.add_color_stop_rgb(0, *hexc(top)); g.add_color_stop_rgb(1, *hexc(bottom))
    cr.set_source(g); cr.rectangle(-900, -400, 3200, 1000); cr.fill()
    if tod == "night":
        rng = np.random.default_rng(5)
        for k in range(90):
            x, y = rng.uniform(-300, 1600), rng.uniform(-60, 420); a = .5 + .5 * math.sin(t * 2 + k)
            cr.set_source_rgba(1, 1, .9, .35 + .55 * a); cr.arc(x - camx * .03, y, rng.uniform(1, 2.6), 0, 6.3); cr.fill()
        cr.set_source_rgba(1, 1, .85, .18); cr.arc(1040 - camx * .05, 100, 80, 0, 6.3); cr.fill()
        cr.set_source_rgb(.98, .97, .85); cr.arc(1040 - camx * .05, 100, 44, 0, 6.3); cr.fill()
        cr.set_source_rgb(.12, .14, .33); cr.arc(1060 - camx * .05, 88, 38, 0, 6.3); cr.fill()
    elif tod == "evening":
        cr.set_source_rgba(1, .7, .3, .35); cr.arc(980 - camx * .05, 380, 130, 0, 6.3); cr.fill()
        cr.set_source_rgb(1, .55, .25); cr.arc(980 - camx * .05, 380, 64, 0, 6.3); cr.fill()
    else:
        cr.set_source_rgba(1, .95, .6, .25); cr.arc(1050 - camx * .05, 100, 90, 0, 6.3); cr.fill()
        cr.set_source_rgb(1, .93, .5); cr.arc(1050 - camx * .05, 100, 50, 0, 6.3); cr.fill()
        for x, y, s in ((150, 90, 1), (520, 140, .8), (880, 70, 1.1), (1300, 120, .9)):
            xx = (x + t * 12 - camx * .1) % 1700 - 200; cr.set_source_rgb(1, 1, 1)
            for dx, dy, r in ((0, 0, 34), (36, -12, 40), (74, 0, 32), (36, 12, 30)): cr.arc(xx + dx * s, y + dy * s, r * s, 0, 6.3); cr.fill()


def hills(cr, camx, col, y0=430, k=.25, amp=1.0, seed=0):
    cr.save(); cr.translate(-camx * k, 0); cr.move_to(-600, y0)
    for i in range(16): cr.curve_to(i * 160 - 520, y0 - 100 * amp + ((i + seed) % 3) * 25, i * 160 - 440, y0 - 100 * amp + ((i + seed) % 2) * 30, i * 160 - 360, y0 - 10)
    cr.line_to(2400, 800); cr.line_to(-600, 800); cr.close_path(); cr.set_source_rgb(*hexc(col)); cr.fill(); cr.restore()


def ground(cr, camx, c1, c2, y=500, dots=True):
    g = cairo.LinearGradient(0, y, 0, 720); g.add_color_stop_rgb(0, *hexc(c1)); g.add_color_stop_rgb(1, *hexc(c2)); cr.set_source(g)
    cr.rectangle(-900, y, 3200, 500); cr.fill()
    if dots:
        cr.set_source_rgba(1, 1, 1, .14)
        for k in range(22): cr.arc((k * 137 - camx) % 1900 - 300, y + 50 + (k * 53) % 160, 6, 0, 6.3); cr.fill()


def tree(cr, x, y, s=1.0, leaf=(.27, .62, .3), t=0, kind="round"):
    sw = math.sin(t * 1.3 + x) * 4 * s
    rrect(cr, x - 22 * s, y - 210 * s, 44 * s, 220 * s, 14 * s); fill_ink(cr, hexc("#6d4c2f"), 5)
    if kind == "palm":
        cr.set_source_rgb(*leaf); cr.set_line_width(30 * s); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for a in (-2.6, -2.0, -1.2, -.5, .1):
            cr.move_to(x, y - 210 * s); cr.curve_to(x + math.cos(a) * 60 * s, y - 260 * s, x + math.cos(a) * 130 * s + sw, y - 210 * s + math.sin(a) * -40 * s, x + math.cos(a) * 160 * s + sw, y - 150 * s); cr.stroke()
        return
    if kind == "pine":
        for k in range(3):
            cr.move_to(x - (110 - k * 25) * s + sw, y - (150 + k * 70) * s); cr.line_to(x + sw, y - (260 + k * 70) * s); cr.line_to(x + (110 - k * 25) * s + sw, y - (150 + k * 70) * s)
            cr.close_path(); fill_ink(cr, leaf, 5)
        return
    for dx, dy, r in ((-60, -10, 90), (40, -50, 100), (110, 0, 80), (20, 40, 85)):
        cr.arc(x + dx * s + sw, y - 230 * s + dy * s, r * s, 0, 6.3); cr.set_source_rgb(*leaf); cr.fill()
    cr.set_source_rgba(1, 1, 1, .12); cr.arc(x - 30 * s + sw, y - 280 * s, 50 * s, 0, 6.3); cr.fill()


def set_jungle(cr, camx, t, tod):
    sky(cr, tod, t, camx, "#7cc7f2", "#d6f5e3")
    hills(cr, camx, "#3f8f5a", 420, .2, 1.2)
    cr.save(); cr.translate(-camx * .45, 0)
    for k, x in enumerate(range(-200, 2200, 230)): tree(cr, x, 470, .9 + (k % 3) * .15, (.18 + .05 * (k % 2), .5, .25), t)
    cr.restore()
    cr.save(); cr.translate(-camx * .7, 0)
    for k, x in enumerate(range(-100, 2300, 380)):
        cr.set_source_rgb(.2, .55, .25)
        for j in range(5): cr.arc(x + j * 30, 500 - (j % 2) * 20, 45, 0, 6.3); cr.fill()
        cr.set_source_rgb(.15, .45, .2); cr.set_line_width(6); cr.move_to(x + 60, -40); cr.curve_to(x + 40, 120, x + 90, 200, x + 70, 300 + 20 * math.sin(t + k)); cr.stroke()  # vines
    cr.restore()
    ground(cr, camx, "#7cb342", "#558b2f")
    cr.save(); cr.translate(-camx * 1.1, 0)
    for k, x in enumerate(range(-300, 2400, 520)):
        for j in range(4): cr.arc(x + j * 26, 715 - (j % 2) * 18, 36, 0, 6.3); cr.set_source_rgb(.13, .42, .18); cr.fill()
    cr.restore()


def set_river(cr, camx, t, tod):
    sky(cr, tod, t, camx)
    hills(cr, camx, "#6aa86b", 400, .15, .9, 1); hills(cr, camx, "#4f9a5c", 440, .3, .7, 2)
    g = cairo.LinearGradient(0, 440, 0, 560); g.add_color_stop_rgb(0, .3, .65, .9); g.add_color_stop_rgb(1, .15, .45, .78); cr.set_source(g)
    cr.rectangle(-900, 440, 3200, 120); cr.fill()
    cr.set_source_rgba(1, 1, 1, .5); cr.set_line_width(3)
    for k in range(26):
        x = (k * 97 + t * 40 - camx * .5) % 1900 - 300; y = 455 + (k * 31) % 95; cr.move_to(x, y); cr.curve_to(x + 15, y - 6, x + 30, y + 6, x + 45, y); cr.stroke()
    ground(cr, camx, "#c9b37a", "#a48a52", 540)
    cr.save(); cr.translate(-camx * .9, 0)
    rrect(cr, 1150, 470, 230, 30, 12); fill_ink(cr, hexc("#8d5a2b"), 5)  # boat
    cr.move_to(1150, 480); cr.line_to(1380, 480); cr.line_to(1340, 520); cr.line_to(1190, 520); cr.close_path(); fill_ink(cr, hexc("#a1662f"), 5)
    for x in (-180, 260): tree(cr, x, 560, 1.0, (.25, .6, .3), t, "palm")
    cr.restore()


def set_city(cr, camx, t, tod):
    sky(cr, tod, t, camx, "#86c5f0", "#e8f4fb")
    cr.save(); cr.translate(-camx * .25, 0)
    rng = np.random.default_rng(9)
    for k in range(14):
        x = -300 + k * 170; h = rng.uniform(180, 330); col = [.55, .6, .7][k % 3]
        cr.set_source_rgb(col, col + .04, col + .12); cr.rectangle(x, 470 - h, 150, h); cr.fill()
        for r in range(int(h // 40)):
            for cc in range(3):
                lit = tod != "day" and rng.random() < .6
                cr.set_source_rgba(1, .9, .5, .95) if lit else cr.set_source_rgba(1, 1, 1, .35); cr.rectangle(x + 18 + cc * 44, 480 - h + r * 40, 26, 22); cr.fill()
    cr.restore()
    cr.save(); cr.translate(-camx * .7, 0)
    for k, (x, col, nm) in enumerate(((-120, "#ef5350", ""), (300, "#42a5f5", ""), (720, "#ffca28", ""), (1140, "#66bb6a", ""), (1560, "#ab47bc", ""))):
        rrect(cr, x, 250, 320, 250, 6); fill_ink(cr, hexc(col), 6)
        cr.set_source_rgb(*shade(hexc(col), .7)); cr.rectangle(x, 300, 320, 22); cr.fill()
        rrect(cr, x + 30, 360, 110, 140, 6); fill_ink(cr, hexc("#b3e5fc"), 5); rrect(cr, x + 190, 380, 90, 120, 6); fill_ink(cr, hexc("#6d4c41"), 5)
        for j in range(6): cr.set_source_rgb(*(hexc("#ffffff") if j % 2 else hexc(col))); cr.rectangle(x + 20 + j * 47, 322, 47, 26); cr.fill()
    cr.restore()
    ground(cr, camx, "#9e9e9e", "#757575", 500, dots=False)
    cr.set_source_rgb(.95, .95, .95)
    for k in range(14): cr.rectangle((k * 200 - camx) % 2400 - 400, 655, 110, 10); cr.fill()
    cr.set_source_rgb(.8, .8, .8); cr.rectangle(-900, 500, 3200, 26); cr.fill()
    cr.save(); cr.translate(-camx, 0)
    for x in range(-400, 2600, 600):
        cr.set_source_rgb(*INK); cr.rectangle(x, 300, 10, 210); cr.fill(); rrect(cr, x - 20, 290, 50, 22, 8); fill_ink(cr, hexc("#fff59d") if tod != "day" else hexc("#bdbdbd"), 4)
        if tod != "day": cr.set_source_rgba(1, .95, .6, .18); cr.arc(x + 5, 320, 90, 0, 6.3); cr.fill()
    cr.restore()


def set_school(cr, camx, t, tod):
    cr.set_source_rgb(*hexc("#e3f2fd")); cr.paint()
    cr.save(); cr.translate(-camx * .9, 0)
    rrect(cr, 340, 90, 600, 300, 12); fill_ink(cr, hexc("#2e5e3e"), 10)  # blackboard
    cr.set_source_rgba(1, 1, 1, .85); cr.set_line_width(5)
    cr.move_to(400, 160); cr.line_to(560, 160); cr.move_to(400, 220); cr.curve_to(470, 190, 520, 250, 600, 210); cr.move_to(680, 150); cr.line_to(680, 300); cr.line_to(860, 300); cr.stroke()
    cr.arc(780, 220, 40, 0, 6.3); cr.stroke()
    rrect(cr, 60, 120, 200, 160, 8); fill_ink(cr, hexc("#b3e5fc"), 7); rrect(cr, 1040, 120, 200, 160, 8); fill_ink(cr, hexc("#b3e5fc"), 7)
    cr.set_source_rgb(*INK); cr.arc(1140, 60, 34, 0, 6.3); cr.stroke(); cr.move_to(1140, 60); cr.line_to(1140, 38); cr.move_to(1140, 60); cr.line_to(1158, 66); cr.stroke()
    for x in (80, 420, 760, 1100):  # desks
        rrect(cr, x, 420, 200, 26, 6); fill_ink(cr, hexc("#a1887f"), 5)
        for s in (x + 16, x + 168): rrect(cr, s, 440, 16, 70, 4); fill_ink(cr, hexc("#795548"), 4)
    cr.restore()
    ground(cr, camx, "#ffcc80", "#e0a85c", 500, dots=False)


def set_market(cr, camx, t, tod):
    sky(cr, tod, t, camx, "#7ec8f5", "#fff3d6")
    hills(cr, camx, "#9ccc65", 440, .15, .6)
    cr.save(); cr.translate(-camx * .65, 0)
    cols = [("#e53935", "#ffcdd2"), ("#1e88e5", "#bbdefb"), ("#43a047", "#c8e6c9"), ("#fb8c00", "#ffe0b2"), ("#8e24aa", "#e1bee7")]
    for k in range(7):
        x = -260 + k * 320; c1, c2 = cols[k % 5]
        rrect(cr, x, 360, 260, 140, 6); fill_ink(cr, hexc("#a1662f"), 5)
        for j in range(5): cr.set_source_rgb(*hexc(c1 if j % 2 else c2)); cr.rectangle(x - 15 + j * 58, 300, 58, 60); cr.fill()
        cr.set_source_rgb(*INK); cr.set_line_width(5); cr.rectangle(x - 15, 300, 290, 60); cr.stroke()
        for j in range(6): cr.arc(x + 30 + j * 40, 350, 15, 0, 6.3); fill_ink(cr, hexc(["#e53935", "#fdd835", "#43a047", "#ff7043"][j % 4]), 3)
    cr.restore()
    ground(cr, camx, "#d7b98a", "#b08d5a")
    cr.save(); cr.translate(-camx, 0)
    for x in range(-300, 2400, 260):  # bunting
        cr.set_source_rgb(*hexc(["#e53935", "#fdd835", "#1e88e5", "#43a047"][(x // 260) % 4])); cr.move_to(x, 200); cr.line_to(x + 30, 200); cr.line_to(x + 15, 232); cr.close_path(); cr.fill()
    cr.set_source_rgb(*INK); cr.set_line_width(2); cr.move_to(-300, 200); cr.line_to(2400, 200); cr.stroke(); cr.restore()


def set_palace(cr, camx, t, tod):
    sky(cr, tod, t, camx, "#8fc9ff", "#fff0d9")
    hills(cr, camx, "#c5a46e", 450, .15, .5)
    cr.save(); cr.translate(-camx * .4, 0)
    for x in (100, 1000):
        rrect(cr, x, 150, 150, 330, 6); fill_ink(cr, hexc("#f5deb3"), 6); cr.arc(x + 75, 150, 75, math.pi, 0); fill_ink(cr, hexc("#ffcc80"), 6)
        cr.set_source_rgb(*hexc("#ffb300")); cr.rectangle(x + 70, 40, 10, 40); cr.fill()
    rrect(cr, 250, 230, 750, 250, 6); fill_ink(cr, hexc("#ffe0b2"), 6)
    cr.arc(625, 230, 140, math.pi, 0); fill_ink(cr, hexc("#ffcc80"), 6)
    for k in range(6):
        cr.save(); x = 300 + k * 120; rrect(cr, x, 320, 70, 160, 35); fill_ink(cr, hexc("#8d6e63"), 5); cr.restore()
    cr.restore()
    ground(cr, camx, "#e7d3a8", "#c9ae78", 500, dots=False)
    cr.save(); cr.translate(-camx, 0)
    for k in range(12): cr.set_source_rgba(.6, .1, .1, .9); cr.rectangle(k * 260 - 600, 590, 130, 40); cr.fill()  # carpet
    cr.restore()


def set_mountain(cr, camx, t, tod):
    sky(cr, tod, t, camx, "#79b8ef", "#eaf6ff")
    cr.save(); cr.translate(-camx * .12, 0)
    for x, h, w in ((-100, 330, 420), (300, 380, 480), (780, 300, 400), (1150, 360, 460)):
        cr.move_to(x - w / 2, 480); cr.line_to(x, 480 - h); cr.line_to(x + w / 2, 480); cr.close_path(); cr.set_source_rgb(.45, .5, .62); cr.fill()
        cr.move_to(x - w * .14, 480 - h * .72); cr.line_to(x, 480 - h); cr.line_to(x + w * .14, 480 - h * .72); cr.close_path(); cr.set_source_rgb(1, 1, 1); cr.fill()
    cr.restore()
    cr.save(); cr.translate(-camx * .5, 0)
    for k, x in enumerate(range(-200, 2300, 170)): tree(cr, x, 500, .7 + (k % 2) * .2, (.15, .42, .28), t, "pine")
    cr.restore()
    ground(cr, camx, "#8bc34a", "#689f38")


def set_cave(cr, camx, t, tod):
    cr.set_source_rgb(.16, .12, .14); cr.paint()
    cr.save(); cr.translate(-camx * .5, 0)
    for k in range(9):
        x = -300 + k * 260; cr.move_to(x, -10); cr.line_to(x + 60, 120 + (k % 3) * 40); cr.line_to(x + 120, -10); cr.close_path(); cr.set_source_rgb(.26, .2, .22); cr.fill()
    g = cairo.RadialGradient(640, 330, 30, 640, 330, 520); g.add_color_stop_rgba(0, 1, .75, .35, .35); g.add_color_stop_rgba(1, 0, 0, 0, 0); cr.set_source(g); cr.paint()
    for x in (180, 1100):
        cr.set_source_rgba(1, .7, .2, .2 + .08 * math.sin(t * 9 + x)); cr.arc(x, 260, 90, 0, 6.3); cr.fill()
        cr.set_source_rgb(1, .6, .1); cr.move_to(x - 14, 270); cr.curve_to(x - 20, 240, x + 4 * math.sin(t * 12), 210, x, 200); cr.curve_to(x + 20, 240, x + 14, 270, x, 278); cr.fill()
        cr.set_source_rgb(*INK); cr.rectangle(x - 5, 276, 10, 60); cr.fill()
    for k in range(5): cr.arc(400 + k * 110, 470, 26, 0, 6.3); fill_ink(cr, hexc(["#ffd54f", "#4dd0e1", "#ef5350", "#ba68c8", "#ffd54f"][k]), 4)  # gems
    cr.restore()
    ground(cr, camx, "#4e3f3a", "#2f2522", 500, dots=False)


def set_field(cr, camx, t, tod):
    sky(cr, tod, t, camx)
    hills(cr, camx, "#a5d66f", 430, .2, .7)
    cr.save(); cr.translate(-camx * .5, 0)
    for r in range(4):
        y = 440 + r * 18
        for k in range(30):
            x = -400 + k * 90 + (r % 2) * 45; sw = math.sin(t * 2 + k + r) * 5
            cr.set_source_rgb(*hexc(["#fbc02d", "#f9a825", "#c0ca33", "#d4e157"][r])); cr.set_line_width(5)
            for j in (-12, 0, 12): cr.move_to(x + j, y + 60); cr.line_to(x + j + sw, y); cr.stroke()
    rrect(cr, 1300, 330, 200, 150, 6); fill_ink(cr, hexc("#d7a86e"), 5); cr.move_to(1280, 335); cr.line_to(1400, 260); cr.line_to(1520, 335); cr.close_path(); fill_ink(cr, hexc("#fbc02d"), 5)
    cr.restore()
    ground(cr, camx, "#a1887f", "#8d6e63")
    cr.save(); cr.translate(-camx * .9, 0)  # scarecrow
    cr.set_source_rgb(*INK); cr.rectangle(-150, 330, 10, 200); cr.fill(); cr.rectangle(-210, 380, 130, 10); cr.fill()
    cr.arc(-145, 320, 30, 0, 6.3); fill_ink(cr, hexc("#ffe0b2"), 4); rrect(cr, -175, 380, 60, 70, 8); fill_ink(cr, hexc("#e53935"), 4)
    cr.restore()


def set_beach(cr, camx, t, tod):
    sky(cr, tod, t, camx, "#5fb8f0", "#e6f7ff")
    g = cairo.LinearGradient(0, 380, 0, 520); g.add_color_stop_rgb(0, .1, .55, .85); g.add_color_stop_rgb(1, .3, .8, .9); cr.set_source(g); cr.rectangle(-900, 380, 3200, 140); cr.fill()
    cr.set_source_rgba(1, 1, 1, .7); cr.set_line_width(5)
    for k in range(4):
        y = 470 + k * 12 + 4 * math.sin(t * 2 + k); cr.move_to(-900, y)
        for x in range(-900, 2300, 60): cr.line_to(x - camx * .3, y + 5 * math.sin(x * .05 + t * 3))
        cr.stroke()
    ground(cr, camx, "#ffe082", "#ffca28", 510)
    cr.save(); cr.translate(-camx * .85, 0)
    for x in (-150, 1350): tree(cr, x, 560, 1.1, (.2, .6, .3), t, "palm")
    for k, x in enumerate((300, 900)): cr.arc(x, 640, 20, math.pi, 0); fill_ink(cr, hexc(["#ff8a80", "#ffd180"][k]), 4)  # shells
    cr.restore()


def set_road(cr, camx, t, tod):
    sky(cr, tod, t, camx)
    hills(cr, camx, "#81c784", 420, .15, .8); hills(cr, camx, "#66bb6a", 460, .35, .5, 3)
    cr.save(); cr.translate(-camx * .6, 0)
    for k, x in enumerate(range(-300, 2400, 300)): tree(cr, x, 500, .75, (.25, .55, .28), t)
    cr.restore()
    ground(cr, camx, "#8d8d8d", "#6d6d6d", 500, dots=False)
    cr.set_source_rgb(*hexc("#7cb342")); cr.rectangle(-900, 500, 3200, 30); cr.fill()
    cr.set_source_rgb(1, 1, 1)
    for k in range(16): cr.rectangle((k * 180 - camx * 1.0) % 2700 - 450, 640, 100, 10); cr.fill()
    cr.save(); cr.translate(-camx, 0)
    rrect(cr, 1600, 380, 18, 140, 6); fill_ink(cr, hexc("#9e9e9e"), 4); rrect(cr, 1530, 330, 160, 70, 8); fill_ink(cr, hexc("#2e7d32"), 5)
    cr.restore()


def set_temple_town(cr, camx, t, tod):
    """a festival lane with lamps and rangoli (no specific religious site)"""
    sky(cr, tod, t, camx, "#88c6f5", "#ffeccc")
    cr.save(); cr.translate(-camx * .5, 0)
    for k in range(8):
        x = -300 + k * 280; col = ["#ffcc80", "#f8bbd0", "#c5e1a5", "#b3e5fc"][k % 4]
        rrect(cr, x, 300, 240, 200, 6); fill_ink(cr, hexc(col), 5)
        cr.move_to(x - 15, 305); cr.line_to(x + 255, 305); cr.line_to(x + 240, 270); cr.line_to(x, 270); cr.close_path(); fill_ink(cr, hexc("#d84315"), 5)
        rrect(cr, x + 90, 400, 60, 100, 30); fill_ink(cr, hexc("#6d4c41"), 4)
        for j in range(5):  # hanging lamps
            lx = x + 20 + j * 50; cr.set_source_rgb(*INK); cr.set_line_width(2); cr.move_to(lx, 270); cr.line_to(lx, 250); cr.stroke()
            cr.set_source_rgba(1, .75, .2, .35 + .25 * (tod != "day") + .1 * math.sin(t * 5 + j)); cr.arc(lx, 245, 16, 0, 6.3); cr.fill()
    cr.restore()
    ground(cr, camx, "#e6c08f", "#c79b62", 500, dots=False)
    cr.save(); cr.translate(-camx, 0)
    for x in range(-600, 2600, 700):  # rangoli
        for r, col in ((90, "#e91e63"), (64, "#ffc107"), (40, "#03a9f4"), (18, "#4caf50")):
            ellipse(cr, x, 640, r, r * .32); cr.set_source_rgb(*hexc(col)); cr.fill()
    cr.restore()


def set_home(cr, camx, t, tod): toon.set_home(cr, camx, t)
def set_village(cr, camx, t, tod):
    if tod == "day": return toon.set_village(cr, camx, t)
    toon.set_village(cr, camx, t)
    cr.save(); cr.rectangle(-900, -400, 3200, 900); cr.clip()
    cr.set_operator(cairo.OPERATOR_MULTIPLY); sky(cr, tod, t, camx); cr.restore()


SETS = {"village": set_village, "home": set_home, "jungle": set_jungle, "river": set_river, "city": set_city, "school": set_school,
        "market": set_market, "palace": set_palace, "mountain": set_mountain, "cave": set_cave, "field": set_field, "beach": set_beach,
        "road": set_road, "festival": set_temple_town}
INDOOR = {"home", "school", "cave"}


def light(cr, tod, set_name, w, h):
    """time-of-day colour grade over the whole frame (screen space)"""
    if tod == "night":
        cr.set_source_rgba(.05, .08, .28, .42 if set_name not in INDOOR else .25); cr.paint()
    elif tod == "evening":
        cr.set_source_rgba(1, .45, .15, .16); cr.paint()


def weather(cr, wx, t, w, h):
    if wx == "rain":
        cr.set_source_rgba(.75, .85, 1, .55); cr.set_line_width(2)
        rng = np.random.default_rng(int(t * 24) % 5)
        for k in range(160):
            x = (k * 53 + t * 380) % (w + 200) - 100; y = (k * 97 + t * 900) % (h + 100) - 50
            cr.move_to(x, y); cr.line_to(x - 9, y + 26); cr.stroke()
        cr.set_source_rgba(.2, .25, .35, .18); cr.paint()
    elif wx == "snow":
        cr.set_source_rgba(1, 1, 1, .9)
        for k in range(120):
            x = (k * 71 + 30 * math.sin(t + k) + t * 30) % w; y = (k * 37 + t * 80) % h
            cr.arc(x, y, 2 + k % 3, 0, 6.3); cr.fill()
    elif wx == "fog":
        for k in range(5):
            g = cairo.LinearGradient(0, h * .45 + k * 50, 0, h * .45 + k * 50 + 120); g.add_color_stop_rgba(0, 1, 1, 1, 0); g.add_color_stop_rgba(.5, 1, 1, 1, .16); g.add_color_stop_rgba(1, 1, 1, 1, 0)
            cr.set_source(g); cr.rectangle(0, 0, w, h); cr.fill()
    elif wx == "fireflies":
        for k in range(26):
            x = (k * 131 + 40 * math.sin(t * .7 + k)) % w; y = h * .3 + (k * 53 + 30 * math.cos(t * .9 + k)) % (h * .55)
            a = .5 + .5 * math.sin(t * 4 + k * 1.7); cr.set_source_rgba(1, 1, .5, .12 * a); cr.arc(x, y, 14, 0, 6.3); cr.fill()
            cr.set_source_rgba(1, 1, .6, .9 * a); cr.arc(x, y, 3, 0, 6.3); cr.fill()
    elif wx == "leaves":
        for k in range(24):
            x = (k * 89 + t * 60 + 40 * math.sin(t + k)) % w; y = (k * 61 + t * 70) % h
            cr.save(); cr.translate(x, y); cr.rotate(t * 2 + k); ellipse(cr, 0, 0, 10, 5); cr.set_source_rgba(.95, .6, .15, .85); cr.fill(); cr.restore()


# =====================================================================================
# sound
# =====================================================================================
_SFX = {}
def sfx(kind):
    if kind in _SFX: return _SFX[kind]
    base = ("whoosh", "boing", "thud", "pop", "slide", "ding", "badum", "sting")
    if kind in base: x = toon.sfx(kind)
    else:
        rng = np.random.default_rng(11); n = int(SR * {"thunder": 2.4, "magic": 1.4, "bonk": .4, "steps": 1.2, "door": .7, "birds": 2.0,
                                                    "cheer": 2.2, "splash": .9, "drum": 1.6, "gasp": .5, "tick": 1.0, "wind": 2.5}.get(kind, .5))
        t = np.arange(n) / SR
        if kind == "thunder":
            x = np.convolve(rng.uniform(-1, 1, n), np.ones(60) / 60, "same") * np.exp(-t * 1.3) * (1 + np.sin(t * 9) * .4)
        elif kind == "magic":
            x = sum(np.sin(2 * np.pi * f * t) * np.exp(-((t - d) * 7) ** 2) for f, d in ((880, .1), (1175, .3), (1480, .5), (1760, .7), (2350, .9)))
        elif kind == "bonk":
            x = np.sin(2 * np.pi * (500 * np.exp(-t * 8) + 150) * t) * np.exp(-t * 12)
        elif kind == "steps":
            x = np.zeros(n)
            for k in range(4):
                i = int(k * .3 * SR); m = min(n - i, int(.08 * SR)); x[i:i + m] += rng.uniform(-1, 1, m) * np.exp(-np.arange(m) / SR * 60)
        elif kind == "door":
            f = 180 + 120 * np.sin(t * 8); x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3) * .6 + rng.uniform(-1, 1, n) * np.exp(-(t - .6).clip(0) * 40) * (t > .6) * .8
        elif kind == "birds":
            x = np.zeros(n)
            for k in range(6):
                d = rng.uniform(0, 1.6); m = int(.12 * SR); i = int(d * SR); tt = np.arange(min(m, n - i)) / SR
                x[i:i + len(tt)] += np.sin(2 * np.pi * (3000 + 1500 * np.sin(tt * 90)) * tt) * np.sin(np.pi * tt / .12) * .5
        elif kind == "cheer":
            x = np.convolve(rng.uniform(-1, 1, n), np.ones(8) / 8, "same") * np.sin(np.pi * t / t[-1]) * (1 + .3 * np.sin(t * 13))
        elif kind == "splash":
            x = np.convolve(rng.uniform(-1, 1, n), np.ones(4) / 4, "same") * np.exp(-t * 5)
        elif kind == "drum":
            x = np.zeros(n)
            for k in range(8):
                i = int(k * .19 * SR); tt = np.arange(n - i) / SR; x[i:] += np.sin(2 * np.pi * 90 * tt) * np.exp(-tt * 14) * (1.0 if k % 4 == 0 else .6)
        elif kind == "gasp":
            x = np.convolve(rng.uniform(-1, 1, n), np.ones(20) / 20, "same") * np.sin(np.pi * t / t[-1]) ** 2
        elif kind == "tick":
            x = np.zeros(n)
            for k in range(4): i = int(k * .25 * SR); m = min(240, n - i); x[i:i + m] += np.sin(2 * np.pi * 2400 * np.arange(m) / SR) * np.exp(-np.arange(m) / 40)
        elif kind == "wind":
            x = np.convolve(rng.uniform(-1, 1, n), np.ones(90) / 90, "same") * (0.6 + .4 * np.sin(t * 1.7)) * np.sin(np.pi * t / t[-1])
        else:
            x = np.zeros(n)
        x = x.astype(np.float32); x = x / max(1e-6, np.abs(x).max()) * .6
    _SFX[kind] = x; return x


SFX_KINDS = ("whoosh", "boing", "thud", "pop", "slide", "ding", "badum", "sting", "thunder", "magic", "bonk", "steps", "door", "birds", "cheer",
             "splash", "drum", "gasp", "tick", "wind")
MOODS = {  # music cue per sequence mood -> bgm.compose preset + settings
    "comedy": ("comedy", [0, 2, 4, 7, 9], 116), "happy": ("comedy", [0, 2, 4, 7, 9], 100), "adventure": ("comedy", [0, 2, 4, 5, 7, 9, 11], 126),
    "action": ("comedy", [0, 3, 5, 7, 10], 146), "tense": ("focus", [0, 3, 5, 7, 8, 10], 78), "mystery": ("focus", [0, 1, 3, 5, 7, 8, 10], 70),
    "emotional": ("bhakti", [0, 2, 3, 5, 7, 8, 10], 66), "sad": ("bhakti", [0, 2, 3, 5, 7, 8, 10], 60), "calm": ("bhakti", [0, 2, 4, 7, 9], 72),
    "romantic": ("bhakti", [0, 2, 4, 5, 7, 9, 11], 70), "festive": ("comedy", [0, 2, 4, 5, 7, 9], 120), "victory": ("comedy", [0, 2, 4, 7, 9], 132),
}


def music_cue(mood, seconds, seed):
    import bgm
    preset, scale, bpm = MOODS.get(mood, MOODS["happy"])
    rng = np.random.default_rng(seed)
    cfg = {"scale": scale, "sa": float(rng.choice([130.8, 146.8, 164.8])), "bpm": bpm, "tabla": mood in ("festive",), "rain": False,
           "pal": bgm.PALETTES["comedy"][0], "petals": 8, "vstyle": "bounce"}
    bed = bgm.compose(preset, seconds / 60 + .1, rng, cfg).astype(np.float32)
    if bed.ndim > 1: bed = bed.mean(1)
    return bed


# =====================================================================================
# direction: screenplay -> timeline of beats with stage positions and camera
# =====================================================================================
EXPRS = {"neutral", "happy", "laugh", "sad", "angry", "shock", "worry", "evil", "proud", "cry"}
ACTS = {"none", "walk_in", "walk_out", "run", "jump", "dance", "point", "think", "cry", "fight", "fall", "hug", "cheer", "sneak", "wave", "bow", "sleep", "shiver"}
FX = {"sparkle", "dust", "confetti", "speed", "smoke", "anger", "bulb", "sweat", "steam", "burst", "hearts", "lightning", "stars", "magic", "zzz", "question", "exclaim"}


def stage_x(n):
    return {1: [640], 2: [450, 830], 3: [340, 640, 940], 4: [270, 520, 770, 1020], 5: [220, 430, 640, 850, 1060]}.get(n, [180 + i * 920 / max(1, n - 1) for i in range(n)])


def clean_text(s):
    s = str(s or "").strip()
    s = re.sub(r"[\*_#`\"“”]", "", s); s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[A-Za-z]{3,}", lambda m: m.group(0) if len(m.group(0)) > 12 else m.group(0), s)
    return s[:260]


def plan_film(script, cast):
    """flatten sequences -> scenes -> beats; validates everything the writer gave"""
    seqs = []
    for qi, q in enumerate(script.get("sequences") or []):
        mood = str(q.get("mood") or "happy").lower(); mood = mood if mood in MOODS else "happy"
        scenes = []
        for sc in q.get("scenes") or []:
            st_ = str(sc.get("set") or q.get("set") or "village").lower(); st_ = st_ if st_ in SETS else "village"
            tod = str(sc.get("tod") or q.get("tod") or "day").lower(); tod = tod if tod in ("day", "evening", "night") else "day"
            wx = str(sc.get("wx") or sc.get("weather") or "none").lower(); wx = wx if wx in ("rain", "snow", "fog", "fireflies", "leaves") else ""
            on = [c for c in (sc.get("cast") or []) if c in cast][:5]
            beats = []
            for b in sc.get("beats") or []:
                if not isinstance(b, dict): continue
                who = str(b.get("w") or b.get("who") or "").lower()
                say = clean_text(b.get("s") or b.get("say") or "")
                if re.search(r"[\u0600-\u06FF]", say): say = ""  # never speak / show Urdu-script text
                if who not in cast and who != "narr": who = "narr" if say else ""
                if who and who != "narr" and who not in on:
                    if len(on) < 5: on.append(who)
                    else: who = "narr"
                e = str(b.get("e") or "neutral").lower(); e = e if e in EXPRS else "neutral"
                a = str(b.get("a") or "none").lower(); a = a if a in ACTS else "none"
                fx = [x for x in str(b.get("f") or "").replace(",", " ").split() if x.split(":")[0] in FX][:2]
                sx = [x for x in str(b.get("x") or "").replace(",", " ").split() if x in SFX_KINDS][:2]
                cam = str(b.get("c") or "").lower()
                tgt = str(b.get("to") or "").lower(); tgt = tgt if tgt in cast else ""
                hold = str(b.get("h") or "").lower(); hold = hold if hold in PROPS else ""
                if not say and a == "none" and not fx: continue
                if len(beats) > 60: break
                beats.append(dict(who=who, say=say, expr=e, act=a, fx=fx, sx=sx, cam=cam, to=tgt, hold=hold,
                                  burst=clean_text(b.get("bt") or "")[:18]))
            if beats and on is not None:
                scenes.append(dict(set=st_, tod=tod, wx=wx, cast=on or [], beats=beats))
        if scenes: seqs.append(dict(title=clean_text(q.get("title") or f"भाग {qi + 1}")[:60], mood=mood, scenes=scenes))
    return seqs


class Film:
    def __init__(self, script, out, minutes_cap=None):
        self.script = script; self.out = out
        self.cast = make_cast(script.get("cast"))
        self.seqs = plan_film(script, self.cast)
        if minutes_cap:  # quick tests: keep only the first sequences
            self.seqs = self.seqs[:max(1, int(minutes_cap))]
        self.title = clean_text(script.get("title") or "नई कार्टून फ़िल्म")[:60]
        self.rng = random.Random(script.get("seed") or len(self.title))
        self.beats = []; self.chapters = []; self.cues = []

    # ---------- audio ----------
    def voice_line(self, who, text):
        c = self.cast.get(who) if who != "narr" else dict(voice=self.script.get("narrator_voice") or "hf_alpha", pitch=1.0, speed=1.0)
        a = toon.tts(text, c["voice"], c.get("speed", 1.0), c.get("pitch", 1.0))
        return a

    def build_timeline(self):
        t = 0.0; B = self.beats; R = self.rng
        lead = [c for c in self.cast.values()][:4]
        # ---- opening: studio sting, title, cast intro ----
        B.append(dict(kind="logo", t0=t, dur=4.2, sfx=[("sting", .2), ("magic", .4)])); t += 4.2
        B.append(dict(kind="title", t0=t, dur=6.0, text=self.title, sub=clean_text(self.script.get("tagline") or "")[:70], sfx=[("drum", .1), ("whoosh", .2)])); t += 6.0
        if lead:
            B.append(dict(kind="castintro", t0=t, dur=2.2 * len(lead), cast=[c["id"] for c in lead], sfx=[("pop", .3 + i * 2.2) for i in range(len(lead))])); t += 2.2 * len(lead)
        half = sum(len(sc["beats"]) for q in self.seqs for sc in q["scenes"]) / 2; done = 0; interval = False
        for qi, q in enumerate(self.seqs):
            self.chapters.append((t, q["title"])); q_t0 = t
            if qi > 0: B.append(dict(kind="chapter", t0=t, dur=2.6, text=q["title"], sfx=[("whoosh", .1)])); t += 2.6
            for si, sc in enumerate(q["scenes"]):
                on = sc["cast"]; xs = stage_x(len(on)); pos = {w: xs[i] for i, w in enumerate(on)}
                facing = {w: (1 if pos[w] < 640 else -1) for w in on}
                if len(on) == 1: facing[on[0]] = 1 if R.random() < .5 else -1
                scene = dict(set=sc["set"], tod=sc["tod"], wx=sc["wx"], pos=pos, face=facing, cast=on, cx0=R.uniform(-60, 60), q=qi)
                # establishing shot
                est = dict(kind="beat", t0=t, dur=2.4 if si == 0 else 1.6, scene=scene, who="", say="", expr="neutral", act="none", fx=[],
                           sfx=[("birds" if sc["tod"] == "day" and sc["set"] not in INDOOR else "wind" if sc["wx"] in ("snow", "fog") else "whoosh", 0)],
                           cam=("est", 640 + scene["cx0"], 360, 1.0, 1.07), trans="fade" if si == 0 else "cut")
                if sc["wx"] == "rain": est["sfx"] = [("thunder", .2)]
                B.append(est); t += est["dur"]
                last_spk = None; shot_n = 0
                for bi, b in enumerate(sc["beats"]):
                    e = dict(kind="beat", t0=t, scene=scene, **b)
                    if b["say"]:
                        e["audio"] = self.voice_line(b["who"] or "narr", b["say"])
                        e["dur"] = len(e["audio"]) / SR + (.28 if R.random() < .7 else .5)
                    else:
                        e["dur"] = {"fight": 2.2, "dance": 3.0, "run": 2.0, "fall": 1.6, "jump": 1.4, "hug": 2.2, "walk_in": 2.2, "walk_out": 2.2,
                                    "cheer": 1.8, "sleep": 2.4}.get(b["act"], 1.5)
                    # camera choice: varied like a film editor would cut
                    spk = b["who"] if b["who"] in pos else None
                    kind = b["cam"]
                    if kind not in ("wide", "close", "two", "pan", "shake", "zoom", "low", "high"):
                        r = R.random()
                        if spk is None: kind = "wide"
                        elif b["expr"] in ("shock", "cry", "angry", "evil") and r < .65: kind = "close"
                        elif last_spk and last_spk != spk and r < .45: kind = "two"
                        elif r < .62: kind = "medium"
                        elif r < .82: kind = "close"
                        else: kind = "wide"
                    e["cam"] = self.camera(kind, spk, last_spk, scene, b)
                    e["trans"] = "cut"; shot_n += 1
                    if b["act"] in ("walk_in",) and spk: e["move"] = (spk, pos[spk] + (-700 if facing[spk] > 0 else 700), pos[spk])
                    if b["act"] in ("walk_out", "run") and spk:
                        d = 1 if facing[spk] > 0 else -1
                        e["move"] = (spk, pos[spk], pos[spk] + d * (900 if b["act"] == "run" else 700))
                    if b["act"] == "hug" and spk and b.get("to") in pos:
                        e["move"] = (spk, pos[spk], pos[b["to"]] - (110 if pos[b["to"]] > pos[spk] else -110))
                    for x in b["sx"]: e.setdefault("sfx_t", []).append((x, .05))
                    if b["act"] in ("walk_in", "walk_out", "sneak") and not b["sx"]: e.setdefault("sfx_t", []).append(("steps", .1))
                    if b["act"] in ("fight", "fall") and not b["sx"]: e.setdefault("sfx_t", []).extend([("bonk", .2), ("thud", .8)])
                    if b["act"] == "jump": e.setdefault("sfx_t", []).append(("boing", .05))
                    if any(x.startswith("magic") for x in b["fx"]): e.setdefault("sfx_t", []).append(("magic", .05))
                    if any(x.startswith("lightning") for x in b["fx"]): e.setdefault("sfx_t", []).append(("thunder", .05))
                    B.append(e); t += e["dur"]; done += 1
                    if spk: last_spk = spk
                    # an exit leaves the stage for the rest of the scene; a walk-in arrives
                    if b["act"] in ("walk_out", "run") and spk:
                        newpos = dict(scene["pos"]); newpos.pop(spk, None)
                        scene = dict(scene, pos=newpos, cast=[w for w in scene["cast"] if w != spk])
                if not interval and done >= half:
                    interval = True
                    B.append(dict(kind="interval", t0=t, dur=5.0, sfx=[("sting", .1), ("drum", .5)])); t += 5.0
            self.cues.append((q_t0, t, q["mood"]))
        moral = clean_text(self.script.get("moral") or "")[:120]
        B.append(dict(kind="end", t0=t, dur=9.0, text=moral, sfx=[("sting", .2), ("cheer", .8)])); t += 9.0
        self.total = t + .6
        log(f"timeline: {len(B)} beats, {self.total / 60:.1f} min, {len(self.seqs)} sequences")

    def camera(self, kind, spk, last, scene, b):
        pos = scene["pos"]; R = self.rng
        x = pos.get(spk, 640) if spk else 640
        if kind == "close": return ("static", x + R.uniform(-20, 20), 285 + R.uniform(-12, 8), 1.75 + R.uniform(-.1, .15), 1.0)
        if kind == "medium": return ("drift", x + R.uniform(-60, 60), 330, 1.38 + R.uniform(-.06, .08), 1.03)
        if kind == "two" and last in pos: return ("drift", (x + pos[last]) / 2, 345, 1.22, 1.03)
        if kind == "pan": return ("pan", x - 220, 350, 1.25, x + 120)
        if kind == "zoom": return ("zoomin", x, 300, 1.1, 1.9)
        if kind == "shake": return ("shake", x, 330, 1.35, 1.0)
        if kind == "low": return ("drift", x, 260, 1.45, 1.02)
        if kind == "high": return ("drift", x, 410, 1.15, 1.02)
        return ("drift", 640 + scene.get("cx0", 0) * .5, 360, 1.0 + R.uniform(0, .06), 1.04)

    def mix_audio(self):
        n = int(self.total * SR) + SR
        voice = np.zeros(n, np.float32); fxa = np.zeros(n, np.float32)
        for e in self.beats:
            i = int(e["t0"] * SR)
            if e.get("audio") is not None: voice[i:i + len(e["audio"])] += e["audio"][:n - i]
            for k, at in (e.get("sfx") or []) + (e.get("sfx_t") or []):
                s = sfx(k); j = int((e["t0"] + at) * SR)
                if j < n: fxa[j:j + len(s)] += s[:n - j]
        import voicefx
        log("voice clean")
        voice = voicefx.clean(voice, SR)
        bed = np.zeros(n, np.float32)
        cues = [(0.0, self.cues[0][0] if self.cues else self.total, "festive")] + self.cues + [(self.cues[-1][1] if self.cues else 0, self.total, "victory")]
        for k, (a, b, mood) in enumerate(cues):
            if b - a < 1: continue
            m = music_cue(mood, b - a + 3, 1000 + k)
            i = int(a * SR); seg = m[:n - i]
            fade = int(1.5 * SR)
            if len(seg) > 2 * fade: seg[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
            bed[i:i + len(seg)] += seg
            log(f"music cue {k}: {mood} {(b - a) / 60:.1f} min")
        mix = voice + fxa * .65 + voicefx.mix_bed(voice, bed, SR, 17, 9)
        mix = (mix / max(1e-6, np.abs(mix).max()) * .92).astype(np.float32)
        self.venv = np.abs(voice); self.mix = mix
        sf.write(f"{self.out}/mix.wav", mix, SR)

    # ---------- frames ----------
    def setup_frames(self):
        self.t0s = [e["t0"] for e in self.beats]
        self.cache = {}

    def surf(self, key, *a, **k):
        if key not in self.cache:
            if len(self.cache) > 60: self.cache.clear()
            self.cache[key] = text_surface(*a, **k)
        return self.cache[key]

    def paint_text(self, cr, s, x, y, alpha=1.0, center=True):
        cr.save(); cr.translate(x, y); cr.scale(1 / S, 1 / S)
        cr.set_source_surface(s, -s.get_width() / 2 if center else 0, 0); cr.paint_with_alpha(alpha); cr.restore()

    def frame(self, tt, cr, vert=False):
        w, h = (720, 1280) if vert else (LW, LH)
        i = max(0, bisect.bisect_right(self.t0s, tt) - 1); e = self.beats[i]; lt = tt - e["t0"]
        cr.save(); cr.scale(S, S)
        k = e["kind"]
        if k == "beat": self.draw_beat(cr, e, tt, lt, vert, w, h)
        else: self.draw_card(cr, e, tt, lt, vert, w, h)
        # transitions: fade in from black at scene starts, quick dip at chapter cards
        if e.get("trans") == "fade" and lt < .5: cr.set_source_rgba(0, 0, 0, 1 - ease(lt / .5)); cr.paint()
        nxt = self.beats[i + 1] if i + 1 < len(self.beats) else None
        rem = e["t0"] + e["dur"] - tt
        if nxt is not None and (nxt.get("trans") == "fade" or nxt["kind"] in ("chapter", "interval", "end")) and rem < .45:
            cr.set_source_rgba(0, 0, 0, ease(1 - rem / .45)); cr.paint()
        if not vert or True:
            brand = self.surf("brand", "Global Movie Studio", int(24 * S), (255, 255, 255), int(4 * S), (30, 30, 30))
            self.paint_text(cr, brand, w - 14 - brand.get_width() / S, 10, .8, center=False)
        cr.restore()

    def draw_beat(self, cr, e, tt, lt, vert, w, h):
        sc = e["scene"]; mode, cx, cy, z, z2 = e["cam"]; u = lt / max(.01, e["dur"])
        if mode == "drift" or mode == "est": z = z + (z2 - z) * ease(u); cx += math.sin(tt * .3) * 8
        elif mode == "pan": cx = cx + (z2 - cx) * ease(u); z = 1.25
        elif mode == "zoomin": z = z + (z2 - z) * ease(min(1, lt / .6))
        sh = (1.0 if mode == "shake" else 0) * max(0, 1 - lt / .8)
        if e.get("act") in ("fight", "fall") or any(f.startswith("lightning") for f in e.get("fx", [])): sh = max(sh, .7 * max(0, 1 - lt / .7))
        cr.save()
        if vert: cr.translate(360, 640); cr.scale(z * 1.25, z * 1.25)
        else: cr.translate(640, 360); cr.scale(z, z)
        cr.translate(-cx + math.sin(tt * 60) * sh * 12, -cy + math.cos(tt * 47) * sh * 9)
        SETS[sc["set"]](cr, cx - 640, tt, sc["tod"])
        amp = float(self.venv[int(tt * SR):int(tt * SR) + SR // FPS].mean()) if int(tt * SR) < len(self.venv) else 0
        pos = dict(sc["pos"]); mv = e.get("move")
        order = sorted(pos.items(), key=lambda kv: kv[1])
        for who, x in order:
            c = self.cast[who]; s = c["size"]; y = 610
            fc = sc["face"].get(who, 1)
            st = dict(face=fc, t=tt, blink=1.0 if (tt + hash(who) % 7 * .37) % 3.4 < .12 else 0, expr="neutral")
            if e.get("to") == who or (e.get("who") in pos and e["who"] != who): st["look"] = 1 if pos.get(e.get("who"), 640) > x else -1
            if e["who"] == who:
                st["expr"] = e["expr"]; act = e["act"]
                if e.get("hold"): st["hold"] = e["hold"]
                if e.get("say"):
                    st["talk"] = min(1, amp / .05); st["arms"] = (12 + 30 * abs(math.sin(tt * 3)), 70 + 40 * math.sin(tt * 2.3)); st["bob"] = abs(math.sin(tt * 6)) * min(1, amp / .05) * .6
                if mv and mv[0] == who:
                    q = ease(min(1, lt / max(.01, e["dur"] * (.9 if act != "hug" else .6)))); x = mv[1] + (mv[2] - mv[1]) * q
                    st["face"] = 1 if mv[2] > mv[1] else -1
                    if q < 1: st["walk"] = tt; st["bob"] = abs(math.sin(tt * (22 if act == "run" else 14))); st["wspeed"] = 16 if act == "run" else 9
                if act == "jump": st["lift"] = abs(math.sin(min(1, lt / .9) * math.pi)) * 140; st["squash"] = -.3 if lt < .9 else 0
                elif act == "dance": st["arms"] = (90 + 60 * math.sin(tt * 6), 90 - 60 * math.sin(tt * 6)); st["bob"] = abs(math.sin(tt * 7)); st["tilt"] = .12 * math.sin(tt * 3.5)
                elif act == "point": st["arms"] = (12, 100); st["lean"] = 1
                elif act == "think": st["arms"] = (12, 140); st["look"] = -fc
                elif act == "cheer": st["arms"] = (160 + 10 * math.sin(tt * 10), 160 - 10 * math.sin(tt * 10)); st["lift"] = abs(math.sin(tt * 8)) * 25
                elif act == "fight": st["arms"] = (90 + 50 * math.sin(tt * 18), 90 - 50 * math.sin(tt * 18)); st["lean"] = 2; x += math.sin(tt * 18) * 14
                elif act == "fall": st["tilt"] = -fc * min(1.35, lt * 3); st["expr"] = "shock"
                elif act == "wave": st["arms"] = (12, 150 + 20 * math.sin(tt * 12))
                elif act == "bow": st["lean"] = 2; st["tilt"] = fc * .25
                elif act == "sneak": st["lean"] = 1.5; st["walk"] = tt * .5; st["squash"] = .2
                elif act == "shiver": x += math.sin(tt * 40) * 4; st["arms"] = (40, 40)
                elif act == "sleep": st["blink"] = 1.0; st["tilt"] = fc * .15
                elif act == "cry": st["expr"] = "cry"
                elif act == "hug" and lt > e["dur"] * .6: st["arms"] = (120, 120)
            else:
                # listeners react a little: idle breathing, glance, mirror strong emotions
                st["bob"] = .15 * abs(math.sin(tt * 1.6 + x))
                if e["expr"] in ("shock",) and e["who"] in pos: st["expr"] = "shock" if hash(who) % 2 else "worry"
                elif e["expr"] in ("laugh",) and e["who"] in pos: st["expr"] = "happy"
                elif e["act"] == "dance" and e["who"] in pos: st["bob"] = abs(math.sin(tt * 7)) * .6; st["arms"] = (40, 40 + 30 * math.sin(tt * 6))
                elif e["act"] == "cheer" and e["who"] in pos: st["arms"] = (150, 150); st["expr"] = "happy"
            cr.save(); cr.translate(x, y); cr.scale(s, s); draw_person(cr, c, st); cr.restore()
            if e["who"] == who:
                for f in e.get("fx", []):
                    kind = f.split(":")[0]
                    if kind in ("anger", "sweat", "bulb", "steam", "hearts", "zzz", "question", "exclaim", "stars"): self.fx(cr, kind, x + 70 * s * (1 if kind != "sweat" else .9), y - 430 * s, lt, s)
                    elif kind in ("sparkle", "magic"): self.fx(cr, kind, x, y - 250 * s, lt, s)
                    elif kind in ("dust", "smoke"): self.fx(cr, kind, x, y - 20, lt, s)
                    elif kind == "speed": self.fx(cr, kind, x, y - 250 * s, lt, s)
        if e.get("act") == "fight" and e.get("to") in pos:
            self.fx(cr, "smoke", (pos[e["who"]] + pos[e["to"]]) / 2 if e["who"] in pos else 640, 480, lt % .6, 1.3)
        for f in e.get("fx", []):
            if f.split(":")[0] == "confetti": toon.vfx(cr, "confetti", 0, 0, lt)
        cr.restore()
        light(cr, sc["tod"], sc["set"], w, h)
        if sc["wx"]: weather(cr, sc["wx"], tt, w, h)
        for f in e.get("fx", []):
            if f.startswith("lightning") and lt < .5 and int(lt * 20) % 3 != 2: cr.set_source_rgba(1, 1, 1, .55 * (1 - lt / .5)); cr.paint()
        for f in e.get("fx", []):  # comic burst: screen space, upper corner away from the speaker's face
            if f.split(":")[0] != "burst": continue
            txt = f.split(":", 1)[1] if ":" in f else (e.get("burst") or "")
            ti = self.surf(("fx", txt), txt, int(60 * S), (220, 20, 40), int(6 * S), (255, 255, 255)) if txt else None
            side = -1 if pos.get(e["who"], 640) >= cx else 1
            bx = w / 2 + side * (w * .3 if not vert else w * .18); by = h * (.2 if not vert else .16)
            s_ = pop(lt / .3) * .8; cr.save(); cr.translate(bx, by); cr.rotate(-.08 * side); cr.scale(s_, s_)
            toon.vfx(cr, "burst", 0, 0, 1.0, 1.0)
            if ti is not None: self.paint_text(cr, ti, 0, -ti.get_height() / S / 2)
            cr.restore()
        # subtitles
        if e.get("say"):
            nm = "" if e["who"] in ("narr", "") else self.cast[e["who"]]["name"] + ": "
            mw = (640 if vert else 1120) * S
            ss = self.surf(("say", id(e), vert), nm + e["say"], int((44 if vert else 36) * S), (255, 255, 255), int(5 * S), (20, 20, 30), maxw=int(mw))
            sw_, sh_ = ss.get_width() / S, ss.get_height() / S; yy = (h - 28 - sh_) if not vert else 1030
            cr.set_source_rgba(0, 0, 0, .38); rrect(cr, w / 2 - sw_ / 2 - 12, yy - 6, sw_ + 24, sh_ + 12, 16); cr.fill()
            self.paint_text(cr, ss, w / 2, yy)
        g = cairo.RadialGradient(w / 2, h / 2, 200, w / 2, h / 2, 900 if not vert else 1000)
        g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, .36); cr.set_source(g); cr.paint()

    def fx(self, cr, kind, x, y, lt, s=1.0):
        if kind in ("sparkle", "steam", "bulb", "sweat", "anger", "dust", "smoke", "speed"): return toon.vfx(cr, kind, x, y, lt, s)
        if kind == "hearts":
            for k in range(4):
                q = (lt * .8 + k / 4) % 1; hx, hy = x + math.sin(k * 2 + lt * 3) * 30, y - q * 120
                cr.save(); cr.translate(hx, hy); cr.scale(.6 + q * .4, .6 + q * .4); cr.move_to(0, 12)
                cr.curve_to(-30, -12, -12, -34, 0, -16); cr.curve_to(12, -34, 30, -12, 0, 12); cr.set_source_rgba(1, .25, .45, 1 - q); cr.fill(); cr.restore()
        elif kind == "zzz":
            for k in range(3):
                q = (lt * .6 + k / 3) % 1; tz = self.surf(("z",), "Z", int(40 * S), (255, 255, 255), int(4 * S), (40, 40, 90))
                self.paint_text(cr, tz, x + q * 50, y - q * 100, 1 - q)
        elif kind in ("question", "exclaim"):
            ch = "?" if kind == "question" else "!"; tz = self.surf(("q", ch), ch, int(90 * S), (255, 220, 40), int(7 * S), (90, 20, 20))
            sc_ = pop(lt / .3); cr.save(); cr.translate(x, y - 20 * math.sin(lt * 5)); cr.scale(sc_, sc_); self.paint_text(cr, tz, 0, -40); cr.restore()
        elif kind == "stars":
            for k in range(5):
                a = lt * 4 + k * 1.26; sx, sy = x - 70 + math.cos(a) * 60, y + 40 + math.sin(a) * 18
                cr.set_source_rgb(1, .9, .2); cr.move_to(sx, sy - 12)
                for j in range(1, 10): r = 12 if j % 2 == 0 else 5; b = -math.pi / 2 + j * math.pi / 5; cr.line_to(sx + math.cos(b) * r, sy + math.sin(b) * r)
                cr.close_path(); cr.fill()
        elif kind == "magic":
            for k in range(18):
                a = k * .35 + lt * 2.5; r = 40 + (lt * 120 + k * 13) % 160
                cr.set_source_rgba(.6 + .4 * math.sin(k), .5, 1, max(0, .9 - r / 220)); cr.arc(x + math.cos(a) * r, y + math.sin(a) * r * .7, 5 + k % 4, 0, 6.3); cr.fill()
            toon.vfx(cr, "sparkle", x, y, lt, s)

    def draw_card(self, cr, e, tt, lt, vert, w, h):
        k = e["kind"]; cxm = w / 2
        g = cairo.RadialGradient(cxm, h / 2, 40, cxm, h / 2, 900)
        pal = {"logo": ((.08, .05, .2), (0, 0, 0)), "title": ((1, .55, .1), (.55, .05, .25)), "chapter": ((.12, .1, .3), (.02, .02, .08)),
               "interval": ((.95, .3, .2), (.35, .02, .15)), "end": ((.2, .5, .9), (.05, .08, .3)), "castintro": ((1, .85, .35), (.95, .4, .2))}[k]
        g.add_color_stop_rgb(0, *pal[0]); g.add_color_stop_rgb(1, *pal[1]); cr.set_source(g); cr.paint()
        cr.set_source_rgba(1, 1, 1, .1)
        for j in range(16):
            a0 = j * math.pi / 8 + tt * .15; cr.move_to(cxm, h / 2); cr.arc(cxm, h / 2, 1600, a0, a0 + math.pi / 16); cr.close_path(); cr.fill()
        if k == "logo":
            a = ease(lt / .8) * (1 - ease((lt - 3.4) / .8))
            t1 = self.surf("logo1", "Global Movie Studio", int(84 * S), (255, 215, 90), int(8 * S), (60, 20, 10), fname="YatraOne-Regular.ttf", maxw=int((w - 80) * S))
            t2 = self.surf("logo2", "प्रस्तुत करता है", int(46 * S), (255, 255, 255), int(5 * S), (30, 10, 40), maxw=int((w - 80) * S))
            sc_ = .85 + .15 * ease(lt / 1.2); cr.save(); cr.translate(cxm, h / 2 - 60); cr.scale(sc_, sc_); self.paint_text(cr, t1, 0, -t1.get_height() / S / 2, a); cr.restore()
            self.paint_text(cr, t2, cxm, h / 2 + 30, a * ease((lt - .9) / .6))
            toon.vfx(cr, "sparkle", cxm, h / 2 - 60, lt, 1.6)
        elif k == "title":
            ts = self.surf(("title", vert), e["text"], int((110 if not vert else 96) * S), (255, 255, 255), int(11 * S), (140, 10, 50), fname="YatraOne-Regular.ttf", maxw=int((w - 100) * S))
            s_ = pop(lt / .5); cr.save(); cr.translate(cxm, h / 2 - 40); cr.scale(s_, s_); self.paint_text(cr, ts, 0, -ts.get_height() / S / 2); cr.restore()
            if e.get("sub"):
                ss = self.surf(("tsub", vert), e["sub"], int(44 * S), (255, 236, 60), int(6 * S), (90, 10, 40), maxw=int((w - 120) * S))
                self.paint_text(cr, ss, cxm, h / 2 + 90 + (200 if vert else 0), ease((lt - .9) / .6))
            toon.vfx(cr, "confetti", 0, 0, lt)
        elif k == "castintro":
            n = len(e["cast"]); j = min(n - 1, int(lt / 2.2)); q = lt - j * 2.2; c = self.cast[e["cast"][j]]
            st = dict(face=1, t=tt, expr="happy" if c["role"] != "villain" else "evil", arms=(40, 150), blink=0)
            x = -300 + (cxm + 300) * ease(q / .5)
            cr.save(); cr.translate(x - 120 if not vert else cxm, (h - 70) if not vert else h * .62); cr.scale(1.15 * c["size"], 1.15 * c["size"]); draw_person(cr, c, st); cr.restore()
            nm = self.surf(("cn", c["id"]), c["name"], int(96 * S), (255, 255, 255), int(9 * S), (120, 20, 40), fname="YatraOne-Regular.ttf")
            role = {"hero": "हीरो", "villain": "खलनायक", "friend": "दोस्त", "elder": "बड़े", "comic": "मस्ती का बादशाह", "helper": "मददगार"}.get(c["role"], "")
            self.paint_text(cr, nm, (cxm + 220) if not vert else cxm, (h / 2 - 80) if not vert else 220, ease((q - .3) / .4))
            if role:
                rs = self.surf(("cr", c["id"]), role, int(48 * S), (255, 236, 60), int(6 * S), (80, 20, 60))
                self.paint_text(cr, rs, (cxm + 220) if not vert else cxm, (h / 2 + 40) if not vert else 340, ease((q - .5) / .4))
        elif k in ("chapter", "interval", "end"):
            txt = {"chapter": e.get("text", ""), "interval": "इंटरवल", "end": "समाप्त"}[k]
            ts = self.surf(("c", k, txt, vert), txt, int((84 if k == "chapter" else 120) * S), (255, 255, 255), int(9 * S), (40, 10, 70), fname="YatraOne-Regular.ttf", maxw=int((w - 100) * S))
            s_ = pop(lt / .4); cr.save(); cr.translate(cxm, h / 2 - (60 if k == "end" else 20)); cr.scale(s_, s_); self.paint_text(cr, ts, 0, -ts.get_height() / S / 2); cr.restore()
            sub = {"interval": "थोड़ा रुकिए... कहानी अभी बाकी है!", "end": e.get("text") or "", "chapter": ""}[k]
            if sub:
                ss = self.surf(("cs", k, vert), ("सीख: " + sub) if k == "end" and sub else sub, int(44 * S), (255, 236, 60), int(6 * S), (60, 10, 60), maxw=int((w - 140) * S))
                self.paint_text(cr, ss, cxm, h / 2 + 60, ease((lt - .6) / .5))
            if k == "end":
                cs = self.surf("subs", "पसंद आई तो लाइक करें, सब्सक्राइब करें — रोज़ नई कार्टून फ़िल्म!", int(36 * S), (255, 255, 255), int(5 * S), (20, 20, 60), maxw=int((w - 140) * S))
                self.paint_text(cr, cs, cxm, h - 120, ease((lt - 2) / .6)); toon.vfx(cr, "confetti", 0, 0, lt)

    # ---------- render ----------
    def render_range(self, path, t0, t1, vert=False):
        ww, hh = (int(720 * S), int(1280 * S)) if vert else (OW, OH)
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, ww, hh); cr = cairo.Context(surf)
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{ww}x{hh}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-preset", os.environ.get("TF_PRESET", "veryfast"), "-crf", os.environ.get("TF_CRF", "20"), "-pix_fmt", "yuv420p",
                              "-threads", "2", "-g", "96", path], stdin=subprocess.PIPE)
        n0, n1 = int(round(t0 * FPS)), int(round(t1 * FPS))
        tk = time.time()
        for f in range(n0, n1):
            self.frame(f / FPS, cr, vert); surf.flush(); p.stdin.write(bytes(surf.get_data()))
            if (f - n0) % 4800 == 4799: log(f"chunk {os.path.basename(path)}: {(f - n0 + 1) / (n1 - n0) * 100:.0f}% ({(f - n0 + 1) / (time.time() - tk):.1f} fps)")
        p.stdin.close(); p.wait()
        if p.returncode: raise RuntimeError("ffmpeg chunk failed " + path)

    def render_parallel(self, path, t0, t1, vert=False, procs=None):
        procs = procs or max(1, (os.cpu_count() or 2))
        span = t1 - t0; parts = []
        bounds = [t0 + span * i / procs for i in range(procs + 1)]
        bounds = [round(b * FPS) / FPS for b in bounds]
        pids = []
        for i in range(procs):
            cp = f"{self.out}/_chunk_{'v' if vert else 'h'}{i:02d}.mp4"; parts.append(cp)
            pid = os.fork()
            if pid == 0:
                try:
                    os.nice(2); self.render_range(cp, bounds[i], bounds[i + 1], vert); os._exit(0)
                except Exception as ex:
                    print("chunk fail", i, ex, flush=True); os._exit(1)
            pids.append(pid)
        bad = 0
        for pid in pids:
            _, stt = os.waitpid(pid, 0); bad += stt != 0
        if bad: raise RuntimeError(f"{bad} render chunk(s) failed")
        lst = f"{self.out}/_list.txt"; open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
        wav = f"{self.out}/_a_{'v' if vert else 'h'}.wav"; sf.write(wav, self.mix[int(t0 * SR):int(t1 * SR)], SR)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                            "-shortest", "-movflags", "+faststart", path], capture_output=True, text=True)
        for p in parts + [lst, wav]:
            try: os.remove(p)
            except OSError: pass
        if r.returncode: raise RuntimeError("concat failed: " + r.stderr[-400:])

    def short_window(self):
        """the Short: a lively 50 s stretch (comedy / action / adventure) from the first half"""
        best = None
        for a, b, mood in self.cues:
            if mood in ("comedy", "action", "adventure", "festive") and b - a > 60: best = (a + 3, min(b, a + 3 + 52)); break
        return best or (self.cues[0][0] + 2, self.cues[0][0] + 54) if self.cues else (0, min(self.total, 55))

    def thumbnail(self, path):
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, OW, OH); cr = cairo.Context(surf); cr.scale(S, S)
        sc = next((sc for q in self.script.get("sequences", []) for sc in q.get("scenes", []) if sc.get("set") in SETS), {"set": "village"})
        cr.save(); cr.translate(640, 360); cr.scale(1.05, 1.05); cr.translate(-640, -360); SETS[sc["set"]](cr, 0, 3.0, "day"); cr.restore()
        cr.set_source_rgba(0, 0, 0, .25); cr.paint()
        good = [c for c in self.cast.values() if c["role"] != "villain"]; bad = [c for c in self.cast.values() if c["role"] == "villain"][:1]
        plan = ([(good[1], 640, "happy", 1.15)] if len(good) > 1 else []) + ([(good[0], 290, "laugh", 1.5)] if good else []) + \
               ([(bad[0], 1000, "evil", 1.45)] if bad else ([(good[2], 990, "shock", 1.35)] if len(good) > 2 else []))
        for c, x, ex, sc_ in plan:
            st = dict(face=1 if x <= 640 else -1, expr=ex, arms=(40, 150) if x != 640 else (20, 30), blink=0, t=1)
            cr.save(); cr.translate(x, 900 if x != 640 else 840); cr.scale(sc_ * c["size"], sc_ * c["size"]); draw_person(cr, c, st); cr.restore()
        txt = clean_text(self.script.get("thumb_text") or self.title)[:28]
        for fs in (112, 96, 84, 72):
            ts = text_surface(txt, int(fs * S), (255, 255, 255), int(12 * S), (150, 10, 40), fname="YatraOne-Regular.ttf", maxw=int(1220 * S))
            if ts.get_height() / S < fs * 1.9: break
        cr.set_source_rgba(0, 0, 0, .25); rrect(cr, 30, 14, 1220, ts.get_height() / S + 12, 24); cr.fill()
        self.paint_text(cr, ts, 640, 20); ty = 20 + ts.get_height() / S + 4
        bs = text_surface("पूरी हिंदी कार्टून फ़िल्म", int(52 * S), (255, 236, 60), int(7 * S), (120, 10, 50))
        cr.set_source_rgba(.85, .05, .15, .92); rrect(cr, 640 - bs.get_width() / S / 2 - 14, ty, bs.get_width() / S + 28, bs.get_height() / S + 8, 14); cr.fill()
        self.paint_text(cr, bs, 640, ty + 4)
        surf.flush()
        a = np.ndarray((OH, OW, 4), np.uint8, surf.get_data())
        import cv2; cv2.imwrite(path, a[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 90])

    def stills(self):
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, OW, OH); cr = cairo.Context(surf)
        import cv2
        for k, tt in enumerate(np.linspace(1, self.total - 1, 16)):
            self.frame(float(tt), cr); surf.flush(); a = np.ndarray((OH, OW, 4), np.uint8, surf.get_data()); cv2.imwrite(f"{self.out}/still_{k:02d}.jpg", a[..., :3])


def chapters_text(film):
    out = []
    for t, name in film.chapters:
        t = int(t); out.append(f"{t // 3600}:{(t % 3600) // 60:02d}:{t % 60:02d} {name}" if t >= 3600 else f"{t // 60:02d}:{t % 60:02d} {name}")
    if out: out[0] = "00:00 " + out[0].split(" ", 1)[1]
    return "\n".join(out)


def main():
    sp, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
    script = json.load(open(sp, encoding="utf-8"))
    cap = None
    if "--minutes" in sys.argv: cap = float(sys.argv[sys.argv.index("--minutes") + 1])
    film = Film(script, out, minutes_cap=cap)
    prog = {"stage": "voice", "started": time.time()}
    json.dump(prog, open(f"{out}/progress.json", "w"))
    film.build_timeline(); film.mix_audio(); film.setup_frames()
    if "--stills" in sys.argv:
        film.stills(); film.thumbnail(f"{out}/thumbnail.jpg"); return
    prog.update(stage="render", minutes=round(film.total / 60, 1), voice_s=int(time.time() - T0)); json.dump(prog, open(f"{out}/progress.json", "w"))
    film.thumbnail(f"{out}/thumbnail.jpg")
    t1 = time.time(); film.render_parallel(f"{out}/video.mp4", 0, film.total); log(f"film rendered in {(time.time() - t1) / 60:.1f} min")
    a, b = film.short_window(); film.render_parallel(f"{out}/short.mp4", a, b, vert=True); log("short rendered")
    os.remove(f"{out}/mix.wav")
    names = [c["name"] for c in film.cast.values()]
    title = (script.get("yt_title") or f"{film.title} | पूरी हिंदी कार्टून फ़िल्म | Hindi Cartoon Movie")[:100]
    desc = (clean_text(script.get("logline") or "")[:400] + "\n\n" +
            (("इस फ़िल्म की सीख: " + clean_text(script.get("moral"))[:200] + "\n\n") if script.get("moral") else "") +
            "अध्याय:\n" + chapters_text(film) + "\n\n" +
            f"किरदार: {', '.join(names)}\n\nGlobal Movie Studio की ओरिजिनल हिंदी कार्टून फ़िल्म — रोज़ एक नई पूरी फ़िल्म। "
            "कहानी, किरदार और संगीत हमारे अपने हैं; एनीमेशन और आवाज़ें AI और कंप्यूटर से बनी हैं।\n"
            "#HindiCartoon #CartoonMovie #HindiKahani #KidsMovie #GlobalMovieStudio")
    tags = [str(x)[:30] for x in (script.get("tags") or [])][:12] + ["hindi cartoon movie", "cartoon movie hindi", "hindi cartoon", "kids movie hindi",
                                                                   "hindi kahani", "cartoon film", "moral story hindi", "Global Movie Studio"]
    meta = {"id": os.path.basename(out.rstrip("/")), "kind": "toonfilm", "title": title, "desc": desc[:4900], "tags": tags,
            "short_title": (clean_text(script.get("short_title") or film.title)[:80] + " 😂 #Shorts")[:100],
            "short_desc": f"{film.title} — पूरी फ़िल्म चैनल पर देखिए!\n#Shorts #HindiCartoon #CartoonMovie",
            "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"}, "ai": True, "duration": round(film.total, 1),
            "minutes": round(film.total / 60, 1), "chapters": chapters_text(film),
            "made_in_s": int(time.time() - T0)}
    json.dump(meta, open(f"{out}/meta.json", "w"), ensure_ascii=False, indent=1)
    prog.update(stage="done", made_in_s=int(time.time() - T0)); json.dump(prog, open(f"{out}/progress.json", "w"))
    log("DONE", meta["minutes"], "min")


if __name__ == "__main__":
    main()

"""GLOBAL FUNN Live News — maker v3: a ~30 minute rolling bulletin, refreshed every 30 minutes, for the 24x7 live stream.

The engine's newsdesk (tools/gfstudio/newsdesk.py) researches each story with Gemini from several outlets' headlines and
serves the rundown at ENGINE_URL/api/news/feed. Here every story becomes its own broadcast segment (anchor voice,
Wikimedia photo with slow camera move, sliding lower-third, category tag, ticker, LIVE badge, news music bed) and is
cached, so each half hour only the NEW stories are rendered. The bulletin = intro with headlines + all story segments +
outro, joined without re-encoding (all segments share the v1 stream format), then swapped in as /data/current.mp4;
the streamer keeps looping it, so the live channel always shows the latest ~30 minutes of news.
Uses the graphics/photo helpers of maker_v2 (/m2.py in the container).
"""
import os, sys, json, time, glob, subprocess, datetime as dt, urllib.request, hashlib, random
sys.path.insert(0, "/"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import m2 as v2  # maker_v2 helpers (fonts, photos, graphics): /m2.py in the gfnews container
except ImportError: import maker_v2 as v2  # running from the repo (engine livetv)

ENGINE = os.environ.get("ENGINE_URL", "http://201.18.192.185:8090").rstrip("/")
EVERY = int(os.environ.get("EVERY_MIN", "30"))
UPLOAD_ONLY = os.environ.get("UPLOAD_ONLY") == "1"  # no live stream: build only the bulletin that is uploaded, not the 27-story loop
W, H = v2.W, v2.H
P = v2.P; F = v2.F; text = v2.text; wrap = v2.wrap; GOLD, NAVY, RED, WHITE, INK = v2.GOLD, v2.NAVY, v2.RED, v2.WHITE, v2.INK
CATC = {"देश": (214, 30, 40), "धनबाद": (200, 110, 0), "झारखंड": (0, 150, 110), "कारोबार": (0, 110, 200), "खेल": (230, 120, 0), "टेक": (130, 60, 220), "दुनिया": (0, 140, 170)}
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-r", "30", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
       "-b:v", "1500k", "-maxrate", "1500k", "-bufsize", "3000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
       "-video_track_timescale", "15360"]
log = v2.log


def feed():
    try:
        with urllib.request.urlopen(ENGINE + "/api/news/feed", timeout=30) as r: d = json.loads(r.read())
        if len(d.get("stories", [])) >= 3: return d["stories"]
    except Exception as e: log("engine feed", e)
    return [{"id": hashlib.md5(it["head"].encode()).hexdigest()[:10], "cat": "देश", "kicker": "बड़ी खबर", "head": it["head"],
             "body": f"{it['head']}। यह खबर {it['src']} के हवाले से है।", "place": "", "src": it["src"], "at": ""} for it in v2.headlines()]


def kok():
    from kokoro_onnx import Kokoro
    if not hasattr(kok, "k"): kok.k = Kokoro(P("models/kokoro-v1.0.onnx"), P("models/voices-v1.0.bin"))
    return kok.k


def speak(text_, path, seed):
    """anchor voice + soft news bed, ducked under the voice; stereo wav"""
    import numpy as np, soundfile as sf
    a, sr = kok().create(v2.clean(text_), voice=v2.VOICE, speed=1.04, lang="hi")
    a = np.concatenate([np.zeros(int(sr * .5), a.dtype), a, np.zeros(int(sr * .8), a.dtype)]).astype(np.float32)
    n = len(a); t = np.arange(n) / sr; rnd = random.Random(seed)
    root = rnd.choice((55, 58.27, 61.74))  # owner 30 Dec 2026: nothing struck or ticking under the voice, only a slow soft pad
    bed = (sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate((root * 2, root * 3, root * 4))) * (.5 + .5 * np.sin(2 * np.pi * t / 16)) * .045).astype(np.float32)
    env = np.convolve(np.abs(a), np.ones(sr // 5) / (sr // 5), "same"); env = env / (env.max() + 1e-9)
    bed *= (1 - .6 * np.clip(env * 4, 0, 1))
    mix = np.tanh((a / (np.abs(a).max() + 1e-9) * .9 + bed * .5) * 1.1) * .9
    fade = np.minimum(1, np.minimum(t / .3, (t[-1] - t) / .5)); mix *= fade
    sf.write(path, np.stack([mix, mix], 1), sr)
    return n / sr


def live_mark(d, stamp):
    """the LIVE sign belongs to the live stream only; an uploaded bulletin shows its date and time"""
    if not UPLOAD_ONLY:
        d.rounded_rectangle([W - 150, 14, W - 24, 52], 9, fill=RED); text(d, (W - 98, 13), "LIVE", F(28, 800), WHITE)
    text(d, (W - (24 if UPLOAD_ONLY else 170), 22), stamp, F(22, 600), WHITE, anchor="ra")


def pill(d, x, y, t, f, c, right=False):
    """small print that stays readable on a bright picture"""
    w = int(v2.tlen(d, t, f)); a = x - w if right else x; h = f.size + 14; d.rounded_rectangle([a - 10, y - 2, a + w + 10, y - 2 + h], 7, fill=(4, 12, 36, 190)); text(d, (x, y), t, f, c, anchor="ra" if right else "la")


def credit_overlay(credit):
    """'symbolic picture' and its maker: segment() shows it only while that picture is on the screen, never over our own fact cards"""
    from PIL import Image, ImageDraw
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    pill(d, W - 40, 78, "प्रतीकात्मक दृश्य", F(20, 600), (240, 240, 240), True); pill(d, W - 40, 114, credit[:80], F(16, 500), (220, 225, 235), True); return o


def story_overlay(s, ph, stamp):
    from PIL import Image, ImageDraw
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    d.rectangle([0, 0, W, 64], fill=(5, 12, 34, 235)); d.rectangle([0, 62, W, 66], GOLD)
    text(d, (24, 10), "GLOBAL FUNN", F(36, 800), GOLD); text(d, (300, 20), "LIVE NEWS" if not UPLOAD_ONLY else "NEWS", F(24, 600), WHITE)
    live_mark(d, stamp)
    cc = CATC.get(s.get("cat"), RED)
    hf = F(40, 800); lines = wrap(d, s["head"], hf, W - 130)[:2]
    top = H - 150 - 52 * len(lines)
    kt = (s.get("kicker") or s.get("cat") or "खबर")[:18]; kw = int(v2.tlen(d, kt, F(28, 800))) + 40
    d.rounded_rectangle([40, top - 58, 40 + kw, top - 8], 10, fill=cc); text(d, (40 + kw // 2, top - 33), kt, F(28, 800), WHITE, anchor="mm")
    d.rounded_rectangle([50 + kw, top - 52, 50 + kw + 150, top - 14], 9, fill=(4, 12, 36, 220)); text(d, (50 + kw + 75, top - 33), s.get("cat", ""), F(22, 700), GOLD, anchor="mm")
    d.rounded_rectangle([40, top, W - 40, H - 128], 16, fill=(4, 12, 36, 212)); d.rectangle([40, top, 50, H - 128], cc)
    y = top + 14
    for ln in lines: text(d, (72, y), ln, hf, WHITE); y += 52
    pill(d, 72, H - 122, "स्रोत: " + s.get("src", "")[:60], F(22, 600), (225, 232, 245))
    pill(d, W - 30, H - 84, "AI एंकर आवाज़ | रिपोर्ट: कई स्रोतों की हेडलाइन पर आधारित", F(16, 500), (200, 208, 225), True)
    return o


def headline_overlay(stories, stamp, title):
    from PIL import Image, ImageDraw
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    d.rectangle([0, 0, W, 64], fill=(5, 12, 34, 235)); d.rectangle([0, 62, W, 66], GOLD)
    text(d, (24, 10), "GLOBAL FUNN", F(36, 800), GOLD); text(d, (300, 20), "LIVE NEWS" if not UPLOAD_ONLY else "NEWS", F(24, 600), WHITE)
    live_mark(d, stamp)
    n_ = min(7, len(stories)); d.rounded_rectangle([70, 100, W - 70, 220 + 56 * n_], 22, fill=(4, 12, 36, 220), outline=GOLD, width=2)
    d.rounded_rectangle([100, 122, 520, 176], 12, GOLD); text(d, (310, 149), title, F(30, 800), INK, anchor="mm")
    y = 200
    for s in stories[:7]:
        line = wrap(d, s["head"], F(27, 600), W - 300)[0]; cc = CATC.get(s.get("cat"), RED)
        d.rounded_rectangle([108, y + 6, 196, y + 36], 7, fill=cc); text(d, (152, y + 21), s.get("cat", "")[:6], F(18, 800), WHITE, anchor="mm")
        text(d, (212, y), line + (" …" if len(line) < len(s["head"]) else ""), F(27, 600), WHITE); y += 56
    return o


TRANS = ["fade", "smoothleft", "circleopen", "dissolve", "slideup", "smoothright", "radial", "wipeleft"]




WEAK = {"india", "indian", "people", "street", "view", "with", "from", "city", "close", "aerial", "crowd", "news", "building", "road", "night", "outdoor", "background"}


# things at home that stock sites offer for 'pipe', 'fire' or 'water': shown with a news story they mislead (2 Jan 2027: a bathroom drain under a burst ash pipe)
HOUSE = ("bathroom", "shower", "sink", "drain", "faucet", "bathtub", "toilet", "campfire", "bonfire", "fireplace", "candle", "barbecue", "toy", "cartoon", "animation", "kitchen", "aquarium")


ABROAD = ("korea", "seoul", "japan", "tokyo", "china", "chinese", "hong kong", "thailand", "bangkok", "vietnam", "new york", "london", "europe", "germany", "berlin", "russia", "moscow", "ukraine", "turkey", "usa", "america")  # another country's street is no picture of a story from India


def fits(query, title):
    """the picture's own title must name the thing that was searched (the same rule as in newsdesk.py)"""
    import re as _re
    w = [x for x in _re.findall(r"[a-z]+", query.lower()) if len(x) > 2]; strong = [x for x in w if x not in WEAK]; t = title.lower().replace("_", " ")
    hit = lambda x: _re.search(r"\b" + _re.escape(x[:-1] if x.endswith("s") and len(x) > 4 else x), t)
    if any(_re.search(r"\b" + h, t) and h not in query.lower() for h in HOUSE + ABROAD): return False
    return bool(strong) and all(hit(x) for x in strong[:2])


def commons_still(q, used):
    """a free-licensed photo whose own title names the place or thing of the story, never one shown in the last days"""
    import re as _re, html as _h
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=30&prop=imageinfo"
           "&iiprop=url|size|mime|extmetadata&iiurlwidth=1920&gsrsearch=" + urllib.parse.quote(q + " filetype:bitmap"))
    pages = sorted((v2.get_json(api).get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]; url = ii.get("thumburl")
        if not url or url in used or ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < 1100: continue
        if not 1.2 <= ii["width"] / max(1, ii["height"]) <= 2.2 or not fits(q, p.get("title", "")): continue
        md = ii.get("extmetadata") or {}; lic = _re.sub("<[^>]+>", "", (md.get("LicenseShortName") or {}).get("value", "")).strip()
        if not _re.search(r"(?i)cc|public domain|pd", lic): continue
        artist = _re.sub(r"\s+", " ", _h.unescape(_re.sub("<[^>]+>", "", (md.get("Artist") or {}).get("value", "")))).strip()[:40]
        return {"url": url, "credit": f"{artist or 'Wikimedia Commons'} / {lic} / Wikimedia Commons"}
    return None


def fact_cards(s, tag):
    """the story's own facts as designed pictures, one per fact (that fact lit up): used instead of photos that have nothing to do with the news"""
    from PIL import Image, ImageDraw
    BW, BH = 1472, 828; cc = CATC.get(s.get("cat"), RED); seed = int(s.get("id", "0")[:6] or "0", 16); out = []
    pts = [p for p in (s.get("points") or []) if p][:3] or [s.get("head", "")]
    top = tuple(int(c * .62 + 10) for c in cc); low = tuple(int(top[j] * .25 + NAVY[j] * .9) for j in range(3)); ox, oy = 96, 54  # the part of the picture that is seen starts here
    for n in range(len(pts)):
        im = Image.new("RGB", (BW, BH)); d = ImageDraw.Draw(im)
        for y in range(BH):
            q = y / BH; d.line([(0, y), (BW, y)], fill=tuple(int(top[j] * (1 - q) + low[j] * q) for j in range(3)))
        for j in range(5):
            x = (seed * 37 + j * 331) % (BW + 300) - 100; c = tuple(min(255, int(top[i] * 1.12) + 6) for i in range(3)); d.polygon([(x, 0), (x + 70, 0), (x - 190, 560), (x - 260, 560)], fill=c)
        size = 54 if max(len(p) for p in pts) < 34 else 44; rows = [wrap(d, p, F(size, 800), 1010)[:2] for p in pts]; lh = int(size * 1.35)
        hs = [len(r) * lh + 34 for r in rows]; y = oy + 150 + max(0, (370 - sum(hs) - 14 * (len(hs) - 1)) // 2)
        for k, r in enumerate(rows):
            on = k == n; x0, x1 = ox + 100, ox + 1180
            d.rounded_rectangle([x0, y, x1, y + hs[k]], 16, fill=WHITE if on else tuple(int(v * .55) for v in top)); d.rounded_rectangle([x0, y, x0 + 14, y + hs[k]], 7, fill=GOLD)
            for m_, ln in enumerate(r): text(d, (x0 + 44, y + 12 + m_ * lh), ln, F(size, 800), INK if on else (225, 228, 238))
            y += hs[k] + 14
        path = P(f"work/f_{tag}_{n}.jpg"); im.save(path, quality=95); out.append({"type": "card", "path": path, "credit": ""})
    return out


def commons_video(q, used, dst):
    """a short moving shot from a free-licensed Wikimedia Commons video (CC / public domain): searched by topic, an 8 second
    piece cut straight from the 480p/360p transcode over HTTP (no full download), credited on screen"""
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=15"
           "&prop=videoinfo&viprop=url|size|mime|derivatives|extmetadata&gsrsearch=" + urllib.parse.quote(q + " filetype:video"))
    import re as _re, html as _h
    pages = list((v2.get_json(api).get("query") or {}).get("pages", {}).values()); random.shuffle(pages)
    for p in pages:
        vi = (p.get("videoinfo") or [{}])[0]; url = vi.get("url", "")
        if not fits(q, p.get("title", "")): continue
        if not url or url in used or (vi.get("width") or 0) < 400: continue
        d = float(vi.get("duration") or 0)
        if d and d < 4: continue
        md = vi.get("extmetadata") or {}
        lic = _re.sub("<[^>]+>", "", (md.get("LicenseShortName") or {}).get("value", "")).strip()
        if not _re.search(r"(?i)cc|public domain|pd", lic): continue
        der = [x for x in (vi.get("derivatives") or []) if "webm" in (x.get("type") or "") or "mp4" in (x.get("type") or "")]
        der = sorted(der, key=lambda x: abs((x.get("height") or 0) - 480))
        src = (der[0]["src"] if der else url)
        ss = max(0.0, random.uniform(0.1, 0.6) * (d - 9)) if d > 12 else 0
        r = subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-user_agent", v2.UA, "-ss", f"{ss:.1f}", "-t", "8", "-i", src, "-an",
                            "-vf", "scale=1408:792:force_original_aspect_ratio=increase,crop=1408:792,fps=30", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "23", "-pix_fmt", "yuv420p", dst], capture_output=True, timeout=180)
        if r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 30000:
            used.add(url)
            artist = _re.sub(r"\s+", " ", _h.unescape(_re.sub("<[^>]+>", "", (md.get("Artist") or {}).get("value", "")))).strip()[:30]
            return {"type": "clip", "path": dst, "credit": f"वीडियो: {artist or 'Wikimedia Commons'} / {lic}"}
    return None


def visuals(s, i, used):
    """up to 3 pictures that belong to this story: matching clips, a photo of its place or thing, and its own facts.
    No general 'city traffic' pictures any more: what does not match is left out and the fact card takes its time on screen"""
    out = []; tag = s.get("id", str(i))
    for k, u in enumerate(s.get("clips") or []):
        if u in used: continue
        try:
            dst = P(f"work/c_{tag}_{k}.mp4")
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r, open(dst, "wb") as f: f.write(r.read())
            used.add(u); out.append({"type": "clip", "path": dst, "credit": "वीडियो: Pixabay"})
        except Exception as e: log("clip", repr(e)[:100])
        if len(out) >= 2: break
    qs = ([s["place"]] if s.get("place") else []) + [q for q in (s.get("shots") or []) if q]
    for k, q in enumerate(qs):
        if len(out) >= 2: break
        try:
            ph = commons_still(q, used)
            if ph:
                dst = P(f"work/p_{tag}_{k}.jpg")
                with urllib.request.urlopen(urllib.request.Request(ph["url"], headers={"User-Agent": v2.UA}), timeout=30) as r, open(dst, "wb") as f: f.write(r.read())
                used.add(ph["url"]); ph["path"] = dst; g = P(f"work/g_{tag}_{k}.jpg"); v2.background(ph, i * 10 + k).save(g, quality=92)
                out.append({"type": "img", "path": g, "credit": ph["credit"]}); continue
            v = commons_video(q, used, P(f"work/cv_{tag}_{k}.mp4"))
            if v: out.append(v)
        except Exception as e: log("shot", q, repr(e)[:100])
        time.sleep(.5)
    cards = fact_cards(s, tag)  # picture, fact, picture, fact ...
    return [x for pair in zip(out, cards) for x in pair] + out[len(cards):] + cards[len(out):]


def segment(key, voice_text, vis, ov, ticker_items, seed):
    """one film-style news segment: several moving shots (stock video / photos with camera moves) joined by cinematic
    transitions, colour grade + vignette, sliding lower-third, ticker, blinking LIVE — cached by key"""
    out = P(f"seg/{key}.mp4")
    if os.path.exists(out): return out
    os.makedirs(P("seg"), exist_ok=True); w = P(f"work/{key}")
    os.makedirs(w, exist_ok=True)
    dur = speak(voice_text, f"{w}/a.wav", seed)
    ov.save(f"{w}/ov.png"); tw = v2.ticker(ticker_items, f"{w}/tk.png"); v2.dot(f"{w}/dot.png")
    rnd = random.Random(seed); n = max(1, min(len(vis), max(2, int(dur // 3.5))))
    vis = vis[:n]; X = 0.6 if n > 1 else 0.0
    dk = dur / n + X * (n - 1) / n
    inputs, fc = [], ""
    for k, v in enumerate(vis):
        if v["type"] == "card":  # words stand still
            inputs += ["-loop", "1", "-t", f"{dk:.3f}", "-i", v["path"]]; fc += f"[{k}:v]fps=30,crop=1280:720:96:54,setsar=1,format=yuv420p[v{k}];"
        elif v["type"] == "clip":
            inputs += ["-stream_loop", "-1", "-t", f"{dk:.3f}", "-i", v["path"]]
            fc += (f"[{k}:v]fps=30,scale=1408:792:force_original_aspect_ratio=increase,crop=1408:792,"
                   f"crop=1280:720:x='64+64*sin(t/{2 + k})':y='36+20*cos(t/3)',setsar=1,format=yuv420p[v{k}];")
        else:
            dirx = rnd.choice((-1, 1)); inputs += ["-loop", "1", "-t", f"{dk:.3f}", "-i", v["path"]]
            x_expr = f"(iw-1280)/2+{dirx}*(iw-1280)/2*(t/{dk:.3f}-0.5)*1.7"
            fc += f"[{k}:v]fps=30,crop=1280:720:x='{x_expr}':y='(ih-720)/2+(ih-720)/2*(t/{dk:.3f}-0.5)',setsar=1,format=yuv420p[v{k}];"
    last = "v0"
    for k in range(1, n):
        tr = TRANS[(seed + k) % len(TRANS)]; off = k * dk - k * X
        fc += f"[{last}][v{k}]xfade=transition={tr}:duration={X}:offset={off:.3f}[x{k}];"; last = f"x{k}"
    b = n
    fc += (f"[{last}]eq=contrast=1.07:saturation=1.1,fade=in:st=0:d=0.35,fade=out:st={max(0, dur - 0.4):.2f}:d=0.4[bg];"
           f"[{b}:v]fps=30,format=rgba,fade=in:st=0.15:d=0.45:alpha=1[o];"
           f"[bg][o]overlay=x='if(lt(t,0.6),-120*(1-t/0.6),0)':y=0:shortest=1[v0o];"
           f"[{b + 1}:v]crop=1280:52:x='mod(t*120,{tw})':y=0[tk];[v0o][tk]overlay=0:{H - 52}:shortest=1[v1];"
           f"[{b + 2}:v]format=rgba[dt];[v1][dt]overlay=x={W - 141}:y=21:enable='{0 if UPLOAD_ONLY else 1}*lt(mod(t,1),0.6)',format=yuv420p[v]")
    shown = [(k, v["credit"]) for k, v in enumerate(vis) if v["type"] != "card" and v.get("credit")]; cin = []
    for j, (k, c) in enumerate(shown):
        credit_overlay(c).save(f"{w}/cr{j}.png"); a, z = k * (dk - X) + (X / 2 if k else 0), (k + 1) * (dk - X) + X / 2 if k < n - 1 else dur
        fc = fc[:-3] + f"[c{j}];[c{j}][{b + 4 + j}:v]overlay=0:0:enable='between(t,{a:.2f},{z:.2f})',format=yuv420p[v]"; cin += ["-i", f"{w}/cr{j}.png"]
    inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", f"{w}/ov.png", "-loop", "1", "-i", f"{w}/tk.png", "-loop", "1", "-i", f"{w}/dot.png", "-i", f"{w}/a.wav"] + cin
    cmd = (["nice", "-n", "15", "ffmpeg", "-y", "-loglevel", "error"] + inputs +
           ["-filter_complex", fc, "-map", "[v]", "-map", f"{b + 3}:a", "-t", f"{dur:.3f}"] + ENC + ["-f", "mp4", out + ".tmp"])
    subprocess.run(cmd, check=True); os.replace(out + ".tmp", out)
    for f in glob.glob(w + "/*"): os.remove(f)
    os.rmdir(w)
    for v in vis:
        try: os.remove(v["path"])
        except OSError: pass
    return out


def _bgfile(i):
    p = P(f"work/bg_{i}.jpg"); v2.background(None, i).save(p, quality=90); return p


def once():
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))); t0 = time.time()
    stories = feed()
    stamp = now.strftime("%d-%m-%Y %I:%M %p")
    heads = [{"head": s["head"]} for s in stories]
    used = set(); segs = []
    os.makedirs(P("work"), exist_ok=True)
    if not UPLOAD_ONLY:
        intro_txt = "नमस्कार, आप देख रहे हैं ग्लोबल फन लाइव न्यूज़। पेश हैं इस वक्त की बड़ी खबरें। " + "। ".join(s["head"] for s in stories[:5]) + "। अब विस्तार से।"
        ikey = "intro_" + now.strftime("%Y%m%d%H%M")
        segs.append(segment(ikey, intro_txt, visuals(stories[0], 0, used) if stories else [], headline_overlay(stories, stamp, "इस वक्त की बड़ी खबरें"), heads, 1))
        for i, s in enumerate(stories):
            try:
                key = "s2_" + s["id"]  # s2: segments with real moving footage
                vis = [] if os.path.exists(P(f"seg/{key}.mp4")) else visuals(s, i + 1, used)
                cr = next((v["credit"] for v in vis if v.get("credit")), "")
                others = [h for h in heads if h["head"] != s["head"]][:8]
                segs.append(segment(key, f"{s.get('kicker', '')}। {s['head']}। {s['body']}", vis,
                                    story_overlay(s, {"credit": cr} if cr else None, "अपडेट " + (s.get("at", "")[11:16] or stamp[-8:])), others, int(s["id"][:6], 16)))
            except Exception as e: log("story fail", s.get("id"), repr(e)[:200])
    if not UPLOAD_ONLY:
        segs.append(segment("outro_v3f", "ये थीं अभी की बड़ी खबरें। हर आधे घंटे नई और विस्तार से खबरों के लिए देखते रहिए ग्लोबल फन लाइव न्यूज़। धन्यवाद।",
                            [{"type": "img", "path": _bgfile(99)}, {"type": "img", "path": _bgfile(98)}], headline_overlay(stories, "GLOBAL FUNN", "देखते रहिए — लगातार अपडेट"), heads, 99))
    dur = 0.0
    if not UPLOAD_ONLY:
        lst = P("work/list.txt")
        with open(lst, "w") as f:
            for sp in segs: f.write(f"file '{sp}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", P("work/next.mp4")], check=True)
        os.replace(P("work/next.mp4"), P("current.mp4"))
    keep = {os.path.basename(x) for x in segs}
    for f in glob.glob(P("seg/*.mp4")):  # drop segments of stories that left the rundown (and old intros)
        if os.path.basename(f) not in keep and time.time() - os.path.getmtime(f) > 3 * 3600: os.remove(f)
    if not UPLOAD_ONLY:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", P("current.mp4")], capture_output=True, text=True).stdout or 0)
    fresh_info = {}
    try: fresh_info = fresh_bulletin(stories, segs, stamp, now)
    except Exception as e: log("fresh bulletin", repr(e)[:200])
    json.dump({"updated": now.isoformat(timespec="minutes"), "stories": [{"id": s["id"], "head": s["head"], "cat": s.get("cat"), "src": s.get("src")} for s in stories],
               "minutes": round(dur / 60, 1), "version": 3, "fresh": fresh_info}, open(P("status.json"), "w"), ensure_ascii=False)
    log(f"bulletin v3 ready: {len(stories)} stories, {dur / 60:.1f} min, made in {time.time() - t0:.0f}s")


# ---------- uploaded bulletins (owner 2 Jan 2027): logo first and straight into the news, no list of headlines; every two hours another
# bulletin about ONE subject. The main bulletin has two closed parts: first the country, then Dhanbad. ----------
FORMATS = {
    "main":    {"label": "MAIN", "hi": "राष्ट्रीय और धनबाद समाचार", "accent": (200, 30, 40), "cats": ("देश", "धनबाद")},
    "world":   {"label": "WORLD", "hi": "दुनिया की खबरें", "accent": (0, 130, 160), "cats": ("दुनिया",)},
    "kaam":    {"label": "KAAM KI KHABAR", "hi": "आपके काम की खबरें", "accent": (0, 140, 110), "cats": ()},
    "sports":  {"label": "SPORTS", "hi": "खेल समाचार", "accent": (220, 110, 0), "cats": ("खेल",)},
    "business": {"label": "BUSINESS", "hi": "कारोबार समाचार", "accent": (0, 100, 190), "cats": ("कारोबार",)},
    "tech":    {"label": "TECH", "hi": "टेक समाचार", "accent": (120, 60, 210), "cats": ("टेक",)},
    "jharkhand": {"label": "JHARKHAND", "hi": "झारखंड समाचार", "accent": (0, 150, 100), "cats": ("झारखंड",)},
    "vishesh": {"label": "VISHESH", "hi": "एक खबर, पूरी समझ", "accent": (170, 30, 90), "cats": ()},
}
PLAN = {0: "main", 2: "world", 4: "vishesh", 6: "main", 8: "kaam", 10: "sports", 12: "main", 14: "business", 16: "tech", 18: "main", 20: "jharkhand", 22: "vishesh"}
PART = {"देश": "राष्ट्रीय खबरें", "धनबाद": "धनबाद की खबरें"}
MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]


def slot_of(now):
    """the even hour this bulletin is for; it is made in the 45 minutes before"""
    t = now + dt.timedelta(minutes=45); return t.replace(hour=t.hour // 2 * 2, minute=0, second=0, microsecond=0)


def choose(new, hour):
    """(format, parts) for this hour. parts = [(heading, stories)]: never two subjects in one part. When the planned subject has too few
    fresh stories, the subject with the most takes the hour; None = nothing fresh enough, no bulletin"""
    by = lambda c, n: sorted((s for s in new if s.get("cat") == c), key=lambda s: -s.get("score", 3))[:n]
    def build(fmt):
        if fmt == "main":
            a, b = by("देश", 5), by("धनबाद", 5); return [(PART["देश"], a), (PART["धनबाद"], b)] if len(a) >= 3 and len(b) >= 2 else None
        if fmt == "vishesh":
            v = sorted((s for s in new if s.get("vishesh")), key=lambda s: -s.get("score", 3))[:1]; return [("", v)] if v else None
        if fmt == "kaam": x = sorted((s for s in new if s.get("tag") == "kaam"), key=lambda s: -s.get("score", 3))[:6]
        else: x = by(FORMATS[fmt]["cats"][0], 6)
        return [("", x)] if len(x) >= 4 else None
    first = PLAN[hour]; rest = sorted((f for f in FORMATS if f not in (first, "main", "vishesh", "kaam")), key=lambda f: -len(by(FORMATS[f]["cats"][0], 6)))
    for fmt in [first, "main"] + rest + ["kaam", "vishesh"]:
        p = build(fmt)
        if p: return fmt, p
    return None, []


def phrase(s, n=52):
    """the story as a complete phrase for a title; a headline is never cut in the middle of its sense"""
    t = s.get("yt") or ""
    if 12 <= len(t) <= n + 10: return t
    h = s.get("head", "").strip()
    if len(h) <= n + 10: return h
    for sep in (":", ";", "|", ",", " - "):  # the first complete part of a long headline
        x = h.split(sep)[0].strip()
        if 20 <= len(x) <= n + 10: return x
    return h[:n].rsplit(" ", 1)[0] + "…"


def title_of(fmt, parts, slot):
    """the news first, then what it is and when: that is what people search and read"""
    lead = parts[0][1][0]; day = f"{slot.day} {MONTHS[slot.month - 1]}"; h = slot.hour
    when = f"{day}, " + ("रात" if h < 4 or h >= 20 else "सुबह" if h < 12 else "दोपहर" if h < 16 else "शाम") + f" {h % 12 or 12} बजे"
    if fmt == "main": dh = phrase(parts[1][1][0], 40); dh = dh if "धनबाद" in dh else "धनबाद: " + dh
    if fmt == "vishesh": opts = [f"{lead['vishesh']['title']} | पूरी खबर आसान भाषा में | {day}", f"{lead['vishesh']['title']} | {day}"]
    elif fmt == "main": opts = [f"{phrase(lead)} | {dh} | {day}", f"{phrase(lead)} | राष्ट्रीय और धनबाद समाचार | {when}", f"{phrase(lead)} | धनबाद समाचार | {day}"]
    else: opts = [f"{phrase(lead)} | {FORMATS[fmt]['hi']} | {when}", f"{phrase(lead)} | {FORMATS[fmt]['hi']}"]
    return next((t for t in opts if len(t) <= 98), opts[-1][:98].rsplit(" ", 1)[0])


def logo_card(key, heading, sub, voice, accent, secs=2.4):
    """short opening with the channel logo, and the heading between two parts. No list of headlines"""
    from PIL import Image, ImageDraw
    out = P(f"seg/{key}.mp4")
    if os.path.exists(out): return out
    os.makedirs(P("seg"), exist_ok=True); S = 2; im = Image.new("RGB", (W * S, H * S)); d = ImageDraw.Draw(im)
    for y in range(H * S):
        q = y / (H * S); d.line([(0, y), (W * S, y)], fill=tuple(int(NAVY[j] * (1 - q * .55) + 4) for j in range(3)))
    d.polygon([(0, 0), (150 * S, 0), (40 * S, H * S), (0, H * S)], fill=accent); d.polygon([(165 * S, 0), (185 * S, 0), (75 * S, H * S), (55 * S, H * S)], fill=GOLD)
    cx, cy, r = W * S // 2, (235 if heading else 285) * S, 120 * S; w = 7 * S  # the channel's globe
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED); g = int(r * .62)
    d.ellipse([cx - g, cy - g, cx + g, cy + g], outline=WHITE, width=w); d.ellipse([cx - g // 2, cy - g, cx + g // 2, cy + g], outline=WHITE, width=w)
    d.line([(cx, cy - g), (cx, cy + g)], fill=WHITE, width=w); d.line([(cx - g, cy), (cx + g, cy)], fill=WHITE, width=w)
    for k in (-1, 1): d.line([(cx - int(g * .86), cy + k * g // 2), (cx + int(g * .86), cy + k * g // 2)], fill=WHITE, width=w)
    y = cy + r + 22 * S; f = F(62 * S, 900); text(d, (cx, y), "GLOBAL FUNN NEWS", f, GOLD, anchor="ma"); y += 92 * S
    if heading:
        f = F(72 * S, 900); tw = int(v2.tlen(d, heading, f)) + 90 * S; d.rounded_rectangle([cx - tw // 2, y, cx + tw // 2, y + 122 * S], 18 * S, fill=accent)
        text(d, (cx, y + 8 * S), heading, f, WHITE, anchor="ma"); y += 138 * S
    text(d, (cx, y), sub, F(30 * S, 700), WHITE, anchor="ma")
    w_ = P(f"work/{key}"); os.makedirs(w_, exist_ok=True); im.save(f"{w_}/c.jpg", quality=95); dur = max(secs, speak(voice, f"{w_}/a.wav", 5))
    subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", f"{dur:.3f}", "-i", f"{w_}/c.jpg", "-i", f"{w_}/a.wav",
                    "-vf", f"zoompan=z='1.10-0.10*min(1,on/18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30,format=yuv420p", "-af", "apad", "-t", f"{dur:.3f}"] + ENC + ["-f", "mp4", out + ".tmp"], check=True)
    os.replace(out + ".tmp", out)
    for x in glob.glob(w_ + "/*"): os.remove(x)
    os.rmdir(w_); return out


def badge(ov, fmt, part=""):
    """which bulletin and which part this story belongs to"""
    from PIL import ImageDraw
    f = FORMATS[fmt]; d = ImageDraw.Draw(ov); t = part or f["hi"]; w = int(v2.tlen(d, t, F(26, 800))) + 44
    d.rounded_rectangle([24, 84, 24 + w, 132], 10, fill=f["accent"]); text(d, (24 + w // 2, 108), t, F(26, 800), WHITE, anchor="mm")
    return ov


def thumb(fmt, lead, frame_src, out):
    """custom thumbnail: a frame of the bulletin, dark gradient, big format badge, the lead headline in 2 lines"""
    from PIL import Image, ImageDraw
    try: bg = Image.open(frame_src).convert("RGB").resize((1280, 720))
    except Exception: bg = v2.background(None, 7).convert("RGB")
    o = Image.new("RGBA", (1280, 720), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    for y in range(720): d.line([(0, y), (1280, y)], fill=(0, 0, 0, int(40 + 170 * (y / 720) ** 1.4)))
    f = FORMATS[fmt]
    d.rounded_rectangle([40, 40, 40 + 36 + int(v2.tlen(d, f["hi"], F(50, 900))), 130], 18, fill=f["accent"]); text(d, (58, 46), f["hi"], F(50, 900), WHITE); text(d, (1236, 60), "GLOBAL FUNN NEWS", F(34, 900), GOLD, anchor="ra")
    y = 720 - 60 - 2 * 92
    for ln in wrap(d, lead, F(76, 900), 1200)[:2]: text(d, (44, y), ln, F(76, 900), WHITE); y += 92
    d.rectangle([0, 712, 1280, 720], fill=f["accent"])
    Image.alpha_composite(bg.convert("RGBA"), o).convert("RGB").save(out, quality=90)


def make_short(fmt, seg, head, s):
    """YouTube Short (9:16, under a minute) from the bulletin's lead story: the story film in the middle over a blurred copy of
    itself, the format badge and headline on top, 'पूरी खबर चैनल पर' at the bottom"""
    from PIL import Image, ImageDraw
    f = FORMATS[fmt]; lab = PART.get(s.get("cat")) if fmt == "main" else f["hi"]; lab = lab or f["hi"]; o = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    d.rounded_rectangle([60, 150, 60 + 40 + int(v2.tlen(d, lab, F(52, 900))), 250], 20, fill=f["accent"]); text(d, (80, 160), lab, F(52, 900), WHITE)
    text(d, (1020, 175), "GLOBAL FUNN NEWS", F(36, 900), GOLD, anchor="ra")
    y = 300
    for ln in wrap(d, head, F(70, 900), 960)[:3]: text(d, (60, y), ln, F(70, 900), WHITE); y += 88
    d.rounded_rectangle([60, 1530, 1020, 1640], 24, fill=(4, 12, 36, 225), outline=GOLD, width=3)
    text(d, (540, 1585), "पूरा बुलेटिन इसी चैनल पर देखिए", F(46, 800), GOLD, anchor="mm")
    text(d, (540, 1690), "शोर नहीं, सीधी बात", F(40, 700), WHITE, anchor="mm")
    o.save(P("work/sov.png"))
    dur = min(58.0, _dur(seg))
    fc = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,eq=brightness=-0.18[bg];"
          "[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2+80[m];[m][1:v]overlay=0:0,format=yuv420p[v]")
    subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-t", f"{dur:.2f}", "-i", seg, "-loop", "1", "-t", f"{dur:.2f}", "-i", P("work/sov.png"),
                    "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "128k",
                    "-r", "30", "-movflags", "+faststart", P("work/short.mp4")], check=True, timeout=900)
    os.replace(P("work/short.mp4"), P("fresh_short.mp4"))
    return {"title": f"{head[:70]} | {lab}", "made": time.time(), "cat": s.get("cat")}


def _dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout or 0)


def _used():
    try: return json.load(open(P("used_media.json")))
    except Exception: return []


def fresh_bulletin(stories, segs, stamp, now):
    """the bulletin for a YouTube upload: only stories no earlier upload carried (uploaded_ids.json from the engine), one subject
    (or country + Dhanbad as two closed parts), with its own title, thumbnail and chapters. One per two-hour slot."""
    if os.path.exists(P("uploads_off")): return {}  # the live stream carries the news now: no upload bulletins to build
    try: done = set(json.load(open(P("uploaded_ids.json"))))
    except Exception: done = set()
    try: last = json.load(open(P("fresh_meta.json")))
    except Exception: last = {}
    slot = slot_of(now)
    if last.get("slot") == slot.isoformat() and os.path.exists(P("fresh.mp4")): return last
    done |= set(last.get("ids") or [])
    new = [s for s in stories if s["id"] not in done]; fmt, parts = choose(new, slot.hour)
    if not fmt: return {"count": len(new)}
    f = FORMATS[fmt]; seen = _used(); used = set(seen); out = []; lead = parts[0][1][0]; lead_seg = None
    stamp = f"{slot.day} {MONTHS[slot.month - 1]} {slot.year}"; frame = None
    first = parts[0][0] or f["hi"]; tag = slot.strftime("%Y%m%d%H")
    out.append(("शुरुआत", logo_card(f"lg_{fmt}_{tag}_0", first, stamp, f"ग्लोबल फन न्यूज़। {first}।", f["accent"])))
    def still(vis):  # the lead story's own picture, for the thumbnail
        if os.path.exists(P("work/tf.jpg")): os.remove(P("work/tf.jpg"))
        v = next((x for x in vis if x.get("credit")), None)
        if not v: return  # no photo: the plain channel background
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", v["path"], "-frames:v", "1", P("work/tf.jpg")])
    for pi, (heading, items) in enumerate(parts):
        if pi: out.append((heading, logo_card(f"lg_{fmt}_{tag}_{pi}", heading, stamp, f"अब {heading}।", FORMATS["jharkhand"]["accent"])))
        ticker = [{"head": x["head"]} for x in items]
        for i, s in enumerate(items):
            try:
                if fmt == "vishesh":
                    v = s["vishesh"]; pool = list(v.get("shots") or []); vc = list(v.get("clips") or [])
                    for j, p in enumerate(v["parts"]):
                        pts = [x.strip() for x in p["t"].replace("?", "।").split("।") if 8 < len(x.strip()) <= 60][:3]
                        vs = visuals(dict(s, id=f"{s['id']}v{j}", clips=vc[j:j + 1], shots=pool[j::4], points=[p["h"]] + pts[:2], place=s.get("place") if j == 0 else ""), j, used)
                        if j == 0: still(vs)
                        cr = next((x["credit"] for x in vs if x.get("credit")), "")
                        sp = segment(f"vs_{s['id']}_{j}", p["h"] + "। " + p["t"], vs, badge(story_overlay(dict(s, kicker=p["h"], head=v["title"]), {"credit": cr} if cr else None, stamp), fmt), [{"head": v["title"]}], 40 + j)
                        out.append((p["h"], sp)); lead_seg = lead_seg or sp
                    continue
                vis = visuals(s, pi * 10 + i, used); cr = next((x["credit"] for x in vis if x.get("credit")), "")
                if s is lead: still(vis)
                sp = segment(f"b{fmt[:2]}_{s['id']}", f"{s['head']}। {s['body']}", vis, badge(story_overlay(s, {"credit": cr} if cr else None, stamp), fmt, heading), ticker, int(s["id"][:6], 16) + 7)
                out.append((s["head"], sp))
                if s is lead: lead_seg = sp
            except Exception as e: log("format story", fmt, s.get("id"), repr(e)[:150])
    if len(out) < 4: return {"count": len(new)}
    out.append(("धन्यवाद", logo_card("lg_end_1", "", "शोर नहीं, सीधी बात", "यह था ग्लोबल फन न्यूज़। अगला बुलेटिन दो घंटे बाद।", RED)))
    lst = P("work/flist.txt"); t = 0.0; chapters = []
    with open(lst, "w") as fh:
        for title, sp in out:
            fh.write(f"file '{sp}'\n"); chapters.append({"t": round(t), "title": title[:90]}); t += _dur(sp)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", P("work/fresh.mp4")], check=True)
    os.replace(P("work/fresh.mp4"), P("fresh.mp4"))
    json.dump((seen + [u for u in used if u not in set(seen)])[-800:], open(P("used_media.json"), "w"))  # no picture twice within days
    lead_head = lead["vishesh"]["title"] if fmt == "vishesh" else phrase(lead)
    try: thumb(fmt, lead_head, P("work/tf.jpg"), P("fresh_thumb.jpg"))
    except Exception as e: log("thumb", repr(e)[:120])
    for g in glob.glob(P("seg/lg_*.mp4")) + glob.glob(P("seg/b*_*.mp4")) + glob.glob(P("seg/vs_*.mp4")) + glob.glob(P("seg/fi_*.mp4")) + glob.glob(P("seg/q*_*.mp4")):
        if time.time() - os.path.getmtime(g) > 4 * 3600 and "lg_end" not in g: os.remove(g)
    short = {}
    try: short = make_short(fmt, lead_seg, lead_head, lead) if lead_seg else {}  # the same story as in the title
    except Exception as e: log("short", repr(e)[:150])
    pick = [s for _, items in parts for s in items]
    info = {"count": len(pick), "ids": [s["id"] for s in pick], "heads": [s["head"] for s in pick], "srcs": [{"src": s.get("src", ""), "link": s.get("link", "")} for s in pick], "minutes": round(t / 60, 1),
            "made": now.isoformat(timespec="minutes"), "t": time.time(), "slot": slot.isoformat(), "format": fmt, "label": f["label"], "about": f["hi"],
            "parts": [{"head": h or f["hi"], "heads": [s["head"] for s in x]} for h, x in parts], "title": title_of(fmt, parts, slot), "chapters": chapters, "short": short}
    json.dump(info, open(P("fresh_meta.json"), "w"), ensure_ascii=False)
    log(f"{fmt} bulletin for upload: {len(pick)} fresh stories, {t / 60:.1f} min")
    return info


def main():
    os.nice(15); v2.ensure_models()
    while True:
        t = time.time()
        try: once()
        except Exception as e: log("v3 error:", repr(e)[:300])
        if UPLOAD_ONLY:  # look again every 10 minutes: a slot with too little news is tried until its hour comes
            time.sleep(600); continue
        time.sleep(max(60, EVERY * 60 - (time.time() - t)))


if __name__ == "__main__":
    main()

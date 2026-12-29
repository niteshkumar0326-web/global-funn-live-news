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
CATC = {"देश": (214, 30, 40), "झारखंड": (0, 150, 110), "कारोबार": (0, 110, 200), "खेल": (230, 120, 0), "टेक": (130, 60, 220), "दुनिया": (0, 140, 170)}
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
    bpm = rnd.choice((90, 96, 100)); beat = 60 / bpm; ph = (t % beat) / beat; root = rnd.choice((55, 58.27, 61.74))
    pulse = np.sin(2 * np.pi * root * t) * np.exp(-ph * 9) * .35
    pad = sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate((root * 4, root * 5.04, root * 6, root * 8))) * (.5 + .5 * np.sin(2 * np.pi * t / 16)) * .05
    tick = np.where((t % (beat / 2)) < .004, 1.0, 0.0) * .07
    bed = (pulse + pad + tick).astype(np.float32)
    env = np.convolve(np.abs(a), np.ones(sr // 5) / (sr // 5), "same"); env = env / (env.max() + 1e-9)
    bed *= (1 - .6 * np.clip(env * 4, 0, 1))
    mix = np.tanh((a / (np.abs(a).max() + 1e-9) * .9 + bed * .5) * 1.1) * .9
    fade = np.minimum(1, np.minimum(t / .3, (t[-1] - t) / .5)); mix *= fade
    sf.write(path, np.stack([mix, mix], 1), sr)
    return n / sr


def story_overlay(s, ph, stamp):
    from PIL import Image, ImageDraw
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    d.rectangle([0, 0, W, 64], fill=(5, 12, 34, 235)); d.rectangle([0, 62, W, 66], GOLD)
    text(d, (24, 10), "GLOBAL FUNN", F(36, 800), GOLD); text(d, (300, 20), "LIVE NEWS", F(24, 600), WHITE)
    d.rounded_rectangle([W - 150, 14, W - 24, 52], 9, fill=RED); text(d, (W - 98, 13), "LIVE", F(28, 800), WHITE)
    text(d, (W - 170, 22), stamp, F(22, 600), WHITE, anchor="ra")
    cc = CATC.get(s.get("cat"), RED)
    hf = F(40, 800); lines = wrap(d, s["head"], hf, W - 130)[:2]
    top = H - 150 - 52 * len(lines)
    kt = (s.get("kicker") or s.get("cat") or "खबर")[:18]; kw = int(v2.tlen(d, kt, F(28, 800))) + 40
    d.rounded_rectangle([40, top - 58, 40 + kw, top - 8], 10, fill=cc); text(d, (40 + kw // 2, top - 33), kt, F(28, 800), WHITE, anchor="mm")
    d.rounded_rectangle([50 + kw, top - 52, 50 + kw + 150, top - 14], 9, fill=(4, 12, 36, 220)); text(d, (50 + kw + 75, top - 33), s.get("cat", ""), F(22, 700), GOLD, anchor="mm")
    d.rounded_rectangle([40, top, W - 40, H - 128], 16, fill=(4, 12, 36, 212)); d.rectangle([40, top, 50, H - 128], cc)
    y = top + 14
    for ln in lines: text(d, (72, y), ln, hf, WHITE); y += 52
    text(d, (72, H - 122), "स्रोत: " + s.get("src", "")[:60], F(22, 600), (210, 220, 240))
    if ph:
        text(d, (W - 40, 84), "प्रतीकात्मक दृश्य", F(20, 600), (240, 240, 240), anchor="ra")
        text(d, (W - 40, 108), ph["credit"][:80], F(16, 500), (220, 225, 235), anchor="ra")
    text(d, (W - 24, H - 72), "AI एंकर आवाज़ | रिपोर्ट: कई स्रोतों की हेडलाइन पर आधारित", F(16, 500), (180, 190, 210), anchor="ra")
    return o


def headline_overlay(stories, stamp, title):
    from PIL import Image, ImageDraw
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    d.rectangle([0, 0, W, 64], fill=(5, 12, 34, 235)); d.rectangle([0, 62, W, 66], GOLD)
    text(d, (24, 10), "GLOBAL FUNN", F(36, 800), GOLD); text(d, (300, 20), "LIVE NEWS", F(24, 600), WHITE)
    d.rounded_rectangle([W - 150, 14, W - 24, 52], 9, fill=RED); text(d, (W - 98, 13), "LIVE", F(28, 800), WHITE)
    text(d, (W - 170, 22), stamp, F(22, 600), WHITE, anchor="ra")
    n_ = min(7, len(stories)); d.rounded_rectangle([70, 100, W - 70, 220 + 56 * n_], 22, fill=(4, 12, 36, 220), outline=GOLD, width=2)
    d.rounded_rectangle([100, 122, 520, 176], 12, GOLD); text(d, (310, 149), title, F(30, 800), INK, anchor="mm")
    y = 200
    for s in stories[:7]:
        line = wrap(d, s["head"], F(27, 600), W - 300)[0]; cc = CATC.get(s.get("cat"), RED)
        d.rounded_rectangle([108, y + 6, 196, y + 36], 7, fill=cc); text(d, (152, y + 21), s.get("cat", "")[:6], F(18, 800), WHITE, anchor="mm")
        text(d, (212, y), line + (" …" if len(line) < len(s["head"]) else ""), F(27, 600), WHITE); y += 56
    return o


TRANS = ["fade", "smoothleft", "circleopen", "dissolve", "slideup", "smoothright", "radial", "wipeleft"]


VQ = {"देश": ["New Delhi traffic", "India street crowd", "Indian Railways train", "India parliament building", "Mumbai city"],
      "झारखंड": ["Ranchi", "Jharkhand", "coal mine India", "Indian village", "Dhanbad"],
      "कारोबार": ["stock exchange", "Indian rupee", "market shop India", "container port ship", "factory machine"],
      "खेल": ["cricket match", "football match", "stadium crowd", "athletics race", "cricket"],
      "टेक": ["smartphone", "data center", "computer keyboard typing", "robot", "satellite launch"],
      "दुनिया": ["United Nations", "airport airplane", "city skyline", "ship at sea", "earth from space"]}


def commons_video(q, used, dst):
    """a short moving shot from a free-licensed Wikimedia Commons video (CC / public domain): searched by topic, an 8 second
    piece cut straight from the 480p/360p transcode over HTTP (no full download), credited on screen"""
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=15"
           "&prop=videoinfo&viprop=url|size|mime|derivatives|extmetadata&gsrsearch=" + urllib.parse.quote(q + " filetype:video"))
    import re as _re, html as _h
    pages = list((v2.get_json(api).get("query") or {}).get("pages", {}).values()); random.shuffle(pages)
    for p in pages:
        vi = (p.get("videoinfo") or [{}])[0]; url = vi.get("url", "")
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
    """3-5 moving shots for a story: free stock video clips (from the engine) or several photos (Wikimedia Commons)"""
    out = []; tag = s.get("id", str(i))
    for k, u in enumerate(s.get("clips") or []):
        try:
            dst = P(f"work/c_{tag}_{k}.mp4")
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r, open(dst, "wb") as f: f.write(r.read())
            out.append({"type": "clip", "path": dst, "credit": "वीडियो: Pixabay"})
        except Exception as e: log("clip", repr(e)[:100])
        if len(out) >= 4: return out
    # real moving footage for every story: Commons videos for the story's own shots, then for its category
    qs = [q for q in (s.get("shots") or []) if q] + ([s["place"]] if s.get("place") else []) + random.Random(tag).sample(VQ.get(s.get("cat"), VQ["देश"]), 3)
    for k, q in enumerate(qs):
        if sum(1 for v in out if v["type"] == "clip") >= 2: break
        try:
            v = commons_video(q, used, P(f"work/cv_{tag}_{k}.mp4"))
            if v: out.append(v)
        except Exception as e: log("cvideo", q, repr(e)[:100])
    for k, q in enumerate((s.get("shots") or []) + ([s["place"]] if s.get("place") else [])):
        if len(out) >= 4: break
        try:
            ph = v2.commons_photo(q, used)
            if not ph: continue
            dst = P(f"work/p_{tag}_{k}.jpg")
            with urllib.request.urlopen(urllib.request.Request(ph["url"], headers={"User-Agent": v2.UA}), timeout=30) as r, open(dst, "wb") as f: f.write(r.read())
            used.add(ph["url"]); ph["path"] = dst
            g = P(f"work/g_{tag}_{k}.jpg"); v2.background(ph, i * 10 + k).save(g, quality=92)
            out.append({"type": "img", "path": g, "credit": ph["credit"]})
        except Exception as e: log("shot", q, repr(e)[:100])
    if len(out) < 2:
        ph = v2.find_photo(s.get("head", ""), i, used)
        g = P(f"work/g_{tag}_x.jpg"); v2.background(ph, i).save(g, quality=92)
        out.append({"type": "img", "path": g, "credit": (ph or {}).get("credit", "")})
        if len(out) < 2:
            g2 = P(f"work/g_{tag}_y.jpg"); v2.background(None, i + 50).save(g2, quality=92); out.append({"type": "img", "path": g2, "credit": ""})
    return out


def segment(key, voice_text, vis, ov, ticker_items, seed):
    """one film-style news segment: several moving shots (stock video / photos with camera moves) joined by cinematic
    transitions, colour grade + vignette, sliding lower-third, ticker, blinking LIVE — cached by key"""
    out = P(f"seg/{key}.mp4")
    if os.path.exists(out): return out
    os.makedirs(P("seg"), exist_ok=True); w = P(f"work/{key}")
    os.makedirs(w, exist_ok=True)
    dur = speak(voice_text, f"{w}/a.wav", seed)
    ov.save(f"{w}/ov.png"); tw = v2.ticker(ticker_items, f"{w}/tk.png"); v2.dot(f"{w}/dot.png")
    rnd = random.Random(seed); n = max(1, min(len(vis), max(2, int(dur // 5))))
    vis = vis[:n]; X = 0.6 if n > 1 else 0.0
    dk = dur / n + X * (n - 1) / n
    inputs, fc = [], ""
    for k, v in enumerate(vis):
        if v["type"] == "clip":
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
    fc += (f"[{last}]eq=contrast=1.07:saturation=1.1,vignette=PI/5,fade=in:st=0:d=0.35,fade=out:st={max(0, dur - 0.4):.2f}:d=0.4[bg];"
           f"[{b}:v]fps=30,format=rgba,fade=in:st=0.15:d=0.45:alpha=1[o];"
           f"[bg][o]overlay=x='if(lt(t,0.6),-120*(1-t/0.6),0)':y=0:shortest=1[v0o];"
           f"[{b + 1}:v]crop=1280:52:x='mod(t*120,{tw})':y=0[tk];[v0o][tk]overlay=0:{H - 52}:shortest=1[v1];"
           f"[{b + 2}:v]format=rgba[dt];[v1][dt]overlay=x={W - 141}:y=21:enable='lt(mod(t,1),0.6)',format=yuv420p[v]")
    inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", f"{w}/ov.png", "-loop", "1", "-i", f"{w}/tk.png", "-loop", "1", "-i", f"{w}/dot.png", "-i", f"{w}/a.wav"]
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


# ---------- formats for the uploaded bulletins (rotate, like a TV channel's day: speed news, Top 10, explainer, regional, full) ----------
FORMATS = {
    "vishesh":   {"label": "VISHESH", "hi": "खास रिपोर्ट", "accent": (200, 30, 60), "title": "विशेष: {lead} | पूरा मामला समझिए + बाकी बड़ी खबरें"},
    "superfast": {"label": "SUPERFAST", "hi": "सुपरफास्ट खबरें", "accent": (230, 110, 0), "title": "Superfast News: अभी की {n} बड़ी खबरें फटाफट | {lead}"},
    "top10":     {"label": "TOP 10", "hi": "टॉप 10 खबरें", "accent": (0, 120, 220), "title": "Top 10 News: आज की 10 बड़ी खबरें | {lead}"},
    "jharkhand": {"label": "JHARKHAND", "hi": "झारखंड बुलेटिन", "accent": (0, 150, 100), "title": "झारखंड की बड़ी खबरें | धनबाद-रांची समेत पूरे राज्य से | {lead}"},
    "kaam":      {"label": "KAAM KI KHABAR", "hi": "आपके काम की खबरें", "accent": (0, 140, 160), "title": "आपके काम की खबरें: {lead} | योजना, नौकरी, दाम, मौसम"},
    "full":      {"label": "BULLETIN", "hi": "विस्तार से खबरें", "accent": (120, 60, 210), "title": "आज की बड़ी खबरें विस्तार से | {lead} | {n} खबरें"},
}
ORDER = ["superfast", "vishesh", "jharkhand", "top10", "kaam", "full", "superfast", "vishesh", "top10", "jharkhand", "full"]
BRAND = "ग्लोबल फन न्यूज़ — शोर नहीं, सीधी बात"


def short_text(s, words=55):
    """speed-news read: the first sentences of the report, about 25 seconds"""
    out, n = [], 0
    for sent in [x.strip() for x in s.get("body", "").replace("?", "।").split("।") if x.strip()]:
        out.append(sent); n += len(sent.split())
        if n >= words: break
    return "। ".join(out) + "।"


def badge(ov, fmt, num=None):
    """the format's own look on top of the story graphics: coloured band with the show name, countdown number"""
    from PIL import ImageDraw
    f = FORMATS[fmt]; d = ImageDraw.Draw(ov)
    d.rounded_rectangle([24, 84, 24 + 250, 130], 10, fill=f["accent"]); text(d, (149, 107), f["label"] + " • " + f["hi"], F(22, 800), WHITE, anchor="mm")
    if num is not None:
        d.ellipse([24, 146, 154, 276], fill=f["accent"], outline=GOLD, width=5); text(d, (89, 211), str(num), F(70, 900), WHITE, anchor="mm")
    return ov


def thumb(fmt, lead, frame_src, out):
    """custom thumbnail: a frame of the bulletin, dark gradient, big format badge, the lead headline in 2 lines"""
    from PIL import Image, ImageDraw
    try: bg = Image.open(frame_src).convert("RGB").resize((1280, 720))
    except Exception: bg = v2.background(None, 7).convert("RGB")
    o = Image.new("RGBA", (1280, 720), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    for y in range(720): d.line([(0, y), (1280, y)], fill=(0, 0, 0, int(40 + 170 * (y / 720) ** 1.4)))
    f = FORMATS[fmt]
    d.rounded_rectangle([40, 40, 40 + 30 + int(v2.tlen(d, f["label"], F(64, 900))), 140], 18, fill=f["accent"]); text(d, (55, 48), f["label"], F(64, 900), WHITE)
    text(d, (44, 150), f["hi"], F(44, 800), GOLD); text(d, (1236, 60), "GLOBAL FUNN NEWS", F(34, 900), GOLD, anchor="ra")
    y = 720 - 60 - 2 * 92
    for ln in wrap(d, lead, F(76, 900), 1200)[:2]: text(d, (44, y), ln, F(76, 900), WHITE); y += 92
    d.rectangle([0, 712, 1280, 720], fill=f["accent"])
    Image.alpha_composite(bg.convert("RGBA"), o).convert("RGB").save(out, quality=90)


def make_short(fmt, seg, head, s):
    """YouTube Short (9:16, under a minute) from the bulletin's lead story: the story film in the middle over a blurred copy of
    itself, the format badge and headline on top, 'पूरी खबर चैनल पर' at the bottom"""
    from PIL import Image, ImageDraw
    f = FORMATS[fmt]; o = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    d.rounded_rectangle([60, 150, 60 + 40 + int(v2.tlen(d, f["label"], F(58, 900))), 250], 20, fill=f["accent"]); text(d, (80, 160), f["label"], F(58, 900), WHITE)
    text(d, (1020, 175), "GLOBAL FUNN NEWS", F(36, 900), GOLD, anchor="ra")
    y = 300
    for ln in wrap(d, head, F(70, 900), 960)[:3]: text(d, (60, y), ln, F(70, 900), WHITE); y += 88
    d.rounded_rectangle([60, 1530, 1020, 1640], 24, fill=(4, 12, 36, 225), outline=GOLD, width=3)
    text(d, (540, 1585), "पूरी खबर GLOBAL FUNN पर देखिए", F(46, 800), GOLD, anchor="mm")
    text(d, (540, 1690), "शोर नहीं, सीधी बात", F(40, 700), WHITE, anchor="mm")
    o.save(P("work/sov.png"))
    dur = min(58.0, _dur(seg))
    fc = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,eq=brightness=-0.18[bg];"
          "[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2+80[m];[m][1:v]overlay=0:0,format=yuv420p[v]")
    subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-t", f"{dur:.2f}", "-i", seg, "-loop", "1", "-t", f"{dur:.2f}", "-i", P("work/sov.png"),
                    "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "128k",
                    "-r", "30", "-movflags", "+faststart", P("work/short.mp4")], check=True, timeout=900)
    os.replace(P("work/short.mp4"), P("fresh_short.mp4"))
    return {"title": f"{head[:70]} | {f['hi']}", "made": time.time(), "cat": s.get("cat")}


def _dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout or 0)


def fresh_bulletin(stories, segs, stamp, now):
    """the bulletin for a YouTube upload: only stories no earlier upload carried (uploaded_ids.json from the engine), in the next
    format of the rotation that the fresh stories allow, with its own intro, look, thumbnail and chapters. Built about every 100 min."""
    if os.path.exists(P("uploads_off")): return {}  # the live stream carries the news now: no upload bulletins to build
    try: done = set(json.load(open(P("uploaded_ids.json"))))
    except Exception: done = set()
    try: last = json.load(open(P("fresh_meta.json")))
    except Exception: last = {}
    if last.get("made") and time.time() - last.get("t", 0) < 100 * 60 and os.path.exists(P("fresh.mp4")): return last
    new = [s for s in stories if s["id"] not in done]
    if len(new) < 4: return {"count": len(new)}
    jh = [s for s in new if s.get("cat") == "झारखंड"]; vi = [s for s in new if s.get("vishesh")]
    k = last.get("k", -1)
    for step in range(1, len(ORDER) + 1):
        fmt = ORDER[(k + step) % len(ORDER)]
        if fmt == "vishesh" and not vi: continue
        if fmt == "jharkhand" and len(jh) < 4: continue
        if fmt == "top10" and len(new) < 10: continue
        if fmt == "superfast" and len(new) < 8: continue
        if fmt == "kaam" and sum(1 for s in new if s.get("tag") == "kaam") < 4: continue
        break
    else: fmt = "full"
    k = ORDER.index(fmt) if fmt in ORDER else k
    f = FORMATS[fmt]; used = set(); parts = []; chapters = []
    if fmt == "vishesh":
        lead = vi[0]; rest = [s for s in new if s is not lead][:12]; pick = [lead] + rest
    elif fmt == "jharkhand": pick = jh[:12]; lead = pick[0]
    elif fmt == "top10": pick = new[:10]; lead = pick[0]
    elif fmt == "kaam": pick = [s for s in new if s.get("tag") == "kaam"][:12]; lead = pick[0]
    else: pick = new[:20]; lead = pick[0]
    heads = [{"head": s["head"]} for s in pick]
    intro = (f"नमस्कार, आप देख रहे हैं {BRAND}। यह है {f['hi']}। " +
             ("आज खास रिपोर्ट में समझिए: " + lead["vishesh"]["title"] + "। उसके बाद बाकी बड़ी खबरें। " if fmt == "vishesh" else
              "गिनती शुरू होती है दसवीं खबर से। " if fmt == "top10" else "पेश हैं अभी की बड़ी खबरें। " + "। ".join(s["head"] for s in pick[:4]) + "। "))
    parts.append(("शुरुआत: " + f["hi"], segment(f"fi_{fmt}_{now.strftime('%Y%m%d%H%M')}", intro, visuals(lead, 0, used), badge(headline_overlay(pick, stamp, f["hi"]), fmt), heads, 3)))
    if fmt == "vishesh":
        v = lead["vishesh"]; vs = dict(lead, clips=v.get("clips") or lead.get("clips"), shots=v.get("shots") or lead.get("shots"))
        for j, p in enumerate(v["parts"]):
            sp = segment(f"vs_{lead['id']}_{j}", p["h"] + "। " + p["t"], visuals(dict(vs, id=f"{lead['id']}v{j}", clips=(vs.get("clips") or [])[j:] ), j, used),
                         badge(story_overlay(dict(lead, kicker=p["h"], head=v["title"]), None, stamp), fmt), [{"head": x["head"]} for x in rest][:8], 40 + j)
            parts.append(((v["title"] if j == 0 else p["h"]), sp))
        body = rest
    else: body = pick
    order = list(reversed(body)) if fmt == "top10" else body
    good = next((s for s in new if s.get("tag") == "achhi" and s not in order and s is not lead), None) or \
        next((s for s in order[:-1] if s.get("tag") == "achhi"), None)
    if good and fmt != "top10":  # every bulletin signs off with a piece of good news
        order = [s for s in order if s is not good] + [good]; pick = pick + ([good] if good not in pick else [])
    for i, s in enumerate(order):
        try:
            num = (len(order) - i) if fmt == "top10" else None
            if fmt in ("full", "jharkhand") and os.path.exists(P(f"seg/s2_{s['id']}.mp4")):
                sp = P(f"seg/s2_{s['id']}.mp4")  # the full report, as already rendered for the live stream
            else:
                txt = (f"नंबर {num}। " if num else ("और अब आज की अच्छी खबर। " if s is good else "")) + f"{s['head']}। " + (s["body"] if fmt in ("full", "jharkhand") else short_text(s, 70 if fmt == "top10" else 50))
                vis = visuals(s, i + 1, used)[:3]; cr = next((x["credit"] for x in vis if x.get("credit")), "")
                sp = segment(f"q{fmt[:2]}_{s['id']}", txt, vis, badge(story_overlay(s, {"credit": cr} if cr else None, stamp), fmt, num),
                             [h for h in heads if h["head"] != s["head"]][:8], int(s["id"][:6], 16) + 7)
            parts.append(((f"#{num} " if num else ("आज की अच्छी खबर: " if s is good else "")) + s["head"], sp))
        except Exception as e: log("format story", fmt, s.get("id"), repr(e)[:150])
    parts.append(("आगे देखते रहिए", segs[-1]))
    lst = P("work/flist.txt"); t = 0.0
    with open(lst, "w") as fh:
        for title, sp in parts:
            fh.write(f"file '{sp}'\n"); chapters.append({"t": round(t), "title": title[:90]}); t += _dur(sp)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", P("work/fresh.mp4")], check=True)
    os.replace(P("work/fresh.mp4"), P("fresh.mp4"))
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "12", "-i", P("fresh.mp4"), "-frames:v", "1", P("work/tf.jpg")])
        thumb(fmt, (lead.get("vishesh") or {}).get("title") if fmt == "vishesh" else lead["head"], P("work/tf.jpg"), P("fresh_thumb.jpg"))
    except Exception as e: log("thumb", repr(e)[:120])
    for g in glob.glob(P("seg/fi_*.mp4")) + glob.glob(P("seg/q*_*.mp4")) + glob.glob(P("seg/vs_*.mp4")):
        if time.time() - os.path.getmtime(g) > 4 * 3600: os.remove(g)
    lead_head = (lead.get("vishesh") or {}).get("title") if fmt == "vishesh" else lead["head"]
    short = {}
    try: short = make_short(fmt, parts[1][1] if len(parts) > 2 else parts[0][1], lead_head, lead)
    except Exception as e: log("short", repr(e)[:150])
    info = {"count": len(pick), "ids": [s["id"] for s in pick], "heads": [s["head"] for s in pick], "srcs": [{"src": s.get("src", ""), "link": s.get("link", "")} for s in pick], "minutes": round(t / 60, 1),
            "made": now.isoformat(timespec="minutes"), "t": time.time(), "k": k, "format": fmt, "label": f["label"],
            "title": f["title"].format(lead=lead_head if len(lead_head) <= 50 else lead_head[:51].rsplit(" ", 1)[0], n=len(pick)), "chapters": chapters, "short": short}
    json.dump(info, open(P("fresh_meta.json"), "w"), ensure_ascii=False)
    log(f"{fmt} bulletin for upload: {len(pick)} fresh stories, {t / 60:.1f} min")
    return info


def main():
    os.nice(15); v2.ensure_models()
    while True:
        t = time.time()
        try: once()
        except Exception as e: log("v3 error:", repr(e)[:300])
        time.sleep(max(60, EVERY * 60 - (time.time() - t)))


if __name__ == "__main__":
    main()

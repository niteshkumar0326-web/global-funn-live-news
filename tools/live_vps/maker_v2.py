"""GLOBAL FUNN Live News — bulletin maker v2 (runs in the gfnews 'maker' container on the Hostinger VPS).

Every EVERY_MIN minutes (outside market hours, as before):
  1. Reads top Hindi headlines from Google News RSS (FEED_URL).
  2. Finds a topic-related, freely licensed photo for each story on Wikimedia Commons
     (topic/place words only, never people's names; shown as "प्रतीकात्मक तस्वीर" with credit + licence).
  3. Writes the Hindi voice with Kokoro (hm_omega) and a soft news music bed.
  4. Renders a broadcast-style 720p video with ffmpeg: slow camera pan on each photo, cinematic grade,
     animated lower-third, pulsing LIVE badge, scrolling ticker, story transitions.
  5. Replaces /data/current.mp4 (the streamer loops it to YouTube Live with -c copy) and writes /data/status.json.

The encode settings (1280x720, 30 fps, H.264 1500k, GOP 60, AAC 128k 44.1 kHz stereo) must stay the same as v1:
the streamer copies the stream without re-encoding, so every bulletin has to share one format.
"""
import datetime as dt
import html
import json
import os
import shutil
import random
import re
import subprocess
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DATA = os.environ.get("DATA_DIR", "/data")
FEED = os.environ.get("FEED_URL", "https://news.google.com/rss?hl=hi&gl=IN&ceid=IN:hi")
EVERY_MIN = int(os.environ.get("EVERY_MIN", "60"))
N_STORIES = int(os.environ.get("N_STORIES", "6"))
VOICE = os.environ.get("VOICE", "hm_omega")
MARKET_SKIP = os.environ.get("MARKET_SKIP", "1") == "1"
UA = "GlobalFunnLiveNews/2.0 (https://ai.globalfunn.in; YouTube GLOBAL FUNN)"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
W, H = 1280, 720
GOLD, NAVY, RED, WHITE, INK = (232, 186, 74), (8, 20, 52), (214, 30, 40), (255, 255, 255), (6, 12, 30)
NUM = ["एक", "दो", "तीन", "चार", "पांच", "छह", "सात", "आठ"]
MODELS = {
    "models/kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "models/voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
    "deva.ttf": "https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth,wght%5D.ttf",
    "latin.ttf": "https://github.com/google/fonts/raw/main/ofl/notosans/NotoSans%5Bwdth,wght%5D.ttf",
}

# Hindi topic/place word -> English Commons search phrase. Only topics and places: never people.
TOPICS = [
    ("क्रिकेट", "cricket match India stadium"), ("टेस्ट", "cricket test match"), ("आईपीएल", "Indian Premier League cricket"),
    ("फुटबॉल", "football match"), ("हॉकी", "field hockey India"), ("ओलंपिक", "Olympic stadium"), ("कुश्ती", "wrestling India"),
    ("चुनाव", "India election voting"), ("मतदान", "India election voting"), ("वोट", "India election voting"),
    ("संसद", "Parliament House New Delhi"), ("लोकसभा", "Lok Sabha Parliament India"), ("राज्यसभा", "Rajya Sabha Parliament India"),
    ("विधानसभा", "Vidhan Sabha building"), ("सुप्रीम कोर्ट", "Supreme Court of India building"), ("हाईकोर्ट", "High Court building India"),
    ("अदालत", "court building India"), ("पुलिस", "Indian police"), ("सेना", "Indian Army"), ("वायुसेना", "Indian Air Force aircraft"),
    ("नौसेना", "Indian Navy ship"), ("मिसाइल", "missile launch India"), ("इसरो", "ISRO rocket launch"), ("अंतरिक्ष", "ISRO rocket launch"),
    ("चंद्र", "Moon surface"), ("रॉकेट", "rocket launch India"), ("बारिश", "monsoon rain India street"), ("मौसम", "India weather clouds"),
    ("ठंड", "winter fog India"), ("कोहरा", "fog India road"), ("बर्फबारी", "snowfall Himalaya"), ("गर्मी", "heatwave India sun"),
    ("बाढ़", "flood India"), ("भूकंप", "earthquake damage"), ("तूफान", "cyclone storm sea"), ("प्रदूषण", "air pollution Delhi smog"),
    ("शेयर बाजार", "Bombay Stock Exchange building"), ("सेंसेक्स", "Bombay Stock Exchange building"), ("निफ्टी", "National Stock Exchange of India"),
    ("बाजार", "Indian market street"), ("सोना", "gold jewellery India"), ("चांदी", "silver coins"), ("रुपया", "Indian rupee notes"),
    ("पेट्रोल", "petrol pump India"), ("बजट", "Indian rupee notes"), ("बैंक", "bank India building"), ("आरबीआई", "Reserve Bank of India building"),
    ("रेल", "Indian Railways train"), ("ट्रेन", "Indian Railways train"), ("वंदे भारत", "Vande Bharat Express"), ("मेट्रो", "Delhi Metro train"),
    ("हवाई", "airport India airplane"), ("फ्लाइट", "airplane takeoff"), ("एयरपोर्ट", "airport India terminal"), ("सड़क", "highway India"),
    ("हादसा", "ambulance India road"), ("दुर्घटना", "ambulance India road"), ("आग", "fire brigade India"), ("अस्पताल", "hospital India"),
    ("स्वास्थ्य", "hospital India"), ("स्कूल", "school India classroom"), ("परीक्षा", "examination hall India"), ("छात्र", "students India classroom"),
    ("किसान", "farmer field India"), ("खेती", "farm field India"), ("मंदिर", "Hindu temple India"), ("कुंभ", "Kumbh Mela"),
    ("दिवाली", "Diwali lamps"), ("होली", "Holi festival colours"), ("मोबाइल", "smartphone"), ("स्मार्टफोन", "smartphone"),
    ("एआई", "artificial intelligence data center"), ("तकनीक", "technology circuit board"), ("इंटरनेट", "data center servers"),
    ("फिल्म", "cinema hall India"), ("बॉलीवुड", "Mumbai film city"), ("अमेरिका", "Capitol Washington DC"), ("चीन", "Beijing skyline"),
    ("पाकिस्तान", "India Pakistan border Wagah"), ("रूस", "Moscow Kremlin"), ("यूक्रेन", "Kyiv city"), ("इजराइल", "Jerusalem skyline"),
    ("दिल्ली", "India Gate New Delhi"), ("मुंबई", "Mumbai skyline"), ("कोलकाता", "Howrah Bridge Kolkata"), ("चेन्नई", "Chennai city"),
    ("बेंगलुरु", "Bengaluru skyline"), ("हैदराबाद", "Charminar Hyderabad"), ("पटना", "Patna city Bihar"), ("बिहार", "Bihar village"),
    ("उत्तर प्रदेश", "Lucknow city"), ("लखनऊ", "Lucknow city"), ("राजस्थान", "Jaipur city"), ("गुजरात", "Ahmedabad city"),
    ("महाराष्ट्र", "Maharashtra Mumbai"), ("पंजाब", "Golden Temple Amritsar"), ("कश्मीर", "Kashmir valley"), ("केरल", "Kerala backwaters"),
    ("झारखंड", "Ranchi city"), ("मध्य प्रदेश", "Bhopal city"), ("बंगाल", "Kolkata city"), ("असम", "Assam tea garden"),
    ("सरकार", "Indian government building New Delhi"), ("मंत्री", "Indian government building New Delhi"),
]
FALLBACK = ["India Gate New Delhi", "Indian flag", "New Delhi city", "Mumbai skyline night", "Indian village", "Indian city street"]


def log(*a):
    print(dt.datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"), *a, flush=True)


def P(rel):
    return os.path.join(DATA, rel)


def ensure_models():
    for rel, url in MODELS.items():
        if os.path.exists(P(rel)) and os.path.getsize(P(rel)) > 100000:
            continue
        os.makedirs(os.path.dirname(P(rel)) or DATA, exist_ok=True)
        log("downloading", rel)
        urllib.request.urlretrieve(url, P(rel) + ".part")
        os.replace(P(rel) + ".part", P(rel))


def market_hours(now):
    if now.weekday() >= 5:
        return False
    m = now.hour * 60 + now.minute
    return 540 <= m <= 945


def get_json(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def headlines():
    req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
    out, seen = [], set()
    for it in root.iter("item"):
        t = html.unescape(it.findtext("title") or "").strip(); src = (it.findtext("source") or "").strip()
        if " - " in t:
            t, s2 = t.rsplit(" - ", 1); src = src or s2; t = t.strip()
        t = re.sub(r"\s+", " ", t); key = t[:40]
        if not re.search("[\u0900-\u097F]", t) or not 15 <= len(t) <= 140 or key in seen:
            continue
        seen.add(key); out.append({"head": t, "src": src or "Google News"})
        if len(out) >= N_STORIES:
            break
    return out


def queries_for(head):
    qs = [en for hi, en in TOPICS if re.search("(?<![\u0900-\u097F])" + re.escape(hi) + "(?![\u0915-\u0939\u0958-\u095F])", head)]
    seen, res = set(), []
    for q in qs:
        if q not in seen:
            seen.add(q); res.append(q)
    return res[:3]


def commons_photo(query, used):
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=20"
           "&prop=imageinfo&iiprop=url|size|mime|extmetadata&iiurlwidth=1920&gsrsearch=" + urllib.parse.quote(query + " filetype:bitmap"))
    pages = list((get_json(api).get("query") or {}).get("pages", {}).values())
    random.shuffle(pages)
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < 1100:
            continue
        if not 1.25 <= ii["width"] / max(1, ii["height"]) <= 2.2 or ii.get("thumburl") in used:
            continue
        md = ii.get("extmetadata") or {}
        lic = re.sub("<[^>]+>", "", (md.get("LicenseShortName") or {}).get("value", "")).strip()
        if not re.search(r"(?i)cc|public domain|pd", lic):
            continue
        artist = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", (md.get("Artist") or {}).get("value", "")))).strip()[:40]
        return {"url": ii["thumburl"], "credit": f"{artist or 'Wikimedia Commons'} / {lic} / Wikimedia Commons"}
    return None


def find_photo(head, idx, used):
    for q in queries_for(head) + [FALLBACK[idx % len(FALLBACK)]]:
        try:
            ph = commons_photo(q, used)
            if ph:
                dst = P(f"work/ph{idx}.jpg")
                req = urllib.request.Request(ph["url"], headers={"User-Agent": UA})
                with open(dst, "wb") as f:
                    f.write(urllib.request.urlopen(req, timeout=30).read())
                used.add(ph["url"]); ph["path"] = dst
                return ph
        except Exception as e:  # network / API problems: try next query, else fall back to the designed card
            log("photo", q, "failed:", repr(e)[:120])
        time.sleep(1)
    return None


def clean(t):
    t = t.replace("|", "।").replace(":", ",").replace("'", "").replace('"', "")
    return re.sub(r"\s+", " ", t).strip()


# ---------------- audio ----------------
def voice_and_bed(items):
    import numpy as np, soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(P("models/kokoro-v1.0.onnx"), P("models/voices-v1.0.bin"))
    segs = [("intro", "नमस्कार, आप देख रहे हैं ग्लोबल फन लाइव न्यूज़। पेश हैं अभी की प्रमुख खबरें।", None)]
    for i, it in enumerate(items):
        segs.append((f"s{i}", f"खबर {NUM[i]}। {clean(it['head'])}। स्रोत, {clean(it['src'])}।", i))
    segs.append(("outro", "ये थीं अभी की बड़ी खबरें। हर घंटे नई खबरों के लिए देखते रहिए ग्लोबल फन लाइव न्यूज़।", None))
    parts, info, sr = [], [], 24000
    for name, text, idx in segs:
        a, sr = k.create(text, voice=VOICE, speed=1.08, lang="hi")
        a = np.concatenate([np.zeros(int(sr * .35), a.dtype), a, np.zeros(int(sr * .55), a.dtype)])
        parts.append(a); info.append((name, idx, len(a) / sr))
    v = np.concatenate(parts).astype(np.float32); n = len(v); t = np.arange(n) / sr
    # soft news bed: low pulse + airy pad, kept well under the voice
    bpm = 96; beat = 60 / bpm; ph = (t % beat) / beat
    pulse = np.sin(2 * np.pi * 55 * t) * np.exp(-ph * 9) * .35
    pad = sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate((220, 277.2, 329.6, 440))) * (.5 + .5 * np.sin(2 * np.pi * t / 16)) * .05
    tick = np.where((t % (beat / 2)) < .004, 1.0, 0.0) * .08
    bed = (pulse + pad + tick).astype(np.float32)
    env = np.convolve(np.abs(v), np.ones(sr // 5) / (sr // 5), "same"); env = env / (env.max() + 1e-9)
    bed *= (1 - .55 * np.clip(env * 4, 0, 1))
    mix = v / (np.abs(v).max() + 1e-9) * .9 + bed * .55
    mix = np.tanh(mix * 1.1) * .9
    sf.write(P("work/voice.wav"), np.stack([mix, mix], 1), sr)
    return info


# ---------------- graphics ----------------
_fonts = {}
DEVA = re.compile(r"([\u0900-\u097F\u200c\u200d]+(?:[ ,.:;!?()0-9-]+[\u0900-\u097F\u200c\u200d]+)*)")


def _font(file, size, wght):
    from PIL import ImageFont
    key = (file, size, wght)
    if key not in _fonts:
        f = ImageFont.truetype(P(file), size)
        try:
            f.set_variation_by_axes([wght, 100])
        except Exception:
            pass
        _fonts[key] = f
    return _fonts[key]


class F:
    """A size/weight pair; text is drawn with the Devanagari font for Hindi runs and Noto Sans for everything else."""
    def __init__(self, size, wght=700):
        self.size, self.wght = size, wght

    def runs(self, text):
        out = []
        for i, part in enumerate(DEVA.split(text)):
            if part:
                out.append((part, _font("deva.ttf" if i % 2 else "latin.ttf", self.size, self.wght)))
        return out


def tlen(d, text, f):
    return sum(d.textlength(t, font=ft) for t, ft in f.runs(text))


def text(d, xy, s, f, fill, anchor="la"):
    x, y = xy; w_ = tlen(d, s, f)
    if anchor[0] == "r":
        x -= w_
    elif anchor[0] == "m":
        x -= w_ / 2
    if anchor[1] == "m":
        y -= f.size * .62
    for t, ft in f.runs(s):
        d.text((x, y), t, font=ft, fill=fill); x += d.textlength(t, font=ft)


def wrap(d, s, f, maxw):
    lines, cur = [], ""
    for w_ in s.split():
        t = (cur + " " + w_).strip()
        if tlen(d, t, f) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def background(ph, idx):
    """1472x828 graded backdrop (gives room for a slow camera pan to 1280x720)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
    BW, BH = 1472, 828
    if ph:
        im = Image.open(ph["path"]).convert("RGB")
        s = max(BW / im.width, BH / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
        x0, y0 = (im.width - BW) // 2, (im.height - BH) // 2; im = im.crop((x0, y0, x0 + BW, y0 + BH))
        im = ImageEnhance.Contrast(im).enhance(1.12); im = ImageEnhance.Color(im).enhance(1.08)
        # teal/orange-ish cinematic grade
        r, g, b = im.split(); r = r.point(lambda v: min(255, int(v * 1.04 + 4))); b = b.point(lambda v: min(255, int(v * .96 + 10)))
        im = Image.merge("RGB", (r, g, b))
    else:
        im = Image.new("RGB", (BW, BH), NAVY); d = ImageDraw.Draw(im)
        for y in range(BH):
            k = y / BH; d.line([(0, y), (BW, y)], fill=(int(8 + 14 * k), int(20 + 30 * k), int(52 + 60 * k)))
        rng = random.Random(idx)
        for _ in range(14):
            x, y, r_ = rng.randint(0, BW), rng.randint(0, BH), rng.randint(60, 220)
            d.ellipse([x - r_, y - r_, x + r_, y + r_], outline=(40, 70, 130), width=2)
        text(d, (BW // 2, BH // 2 - 40), "GLOBAL FUNN", F(120, 800), (30, 55, 110), anchor="mm")
        im = im.filter(ImageFilter.GaussianBlur(1.5))
    # vignette + bottom shade for text
    sh = Image.new("L", (BW, BH), 0); d = ImageDraw.Draw(sh)
    for y in range(BH):
        k = max(0, (y - BH * .45) / (BH * .55)); d.line([(0, y), (BW, y)], fill=int(200 * k ** 1.4))
    vig = Image.new("L", (BW, BH), 0); ImageDraw.Draw(vig).ellipse([-BW * .25, -BH * .3, BW * 1.25, BH * 1.3], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    dark = Image.new("RGB", (BW, BH), (0, 0, 0))
    im = Image.composite(im, dark, vig.point(lambda v: int(90 + v * .65)))
    im = Image.composite(dark, im, sh)
    return im


def overlay(items, idx, stamp, ph, total):
    """Transparent 1280x720 broadcast graphics layer for one segment."""
    from PIL import Image, ImageDraw
    o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    # top bar
    d.rectangle([0, 0, W, 64], fill=(5, 12, 34, 235)); d.rectangle([0, 62, W, 66], GOLD)
    text(d, (24, 10), "GLOBAL FUNN", F(36, 800), GOLD); text(d, (300, 20), "LIVE NEWS", F(24, 600), WHITE)
    d.rounded_rectangle([W - 150, 14, W - 24, 52], 9, fill=RED); text(d, (W - 98, 13), "LIVE", F(28, 800), WHITE)
    text(d, (W - 170, 22), "अपडेट " + stamp, F(22, 600), WHITE, anchor="ra")
    if idx is None:
        # intro / outro: headline list card
        n_ = min(6, len(items)); d.rounded_rectangle([70, 120, W - 70, 250 + 58 * n_], 22, fill=(4, 12, 36, 215), outline=GOLD, width=2)
        d.rounded_rectangle([100, 145, 470, 200], 12, GOLD)
        text(d, (285, 172), "अभी की प्रमुख खबरें", F(30, 800), INK, anchor="mm")
        y = 228
        for i, it in enumerate(items[:6]):
            line = wrap(d, it["head"], F(28, 600), W - 260)[0]
            d.ellipse([110, y + 10, 128, y + 28], fill=RED); text(d, (145, y), line + (" …" if len(line) < len(it["head"]) else ""), F(28, 600), WHITE)
            y += 58
    else:
        it = items[idx]
        hf = F(44, 800); lines = wrap(d, it["head"], hf, W - 120)[:3]
        top = H - 140 - 58 * len(lines)
        d.rounded_rectangle([40, top - 56, 300, top - 6], 10, fill=RED)
        text(d, (170, top - 31), f"खबर {idx + 1}/{total}", F(28, 800), WHITE, anchor="mm")
        d.rounded_rectangle([40, top, W - 40, H - 120], 16, fill=(4, 12, 36, 205))
        d.rectangle([40, top, 48, H - 120], GOLD)
        y = top + 14
        for ln in lines:
            text(d, (70, y), ln, hf, WHITE); y += 58
        text(d, (70, H - 112), "स्रोत: " + it["src"], F(22, 600), (210, 220, 240))
        if ph:
            text(d, (W - 40, 84), "प्रतीकात्मक तस्वीर", F(20, 600), (240, 240, 240), anchor="ra")
            text(d, (W - 40, 108), "फोटो: " + ph["credit"][:70], F(16, 500), (220, 225, 235), anchor="ra")
    text(d, (W - 24, H - 66), "AI आवाज़ | हेडलाइन: Google News", F(16, 500), (180, 190, 210), anchor="ra")
    return o


def ticker(items, path):
    from PIL import Image, ImageDraw
    sep = "   •   "; s = "GLOBAL FUNN NEWS" + sep + sep.join(i["head"] for i in items) + sep
    f = F(28, 700); tw = int(tlen(ImageDraw.Draw(Image.new("RGB", (1, 1))), s, f)) + 1; tw = max(tw, W)
    im = Image.new("RGB", (tw * 2, 52), GOLD); d = ImageDraw.Draw(im)
    for x in (0, tw):
        text(d, (x + 12, 6), s, f, INK)
    im.save(path)
    return tw


def dot(path):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (24, 24), (0, 0, 0, 0)); ImageDraw.Draw(im).ellipse([3, 3, 21, 21], WHITE); im.save(path)


# ---------------- render ----------------
def render(items, stamp):
    os.makedirs(P("work"), exist_ok=True)
    used, photos = set(), []
    for i, it in enumerate(items):
        ph = find_photo(it["head"], i, used); photos.append(ph)
        log("story", i + 1, "photo" if ph else "no photo")
    info = voice_and_bed(items)
    inputs, chains, n = [], [], 0
    for k, (name, idx, dur) in enumerate(info):
        ph = photos[idx] if idx is not None else None
        bgp, ovp = P(f"work/bg{k}.jpg"), P(f"work/ov{k}.png")
        background(ph if ph else (photos[0] if name == "outro" and photos and photos[0] else None), k).save(bgp, quality=92)
        overlay(items, idx, stamp, ph, len(items)).save(ovp)
        inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", bgp, "-loop", "1", "-t", f"{dur:.3f}", "-i", ovp]
        dirx = 1 if k % 2 else -1
        x_expr = f"(iw-1280)/2+{dirx}*(iw-1280)/2*(t/{dur:.3f}-0.5)*1.6"
        chains.append(
            f"[{2 * k}:v]fps=30,crop=1280:720:x='{x_expr}':y='(ih-720)/2+(ih-720)/2*(t/{dur:.3f}-0.5)',format=yuv420p,setsar=1[b{k}];"
            f"[{2 * k + 1}:v]fps=30,format=rgba,fade=in:st=0:d=0.45:alpha=1[o{k}];"
            f"[b{k}][o{k}]overlay=x=0:y='if(lt(t,0.45),40*(1-t/0.45),0)':shortest=1,fade=in:st=0:d=0.3,format=yuv420p[s{k}];")
        n += 1
    tk, dp = P("work/ticker.png"), P("work/dot.png"); tw = ticker(items, tk); dot(dp)
    base = 2 * n
    inputs += ["-loop", "1", "-i", tk, "-loop", "1", "-i", dp, "-i", P("work/voice.wav")]
    fc = "".join(chains) + "".join(f"[s{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=0[cv];"
    fc += (f"[{base}:v]crop=1280:52:x='mod(t*120,{tw})':y=0[tk];[cv][tk]overlay=0:{H - 52}:shortest=1[v1];"
           f"[{base + 1}:v]format=rgba[dt];[v1][dt]overlay=x={W - 141}:y=21:enable='lt(mod(t,1),0.6)',format=yuv420p[v]")
    out = P("work/next.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + inputs + ["-filter_complex", fc, "-map", "[v]", "-map", f"{base + 2}:a",
           "-c:v", "libx264", "-preset", "veryfast", "-r", "30", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
           "-b:v", "1500k", "-maxrate", "1500k", "-bufsize", "3000k", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-shortest", "-f", "mp4", out]
    subprocess.run(cmd, check=True)
    os.replace(out, P("current.mp4"))
    json.dump({"updated": dt.datetime.now(IST).isoformat(timespec="minutes"), "stamp": stamp,
               "stories": [{"head": it["head"], "src": it["src"], "photo_credit": (ph or {}).get("credit")} for it, ph in zip(items, photos)],
               "every_min": EVERY_MIN, "version": 2},
              open(P("status.json"), "w"), ensure_ascii=False)


def once():
    now = dt.datetime.now(IST)
    if MARKET_SKIP and market_hours(now) and os.path.exists(P("current.mp4")):
        log("market hours, skip"); return
    items = headlines()
    if len(items) < 3:
        log("few headlines"); return
    stamp = now.strftime("%d-%m-%Y %H:%M") + " IST"; t0 = time.time()
    render(items, stamp)
    log(f"bulletin v2 ready ({len(items)} stories) in {time.time() - t0:.0f}s")
    try:
        enqueue_upload(items, now)
    except Exception as e:
        log("enqueue error:", repr(e)[:200])


def enqueue_upload(items, now):
    """Every AUTO_UPLOAD_EVERY_H hours, hand a copy of the bulletin to the publisher (outbox)."""
    if os.environ.get("LIVE_ONLY", "1") == "1":  # Nitesh 24 Dec: news goes ONLY to the 24x7 live stream, no news uploads/reels
        return
    every = float(os.environ.get("AUTO_UPLOAD_EVERY_H", "3") or 0)
    if every <= 0:
        return
    mark = P("last_enqueue.txt")
    last = float(open(mark).read()) if os.path.exists(mark) else 0
    if time.time() - last < every * 3600 - 300:
        return
    ob = P("outbox"); os.makedirs(ob, exist_ok=True)
    name = "bulletin_" + now.strftime("%Y%m%d_%H%M")
    shutil.copy(P("current.mp4"), os.path.join(ob, name + ".mp4"))
    top = items[0]["head"]
    date = now.strftime("%d-%m-%Y")
    title = (f"{top[:70]} | आज की बड़ी खबरें {now.strftime('%I %p')} | GLOBAL FUNN")[:100]
    lines = "\n".join(f"• {it['head']} — स्रोत: {it['src']}" for it in items)
    desc = (f"GLOBAL FUNN हिंदी न्यूज़ बुलेटिन — {date}, {now.strftime('%I:%M %p')} IST\n\n{lines}\n\n"
            "आवाज़: AI (Kokoro). तस्वीरें प्रतीकात्मक हैं (Wikimedia Commons, क्रेडिट स्क्रीन पर).\n"
            "पूरी खबर के लिए मूल स्रोत ज़रूर पढ़ें।\n\n#HindiNews #GLOBALFUNN #BreakingNews #AajKiKhabar")
    job = {"video": name + ".mp4", "title": title, "description": desc,
           "tags": ["hindi news", "aaj ki khabar", "breaking news", "GLOBAL FUNN", "news bulletin"],
           "targets": [t.strip() for t in os.environ.get("BULLETIN_TARGETS", "youtube,facebook").split(",") if t.strip()],
           "privacy": os.environ.get("BULLETIN_PRIVACY", "public"), "synthetic": True}
    tmp = os.path.join(ob, name + ".json.tmp")
    json.dump(job, open(tmp, "w"), ensure_ascii=False)
    os.replace(tmp, os.path.join(ob, name + ".json"))
    open(mark, "w").write(str(time.time()))
    log("queued for upload:", name)


def main():
    os.nice(19); ensure_models()
    while True:
        try:
            once()
        except Exception as e:
            log("error:", repr(e)[:300])
        time.sleep(EVERY_MIN * 60)


if __name__ == "__main__":
    if os.environ.get("NEWS_V3", "1") == "1":  # v3: ~30 min rolling bulletin from the engine's researched newsdesk, every 30 min
        try:
            url = os.environ.get("MAKER_URL", "").replace("maker_v2.py", "maker_v3.py") or \
                  "https://raw.githubusercontent.com/niteshkumar0326-web/global-funn-live-news/live-news-v2/tools/live_vps/maker_v3.py"
            urllib.request.urlretrieve(url, "/m3.py"); sys_path = __import__("sys").path; sys_path.insert(0, "/")
            import runpy; runpy.run_path("/m3.py", run_name="__main__")
        except Exception as e:
            log("v3 start failed, running v2:", repr(e)[:200]); main()
    else:
        main()

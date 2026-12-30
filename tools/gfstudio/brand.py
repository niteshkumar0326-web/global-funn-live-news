"""CreatorPulse: dresses the Global Movie Studio channel (owner 30 Dec 2026: film and web series reviews only).
Banner, description, search keywords, video watermark, one playlist per kind of review, a home page made of those playlists
and clean thumbnails on the older reviews. Every step is done once and remembered; a step YouTube refuses (daily limit) is tried
again the next hour. New reviews join their playlist by themselves. The profile picture cannot be set through YouTube's API."""
import os, re, json, sys, subprocess, urllib.request, urllib.error, threading
import pulse

HERE = os.path.dirname(os.path.abspath(__file__)); ART = HERE + "/assets"; STATE_F = "brand_gms.json"; HANDLE = "@globalfunnmovies"
API = "https://www.googleapis.com/youtube/v3/"; UP = "https://www.googleapis.com/upload/youtube/v3/"
BUSY = threading.Lock()
DESC = """Global Movie Studio पर हर दिन नई फ़िल्म और वेब सीरीज़ का हिंदी रिव्यू मिलता है: बॉलीवुड, साउथ, हॉलीवुड और OTT (Netflix, Prime Video, JioHotstar, SonyLIV, ZEE5).

हर रिव्यू में:
⭐ हमारी रेटिंग, 5 में से
👍 क्या अच्छा है, 👎 क्या कमज़ोर है
🎭 कलाकारों का काम, संगीत, एक्शन और VFX
🎟️ किसे देखनी चाहिए और कौन छोड़ सकता है
🚫 कहानी का कोई स्पॉइलर नहीं

टिकट ख़रीदने या वीकेंड पर सीरीज़ शुरू करने से पहले यहाँ देख लीजिए।

हमारे रिव्यू छपी हुई समीक्षाओं और रिपोर्ट्स की रिसर्च और हमारी अपनी राय से बनते हैं। आवाज़ AI की मदद से बनती है।

Hindi movie review, web series review in Hindi, Bollywood review, South movie review, Hollywood movie review in Hindi, OTT review."""
KEYWORDS = ['movie review in hindi', 'web series review in hindi', 'hindi movie review', 'bollywood movie review', 'south movie review in hindi', 'hollywood movie review in hindi',
            'new movie review', 'OTT review', 'netflix web series review', 'honest movie review', 'फिल्म रिव्यू', 'वेब सीरीज रिव्यू', 'Global Movie Studio']
LISTS = {"bollywood": ("बॉलीवुड मूवी रिव्यू | Bollywood Movie Reviews in Hindi", "नई बॉलीवुड फ़िल्मों के हिंदी रिव्यू: कहानी, अभिनय, खूबियाँ, कमियाँ और हमारी रेटिंग। बिना स्पॉइलर।"),
         "south": ("साउथ मूवी रिव्यू | South Movie Reviews in Hindi", "तमिल, तेलुगु, मलयालम और कन्नड़ फ़िल्मों के हिंदी रिव्यू। बिना स्पॉइलर।"),
         "hollywood": ("हॉलीवुड मूवी रिव्यू | Hollywood Movie Reviews in Hindi", "नई हॉलीवुड फ़िल्मों के हिंदी रिव्यू। बिना स्पॉइलर।"),
         "series": ("वेब सीरीज़ रिव्यू | Web Series Reviews in Hindi", "Netflix, Prime Video, JioHotstar, SonyLIV और ZEE5 की नई वेब सीरीज़ के हिंदी रिव्यू। बिना स्पॉइलर।")}
OLD = {"king": "bollywood", "adhure hum adhure tum": "bollywood", "avengers: doomsday": "hollywood", "the further mis-adventures of cliff booth": "hollywood",
       "dada": "south", "aakasamlo oka tara": "south", "athimanoharam": "south", "irandu vaanam": "south"}


def log(*a): pulse.log("[brand]", *a)
def st(): return pulse._load(STATE_F, {})
def info(): s = st(); return {"done": s.get("done", []), "playlists": s.get("lists", {}), "listed": len(s.get("in", {})), "thumbs": len(s.get("thumbs2", [])), "note": s.get("note", "")}


def send(url, tok, body, ctype):
    r = urllib.request.Request(url, data=body, method="POST", headers={"Authorization": "Bearer " + tok, "Content-Type": ctype})
    try:
        with urllib.request.urlopen(r, timeout=120) as f: return json.loads(f.read().decode() or "{}")
    except urllib.error.HTTPError as e: raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:300]}")


def call(path, tok, method="GET", data=None): return pulse.req(API + path, method, data, headers={"Authorization": "Bearer " + tok})
def quoted(ws): return " ".join('"' + w + '"' if " " in w else w for w in ws)


def look(slot, tok, ch):
    """banner + texts. Everything else in the channel's settings is sent back unchanged"""
    url = send(UP + "channelBanners/insert?uploadType=media", tok, open(f"{ART}/gms_banner.jpg", "rb").read(), "image/jpeg")["url"]
    b = ch.get("brandingSettings") or {}; c = {k: v for k, v in (b.get("channel") or {}).items() if k in ("title", "unsubscribedTrailer", "trackingAnalyticsAccountId", "country", "defaultLanguage")}
    c.update(description=DESC, keywords=quoted(KEYWORDS)); c.setdefault("country", "IN")
    call("channels?part=brandingSettings", tok, "PUT", {"id": ch["id"], "brandingSettings": {"channel": c, "image": {"bannerExternalUrl": url}}})


def mark(slot, tok, ch):
    x = "gmsbrand"; meta = json.dumps({"timing": {"type": "offsetFromStart", "offsetMs": "3000"}, "position": {"type": "corner", "cornerPosition": "topRight"}})
    body = f"--{x}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{x}\r\nContent-Type: image/png\r\n\r\n".encode() + open(f"{ART}/gms_mark.png", "rb").read() + f"\r\n--{x}--".encode()
    send(UP + f"watermarks/set?channelId={ch['id']}&uploadType=multipart", tok, body, "multipart/related; boundary=" + x)


def reviews(slot):
    """uploaded review videos (not Shorts): (project id, video id, kind)"""
    out = []
    for p in pulse.posts():
        m = re.match(r"fc-(rv[0-9a-f]{8}b?)/", p.get("src", ""))
        if not m or p["slot"] != slot or p["status"] != "uploaded" or p.get("kind") != "long" or not p.get("yt_id"): continue
        try: pr = json.load(open(f"{pulse.PD}/funncut/{m.group(1)}.json", encoding="utf-8"))["project"]
        except Exception: pr = {}
        t = str(pr.get("review_of") or p.get("title", "").split(" Movie Review")[0]).lower()
        k = "series" if pr.get("series") else pr.get("kind"); k = k if k in LISTS else OLD.get(t)
        out.append((m.group(1), p["yt_id"], k, pr))
    return out


def once(s, name, f, *a):
    if name in s.setdefault("done", []) or s.setdefault("tries", {}).get(name, 0) >= 6: return
    try: f(*a); s["done"].append(name); log("done:", name)
    except Exception as e:
        m = " ".join(str(e).split())[:300]; s["note"] = f"{name}: {m}"; log("later:", name, m)
        if "quota" in m.lower(): pulse._save(STATE_F, s); raise
        if "insufficient" not in m.lower(): s["tries"][name] = s["tries"].get(name, 0) + 1  # upload permission only: waits until the channel is connected again
    pulse._save(STATE_F, s)


def tick():
    if not pulse.reviews_only() or not BUSY.acquire(blocking=False): return
    try:
        slot = next(iter(pulse.movie_slots()), None)
        if not slot or not pulse.token(slot): return
        tok = pulse.access(slot); s = st()
        ch = (call("channels?part=snippet,brandingSettings&mine=true", tok).get("items") or [{}])[0]
        if (ch.get("snippet") or {}).get("customUrl", "").lower() != HANDLE: log("another channel is connected here, nothing changed:", (ch.get("snippet") or {}).get("customUrl")); return
        once(s, "look", look, slot, tok, ch); once(s, "watermark", mark, slot, tok, ch)
        rv = reviews(slot)
        done = s.setdefault("thumbs2", [])
        if "thumb_round" not in s: s["thumb_round"] = [vid for _, vid, _, pr in rv if pr.get("scenes") and int(pr.get("rev") or 1) >= 3]; pulse._save(STATE_F, s)  # reviews made before the new thumbnail
        for fid, vid, _, pr in rv:
            if vid not in s["thumb_round"] or vid in done: continue
            os.makedirs(pulse.OUT + "/gms-thumbs", exist_ok=True); rel = f"gms-thumbs/{fid}.jpg"
            subprocess.run([sys.executable, HERE + "/review_ui.py", f"{pulse.PD}/funncut/{fid}.json", pulse.OUT + "/" + rel, "--thumb"], check=True, timeout=300, cwd=HERE)
            note = pulse.set_thumb(slot, vid, rel)
            if note: s["note"] = "thumbnail: " + str(note)[:200]; break
            done.append(vid); pulse._save(STATE_F, s); log("new thumbnail", vid)
        ls = s.setdefault("lists", {}); inn = s.setdefault("in", {})
        for fid, vid, k, _ in rv:
            if not k or vid in inn: continue
            if k not in ls:
                t, d = LISTS[k]; r = call("playlists?part=snippet,status", tok, "POST", {"snippet": {"title": t, "description": d, "defaultLanguage": "hi"}, "status": {"privacyStatus": "public"}})
                ls[k] = r["id"]; pulse._save(STATE_F, s)
            call("playlistItems?part=snippet", tok, "POST", {"snippet": {"playlistId": ls[k], "position": 0, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
            inn[vid] = k; pulse._save(STATE_F, s); log("in playlist", k, vid)
        for k in LISTS:
            if k in ls: once(s, "home-" + k, lambda k=k: call("channelSections?part=snippet,contentDetails", tok, "POST", {"snippet": {"type": "singlePlaylist"}, "contentDetails": {"playlists": [ls[k]]}}))
        if len(s["done"]) >= 2 and len(done) == len(s["thumb_round"]): s.pop("note", None)
        pulse._save(STATE_F, s)
    except Exception as e: s = st(); s["note"] = " ".join(str(e).split())[:300]; pulse._save(STATE_F, s); log("stopped for now:", s["note"])
    finally: BUSY.release()


def start(): threading.Thread(target=tick, daemon=True).start()

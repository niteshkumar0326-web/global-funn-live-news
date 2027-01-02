"""CreatorPulse engine (runs inside GLOBAL FUNN Video Studio on the VPS). Free, stdlib only.

Metricool-style features for YouTube channels:
- Channels: connect up to N YouTube channels with Google OAuth (owner clicks Allow once).
- Planner: posts queue with date/time (IST), auto-plan for every new studio video.
- Publisher: at the planned time, mode "api" uploads via YouTube Data API (resumable),
  mode "manual" marks the post "due" so the owner downloads and uploads in Studio.
- Analytics: channel stats, last 28 days (YouTube Analytics API), recent videos, best time to post.
- Competitors: track other channels (public data), latest videos and outliers.
- Keywords: YouTube search suggestions (vidIQ-style idea helper).

Secrets (client secret, refresh tokens, API key) stay in /data/pulse on the VPS and are never
sent back to the browser.
"""
import re, os, json, time, uuid, threading, datetime, urllib.request, urllib.parse, urllib.error, http.client, math, secrets, traceback

DATA = os.environ.get("GF_DATA", "/data"); PD = DATA + "/pulse"; OUT = DATA + "/out"
os.makedirs(PD + "/tokens", exist_ok=True)
PUBLIC_BASE = os.environ.get("PULSE_PUBLIC_BASE", "https://ai.globalfunn.in/pulse").rstrip("/")
REDIRECT = PUBLIC_BASE + "/api/pulse/oauth/callback"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
SCOPES = " ".join(["https://www.googleapis.com/auth/youtube.upload",
                   "https://www.googleapis.com/auth/youtube.force-ssl",
                   "https://www.googleapis.com/auth/youtube.readonly",
                   "https://www.googleapis.com/auth/yt-analytics.readonly"])
LOCK = threading.RLock(); NONCES = {}; CACHE = {}
DEFAULT_SLOTS = [
    {"slot": "gf", "name": "GLOBAL FUNN", "niche": "Tech, Mobile Unboxing, AI & Reviews", "category": "28", "autoplan": True},
    {"slot": "gc", "name": "Global Comedy", "niche": "Comedy", "category": "23", "autoplan": False},
    {"slot": "jb", "name": "Julie Bhakti Sagar", "niche": "Bhakti 4K", "category": "22", "autoplan": False},
    {"slot": "jc", "name": "Julie Comedy", "niche": "Desi Relatable 3D Comedy", "category": "23", "autoplan": False},
    {"slot": "rp", "name": "RagaPulse", "niche": "Bhakti Afro-House & Indian Night-Drive Deep House (4K Music)", "category": "10", "autoplan": False},
    {"slot": "gn", "name": "GLOBAL FUNN Live News", "handle": "@GLOBALFUNNLiveNews", "channel_id": "UCmcZKg3Ab7N2yGsshxrqtgQ", "niche": "Dhanbad, Jharkhand & India Breaking News (24x7)", "category": "25", "autoplan": True},
    {"slot": "jk", "name": "Julie Kahani & Shorts", "niche": "3D Hindi Moral Stories, Desi Comedy & Daily Shorts", "category": "24", "autoplan": False},
]


def now(): return datetime.datetime.now(IST)
def log(*a): print(now().strftime("%d %b %H:%M:%S"), "[pulse]", *a, flush=True)


def _load(name, default):
    try: return json.load(open(f"{PD}/{name}"))
    except Exception: return default


def _save(name, obj):
    tmp = f"{PD}/{name}.tmp"; json.dump(obj, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, f"{PD}/{name}")


def settings(): return _load("settings.json", {"client_id": "", "client_secret": "", "api_key": "", "mode": "manual", "audited": False})
def slots(): return _load("channels.json", DEFAULT_SLOTS)
def posts(): return _load("posts.json", [])
def comps(): return _load("competitors.json", {})
def token(slot): return _load(f"tokens/{slot}.json", None)


def reviews_only():
    """owner 30 Dec 2026: Global Movie Studio carries only film and web series reviews (no cartoons, no own films, no film-making
    explainers, no music). Setting movie_reviews_only = off brings the old mix back"""
    return str(settings().get("movie_reviews_only") or "on").lower() not in ("0", "off", "no")


def movie_slots(): return [c["slot"] for c in slots() if "movie" in (c.get("name", "") + " " + c.get("niche", "")).lower()]
OTHER_SRC = re.compile(r"^(toonfilm-|movie_|show-|bgm-|fc-auto|f\d{3}_)")


def off_topic(p, mv):
    """a planned upload of the movie channel that the engine made itself and that is not a review; videos added by hand stay"""
    return p.get("slot") in mv and p.get("status") in ("scheduled", "due") and bool(OTHER_SRC.match(p.get("src", "")))


# ---------------- HTTP helpers ----------------
def req(url, method="GET", data=None, headers=None, form=False, timeout=60):
    h = dict(headers or {}); body = None
    if data is not None:
        if form: body = urllib.parse.urlencode(data).encode(); h["Content-Type"] = "application/x-www-form-urlencoded"
        else: body = json.dumps(data).encode(); h["Content-Type"] = "application/json; charset=UTF-8"
    r = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            t = resp.read().decode() or "{}"
            return json.loads(t) if t.strip().startswith(("{", "[")) else t
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:600]
        try: msg = json.loads(msg)["error"]["message"]
        except Exception: pass
        raise RuntimeError(f"HTTP {e.code}: {msg}")


def access(slot):
    """Valid access token for a connected channel (refreshes when needed)."""
    with LOCK:
        t = token(slot)
        if not t: raise RuntimeError("channel connect nahi hai")
        if t.get("access_token") and t.get("exp", 0) > time.time() + 120: return t["access_token"]
        s = settings()
        r = req("https://oauth2.googleapis.com/token", "POST", {"client_id": s["client_id"], "client_secret": s["client_secret"],
                "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}, form=True)
        t["access_token"] = r["access_token"]; t["exp"] = time.time() + int(r.get("expires_in", 3600))
        _save(f"tokens/{slot}.json", t); return t["access_token"]


def yt(path, params, slot=None):
    """YouTube Data API GET. Uses the channel's token, else API key, else any connected channel's token."""
    s = settings(); q = dict(params); h = {}
    use = slot if slot and token(slot) else None
    if not use and s.get("api_key"): q["key"] = s["api_key"]
    else:
        use = use or next((c["slot"] for c in slots() if token(c["slot"])), None)
        if not use: raise RuntimeError("Settings mein API key daaliye ya ek channel connect kijiye")
        h["Authorization"] = "Bearer " + access(use)
    return req("https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(q), headers=h)


# ---------------- OAuth ----------------
def oauth_url(slot):
    s = settings()
    if not s.get("client_id") or not s.get("client_secret"): raise RuntimeError("Pehle Settings mein Client ID aur Secret daaliye")
    n = secrets.token_urlsafe(24); NONCES[n] = (slot, time.time())
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": s["client_id"], "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent select_account", "include_granted_scopes": "true", "state": n})


def _after_connect():
    """the movie channel's waiting private round and channel look start as soon as the permission is there"""
    try:
        hide_copies(); import brand; brand.tick()
    except Exception as e: log("after connect", e)


def oauth_callback(qs):
    n = qs.get("state", [""])[0]; code = qs.get("code", [""])[0]
    slot, t0 = NONCES.pop(n, (None, 0))
    if not slot or time.time() - t0 > 900: raise RuntimeError("link purana ho gaya, app se dobara Connect dabaiye")
    if not code: raise RuntimeError(qs.get("error", ["permission nahi mili"])[0])
    s = settings()
    r = req("https://oauth2.googleapis.com/token", "POST", {"code": code, "client_id": s["client_id"], "client_secret": s["client_secret"],
            "redirect_uri": REDIRECT, "grant_type": "authorization_code"}, form=True)
    if not r.get("refresh_token"): raise RuntimeError("refresh token nahi mila; myaccount.google.com/permissions se app hata kar dobara try kijiye")
    t = {"refresh_token": r["refresh_token"], "access_token": r["access_token"], "exp": time.time() + int(r.get("expires_in", 3600)), "scope": r.get("scope", "")}
    ch = req("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true", headers={"Authorization": "Bearer " + t["access_token"]})
    it = (ch.get("items") or [{}])[0]; old = token(slot) or {}
    if old.get("channel_id") and it.get("id") != old["channel_id"]: raise RuntimeError(f"galat channel chuna gaya ({it.get('snippet', {}).get('title', '?')}); purana connection waisa hi hai, dobara karke '{old.get('title')}' chuniye")
    t.update(channel_id=it.get("id", ""), title=it.get("snippet", {}).get("title", ""),
             thumb=it.get("snippet", {}).get("thumbnails", {}).get("default", {}).get("url", ""), connected_at=now().isoformat(timespec="minutes"))
    _save(f"tokens/{slot}.json", t); log("connected", slot, t["title"], "edit permission:", "force-ssl" in t["scope"])
    if slot in movie_slots() and reviews_only(): threading.Thread(target=_after_connect, daemon=True).start()
    else:
        import dress; dress.start(slot); threading.Thread(target=hide_copies, daemon=True).start()
    return t["title"] or "channel"


# ---------------- Planner ----------------
def best_hours(slot, kind="long"):
    """Best IST hours: from the channel's own recent videos when there are enough, else India defaults."""
    try:
        a = analytics(slot, cached_only=True)
        vids = [v for v in (a or {}).get("videos", []) if v.get("views") is not None]
        if len(vids) >= 6:
            score = {}
            for v in vids:
                d = datetime.datetime.fromisoformat(v["published"].replace("Z", "+00:00")).astimezone(IST)
                age = max(1, (now() - d).days)
                score.setdefault(d.hour, []).append(v["views"] / math.sqrt(age))
            ranked = sorted(score, key=lambda h: -sum(score[h]) / len(score[h]))
            if kind in ("bgm", "bgm_short"):  # music has its own listening times; keep them apart from the talk videos
                return ([6, 7, 22] if kind == "bgm" else [15, 16, 14]), "music ke liye subah/raat"
            return ranked[:3], "aapke channel ke data se"
    except Exception: pass
    return ({"short": [12, 19, 21], "bgm": [6, 7, 22], "bgm_short": [15, 16, 14]}.get(kind, [19, 18, 20])), "India audience ka aam samay (data aane par badlega)"


NEWER = ("global funn tech ai", "global gaming", "julie kitchen", "julie health", "julie lifestyle", "julie travel")
def newer(slot, name=None):
    """the six newer channels: strictly 3 long videos and 3 Shorts a day (owner 31 Dec 2026: an empty channel gives a viewer nothing to watch)"""
    if name is None: name = next((c.get("name", "") for c in slots() if c["slot"] == slot), "")
    return (name or "").strip().lower() in NEWER


def at_once(slot, kind, ps, after=None):
    """on a newer channel a finished video does not wait for the evening: up now, an hour after the last one of its kind, until the day has its 3"""
    t = now(); day = t.strftime("%Y-%m-%d"); used = sorted(p["publish_at"] for p in ps if p["slot"] == slot and p.get("kind") == kind and p["status"] != "failed" and (p.get("publish_at") or "")[:10] == day)
    if len(used) >= 3: return None
    at = max(t + datetime.timedelta(minutes=4), t.replace(hour=7, minute=0, second=0, microsecond=0)); at = max(at, after) if after else at
    for u in used:
        u = datetime.datetime.fromisoformat(u).replace(tzinfo=t.tzinfo)
        if abs((at - u).total_seconds()) < 3600: at = u + datetime.timedelta(hours=1)
    return at if at.strftime("%Y-%m-%d") == day else None


def next_slot_time(slot, kind, after=None):
    hrs, _ = best_hours(slot, kind); after = after or now()
    # at most PER_DAY posts of a kind per channel per day, never two in the same hour
    per_day = int(os.environ.get("PER_DAY", "2"))
    ch = next((c for c in slots() if c["slot"] == slot), {})
    nm = (ch.get("name", "") + " " + ch.get("niche", "")).lower()
    if "julie" in nm and "bhakti" in nm and kind in ("long", "short", "bgm", "bgm_short"): per_day = max(per_day, int(os.environ.get("KATHA_PER_DAY", "3")))
    big = slot == os.environ.get("TOPIC_SLOT", "gf")  # GLOBAL FUNN has YouTube advanced features: more uploads a day
    if kind in ("long", "short"): per_day = max(per_day, 4 if big else 3)  # several topics a day, each with its Short
    ps = [p for p in posts() if not p.get("redo")]  # held until it is made again (redo.py): it gets a new time then, so it does not block this one
    if kind in ("long", "short") and newer(slot):
        t = at_once(slot, kind, ps, after if after and after > now() else None)
        if t: return t
    mine = [p["publish_at"] for p in ps if p["slot"] == slot and p.get("kind") == kind and p["status"] != "failed"]
    # total uploads per channel per day (all kinds), so YouTube's per-channel upload limit is not hit
    cap_all = int(os.environ.get("DAILY_UPLOAD_CAP", "8")) + (6 if big else 0)
    every = [p["publish_at"] for p in ps if p["slot"] == slot and p["status"] != "failed" and p.get("publish_at")]
    hrs = list(dict.fromkeys(hrs + [h for h in (13, 17, 20, 9, 11, 15, 22) if h not in hrs]))
    for day in range(0, 60):
        d0 = after + datetime.timedelta(days=day); ds = d0.strftime("%Y-%m-%d")
        used = [x for x in mine if x[:10] == ds]
        if len(used) >= per_day or sum(1 for x in every if x[:10] == ds) >= cap_all: continue
        for h in hrs:
            t = d0.replace(hour=h, minute=0, second=0, microsecond=0)
            if t > after + datetime.timedelta(minutes=20) and not any(x[:13] == t.isoformat()[:13] for x in used): return t
    return after + datetime.timedelta(hours=2)


def add_post(p):
    with LOCK:
        ps = posts()
        if p.get("id"):
            for i, x in enumerate(ps):
                if x["id"] == p["id"]:
                    if x["status"] in ("uploading", "uploaded"): raise RuntimeError("upload ho chuka post badla nahi ja sakta")
                    x.update({k: v for k, v in p.items() if k in ("slot", "kind", "src", "title", "desc", "tags", "publish_at", "privacy", "status", "thumb", "ai")})
                    _save("posts.json", ps); return x
        p = {"id": uuid.uuid4().hex[:10], "slot": "gf", "kind": "long", "privacy": "public", "status": "scheduled", "tags": [],
             "created": now().isoformat(timespec="minutes"), **p}
        if not p.get("publish_at"): p["publish_at"] = next_slot_time(p["slot"], p["kind"]).isoformat(timespec="minutes")
        ps.append(p); _save("posts.json", ps); return p


def del_post(pid):
    with LOCK: _save("posts.json", [p for p in posts() if p["id"] != pid])


def autoplan(slot, vid):
    """Plan long video + Short for a finished studio video (vid = studio topic id)."""
    try: m = json.load(open(f"{OUT}/{vid}/meta.json"))
    except Exception: raise RuntimeError("video nahi mila")
    made = []
    if any(p.get("src", "").startswith(vid + "/") and p["slot"] == slot for p in posts()): raise RuntimeError("is video ka plan pehle se hai")
    tags = m.get("tags") or []
    if isinstance(tags, str): tags = [x.strip() for x in tags.split(",") if x.strip()]
    if m.get("kind") == "bgm":
        if os.path.exists(f"{OUT}/{vid}/video.mp4"):
            made.append(add_post({"slot": slot, "kind": "bgm", "src": f"{vid}/video.mp4", "thumb": f"{vid}/thumbnail.jpg",
                                  "title": m.get("title", vid), "desc": m.get("desc", ""), "tags": tags, "ai": False}))
        if os.path.exists(f"{OUT}/{vid}/short.mp4"):
            made.append(add_post({"slot": slot, "kind": "bgm_short", "src": f"{vid}/short.mp4", "title": m.get("short_title", vid),
                                  "desc": m.get("short_desc", ""), "tags": tags, "ai": False}))
        return made
    if os.path.exists(f"{OUT}/{vid}/video.mp4"):
        made.append(add_post({"slot": slot, "kind": "long", "src": f"{vid}/video.mp4", "thumb": f"{vid}/thumbnail.jpg",
                              "title": m.get("title", vid), "desc": m.get("desc", ""), "tags": tags}))
    if os.path.exists(f"{OUT}/{vid}/short.mp4"):
        st = m.get("short_tags") or tags
        if isinstance(st, str): st = [x.strip() for x in st.split(",") if x.strip()]
        t = next_slot_time(slot, "short", datetime.datetime.fromisoformat(made[0]["publish_at"]) if made else now())
        made.append(add_post({"slot": slot, "kind": "short", "src": f"{vid}/short.mp4", "title": m.get("short_title") or m.get("title", vid),
                              "desc": m.get("short_desc") or m.get("desc", ""), "tags": st, "publish_at": t.isoformat(timespec="minutes")}))
    return made


def on_video_made(vid, only=None):
    for c in slots():
        if c.get("autoplan") and (only is None or c["slot"] == only):
            try: autoplan(c["slot"], vid); log("autoplanned", vid, "->", c["slot"])
            except Exception as e: log("autoplan skip", vid, e)


# ---------------- Uploader ----------------
THUMB_HOLD_H = 6


def quota_reset():
    """YouTube counts its daily limits from midnight Pacific; 13:40 IST is safely after it"""
    r = now().replace(hour=13, minute=40, second=0, microsecond=0)
    return r if r > now() else r + datetime.timedelta(days=1)


def thumb_hold(slot, until=None):
    """no thumbnail tries for this channel ("*" = all) before this time: a refused try costs 50 of the 10,000 daily units"""
    h = {k: v for k, v in _load("thumb_hold.json", {}).items() if v > now().isoformat()}
    if until is not None: h.pop(slot, None); h.update({slot: until.isoformat()} if until else {}); _save("thumb_hold.json", h)
    return slot in h or "*" in h


def set_thumb(slot, vid, thumb):
    """custom thumbnail of an uploaded video; returns "" or why it was refused (403 = the channel's phone number is not verified yet)"""
    if thumb_hold(slot): return "thumbnail baad mein lagega: YouTube ne is channel ko abhi mana kiya hai (phone verify: youtube.com/verify) ya aaj ki limit poori hai"
    try:
        con = http.client.HTTPSConnection("www.googleapis.com", timeout=120)
        with open(f"{OUT}/{thumb}", "rb") as f: data = f.read()
        con.request("POST", f"/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media", data,
                    {"Authorization": "Bearer " + access(slot), "Content-Type": "image/jpeg"})
        r = con.getresponse(); b = r.read(); con.close()
        if r.status == 200: return ""
        log("thumbnail refused", slot, vid, r.status, b[:200])
        if r.status == 403 and b"quota" in b.lower():
            thumb_hold("*", quota_reset()); return "thumbnail nahi laga: aaj ki YouTube limit poori, kal apne aap lagega"
        if r.status == 403: thumb_hold(slot, now() + datetime.timedelta(hours=THUMB_HOLD_H))
        if r.status == 403: return "thumbnail nahi laga (403): youtube.com/verify par is channel ka phone number verify kijiye, phir apne aap lag jayega"
        return f"thumbnail nahi laga ({r.status}): apne aap dobara try hoga"
    except Exception as e: return f"thumbnail nahi laga: {e}"


def thumb_retry(days=14):
    """thumbnails YouTube refused are tried again; one refusal per channel and round is enough"""
    old = (now() - datetime.timedelta(days=days)).isoformat(timespec="minutes"); stop = set(); done = 0
    todo = [p for p in posts() if p["status"] == "uploaded" and p.get("thumb_note") and p.get("yt_id") and p.get("thumb") and (p.get("uploaded_at") or "") > old]
    for p in todo:
        if p["slot"] in stop or thumb_hold(p["slot"]) or not token(p["slot"]) or not os.path.exists(f"{OUT}/{p['thumb']}"): continue
        note = set_thumb(p["slot"], p["yt_id"], p["thumb"])
        if note: stop.add(p["slot"])
        else: done += 1; log("thumbnail set later", p["slot"], p["yt_id"])
        with LOCK:
            ps = posts()
            for x in ps:
                if x["id"] == p["id"]:
                    if note: x["thumb_note"] = note
                    else: x.pop("thumb_note", None)
            _save("posts.json", ps)
    return done


def upload(p):
    s = settings(); path = f"{OUT}/{p['src']}"
    if not os.path.exists(path): raise RuntimeError("video file nahi mili: " + p["src"])
    c = next((x for x in slots() if x["slot"] == p["slot"]), {})
    if p["src"].startswith("news-"):
        import livetv
        if (token(p["slot"]) or {}).get("channel_id") != livetv.NEWS_CHANNEL_ID: raise RuntimeError("news sirf GLOBAL FUNN Live News channel par jayegi")
    title = p["title"][:100]
    if p["kind"] in ("short", "bgm_short") and "#shorts" not in (title + p.get("desc", "")).lower(): title = (title[:91] + " #Shorts")
    meta = {"snippet": {"title": title, "description": p.get("desc", "")[:4900], "tags": p.get("tags", [])[:30],
                        "categoryId": c.get("category", "22"), "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": p.get("privacy", "public"), "selfDeclaredMadeForKids": False, "containsSyntheticMedia": bool(p.get("ai", True))}}
    size = os.path.getsize(path); tok = access(p["slot"])
    con = http.client.HTTPSConnection("www.googleapis.com", timeout=120)
    con.request("POST", "/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=true", json.dumps(meta),
                {"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    r = con.getresponse(); body = r.read()
    if r.status != 200: raise RuntimeError(f"upload start fail {r.status}: {body[:1200]!r}")
    loc = urllib.parse.urlparse(r.getheader("Location")); con.close()
    start, CH, res = 0, 8 * 1024 * 1024, None
    with open(path, "rb") as f:
        while start < size:
            f.seek(start); chunk = f.read(CH); end = start + len(chunk) - 1
            for attempt in range(5):
                try:
                    con = http.client.HTTPSConnection(loc.netloc, timeout=300)
                    con.request("PUT", loc.path + "?" + loc.query, chunk, {"Authorization": "Bearer " + access(p["slot"]),
                                "Content-Length": str(len(chunk)), "Content-Range": f"bytes {start}-{end}/{size}"})
                    r = con.getresponse(); body = r.read(); con.close(); break
                except Exception as e:
                    if attempt == 4: raise
                    time.sleep(5 * (attempt + 1))
            if r.status == 308:
                rg = r.getheader("Range"); start = int(rg.split("-")[1]) + 1 if rg else start
            elif r.status in (200, 201):
                res = json.loads(body); break
            else: raise RuntimeError(f"upload fail {r.status}: {body[:1200]!r}")
    if not res: raise RuntimeError("upload adhoora raha")
    vid = res["id"]
    if p["kind"] not in ("short", "bgm_short") and p.get("thumb") and os.path.exists(f"{OUT}/{p['thumb']}"):
        note = set_thumb(p["slot"], vid, p["thumb"])
        if note: p["thumb_note"] = note
    return vid


QUOTA = {"until": datetime.datetime(2000, 1, 1, tzinfo=IST), "slots": {}}  # until = all channels; slots = one channel's own upload limit
try:  # the hold survives restarts, so a restart never fires held uploads early
    _q = _load("quota.json", {})
    if _q.get("v") == 2: QUOTA = {"until": datetime.datetime.fromisoformat(_q["until"]), "slots": {k: datetime.datetime.fromisoformat(v) for k, v in _q.get("slots", {}).items()}}
except Exception: pass


def upload_hold(slot, msg):
    """YouTube refused an upload because of a limit. uploadLimitExceeded is that one channel's own limit: only it waits (3 h);
    quotaExceeded is the app's daily limit: every channel waits for the reset; rateLimitExceeded: a short pause"""
    if "uploadLimitExceeded" in msg: QUOTA["slots"][slot] = t = now() + datetime.timedelta(hours=3); who = "channel " + slot
    elif "quotaExceeded" in msg: QUOTA["until"] = t = quota_reset(); who = "all channels"
    else: QUOTA["until"] = t = now() + datetime.timedelta(minutes=15); who = "all channels (too fast)"
    try: _save("quota.json", {"v": 2, "until": QUOTA["until"].isoformat(), "slots": {k: v.isoformat() for k, v in QUOTA["slots"].items()}})
    except Exception: pass
    log("upload limit:", who, "wait till", t.strftime("%d %b %H:%M"), msg[:300]); return t


def already_up(p, ps):
    """the same video (same title, channel and kind) went up in the last 30 days; music titles repeat on purpose"""
    if str(p.get("kind", "")).startswith("bgm"): return None
    old = (now() - datetime.timedelta(days=30)).isoformat(timespec="minutes"); t = (p.get("title") or "").strip()
    return next((x for x in ps if x["id"] != p["id"] and x["status"] == "uploaded" and x["slot"] == p["slot"] and x.get("kind") == p.get("kind")
                 and (x.get("title") or "").strip() == t and (x.get("uploaded_at") or "") > old), None) if t else None


def publisher():
    import redo
    while True:
        try:
            due = None
            with LOCK:
                ps = posts(); t = now()
                if reviews_only():
                    mv = movie_slots(); drop = [p for p in ps if off_topic(p, mv)]
                    if drop: ps = [p for p in ps if p not in drop]; log("not a review, taken off the movie channel's plan:", [p.get("title", "")[:50] for p in drop])
                for p in sorted(ps, key=lambda x: x.get("publish_at", "")):
                    if p["status"] == "scheduled" and datetime.datetime.fromisoformat(p["publish_at"]).replace(tzinfo=IST) <= t:
                        if settings().get("mode") == "api" and token(p["slot"]):
                            if t < QUOTA["until"] or t < QUOTA["slots"].get(p["slot"], t): continue  # a YouTube limit: wait, keep order
                            if redo.waits(p): p["redo"] = True; continue  # an old render: made again first (redo.py)
                            if p.get("redo") and newer(p["slot"]): continue  # just made again, its hour is past: redo.tick gives it a place in today's 3 + 3, or tomorrow
                            dup = already_up(p, ps)
                            if dup: p.update(status="failed", error=f"yahi video pehle ja chuka hai (youtu.be/{dup.get('yt_id')}), dobara nahi bheja"); log("duplicate, not uploaded", p["id"], p["title"][:60]); continue
                            p["status"] = "uploading"; due = dict(p)
                        else: p["status"] = "due"; p["note"] = "Samay ho gaya — download karke YouTube Studio se upload kijiye"
                        break
                _save("posts.json", ps)
            if due and due["status"] == "uploading":
                upd = {}
                try:
                    vid = upload(due); upd = {"status": "uploaded", "yt_id": vid, "uploaded_at": now().isoformat(timespec="minutes"),
                                              "note": "" if settings().get("audited") else "Audit se pehle API upload private-lock ho sakta hai"}
                    log("uploaded", due["id"], vid)
                    try:
                        import meta; meta.enqueue({**due, "yt_id": vid})  # Shorts -> FB/IG Reels, long -> FB link post; all -> Telegram
                    except Exception as e: log("meta queue", e)
                except Exception as e:
                    msg = str(e)
                    if "quotaExceeded" in msg or "uploadLimitExceeded" in msg or "rateLimitExceeded" in msg:
                        upload_hold(due["slot"], msg)
                        upd = {"status": "scheduled", "note": "Aaj ki YouTube upload limit poori — limit reset hone par apne aap upload hoga"}
                    else:
                        upd = {"status": "failed", "error": msg[:400]}; log("upload fail", due["id"], e)
                with LOCK:
                    ps = posts()
                    for p in ps:
                        if p["id"] == due["id"]: p.update(upd); p.pop("thumb_note", None); p.update({k: due[k] for k in ("thumb_note",) if k in due})
                    _save("posts.json", ps)
                continue
        except Exception: traceback.print_exc()
        time.sleep(45)


def upload_now(pid):
    with LOCK:
        ps = posts()
        for p in ps:
            if p["id"] == pid:
                if not token(p["slot"]): raise RuntimeError("channel connect nahi hai")
                p["status"] = "scheduled"; p["publish_at"] = now().isoformat(timespec="minutes"); p.pop("error", None)
                _save("posts.json", ps); return p
    raise RuntimeError("post nahi mila")


def mark(pid, status, yt_id=""):
    with LOCK:
        ps = posts()
        for p in ps:
            if p["id"] == pid: p["status"] = status; p["yt_id"] = yt_id or p.get("yt_id", ""); p["note"] = ""
        _save("posts.json", ps)


# ---------------- Analytics ----------------
def _videos_stats(ids, slot=None):
    out = []
    for i in range(0, len(ids), 50):
        r = yt("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])}, slot)
        for v in r.get("items", []):
            st = v.get("statistics", {}); sn = v.get("snippet", {})
            out.append({"id": v["id"], "title": sn.get("title", ""), "published": sn.get("publishedAt", ""),
                        "thumb": sn.get("thumbnails", {}).get("medium", {}).get("url", ""), "duration": v.get("contentDetails", {}).get("duration", ""),
                        "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)), "comments": int(st.get("commentCount", 0))})
    return out


def channel_overview(channel_id=None, handle=None, slot=None, n=25):
    q = {"part": "snippet,statistics,contentDetails"}
    if channel_id: q["id"] = channel_id
    elif handle: q["forHandle"] = handle if handle.startswith("@") else "@" + handle
    else: q["mine"] = "true"
    r = yt("channels", q, slot); it = (r.get("items") or [None])[0]
    if not it: raise RuntimeError("channel nahi mila")
    up = it["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = yt("playlistItems", {"part": "contentDetails", "playlistId": up, "maxResults": n}, slot)
    vids = _videos_stats([x["contentDetails"]["videoId"] for x in pl.get("items", [])], slot)
    st = it.get("statistics", {})
    return {"id": it["id"], "title": it["snippet"]["title"], "thumb": it["snippet"].get("thumbnails", {}).get("default", {}).get("url", ""),
            "subs": int(st.get("subscriberCount", 0)), "views": int(st.get("viewCount", 0)), "videos_count": int(st.get("videoCount", 0)), "videos": vids}


def analytics(slot, cached_only=False):
    k = "an:" + slot
    if k in CACHE and time.time() - CACHE[k][0] < 600: return CACHE[k][1]
    if cached_only: return CACHE.get(k, (0, None))[1]
    t = token(slot)
    if not t: raise RuntimeError("channel connect nahi hai")
    o = channel_overview(t.get("channel_id"), slot=slot)
    end = now().date() - datetime.timedelta(days=1); start = end - datetime.timedelta(days=27)
    try:
        r = req("https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode({
            "ids": "channel==MINE", "startDate": start.isoformat(), "endDate": end.isoformat(),
            "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes", "dimensions": "day", "sort": "day"}),
            headers={"Authorization": "Bearer " + access(slot)})
        o["daily"] = [{"day": row[0], "views": row[1], "minutes": row[2], "avd": row[3], "avp": row[4], "subs": row[5] - row[6], "likes": row[7]} for row in r.get("rows", [])]
    except Exception as e: o["daily"] = []; o["daily_error"] = str(e)[:200]
    CACHE[k] = (time.time(), o)
    hrs, why = best_hours(slot); hs, _ = best_hours(slot, "short")
    o["best"] = {"long": hrs, "short": hs, "why": why}
    return o


# ---------------- Competitors + keywords ----------------
def competitor(slot, ref, remove=False):
    with LOCK:
        c = comps(); lst = c.setdefault(slot, [])
        if remove: c[slot] = [x for x in lst if x["id"] != ref]; _save("competitors.json", c); return None
        ref = ref.strip().rstrip("/").split("/")[-1]
        o = channel_overview(channel_id=ref if ref.startswith("UC") else None, handle=None if ref.startswith("UC") else ref, n=5)
        if not any(x["id"] == o["id"] for x in lst): lst.append({"id": o["id"], "title": o["title"]})
        _save("competitors.json", c); return o


def competitors(slot):
    k = "cp:" + slot
    if k in CACHE and time.time() - CACHE[k][0] < 1800: return CACHE[k][1]
    out = []
    for x in comps().get(slot, []):
        try:
            o = channel_overview(channel_id=x["id"], n=15); vs = o["videos"]
            med = sorted(v["views"] for v in vs)[len(vs) // 2] if vs else 0
            for v in vs: v["outlier"] = round(v["views"] / med, 1) if med else 0
            o["videos"] = sorted(vs, key=lambda v: -v["outlier"])[:6]; o["median"] = med; out.append(o)
        except Exception as e: out.append({"id": x["id"], "title": x["title"], "error": str(e)[:200], "videos": []})
    CACHE[k] = (time.time(), out); return out


def keywords(q):
    u = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode({"client": "firefox", "ds": "yt", "hl": "hi", "gl": "IN", "q": q})
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "ignore")
        base = json.loads(r)[1]
    except Exception: base = []
    more = []
    for suf in ("kaise", "kya hai", "2027", "trick"):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u.replace(urllib.parse.quote_plus(q), urllib.parse.quote_plus(q + " " + suf)),
                                       headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "ignore")
            more += json.loads(r)[1]
        except Exception: pass
    seen, res = set(), []
    for i, w in enumerate(base + more):
        if w not in seen: seen.add(w); res.append({"q": w, "rank": i})
    return res[:40]


# ---------------- state for the dashboard ----------------
def state():
    s = settings(); cs = []
    for c in slots():
        t = token(c["slot"]) or {}
        cs.append({**c, "connected": bool(t.get("refresh_token")), "yt_title": t.get("title", ""), "yt_id": t.get("channel_id", ""), "thumb": t.get("thumb", "")})
    return {"settings": {"client_id": s.get("client_id", ""), "has_secret": bool(s.get("client_secret")), "has_api_key": bool(s.get("api_key")), "has_pollinations_key": bool(s.get("pollinations_key")), "ai_keys": {k: bool(s.get(k)) for k in ("gemini_key", "groq_key", "openrouter_key", "cf_account", "cf_token", "tg_token", "pixabay_key", "yt_stream_key")}, "tg_chats": s.get("tg_chats", ""),
                         "mode": s.get("mode", "manual"), "audited": bool(s.get("audited")), "redirect_uri": REDIRECT,
                         "origin": PUBLIC_BASE.split("/pulse")[0]},
            "meta": _meta_info(), "movie": _movie_info(), "toonfilm": _toonfilm_info(), "cmdfilm": _cmdfilm_info(), "channels": cs, "posts": sorted(posts(), key=lambda p: p.get("publish_at", "")), "competitors": comps(), "now": now().isoformat(timespec="minutes")}


def _movie_info():
    try:
        import movie; return movie.info()
    except Exception as e: return {"error": str(e)[:200]}


def _toonfilm_info():
    try:
        import toonfilm_mgr; return toonfilm_mgr.info()
    except Exception as e: return {"error": str(e)[:200]}


def _cmdfilm_info():
    try:
        import cmdfilm; return cmdfilm.info()
    except Exception as e: return {"error": str(e)[:200]}


def _meta_info():
    try:
        import meta; return meta.info()
    except Exception as e: return {"error": str(e)[:200]}


def save_settings(b):
    with LOCK:
        s = settings()
        for k in ("client_id", "client_secret", "api_key", "pollinations_key", "gemini_key", "groq_key", "openrouter_key", "cf_account", "cf_token", "meta_app_id", "meta_app_secret", "kaggle_user", "kaggle_key", "movie_slot", "movie_res", "pixabay_key", "movie_minutes", "movie_writer", "movie_gemini_model", "img_week_min", "songs_autoplan", "fc_per_day", "fc_new_channels", "tg_token", "tg_chats", "fc_news", "newsdesk", "yt_stream_key", "live_news", "news_upload", "news_upload_hours", "live_blocks", "live_from"):
            if str(b.get(k, "")).strip(): s[k] = str(b[k]).strip()
        if b.get("mode") in ("manual", "api"): s["mode"] = b["mode"]
        if "audited" in b: s["audited"] = bool(b["audited"])
        _save("settings.json", s)
        if isinstance(b.get("channels"), list):
            cur = {c["slot"]: c for c in slots()}
            for c in b["channels"]:
                if c.get("slot") in cur: cur[c["slot"]].update({k: c[k] for k in ("name", "niche", "category", "autoplan") if k in c})
            _save("channels.json", list(cur.values()))


def channel_add(b):
    with LOCK:
        cs = slots(); name = str(b.get("name", "")).strip()[:60]
        if not name: raise RuntimeError("channel ka naam likhiye")
        slot = "c" + uuid.uuid4().hex[:6]
        cs.append({"slot": slot, "name": name, "niche": str(b.get("niche", ""))[:80], "category": str(b.get("category", "22")), "autoplan": bool(b.get("autoplan"))})
        _save("channels.json", cs)


def channel_remove(slot):
    with LOCK:
        if any(p["slot"] == slot and p["status"] in ("scheduled", "uploading") for p in posts()): raise RuntimeError("is channel ke scheduled post pehle hataiye")
        _save("channels.json", [c for c in slots() if c["slot"] != slot]); disconnect(slot)


def disconnect(slot):
    try: os.remove(f"{PD}/tokens/{slot}.json")
    except FileNotFoundError: pass


# ---------------- Channel Doctor: find & fix missing title/description/tags ----------------
WEAK_T = re.compile(r"^(\w+ \d{1,2}, \d{4}|VID[-_ ]?\d+.*|IMG[-_ ]?\d+.*|Untitled.*|[\d\s_-]+)$", re.I)


def doctor(slot):
    """every upload of the channel with its problems (needs a connected channel)"""
    ch = yt("channels", {"part": "contentDetails", "mine": "true"}, slot)["items"][0]
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]; ids, tok = [], None
    for _ in range(4):
        q = {"part": "contentDetails", "playlistId": up, "maxResults": 50}
        if tok: q["pageToken"] = tok
        r = yt("playlistItems", q, slot); ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]; tok = r.get("nextPageToken")
        if not tok: break
    out = []
    for i in range(0, len(ids), 50):
        r = yt("videos", {"part": "snippet,status", "id": ",".join(ids[i:i + 50])}, slot)
        for v in r.get("items", []):
            sn = v["snippet"]; t = sn.get("title", ""); issues = []
            if len(t) < 15 or WEAK_T.match(t.strip()) or "Ã" in t or "à¤" in t: issues.append("title")
            if len(sn.get("description", "")) < 60: issues.append("description")
            if not sn.get("tags"): issues.append("tags")
            out.append({"id": v["id"], "title": t, "desc": sn.get("description", "")[:300], "tags": sn.get("tags", []),
                        "thumb": sn.get("thumbnails", {}).get("medium", {}).get("url", ""), "privacy": v["status"].get("privacyStatus"),
                        "category": sn.get("categoryId"), "issues": issues})
    return out


def fix_video(slot, vid, title=None, desc=None, tags=None):
    cur = yt("videos", {"part": "snippet", "id": vid}, slot)["items"][0]["snippet"]
    sn = {"title": (title or cur["title"])[:100], "description": desc if desc is not None else cur.get("description", ""),
          "tags": tags if tags is not None else cur.get("tags", []), "categoryId": cur.get("categoryId", "22"),
          "defaultLanguage": cur.get("defaultLanguage", "hi")}
    r = req("https://www.googleapis.com/youtube/v3/videos?part=snippet", "PUT", {"id": vid, "snippet": sn},
            headers={"Authorization": "Bearer " + access(slot)})
    log("doctor fixed", slot, vid); return {"ok": True, "title": r.get("snippet", {}).get("title")}


HIDE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "series", "hide_videos.txt")
HIDE_ROUND, HIDE_DAY = 20, 60  # one video costs 51 of the 10,000 daily units; thumbnails of new videos need the rest


def hide_list():
    """the owner's list, after it the daily cartoon films that this engine put on the movie channel (their Shorts too)"""
    try: out = [tuple(l.split()[:2]) for l in open(HIDE_FILE) if l.strip() and not l.startswith("#")]
    except OSError: out = []
    try: out = [tuple(x) for x in json.load(open(OUT + "/../pulse/bare_uploads.json"))] + out  # uploads made without pictures (redo.py)
    except (OSError, ValueError): pass
    if reviews_only(): out = [x for x in dict.fromkeys([(p["slot"], p["yt_id"]) for p in posts() if p.get("yt_id") and p.get("status") == "uploaded" and p.get("src", "").startswith("toonfilm-")] + out)]
    return out


def hide_copies():
    """videos in series/hide_videos.txt: public -> private, once each; every other status field stays. What the owner makes
    public again later stays public. A refused try (daily limit) is repeated the next hour"""
    st = _load("hidden_videos.json", {}); done = st.setdefault("done", []); day = quota_reset().strftime("%Y-%m-%d")
    if st.get("day") != day: st.update(day=day, n=0)
    left = min(HIDE_ROUND, HIDE_DAY - st["n"]); new = 0; noscope = set(); mv = movie_slots() if reviews_only() else []
    for slot, vid in hide_list():
        if left <= new and slot not in mv: continue  # the movie channel's cartoons go first, whatever the day's share
        if vid in done or slot in noscope or not token(slot): continue
        try:
            h = {"Authorization": "Bearer " + access(slot)}
            it = req("https://www.googleapis.com/youtube/v3/videos?part=status,snippet&id=" + vid, headers=h).get("items") or []
            if not it or it[0]["snippet"]["channelId"] != token(slot).get("channel_id"): log("hide: not on this channel, left alone", slot, vid); done.append(vid); continue
            keep = {k: v for k, v in it[0]["status"].items() if k in ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia")}
            if it[0]["status"].get("privacyStatus") == "public":
                req("https://www.googleapis.com/youtube/v3/videos?part=status", "PUT", {"id": vid, "status": {**keep, "privacyStatus": "private"}}, headers=h); new += 1
            done.append(vid)
        except Exception as e:
            log("hide: later", slot, vid, " ".join(str(e).split())[:200])
            if "insufficient" not in str(e).lower(): break
            noscope.add(slot)  # this channel was connected with upload permission only; the others go on
    st["n"] += new; _save("hidden_videos.json", st)
    if new: log("made private:", new, "- still to do:", sum(v not in done for _, v in hide_list()))


def start():
    threading.Thread(target=publisher, daemon=True).start()
    try:
        import meta; meta.start()
    except Exception as e: log("meta start", e)
    try:
        import movie; movie.start()
        import songs; songs.start()  # original bhajans with ACE-Step on Kaggle
        import images; images.start()  # own image factory (FLUX on Kaggle)
        import newsdesk; newsdesk.start()  # researched reports for the 24x7 live news stream
        import livetv; livetv.start()  # 24x7 YouTube Live news (maker + streamer)
        import livebox; livebox.start()  # one scheduled live a day on GLOBAL FUNN and Julie Bhakti Sagar
        threading.Thread(target=lambda: (time.sleep(300), __import__("inspire").refresh()), daemon=True).start()  # follow inspiration channels
    except Exception as e: log("movie start", e)
    try:
        import toonfilm_mgr; toonfilm_mgr.start()  # daily 1 hour Hindi cartoon movie (Kaggle CPU) for Global Movie Studio
    except Exception as e: log("toonfilm start", e)
    try:
        import cmdfilm; cmdfilm.start()  # "topic do, video lo": one command -> one finished video
    except Exception as e: log("cmdfilm start", e)


def api(method, path, qs, body):
    """Route /api/pulse/* -> (code, obj). Caller checks PIN."""
    p = path[len("/api/pulse/"):]
    if method == "GET":
        if p == "state": return 200, state()
        if p == "analytics": return 200, analytics(qs.get("slot", ["gf"])[0])
        if p == "competitors": return 200, competitors(qs.get("slot", ["gf"])[0])
        if p == "keywords": return 200, keywords(qs.get("q", [""])[0])
        if p == "lookup": return 200, channel_overview(handle=qs.get("q", [""])[0], n=10)
        if p == "doctor": return 200, doctor(qs.get("slot", ["gf"])[0])
    else:
        if p == "settings": save_settings(body); return 200, state()
        if p == "oauth_url": return 200, {"url": oauth_url(body.get("slot", "gf"))}
        if p == "disconnect": disconnect(body.get("slot", "")); return 200, state()
        if p == "meta_oauth_url":
            import meta; return 200, {"url": meta.oauth_url()}
        if p == "meta_map":
            import meta; meta.set_map(body.get("slot", ""), body.get("fb_page", ""), body.get("on", True), body.get("ig", True)); return 200, state()
        if p == "meta_disconnect":
            import meta; meta.disconnect(body.get("uid")); return 200, state()
        if p == "meta_invite":
            import meta; return 200, {"url": meta.invite()}
        if p == "meta_retry":
            import meta; return 200, meta.retry(body.get("id"))
        if p == "movie_bench":
            import movie; return 200, movie.bench()
        if p == "movie_restart":
            import movie; return 200, movie.restart_week()
        if p == "movie_rescue":
            import movie; return 200, movie.rescue()
        if p == "movie_test":
            import movie; return 200, movie.test_ai()
        if p == "movie_enable":
            import movie; return 200, movie.set_enabled(body.get("on", True))
        if p == "toonfilm_run":
            import toonfilm_mgr; return 200, toonfilm_mgr.run_now()
        if p == "cmdfilm_make":
            import cmdfilm; return 200, cmdfilm.make(body.get("topic"), body.get("minutes", 1), body.get("aspect", "9:16"), body.get("slot", ""), body.get("voice", "male"))
        if p == "channel_add": channel_add(body); return 200, state()
        if p == "channel_remove": channel_remove(body.get("slot", "")); return 200, state()
        if p == "post": return 200, add_post({k: v for k, v in body.items() if k != "pin"})
        if p == "post_delete": del_post(body.get("id")); return 200, state()
        if p == "upload_now": return 200, upload_now(body.get("id"))
        if p == "fix_video": return 200, fix_video(body.get("slot", "gf"), body.get("id"), body.get("title"), body.get("desc"), body.get("tags"))
        if p == "mark": mark(body.get("id"), body.get("status", "done"), body.get("yt_id", "")); return 200, state()
        if p == "autoplan": return 200, {"made": autoplan(body.get("slot", "gf"), body.get("vid", ""))}
        if p == "competitor": return 200, {"added": competitor(body.get("slot", "gf"), body.get("ref", ""), bool(body.get("remove")))}
    return 404, {"error": "not found"}

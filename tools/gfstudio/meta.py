"""CreatorPulse -> Facebook Page + Instagram posting (Meta Graph API).

Every Short that CreatorPulse uploads to YouTube is also posted as a Reel on the channel's Facebook Page and its linked
Instagram professional account (when the channel is mapped). One Facebook login covers all Pages the owner manages.

Setup (once): a Meta app (developers.facebook.com, type Business) with "Facebook Login for Business"; its App ID and
App Secret go into CreatorPulse Settings; then "Facebook connect" in the app. While the Meta app stays in Development
mode only its admins can use it, which is exactly the owner's own Pages, so no app review is needed.
"""
import os, json, time, datetime, threading, subprocess, secrets, urllib.parse, urllib.request, urllib.error, traceback, queue

import pulse

GV = "v21.0"
G = f"https://graph.facebook.com/{GV}"
REDIRECT = pulse.PUBLIC_BASE + "/api/pulse/meta/callback"
SCOPES = "pages_show_list,pages_read_engagement,pages_manage_posts,instagram_basic,instagram_content_publish,business_management"
NONCES = {}
JOBS = queue.Queue()
log = lambda *a: pulse.log("[meta]", *a)


def accounts():
    """every connected Facebook login (owner's, Julie's, ...), keyed by Facebook user id"""
    m = pulse._load("meta.json", {})
    if m.get("user_token") and not m.get("accounts"):  # one-account file from before
        m = {"accounts": {"legacy": {k: m[k] for k in ("user", "user_token", "pages", "connected_at") if k in m}}}
    return m.get("accounts", {})


def acct():
    """all Pages from all connected accounts, as one list"""
    pages = []
    for uid, a in accounts().items():
        for p in a.get("pages", []): pages.append({**p, "account": a.get("user", ""), "uid": uid})
    users = [a.get("user", "") for a in accounts().values()]
    return {"user": ", ".join(u for u in users if u), "pages": pages}


def graph(path, method="GET", params=None, timeout=60):
    q = urllib.parse.urlencode(params or {})
    if method == "GET":
        r = urllib.request.Request(f"{G}/{path}?{q}")
    else:
        r = urllib.request.Request(f"{G}/{path}", data=q.encode(), method=method, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:600]
        try: msg = json.loads(msg)["error"]["message"]
        except Exception: pass
        raise RuntimeError(f"Meta {e.code}: {msg}")


def rupload(url, token, path):
    """send the video bytes to Meta's upload host in one request"""
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        r = urllib.request.Request(url, data=fh, method="POST", headers={"Authorization": "OAuth " + token, "offset": "0",
                                   "file_size": str(size), "Content-Length": str(size), "Content-Type": "application/octet-stream"})
        try:
            with urllib.request.urlopen(r, timeout=900) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Meta upload {e.code}: {e.read().decode()[:300]}")


# ---------------- login ----------------
def oauth_url():
    s = pulse.settings()
    if not s.get("meta_app_id") or not s.get("meta_app_secret"): raise RuntimeError("Pehle Settings mein Meta App ID aur App Secret daaliye")
    n = secrets.token_urlsafe(24); NONCES[n] = time.time()
    return f"https://www.facebook.com/{GV}/dialog/oauth?" + urllib.parse.urlencode(
        {"client_id": s["meta_app_id"], "redirect_uri": REDIRECT, "state": n, "scope": SCOPES, "response_type": "code"})


def callback(qs):
    n = qs.get("state", [""])[0]; code = qs.get("code", [""])[0]
    if time.time() - NONCES.pop(n, 0) > 900: raise RuntimeError("link purana ho gaya, app se dobara Facebook connect dabaiye")
    if not code: raise RuntimeError(qs.get("error_description", qs.get("error", ["permission nahi mili"]))[0])
    s = pulse.settings()
    r = graph("oauth/access_token", params={"client_id": s["meta_app_id"], "client_secret": s["meta_app_secret"], "redirect_uri": REDIRECT, "code": code})
    long = graph("oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": s["meta_app_id"],
                                                "client_secret": s["meta_app_secret"], "fb_exchange_token": r["access_token"]})
    utok = long["access_token"]
    pages = []
    d = graph("me/accounts", params={"fields": "id,name,access_token,instagram_business_account{id,username}", "limit": 100, "access_token": utok})
    for p in d.get("data", []):
        ig = p.get("instagram_business_account") or {}
        pages.append({"id": p["id"], "name": p["name"], "token": p["access_token"], "ig_id": ig.get("id", ""), "ig_user": ig.get("username", "")})
    me = graph("me", params={"fields": "id,name", "access_token": utok})
    with pulse.LOCK:
        accs = accounts(); new_ids = {q["id"] for q in pages}
        if any(p["id"] in new_ids for p in accs.get("legacy", {}).get("pages", [])): accs.pop("legacy")  # same person reconnecting
        accs[me.get("id", "x")] = {"user": me.get("name", ""), "user_token": utok, "pages": pages, "connected_at": pulse.now().isoformat(timespec="minutes")}
        pulse._save("meta.json", {"accounts": accs})
    automap(pages)
    log("connected", me.get("name"), [p["name"] for p in pages])
    return f"{me.get('name', 'Facebook')} — {len(pages)} Page(s)"


def _norm(s): return "".join(ch for ch in s.lower() if ch.isalnum())


def automap(pages):
    """match each YouTube channel to the Facebook Page with the closest name (owner can change it in Settings)"""
    with pulse.LOCK:
        cs = pulse.slots()
        for c in cs:
            if c.get("fb_page"): continue
            cn = _norm(c.get("name", ""))
            hits = [p for p in pages if cn and (cn == _norm(p["name"]) or ((cn in _norm(p["name"]) or _norm(p["name"]) in cn) and abs(len(_norm(p["name"])) - len(cn)) <= 3))]
            best = min(hits, key=lambda p: abs(len(_norm(p["name"])) - len(cn)), default=None)  # closest name, so "GLOBAL FUNN" != "GLOBAL FUNN Bhakti"
            if best: c.update(fb_page=best["id"], meta_on=True)
        pulse._save("channels.json", cs)


def set_map(slot, page_id, on=True, ig=True):
    with pulse.LOCK:
        cs = pulse.slots()
        for c in cs:
            if c["slot"] == slot: c.update(fb_page=page_id or "", meta_on=bool(on and page_id), meta_ig=bool(ig))
        pulse._save("channels.json", cs)


def disconnect(uid=None):
    """remove one Facebook account (or all when uid is empty); channels mapped to its Pages stop posting"""
    with pulse.LOCK:
        accs = accounts()
        gone = [p["id"] for k, a in accs.items() if not uid or k == uid for p in a.get("pages", [])]
        accs = {k: a for k, a in accs.items() if uid and k != uid}
        pulse._save("meta.json", {"accounts": accs})
        cs = pulse.slots()
        for c in cs:
            if c.get("fb_page") in gone: c.update(fb_page="", meta_on=False)
        pulse._save("channels.json", cs)


INVITES = "meta_invites.json"


def invite():
    """a link another person (e.g. Julie) opens on her own phone to connect HER Facebook + Instagram; valid 7 days"""
    with pulse.LOCK:
        inv = {k: t for k, t in pulse._load(INVITES, {}).items() if t > time.time()}
        k = secrets.token_urlsafe(18); inv[k] = time.time() + 7 * 86400; pulse._save(INVITES, inv)
    return pulse.PUBLIC_BASE + "/api/pulse/meta/start?inv=" + k


def start_from_invite(k):
    if pulse._load(INVITES, {}).get(k, 0) < time.time(): raise RuntimeError("Yeh link purana ho gaya — CreatorPulse se naya link banwaiye")
    return oauth_url()


def info():
    a = acct(); s = pulse.settings()
    return {"app": bool(s.get("meta_app_id") and s.get("meta_app_secret")), "app_id": s.get("meta_app_id", ""), "redirect_uri": REDIRECT,
            "user": a.get("user", ""), "connected_at": "",
            "accounts": [{"uid": k, "user": x.get("user", ""), "connected_at": x.get("connected_at", ""), "pages": len(x.get("pages", []))} for k, x in accounts().items()],
            "pages": [{k: p[k] for k in ("id", "name", "ig_id", "ig_user", "account")} for p in a.get("pages", [])],
            "map": {c["slot"]: {"fb_page": c.get("fb_page", ""), "on": bool(c.get("meta_on")), "ig": c.get("meta_ig", True)} for c in pulse.slots()}}


# ---------------- posting ----------------
def media_ok(path):
    """does this file meet the Reels spec as it is? (H.264 4:2:0, 1080x1920 at most, AAC up to 48 kHz)"""
    try:
        d = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,pix_fmt,width,height,sample_rate", "-of", "json", path], text=True))
        v = next(x for x in d["streams"] if x["codec_type"] == "video"); a = next((x for x in d["streams"] if x["codec_type"] == "audio"), None)
        return (v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p" and v["height"] <= 1920 and v["width"] <= 1080
                and (a is None or (a["codec_name"] == "aac" and int(a["sample_rate"]) <= 48000)))
    except Exception: return False


def meta_file(src):
    """the copy sent to Meta: the original when it meets the Reels spec, else a clean 1080x1920 version. Instagram refuses
    4:4:4 colour and 96 kHz sound ("ProcessingFailedError"), which the cinematic pass used to write"""
    d = os.path.dirname(src)
    for f in (os.path.join(d, "short_1080.mp4"), src):
        if os.path.exists(f) and media_ok(f): return f
    c = os.path.join(d, "short_meta.mp4")
    if os.path.exists(c) and os.path.getmtime(c) >= os.path.getmtime(src) and media_ok(c): return c
    tmp = c + ".tmp.mp4"
    subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-i", src, "-vf",
                    "scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:-1:-1,setsar=1,format=yuv420p",
                    "-r", "30", "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "21", "-maxrate", "12M", "-bufsize", "24M", "-g", "60",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", tmp], check=True, timeout=1800)
    os.replace(tmp, c); return c


def caption(p):
    tags = " ".join("#" + "".join(ch for ch in t if ch.isalnum()) for t in (p.get("tags") or [])[:5] if t)
    body = "\n".join(l for l in (p.get("desc") or "").splitlines()[:3] if l.strip() and "http" not in l)
    return (p.get("title", "").replace("#Shorts", "").replace("#shorts", "").strip() + "\n\n" + body + "\n\n" + tags).strip()[:2100]


def fb_reel(page, path, text):
    st = graph(f"{page['id']}/video_reels", "POST", {"upload_phase": "start", "access_token": page["token"]})
    rupload(st["upload_url"], page["token"], path)
    graph(f"{page['id']}/video_reels", "POST", {"upload_phase": "finish", "video_id": st["video_id"], "video_state": "PUBLISHED",
                                                 "description": text, "access_token": page["token"]})
    return st["video_id"]


def ig_reel(page, path, text):
    """publish a Reel. Instagram sometimes fails to process a good file, so a failed attempt starts again with a new
    container; the last attempt lets Instagram fetch the file from our public link instead. Nothing is public until
    media_publish, so attempts that fail before it can never post twice"""
    for i, wait in enumerate((60, 180, 0)):
        try: cid = ig_container(page, path, text, by_link=(i == 2)); break
        except Exception as e:
            if i == 2: raise
            log("IG attempt", i + 1, "failed, trying again:", str(e)[:200]); time.sleep(wait)
    return graph(f"{page['ig_id']}/media_publish", "POST", {"creation_id": cid, "access_token": page["token"]})["id"]


def ig_container(page, path, text, by_link=False):
    q = {"media_type": "REELS", "caption": text, "share_to_feed": "true", "access_token": page["token"]}
    if by_link: q["video_url"] = pulse.PUBLIC_BASE + "/out/" + urllib.parse.quote(os.path.relpath(path, pulse.OUT))
    else: q["upload_type"] = "resumable"
    c = graph(f"{page['ig_id']}/media", "POST", q)
    if not by_link: rupload(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GV}/{c['id']}", page["token"], path)
    for _ in range(60):  # Instagram processes the video before it can be published
        s = graph(c["id"], params={"fields": "status_code,status", "access_token": page["token"]})
        if s.get("status_code") == "FINISHED": break
        if s.get("status_code") == "ERROR": raise RuntimeError("Instagram processing error: " + str(s.get("status", ""))[:200])
        time.sleep(10)
    else: raise RuntimeError("Instagram processing took too long")
    return c["id"]


def fb_link(page, yt_id, text):
    """a long YouTube video as a link post on the Facebook Page (drives viewers to YouTube; FB Reels max out at 90 s)"""
    return graph(f"{page['id']}/feed", "POST", {"message": text, "link": f"https://youtu.be/{yt_id}", "access_token": page["token"]})["id"]


def tg_chats():
    """Settings 'tg_chats': one line per channel, slot=@telegram_channel (or chat id); '*=@x' for every channel"""
    out = {}
    for ln in str(pulse.settings().get("tg_chats") or "").replace(",", "\n").splitlines():
        if "=" in ln:
            k, v = [x.strip() for x in ln.split("=", 1)]
            if k and v: out[k] = v
    return out


def telegram(post):
    """send the new YouTube video (title + link, YouTube shows the preview) to the channel's Telegram channel"""
    tok = (pulse.settings().get("tg_token") or "").strip(); ch = tg_chats(); chat = ch.get(post["slot"]) or ch.get("*")
    if not (tok and chat and post.get("yt_id")): return {}
    url = f"https://youtu.be/{post['yt_id']}" if post.get("kind") not in ("short", "bgm_short") else f"https://youtube.com/shorts/{post['yt_id']}"
    text = (post.get("title", "").strip() + "\n\n▶ " + url)[:4000]
    try:
        pulse.req(f"https://api.telegram.org/bot{tok}/sendMessage", "POST", {"chat_id": chat, "text": text}, timeout=30)
        log("Telegram", post["id"], chat); return {"tg": chat}
    except Exception as e:
        msg = str(e).replace(tok, "***")[:200]; log("Telegram fail", post["id"], msg); return {"tg_error": msg}


FB_HOLD_H, FB_RETRY_MIN = 6, 45


def _fb_hold(page_id=None):
    """Facebook said "you post too often" for this page: respect it. With a page id, start a pause; returns {page: until}"""
    h = {k: v for k, v in pulse._load("fb_hold.json", {}).items() if v > time.time()}
    if page_id: h[page_id] = time.time() + FB_HOLD_H * 3600; pulse._save("fb_hold.json", h); log("FB pause", page_id, f"{FB_HOLD_H}h (Facebook limit)")
    return h


def _fb_limited(e): return "limit how often" in str(e).lower() or '"code":368' in str(e).replace(" ", "")


def _fb(post, page, send, what):
    """one Facebook post, unless the page is on pause"""
    if page["id"] in _fb_hold(): return {"fb_error": "Facebook ne thodi der rok lagayi hai; apne aap baad mein jayega", "fb_wait": True}
    try: r = send(); log(what, post["id"], r); return {"fb_id": r, "fb_wait": False}
    except Exception as e:
        log(what, "fail", post["id"], e); lim = _fb_limited(e)
        if lim: _fb_hold(page["id"])
        return {"fb_error": str(e)[:300], "fb_wait": lim}


def fb_retry_next():
    """after the pause, one waiting post (newest first, last 2 days) goes out per round, never a burst"""
    old = (pulse.now() - datetime.timedelta(days=2)).isoformat(timespec="minutes"); held = _fb_hold(); page = {c["slot"]: c.get("fb_page") for c in pulse.slots()}
    todo = [p for p in pulse.posts() if (p.get("fb_wait") or _fb_limited(p.get("fb_error") or "")) and not p.get("fb_id") and p.get("status") == "uploaded" and (p.get("uploaded_at") or "") > old and page.get(p["slot"]) not in held]
    todo = [p for p in todo if p.get("kind") not in ("short", "bgm_short") or os.path.exists(f"{pulse.OUT}/{p['src']}")]  # the reel file is gone: nothing to send
    if todo: JOBS.put(max(todo, key=lambda p: p["uploaded_at"])); return True


def share(post):
    """post one uploaded video to the channel's Facebook Page / Instagram / Telegram; returns fields to store on the post"""
    out = {} if post.get("tg") else telegram(post)  # a retry sends only what is still missing, never a second copy
    c = next((x for x in pulse.slots() if x["slot"] == post["slot"]), {})
    page = next((p for p in acct().get("pages", []) if p["id"] == c.get("fb_page")), None)
    if not (c.get("meta_on") and page): return out
    if post.get("kind") not in ("short", "bgm_short"):  # long video: link post on the Page (only once the video is public)
        if pulse.settings().get("audited") and post.get("yt_id") and not post.get("fb_id"):
            out.update(_fb(post, page, lambda: fb_link(page, post["yt_id"], caption(post)), "FB link post"))
        return out
    path = meta_file(f"{pulse.OUT}/{post['src']}"); text = caption(post)
    if not post.get("fb_id"):
        out.update(_fb(post, page, lambda: fb_reel(page, path, text), "FB reel"))
    if page.get("ig_id") and not post.get("ig_id") and c.get("meta_ig", True):
        try: out["ig_id"] = ig_reel(page, path, text); log("IG reel", post["id"], out["ig_id"])
        except Exception as e: out["ig_error"] = str(e)[:300]; log("IG fail", post["id"], e)
    return out


def enqueue(post):
    tg = bool((pulse.settings().get("tg_token") or "").strip() and tg_chats())
    if acct().get("pages") or tg: JOBS.put(dict(post))


def worker():
    while True:
        post = JOBS.get()
        try:
            res = share(post)
            if res:
                with pulse.LOCK:
                    ps = pulse.posts()
                    for p in ps:
                        if p["id"] == post["id"]:
                            p.update(res)
                            for a, b in (("fb_id", "fb_error"), ("ig_id", "ig_error"), ("tg", "tg_error")):
                                if res.get(a): p.pop(b, None)  # a successful retry clears the old error
                    pulse._save("posts.json", ps)
        except Exception: traceback.print_exc()


def retry(pid):
    p = next((x for x in pulse.posts() if x["id"] == pid), None)
    if not p or p.get("status") != "uploaded": raise RuntimeError("pehle YouTube par upload hona chahiye")
    for k in ("fb_error", "ig_error", "tg_error"): p.pop(k, None)
    JOBS.put(p); return {"queued": True}


def summary():
    """for the Control Center: who is connected, which channels post where, today's shares"""
    today = pulse.now().strftime("%Y-%m-%d"); a = acct(); pages = {p["id"]: p for p in a.get("pages", [])}; tg = tg_chats()
    chans = []
    for c in pulse.slots():
        pg = pages.get(c.get("fb_page") or "")
        chans.append({"slot": c["slot"], "name": c.get("name", c["slot"]), "fb": pg["name"] if (pg and c.get("meta_on")) else None,
                      "ig": (pg.get("ig_user") if pg and c.get("meta_on") and c.get("meta_ig", True) else None), "tg": tg.get(c["slot"]) or tg.get("*")})
    ps = [p for p in pulse.posts() if str(p.get("uploaded_at", ""))[:10] == today]
    fails = [{"id": p["id"], "title": p.get("title", "")[:60], "err": (p.get("fb_error") or p.get("ig_error") or p.get("tg_error"))[:160]}
             for p in pulse.posts()[-80:] if p.get("fb_error") or p.get("ig_error") or p.get("tg_error")][-8:]
    return {"accounts": [x["user"] for x in info()["accounts"]], "channels": chans, "telegram_bot": bool((pulse.settings().get("tg_token") or "").strip()),
            "today": {"fb": sum(1 for p in ps if p.get("fb_id")), "ig": sum(1 for p in ps if p.get("ig_id")), "tg": sum(1 for p in ps if p.get("tg"))},
            "fails": fails, "long_links_live": bool(pulse.settings().get("audited"))}


def _retry_loop():
    while True:
        time.sleep(FB_RETRY_MIN * 60)
        try: fb_retry_next()
        except Exception as e: log("FB retry", e)


def start():
    threading.Thread(target=worker, daemon=True).start(); threading.Thread(target=_retry_loop, daemon=True).start()

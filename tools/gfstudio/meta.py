"""CreatorPulse -> Facebook Page + Instagram posting (Meta Graph API).

Every Short that CreatorPulse uploads to YouTube is also posted as a Reel on the channel's Facebook Page and its linked
Instagram professional account (when the channel is mapped). One Facebook login covers all Pages the owner manages.

Setup (once): a Meta app (developers.facebook.com, type Business) with "Facebook Login for Business"; its App ID and
App Secret go into CreatorPulse Settings; then "Facebook connect" in the app. While the Meta app stays in Development
mode only its admins can use it, which is exactly the owner's own Pages, so no app review is needed.
"""
import os, json, time, threading, subprocess, secrets, urllib.parse, urllib.request, urllib.error, traceback, queue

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
def meta_file(src):
    """a 1080x1920 copy for Meta (4K uploads are bigger than Reels need and can be refused)"""
    d = os.path.dirname(src); c = os.path.join(d, "short_1080.mp4")
    if os.path.exists(c): return c
    try:
        h = int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height", "-of", "csv=p=0", src], text=True).strip())
    except Exception: h = 0
    if h and h <= 1920: return src
    subprocess.run(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-i", src, "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", c], check=True)
    return c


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
    c = graph(f"{page['ig_id']}/media", "POST", {"media_type": "REELS", "upload_type": "resumable", "caption": text,
                                                   "share_to_feed": "true", "access_token": page["token"]})
    rupload(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{GV}/{c['id']}", page["token"], path)
    for _ in range(60):  # Instagram processes the video before it can be published
        s = graph(c["id"], params={"fields": "status_code,status", "access_token": page["token"]})
        if s.get("status_code") == "FINISHED": break
        if s.get("status_code") == "ERROR": raise RuntimeError("Instagram processing error: " + str(s.get("status", ""))[:200])
        time.sleep(10)
    else: raise RuntimeError("Instagram processing took too long")
    return graph(f"{page['ig_id']}/media_publish", "POST", {"creation_id": c["id"], "access_token": page["token"]})["id"]


def share(post):
    """post one uploaded Short to the channel's Facebook Page and Instagram; returns fields to store on the post"""
    c = next((x for x in pulse.slots() if x["slot"] == post["slot"]), {})
    page = next((p for p in acct().get("pages", []) if p["id"] == c.get("fb_page")), None)
    if not (c.get("meta_on") and page): return {}
    path = meta_file(f"{pulse.OUT}/{post['src']}"); text = caption(post); out = {}
    try: out["fb_id"] = fb_reel(page, path, text); log("FB reel", post["id"], out["fb_id"])
    except Exception as e: out["fb_error"] = str(e)[:300]; log("FB fail", post["id"], e)
    if page.get("ig_id") and c.get("meta_ig", True):
        try: out["ig_id"] = ig_reel(page, path, text); log("IG reel", post["id"], out["ig_id"])
        except Exception as e: out["ig_error"] = str(e)[:300]; log("IG fail", post["id"], e)
    return out


def enqueue(post):
    if post.get("kind") in ("short", "bgm_short") and acct().get("pages"): JOBS.put(dict(post))


def worker():
    while True:
        post = JOBS.get()
        try:
            res = share(post)
            if res:
                with pulse.LOCK:
                    ps = pulse.posts()
                    for p in ps:
                        if p["id"] == post["id"]: p.update(res)
                    pulse._save("posts.json", ps)
        except Exception: traceback.print_exc()


def retry(pid):
    p = next((x for x in pulse.posts() if x["id"] == pid), None)
    if not p or p.get("status") != "uploaded": raise RuntimeError("pehle YouTube par upload hona chahiye")
    for k in ("fb_error", "ig_error"): p.pop(k, None)
    JOBS.put(p); return {"queued": True}


def start(): threading.Thread(target=worker, daemon=True).start()

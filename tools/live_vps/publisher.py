"""GLOBAL FUNN auto-publisher (runs on the VPS, owner's own credentials).

Watches DATA_DIR/outbox for job files (<name>.json next to <name>.mp4) and uploads
each video to the targets it lists: YouTube, a Facebook Page and Instagram (Reels).

Job file example:
{
  "video": "bulletin_1712.mp4",          # file in the outbox folder
  "thumbnail": "bulletin_1712.jpg",      # optional
  "title": "...", "description": "...", "tags": ["..."],
  "targets": ["youtube", "facebook", "instagram"],
  "privacy": "public",                    # public | unlisted | private
  "synthetic": true                       # YouTube "altered or synthetic content" flag
}

Credentials come only from environment variables set by the owner in hPanel
(nothing is stored in this repo):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   -> YouTube Data API v3
  FB_PAGE_ID, FB_PAGE_TOKEN                          -> Facebook Page videos
  IG_USER_ID (+ FB_PAGE_TOKEN or IG_TOKEN)           -> Instagram Reels
  MAX_UPLOADS_PER_DAY (default 100), PUBLISH_PAUSED=1 to pause everything.
A target whose credentials are missing is skipped and logged, never faked.
"""
import datetime as dt
import json
import os
import shutil
import time
import urllib.parse
import urllib.request

DATA = os.environ.get("DATA_DIR", "/data")
OUT = os.path.join(DATA, "outbox")
DONE = os.path.join(OUT, "done")
FAIL = os.path.join(OUT, "failed")
LOG = os.path.join(DATA, "published.jsonl")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GRAPH = "https://graph.facebook.com/v21.0"


def env(k, d=""):
    return os.environ.get(k, d).strip()


def log(*a):
    print(dt.datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"), *a, flush=True)


def http(url, data=None, headers=None, method=None, timeout=600):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.status, dict(r.headers), body
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def jpost(url, fields):
    st, _, b = http(url, urllib.parse.urlencode(fields).encode(), {"Content-Type": "application/x-www-form-urlencoded"}, "POST")
    try:
        js = json.loads(b or b"{}")
    except Exception:
        js = {"raw": b[:300].decode("utf-8", "replace")}
    if st >= 300:
        raise RuntimeError(f"HTTP {st}: {str(js)[:300]}")
    return js


# ---------------- YouTube ----------------
def yt_token():
    js = jpost("https://oauth2.googleapis.com/token", {
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"})
    return js["access_token"]


def youtube(job, path, thumb):
    if not (env("YT_CLIENT_ID") and env("YT_CLIENT_SECRET") and env("YT_REFRESH_TOKEN")):
        return {"skipped": "YouTube keys not set"}
    tok = yt_token()
    meta = {"snippet": {"title": job["title"][:100], "description": job.get("description", "")[:4900],
                        "tags": job.get("tags", [])[:30], "categoryId": str(job.get("category", 25)),
                        "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": job.get("privacy", "public"), "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": bool(job.get("synthetic", True))}}
    size = os.path.getsize(path)
    st, h, b = http("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                    json.dumps(meta).encode(), {"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8",
                                                "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, "POST")
    loc = h.get("Location") or h.get("location")
    if st >= 300 or not loc:
        raise RuntimeError(f"YouTube start {st}: {b[:300]!r}")
    with open(path, "rb") as f:
        st, _, b = http(loc, f.read(), {"Authorization": "Bearer " + tok, "Content-Type": "video/mp4"}, "PUT", timeout=3600)
    if st >= 300:
        raise RuntimeError(f"YouTube upload {st}: {b[:300]!r}")
    vid = json.loads(b)["id"]
    if thumb:
        with open(thumb, "rb") as f:
            st, _, b = http(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", f.read(),
                            {"Authorization": "Bearer " + tok, "Content-Type": "image/jpeg"}, "POST")
        if st >= 300:
            log("thumbnail not set (channel may need verification):", st, b[:150])
    return {"id": vid, "url": "https://youtu.be/" + vid}


# ---------------- Facebook Page ----------------
def multipart(fields, fname, fpath):
    bnd = "gfboundary" + str(int(time.time() * 1000))
    parts = []
    for k, v in fields.items():
        parts.append(f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    with open(fpath, "rb") as f:
        data = f.read()
    parts.append(f"--{bnd}\r\nContent-Disposition: form-data; name=\"{fname}\"; filename=\"{os.path.basename(fpath)}\"\r\n"
                 f"Content-Type: video/mp4\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{bnd}--\r\n".encode())
    return b"".join(parts), "multipart/form-data; boundary=" + bnd


def facebook(job, path):
    pid, tok = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    if not (pid and tok):
        return {"skipped": "Facebook keys not set"}
    body, ct = multipart({"access_token": tok, "title": job["title"][:250],
                          "description": job.get("fb_text") or (job["title"] + "\n\n" + job.get("description", ""))[:5000]},
                         "source", path)
    st, _, b = http(f"https://graph-video.facebook.com/v21.0/{pid}/videos", body, {"Content-Type": ct}, "POST", timeout=3600)
    if st >= 300:
        raise RuntimeError(f"Facebook {st}: {b[:300]!r}")
    return {"id": json.loads(b).get("id")}


# ---------------- Instagram Reels (resumable upload, no public URL needed) ----------------
def instagram(job, path):
    uid, tok = env("IG_USER_ID"), env("IG_TOKEN") or env("FB_PAGE_TOKEN")
    if not (uid and tok):
        return {"skipped": "Instagram keys not set"}
    cap = job.get("ig_text") or (job["title"] + "\n\n" + " ".join("#" + t.replace(" ", "") for t in job.get("tags", [])[:8]))
    c = jpost(f"{GRAPH}/{uid}/media", {"media_type": "REELS", "upload_type": "resumable", "caption": cap[:2200],
                                        "share_to_feed": "true", "access_token": tok})
    cid = c["id"]
    with open(path, "rb") as f:
        data = f.read()
    st, _, b = http(f"https://rupload.facebook.com/ig-api-upload/v21.0/{cid}", data,
                    {"Authorization": "OAuth " + tok, "offset": "0", "file_size": str(len(data))}, "POST", timeout=3600)
    if st >= 300:
        raise RuntimeError(f"Instagram upload {st}: {b[:300]!r}")
    for _ in range(60):  # wait for processing, up to ~10 min
        time.sleep(10)
        s, _, b2 = http(f"{GRAPH}/{cid}?fields=status_code&access_token={urllib.parse.quote(tok)}")
        code = json.loads(b2 or b"{}").get("status_code")
        if code == "FINISHED":
            break
        if code == "ERROR":
            raise RuntimeError("Instagram processing error")
    p = jpost(f"{GRAPH}/{uid}/media_publish", {"creation_id": cid, "access_token": tok})
    return {"id": p.get("id")}


def uploads_today():
    if not os.path.exists(LOG):
        return 0
    today = dt.datetime.now(IST).strftime("%Y-%m-%d")
    n = 0
    for line in open(LOG, encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("day") == today:
            n += sum(1 for v in r.get("results", {}).values() if isinstance(v, dict) and v.get("id"))
    return n


def run_job(jpath):
    job = json.load(open(jpath, encoding="utf-8"))
    vid = os.path.join(OUT, job["video"])
    th = os.path.join(OUT, job["thumbnail"]) if job.get("thumbnail") else None
    if th and not os.path.exists(th):
        th = None
    res = {}
    for t in job.get("targets", ["youtube"]):
        try:
            res[t] = {"youtube": lambda: youtube(job, vid, th), "facebook": lambda: facebook(job, vid),
                      "instagram": lambda: instagram(job, vid)}[t]()
        except Exception as e:
            res[t] = {"error": repr(e)[:300]}
        log(t, "->", res[t])
    rec = {"day": dt.datetime.now(IST).strftime("%Y-%m-%d"), "time": dt.datetime.now(IST).isoformat(timespec="minutes"),
           "title": job["title"], "results": res}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    ok = any(isinstance(v, dict) and v.get("id") for v in res.values())
    dest = DONE if ok or all("skipped" in v for v in res.values()) else FAIL
    for p in [jpath, vid, th]:
        if p and os.path.exists(p):
            shutil.move(p, os.path.join(dest, os.path.basename(p)))
    # keep disk small: delete videos in done/ older than 2 days
    cut = time.time() - 2 * 86400
    for fn in os.listdir(DONE):
        fp = os.path.join(DONE, fn)
        if fn.endswith(".mp4") and os.path.getmtime(fp) < cut:
            os.remove(fp)


def main():
    for d in (OUT, DONE, FAIL):
        os.makedirs(d, exist_ok=True)
    log("publisher started; targets ready:",
        {"youtube": bool(env("YT_REFRESH_TOKEN")), "facebook": bool(env("FB_PAGE_TOKEN")), "instagram": bool(env("IG_USER_ID"))})
    while True:
        try:
            if env("PUBLISH_PAUSED") == "1" or env("LIVE_ONLY", "1") == "1":  # news = live stream only (no uploads)
                time.sleep(60); continue
            cap = int(env("MAX_UPLOADS_PER_DAY", "100") or 100)
            jobs = sorted(f for f in os.listdir(OUT) if f.endswith(".json"))
            for j in jobs:
                if uploads_today() >= cap:
                    log("daily cap reached:", cap); break
                run_job(os.path.join(OUT, j))
        except Exception as e:
            log("error:", repr(e)[:300])
        time.sleep(60)


if __name__ == "__main__":
    main()

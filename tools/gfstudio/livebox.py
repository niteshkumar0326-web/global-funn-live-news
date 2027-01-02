"""Daily YouTube LIVE block for GLOBAL FUNN and Julie Bhakti Sagar (owner, 2 Jan 2027).

Each channel's own finished long videos are played as one scheduled live stream a day, every video once per block.
- Parts: a GitHub runner turns a finished long video into part.ts (1080p30, same encoder settings, a key frame every 2 s),
  so this 1-CPU server only copies the stream and never encodes it.
- A block needs MIN_MIN minutes of videos that were not live in the last REST_DAYS days. Otherwise that day has no live:
  YouTube does not monetise channels that loop the same files.
- The broadcast, its stream key, title, chapters and the AI label are made with the channel's own Google permission
  (youtube.force-ssl). Nobody copies a stream key. Keys stay in /data/pulse/live_keys.json and are never logged or shown.
- The replay stays public, because YouTube counts live hours only then.
Settings: live_blocks = off stops it; live_from = YYYY-MM-DD moves the start."""
import os, re, sys, json, time, glob, shutil, datetime, threading, subprocess, urllib.parse
import pulse

LIB = os.path.join(pulse.DATA, "livelib")
CONF = {"jb": {"at": "06:00", "look": "🔴 LIVE सुबह की भक्ति", "tail": "Julie Bhakti Sagar", "tags": ["bhakti live", "subah ki bhakti", "bhajan live", "katha live", "julie bhakti sagar"],
               "about": "दिन की शुरुआत भक्ति के साथ: कथा, भजन और मंदिर दर्शन की जानकारी।", "hash": "#BhaktiLive #Bhajan #Katha"},
        "gf": {"at": "20:30", "look": "🔴 LIVE मोबाइल और AI", "tail": "GLOBAL FUNN", "tags": ["tech live hindi", "mobile tips live", "ai tips hindi", "online suraksha", "GLOBAL FUNN"],
               "about": "मोबाइल, AI और ऑनलाइन सुरक्षा की काम की बातें, आसान हिंदी में।", "hash": "#TechLive #MobileTips #AI"}}
START = "2027-01-05"  # the strike in docs/HANDOFF.md runs until 4 Jan; YouTube forbids live from any other channel of a restricted owner
MIN_MIN, MAX_MIN, REST_DAYS, LEAD_MIN, LATE_MIN = 45, 120, 3, 20, 60
SLOT_GB, FREE_GB = 1.8, 5.0  # room for the parts of one channel; free space the server must keep
API = "https://www.googleapis.com/youtube/v3/"
VF = "scale=1920:1080:force_original_aspect_ratio=decrease:flags=lanczos,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p"
BUSY, ACCESS = {}, {}


def log(*a): print("[livebox]", *a, flush=True)
def on(): return str(pulse.settings().get("live_blocks") or "on").lower() not in ("0", "off", "no")
def start_day(): return str(pulse.settings().get("live_from") or START)
def state(): return pulse._load("live_blocks.json", {})


def put(slot, **kw):
    with pulse.LOCK:
        s = state(); s.setdefault(slot, {}).update(kw); pulse._save("live_blocks.json", s)


# ---------------- parts (encoded on GitHub) ----------------
def encode(src, dst, inp=(), seconds=None):
    """one video as a stream part; every part has the same settings and carries its own headers, so parts join without encoding"""
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inp, "-i", src, *(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"] if seconds else []),
                    "-map", "0:v:0", "-map", "1:a:0" if seconds else "0:a:0", *(["-t", str(seconds)] if seconds else []), "-vf", VF,
                    "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-level", "4.1", "-crf", "21", "-maxrate", "4500k", "-bufsize", "9000k",
                    "-g", "60", "-keyint_min", "60", "-sc_threshold", "0", "-bf", "2", "-x264-params", "repeat-headers=1",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-shortest", "-f", "mpegts", dst], check=True, timeout=7200)


def seconds(f):
    try: return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], text=True).strip())
    except Exception: return 0.0


def render_part(spec):
    """on the GitHub runner: fetch the finished video from the studio, send back live-<folder>/part.ts"""
    import remote_render, urllib.request
    name = "live-" + spec["vid"]; d = os.path.join(pulse.OUT, name); os.makedirs(d, exist_ok=True); src = os.path.join(d, "src.mp4")
    try:
        with urllib.request.urlopen(f"{remote_render.STUDIO}/out/{urllib.parse.quote(spec['vid'])}/video.mp4", timeout=600) as r, open(src, "wb") as f: shutil.copyfileobj(r, f, 1 << 20)
        encode(src, d + "/part.ts")
    finally:
        if os.path.exists(src): os.remove(src)
    if seconds(d + "/part.ts") < 30: raise RuntimeError("live part too short")
    return name


def take_part(spec, name):
    """on the server: the part moves into the library, with the video's own thumbnail"""
    d = os.path.join(pulse.OUT, name); to = os.path.join(LIB, spec["ch"]); os.makedirs(to, exist_ok=True)
    th = os.path.join(pulse.OUT, spec["vid"], "thumbnail.jpg")
    if os.path.exists(th): shutil.copy(th, f"{to}/{spec['vid']}.jpg")
    shutil.move(d + "/part.ts", f"{to}/{spec['vid']}.ts"); shutil.rmtree(d, ignore_errors=True); log("part ready", spec["ch"], spec["vid"])


def longs(slot):
    """the channel's long videos by folder; no news, no music beds"""
    return {p["src"].split("/")[0]: p for p in pulse.posts() if p["slot"] == slot and p.get("kind") == "long" and p.get("src", "").endswith("/video.mp4") and not p["src"].startswith("news-")}


def used(slot): return sum(os.path.getsize(f) for f in glob.glob(f"{LIB}/{slot}/*.ts")) / 1e9


def order_parts():
    """ask GitHub for the parts still missing, while there is room; drop requests whose video is gone"""
    import runner
    room = shutil.disk_usage(pulse.DATA).free / 1e9 > FREE_GB; aired = state().get("aired", {})
    have = {os.path.basename(f)[:-3] for f in glob.glob(LIB + "/*/*.ts")}; new = 0
    with runner.LOCK:
        rem = runner.STATE.setdefault("remote", {}); gone = lambda v: not os.path.exists(f"{pulse.OUT}/{v}/video.mp4")
        for j in [j for j, r in rem.items() if r["spec"].get("type") == "livepart" and r["status"] == "waiting" and gone(r["spec"]["vid"])]: rem.pop(j); new += 1
        for j in [j for j in runner.STATE.get("errors", {}) if j.startswith("live:")]: runner.STATE["errors"].pop(j)
        if room:
            tries = runner.STATE.setdefault("live_tries", {})
            for slot in CONF:
                if used(slot) >= SLOT_GB: continue
                open_ = sum(r["spec"].get("type") == "livepart" and r["spec"]["ch"] == slot for r in rem.values())
                for v, p in sorted(longs(slot).items(), key=lambda x: x[1].get("publish_at") or "", reverse=True):
                    j = "live:" + v
                    if open_ >= 6: break
                    if v in have or v in aired or j in rem or gone(v) or p.get("redo") or p["status"] not in ("uploaded", "scheduled") or tries.get(v, 0) >= 2: continue
                    rem[j] = {"spec": {"type": "livepart", "job": j, "slot": "live-" + slot, "ch": slot, "vid": v}, "status": "waiting", "t": time.time(), "tries": 0}
                    tries[v] = tries.get(v, 0) + 1; open_ += 1; new += 1
        if new: runner.save_state(runner.STATE)


def tidy():
    """a channel's parts that were already live make room for new ones, the oldest first"""
    aired = state().get("aired", {}); vid = lambda f: os.path.basename(f)[:-3]
    for slot in CONF:
        if slot in BUSY: continue
        for f in sorted((f for f in glob.glob(f"{LIB}/{slot}/*.ts") if vid(f) in aired), key=lambda f: aired[vid(f)]):
            if used(slot) < SLOT_GB * .6: break
            os.remove(f)


# ---------------- one block ----------------
def pick(slot, day):
    """videos for today's block, newest first, each once; [] when there is not enough that rested"""
    aired = state().get("aired", {}); old = (datetime.date.fromisoformat(day) - datetime.timedelta(days=REST_DAYS)).isoformat(); out, total = [], 0
    ps = [(v, p) for v, p in longs(slot).items() if p["status"] == "uploaded" and p.get("yt_id") and os.path.exists(f"{LIB}/{slot}/{v}.ts") and aired.get(v, "") <= old]
    for v, p in sorted(ps, key=lambda x: (aired.get(x[0], ""), [-ord(c) for c in x[1].get("uploaded_at") or ""])):
        s = seconds(f"{LIB}/{slot}/{v}.ts")
        if s < 30 or total + s > MAX_MIN * 60: continue
        out.append({"vid": v, "title": p["title"], "yt_id": p["yt_id"], "s": s}); total += s
    return out if total >= MIN_MIN * 60 else []


def clock(s): s = int(s); return (f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}")
def short(t): return re.split(r"\s*[|•]\s*", re.sub(r"[<>]", "", t))[0].strip()


def texts(slot, day, items, intro):
    c = CONF[slot]; d = datetime.date.fromisoformat(day).strftime("%d-%m-%Y"); head = short(items[0]["title"])
    room = 100 - len(f"{c['look']} |  | {d}"); title = f"{c['look']} | {head if len(head) <= room else head[:room - 1].rsplit(' ', 1)[0] + '…'} | {d}"
    t, rows = intro, ["0:00 शुरुआत"]
    for i in items: rows.append(f"{clock(t)} {short(i['title'])[:90]}"); t += i["s"]
    desc = (f"{c['about']}\n\nआज के लाइव में:\n" + "\n".join(rows) + f"\n\nयह हमारे चैनल के पहले से तैयार वीडियो का लाइव प्रसारण है। आवाज़ और चित्र AI की मदद से बने हैं।\n{c['hash']}")
    while len(desc.encode()) > 4900: rows.pop(); desc = f"{c['about']}\n\nआज के लाइव में:\n" + "\n".join(rows) + f"\n\nयह पहले से तैयार वीडियो का लाइव प्रसारण है। आवाज़ और चित्र AI की मदद से बने हैं।\n{c['hash']}"
    return title[:100], desc


def call(slot, path, q, method="POST", data=None):
    return pulse.req(API + path + "?" + urllib.parse.urlencode(q), method, data, {"Authorization": "Bearer " + pulse.access(slot)})


def why(e):
    """YouTube's answer as one line the owner can act on"""
    m = " ".join(str(e).split()); l = m.lower()
    if "scope" in l or "insufficient authentication" in l: return "reconnect", "CreatorPulse > Channels > Permission dobara dein: sab box tick karke Allow"
    if "not enabled for live" in l or "livestreamingnotenabled" in l: return "enable", "YouTube par is channel ka live chalu nahi: youtube.com/features se chalu karein, 24 ghante lagte hain"
    if "livepermissionblocked" in l or "blocked" in l: return "blocked", "YouTube ne is channel ka live abhi roka hua hai"
    if "connect nahi" in l: return "reconnect", "channel connect nahi hai"
    return "error", m[:200]


def check(slot, force=False):
    """may this channel go live? Asked every 3 hours and after a new permission (one cheap read)"""
    tok = (pulse.token(slot) or {}).get("connected_at"); a = ACCESS.get(slot)
    if a and not force and a["tok"] == tok and time.time() - a["t"] < 3 * 3600: return a["state"]
    try: call(slot, "liveBroadcasts", {"part": "id", "mine": "true", "maxResults": 1}, "GET"); st, note = "ok", ""
    except Exception as e: st, note = why(e)
    ACCESS[slot] = {"state": st, "note": note, "tok": tok, "t": time.time()}; log("live access", slot, st, note); return st


def stream(slot):
    """the channel's reusable stream; YouTube gives the key, it stays on this server"""
    ks = pulse._load("live_keys.json", {}); tok = pulse.token(slot) or {}
    if ks.get(slot, {}).get("channel") == tok.get("channel_id"):
        r = call(slot, "liveStreams", {"part": "id", "id": ks[slot]["id"]}, "GET")
        if r.get("items"): return ks[slot]
    r = call(slot, "liveStreams", {"part": "snippet,cdn,contentDetails"}, data={"snippet": {"title": "CreatorPulse live"},
             "cdn": {"frameRate": "30fps", "ingestionType": "rtmp", "resolution": "1080p"}, "contentDetails": {"isReusable": True}})
    i = r["cdn"]["ingestionInfo"]; ks[slot] = {"id": r["id"], "channel": tok.get("channel_id"), "url": i.get("rtmpsIngestionAddress") or i["ingestionAddress"], "key": i["streamName"]}
    pulse._save("live_keys.json", ks); os.chmod(f"{pulse.PD}/live_keys.json", 0o600); return ks[slot]


def cover(slot, item, d):
    """the first video's picture with a LIVE mark: thumbnail and the waiting picture at the start"""
    from PIL import Image, ImageDraw, ImageFont
    f = f"{LIB}/{slot}/{item['vid']}.jpg"; im = (Image.open(f).convert("RGB") if os.path.exists(f) else Image.new("RGB", (1280, 720), (16, 20, 40))).resize((1280, 720))
    dr = ImageDraw.Draw(im); dr.rounded_rectangle((36, 32, 270, 118), 18, fill=(214, 20, 30)); dr.ellipse((60, 62, 86, 88), fill="white")
    dr.text((104, 75), "LIVE", font=ImageFont.load_default(52), fill="white", anchor="lm"); im.save(d + "/cover.jpg", quality=90)
    return d + "/cover.jpg"


def set_cover(slot, yt_id, f):
    import http.client
    con = http.client.HTTPSConnection("www.googleapis.com", timeout=60)
    con.request("POST", f"/upload/youtube/v3/thumbnails/set?videoId={yt_id}&uploadType=media", open(f, "rb").read(), {"Authorization": "Bearer " + pulse.access(slot), "Content-Type": "image/jpeg"})
    r = con.getresponse(); r.read(); con.close()
    if r.status != 200: log("live thumbnail refused", slot, r.status)


INTRO = 30
def announce(slot, day, items, at):
    """make the broadcast on YouTube; returns (video id, stream)"""
    st = stream(slot); title, desc = texts(slot, day, items, INTRO)
    b = call(slot, "liveBroadcasts", {"part": "snippet,status,contentDetails"}, data={
        "snippet": {"title": title, "description": desc, "scheduledStartTime": at.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        "contentDetails": {"enableAutoStart": True, "enableAutoStop": True, "enableDvr": True, "recordFromStart": True, "latencyPreference": "normal", "monitorStream": {"enableMonitorStream": False}}})
    put(slot, yt_id=b["id"], title=title)
    call(slot, "liveBroadcasts/bind", {"part": "id,contentDetails", "id": b["id"], "streamId": st["id"]})
    cat = next((c.get("category") for c in pulse.slots() if c["slot"] == slot), None) or "22"
    call(slot, "videos", {"part": "snippet,status"}, "PUT", {"id": b["id"], "snippet": {"title": title, "description": desc, "tags": CONF[slot]["tags"], "categoryId": cat, "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
         "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}})  # the AI label belongs on it before it starts
    return b["id"], st


def push(files, d, st):
    """send the parts in real time, without encoding; a dropped connection goes on with the part it was in"""
    lens = [seconds(f) for f in files]; begin = 0
    for n in range(6):
        with open(d + "/list.txt", "w") as f: f.write("ffconcat version 1.0\n" + "".join(f"file '{x}'\n" for x in files[begin:]))
        t = time.time()
        p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-re", "-f", "concat", "-safe", "0", "-i", d + "/list.txt", "-map", "0:v:0", "-map", "0:a:0", "-c", "copy",
                            "-bsf:a", "aac_adtstoasc", "-flvflags", "no_duration_filesize", "-f", "flv", st["url"].rstrip("/") + "/" + st["key"]], capture_output=True, text=True)
        if p.returncode == 0: return True
        ran = time.time() - t; log("stream broke after", int(ran), "s:", p.stderr.replace(st["key"], "***")[-200:])
        while begin < len(files) - 1 and ran >= lens[begin]: ran -= lens[begin]; begin += 1
        time.sleep(5 * (n + 1))
    return False


def block(slot, day, at):
    d = os.path.join(pulse.DATA, "live_work", slot); os.makedirs(d, exist_ok=True); yt = None
    try:
        items = pick(slot, day)
        if not items: put(slot, state="short", note=f"aaj live nahi: {MIN_MIN} minute ka naya video abhi jama nahi hua", yt_id=None); return
        put(slot, state="preparing", note="", yt_id=None, items=[i["title"] for i in items], minutes=round(sum(i["s"] for i in items) / 60))
        pic = cover(slot, items[0], d); encode(pic, d + "/intro.ts", inp=("-loop", "1", "-framerate", "30"), seconds=INTRO)
        yt, st = announce(slot, day, items, at); put(slot, state="upcoming")
        try: set_cover(slot, yt, pic)
        except Exception as e: log("live thumbnail", slot, str(e)[:160])
        time.sleep(max(0, (at - pulse.now()).total_seconds())); put(slot, state="live"); log("LIVE", slot, yt, len(items), "videos")
        ok = push([d + "/intro.ts"] + [f"{LIB}/{slot}/{i['vid']}.ts" for i in items], d, st)
        with pulse.LOCK: s = state(); s.setdefault("aired", {}).update({i["vid"]: day for i in items}); pulse._save("live_blocks.json", s)
        put(slot, state="done" if ok else "cut", note="" if ok else "live beech mein ruk gaya")
    except Exception as e:
        was = (state().get(slot) or {}).get("state"); st_, note = why(e); put(slot, state="failed", note=note); ACCESS.pop(slot, None); log("live block failed", slot, note)
        if was == "live": return  # it did run: the replay stays
        if yt is None and (state().get(slot) or {}).get("yt_id"): yt = state()[slot]["yt_id"]
        if yt:  # nothing was sent: no empty "upcoming" live stays on the channel
            try: call(slot, "liveBroadcasts", {"id": yt}, "DELETE"); put(slot, yt_id=None)
            except Exception as e2: log("empty live not removed", slot, str(e2)[:160])
    finally:
        shutil.rmtree(d, ignore_errors=True); BUSY.pop(slot, None)


def due(slot, t):
    """today's start time when the block should be prepared now, else None"""
    day = t.strftime("%Y-%m-%d"); h, m = map(int, CONF[slot]["at"].split(":")); at = t.replace(hour=h, minute=m, second=0, microsecond=0)
    if not on() or day < start_day() or slot in BUSY or (state().get(slot) or {}).get("day") == day: return None
    return at if at - datetime.timedelta(minutes=LEAD_MIN) <= t < at + datetime.timedelta(minutes=LATE_MIN) else None


def tick():
    for slot in CONF:
        st = check(slot); t = pulse.now(); at = due(slot, t)
        if not at or st != "ok": continue
        BUSY[slot] = True; put(slot, day=t.strftime("%Y-%m-%d"), state="preparing")
        threading.Thread(target=block, args=(slot, t.strftime("%Y-%m-%d"), at), daemon=True).start()


def loop():
    time.sleep(40); n = 0
    for slot in CONF:  # a restart during a live: YouTube closed it by itself
        if (state().get(slot) or {}).get("state") in ("preparing", "upcoming", "live"): put(slot, state="cut", note="server restart hua, live ruk gaya")
    while True:
        try:
            tick()
            if n % 20 == 0 and on(): order_parts(); tidy()
        except Exception as e: log("loop", str(e)[:200])
        n += 1; time.sleep(30)


def start(): threading.Thread(target=loop, daemon=True).start()


def public():
    s = state(); aired = s.get("aired", {}); out = {"on": on(), "from": start_day(), "needs_min": MIN_MIN, "channels": {}}
    for slot, c in CONF.items():
        fs = glob.glob(f"{LIB}/{slot}/*.ts"); a = ACCESS.get(slot) or {}
        out["channels"][slot] = {"at": c["at"], "access": a.get("state"), "access_note": a.get("note"), "parts": len(fs), "never_live": sum(os.path.basename(f)[:-3] not in aired for f in fs),
                                 **{k: (s.get(slot) or {}).get(k) for k in ("day", "state", "note", "yt_id", "title", "minutes")}}
    return out

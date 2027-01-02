"""GLOBAL FUNN Live News on the engine: runs the bulletin maker (tools/live_vps/maker_v3.py, 30-min rolling film-style
bulletin from the newsdesk) and the YouTube Live streamer as supervised child processes. The stream key is saved in
CreatorPulse Settings (yt_stream_key) and handed to the streamer only through its environment — never logged or shown."""
import os, sys, time, json, glob, threading, subprocess, datetime
import pulse

LIVE = os.path.join(pulse.DATA, "live"); SRC = os.environ.get("LIVE_SRC", "/tmp/repo/tools/live_vps")
PROCS = {}
NEWS_CHANNEL_ID = "UCmcZKg3Ab7N2yGsshxrqtgQ"  # @GLOBALFUNNLiveNews: the only channel that may get news (owner, 29 Dec: GLOBAL FUNN = tech only)


def log(*a): print("[livetv]", *a, flush=True)


def key(): return (pulse.settings().get("yt_stream_key") or "").strip()


def news_slot():
    """slot whose connected Google token really belongs to the Live News channel; None until the owner connects it"""
    for c in pulse.slots():
        if (pulse.token(c["slot"]) or {}).get("channel_id") == NEWS_CHANNEL_ID: return c["slot"]
    return None


def ensure_news_channel():
    """the saved channel list may be older than the Live News entry: add it, so it can be connected in CreatorPulse"""
    with pulse.LOCK:
        cs = pulse.slots()
        if any(c["slot"] == "gn" or c.get("channel_id") == NEWS_CHANNEL_ID for c in cs): return
        cs.append({**next(c for c in pulse.DEFAULT_SLOTS if c["slot"] == "gn"), "autoplan": False})
        pulse._save("channels.json", cs); log("GLOBAL FUNN Live News added to the channel list")


def divert_news():
    """planned news uploads on any other channel move to the Live News channel, or leave the plan while it is not connected"""
    ns = news_slot()
    with pulse.LOCK:
        ps = pulse.posts(); keep, n = [], 0
        for p in ps:
            if p.get("src", "").startswith("news-") and p["status"] in ("scheduled", "due") and p["slot"] != ns:
                n += 1
                if not ns: continue
                p["slot"] = ns
            keep.append(p)
        if n: pulse._save("posts.json", keep); log("news uploads", "moved to the news channel:" if ns else "taken off the plan (news channel not connected):", n)


def _upload_hours(): return max(1.0, float(pulse.settings().get("news_upload_hours") or 2))


def _every_min():
    """the live stream needs a fresh bulletin every 30 minutes; for uploads one per upload is enough
    (four times too many kept the 1-CPU server at 90% until Hostinger slowed it down)"""
    return 30 if key() else int(_upload_hours() * 60)


def _spawn(name, script, extra):
    env = {**os.environ, "DATA_DIR": LIVE, "ENGINE_URL": "http://127.0.0.1:" + os.environ.get("PORT", "8090"), "EVERY_MIN": str(_every_min()), "UPLOAD_ONLY": "" if key() else "1",
           "PYTHONPATH": SRC, **extra}
    return subprocess.Popen(["nice", "-n", "12", sys.executable, "-u", os.path.join(SRC, script)], cwd=SRC, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def _pump(name, p):
    for ln in p.stdout:
        ln = ln.rstrip()
        k = key()
        if k: ln = ln.replace(k, "***")
        if ln: print(f"[live {name}]", ln[:300], flush=True)


def worker():
    os.makedirs(LIVE, exist_ok=True)
    while True:
        try:
            live = str(pulse.settings().get("live_news") or "on").lower() not in ("0", "off", "no")
            for name, script in (("maker", "maker_v3.py"), ("streamer", "streamer.py")):
                on = live and (bool(key()) or (name == "maker" and _uploads_on()))  # nowhere to publish = no maker: it used the memory other renders need
                p = PROCS.get(name)
                if name == "maker" and p is not None and p.poll() is None and STATE.get("every") != _every_min(): p.terminate(); p.wait(30)  # stream key added or removed: new pace
                if name == "maker": STATE["every"] = _every_min()
                if on and (p is None or p.poll() is not None):
                    if p is not None: log(name, "exited", p.returncode, "- restarting")
                    extra = {"YT_STREAM_KEY": key()} if name == "streamer" else {}
                    PROCS[name] = q = _spawn(name, script, extra); threading.Thread(target=_pump, args=(name, q), daemon=True).start()
                    log(name, "started")
                elif not on and p is not None and p.poll() is None:
                    p.terminate(); log(name, "stopped (no stream key / live off)")
        except Exception as e: log("supervisor", e)
        time.sleep(30)


def _uploads_on():
    """until the 24x7 live stream runs (no stream key yet), the newest bulletin is uploaded to the Live News channel (never
    to GLOBAL FUNN) every few hours, once that channel is connected; the moment the key is saved, news goes to the live stream only (setting news_upload: off stops it too)"""
    s = pulse.settings()
    return not key() and str(s.get("news_upload") or "on").lower() not in ("0", "off", "no") and bool(news_slot())


def _old_news(fr, idf):
    """already uploaded (also before a restart), or too old to be called today's news"""
    try: done = set(json.load(open(idf)))
    except Exception: done = set()
    ids = fr.get("ids") or []
    return bool(ids and all(i in done for i in ids)) or time.time() - fr.get("t", 0) > (_upload_hours() + 1) * 3600


TAGS = {"main": (["dhanbad news", "dhanbad samachar", "jharia news", "rashtriya samachar", "india news hindi"], ["#DhanbadNews", "#HindiNews", "#GlobalFunn"]),
        "jharkhand": (["jharkhand news", "ranchi news", "bokaro news", "jamshedpur news"], ["#JharkhandNews", "#RanchiNews", "#GlobalFunn"]),
        "world": (["world news hindi", "duniya ki khabar", "international news hindi"], ["#WorldNews", "#HindiNews", "#GlobalFunn"]),
        "sports": (["sports news hindi", "cricket news hindi", "khel samachar"], ["#SportsNews", "#CricketNews", "#GlobalFunn"]),
        "business": (["business news hindi", "karobar samachar", "share bazar news"], ["#BusinessNews", "#HindiNews", "#GlobalFunn"]),
        "tech": (["tech news hindi", "mobile news hindi", "ai news hindi"], ["#TechNews", "#HindiNews", "#GlobalFunn"]),
        "kaam": (["kaam ki khabar", "sarkari yojana news", "naukri news hindi"], ["#KaamKiKhabar", "#HindiNews", "#GlobalFunn"]),
        "vishesh": (["khabar vistar se", "explained in hindi", "poori khabar"], ["#Explained", "#HindiNews", "#GlobalFunn"])}


def upload_bulletin():
    import datetime, shutil
    slot = news_slot()
    if not slot: return
    st = json.load(open(os.path.join(LIVE, "status.json"), encoding="utf-8"))
    fr = st.get("fresh") or {}; idf = os.path.join(LIVE, "uploaded_ids.json")
    if not os.path.exists(idf):  # first run: the stories of the bulletin already uploaded count as done
        if st.get("stories") and st["stories"][0].get("id"): json.dump([s["id"] for s in st["stories"]], open(idf, "w"))
        return
    src = os.path.join(LIVE, "fresh.mp4")
    if not os.path.exists(src) or (fr.get("minutes") or 0) < 1.5 or fr.get("count", 0) < 1: return
    if fr.get("made") == STATE.get("last") or _old_news(fr, idf): return
    now = pulse.now(); vid = "news-" + now.strftime("%Y%m%d-%H%M"); d = os.path.join(pulse.OUT, vid); os.makedirs(d, exist_ok=True)
    shutil.copy(src, os.path.join(d, "video.mp4"))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "6", "-i", os.path.join(d, "video.mp4"), "-frames:v", "1", "-vf", "scale=1280:720",
                    os.path.join(d, "thumbnail.jpg")])  # replaced below by the format's own thumbnail when there is one
    heads = fr.get("heads") or []
    hindi_time = now.strftime("%d-%m-%Y, %I:%M %p")
    title = (fr.get("title") or f"{heads[0][:60] if heads else 'समाचार'} | GLOBAL FUNN News {now.strftime('%d %b')}")[:100]
    th = os.path.join(LIVE, "fresh_thumb.jpg")
    if os.path.exists(th): shutil.copy(th, os.path.join(d, "thumbnail.jpg"))
    ch = [c for c in (fr.get("chapters") or []) if isinstance(c.get("t"), (int, float))]
    ch = [c for i, c in enumerate(ch) if i == 0 or c["t"] - ch[i - 1]["t"] >= 10]
    chap = ("\n\nChapters:\n" + "\n".join(f"{int(c['t']) // 60}:{int(c['t']) % 60:02d} {c['title']}" for c in ch[:40])) if len(ch) >= 3 else ""
    parts = fr.get("parts") or [{"head": "इस बुलेटिन में", "heads": heads}]
    desc = (f"{title.split(' | ')[0]}\n{fr.get('about') or 'समाचार'}, {hindi_time}\n\n" +
            "\n\n".join(p["head"] + ":\n" + "\n".join(f"• {h}" for h in p["heads"][:12]) for p in parts) +
            chap + "\n\nखबरें सार्वजनिक समाचार स्रोतों पर आधारित हैं; हर खबर उसके स्रोत के हवाले से है. AI आवाज़ और AI ग्राफ़िक्स.\n" + " ".join(TAGS.get(fr.get("format"), TAGS["main"])[1]))
    desc = with_sources(desc, fr.get("srcs") or [])
    late = (pulse.now() - datetime.timedelta(hours=3)).isoformat(timespec="minutes")
    for p in pulse.posts():  # news held back by a YouTube limit is old by now: the new bulletin takes its place
        if str(p.get("src", "")).startswith("news-") and p["status"] == "scheduled" and (p.get("created") or "9") < late: pulse.del_post(p["id"]); log("old news taken off the plan", p["src"])
    pulse.add_post({"slot": slot, "kind": "long", "src": f"{vid}/video.mp4", "thumb": f"{vid}/thumbnail.jpg",
                    "title": title[:100], "desc": desc, "tags": TAGS.get(fr.get("format"), TAGS["main"])[0] + ["hindi news", "aaj ki taza khabar", "GLOBAL FUNN news"],
                    "ai": True, "publish_at": now.isoformat(timespec="minutes")})
    sh = os.path.join(LIVE, "fresh_short.mp4"); si = fr.get("short") or {}
    if si.get("title") and os.path.exists(sh) and time.time() - si.get("made", 0) < 3 * 3600:
        shutil.copy(sh, os.path.join(d, "short.mp4"))
        pulse.add_post({"slot": slot, "kind": "short", "src": f"{vid}/short.mp4", "title": si["title"][:90],
                        "desc": f"{si['title']}\nपूरा बुलेटिन इसी चैनल पर। शोर नहीं, सीधी बात।\n#Shorts #HindiNews #News #GlobalFunn",
                        "tags": ["hindi news", "news shorts", "breaking news", "GLOBAL FUNN news"], "ai": True,
                        "publish_at": (now + datetime.timedelta(minutes=40)).isoformat(timespec="minutes")})
        log("news short queued:", vid)
    try: done = json.load(open(idf))
    except Exception: done = []
    json.dump((done + fr.get("ids", []))[-600:], open(idf, "w"))  # these stories never go into another uploaded bulletin
    STATE["last"] = fr.get("made"); STATE["at"] = time.time(); log("fresh bulletin queued for upload:", vid, fr.get("count"), "stories", fr.get("minutes"), "min")
    for old in sorted(glob.glob(os.path.join(pulse.OUT, "news-*")))[:-3]:  # keep the last 3 news folders only
        if not any(p.get("src", "").startswith(os.path.basename(old) + "/") and p["status"] in ("scheduled", "due", "uploading") for p in pulse.posts()):
            shutil.rmtree(old, ignore_errors=True)


STATE = {"last": None, "at": 0}


def with_sources(desc, srcs, limit=4800):
    """Add each story's source; YouTube allows 5000 bytes, so once links no longer fit only the outlet name is listed."""
    out = desc + "\n\nस्रोत (Sources):"; size = lambda t: len(t.encode("utf-8"))
    for i, x in enumerate(srcs, 1):
        if not x.get("src"): continue
        name = f"\n{i}. {x['src']}"; full = name + (f": {x['link']}" if x.get("link") else "")
        left = sum(size(f"\n{j}. {y.get('src', '')}") for j, y in enumerate(srcs[i:], i + 1))  # keep room for the remaining names
        line = full if size(out + full) + left <= limit else name
        if size(out + line) > limit: break
        out += line
    return out if out != desc + "\n\nस्रोत (Sources):" else desc


def uploader():
    time.sleep(120)
    try: STATE["at"] = os.path.getmtime(os.path.join(LIVE, "uploaded_ids.json"))  # the 2-hour gap survives restarts
    except OSError: pass
    while True:
        try:
            every = _upload_hours()
            divert_news(); on = _uploads_on(); flag = os.path.join(LIVE, "uploads_off")
            if on and os.path.exists(flag): os.remove(flag)
            if not on and not os.path.exists(flag): open(flag, "w").close()
            if on and time.time() - STATE["at"] >= every * 1800: upload_bulletin()  # the maker sets the pace; half of it as a floor, so a new bulletin goes out while it is news
        except Exception as e: log("news upload", e)
        time.sleep(300)


def start():
    for f in (ensure_news_channel, divert_news):
        try: f()
        except Exception as e: log(f.__name__, e)
    threading.Thread(target=worker, daemon=True).start(); threading.Thread(target=uploader, daemon=True).start()


def public():
    st = {}
    try: st = json.load(open(os.path.join(LIVE, "status.json"), encoding="utf-8"))
    except Exception: pass
    return {"key_saved": bool(key()), "maker": bool(PROCS.get("maker") and PROCS["maker"].poll() is None),
            "streamer": bool(PROCS.get("streamer") and PROCS["streamer"].poll() is None), "uploading_bulletins": _uploads_on(), "news_channel_connected": bool(news_slot()),
            "bulletin": {k: st.get(k) for k in ("updated", "minutes", "version")}, "stories": [s.get("head") for s in st.get("stories", [])][:20]}

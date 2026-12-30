"""Original devotional songs (bhajan) for the bhakti channels, made on Kaggle's free GPU with ACE-Step 1.5 (open source).
series/bhajan_NN.py holds the original lyrics + style + art prompts (SLOT = channel). Once a day the engine sends the
songs without audio to Kaggle (songs/song_kernel.py), fetches the mp3s, renders the song video (songvid.py) and plans
the long video + Short in CreatorPulse."""
import os, re, sys, json, glob, time, threading, subprocess, importlib.util, traceback, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pulse, movie
SV = 2  # song video renderer version: older renders are made again before upload
KV = 2  # song kernel version: failures of older versions don't block a retry
F = f"{pulse.DATA}/pulse/songs.json"; OUTD = f"{pulse.OUT}/songs_audio"; LOCK = threading.Lock()


def log(*a): print("[songs]", *a, flush=True)
def st():
    try: return json.load(open(F))
    except Exception: return {"jobs": {}, "audio": {}, "made": []}
def save(s): os.makedirs(os.path.dirname(F), exist_ok=True); json.dump(s, open(F, "w"), ensure_ascii=False, indent=1)


AUTO = f"{pulse.DATA}/pulse/bhajans"  # bhajans the AI writes every day (kept on the data disk, not in the code)
DEITIES = [("श्री कृष्ण", "Krishna", "bansuri, Vrindavan, Radha"), ("भगवान शिव", "Shiv", "damru, Kailash, Kashi, Nandi"),
           ("श्री राम", "Ram", "Ayodhya, Sita, Hanuman"), ("हनुमान जी", "Hanuman", "gada, sankat mochan, Ram naam"),
           ("माँ दुर्गा", "Durga", "sherawali, navratri, jyot"), ("श्री गणेश", "Ganesh", "modak, vighnaharta, Riddhi Siddhi"),
           ("साईं बाबा", "Sai", "Shirdi, shraddha saburi"), ("माँ लक्ष्मी", "Lakshmi", "kamal, sukh samriddhi, Diwali"),
           ("खाटू श्याम", "Khatu Shyam", "haare ka sahara, Khatu dham"), ("माँ सरस्वती", "Saraswati", "veena, vidya, Basant")]
def quiet(c):
    """owner 30 Dec 2026: no bells or other "tan tan" sounds in the songs we ask for"""
    return ", ".join(x.strip() for x in c.split(",") if not re.search(r"\bbells?\b|ghanti|manjira|tanpura|ghungroo|chimes?", x, re.I))


STYLES = [  # owner: "superb filmy style" bhajans — Bollywood devotional song sound, clear natural playback singing
    "Bollywood filmy devotional song, sweet female playback singer, lush string section, dholak and tabla groove, bansuri fills, big chorus on the hook, cinematic build, 92 bpm",
    "90s Hindi film bhajan style, melodious female playback vocal, harmonium, santoor, strings, soft dholak, male chorus answers, emotional, 84 bpm",
    "modern Bollywood devotional anthem, female lead with group chorus, dhol, tabla, orchestral strings and brass swells, energetic, 104 bpm",
    "romantic-filmy Krishna-leela style, female playback, flute and sitar hooks, strings, light percussion, dreamy reverb, 88 bpm",
    "emotional filmy aarti finale style, female vocal with chorus, strings crescendo, tabla, 80 bpm",
]


def write_bhajans(s):
    """owner 24 Dec night: Julie Bhakti Sagar gets a new ORIGINAL bhajan (instead of raag music) — the AI writes the lyrics,
    style and pictures; one deity after another, a different musical style each time"""
    os.makedirs(AUTO, exist_ok=True)
    pending = [m for f, m in bhajans() if m.ID not in s["audio"] and m.ID not in s.get("made", [])]
    want = int(str(pulse.settings().get("bhajans_per_day") or "2") or 2)
    today = datetime.date.today().isoformat()
    if len(pending) >= want * 2 or s.get("written", {}).get(today, 0) >= want: return  # at most bhajans_per_day new ones a day
    import llm
    k = s.get("auto_n", 0)
    for _ in range(want):
        deity, en, hints = DEITIES[k % len(DEITIES)]; style = STYLES[k % len(STYLES)]; k += 1
        d = llm.ask_json(
            "You write ORIGINAL Hindi bhajans (never copy any existing song's lyrics, hook or title). Simple, singable, heartfelt, "
            "pure devotion, no politics. Write it like a superb Hindi FILM bhajan: a strong mukhda (hook) people hum after one listen, "
            "antaras that tell a small bhakti story, filmy imagery and emotion. Return ONLY JSON.",
            f"Write a new bhajan for {deity} ({en}); ideas you may use: {hints}. Structure with tags on their own lines: [intro], "
            "[verse] (4 lines), [chorus] (4 lines, catchy, repeats the hook), [verse] (4 lines), [chorus], [bridge] (2 lines), [chorus], [outro]. "
            "Lines 6-10 words, Devanagari. Also a YouTube title (Hindi, the hook line first, then '| नया <deity> भजन 2026 | Julie Bhakti Sagar'), "
            "a Shorts title, 3-word thumbnail text, a 3-line Hindi description with 5 hashtags, 10 tags, and 6 English picture prompts "
            "(the deity in divine devotional painting realism, temples, places, puja details; no text). "
            'JSON: {"title": "...", "short_title": "...", "thumb_text": "...", "desc": "...", "tags": [], "lyrics": "...", "art": []}', max_new=3000)
        lyr = str(d.get("lyrics") or "")
        if lyr.count("[chorus]") < 2 or len(lyr) < 300: log("bhajan writer: weak lyrics, skipped"); continue
        bid = f"bhajan_a{datetime.date.today().strftime('%y%m%d')}{k % 100:02d}"
        spec = {"ID": bid, "SLOT": "jb", "CHANNEL": "Julie Bhakti Sagar", "TITLE": str(d.get("title") or deity)[:100],
                "SHORT_TITLE": str(d.get("short_title") or d.get("title") or deity)[:90], "DESC": str(d.get("desc") or "")[:1500],
                "TAGS": [str(t)[:40] for t in (d.get("tags") or [])][:15], "THUMB_TEXT": str(d.get("thumb_text") or deity)[:30],
                "CAPTION": f"original Indian devotional {en} bhajan, {style}, clear natural singing, warm, spacious",
                "DURATION": 200, "LYRICS": lyr,
                "ART_STYLE": "photorealistic cinematic Bollywood film still, divine devotional scene, Indian temple setting, golden hour light, volumetric rays, rich saffron and gold colour grade, ultra detailed, no text, no watermark",
                "ART": [str(a)[:220] for a in (d.get("art") or [])][:8] or [f"{en} in divine golden light, temple"]}
        with open(f"{AUTO}/{bid}.py", "w", encoding="utf-8") as fh:
            fh.write("# written by the AI bhajan writer (original lyrics)\n" + "".join(f"{k2} = {v!r}\n" for k2, v in spec.items()))
        log("new bhajan written", bid, spec["TITLE"][:60])
        s.setdefault("written", {})[today] = s.get("written", {}).get(today, 0) + 1
    s["auto_n"] = k; save(s)


def bhajans():
    out = []
    for f in sorted(glob.glob(f"{HERE}/series/bhajan_*.py") + glob.glob(f"{AUTO}/bhajan_*.py")):
        try:
            spec = importlib.util.spec_from_file_location(os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            out.append((f, m))
        except Exception as e: log("bad bhajan file", f, e)
    return out


def tick():
    s = st()
    if not (movie.creds() or [None])[0]: return
    try: write_bhajans(s)
    except Exception as e: log("bhajan writer", e)
    for j in s["jobs"].values():  # an old 'done' job that gave no audio counts as failed (so it is tried again)
        if j["state"] == "done" and not any(i in s["audio"] for i in j["ids"]): j["state"] = "failed"; j["tries"] = j.get("tries", 0) + 1
    for slug, j in list(s["jobs"].items()):
        if j["state"] in ("done", "failed"): continue
        k = movie.status(slug)
        if k == "complete":
            d = f"{OUTD}/{slug}"; movie.fetch(slug, d, r"\.(mp3|txt|json)$")
            for f in glob.glob(f"{d}/**/*_take0.mp3", recursive=True):
                sid = os.path.basename(f).rsplit("_take", 1)[0]; s["audio"][sid] = f
            got = [i for i in j["ids"] if i in s["audio"]]
            j["state"] = "done" if got else "failed"; j["tries"] = j.get("tries", 0) + (0 if got else 1); log("songs fetched", slug, got)
        elif k in ("error", "cancel"): j["state"] = "failed"; j["tries"] = j.get("tries", 0) + 1; log("song job failed", slug)
    save(s)
    # render + plan songs that have audio
    rv = s.setdefault("rendered_v", {})
    for f, m in bhajans():
        if m.ID in s["made"] and rv.get(m.ID, 1) < SV and m.ID not in s.setdefault("planned", []):
            s["made"].remove(m.ID)  # re-render with the fixed renderer (not yet uploaded)
        if m.ID in s["audio"] and m.ID not in s["made"]:
            t0 = s.setdefault("pic_wait", {}).setdefault(m.ID, time.time())
            try:
                import images
                if not images.ep_ready(m) and time.time() - t0 < images.SOFT_H * 3600: continue  # its own clear pictures come first
            except Exception as e: log("pictures", m.ID, str(e)[:120])
            out = f"{pulse.OUT}/show-{m.ID}"; day = datetime.date.today().isoformat()
            fl = s.setdefault("render_fails", {}).get(m.ID) or {}; n = fl.get("n", 0)
            if n >= 3 and fl.get("day") == day: continue  # a render that keeps dying must not take the whole engine down all day
            try:
                subprocess.run([sys.executable, f"{HERE}/songvid.py", f, s["audio"][m.ID], out], check=True, timeout=5400,
                               env={**os.environ, "SONG_4K": "1" if n == 0 and str(pulse.settings().get("song_4k") or "off").lower() in ("on", "1", "yes") else "0"})  # 4K needs ~3x the memory and hours on this 1-CPU server
                try:
                    import cine
                    # a long naam-dhun loop (35 min) is too big to finish in memory on the VPS: that OOM-killed the whole engine
                    # every 9 minutes on 24 Dec. Its picture cycle was already graded by songvid; only the Short gets the finish.
                    if not getattr(m, "LOOP_MINUTES", 0): cine.finish(f"{out}/video.mp4", f"{out}/video.mp4", "story")
                    cine.finish(f"{out}/short.mp4", f"{out}/short.mp4", "calm")
                except Exception as e: log("cine skip", e)
                s["made"].append(m.ID); rv[m.ID] = SV; s["render_fails"].pop(m.ID, None); save(s); log("song video ready", m.ID)
            except Exception:
                s["render_fails"][m.ID] = {"n": n + 1, "day": day}; save(s); log("song render fail", m.ID, traceback.format_exc()[-600:])
    # upload: only after Nitesh approved (he listened to the first bhajan on 24 Dec and said upload; later ones go automatically)
    auto = str(pulse.settings().get("songs_autoplan") or "on").lower() not in ("0", "off", "no", "false")
    for f, m in bhajans():
        hold = getattr(m, "HOLD", False) and m.ID not in s.get("approved", []) and str(pulse.settings().get("approve_" + m.ID) or "").lower() not in ("1", "on", "yes")
        if auto and not hold and m.ID in s["made"] and m.ID not in s.setdefault("planned", []) and rv.get(m.ID, 1) >= SV:
            try:
                pulse.autoplan(m.SLOT, f"show-{m.ID}"); s["planned"].append(m.ID); save(s); log("song video planned", m.ID, "->", m.SLOT)
            except Exception as e:
                if "pehle se" in str(e): s["planned"].append(m.ID); save(s)
                else: log("song plan fail", m.ID, e)
    # send new songs to Kaggle (one job at a time, max one new job a day)
    busy = any(j["state"] not in ("done", "failed") for j in s["jobs"].values())
    today = datetime.date.today().isoformat()
    if busy or sum(1 for j in s["jobs"].values() if j.get("day") == today and j["state"] != "failed") >= 2: return  # up to 2 song jobs a day
    todo = [m for f, m in bhajans() if m.ID not in s["audio"] and sum(1 for j in s["jobs"].values() if m.ID in j["ids"] and j["state"] == "failed" and j.get("v", 1) >= KV) < 2][:4]
    if not todo: return
    slug = f"gf-song-{today.replace('-', '')}-{len(s['jobs']) % 10}"
    cfg = {"songs": [{"id": m.ID, "caption": quiet(m.CAPTION), "lyrics": m.LYRICS, "duration": getattr(m, "DURATION", 180), "lang": getattr(m, "LANG", "hi"), "takes": 1} for m in todo]}
    movie.push(slug, cfg, gpu=True, kernel="songs/song_kernel.py", marker="CFG = {}  # <-- filled by songs.py")
    s["jobs"][slug] = {"ids": [m.ID for m in todo], "state": "pushed", "day": today, "at": time.time(), "v": KV}; save(s); log("songs pushed", slug, s["jobs"][slug]["ids"])


def worker():
    time.sleep(120)
    while True:
        try:
            with LOCK: tick()
        except Exception: traceback.print_exc()
        time.sleep(900)


def start(): threading.Thread(target=worker, daemon=True).start()


def _logtail(slug, n=1800):
    for f in glob.glob(f"{OUTD}/{slug}/**/run_log.txt", recursive=True):
        try:
            t = open(f, encoding="utf-8", errors="replace").read()
            return "\n".join(l for l in t.splitlines() if not l.startswith("$"))[-n:]
        except Exception: pass
    return None


def public():
    s = st(); jobs = {k: {**v, **({"log": _logtail(k)} if v.get("state") in ("done", "failed") and not any(m in s["audio"] for m in v["ids"]) else {})} for k, v in s["jobs"].items()}
    return {"jobs": jobs, "with_audio": list(s["audio"]), "made": s["made"]}

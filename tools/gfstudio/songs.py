"""Original devotional songs (bhajan) for the bhakti channels, made on Kaggle's free GPU with ACE-Step 1.5 (open source).
series/bhajan_NN.py holds the original lyrics + style + art prompts (SLOT = channel). Once a day the engine sends the
songs without audio to Kaggle (songs/song_kernel.py), fetches the mp3s, renders the song video (songvid.py) and plans
the long video + Short in CreatorPulse."""
import os, sys, json, glob, time, threading, subprocess, importlib.util, traceback, datetime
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


def bhajans():
    out = []
    for f in sorted(glob.glob(f"{HERE}/series/bhajan_*.py")):
        try:
            spec = importlib.util.spec_from_file_location(os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            out.append((f, m))
        except Exception as e: log("bad bhajan file", f, e)
    return out


def tick():
    s = st()
    if not (movie.creds() or [None])[0]: return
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
            out = f"{pulse.OUT}/show-{m.ID}"
            try:
                subprocess.run([sys.executable, f"{HERE}/songvid.py", f, s["audio"][m.ID], out], check=True, timeout=5400)
                try:
                    import cine; cine.finish(f"{out}/video.mp4", f"{out}/video.mp4", "story"); cine.finish(f"{out}/short.mp4", f"{out}/short.mp4", "calm")
                except Exception as e: log("cine skip", e)
                s["made"].append(m.ID); rv[m.ID] = SV; save(s); log("song video ready", m.ID)
            except Exception: log("song render fail", m.ID, traceback.format_exc()[-600:])
    # upload: only after Nitesh approved (he listened to the first bhajan on 24 Dec and said upload; later ones go automatically)
    auto = str(pulse.settings().get("songs_autoplan") or "on").lower() not in ("0", "off", "no", "false")
    for f, m in bhajans():
        if auto and m.ID in s["made"] and m.ID not in s.setdefault("planned", []) and rv.get(m.ID, 1) >= SV:
            try:
                pulse.autoplan(m.SLOT, f"show-{m.ID}"); s["planned"].append(m.ID); save(s); log("song video planned", m.ID, "->", m.SLOT)
            except Exception as e:
                if "pehle se" in str(e): s["planned"].append(m.ID); save(s)
                else: log("song plan fail", m.ID, e)
    # send new songs to Kaggle (one job at a time, max one new job a day)
    busy = any(j["state"] not in ("done", "failed") for j in s["jobs"].values())
    today = datetime.date.today().isoformat()
    if busy or any(j.get("day") == today and j["state"] != "failed" for j in s["jobs"].values()): return
    todo = [m for f, m in bhajans() if m.ID not in s["audio"] and sum(1 for j in s["jobs"].values() if m.ID in j["ids"] and j["state"] == "failed" and j.get("v", 1) >= KV) < 2][:4]
    if not todo: return
    slug = f"gf-song-{today.replace('-', '')}-{len(s['jobs']) % 10}"
    cfg = {"songs": [{"id": m.ID, "caption": m.CAPTION, "lyrics": m.LYRICS, "duration": getattr(m, "DURATION", 180), "lang": getattr(m, "LANG", "hi"), "takes": 1} for m in todo]}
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

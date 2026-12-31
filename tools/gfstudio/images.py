"""GLOBAL FUNN AI own image factory. It makes the pictures of the videos BEFORE they are rendered, on Kaggle's free GPU
(images/img_kernel.py: FLUX.2 klein, then Z-Image Turbo), and keeps them in the art cache, where aiart.fetch() finds them first
(on the VPS and, via /api/remote/art, on GitHub renders). Owner 30 Dec 2026: pictures must be crystal clear, so a video is only
handed out for rendering once its own pictures are there (ready()); the free outside service gives small soft pictures and is only
the last way out after SOFT_H hours. Order: videos waiting for a render (earliest first), then the coming episodes.
Weekly budget: setting 'img_week_min', default 1700 of Kaggle's 1800 GPU minutes."""
import os, sys, json, glob, time, shutil, threading, traceback, zlib, importlib.util, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pulse, movie, aiart
F = f"{pulse.DATA}/pulse/images.json"; LOCK = threading.Lock()
KATHA_STYLE = "cinematic, rich colors, volumetric light, highly detailed, no text, no watermark"
MAX_JOB = 100; PARALLEL = 2; SIZE = (1344, 768); SOFT_H = 48; NEW = ("flux2-klein", "z-image")  # two GPU jobs at a time (Kaggle allows two); film.py rebuilds every picture at 4x, so a larger one only costs time


def log(*a): print("[images]", *a, flush=True)
def st():
    try: return json.load(open(F))
    except Exception: return {"jobs": {}, "made": 0, "week": {}}
def save(s): os.makedirs(os.path.dirname(F), exist_ok=True); json.dump(s, open(F, "w"), ensure_ascii=False, indent=1)


def _mod(f):
    spec = importlib.util.spec_from_file_location("x_" + os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m


def episode_prompts(m):
    """every picture a series episode or a bhajan asks for"""
    if hasattr(m, "SCENES"):
        import film
        return list(film.art_prompts(film.from_episode(m)).values())
    return [f"{p}, {m.ART_STYLE}" for p in m.ART] if hasattr(m, "ART") else []


def job_prompts(spec):
    """the pictures one render job will ask for; [] = it draws everything itself"""
    t = spec.get("type")
    if t == "funncut":
        if spec["id"].startswith("rv"): return []
        import film, funncut
        return [p for p in film.art_prompts(funncut.clean_project(spec["project"])).values() if not p.startswith("media:")]
    if t == "show" and spec["kind"] == "katha": return episode_prompts(_mod(f"{HERE}/series/{spec['ep']}"))
    if t == "show" and spec["kind"] == "bhakti":
        import show
        day, seed = show_numbers(spec); return show.jaap_prompts(show.mantra_of(day, spec["name"])[1], seed)
    return []


def show_numbers(spec):
    """(number of the day, seed) of a daily show, the same for the picture factory and the render"""
    d = datetime.date.fromisoformat(spec["day"])
    return (d - datetime.date(2026, 12, 1)).days * 2 + int(spec["k"]), zlib.crc32(f"{spec['slot']}{spec['day']}{spec['k']}".encode()) % (1 << 30)


_JP = {}
def missing(spec):
    """(pictures not made yet, pictures in all) of a render job"""
    j = spec.get("job")
    if j not in _JP:
        if len(_JP) > 400: _JP.clear()
        try: _JP[j] = [aiart.clear(p) for p in dict.fromkeys(job_prompts(spec))]
        except Exception as e: log("prompts", j, str(e)[:160]); _JP[j] = []
    ps = _JP[j]; return [p for p in ps if not os.path.exists(f"{aiart.CACHE}/{aiart.pkey(p, 1344, 768)}.jpg")], len(ps)


def ready(r):
    """may this waiting render start? Its own pictures are there (a few may lack: the film shows the neighbour's), or it waited too long"""
    since = r.setdefault("since", time.time())
    if not movie.creds(): return True
    gone, n = missing(r["spec"])
    if len(gone) <= n * .08: return True
    if time.time() - since > SOFT_H * 3600: r["spec"]["soft"] = True; return True
    return False


def ep_ready(m):
    """same for a bhajan (rendered on this server)"""
    if not movie.creds(): return True
    ps = [aiart.clear(p) for p in episode_prompts(m)]; return all(os.path.exists(f"{aiart.CACHE}/{aiart.pkey(p, 1344, 768)}.jpg") for p in ps)


def wanted(by_time=False):
    """(key, prompt, size) of every picture still to be made: videos waiting for a render first, then coming episodes, newest files first"""
    out, seen, urgent = [], set(), 0
    def add(p):
        p = aiart.clear(p); k = aiart.pkey(p, 1344, 768)
        if k in seen or os.path.exists(f"{aiart.CACHE}/{k}.jpg"): return
        seen.add(k); out.append({"id": k, "prompt": p, "w": SIZE[0], "h": SIZE[1], "seed": int(k[2:8], 16) % 99991})
    try:
        import runner
        with runner.LOCK: jobs = [r for r in runner.STATE.get("remote", {}).values() if r["status"] == "waiting"]
        for r in sorted(jobs, key=lambda r: r["t"]) if by_time else runner.in_turn(jobs):
            for p in missing(r["spec"])[0]: add(p)
    except Exception: traceback.print_exc()
    urgent = len(out); _PEND["oldest"] = max([time.time() - r.get("since", time.time()) for r in jobs if missing(r["spec"])[0]] or [0]) if urgent else 0; used = set(); songs_made = set()
    try: used = set((json.load(open(pulse.DATA + "/studio_state.json")).get("katha_used") or {}).values())
    except Exception: pass
    try:
        import songs; songs_made = set(songs.st().get("made", []))
    except Exception: pass
    for f in sorted(glob.glob(f"{HERE}/series/*.py"), key=os.path.getmtime, reverse=True):
        if os.path.basename(f) in used: continue
        try: m = _mod(f); ps = [] if getattr(m, "ID", None) in songs_made else episode_prompts(m)
        except Exception: continue
        for p in ps: add(p)
    _PEND.update(n=len(out), urgent=urgent, at=time.time()); return out


_PEND = {"at": 0, "n": 0, "urgent": 0}
def movie_busy():
    try: return any(d.get("state") in ("pushed", "running", "queued") for d in (movie.st().get("week") or {}).get("days", []))
    except Exception: return False


def week_id(d=None): y, w, _ = ((d or datetime.date.today()) + datetime.timedelta(days=2)).isocalendar(); return f"{y}w{w:02d}"  # Kaggle's week starts on Saturday


def tick():
    s = st()
    if not movie.creds(): return
    if not s.get("neg_out"):  # 31 Dec: "no people" scenes came out with people; make those again
        for f in glob.glob(f"{HERE}/series/*.py"):
            try: ps = [aiart.clear(p) for p in episode_prompts(_mod(f)) if "no people" in p.split(", photoreal")[0]]
            except Exception: continue
            for p in ps:
                g = f"{aiart.CACHE}/{aiart.pkey(p, 1344, 768)}.jpg"
                if os.path.exists(g): os.remove(g)
        s["neg_out"] = True; save(s)
    if not s.get("weak_out"):  # 30 Dec: the first two runs fell back to the weak model; those pictures are made again
        at = (s["jobs"].get("gf-img-20261230-13") or {}).get("at")
        for f in glob.glob(f"{aiart.CACHE}/f_*.jpg") if at else []:
            if os.path.getmtime(f) > at: os.remove(f)
        s["weak_out"] = True; save(s)
    for slug, j in list(s["jobs"].items()):
        if j["state"] in ("done", "failed"): continue
        k = movie.status(slug); j["kaggle"] = k
        if k not in ("complete", "error", "cancel") and (slug == "gf-img-20261230-14" or time.time() - j["at"] > 4 * 3600): j["state"] = "failed"; log("image job given up", slug, k); continue  # stuck, or sent with the old kernel
        if k == "complete":
            d = f"/tmp/imgfetch/{slug}"; shutil.rmtree(d, ignore_errors=True); movie.fetch(slug, d, r"\.(jpg|json|txt)$")
            n = 0; info = {}
            for f in glob.glob(f"{d}/**/done.json", recursive=True): info = json.load(open(f))
            for f in glob.glob(f"{d}/**/f_*.jpg", recursive=True):
                if info.get("engine") not in NEW and not j.get("sdxl"): continue
                shutil.move(f, f"{aiart.CACHE}/{os.path.basename(f)}"); n += 1
            for f in glob.glob(f"{d}/**/run_log.txt", recursive=True):
                j["log"] = "\n".join(l for l in open(f, errors="replace").read().splitlines() if " ok " not in l)[-2500:]
            j.update(state="done", got=n, engine=info.get("engine"), minutes=info.get("minutes"))
            wk = s["week"].setdefault(week_id(), 0); s["week"][week_id()] = wk + float(info.get("minutes") or 60)
            s["made"] = s.get("made", 0) + n; shutil.rmtree(d, ignore_errors=True); log("images in", slug, n, info.get("engine"))
        elif k in ("error", "cancel"):
            j["state"] = "failed"; s["week"][week_id()] = s["week"].get(week_id(), 0) + 30; log("image job failed", slug)
    save(s)
    active = [j for j in s["jobs"].values() if j["state"] not in ("done", "failed")]
    if len(active) >= PARALLEL: return
    for j in active:
        if "ids" not in j: j["ids"] = [x["id"] for x in wanted(by_time=True)[:j["n"]]]; save(s)  # sent before the ids were written down
    budget = float(pulse.settings().get("img_week_min") or 1700); spent = s["week"].get(week_id(), 0)
    if spent >= budget - 20 or (movie_busy() and datetime.datetime.now().hour < 23): return
    today = datetime.date.today().isoformat(); mine = [j for j in s["jobs"].values() if j.get("day") == today]
    if len(mine) >= 24 or sum(j["state"] == "failed" or j.get("got") == 0 for j in mine) >= 8: return  # a broken day must not burn the weekly GPU time
    drawn = {i for j in active for i in j.get("ids", [])}; all_ = wanted(); urgent = _PEND.get("urgent", 0)
    need = [x for x in all_[:urgent] if x["id"] not in drawn]; urgent = len(need)
    todo = (need or [x for x in all_ if x["id"] not in drawn])[:MAX_JOB]
    if active and not need: return  # the second GPU job only for videos that wait
    if not todo or (not urgent and len(todo) < 6): return
    days = 7 - (datetime.date.today().weekday() + 2) % 7  # till Friday night, today included
    if not urgent and budget - spent < days * 210: return  # coming episodes only with time to spare: every day's videos need about 200 minutes
    if not any(j.get("engine") in NEW for j in s["jobs"].values()): todo = todo[:40]  # first run of the new models: short, so its result shows soon
    slug = f"gf-img-{today.replace('-', '')}-{len(s['jobs']) % 1000}"
    old = urgent and _PEND.get("oldest", 0) > 24 * 3600
    movie.push(slug, {"jobs": todo, "max_min": int(min(170, budget - spent)), "sdxl": bool(old)}, gpu=True, kernel="images/img_kernel.py", marker="CFG = {}  # <-- filled by images.py")
    s["jobs"][slug] = {"state": "pushed", "day": today, "n": len(todo), "sdxl": bool(old), "urgent": min(urgent, len(todo)), "ids": [x["id"] for x in todo], "at": time.time()}; save(s); log("image job pushed", slug, len(todo))


def worker():
    time.sleep(120)
    while True:
        try:
            with LOCK: tick()
        except Exception: traceback.print_exc()
        time.sleep(300)


def start(): threading.Thread(target=worker, daemon=True).start()


def public():
    if time.time() - _PEND["at"] > 900:
        try: _PEND["at"] = time.time(); wanted()
        except Exception: pass
    s = st(); return {"jobs": {k: {a: b for a, b in j.items() if a != "ids"} for k, j in list(s["jobs"].items())[-5:]}, "made": s.get("made", 0), "week_min": s["week"].get(week_id(), 0), "pending": _PEND["n"], "pending_for_waiting_videos": _PEND["urgent"]}

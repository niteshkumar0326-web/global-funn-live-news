"""GLOBAL FUNN AI own image factory. Once a day it collects the AI-art prompts of the documentaries and bhajans
that are not made yet, sends them to Kaggle's free GPU (images/img_kernel.py: FLUX.1-schnell, fallback SDXL-Lightning),
fetches the pictures and keeps them in the art cache, where aiart.fetch() finds them first (on the VPS and, via
/api/remote/art, on GitHub renders). The film keeps priority: images go when the movie is not using the GPU, and the
factory stays inside a weekly budget (settings 'img_week_min', default 360 = 6 GPU hours)."""
import os, sys, json, glob, time, shutil, threading, traceback, importlib.util, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pulse, movie, aiart
F = f"{pulse.DATA}/pulse/images.json"; LOCK = threading.Lock()
KATHA_STYLE = "cinematic, rich colors, volumetric light, highly detailed, no text, no watermark"
MAX_JOB = 90


def log(*a): print("[images]", *a, flush=True)
def st():
    try: return json.load(open(F))
    except Exception: return {"jobs": {}, "made": 0, "week": {}}
def save(s): os.makedirs(os.path.dirname(F), exist_ok=True); json.dump(s, open(F, "w"), ensure_ascii=False, indent=1)


def _mod(f):
    spec = importlib.util.spec_from_file_location("x_" + os.path.basename(f)[:-3], f); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m


def wanted():
    """(key, prompt, w, h) for every art prompt of a video not made yet, newest files first"""
    used = set()
    try: used = set((json.load(open(pulse.DATA + "/studio_state.json")).get("katha_used") or {}).values())
    except Exception: pass
    out, seen = [], set()
    for f in sorted(glob.glob(f"{HERE}/series/*.py"), key=os.path.getmtime, reverse=True):
        if os.path.basename(f) in used: continue
        try: m = _mod(f)
        except Exception: continue
        if hasattr(m, "SCENES"):
            style = getattr(m, "ART_STYLE", KATHA_STYLE)
            prs = [f"{sc['art']}, {style}" for sc in m.SCENES if isinstance(sc, dict) and sc.get("art")]
        elif hasattr(m, "ART"): prs = [f"{p}, {m.ART_STYLE}" for p in m.ART]
        else: continue
        for p in map(aiart.clear, prs):
            k = aiart.pkey(p, 1344, 768)
            if k in seen or os.path.exists(f"{aiart.CACHE}/{k}.jpg"): continue
            seen.add(k); out.append({"id": k, "prompt": p, "w": 1344, "h": 768, "seed": int(k[2:8], 16) % 99991})
    return out


def movie_busy():
    try: return any(d.get("state") in ("pushed", "running", "queued") for d in (movie.st().get("week") or {}).get("days", []))
    except Exception: return False


def week_id(): y, w, _ = datetime.date.today().isocalendar(); return f"{y}w{w:02d}"


def tick():
    s = st()
    if not movie.creds(): return
    for slug, j in list(s["jobs"].items()):
        if j["state"] in ("done", "failed"): continue
        k = movie.status(slug)
        if k == "complete":
            d = f"/tmp/imgfetch/{slug}"; shutil.rmtree(d, ignore_errors=True); movie.fetch(slug, d, r"\.(jpg|json|txt)$")
            n = 0
            for f in glob.glob(f"{d}/**/f_*.jpg", recursive=True):
                shutil.move(f, f"{aiart.CACHE}/{os.path.basename(f)}"); n += 1
            info = {}
            for f in glob.glob(f"{d}/**/done.json", recursive=True): info = json.load(open(f))
            for f in glob.glob(f"{d}/**/run_log.txt", recursive=True):
                j["log"] = "\n".join(l for l in open(f, errors="replace").read().splitlines() if " ok " not in l)[-2500:]
            j.update(state="done", got=n, engine=info.get("engine"), minutes=info.get("minutes"))
            wk = s["week"].setdefault(week_id(), 0); s["week"][week_id()] = wk + float(info.get("minutes") or 60)
            s["made"] = s.get("made", 0) + n; shutil.rmtree(d, ignore_errors=True); log("images in", slug, n, info.get("engine"))
        elif k in ("error", "cancel"):
            j["state"] = "failed"; s["week"][week_id()] = s["week"].get(week_id(), 0) + 30; log("image job failed", slug)
    save(s)
    if any(j["state"] not in ("done", "failed") for j in s["jobs"].values()): return
    budget = float(pulse.settings().get("img_week_min") or 360); spent = s["week"].get(week_id(), 0)
    if spent >= budget - 20: return
    hour = datetime.datetime.now().hour
    if movie_busy() and hour < 23: return  # film first; late at night images go anyway (Kaggle queues them)
    today = datetime.date.today().isoformat()
    if sum(1 for j in s["jobs"].values() if j.get("day") == today) >= 2: return
    todo = wanted()[:MAX_JOB]
    if len(todo) < 6: return
    mins = int(min(170, budget - spent))
    slug = f"gf-img-{today.replace('-', '')}-{len(s['jobs']) % 100}"
    movie.push(slug, {"jobs": todo, "max_min": mins}, gpu=True, kernel="images/img_kernel.py", marker="CFG = {}  # <-- filled by images.py")
    s["jobs"][slug] = {"state": "pushed", "day": today, "n": len(todo), "at": time.time()}; save(s); log("image job pushed", slug, len(todo))


def worker():
    time.sleep(300)
    while True:
        try:
            with LOCK: tick()
        except Exception: traceback.print_exc()
        time.sleep(1200)


def start(): threading.Thread(target=worker, daemon=True).start()


_PEND = {"at": 0, "n": 0}
def public():
    if time.time() - _PEND["at"] > 900:
        try: _PEND.update(n=len(wanted()), at=time.time())
        except Exception: pass
    s = st(); return {"jobs": dict(list(s["jobs"].items())[-5:]), "made": s.get("made", 0), "week_min": s["week"].get(week_id(), 0), "pending": _PEND["n"]}

"""CreatorPulse — weekly AI movie manager (Global Movie channel).

Mon..Sat : pushes one Kaggle GPU kernel a day (day 1 also writes the screenplay + music). Each finished day
           brings back a 9:16 teaser, which is planned as that evening's Short.
Sunday   : pushes the CPU assemble kernel (all day kernels mounted), brings back the full film and plans it
           for 18:00 IST. Light work only: the VPS just pushes, polls and downloads.
The Kaggle key lives in settings.json (kaggle_user / kaggle_key), entered in the CreatorPulse page.
"""
import os, json, time, threading, datetime, random, subprocess, shutil, re, glob, traceback
import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_F = "movie_state.json"
LOCK = threading.RLock()
IST = pulse.IST

BOLLY = ["family honour and sacrifice", "a mother's emotional bond", "brothers torn apart and reunited", "a love story against all odds",
         "a small-town dreamer's rise", "friendship tested by betrayal", "a father's redemption"]
SOUTH = ["mass hero entry with slow-motion and punch dialogues", "village vs corrupt landlord fight", "massive interval bang twist",
         "larger-than-life action set pieces", "a hero with a hidden past", "a stylish anti-hero gangster saga", "a fierce temple-town festival backdrop"]
HOLLY = ["a clever heist with a final twist", "a sci-fi mystery with time running out", "a survival thriller", "a detective puzzle with a shocking reveal",
         "a monster/creature adventure", "a spy mission across cities", "an AI and technology conspiracy", "a disaster race against nature"]


def now(): return pulse.now()
def log(*a): print(now().strftime("%d %b %H:%M:%S"), "[movie]", *a, flush=True)
def st(): return pulse._load(STATE_F, {})
def save(s):
    with LOCK: pulse._save(STATE_F, s)


def creds():
    s = pulse.settings(); key = (s.get("kaggle_key") or "").strip(); user = (s.get("kaggle_user") or "globalfunnai").strip()
    if not key: return None
    env = {**os.environ, "KAGGLE_CONFIG_DIR": pulse.PD + "/kaggle"}
    os.makedirs(env["KAGGLE_CONFIG_DIR"], exist_ok=True)
    if key.startswith("KGAT_") or len(key) > 40: env["KAGGLE_API_TOKEN"] = key
    else: env["KAGGLE_USERNAME"] = user; env["KAGGLE_KEY"] = key
    return user, env


def kg(args, timeout=900):
    c = creds()
    if not c: raise RuntimeError("Kaggle key nahi hai")
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True, timeout=timeout, env=c[1])
    out = (r.stdout + "\n" + r.stderr).strip()
    if r.returncode: raise RuntimeError(f"kaggle {' '.join(args[:2])}: {out[-600:]}")
    return out


def ensure_cli():
    if shutil.which("kaggle"): return
    subprocess.run(["pip", "install", "-q", "--no-cache-dir", "kaggle>=1.8"], capture_output=True, timeout=600)


def push(slug, cfg, sources=(), gpu=True):
    user = creds()[0]
    d = f"/tmp/kpush/{slug}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    src = open(f"{HERE}/movie/kernel.py", encoding="utf-8").read().replace("CFG = {}  # <-- filled by movie.py", "CFG = " + json.dumps(cfg, ensure_ascii=False), 1)
    open(f"{d}/kernel.py", "w", encoding="utf-8").write(src)
    meta = {"id": f"{user}/{slug}", "title": slug, "code_file": "kernel.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": gpu, "enable_internet": True, "dataset_sources": [], "competition_sources": [],
            "kernel_sources": [f"{user}/{x}" for x in sources]}
    if gpu: meta["machine_shape"] = "NvidiaTeslaT4"
    json.dump(meta, open(f"{d}/kernel-metadata.json", "w"))
    try: out = kg(["kernels", "push", "-p", d])
    except RuntimeError as e:
        if "machine_shape" in meta and ("machine" in str(e).lower() or "invalid" in str(e).lower()):
            meta.pop("machine_shape"); json.dump(meta, open(f"{d}/kernel-metadata.json", "w")); out = kg(["kernels", "push", "-p", d])
        else: raise
    if "error" in out.lower() and "successfully" not in out.lower(): raise RuntimeError(out[-400:])
    log("pushed", slug, out[-160:].replace("\n", " "))
    return out


def status(slug):
    out = kg(["kernels", "status", f"{creds()[0]}/{slug}"], timeout=120).lower()
    for k in ("complete", "error", "cancel", "running", "queued"):
        if k in out: return k
    return out[-80:]


def fetch(slug, dst, pattern=None):
    os.makedirs(dst, exist_ok=True)
    args = ["kernels", "output", f"{creds()[0]}/{slug}", "-p", dst, "-o"]
    try: kg(args + (["--file-pattern", pattern] if pattern else []), timeout=3600)
    except RuntimeError as e:
        if pattern and "file-pattern" in str(e).lower(): kg(args, timeout=3600)  # old CLI: take everything, trim below
        else: raise
    if pattern:
        for f in glob.glob(f"{dst}/**/*", recursive=True):
            if os.path.isfile(f) and not re.search(pattern, os.path.basename(f)): os.remove(f)


def sunday_of(d):
    return d + datetime.timedelta(days=(6 - d.weekday()))


def new_week(s):
    t = now(); sun = sunday_of(t.date())
    used = set(s.get("styles_used", []))
    for _ in range(50):
        style = f"Bollywood: {random.choice(BOLLY)}; South: {random.choice(SOUTH)}; Hollywood: {random.choice(HOLLY)}"
        if style not in used: break
    render_days = max(1, (sun - t.date()).days)  # today .. Saturday
    # films grow a little every week (60 -> 120 min), but only when last week's GPU time covered most of its shots
    last = next((h for h in reversed(s.get("history", [])) if h.get("target_min")), None)
    target = 60 if not last else min(120, last["target_min"] + (10 if (last.get("coverage") or 0) >= 0.7 else 0))
    w = {"id": t.strftime("%Gw%V") + ("" if t.weekday() == 0 else t.strftime("-%a").lower()), "start": t.date().isoformat(),
         "sunday": sun.isoformat(), "style": style, "days": [], "budget": int(min(600, 1650 / render_days)), "assemble": None,
         "target_min": target}
    s["styles_used"] = (list(used) + [style])[-30:]
    s["week"] = w; s.setdefault("history", [])
    log("new week", w["id"], style, "budget/day", w["budget"])
    return w


def slot():
    return pulse.settings().get("movie_slot") or "c0cba58"


def outdir(w): return f"{pulse.OUT}/movie_{w['id']}"


def on_day_done(w, d):
    dst = f"{outdir(w)}/day{d['day']}"
    fetch(d["slug"], dst, r"^(teaser\.mp4|teaser\.json|progress\.json|run_log\.txt|movie\.json)$")
    try: d["progress"] = json.load(open(f"{dst}/progress.json"))
    except Exception: d["progress"] = {}
    pr = d["progress"]
    if pr.get("n_shots"): w["coverage"] = round(pr.get("total", 0) / pr["n_shots"], 2)
    try:
        plan = json.load(open(f"{dst}/movie.json"))
        w["title"] = f"{plan.get('title_hi','')} ({plan.get('title_en','')})"; w["n_shots"] = plan.get("n_shots")
    except Exception: pass
    if os.path.exists(f"{dst}/teaser.mp4"):
        m = json.load(open(f"{dst}/teaser.json"))
        t = now().replace(hour=19, minute=0, second=0, microsecond=0)
        if t < now() + datetime.timedelta(minutes=15): t = now() + datetime.timedelta(minutes=15)
        rel = os.path.relpath(f"{dst}/teaser.mp4", pulse.OUT)
        p = pulse.add_post({"slot": slot(), "kind": "short", "src": rel, "title": m["title"], "desc": m["desc"], "tags": m["tags"],
                            "publish_at": t.isoformat(timespec="minutes"), "ai": True})
        d["post"] = p["id"]; log("teaser planned", p["id"], t)


def on_assemble_done(w):
    dst = f"{outdir(w)}/final"
    fetch(w["assemble"]["slug"], dst, r"^(movie\.mp4|thumbnail\.jpg|movie_meta\.json|progress\.json|run_log\.txt)$")
    m = json.load(open(f"{dst}/movie_meta.json"))
    sun = datetime.datetime.fromisoformat(w["sunday"]).replace(hour=18, minute=0, tzinfo=IST)
    t = max(sun, now() + datetime.timedelta(minutes=15))
    p = pulse.add_post({"slot": slot(), "kind": "long", "src": os.path.relpath(f"{dst}/movie.mp4", pulse.OUT),
                        "thumb": os.path.relpath(f"{dst}/thumbnail.jpg", pulse.OUT), "title": m["title"], "desc": m["desc"],
                        "tags": m["tags"], "publish_at": t.isoformat(timespec="minutes"), "ai": True})
    w["assemble"]["post"] = p["id"]; w["minutes"] = m.get("minutes"); log("movie planned", p["id"], t, m.get("minutes"), "min")
    # the day folders are no longer needed once the film exists (teasers already uploaded or planned)


def tick():
    s = st()
    if not creds(): return
    ensure_cli()
    t = now(); today = t.date().isoformat()
    w = s.get("week")
    # bench (first-time speed test); a bench that renders real shots switches the weekly movie on
    b = s.get("bench")
    if b and b.get("state") in ("pushed", "running"):
        k = status(b["slug"]); b["state"] = "running" if k in ("running", "queued") else k
        if k in ("complete", "error", "cancel"):
            dst = f"{pulse.OUT}/movie_bench"; shutil.rmtree(dst, ignore_errors=True)
            try:
                fetch(b["slug"], dst); b["files"] = sorted(os.path.relpath(f, pulse.OUT) for f in glob.glob(f"{dst}/**/*.*", recursive=True))
                b["result"] = json.load(open(f"{dst}/progress.json")) if os.path.exists(f"{dst}/progress.json") else {}
            except Exception as e: b["result"] = {"fetch_error": str(e)[:300]}
            if (b.get("result") or {}).get("made"): s["enabled"] = True; log("bench ok -> weekly movie ON", b["result"])
        save(s); return
    if not s.get("enabled", False): return
    if not w or w.get("done"):
        if t.weekday() == 6: return  # Sunday: next week starts Monday
        if w: s["history"] = (s.get("history", []) + [w])[-20:]
        w = new_week(s); save(s)
    running = next((d for d in w["days"] if d["state"] in ("pushed", "running")), None)
    a = w.get("assemble")
    if running:
        k = status(running["slug"]); running["state"] = "running" if k in ("running", "queued") else k
        if k == "complete":
            try: on_day_done(w, running)
            except Exception as e: running["note"] = f"download fail: {e}"[:300]; log("day fetch", e)
        elif k in ("error", "cancel"):
            try: fetch(running["slug"], f"{outdir(w)}/day{running['day']}_err", r"^(run_log\.txt|progress\.json)$")
            except Exception: pass
        save(s); return
    if a and a["state"] in ("pushed", "running"):
        k = status(a["slug"]); a["state"] = "running" if k in ("running", "queued") else k
        if k == "complete":
            try: on_assemble_done(w); w["done"] = True
            except Exception as e: a["note"] = f"download/plan fail: {e}"[:300]; log("assemble fetch", e)
        save(s); return
    good = [d["slug"] for d in w["days"] if d["state"] == "complete"]
    if today < w["sunday"]:
        if any(d["date"] == today and (d["state"] == "complete" or d.get("tries", 1) >= 2) for d in w["days"]): return
        if t.hour < 2: return
        failed_today = next((d for d in w["days"] if d["date"] == today and d["state"] in ("error", "cancel")), None)
        n = len(good) + 1
        slug = f"gf-movie-{w['id']}-d{n}" + (f"r{failed_today['tries']}" if failed_today else "")
        cfg = {"mode": "render", "day": n, "week": w["id"], "style": w["style"], "budget_min": w["budget"], "target_min": w.get("target_min", 60)}
        try:
            push(slug, cfg, good, gpu=True)
            if failed_today: failed_today.update({"slug": slug, "state": "pushed", "tries": failed_today.get("tries", 1) + 1})
            else: w["days"].append({"day": n, "date": today, "slug": slug, "state": "pushed", "tries": 1, "at": t.isoformat(timespec="minutes")})
        except Exception as e:
            w["last_error"] = str(e)[:400]; log("push fail", e)
        save(s); return
    # Sunday (or later): put the film together
    if not a or (a["state"] in ("error", "cancel") and a.get("tries", 1) < 2):
        if not good:
            w["done"] = True; w["last_error"] = "is hafte koi render din poora nahi hua"; save(s); return
        slug = f"gf-movie-{w['id']}-final" + (f"r{a['tries']}" if a else "")
        try:
            push(slug, {"mode": "assemble", "week": w["id"]}, good, gpu=False)
            w["assemble"] = {"slug": slug, "state": "pushed", "tries": (a or {}).get("tries", 0) + 1, "at": t.isoformat(timespec="minutes")}
        except Exception as e: w["last_error"] = str(e)[:400]; log("assemble push fail", e)
        save(s)
    elif a["state"] in ("error", "cancel"):
        w["done"] = True; save(s)


def bench():
    s = st(); slug = "gf-movie-bench-" + now().strftime("%m%d%H%M")
    push(slug, {"mode": "bench", "budget_min": 60}, (), gpu=True)
    s["bench"] = {"slug": slug, "state": "pushed", "at": now().isoformat(timespec="minutes")}; save(s)
    return s["bench"]


def info():
    s = st(); w = s.get("week") or {}
    return {"has_key": bool(creds()), "enabled": s.get("enabled", False), "slot": slot(), "week": w, "bench": s.get("bench"),
            "history": [{k: h.get(k) for k in ("id", "title", "minutes", "target_min", "coverage", "done")} for h in s.get("history", [])[-6:]]}


def set_enabled(on):
    s = st(); s["enabled"] = bool(on); save(s); return info()


def worker():
    time.sleep(60)
    while True:
        try:
            with LOCK: tick()
        except Exception: traceback.print_exc()
        time.sleep(600)


def start():
    threading.Thread(target=worker, daemon=True).start()

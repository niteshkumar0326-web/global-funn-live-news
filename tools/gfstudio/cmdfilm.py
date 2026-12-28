"""CreatorPulse — "topic do, video lo": one command makes one finished 1-3 minute Hindi video.

The owner types a topic. The engine's own free AIs write a shot-by-shot script, one Kaggle GPU kernel (movie/kernel.py,
mode "quick") renders every shot as a moving clip, adds a Hindi voice, captions and music and joins them. The VPS only
pushes, polls and downloads. A film goes to a channel only when the owner picked that channel for it.
"""
import os, re, json, time, uuid, glob, shutil, threading, traceback, datetime
import pulse

STATE_F = "cmdfilm_state.json"
LOCK = threading.RLock(); WAKE = threading.Event(); WRITING = set()
FINAL = ("ready", "planned", "failed")
MOODS = ("tense", "calm", "sad", "happy", "action", "mystery", "romantic", "epic")
SEC_PER_SHOT = 5.0
KEEP = 20

SYS = ("You write short, gripping Hindi videos for Indian viewers and direct every shot. Spoken lines are simple natural Hindi in "
       "DEVANAGARI script. Never invent facts, numbers, quotes or news; if you are not sure, stay general. No real people, brands, "
       "logos, politics, hate, gore, medical or money promises. Be respectful to every religion. Reply with JSON only.")


def now(): return pulse.now()
def log(*a): print(now().strftime("%d %b %H:%M:%S"), "[cmdfilm]", *a, flush=True)
def st(): return pulse._load(STATE_F, {"films": []})


def update(fid, **kv):
    with LOCK:
        s = st(); f = next((x for x in s["films"] if x["id"] == fid), None)
        if f: f.update(kv); pulse._save(STATE_F, s)
        return f


def make(topic, minutes=1, aspect="9:16", slot="", voice="male"):
    """Queue one film. slot = a channel to upload to when ready; empty = only make it."""
    import movie
    topic = " ".join(str(topic or "").split())[:300]
    if len(topic) < 5: raise RuntimeError("topic likhiye (jaise: Kedarnath mandir ka rahasya)")
    if aspect not in ("9:16", "16:9"): raise RuntimeError("size 9:16 ya 16:9 hona chahiye")
    if not movie.creds(): raise RuntimeError("Kaggle key nahi hai (Settings mein daaliye)")
    if slot and slot not in {c["slot"] for c in pulse.slots()}: raise RuntimeError("channel nahi mila")
    f = {"id": uuid.uuid4().hex[:8], "topic": topic, "minutes": min(3.0, max(0.5, float(minutes))), "aspect": aspect, "slot": slot,
         "voice": "female" if voice == "female" else "male", "state": "queued", "tries": 0, "at": now().isoformat(timespec="minutes")}
    with LOCK:
        s = st()
        if sum(x["state"] not in FINAL for x in s["films"]) >= 5: raise RuntimeError("5 video pehle se line mein hain")
        s["films"] = (s["films"] + [f])[-KEEP:]; pulse._save(STATE_F, s)
    WAKE.set(); return info()


def write_plan(f):
    import toonfilm_mgr
    n = max(6, round(f["minutes"] * 60 / SEC_PER_SHOT))
    shape = "vertical 9:16 phone" if f["aspect"] == "9:16" else "wide 16:9"
    p = toonfilm_mgr._ask(SYS, f"""Topic from the channel owner: {f['topic']}
Write one {shape} video with exactly {n} shots. Shot 1 is a hook that makes people stop. The lines together tell one clear story
with a build-up and a satisfying ending; the last line softly asks to subscribe.
Return JSON: {{"title": "Hindi title, max 80 characters", "thumb": "2-4 Hindi words", "desc": "2-3 Hindi sentences",
"tags": ["10 search tags, Hindi and English"], "mood": "one of {'|'.join(MOODS)}",
"look": "English: one visual style, palette, era and place kept the same in every shot",
"shots": [{{"cam_en": "English, 20-40 words: subject, exact action, place, light and ONE camera move. A single moving shot, no text on screen",
"line_hi": "Hindi narration for this shot, 8 to 13 words"}}]}}
Repeat the full description of a recurring person or place in every shot that shows it. Prefer nature, places, objects, hands and wide
views over faces talking to the camera.""", 7000)
    shots = [s for s in p.get("shots", []) if isinstance(s, dict) and s.get("cam_en") and s.get("line_hi")][:n]
    if len(shots) < n * 0.7: raise RuntimeError(f"script adhoori aayi ({len(shots)}/{n} shots)")
    look = str(p.get("look") or "")
    out = [{"id": i, "scene": 0, "cam_en": s["cam_en"], "line_hi": str(s["line_hi"]), "speaker": "narrator",
            "prompt": f"{s['cam_en']} {look}. Cinematic real-life footage, natural motion, dramatic light, rich colour, highly detailed"} for i, s in enumerate(shots)]
    mood = p.get("mood") if p.get("mood") in MOODS else "epic"
    return {"title": str(p.get("title") or f["topic"])[:95], "thumb": str(p.get("thumb") or "")[:40], "desc": str(p.get("desc") or ""),
            "tags": [str(t)[:40] for t in p.get("tags", [])][:15], "mood": mood, "voice": f["voice"], "characters": [],
            "n_shots": len(out), "scenes": [{"scene": 0, "mood": mood, "shots": out}]}


def _write(f):
    try:
        plan = write_plan(f); d = f"{pulse.PD}/cmdfilm"; os.makedirs(d, exist_ok=True)
        json.dump(plan, open(f"{d}/{f['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)
        update(f["id"], state="written", title=plan["title"], shots=plan["n_shots"], error="")
    except Exception as e:
        log("write", f["id"], e); t = f.get("tries", 0) + 1
        update(f["id"], state="failed" if t >= 3 else "queued", tries=t, error=str(e)[:300])
    finally: WRITING.discard(f["id"]); WAKE.set()


def finish(f):
    import movie
    out = f"{pulse.OUT}/cmdfilm-{f['id']}"
    movie.fetch(f["slug"], out, r"^(video\.mp4|thumbnail\.jpg|progress\.json|run_log\.txt)$")
    for x in glob.glob(f"{out}/**/*", recursive=True):  # older CLIs keep the kernel's folder layout
        if os.path.isfile(x) and os.path.dirname(x) != out: shutil.move(x, f"{out}/{os.path.basename(x)}")
    if not os.path.exists(f"{out}/video.mp4"): raise RuntimeError("Kaggle se video nahi mila")
    pr = json.load(open(f"{out}/progress.json")); rel = f"cmdfilm-{f['id']}"
    kv = {"state": "ready", "video": f"{rel}/video.mp4", "seconds": pr.get("seconds"), "gpu_min": pr.get("minutes"), "error": ""}
    if f["slot"] and not f.get("post"):
        plan = json.load(open(f"{pulse.PD}/cmdfilm/{f['id']}.json", encoding="utf-8")); short = f["aspect"] == "9:16"
        p = pulse.add_post({"slot": f["slot"], "kind": "short" if short else "long", "src": f"{rel}/video.mp4", "title": plan["title"],
                            "desc": plan["desc"] + "\n\nIs video ke drishya aur awaaz AI se bane hain.", "tags": plan["tags"], "ai": True,
                            **({} if short else {"thumb": f"{rel}/thumbnail.jpg"})})
        kv.update(state="planned", post=p["id"], publish_at=p["publish_at"])
    update(f["id"], **kv); log("done", f["id"], kv["state"], pr)


def step(f):
    import movie
    if f["state"] == "queued":
        if f["id"] not in WRITING:
            WRITING.add(f["id"]); threading.Thread(target=_write, args=(f,), daemon=True).start()
    elif f["state"] == "written":
        plan = json.load(open(f"{pulse.PD}/cmdfilm/{f['id']}.json", encoding="utf-8"))
        slug = f"gf-cmdfilm-{f['id']}-{f.get('rtries', 0)}"
        try:
            movie.push(slug, {"mode": "quick", "plan": plan, "budget_min": 30 + 3 * plan["n_shots"], "aspect": f["aspect"],
                              "res": "704x1216" if f["aspect"] == "9:16" else "1216x704"}, gpu=True)
            update(f["id"], state="pushed", slug=slug, error="")
        except Exception as e:  # GPU busy with the weekly film, or this week's free hours are used up: keep waiting
            update(f["id"], error=("Kaggle GPU ka intezaar: " + str(e))[:300]); log("push", e)
    elif f["state"] in ("pushed", "running"):
        k = movie.status(f["slug"])
        if k == "running" and f["state"] != "running": update(f["id"], state="running")
        elif k == "complete":
            try: finish(f)
            except Exception as e:
                n = f.get("dtries", 0) + 1; log("finish", e)
                update(f["id"], dtries=n, error=str(e)[:300], **({"state": "failed"} if n >= 4 else {}))
        elif k in ("error", "cancel"):
            err = "Kaggle render ruk gaya"
            try:
                d = f"{pulse.OUT}/cmdfilm-{f['id']}_err"; movie.fetch(f["slug"], d, r"^run_log\.txt$")
                lg = glob.glob(f"{d}/**/run_log.txt", recursive=True)
                if lg: err += ": " + open(lg[0], encoding="utf-8", errors="ignore").read()[-250:]
            except Exception: pass
            n = f.get("rtries", 0) + 1; update(f["id"], rtries=n, error=err, state="failed" if n >= 2 else "written")


def tick():
    import movie
    f = next((x for x in st()["films"] if x["state"] not in FINAL), None)  # one at a time, in order
    if f and movie.creds(): movie.ensure_cli(); step(f)


def info(): return {"films": st()["films"][::-1][:8]}


def worker():
    time.sleep(75)
    while True:
        try: tick()
        except Exception: traceback.print_exc()
        WAKE.wait(120); WAKE.clear()


def start(): threading.Thread(target=worker, daemon=True).start()

"""CreatorPulse — weekly AI movie manager (Global Movie Studio channel).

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
WAKE = threading.Event()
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


def push(slug, cfg, sources=(), gpu=True, kernel="movie/kernel.py", marker="CFG = {}  # <-- filled by movie.py"):
    user = creds()[0]
    d = f"/tmp/kpush/{slug}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    src = open(f"{HERE}/{kernel}", encoding="utf-8").read().replace(marker, "import json as _j; CFG = _j.loads(" + repr(json.dumps(cfg, ensure_ascii=False)) + ")", 1)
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


RELEASE = (6,)  # one big film a week: Sunday 18:00 IST (add 2 here for a Wednesday film too)
REL_NAMES = {2: ("बुधवार", "Wednesday"), 6: ("रविवार", "Sunday")}


def release_of(d):
    """Next release day after d (a film cycle never starts on a release day)."""
    for i in range(1, 8):
        x = d + datetime.timedelta(days=i)
        if x.weekday() in RELEASE: return x


def new_week(s):
    t = now(); sun = release_of(t.date())
    used = set(s.get("styles_used", []))
    for _ in range(50):
        style = f"Bollywood: {random.choice(BOLLY)}; South: {random.choice(SOUTH)}; Hollywood: {random.choice(HOLLY)}"
        if style not in used: break
    render_days = max(1, (sun - t.date()).days)  # today .. Saturday
    # films grow a little every week (60 -> 120 min), but only when last week's GPU time covered most of its shots
    target = int(pulse.settings().get("movie_minutes") or 165)  # Bollywood hits run 2h30-3h; aim 2h45
    rh, ren = REL_NAMES[sun.weekday()]
    wid = sun.strftime("%Gw%V") + ("a" if sun.weekday() == 2 else "")
    taken = {h.get("id") for h in s.get("history", [])}
    for suf in ["", "b", "c", "d", "e", "f", "g"]:
        if wid + suf not in taken: wid += suf; break
    w = {"id": wid, "start": t.date().isoformat(),
         "sunday": sun.isoformat(), "release_hi": rh, "release_en": ren, "style": style, "days": [],
         "budget": int(min(600, 1650 / max(1, render_days))), "assemble": None,
         "target_min": target}
    s["styles_used"] = (list(used) + [style])[-30:]
    s["week"] = w; s.setdefault("history", [])
    log("new week", w["id"], style, "budget/day", w["budget"])
    return w


def seed_for(w):
    """Owner-approved story for one week (movie/seeds/<week id>.json): fixed title, cast and outline the writer must follow."""
    try: return json.load(open(f"{HERE}/movie/seeds/{w['id']}.json", encoding="utf-8"))
    except Exception: return {}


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
    poster_thumb(w, dst)
    sun = datetime.datetime.fromisoformat(w["sunday"]).replace(hour=18, minute=0, tzinfo=IST)
    t = max(sun, now() + datetime.timedelta(minutes=15))
    p = pulse.add_post({"slot": slot(), "kind": "long", "src": os.path.relpath(f"{dst}/movie.mp4", pulse.OUT),
                        "thumb": os.path.relpath(f"{dst}/thumbnail.jpg", pulse.OUT), "title": m["title"], "desc": m["desc"],
                        "tags": m["tags"], "publish_at": t.isoformat(timespec="minutes"), "ai": True})
    w["assemble"]["post"] = p["id"]; w["minutes"] = m.get("minutes"); log("movie planned", p["id"], t, m.get("minutes"), "min")
    own_doctor(w)
    # the day folders are no longer needed once the film exists (teasers already uploaded or planned)


# ---------------- helpers from other free apps ----------------
GOOD_MODEL = []


class GeminiLLM:
    """Same ask_json() interface as the Kaggle LLM, backed by the free Gemini API (Flash-Lite: most requests per day)."""
    def __init__(self, key):
        self.key = key; self.model = None
        try:
            ms = pulse.req(f"https://generativelanguage.googleapis.com/v1beta/models?key={key}&pageSize=200")["models"]
            names = [x["name"].split("/")[-1] for x in ms if "generateContent" in x.get("supportedGenerationMethods", [])]
            bad = ("tts", "image", "embedding", "audio", "live", "vision")
            names = [n for n in names if n.startswith("gemini") and not any(b in n for b in bad)]
            names = [n for n in names if not n.startswith(("gemini-1", "gemini-2"))]  # Gemini 2.x answers 404 for new users since Dec 2026
            def ver(n):
                import re as _re
                v = _re.search(r"gemini-(\d+(?:\.\d+)?)", n); return float(v.group(1)) if v else 0
            def pick(word): return sorted([n for n in names if word in n], key=lambda n: ("preview" in n or "exp" in n, -ver(n), n))  # newest stable first
            want = (pulse.settings().get("movie_gemini_model") or "").strip()
            order = ([want] if want in names else []) + pick("neon") + pick("pro") + pick("helium") + \
                    [n for n in pick("flash") if "lite" not in n] + pick("flash-lite")
            self.models = list(dict.fromkeys(order or names))  # best model the paid plan gives first, cheaper ones as fallback
            self.model = GOOD_MODEL[0] if GOOD_MODEL and GOOD_MODEL[0] in self.models else self.models[0]
        except Exception as e: raise RuntimeError(f"Gemini models: {e}")
        self.last = 0
    def ask(self, sys_msg, user, max_new=6000, temp=0.85):
        for attempt in range(8):
            wait = 7 - (time.time() - self.last)
            if wait > 0: time.sleep(wait)
            self.last = time.time()
            body = {"systemInstruction": {"parts": [{"text": sys_msg}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
                    "generationConfig": {"temperature": temp, "maxOutputTokens": max(8192, max_new * 2), "responseMimeType": "application/json"}}
            try:
                r = pulse.req(f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.key}",
                              "POST", body, timeout=300)
                parts = r["candidates"][0].get("content", {}).get("parts", [])
                txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                if not txt.strip(): raise RuntimeError("empty answer " + str(r["candidates"][0].get("finishReason")))
                GOOD_MODEL[:] = [self.model]  # remember the model that answers, so the next call skips ones out of quota
                return txt
            except Exception as e:
                es = str(e)
                if ("429" in es or "RESOURCE_EXHAUSTED" in es) and attempt >= 1 or "404" in es or "403" in es or "PERMISSION" in es:
                    i = self.models.index(self.model)  # this model's quota is used up or not allowed: step down to the next one
                    if i + 1 < len(self.models): log("gemini model", self.model, "->", self.models[i + 1], es[:120]); self.model = self.models[i + 1]; continue
                if "429" in es or "RESOURCE_EXHAUSTED" in es: time.sleep(30 * (attempt + 1)); continue
                if attempt == 7: raise
                time.sleep(5)
        raise RuntimeError("Gemini limit")
    def ask_json(self, sys_msg, user, max_new=6000, tries=3):
        import re as _re
        last = None
        for i in range(tries):
            try:
                t = self.ask(sys_msg, user, max_new, 0.85 - 0.1 * i)
                t = _re.sub(r"```(json)?", "", t); a = min([x for x in (t.find("{"), t.find("[")) if x >= 0] or [0]); b = max(t.rfind("}"), t.rfind("]"))
                body = _re.sub(r",\s*([}\]])", r"\1", t[a:b + 1])
                try: return json.loads(body)
                except Exception:
                    try:
                        import json_repair  # fixes the small JSON slips long Hindi answers sometimes have
                        v = json_repair.loads(body)
                        if v: return v
                    except ImportError: pass
                    raise
            except Exception as e: last = e
        raise RuntimeError(f"Gemini JSON: {last}")


OWN_DOCTOR_F = f"{pulse.DATA}/pulse/movie_doctor_notes.md" if hasattr(pulse, "DATA") else "/data/pulse/movie_doctor_notes.md"
CLAUDE_UNTIL = datetime.date(2027, 1, 17)


def doctor_notes():
    """Lessons for the screenplay writer: Claude's notes in the repo (movie/doctor/notes.md) + our own doctor's notes on the VPS."""
    out = ""
    for f in (f"{HERE}/movie/doctor/notes.md", OWN_DOCTOR_F):
        try: out += open(f, encoding="utf-8").read()[-2500:] + "\n"
        except Exception: pass
    return out[-4000:]


def claude_doctor_active():
    """Claude reviews daily until CLAUDE_UNTIL; after that, or if its notes have not changed for 8 days, our own doctor takes over."""
    if now().date() > CLAUDE_UNTIL: return False
    import hashlib
    try: h = hashlib.md5(open(f"{HERE}/movie/doctor/notes.md", "rb").read()).hexdigest()
    except Exception: return False
    s = st(); d = s.setdefault("doctor", {})
    if d.get("hash") != h: d.update(hash=h, since=time.time()); save(s)
    return time.time() - d.get("since", time.time()) < 8 * 86400


def own_doctor(w):
    """Weekly self-review after the film is made (auto shift when Claude stops): Gemini first, else nothing (Kaggle's own AI reviews next week's plan)."""
    if claude_doctor_active(): return
    key = (pulse.settings().get("gemini_key") or "").strip()
    try: plan = json.load(open(sorted(glob.glob(f"{outdir(w)}/day*/movie.json"))[0]))
    except Exception: return
    brief = {"title": plan.get("title_en"), "cast": [{k: c.get(k) for k in ("name", "role", "persona_en", "catchphrase_hi")} for c in plan.get("characters", [])],
             "scenes": [s.get("summary_hi", "")[:90] for s in plan.get("scenes", [])][:160], "coverage": w.get("coverage"), "minutes": w.get("minutes")}
    if not key: return
    try:
        llm = GeminiLLM(key)
        r = llm.ask_json("You are a senior Bollywood script doctor. Reply with JSON only.",
                         "Review this AI Hinglish film and give 5 short, concrete lessons for NEXT week's film (hooks, hero/heroine/villain entries, "
                         "interval twist, climax, pacing, comedy, punch lines, SEO title). Return {\"lessons\": [\"...\"]}.\n" + json.dumps(brief, ensure_ascii=False), 2000)
        ls = [str(x)[:200] for x in (r.get("lessons") or [])][:6]
        if ls:
            old = ""
            try: old = open(OWN_DOCTOR_F, encoding="utf-8").read()
            except Exception: pass
            txt = (old + f"\n# {w['id']} ({llm.model})\n" + "\n".join("- " + x for x in ls)).strip().splitlines()[-80:]
            open(OWN_DOCTOR_F, "w", encoding="utf-8").write("\n".join(txt) + "\n"); log("own doctor lessons", len(ls))
    except Exception as e: log("own doctor fail", e)


def public_info():
    """Read-only film status (no keys) for the public status page, the phone and the daily script-doctor check."""
    s = st(); w = dict(s.get("week") or {}); w.pop("plan", None)
    cast = []
    try:
        plan = json.load(open((sorted(glob.glob(f"{outdir(w)}/day*/movie.json")) + glob.glob(f"{outdir(w)}/plan_gemini.json"))[0]))
        cast = [{x: c.get(x) for x in ("name", "role", "persona_en", "catchphrase_hi")} for c in plan.get("characters", [])]
        w["title"] = w.get("title") or f"{plan.get('title_hi','')} ({plan.get('title_en','')})"
    except Exception: pass
    errs = []
    for f in sorted(glob.glob(f"{outdir(w)}/*err*/*.txt") + glob.glob(f"{outdir(w)}/day*/run_log.txt"))[-2:]:
        try: errs.append({"file": f.replace(pulse.OUT, ""), "tail": open(f, encoding="utf-8", errors="ignore").read()[-1500:]})
        except Exception: pass
    return {"enabled": s.get("enabled", False), "week": w, "cast": cast, "logs": errs,
            "history": [{k: h.get(k) for k in ("id", "title", "target_min", "coverage", "done")} for h in s.get("history", [])[-6:]]}


def _kernel_ns(cfg):
    """The screenplay code lives in movie/kernel.py; run its functions here with a scratch folder."""
    src = open(f"{HERE}/movie/kernel.py", encoding="utf-8").read().replace('W = "/kaggle/working"', 'W = "/tmp/movieplan"')
    src = src.replace("CFG = {}  # <-- filled by movie.py", "CFG = {}", 1)
    g = {"__name__": "movie_kernel"}; exec(compile(src, "movie_kernel", "exec"), g); g["CFG"].update(cfg)
    return g


def gemini_plan(w, cfg):
    key = (pulse.settings().get("gemini_key") or "").strip()
    if not key: return None
    try:
        g = _kernel_ns(cfg); llm = GeminiLLM(key); log("screenplay via Gemini", llm.model)
        # Gemini's free quota is small: it writes the cast and the scene outline (few big calls);
        # our own AI on Kaggle then writes every scene's shots and dialogue (many small calls)
        plan = g["write_plan"](llm, outline_only=True); plan["writer"] = f"gemini:{llm.model} + own AI shots"
        return plan if len(plan.get("scenes", [])) >= 30 else None
    except Exception as e:
        w["note"] = f"Gemini kahani nahi likh paya, Kaggle likhega: {e}"[:300]; log("gemini plan fail", e); return None


def cf_image(prompt, path, w=1280, h=720):
    s = pulse.settings(); acc, tok = (s.get("cf_account") or "").strip(), (s.get("cf_token") or "").strip()
    if not (acc and tok): return False
    import base64
    try:
        r = pulse.req(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell", "POST",
                      {"prompt": prompt[:2000], "steps": 6}, headers={"Authorization": "Bearer " + tok}, timeout=120)
        open(path, "wb").write(base64.b64decode(r["result"]["image"])); return True
    except Exception as e: log("cf image fail", e); return False


def poster_thumb(w, dst):
    """Key-art thumbnail from Cloudflare FLUX (free) with the Hindi title drawn by Pillow; Kaggle's frame thumbnail stays if this fails."""
    try: plan = json.load(open(glob.glob(f"{outdir(w)}/day*/movie.json")[0]))
    except Exception: return
    hero = "; ".join(c.get("look_en", "") for c in plan.get("characters", [])[:2])
    art = f"{dst}/keyart.jpg"
    if not cf_image(f"Indian blockbuster movie poster key art, {plan.get('style','')}, {hero}, dramatic cinematic lighting, epic composition, "
                    f"highly detailed, no text, no letters", art): return
    try:
        from PIL import Image, ImageDraw, ImageFont, features
        im = Image.open(art).convert("RGB")
        r = max(1280 / im.width, 720 / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1))
        x0, y0 = (im.width - 1280) // 2, (im.height - 720) // 2; im = im.crop((x0, y0, x0 + 1280, y0 + 720))
        d = ImageDraw.Draw(im, "RGBA"); d.rectangle([0, 490, 1280, 720], fill=(0, 0, 0, 150))
        eng = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
        f = ImageFont.truetype(f"{HERE}/fonts/Mukta-ExtraBold.ttf", 110, layout_engine=eng)
        t = plan.get("title_hi", ""); tw = d.textlength(t, font=f)
        d.text(((1280 - tw) / 2, 500), t, font=f, fill="white", stroke_width=6, stroke_fill="black")
        f2 = ImageFont.truetype(f"{HERE}/fonts/Mukta-ExtraBold.ttf", 44, layout_engine=eng); s2 = "FULL HINDI AI MOVIE"
        d.text(((1280 - d.textlength(s2, font=f2)) / 2, 640), s2, font=f2, fill=(255, 210, 63))
        im.save(f"{dst}/thumbnail.jpg", quality=92); log("poster thumbnail from Cloudflare")
    except Exception as e: log("poster compose fail", e)


def unfinished(s):
    """Latest past film whose shots were rendered but which never became a finished film."""
    for w in reversed(s.get("history", [])):
        if w.get("title") and w.get("coverage") and not (w.get("assemble") or {}).get("post") and any(d["state"] == "complete" for d in w.get("days", [])): return w


def rescue():
    """Join an unfinished film again from the shots still kept on Kaggle (CPU only, works while the weekly film is on hold)."""
    s = st(); w = unfinished(s)
    if not w: raise RuntimeError("adhoori film nahi mili")
    if (w.get("assemble") or {}).get("rescue"): raise RuntimeError("yeh film abhi jud rahi hai")
    slug = f"gf-movie-{w['id']}-join" + now().strftime("%d%H%M")
    push(slug, {"mode": "assemble", "week": w["id"], "release_hi": w.get("release_hi", "रविवार"), "release_en": w.get("release_en", "Sunday"), "year": w["sunday"][:4]},
         [d["slug"] for d in w["days"] if d["state"] == "complete"], gpu=False)
    w["assemble"] = {"slug": slug, "state": "pushed", "rescue": True, "at": now().isoformat(timespec="minutes")}; w.pop("note", None); save(s)
    return info()


def rescue_tick(s):
    w = next((x for x in s.get("history", []) if (x.get("assemble") or {}).get("rescue")), None)
    if not w: return
    a = w["assemble"]; a["state"] = status(a["slug"])
    if a["state"] == "complete":
        try: on_assemble_done(w); a.pop("rescue")
        except Exception as e:
            a["note"] = f"download fail: {e}"[:300]; a["dtries"] = a.get("dtries", 0) + 1; log("rescue fetch", e)
            if a["dtries"] >= 4: a.pop("rescue")
    elif a["state"] in ("error", "cancel"): join_error(w); a.pop("rescue")
    save(s)


def join_error(w):
    """Keep the end of the joining log, so the page can say why a film was not finished."""
    a = w["assemble"]; d = f"{outdir(w)}/final_err"
    try:
        fetch(a["slug"], d, r"^run_log\.txt$"); f = glob.glob(f"{d}/**/run_log.txt", recursive=True)
        a["note"] = open(f[0], encoding="utf-8", errors="ignore").read()[-300:] if f else "log nahi mila"
    except Exception as e: a["note"] = f"log nahi mila: {e}"[:300]
    log("join failed", a["slug"], a["note"])


def tick():
    s = st()
    if not creds() or pulse.reviews_only(): return  # owner 30 Dec: no own films any more
    ensure_cli()
    rescue_tick(s)
    t = now(); today = t.date().isoformat()
    w = s.get("week")
    # bench (first-time speed test); a bench that renders real shots switches the weekly movie on
    b = s.get("bench")
    if b and b.get("state") in ("pushed", "running", "queued"):
        k = status(b["slug"]); b["state"] = k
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
        if t.weekday() in RELEASE: return  # release day: the next film starts tomorrow
        if w: s["history"] = (s.get("history", []) + [w])[-20:]
        w = new_week(s); save(s)
    running = next((d for d in w["days"] if d["state"] in ("pushed", "running", "queued")), None)
    a = w.get("assemble")
    if running:
        k = status(running["slug"]); running["state"] = k
        if k == "complete":
            try: on_day_done(w, running)
            except Exception as e: running["note"] = f"download fail: {e}"[:300]; log("day fetch", e)
        elif k in ("error", "cancel"):
            try: fetch(running["slug"], f"{outdir(w)}/day{running['day']}_err", r"^(run_log\.txt|progress\.json)$")
            except Exception: pass
        save(s); return
    if a and a["state"] in ("pushed", "running", "queued"):
        k = status(a["slug"]); a["state"] = k
        if k == "complete":
            try: on_assemble_done(w); w["done"] = True
            except Exception as e: a["note"] = f"download/plan fail: {e}"[:300]; log("assemble fetch", e)
        elif k in ("error", "cancel"): join_error(w)
        save(s); return
    good = [d["slug"] for d in w["days"] if d["state"] == "complete"]
    if today < w["sunday"]:
        if any(d["date"] == today and (d["state"] == "complete" or d.get("tries", 1) >= 2) for d in w["days"]): return
        if t.hour < 2: return
        failed_today = next((d for d in w["days"] if d["date"] == today and d["state"] in ("error", "cancel")), None)
        n = len(good) + 1
        want = int(pulse.settings().get("movie_minutes") or 165)
        if not good and w.get("target_min") != want: w["target_min"] = want  # length setting changed before any shot was made
        slug = f"gf-movie-{w['id']}-d{n}" + (f"r{failed_today['tries']}" if failed_today else "")
        cfg = {"mode": "render", "day": n, "week": w["id"], "style": w["style"], "budget_min": w["budget"], "target_min": w.get("target_min", 60),
               "release_hi": w.get("release_hi", "रविवार"), "release_en": w.get("release_en", "Sunday"), "res": pulse.settings().get("movie_res", "1216x704"),
               "max_shots_day": 900, "doctor_notes": doctor_notes(),
               "days_left": (datetime.date.fromisoformat(w["sunday"]) - t.date()).days, "year": w["sunday"][:4], **seed_for(w)}
        # writer order: Gemini while the paid plan lasts (setting movie_writer="own" switches it off); our own AI on Kaggle is the fallback
        if n == 1 and not good and (pulse.settings().get("movie_writer") or "gemini") == "gemini":
            plan = gemini_plan(w, cfg)  # free Gemini writes the screenplay on the VPS; Kaggle's own LLM is the fallback
            if plan:
                cfg["plan"] = plan; w["title"] = f"{plan.get('title_hi','')} ({plan.get('title_en','')})"; w["writer"] = "gemini"; w.pop("note", None)
                os.makedirs(outdir(w), exist_ok=True); json.dump(plan, open(f"{outdir(w)}/plan_gemini.json", "w"), ensure_ascii=False)
        try:
            push(slug, cfg, good, gpu=True)
            if failed_today: failed_today.update({"slug": slug, "state": "pushed", "tries": failed_today.get("tries", 1) + 1})
            else: w["days"].append({"day": n, "date": today, "slug": slug, "state": "pushed", "tries": 1, "at": t.isoformat(timespec="minutes")})
        except Exception as e:
            w["last_error"] = str(e)[:400]; log("push fail", e)
        save(s); return
    # release day (or later): put the film together
    if not a or (a["state"] in ("error", "cancel") and a.get("tries", 1) < 2):
        if not good:
            w["done"] = True; w["last_error"] = "is hafte koi render din poora nahi hua"; save(s); return
        slug = f"gf-movie-{w['id']}-final" + (f"r{a['tries']}" if a else "")
        try:
            push(slug, {"mode": "assemble", "week": w["id"], "release_hi": w.get("release_hi", "रविवार"), "release_en": w.get("release_en", "Sunday"), "year": w["sunday"][:4],
                        "pron_hi": seed_for(w).get("pron_hi") or {}}, good, gpu=False)  # seed pronunciations for the voices
            w["assemble"] = {"slug": slug, "state": "pushed", "tries": (a or {}).get("tries", 0) + 1, "at": t.isoformat(timespec="minutes")}
        except Exception as e: w["last_error"] = str(e)[:400]; log("assemble push fail", e)
        save(s)
    elif a["state"] in ("error", "cancel"):
        w["done"] = True; save(s)


def test_ai():
    """Quick check of the helper apps (no key is ever returned)."""
    out = {}
    key = (pulse.settings().get("gemini_key") or "").strip()
    if key:
        try:
            g = GeminiLLM(key); r = g.ask_json("Reply with JSON only.", 'Return {"ok": true, "line": "ek chhoti Hinglish punch line"}', max_new=200)
            out["gemini"] = {"ok": True, "model": g.model, "models": g.models[:6], "sample": str(r.get("line", ""))[:120] if isinstance(r, dict) else str(r)[:120]}
        except Exception as e: out["gemini"] = {"ok": False, "error": str(e)[:300]}
    else: out["gemini"] = {"ok": False, "error": "key nahi hai"}
    os.makedirs(f"{pulse.OUT}/movie_test", exist_ok=True)
    ok = cf_image("cinematic Indian movie poster, hero in rain at night, neon lights, no text", f"{pulse.OUT}/movie_test/cf.jpg", 512, 512)
    s = pulse.settings()
    out["cloudflare"] = {"ok": ok, **({} if ok else {"error": "token/account ID nahi hai ya galat hai" if not (s.get("cf_token") and s.get("cf_account")) else "Cloudflare ne mana kiya (logs dekhiye)"})}
    out["kaggle"] = {"ok": bool(creds())}
    st_ = st(); st_["ai_test"] = {**out, "at": now().isoformat(timespec="minutes")}; save(st_)
    return out


RESTART = threading.Event()


def restart_week():
    """Start this week's film again with the current settings (e.g. new length). Done by the worker, never blocks the page."""
    RESTART.set(); WAKE.set()
    return {**info(), "note": "agle kuch minute mein naye setting se dobara shuru hogi"}


def _do_restart():
    s = st(); w = s.get("week")
    if w: w["done"] = True; w["note"] = "naye setting se dobara shuru"; s["history"] = (s.get("history", []) + [w])[-20:]
    s["week"] = None; save(s); RESTART.clear(); log("week restarted by owner")


def bench():
    s = st(); slug = "gf-movie-bench-" + now().strftime("%m%d%H%M")
    push(slug, {"mode": "bench", "budget_min": 60}, (), gpu=True)
    s["bench"] = {"slug": slug, "state": "pushed", "at": now().isoformat(timespec="minutes")}; save(s)
    return s["bench"]


def info():
    s = st(); w = s.get("week") or {}; u = unfinished(s)
    return {"has_key": bool(creds()), "ai_test": s.get("ai_test"), "enabled": s.get("enabled", False), "slot": slot(), "week": w, "bench": s.get("bench"),
            "unfinished": u and {"title": u["title"], "joining": bool((u.get("assemble") or {}).get("rescue")), "note": (u.get("assemble") or {}).get("note", "")},
            "history": [{k: h.get(k) for k in ("id", "title", "minutes", "target_min", "coverage", "done")} for h in s.get("history", [])[-6:]]}


def set_enabled(on):
    s = st(); s["enabled"] = bool(on); save(s); return info()


def worker():
    time.sleep(60)
    while True:
        try:
            with LOCK:
                if RESTART.is_set(): _do_restart()
                tick()
        except Exception: traceback.print_exc()
        WAKE.wait(600); WAKE.clear()


def start():
    s = st()
    if not s.get("held_20261228"):  # owner, 28 Dec 2026: weekly film on hold so the GPU can make short videos; the page button starts it again
        s["held_20261228"] = True; s["enabled"] = False; save(s); log("weekly film on hold")
    threading.Thread(target=worker, daemon=True).start()

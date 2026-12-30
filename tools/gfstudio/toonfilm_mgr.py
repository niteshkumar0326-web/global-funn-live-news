"""CreatorPulse — daily ~1 hour original Hindi cartoon movie for Global Movie Studio.

Every day (IST): the engine's own free AIs (llm.ask_json: Groq, GLOBAL FUNN AI site router, Gemini, OpenRouter) write a
new screenplay (new story, new cast, 14 sequences), a Kaggle CPU kernel renders it with toonfilm.py (no GPU quota, the
weekly film keeps the GPU), the VPS only pushes / polls / downloads, then plans the film for 13:00 IST and a Short
for 16:30 IST on the Global Movie slot. Nothing here needs Claude.
Settings (CreatorPulse settings.json): toonfilm "on"/"off", toonfilm_hour (IST hour to start writing, default 2),
toonfilm_publish ("13:00"), toonfilm_short ("16:30").
"""
import os, json, time, threading, datetime, random, re, traceback, glob, shutil
import pulse

STATE_F = "toonfilm_state.json"
LOCK = threading.RLock()
IST = pulse.IST
BRANCH = os.environ.get("REPO_BRANCH", "live-news-v2")
N_SEQ = 14
WRITING = {}

SETS = ["village", "home", "jungle", "river", "city", "school", "market", "palace", "mountain", "cave", "field", "beach", "road", "festival"]
SPECIES = ["lion", "tiger", "monkey", "elephant", "fox", "rabbit", "bear", "dog", "cat", "deer", "owl", "crocodile"]
THEMES = [
    "a jungle adventure where kids and talking animals save their forest from a greedy timber thief",
    "a village treasure hunt with an old map, riddles and a clever twist",
    "a school mystery: the trophy disappears before the annual function",
    "a magical kingdom where a kind princess and a brave village boy stop a scheming minister",
    "a monkey and a boy start a tiny food stall in the market and learn honesty",
    "two rival teams of kids and animals must work together to win a big race",
    "a lost baby elephant needs to be taken home across rivers and mountains",
    "a festival in town is in danger when all the lamps are stolen the night before",
    "a time-travel style fantasy where an old clock shows the kids the village 100 years ago",
    "an inventor grandpa's robot-like machine goes out of control (made of wood and gears, desi style)",
    "a seaside adventure to find a missing fisherman's boat with the help of a clever crab and owl",
    "a farm story: crops are disappearing every night and the kids set up a funny trap",
    "a city boy visits the village for summer holidays and learns its ways",
    "a cricket-crazy village where a girl wants to play in the big match",
    "the haunted-looking old mansion that turns out to hide a friendly secret (no real horror)",
    "a mountain trek to bring a rare healing flower for grandma",
    "the jungle's annual talent show and the shy rabbit who wants to sing",
    "a clever fox tries to cheat the whole jungle and gets outsmarted by small animals",
    "a circus comes to town and the kids discover the animals are unhappy, so they help them",
    "a magic paintbrush that brings drawings to life, and the trouble that follows",
]


def now(): return pulse.now()
def log(*a): print(now().strftime("%d %b %H:%M:%S"), "[toonfilm]", *a, flush=True)
def st(): return pulse._load(STATE_F, {})
def save(s):
    with LOCK: pulse._save(STATE_F, s)
def setting(k, d=None): return pulse.settings().get(k, d)
def enabled(s): return not pulse.reviews_only() and str(setting("toonfilm") or ("on" if s.get("enabled") else "off")).lower() in ("on", "1", "yes", "true")
def sdir(): d = f"{pulse.PD}/toonfilm"; os.makedirs(d, exist_ok=True); return d


# ---------------- writer ----------------
RULES = (
    "You write ORIGINAL family-friendly Hindi animated feature films for children and families (like a Pixar/Indian 2D cartoon movie). "
    "Every Hindi text (title, names, lines, summaries) MUST be written in DEVANAGARI script (हिंदी लिपि), for example: 'चलो दोस्तो, आज जंगल में नया कारनामा करते हैं!'. "
    "NEVER use Urdu/Arabic script, never Roman letters. Simple, natural, pure Hindi words (avoid heavy Urdu words), no English words, numbers as Hindi words. "
    "Characters, names and story must be your own invention: never use existing cartoon/movie characters, their names or catchphrases "
    "(no Chhota Bheem, Motu Patlu, Doraemon, Shinchan, Mowgli, Tom and Jerry, Mickey, etc.), no real celebrities, brands or politicians. "
    "Clean: no real violence, blood, weapons, horror, romance, smoking or bad words; fights are slapstick and funny; the villain is greedy or "
    "tricky and learns a lesson. Respect every religion and community. Every line is short (6 to 22 words) so a voice can speak it, with commas "
    "for natural pauses. Make it emotional, funny and gripping: setups and payoffs, running jokes, a midpoint twist, a big climax, a warm ending.")


ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVA = re.compile(r"[\u0900-\u097F]")


def script_ok(obj):
    """Hindi must be Devanagari: no Urdu/Arabic letters at all, and mostly Devanagari text"""
    t = json.dumps(obj, ensure_ascii=False)
    return not ARABIC.search(t) and len(DEVA.findall(t)) > 40


ORDERS = [["gemini", "groq", "site", "openrouter"], ["groq", "gemini", "site", "openrouter"], ["site", "gemini", "groq", "openrouter"], ["openrouter", "gemini", "groq", "site"]]


def _ask(sys_msg, user, max_new, tries=6):
    import llm
    last = None
    for i in range(tries):
        try:
            r = llm.ask_json(sys_msg, user, max_new, prefer=ORDERS[i % len(ORDERS)])
            if script_ok(r): return r
            last = "answer was not in Devanagari Hindi"; log("writer: not Devanagari, asking again", i + 1)
            user = user + "\n\nIMPORTANT: your last answer used the wrong script. Write ALL Hindi in DEVANAGARI (हिंदी) script only — no Urdu/Arabic letters."
        except Exception as e:
            last = e; log("writer retry", i + 1, str(e)[:200]); time.sleep(30 * (i + 1))
    raise RuntimeError(f"writer failed: {last}")


def est_seconds(beats):
    sec = 0.0
    for b in beats:
        s = str(b.get("s") or "")
        sec += (len(s.split()) / 2.6 + .4) if s else 1.6  # measured: Kokoro Hindi ~2.6 words/s
    return sec * 0.89  # first real film: estimate 59.3 min, rendered 52.9 min


def bible(day, history):
    rnd = random.Random(day)
    theme = rnd.choice(THEMES)
    animals = rnd.sample(SPECIES, 3)
    recent = "; ".join(history[-12:]) or "none"
    sysm = RULES + " Answer with JSON only."
    user = f"""Create the story bible for today's 60-minute Hindi cartoon movie.
Theme idea (you may twist it freely): {theme}.
You may use talking animals (choose from: {', '.join(animals)} or others from: {', '.join(SPECIES)}) and/or people.
Do NOT repeat these recent films: {recent}.
Return JSON:
{{"title": "catchy Hindi film title (2-5 words)", "title_en": "English title", "tagline": "one exciting Hindi line",
 "logline": "3-4 Hindi sentences that sell the story", "moral": "one Hindi sentence lesson", "thumb_text": "2-4 word Hindi hook for the thumbnail",
 "short_title": "Hindi title for a funny 50-second Short", "tags": ["8 search tags, Hindi or English"],
 "cast": [5 to 8 characters: {{"id": "lowercase latin id", "name": "Hindi name (original)", "species": "" or one of {SPECIES},
   "age": "kid|teen|adult|elder", "gender": "m|f", "role": "hero|friend|villain|elder|comic|helper",
   "look": {{"shirt": colour, "pants": colour, "hairstyle": "puff|spike|bun|bald|long|plait|short|curly", "glasses": bool, "moustache": bool,
            "beard": bool, "cap": colour or "", "turban": colour or "", "crown": bool, "cape": colour or "", "scarf": colour or ""}},
   "voice_note": "how they talk"}}],
 "outline": [exactly {N_SEQ} sequences in story order: {{"title": "Hindi chapter title", "mood": "comedy|happy|adventure|action|tense|mystery|emotional|sad|calm|festive|victory",
   "set": one of {SETS}, "tod": "day|evening|night", "wx": "none|rain|snow|fog|fireflies|leaves", "chars": [ids],
   "summary": "4-6 Hindi sentences: what happens, the jokes, the turn at the end"}}]}}
Colours: red maroon orange yellow gold green darkgreen lime teal cyan sky blue navy purple violet pink rose brown darkbrown beige cream white grey black.
Exactly one villain. Give each character a clear personality and a funny habit or catchphrase of their own."""
    b = _ask(sysm, user, 7000)
    if not isinstance(b, dict) or not b.get("cast") or len(b.get("outline") or []) < 8: raise RuntimeError("bible incomplete")
    b["outline"] = b["outline"][:N_SEQ]
    return b


BEAT_SPEC = """Each beat: {"w": speaker id or "narr", "s": "Hindi line (empty only for an action beat)", "e": expression, "a": action,
 "c": camera (optional), "f": effect (optional), "x": sound (optional), "h": prop held (optional), "to": id they act towards (optional)}
expressions: neutral happy laugh sad angry shock worry evil proud cry
actions: none walk_in walk_out run jump dance point think cry fight fall hug cheer sneak wave bow sleep shiver
cameras: wide close two medium pan zoom shake low high
effects: sparkle dust confetti speed smoke anger bulb sweat steam hearts lightning stars magic zzz question exclaim, or "burst:<1-2 Hindi words>"
sounds: whoosh boing thud pop slide ding badum sting thunder magic bonk steps door birds cheer splash drum gasp tick wind
props: samosa phone laddoo book umbrella belan map lantern key flower ball gift wand stick basket letter"""


def write_seq(b, i, prev_tail, part, want):
    q = b["outline"][i]
    ids = [c["id"] for c in b["cast"]]
    cast_txt = "; ".join(f"{c['id']}={c.get('name')} ({c.get('species') or 'human'}, {c.get('age')}, {c.get('role')}, {c.get('voice_note', '')})" for c in b["cast"])
    story = " | ".join(f"{k + 1}. {o.get('title')}: {o.get('summary')}" for k, o in enumerate(b["outline"]))
    sysm = RULES + " Answer with JSON only."
    user = f"""Film: {b.get('title')} — {b.get('logline')}
Cast ids: {cast_txt}
Full outline: {story}
Now write sequence {i + 1} of {len(b['outline'])} ("{q.get('title')}", mood {q.get('mood')}), PART {part} of 2:
{ {1: 'the first half of this sequence', 2: 'the second half, continuing exactly where part 1 stopped and ending on the sequence turn'}.get(part, 'an EXTRA scene that fits inside this sequence: more comedy, emotion or a small side-adventure with the same characters, without changing the plot') }.
Sequence summary: {q.get('summary')}
Story so far ends with: {prev_tail or 'the film opens here'}
Write {want} beats in 1 or 2 scenes. Scene settings: set one of {SETS}; tod day|evening|night; wx none|rain|snow|fog|fireflies|leaves (default {q.get('set')}, {q.get('tod')}, {q.get('wx', 'none')}).
Use only these speaker ids: {ids} (and "narr" rarely, for a short narrator line). Mostly dialogue, lively back-and-forth, jokes, emotions,
and an action beat now and then (fight, run, jump, dance, fall, hug...). Max 5 characters per scene.
{BEAT_SPEC}
Return JSON: {{"scenes": [{{"set": "...", "tod": "...", "wx": "...", "cast": [ids on stage], "beats": [...]}}]}}"""
    r = _ask(sysm, user, 7500)
    sc = r.get("scenes") if isinstance(r, dict) else None
    if not sc: raise RuntimeError(f"sequence {i + 1} part {part}: no scenes")
    return sc


def write_script(day):
    s = st(); hist = s.get("titles", [])
    t0 = time.time()
    b = bible(day, hist)
    log("bible:", b.get("title"), "|", b.get("title_en"), "|", len(b["cast"]), "characters |", len(b["outline"]), "sequences")
    seqs = []; tail = ""
    for i, q in enumerate(b["outline"]):
        scenes = []
        for part in (1, 2):
            want = 27
            try: part_sc = write_seq(b, i, tail, part, want)
            except Exception as e:
                log("sequence", i + 1, "part", part, "failed:", str(e)[:150]); continue
            scenes += part_sc
            last = [x for sc in part_sc for x in (sc.get("beats") or []) if isinstance(x, dict)][-6:]
            tail = " ".join(f"{x.get('w')}: {x.get('s')}" for x in last)[:900]
            time.sleep(6)
        beats = [x for sc in scenes for x in (sc.get("beats") or []) if isinstance(x, dict)]
        if not beats: continue
        sec = est_seconds(beats)
        seqs.append({"title": q.get("title"), "mood": q.get("mood"), "set": q.get("set"), "tod": q.get("tod"), "wx": q.get("wx"), "scenes": scenes})
        log(f"sequence {i + 1}: {q.get('title')} — {len(beats)} beats, ~{sec / 60:.1f} min")
    if len(seqs) < 10: raise RuntimeError(f"only {len(seqs)} sequences written")
    qsec = lambda q: est_seconds([x for sc in q["scenes"] for x in sc.get("beats", []) if isinstance(x, dict)])
    total = sum(qsec(q) for q in seqs) / 60; extra = 0
    while total < 58 and extra < 16:  # too short for a 1 hour film: add scenes to the shortest sequences
        k = min(range(len(seqs)), key=lambda j: qsec(seqs[j])); qi = next(j for j, o in enumerate(b["outline"]) if o.get("title") == seqs[k]["title"])
        extra += 1
        try: add = write_seq(b, qi, "", 3, 24)
        except Exception as e: log("extra scene failed", str(e)[:150]); continue
        seqs[k]["scenes"] = seqs[k]["scenes"][:-1] + add + seqs[k]["scenes"][-1:]
        total = sum(qsec(q) for q in seqs) / 60; log(f"extra scene for sequence {qi + 1}: total ~{total:.1f} min"); time.sleep(6)
    script = {k: b.get(k) for k in ("title", "title_en", "tagline", "logline", "moral", "thumb_text", "short_title", "tags", "cast")}
    script.update(sequences=seqs, seed=int(day.replace("-", "")), written_min=round((time.time() - t0) / 60, 1), est_minutes=round(total + 1.5, 1))
    log(f"script ready: {script['title']} ~{script['est_minutes']} min, written in {script['written_min']} min")
    return script


# ---------------- daily cycle ----------------
def _writer(day):
    s = st(); d = s.setdefault("days", {}).setdefault(day, {})
    try:
        sc = write_script(day)
        p = f"{sdir()}/{day}.json"; json.dump(sc, open(p, "w", encoding="utf-8"), ensure_ascii=False)
        s = st(); d = s["days"][day]; d.update(state="written", title=sc.get("title"), est_minutes=sc.get("est_minutes"))
        s["titles"] = (s.get("titles", []) + [f"{sc.get('title')} ({sc.get('title_en')})"])[-40:]
        save(s)
    except Exception as e:
        log("write failed", e); traceback.print_exc()
        s = st(); d = s["days"][day]; d.update(state="write_error", error=str(e)[:300], tries=d.get("tries", 0) + 1); save(s)
    finally:
        WRITING.pop(day, None)


def plan_posts(day, d):
    import movie
    out = f"{pulse.OUT}/toonfilm-{day}"
    m = json.load(open(f"{out}/meta.json", encoding="utf-8"))
    hh, mm = [int(x) for x in str(setting("toonfilm_publish") or "13:00").split(":")]
    t = datetime.datetime.fromisoformat(day).replace(hour=hh, minute=mm, tzinfo=IST)
    t = max(t, now() + datetime.timedelta(minutes=20))
    slot = movie.slot(); posts = []
    p = pulse.add_post({"slot": slot, "kind": "long", "src": f"toonfilm-{day}/video.mp4", "thumb": f"toonfilm-{day}/thumbnail.jpg",
                        "title": m["title"], "desc": m["desc"], "tags": m["tags"], "publish_at": t.isoformat(timespec="minutes"), "ai": True})
    posts.append(p["id"])
    if os.path.exists(f"{out}/short.mp4"):
        sh, sm = [int(x) for x in str(setting("toonfilm_short") or "16:30").split(":")]
        ts = max(t.replace(hour=sh, minute=sm), t + datetime.timedelta(hours=2))
        p2 = pulse.add_post({"slot": slot, "kind": "short", "src": f"toonfilm-{day}/short.mp4", "title": m["short_title"], "desc": m["short_desc"],
                             "tags": m["tags"][:10], "publish_at": ts.isoformat(timespec="minutes"), "ai": True})
        posts.append(p2["id"])
    d.update(state="planned", posts=posts, minutes=m.get("minutes"), publish_at=t.isoformat(timespec="minutes"))
    log("planned", m["title"], m.get("minutes"), "min at", t.strftime("%d %b %H:%M"))


FINAL = ("planned", "failed")


def tick():
    import movie
    s = st()
    if not enabled(s) or not movie.creds(): return
    movie.ensure_cli()
    t = now(); today = t.date().isoformat(); days = s.setdefault("days", {})
    for k in sorted(days)[:-20]: days.pop(k, None)
    if s.get("run_now"):  # asked for now: an evening request makes tomorrow's film (published at 13:00 tomorrow)
        day = today if t.hour < 13 else (t.date() + datetime.timedelta(days=1)).isoformat()
        s.pop("run_now", None)
        if day not in days: days[day] = {"state": "writing", "at": t.isoformat(timespec="minutes"), "tries": 0}
        save(s)
    elif today not in days and t.hour >= int(setting("toonfilm_hour") or 2):
        days[today] = {"state": "writing", "at": t.isoformat(timespec="minutes"), "tries": 0}; save(s)
    for day in sorted(days):
        if days[day].get("state") not in FINAL: step(s, day, days[day])


def step(s, day, d):
    import movie
    t = now()
    sp = f"{sdir()}/{day}.json"
    if d["state"] not in ("writing", "write_error") and os.path.exists(sp):
        try: good = script_ok(json.load(open(sp, encoding="utf-8")))
        except Exception: good = False
        if not good:
            log("script", day, "is not in Devanagari Hindi: writing it again")
            os.replace(sp, sp + ".bad"); d.clear(); d.update(state="writing", tries=0, at=t.isoformat(timespec="minutes")); save(s)
    if d["state"] in ("writing", "write_error"):
        if d["state"] == "write_error" and d.get("tries", 0) >= 3: d["state"] = "failed"; save(s); return
        if day not in WRITING:
            d["state"] = "writing"; save(s)
            th = threading.Thread(target=_writer, args=(day,), daemon=True); WRITING[day] = th; th.start(); log("writing", day)
        return
    if d["state"] in ("written", "render_error"):
        if d["state"] == "render_error" and d.get("rtries", 0) >= 2: d["state"] = "failed"; save(s); return
        script = json.load(open(f"{sdir()}/{day}.json", encoding="utf-8"))
        slug = f"gf-toonfilm-{day.replace('-', '')}-{t.strftime('%H%M')}"  # a fresh kernel for every attempt
        try:
            movie.push(slug, {"script": script, "branch": BRANCH, "scale": str(setting("toonfilm_scale") or "1.5")}, gpu=False, kernel="toonfilm/kernel.py")
            d.update(state="pushed", slug=slug, pushed=t.isoformat(timespec="minutes"))
        except Exception as e:
            d["push_error"] = str(e)[:300]; log("push fail", e)
        save(s); return
    if d["state"] in ("pushed", "running", "queued"):
        k = movie.status(d["slug"])
        if k in ("running", "queued"): d["state"] = k
        if k == "complete":
            out = f"{pulse.OUT}/toonfilm-{day}"
            try:
                movie.fetch(d["slug"], out, r"^(video\.mp4|short\.mp4|thumbnail\.jpg|meta\.json|progress\.json|run_log\.txt)$")
                for f in glob.glob(f"{out}/**/*", recursive=True):  # older CLIs keep the kernel's folder layout
                    if os.path.isfile(f) and os.path.dirname(f) != out: shutil.move(f, f"{out}/{os.path.basename(f)}")
                plan_posts(day, d)
            except Exception as e:
                d.update(state="render_error", error=f"download/plan: {e}"[:300], rtries=d.get("rtries", 0) + 1); log("fetch/plan fail", e)
        elif k in ("error", "cancel"):
            try:
                movie.fetch(d["slug"], f"{pulse.OUT}/toonfilm-{day}_err", r"^(run_log\.txt|progress\.json)$")
                lg = open(f"{pulse.OUT}/toonfilm-{day}_err/run_log.txt", encoding="utf-8", errors="ignore").read()[-600:]
                log("kernel log tail:", lg.replace("\n", " | "))
            except Exception: pass
            d.update(state="render_error", rtries=d.get("rtries", 0) + 1); log("kernel", k, d["slug"])
        save(s)


def info():
    s = st()
    return {"enabled": enabled(s), "days": dict(sorted(s.get("days", {}).items())[-7:]), "recent_titles": s.get("titles", [])[-7:]}


def run_now():
    s = st(); s["run_now"] = True; save(s); return info()


def worker():
    time.sleep(90)
    while True:
        try:
            with LOCK: tick()
        except Exception: traceback.print_exc()
        time.sleep(300)


def start():
    s = st()
    if "enabled" not in s:  # first start: switched on, and the first film is made straight away (end-to-end test)
        s["enabled"] = True; s["run_now"] = True; save(s); log("first start: making the first film now")
    threading.Thread(target=worker, daemon=True).start()

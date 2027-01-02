"""GLOBAL FUNN Video Studio runner (VPS, free, no AI keys).
- Topic bank: /app/topics/t_*.py (long video) with META; META['reel'] names the Short module.
- Makes long video + Short + thumbnail + meta.json into /data/out/<topic_id>/.
- Daily auto: at AUTO_HOUR (IST) makes the next topic not yet made.
- HTTP API on PORT (default 8090), CORS open for the GLOBAL FUNN AI app:
    GET  /api/status            topics, queue, finished videos
    POST /api/make {"id": ..., "pin": ...}   queue a topic (pin = STUDIO_PIN env, if set)
    GET  /out/<id>/<file>       download files
"""
import os, sys, json, time, glob, shutil, threading, subprocess, importlib, datetime, traceback
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import re, zlib, urllib.parse, hmac, html, http.client, http.cookies
RESEARCH = os.environ.get("RESEARCH_HOST", "research:8080")
import pulse

APP = os.environ.get("GF_APP", "/app"); TOP = os.environ.get("GF_TOPICS", APP + "/topics")
DATA = os.environ.get("GF_DATA", "/data"); OUT = DATA + "/out"; WORK = DATA + "/work"
PORT = int(os.environ.get("PORT", "8090")); PIN = os.environ.get("STUDIO_PIN", "").strip()
AUTO_HOUR = int(os.environ.get("AUTO_HOUR", "21")); NICE = os.environ.get("NICE", "10")
BGM = dict(x.split(":") for x in os.environ.get("BGM_PRESETS", "gf:focus,gc:comedy,jb:bhakti,jc:comedy").split(",") if ":" in x)
BGM_MIN = os.environ.get("BGM_MINUTES", "30"); KEEP_DAYS = int(os.environ.get("KEEP_DAYS", "21"))
os.environ.update(GF_OUT=WORK + "/render", GF_WORK=WORK, GF_MODELS=DATA + "/models")
for d in (OUT, WORK + "/render"): os.makedirs(d, exist_ok=True)
sys.path.insert(0, APP); sys.path.insert(0, TOP)
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
LOCK = threading.Lock(); STATE_F = DATA + "/studio_state.json"


def uuid_hex():
    import uuid
    return uuid.uuid4().hex[:12]


def now(): return datetime.datetime.now(IST)
def log(*a): print(now().strftime("%d %b %H:%M:%S"), *a, flush=True)


import collections
LOGS = collections.deque(maxlen=600)  # last engine log lines for the Control Center (no secrets are logged)


class _Tee:
    def __init__(self, s): self.s = s; self.buf = ""
    def write(self, x):
        self.s.write(x); self.buf += x
        while "\n" in self.buf:
            ln, self.buf = self.buf.split("\n", 1)
            if ln.strip(): LOGS.append(ln[:400])
        return len(x)
    def flush(self): self.s.flush()
    def __getattr__(self, k): return getattr(self.s, k)


def load_state():
    try: return json.load(open(STATE_F))
    except Exception: return {"queue": [], "running": None, "last_auto": "", "errors": {}}


def save_state(s):
    tmp = STATE_F + ".tmp"; json.dump(s, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, STATE_F)


STATE = load_state(); STATE["running"] = None
if STATE.get("running_spec"):  # a render cut off by a restart goes back to the queue (GitHub or this server picks it up again)
    _rs = STATE.pop("running_spec")
    STATE.setdefault("remote", {})[_rs["job"]] = {"spec": _rs["spec"], "status": "waiting", "t": time.time() - 3600, "tries": 0}


def topics():
    out = []
    for f in sorted(glob.glob(TOP + "/t_*.py")):
        name = os.path.basename(f)[:-3]
        try:
            m = importlib.import_module(name); importlib.reload(m)
            meta = dict(m.META); meta["module"] = name; meta.setdefault("id", name[2:]); out.append(meta)
        except Exception as e:
            log("topic load fail", name, e)
    return out


def made(tid): return os.path.exists(f"{OUT}/{tid}/meta.json")


def run(cmd, tag):
    log("RUN", tag, " ".join(cmd[-2:]))
    p = subprocess.run(["nice", "-n", NICE] + cmd, cwd=APP, capture_output=True, text=True, timeout=3 * 3600)
    if p.returncode != 0:
        raise RuntimeError(f"{tag} failed: {(p.stderr or p.stdout)[-600:]}")
    for l in p.stdout.splitlines():
        if l.startswith("film"): log(l[:200])  # how the film engine did, or why the old renderer took over
    return p.stdout


def cine(out):
    """finishing pass (loudness only, the picture is not touched) on a finished output folder"""
    if os.environ.get("CINE", "1") != "1": return
    try:
        if json.load(open(f"{out}/meta.json", encoding="utf-8")).get("film"): return  # film.py already did camera, grade and sound; a second pass would only soften it
    except (OSError, ValueError): pass
    try: run([sys.executable, "cine.py", out], "cine " + os.path.basename(out))
    except Exception as e: log("cine skipped", e)


def make(meta, post=True):
    tid, mod = meta["id"], meta["module"]; reel = meta.get("reel")
    m = importlib.import_module(mod)
    run([sys.executable, "tts.py", mod], "tts long")
    run([sys.executable, meta.get("engine", "phone_ui") + ".py", mod], "render long")
    files = {"video": f"{m.OUTNAME}.mp4"}
    if reel:
        r = importlib.import_module(reel)
        run([sys.executable, "tts.py", reel], "tts short")
        run([sys.executable, meta.get("reel_engine", "phone_ui") + ".py", reel], "render short")
        files["short"] = f"{r.OUTNAME}.mp4"
    dst = f"{OUT}/{tid}"; os.makedirs(dst, exist_ok=True)
    run([sys.executable, "thumb.py", mod, dst + "/thumbnail.jpg"], "thumb")
    for k, fn in files.items():
        shutil.move(f"{WORK}/render/{fn}", f"{dst}/{k}.mp4")
    info = {k: meta.get(k, "") for k in ("id", "title", "desc", "tags", "short_title", "short_desc", "short_tags", "topic")}
    info.update(files={k: f"{k}.mp4" for k in files} | {"thumb": "thumbnail.jpg"}, made_at=now().isoformat(timespec="minutes"),
                note="AI voice: YouTube par 'Altered or synthetic content' = Yes chunein.")
    json.dump(info, open(dst + "/meta.json", "w"), ensure_ascii=False, indent=1)
    cine(dst)
    for d in glob.glob(f"{WORK}/{m.OUTNAME}*") + (glob.glob(f"{WORK}/{r.OUTNAME}*") if reel else []):
        shutil.rmtree(d, ignore_errors=True)
    log("DONE", tid)
    if post: post_job({"type": "topic", "meta": meta}, tid)
    return tid


def make_bgm(job, post=True):
    parts = job.split(":"); slot, day = parts[1], parts[2]; k = parts[3] if len(parts) > 3 else "0"
    pre = parts[4] if len(parts) > 4 else BGM.get(slot, "bhakti")
    out = f"{OUT}/bgm-{slot}-{day}-{k}"; seed = abs(hash((slot, day, k))) % (1 << 30)
    run([sys.executable, "bgm.py", pre, out, str(seed), BGM_MIN], "bgm " + slot)
    cine(out)
    if post: post_job({"type": "bgm", "slot": slot}, os.path.basename(out))
    return os.path.basename(out)


def sync_content():
    """pull new episode/series scripts written after deploy (content only; code needs a restart)"""
    try:
        subprocess.run(["git", "-C", "/tmp/repo", "pull", "-q", "--depth", "1"], timeout=120, check=True)
        for d in ("episodes", "series", "topics"):  # topics too: new gadget videos written daily
            src = f"/tmp/repo/tools/gfstudio/{d}"
            if os.path.isdir(src): shutil.copytree(src, f"{APP}/{d}", dirs_exist_ok=True)
        log("content synced")
    except Exception as e: log("sync fail", e)


SERIES_ORDER = ["ramayan", "mandir", "gita", "rahasya"]  # rahasya = long photoreal itihas/rahasya documentary


# GLOBAL FUNN Bhakti's own story series (written daily, never shared with Julie's channel)
FILMI_ORDER = ["filmi"]  # Global Movie's daily research video between the weekly films
KAHANI_ORDER = ["kahani", "tirth", "itihas"]  # bhakti story + tirth corridor/vikas research explainer, one each a day


def next_series(order=None, turn="katha_turn"):
    order = order or SERIES_ORDER
    used = set(STATE.setdefault("katha_used", {}).values())
    k = STATE.get(turn, 0)
    for i in range(len(order)):
        name = order[(k + i) % len(order)]
        for f in sorted(glob.glob(f"{APP}/series/{name}_*.py")):
            if os.path.basename(f) not in used:
                STATE[turn] = (k + i + 1) % len(order); return f
    return None


TOON_SERIES = ["ep", "pp"]  # ep = Golu-Tinku, pp = Pappu-Pinki (husband-wife comedy); they take turns


def next_episode():
    used = set(STATE.setdefault("toon_used", {}).values())
    k = STATE.get("toon_turn", 0)
    for i in range(len(TOON_SERIES)):
        pre = TOON_SERIES[(k + i) % len(TOON_SERIES)]
        for f in sorted(glob.glob(f"{APP}/episodes/{pre}[0-9]*.py")):
            if os.path.basename(f) not in used:
                STATE["toon_turn"] = (k + i + 1) % len(TOON_SERIES); return f
    return None


def resolve_show(job):
    """decide what a show job will render (uses this server's state: which episodes are already used)"""
    _, slot, day, k, kind = job.split(":")
    c = next((x for x in pulse.slots() if x["slot"] == slot), None)
    if not c: raise RuntimeError("channel nahi mila " + slot)
    spec = {"type": "show", "job": job, "slot": slot, "day": day, "k": k, "kind": kind, "name": c["name"], "ep": None}
    if kind == "katha":
        ep = next_series()
        if not ep: log("katha: koi naya episode nahi — mantra jaap banega"); spec["kind"] = "bhakti"
        else: spec["ep"] = os.path.basename(ep)
    elif kind == "kahani":
        ep = next_series(KAHANI_ORDER, "kahani_turn")
        if not ep: log("kahani: naya episode nahi"); return None
        spec["kind"] = "katha"; spec["ep"] = os.path.basename(ep)
    elif kind in ("rahasya", "itihas", "tirth"):  # one specific series (manual "make now" jobs)
        ep = next_series([kind], kind + "_turn")
        if not ep: log(kind + ": naya episode nahi"); return None
        spec["kind"] = "katha"; spec["ep"] = os.path.basename(ep)
    elif kind == "filmi":
        ep = next_series(FILMI_ORDER, "filmi_turn")
        if not ep: log("filmi: naya episode nahi"); return None
        spec["kind"] = "katha"; spec["ep"] = os.path.basename(ep)
    elif kind == "toon":
        ep = next_episode()
        if not ep: log("toon: naya episode nahi bacha — episodes/ mein kahani jodiye"); return None
        spec["ep"] = os.path.basename(ep)
    return spec


def render_show(spec):
    """render a resolved show job; touches no server state, so it runs the same here or on a GitHub runner"""
    slot, day, k, kind = spec["slot"], spec["day"], spec["k"], spec["kind"]
    out = f"{OUT}/show-{slot}-{day}-{k}"
    if kind == "katha":
        run([sys.executable, "katha.py", f"{APP}/series/{spec['ep']}", out, spec["name"]], "katha " + slot)
    elif kind == "toon":
        run([sys.executable, "toon.py", f"{APP}/episodes/{spec['ep']}", out, spec["name"]], "toon " + slot)
    else:
        import images; dn, seed = images.show_numbers(spec)
        run([sys.executable, "show.py", kind, out, str(seed), str(dn), spec["name"]], "show " + slot)
    cine(out)
    return os.path.basename(out)


def make_show(job):
    spec = resolve_show(job)
    if spec: post_job(spec, render_show(spec))


FC_DIR = DATA + "/pulse/funncut"; FC_TASKS = {}


def resolve(job):
    if job.startswith("fc:"):  # FunnCut 16 Ultra project from the browser editor
        fid = job[3:]
        d = json.load(open(f"{FC_DIR}/{fid}.json", encoding="utf-8"))
        import funncut
        if funncut.is_roman(d["project"]):  # Hindi in English letters: the voice would read nonsense
            if not funncut.devanagari(d["project"]): raise RuntimeError("script English letters mein hai, Hindi lipi mein nahi badli: " + fid)
            json.dump(d, open(f"{FC_DIR}/{fid}.json", "w", encoding="utf-8"), ensure_ascii=False); log("script rewritten in Devanagari", fid)
        return {"type": "funncut", "job": job, "id": fid, "project": d["project"], "slots": d.get("slots") or ["gf"], "hold": d.get("hold")}
    if job.startswith("bgm:"): return {"type": "bgm", "job": job, "slot": job.split(":")[1]}
    if job.startswith("show:"): return resolve_show(job)
    meta = next((t for t in topics() if t["id"] == job), None)
    return {"type": "topic", "job": job, "meta": meta} if meta else None


FC_EXTRA = DATA + "/pulse/funncut_topics_extra.md"  # topics the engine writes itself when the list runs low


# The newer channels (owner 28 Dec): one FunnCut long video + its Short a day each. Matched by CreatorPulse channel name.
# wiki = the topic needs a Wikipedia source, so facts are researched and never invented.
NEW_KINDS = {
    "techai": {"name": "global funn tech ai", "voice": "male", "mins": 5, "style": "tech", "wiki": True,
               "about": "GLOBAL FUNN Tech AI: how AI, robots and future technology work, explained simply for Indians (evergreen explainers, no phone reviews or scam videos: those are on the GLOBAL FUNN channel)",
               "rules": "Explain with everyday Indian examples. No invented launches, prices, dates or benchmarks. No real people's faces, brand logos or product lookalikes in the art."},
    "gaming": {"name": "global gaming", "voice": "male", "mins": 5, "style": "cinematic", "wiki": True,
               "about": "Global Gaming: true stories, history, records and design secrets of famous video games and esports (Minecraft, Free Fire, GTA, PUBG/BGMI and classics)",
               "rules": "This is a story/explainer, not gameplay: never claim to show gameplay, leaks, hacks, free diamonds or unreleased features, and do not encourage betting or real-money gaming. Art must be ORIGINAL generic gaming scenes (gamer's room, controllers, arcade, generic blocky or battle landscapes): no game characters, logos or screenshots, and do not name a game in the art prompt."},
    "kitchen": {"name": "julie kitchen", "voice": "female", "mins": 4, "style": "cinematic", "wiki": False,
                "about": "julie kitchen: well-known Indian home recipes and kitchen tips (vegetarian), one dish or one tip set per video",
                "rules": "Write a correct, standard home recipe: the 'card' scene lists the ingredients with quantities for 4 people, then steps in order with flame level and time, then 2-3 common mistakes. Food-safe steps only (cook fully, careful with hot oil and pressure cookers). No health or cure claims. Do not claim that Julie cooked or tasted it on camera. Art: photoreal close-up food photography, Indian kitchen, hands only, no faces."},
    "health": {"name": "julie health", "voice": "female", "mins": 4, "style": "cinematic", "wiki": True,
               "about": "julie health: everyday wellness habits only (sleep, walking, water, fibre, hygiene, stretching, stress, millets). NEVER diseases, medicines, supplements, weight-loss, fasting, pregnancy, children's illness or home cures; the wiki article must be about the habit itself",
               "rules": "General wellness education only. Never diagnose, never promise a cure or prevention, never name medicines, supplements, doses, calorie targets or weight-loss results, never tell anyone to stop a treatment. No fear hooks. One scene must say in Hindi that this is general information and that anyone who is ill, pregnant or on medicine should ask a doctor first. Art: photoreal calm lifestyle scenes, no medical procedures.",
               "note": "यह वीडियो सामान्य जानकारी के लिए है, डॉक्टर की सलाह का विकल्प नहीं। कोई बीमारी, दवा या गर्भावस्था हो तो पहले डॉक्टर से पूछें।"},
    "lifestyle": {"name": "julie lifestyle", "voice": "female", "mins": 4, "style": "cinematic", "wiki": False,
                  "about": "julie lifestyle: home organisation, wardrobe and saree styling ideas, budget home decor, morning routines and time-saving hacks for Indian homes",
                  "rules": "Practical, budget-friendly tips that are safe at home (never mix cleaning chemicals). Not a personal vlog: do not invent events from Julie's life. No body-shaming, fairness or weight talk, no brand names. Art: photoreal bright Indian home interiors and fabrics, no recognisable faces."},
    "travel": {"name": "julie travel", "voice": "female", "mins": 5, "style": "cinematic", "wiki": True,
               "about": "julie travel: Indian destinations (sometimes a budget foreign one): what to see, history, culture, best season (not temples or tirth: those are on the bhakti channels)",
               "rules": "A travel guide, not a vlog: never claim that Julie visited. No invented prices, timings, hotels or distances; say that timings and prices change and should be checked before going. Art: photoreal landscape and landmark scenes, no recognisable faces."},
}


# Music on the newer channels (owner 29 Dec): one BGM and its Short a day, only on these two, after the YouTube strike ends (4 Jan 2027).
# Owner 30 Dec (channels put in order, music off where it is not the topic): off, until the setting new_music says "on".
NEW_MUSIC = {"global funn tech ai": "focus", "global gaming": "gaming"}


def new_channel_music(name, today):
    st = pulse.settings()
    if str(st.get("new_music") or "off").lower() != "on" or today < str(st.get("new_music_from") or "2027-01-05"): return ""
    return NEW_MUSIC.get(name.strip().lower(), "")


# GLOBAL FUNN product and safety videos (owner 30 Dec: more phone comparisons, budget phones, phone safety). They are written
# from today's web pages, not from the AI's memory, and never pretend that we held the phone.
GF_RULES = ("We have NOT bought, unboxed, held or tested any product: never say or suggest unboxing, hands-on, 'हमने टेस्ट किया', 'हमने इस्तेमाल किया' or 'live test', not in the title, thumbnail or description. "
            "Say openly that it is a comparison from published specs and prices. Every spec, price and date must be in the source facts; when sources disagree or a value is missing, say so or leave it out. "
            "Say that prices change and should be checked before buying. Say clearly who each phone suits and one weak point of each. No brand is paid for. "
            "For safety topics give official steps only (1930, cybercrime.gov.in, Sanchar Saathi) when the sources name them. No brand logos or real people in the art.")


def fc_line(kind, mins, style, t):
    """one topic-list line; a comedy topic's trailing [cast] becomes its style (comedy-school, comedy-family...)"""
    m = re.search(r"\[(\w+)\]\s*$", t)
    if kind == "comedy" and m: style, t = f"{style}-{m.group(1)}", t[:m.start()].strip()
    return f"{kind} | {mins} | {style} | {t}\n"


def fc_refill(kind):
    """the AI researches new topics for a channel kind (original ideas, evergreen, no copying)"""
    import movie
    key = (pulse.settings().get("gemini_key") or "").strip()
    if not key: return
    have = [t["topic"] for t in fc_topics()]
    if kind in NEW_KINDS: about = {kind: NEW_KINDS[kind]["about"] + ("; each topic MUST end with ' || wiki:<exact English Wikipedia article title>'" if NEW_KINDS[kind]["wiki"] else "")}[kind]
    else: about = {"gf": "GLOBAL FUNN (India). What viewers watch most here: phone A vs phone B comparisons, best phones under a price (10k, 15k, 20k, 30k), and phone safety (settings, UPI and call scams). Give 3 comparisons of phones on sale in India now, 3 budget guides and 2 safety topics. Never the words unboxing, hands-on or test",
             "bhakti": "Indian temples, tirth, pilgrimages and their history, legends and traditions (research documentaries, respectful, beliefs marked as beliefs)",
             "movie": "how films are made, cinema history, film craft (VFX, music, editing, acting) — no gossip, no unverifiable box office numbers",
             "ajab": "true, well-documented, surprising real events (science, animals, governments, engineering, history) told as Hindi stickman documentaries; each topic MUST end with ' || wiki:<exact English Wikipedia article title>'",
             "comedy": "viral, clean, ultra-relatable Indian middle-class animated sitcom sketches (Make Joke Of / RG Bucket List energy, 100% original): desi family (Pappu, Mummy, Papa, Dadi), pati-patni (Raju and Pinky), school/college (Masterji and Golu), village/train/auto (Chacha Champak and Bhatija Bunty), office/gym (Boss Khanna and Sharmaji); focus on Indian weddings, Wi-Fi, UPI, online delivery, bijli bill, train berth, exam results, neighbours; end each topic with ' [cast]' where cast is one of family, patipatni, school, village, office"}[kind]
    import llm
    d = llm.ask_json("You plan YouTube videos for Indian viewers. Return ONLY JSON.",
                   f"Channel: {about}\nAlready done (do not repeat): {have[-60:]}\nGive 8 NEW video topics in Hinglish (Roman Hindi), each a curiosity-driven title. "
                   'JSON: {"topics": ["..."]}', max_new=1500)
    def clean(x):
        x = str(x); w = ""
        if "wiki:" in x: x, w = x.split("wiki:", 1); x = x.rstrip(" |"); w = " || wiki:" + w.strip().replace("|", "")[:90]
        return x.replace("|", "-").strip()[:140] + w
    new = [clean(x) for x in (d.get("topics") if isinstance(d, dict) else d) or [] if str(x).strip()]
    if kind == "ajab" or NEW_KINDS.get(kind, {}).get("wiki"): new = [t for t in new if "|| wiki:" in t]  # a true story needs its source
    mins, style = {"gf": (4, "tech"), "bhakti": (12, "bhakti"), "movie": (6, "cinematic"), "comedy": (5, "comedy"), "ajab": (9, "stickman"),
                   **{k: (v["mins"], v["style"]) for k, v in NEW_KINDS.items()}}[kind]
    with open(FC_EXTRA, "a", encoding="utf-8") as fh:
        for t in new: fh.write(fc_line(kind, mins, style, t))
    log("funncut topics refilled", kind, len(new))


def fc_topics():
    out = []
    lines = list(open(f"{APP}/series/funncut_topics.md", encoding="utf-8"))
    if os.path.exists(FC_EXTRA): lines += list(open(FC_EXTRA, encoding="utf-8"))
    for ln in lines:
        if ln.startswith("#") or ln.count("|") < 3: continue
        ch, mins, style, topic = [x.strip() for x in ln.split("|", 3)]
        wiki = ""
        if "|| wiki:" in topic: topic, wiki = [x.strip() for x in topic.split("|| wiki:", 1)]
        out.append({"ch": ch, "mins": float(mins or 4), "style": style, "topic": topic, "wiki": wiki, "id": zlib.crc32(topic.encode()).to_bytes(4, "big").hex()})
    return out


def fc_slot(hint):
    """channel hint from the topic list -> real CreatorPulse slot(s)"""
    sl = pulse.slots(); nm = lambda c: (c.get("name", "") + " " + c.get("niche", "")).lower()
    if hint in NEW_KINDS: return [c["slot"] for c in sl if c.get("name", "").strip().lower() == NEW_KINDS[hint]["name"] and pulse.token(c["slot"])][:1]
    if hint == "gf": return [c["slot"] for c in sl if c["slot"] == "gf"][:1] or ["gf"]
    if hint == "bhakti":
        b = [c for c in sl if "bhakti" in nm(c) and "julie" not in nm(c)] or [c for c in sl if "bhakti" in nm(c)]
        return [b[0]["slot"]] if b else []
    if hint == "comedy":
        j = [c for c in sl if "comedy" in nm(c) and "julie" in nm(c)] or [c for c in sl if c["slot"] == "jc"]
        return [j[0]["slot"]] if j else []
    if hint == "ajab":  # Ajab Duniya stickman documentaries: not on GLOBAL FUNN (tech only); wait until ajab_slot names a channel
        want = (pulse.settings().get("ajab_slot") or "").strip()
        return [c["slot"] for c in sl if c["slot"] == want and want != "gf"][:1]
    if hint == "movie":
        m = [c for c in sl if "movie" in nm(c)]
        return [m[0]["slot"]] if m else []
    return [hint] if any(c["slot"] == hint for c in sl) else []


MORE_HOURS = sorted(int(h) for h in os.environ.get("MORE_HOURS", "0,4").split(",") if h.strip())  # owner 29 Dec: 3 long + 3 Shorts a day on the newer channels; at night, because GitHub really wakes the render worker about 1-4 and 6-9 IST


def more_for_new_channels(today, t=None):
    """extra daily batches for the newer channels only (one more long video + its Short each): one per hour in MORE_HOURS,
    and the evening batch makes the third. At most one batch starts per call, so late ones do not pile onto the AI quota.
    Setting fc_new_second = off stops them."""
    t = t or now()
    if STATE.get("fc_more_day") == today: return  # the single batch of the first version already ran today
    ran = STATE.get("fc_more") or {}
    ran = ran if ran.get("day") == today else {"day": today, "hours": [], "at": 0}
    due = [h for h in MORE_HOURS if h <= t.hour < 23 and h not in ran["hours"]]
    if not due or t.timestamp() - ran["at"] < 3 * 3600: return
    if str(pulse.settings().get("fc_new_second") or "on").lower() in ("0", "off", "no"): return
    STATE["fc_more"] = {"day": today, "hours": ran["hours"] + due[:1], "at": t.timestamp()}; save_state(STATE)
    fc_autopilot(today, only_new=True); log("extra batch for the newer channels started", due[0])


def fill_new_channels(today, t=None):
    """strictly 3 + 3 (owner 31 Dec 2026): a newer channel that got fewer than three new videos in the last 24 hours (the AI could not
    write one, or no source was found) and has none waiting gets another one. Looks every two hours, 6-19 IST."""
    t = t or now()
    if not 6 <= t.hour < 20 or t.timestamp() - STATE.get("fc_fill", 0) < 2 * 3600: return []
    STATE["fc_fill"] = t.timestamp(); short = []
    for k in NEW_KINDS:
        sl = fc_slot(k)
        if not sl: continue
        new = sum(sl[0] in (v.get("slots") or []) and t.timestamp() - v.get("t", 0) < 24 * 3600 for v in STATE.get("fc", {}).values())
        wait = sum(sl[0] in (r["spec"].get("slots") or [r["spec"].get("slot")]) and r["status"] in ("waiting", "claimed") for r in STATE.get("remote", {}).values())
        if new < 3 and wait < 3: short.append(k)
    save_state(STATE)
    if short: log("newer channels short of new videos, one more each:", short); fc_autopilot(today, only_new=short)
    return short


def queue_project(proj, slots):
    os.makedirs(FC_DIR, exist_ok=True)
    json.dump({"project": proj, "slots": slots, "t": time.time(), "auto": True}, open(f"{FC_DIR}/{proj['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)
    with LOCK:
        job = "fc:" + proj["id"]
        if job not in STATE["queue"]: STATE["queue"].append(job)
        STATE.setdefault("fc", {})[proj["id"]] = {"title": proj["title"], "slots": slots, "t": time.time(), "scenes": len(proj["scenes"]), "auto": True}; save_state(STATE)


def topic_films(ids):
    """GLOBAL FUNN's written topics as film videos with real photos (owner 2 Jan 2027: no two videos may look the same).
    Before, all of them were drawn on one paper desk, with one drawn phone on every thumbnail"""
    import funncut, products
    for tid in ids:
        meta = next((t for t in topics() if t["id"] == tid), None)
        if not meta: continue
        try:
            proj = funncut.topic_project(importlib.import_module(meta["module"])); proj = funncut.clean_project(products.dress(proj, meta.get("topic") or meta["title"]))
            STATE.setdefault("topic_film", {})[tid] = proj["id"]; queue_project(proj, [os.environ.get("TOPIC_SLOT", "gf")]); log("topic as film", tid, "->", proj["id"])
        except Exception as e: log("topic film", tid, str(e)[:200])  # tried again tomorrow


def redress_waiting():
    """GLOBAL FUNN videos written before the real-photo rule and not on YouTube yet: they get their real photos and are rendered again, or are dropped"""
    if STATE.get("redressed") == 4: return
    import funncut, products
    with LOCK: ids = {j[3:] for j, r in STATE.get("remote", {}).items() if r["status"] == "waiting" and j.startswith("fc:auto") and r["spec"].get("slots") == ["gf"]}
    planned = [p for p in pulse.posts() if p["slot"] == "gf" and p["status"] in ("scheduled", "due") and str(p.get("src", "")).startswith("fc-auto")]
    ids |= {p["src"].split("/")[0][3:] for p in planned}
    with LOCK: busy = {j[3:] for j in STATE.get("remote", {})}
    ids |= {i for i, v in STATE.get("fc", {}).items() if v.get("slots") == ["gf"] and time.time() - v.get("t", 0) < 7 * 86400 and not made("fc-" + i) and i not in busy}  # version 1 dropped two whose models it had not recognised
    ids -= {str(p.get("src", "")).split("/")[0][3:] for p in pulse.posts() if p["status"] == "uploaded"}  # already on YouTube: a new render would never be seen
    kind = {"auto" + t["id"]: t["ch"] for t in fc_topics()}
    for i in [i for i in ids | set(STATE.get("fc", {})) if kind.get(i, "gf") != "gf"]:  # a story that is not about gadgets has no place here (owner 24 Dec); version 2 picked up an old one
        ids.discard(i)
        try: wrong = STATE.get("fc", {}).get(i, {}).get("slots") == ["gf"] and json.load(open(f"{FC_DIR}/{i}.json", encoding="utf-8"))["project"].get("look") is not None
        except (OSError, ValueError, KeyError): continue
        if wrong:
            with LOCK:
                STATE["queue"] = [j for j in STATE["queue"] if j != "fc:" + i]; STATE.get("remote", {}).pop("fc:" + i, None); STATE["fc"].pop(i, None); save_state(STATE)
            for p in pulse.posts():
                if p["slot"] == "gf" and p["status"] in ("scheduled", "due") and str(p.get("src", "")).startswith(f"fc-{i}/"): pulse.del_post(p["id"])
            log("not a gadget video, taken off GLOBAL FUNN:", i)
    later = False; done = STATE.setdefault("redressed_ids", []); tries = STATE["redress_tries"] = STATE.get("redress_tries", 0) + 1
    for i in [i for i in ids if i not in done]:
        try: d = json.load(open(f"{FC_DIR}/{i}.json", encoding="utf-8"))["project"]
        except (OSError, ValueError, KeyError): continue
        if products.false_claim(d): done.append(i); [pulse.del_post(p["id"]) for p in planned if p["src"].startswith(f"fc-{i}/")]; log("old script claims an unboxing, not used:", d["title"][:60]); continue
        try: new = funncut.clean_project(products.dress(d, d["title"]))
        except products.Missing as e: new = None; log("dropped, no real photos:", d["title"][:60], e)
        except Exception as e: later = True; log("redress", i, str(e)[:160]); continue
        with LOCK: STATE.get("remote", {}).pop("fc:" + i, None); save_state(STATE)
        for p in planned:
            if p["src"].startswith(f"fc-{i}/"): pulse.del_post(p["id"])
        done.append(i); save_state(STATE)  # once is enough, whatever happens to the others
        if new: queue_project(new, ["gf"]); log("real photos, rendered again:", new["title"][:60])
    if not later or tries >= 3: STATE["redressed"] = 4; save_state(STATE)  # else once more at the next start


def fc_autopilot(today, only_new=False):
    """every day: take the next FunnCut topics (one per channel kind), write each timeline with Gemini in the background,
    then queue the render. Settings: fc_per_day (default 3, 0 = off)."""
    n = int(str(pulse.settings().get("fc_per_day") or "3") or 3)
    if n <= 0 and not only_new: return
    done = STATE.setdefault("fc_topics_done", [])
    turn = STATE.get("fc_turn", 0); kinds = ["comedy", "bhakti", "ajab", "comedy"] + ([] if pulse.reviews_only() else ["movie"]); picks = []
    allt = [t for t in fc_topics() if t["id"] not in done]
    if not only_new and fc_slot("gf"): picks = [t for t in allt if t["ch"] == "gf"][:1]  # GLOBAL FUNN: one phone / safety video every day
    for i in range(0 if only_new else len(kinds)):
        if len(picks) >= n: break
        k = kinds[(turn + i) % len(kinds)]
        t = next((t for t in allt if t["ch"] == k and t not in picks), None)
        if t and fc_slot(k): picks.append(t)
    if not only_new: STATE["fc_turn"] = (turn + 1) % len(kinds)
    fresh = []  # newer channels: each gets its own video every day (setting fc_new_channels = off stops them)
    if str(pulse.settings().get("fc_new_channels") or "on").lower() not in ("0", "off", "no"):
        for k in (only_new if isinstance(only_new, list) else NEW_KINDS):
            t = next((t for t in allt if t["ch"] == k), None)
            if t and fc_slot(k): fresh.append(t)
            elif t: log("funncut: channel not connected, skipped", k)
    for t in fresh: done.append(t["id"])
    for t in picks: done.append(t["id"])
    save_state(STATE)
    def work(t):
        import funncut
        try:
            sl = fc_slot(t["ch"]); ch = next((c.get("name", s) for c in pulse.slots() for s in sl if c["slot"] == s), "GLOBAL FUNN")
            facts = ""
            if t.get("wiki"):
                try: facts = funncut.wiki_facts(t["wiki"])
                except Exception as e: log("wiki facts", t["wiki"], e)
                if len(facts) < 800: log("funncut: too few facts for", t["topic"]); return  # a true story needs a real source
            urls = []
            if t["ch"] == "gf":
                facts, urls = funncut.web_facts(t["topic"]); log("web facts", t["topic"][:60], len(facts), "chars", len(urls), "sources")
                if len(facts) < 1500 or len(urls) < 2:  # no sources today: not written from memory, tried again another day
                    if t["id"] in done: done.remove(t["id"])
                    save_state(STATE); return
            nk = NEW_KINDS.get(t["ch"], {})
            proj = (funncut.comedy_plan(t["topic"], t["mins"], ch, cast=(t["style"].split("-", 1)[1] if "-" in t["style"] else "family")) if t["ch"] == "comedy" else
                    funncut.plan(t["topic"], t["mins"], t["style"], nk.get("voice") or ("female" if t["ch"] == "bhakti" else "male"), ch, facts=facts, rules=GF_RULES if t["ch"] == "gf" else nk.get("rules", "")))
            if urls: proj["desc"] = proj["desc"][:3300] + "\n\nयह वीडियो छपी हुई जानकारी (specs और कीमत) की तुलना है, हमने फ़ोन इस्तेमाल नहीं किया। कीमतें बदलती हैं, ख़रीदने से पहले जाँच लें।\nस्रोत:\n" + "\n".join(u[:180] for u in urls[:5])
            if nk.get("note"): proj["desc"] = proj["desc"][:4200] + "\n\n" + nk["note"]
            if proj.get("note"): 
                log("funncut autopilot: AI could not write", t["topic"], proj["note"])
                if t["id"] in done: done.remove(t["id"])
                save_state(STATE); return
            if not funncut.devanagari(proj):
                log("funncut: script not in Hindi script, not used", t["topic"][:60])
                if t["id"] in done: done.remove(t["id"])
                save_state(STATE); return
            if t["ch"] in ("gf", "techai"):  # real photos of the product or thing (products.py)
                import products
                lie = products.false_claim(proj) if t["ch"] == "gf" else ""
                if lie:  # we never had the phone: such a script is not used, the topic comes again another day
                    log("script claims what was not done, not used:", lie, t["topic"][:60])
                    if t["id"] in done: done.remove(t["id"])
                    save_state(STATE); return
                try: products.dress(proj, t["topic"])
                except products.Missing as e:
                    log("no video without its real photos:", t["topic"][:60], e)
                    if t["ch"] == "gf":  # the next topic takes its place
                        nxt = next((x for x in fc_topics() if x["ch"] == "gf" and x["id"] not in done), None) if t.get("turn", 0) < 4 else None
                        if nxt: done.append(nxt["id"]); save_state(STATE); work(dict(nxt, turn=t.get("turn", 0) + 1))
                        return
            proj["id"] = "auto" + t["id"]
            os.makedirs(FC_DIR, exist_ok=True)
            json.dump({"project": proj, "slots": sl, "t": time.time(), "auto": True}, open(f"{FC_DIR}/{proj['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)
            with LOCK:
                job = "fc:" + proj["id"]
                if job not in STATE["queue"]: STATE["queue"].append(job)
                STATE.setdefault("fc", {})[proj["id"]] = {"title": proj["title"], "slots": sl, "t": time.time(), "scenes": len(proj["scenes"]), "auto": True}
                save_state(STATE)
            if t["id"] not in done: done.append(t["id"]); save_state(STATE)  # written on the retry: never use it twice
            log("funncut autopilot queued", proj["id"], proj["title"][:60], "->", sl)
        except Exception as e:
            log("funncut autopilot fail", t["topic"], e)
    for t in picks: threading.Thread(target=work, args=(t,), daemon=True).start()
    def one_by_one():  # one AI script at a time, so the free AI quota is not hit by nine at once; one retry
        time.sleep(240)
        for t in fresh:
            for i in range(2):
                work(t)
                if "auto" + t["id"] in STATE.get("fc", {}): break
                if i == 0: time.sleep(120)
            time.sleep(20)
    if fresh: threading.Thread(target=one_by_one, daemon=True).start()
    if not only_new and str(pulse.settings().get("fc_news") or "off").lower() in ("1", "on", "yes") and STATE.get("fc_news_day") != today:  # off: news lives on the 24x7 live stream
        STATE["fc_news_day"] = today; save_state(STATE)
        def news():  # daily Tech News bulletin for GLOBAL FUNN from today's headlines
            import funncut
            try:
                proj = funncut.news_plan("GLOBAL FUNN"); proj["id"] = "news" + today.replace("-", "")
                os.makedirs(FC_DIR, exist_ok=True)
                json.dump({"project": proj, "slots": ["gf"], "t": time.time(), "auto": True}, open(f"{FC_DIR}/{proj['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)
                with LOCK:
                    job = "fc:" + proj["id"]
                    if job not in STATE["queue"]: STATE["queue"].append(job)
                    STATE.setdefault("fc", {})[proj["id"]] = {"title": proj["title"], "slots": ["gf"], "t": time.time(), "scenes": len(proj["scenes"]), "auto": True}
                    save_state(STATE)
                log("funncut news bulletin queued", proj["title"][:70])
            except Exception as e: log("funncut news fail", e)
        threading.Thread(target=news, daemon=True).start()
    def refill():
        for k in list(dict.fromkeys(kinds + list(NEW_KINDS))):
            if sum(1 for t in fc_topics() if t["ch"] == k and t["id"] not in done) < 3 and fc_slot(k):
                try: fc_refill(k)
                except Exception as e: log("funncut refill", k, e)
    threading.Thread(target=refill, daemon=True).start()


def render_funncut(spec):
    out = f"{OUT}/fc-{spec['id']}"; os.makedirs(WORK, exist_ok=True)
    pj = f"{WORK}/fc_{spec['id']}.json"; json.dump(spec["project"], open(pj, "w", encoding="utf-8"), ensure_ascii=False)
    if int(spec["project"].get("rev") or 1) >= 2 and spec["id"].startswith("rv"):  # movie review: own renderer, voice only (no music, no cine sound effects)
        run([sys.executable, "review_ui.py", pj, out], "review " + spec["id"]); return os.path.basename(out)
    run([sys.executable, "funncut.py", pj, out], "funncut " + spec["id"]); cine(out)
    return os.path.basename(out)


def render(spec):
    """one finished folder, marked as made with the clean sound and picture (redo.py)"""
    os.environ["GF_SHARP"] = "0" if spec.get("soft") else "1"  # aiart.py: no small soft pictures from the anonymous service
    try: name = _render(spec)
    finally: os.environ.pop("GF_SHARP", None)
    if name: import redo; redo.stamp(name)
    return name


def _render(spec):
    if spec["type"] == "livepart":
        import livebox; return livebox.render_part(spec)
    if spec["type"] == "funncut": return render_funncut(spec)
    if spec["type"] == "bgm":
        sl = spec["job"].split(":")[1]; nm = next(((c.get("name", "") + " " + c.get("niche", "")).lower() for c in pulse.slots() if c["slot"] == sl), "")
        if "julie" in nm and str(pulse.settings().get("jb_raag") or "off").lower() not in ("1", "on", "yes"):
            raise RuntimeError("julie channels: no BGM music (owner 24 Dec), job dropped")
        return make_bgm(spec["job"], post=False)
    if spec["type"] == "show": return render_show(spec)
    return make(spec["meta"], post=False)


def post_job(spec, name):
    """after a render (here or on GitHub): remember used episodes, then plan the uploads"""
    try:
        if spec["type"] == "livepart":  # a part for the daily live, never an upload
            import livebox; livebox.take_part(spec, name); return
        if spec["type"] == "show" and spec.get("ep") and spec["kind"] in ("katha", "toon"):
            STATE.setdefault("katha_used" if spec["kind"] == "katha" else "toon_used", {})[name] = spec["ep"]; save_state(STATE)
        if spec["type"] == "topic": pulse.on_video_made(spec["meta"]["id"], only=spec["meta"].get("slot") or os.environ.get("TOPIC_SLOT", "gf"))
        elif spec["type"] == "funncut":
            if review_old(spec["id"]): log("review in the old style, not uploaded", name); return
            if spec.get("hold"):  # a sample: Nitesh watches it first (preview link), upload only after his yes
                STATE.setdefault("held", {})[name] = spec["slots"]; save_state(STATE); log("held for approval", name); return
            for sl in spec["slots"]:
                try: pulse.autoplan(sl, name)
                except Exception as e: log("funncut plan", sl, e)
        else: pulse.autoplan(spec["slot"], name)
    except Exception as e: log("post", name, e)


def cleanup(days=None, uploaded_only=False):
    """old render folders go; the plan's own files stay. uploaded_only: touch only what is already on YouTube.
    Where YouTube still refuses the thumbnail (phone not verified) the small picture stays for the retry, only the videos go."""
    cut = time.time() - (KEEP_DAYS if days is None else days) * 86400; ps = pulse.posts(); top = lambda p: p.get("src", "").split("/")[0]
    keep = {top(p) for p in ps if p["status"] in ("scheduled", "due", "uploading")}; up = {top(p) for p in ps if p["status"] == "uploaded"}
    thumb = {top(p) for p in ps if p["status"] == "uploaded" and p.get("thumb_note")}
    two = (now() - datetime.timedelta(days=2)).isoformat(timespec="minutes")  # a reel still waiting for Facebook keeps its file (meta.fb_retry_next tries for 2 days)
    keep |= {top(p) for p in ps if p["status"] == "uploaded" and p.get("fb_wait") and not p.get("fb_id") and (p.get("uploaded_at") or "") > two}
    for d in glob.glob(OUT + "/bgm-*") + glob.glob(OUT + "/show-*") + glob.glob(OUT + "/fc-*"):
        b = os.path.basename(d)
        if os.path.getmtime(d) >= cut or b in keep or (uploaded_only and b not in up): continue
        if b in thumb and days is not None:
            for v in glob.glob(d + "/*.mp4"): os.remove(v)
        else: shutil.rmtree(d, ignore_errors=True)


def disk_guard():
    """keep the VPS disk from filling up (4K videos are 350-700 MB each): below 8 GB free, uploaded videos older than a day go;
    below 4 GB also other old music/show folders and Filmora packs; below 1.5 GB, new renders wait instead of failing half-way"""
    free = shutil.disk_usage(DATA).free / 1e9
    if free < 8:
        log(f"disk low ({free:.1f} GB free): cleaning")
        try: cleanup(days=1, uploaded_only=True)
        except Exception as e: log("cleanup", e)
        _DISK["t"] = 0; free = shutil.disk_usage(DATA).free / 1e9
    if free < 6:  # a busy day: what went up more than five hours ago need not wait for tomorrow
        try: cleanup(days=.2, uploaded_only=True)
        except Exception as e: log("cleanup", e)
        _DISK["t"] = 0; free = shutil.disk_usage(DATA).free / 1e9
    if free < 4:
        try: cleanup(days=1)
        except Exception as e: log("cleanup", e)
        for z in glob.glob(OUT + "/*/filmora_pack.zip"):
            if os.path.getmtime(z) < time.time() - 86400: os.remove(z)
        _DISK["t"] = 0; free = shutil.disk_usage(DATA).free / 1e9
    return free >= 1.5


def review_daily(today, series=False):
    """Global Movie: one researched Hindi review a day (Bollywood, South, Hollywood, OTT). Owner 25 Dec: no trailer, upload by itself.
    The script stays on the Review page for REVIEW_WAIT hours, in case he wants to add a poster or a new actor's photo, then
    review_auto() renders it and it uploads. Settings: review_per_day (1, 0 = off), review_wait_h (2)."""
    n = int(str(pulse.settings().get("series_per_day" if series else "review_per_day") or "1") or 1); sl = fc_slot("movie"); mark = "review_series_day" if series else "review_day"  # owner 30 Dec: one film and one web series a day
    if n <= 0 or not sl: return
    FIRST = [{"title": "King", "kind": "bollywood", "hint": "Shah Rukh Khan"}, {"title": "Avengers: Doomsday", "kind": "hollywood", "hint": "Marvel"}, {"title": "Dada", "kind": "south", "hint": "Balakrishna"}]
    tries = STATE.setdefault("rev3_tries", {})  # the first three were made in the rejected look: write them again (at most 3 attempts each)
    left = [t for t in FIRST if "rv" + zlib.crc32(t["title"].lower().encode()).to_bytes(4, "big").hex() + "b" not in {k for k in STATE.get("reviews", {}) if not review_old(k)} and tries.get(t["title"], 0) < 3]
    redo = bool(left) and not series
    if not redo and STATE.get(mark) == today: return
    if redo:
        if time.time() - STATE.get("rev3_at", 0) < 1200: return
        STATE["rev3_at"] = time.time()
        for t in left: tries[t["title"]] = tries.get(t["title"], 0) + 1
    else: STATE[mark] = today
    save_state(STATE); done = STATE.setdefault("reviews_done", [])
    def work():
        import review
        try:
            if series and now().hour < 6: time.sleep(900)  # the film's script first, so the free AI quota is not hit by both at once
            todo = left if redo else review.candidates(series)
            made = 0; ch = next((c.get("name", "Global Movie") for c in pulse.slots() if c["slot"] == sl[0]), "Global Movie")
            for t in todo:
                if made >= (3 if redo else n) or (not redo and t["title"].lower() in done): continue
                try: proj = review.plan(t["title"], t.get("kind", "bollywood"), ch, hint=t.get("hint", ""))
                except Exception as e: log("review skip", t["title"], e); continue
                with LOCK:
                    try: proj["kit"] = json.load(open(review_file(proj["id"]), encoding="utf-8"))["project"].get("kit") or {}  # a rewritten script keeps the trailer and photos he added
                    except Exception: pass
                    review_save(proj["id"], {"project": proj, "slots": sl, "t": time.time(), "auto": True})
                    STATE.setdefault("reviews", {})[proj["id"]] = {"t": time.time()}
                    if t["title"].lower() not in done: done.append(t["title"].lower())
                    save_state(STATE)
                made += 1; log("review script ready", proj["id"], proj["title"][:70], proj.get("words"), "words")
        except Exception as e: log("review daily fail", e)
    threading.Thread(target=work, daemon=True).start()


def actor_photos():
    """photos the owner added once, by actor name: used again in every later review"""
    try: return json.load(open(DATA + "/pulse/actor_photos.json", encoding="utf-8"))
    except Exception: return {}


def review_auto():
    """owner: reviews make and upload themselves. Each script gets its waiting time from when it was first seen here"""
    try: wait = float(pulse.settings().get("review_wait_h") or 2)
    except ValueError: wait = 2.
    ch = False
    for fid, v in list(STATE.get("reviews", {}).items()):
        if v.get("made") or not fid.endswith("b") or review_old(fid): continue
        if not v.get("auto_at"): v["auto_at"] = time.time() + wait * 3600; ch = True; continue
        if time.time() < v["auto_at"] or not 7 <= now().hour < 22: continue
        if any(p.get("src", "").startswith(f"fc-{fid}/") for p in pulse.posts()): v["made"] = time.time(); ch = True; continue
        threading.Thread(target=review_make, args=(fid,), daemon=True).start(); break  # LOCK is held here; one film at a time
    if ch: save_state(STATE)


def review_file(fid): return f"{FC_DIR}/{fid}.json"


def review_save(fid, d):
    os.makedirs(FC_DIR, exist_ok=True); t = review_file(fid) + ".tmp"
    json.dump(d, open(t, "w", encoding="utf-8"), ensure_ascii=False); os.replace(t, review_file(fid))


def review_make(fid):
    """render a review (GitHub first: 16 GB, this server after REMOTE_WAIT_MIN), upload follows by itself"""
    job = "fc:" + fid
    with LOCK:
        d = json.load(open(review_file(fid), encoding="utf-8")); kit = d["project"].setdefault("kit", {}); kit.pop("trailer", None); kit.pop("faces", None)
        art = os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"); lib = {k.lower(): v for k, v in actor_photos().items()}
        for s in d["project"]["scenes"]:  # everyone we already have a photo of
            for i in s.get("items") or []:
                m = lib.get((i.get("en") or "").lower())
                if m and os.path.exists(f"{art}/{m[6:]}.jpg"): kit.setdefault("photos", {}).setdefault(i["en"], m)
        review_save(fid, d)
    spec = resolve(job)
    with LOCK:
        if job in STATE.get("remote", {}) or job in STATE["queue"]: return
        shutil.rmtree(f"{OUT}/fc-{fid}", ignore_errors=True); STATE["errors"].pop(job, None); STATE.setdefault("review_tries", {}).pop(job, None)
        STATE.setdefault("remote", {})[job] = {"spec": spec, "status": "waiting", "t": time.time(), "tries": 0}
        STATE.setdefault("reviews", {}).setdefault(fid, {})["made"] = time.time(); save_state(STATE)
    log("review render asked", fid)


def release_held():
    """upload a held sample once Nitesh says yes (setting approve_<name> on, or review_auto on)"""
    st = pulse.settings(); auto = str(st.get("review_auto") or "on").lower() not in ("0", "off", "no")
    for name, sls in list(STATE.get("held", {}).items()):
        if auto or str(st.get("approve_" + name) or "").lower() in ("1", "on", "yes"):
            for sl in sls:
                try: pulse.autoplan(sl, name); log("approved, planned", name, "->", sl)
                except Exception as e: log("held plan", name, e)
            STATE["held"].pop(name, None); save_state(STATE)


REVIEW_REV = 3  # look of the reviews; owner 25 Dec rejected rev 1 (bhakti music, unrelated pictures) and found rev 2 too short


def review_old(fid):
    """True for a review project written before the current look: it must not be uploaded"""
    if not fid.startswith("rv"): return False
    try: return int(json.load(open(f"{FC_DIR}/{fid}.json", encoding="utf-8"))["project"].get("rev") or 1) < REVIEW_REV
    except Exception: return True


def review_rush():
    """owner: reviews go up directly. A finished review does not wait for the evening slot: the video goes up at once
    (between 8:00 and 23:00 IST, else at 8:00) and its Short 30 minutes later. Once per post, so a time he sets later stays."""
    t = now(); first = t if 8 <= t.hour < 23 else (t + datetime.timedelta(days=1 if t.hour >= 23 else 0)).replace(hour=8, minute=0, second=0, microsecond=0)
    with pulse.LOCK:
        ps = pulse.posts(); n = 0
        drop = [p for p in ps if p["status"] == "scheduled" and p.get("src", "").startswith("fc-rv") and review_old(p["src"].split("/")[0][3:])]
        if drop: ps = [p for p in ps if p not in drop]; n = 1; log("old-style review uploads taken off the plan", [p["id"] for p in drop])
        for p in ps:
            if p["status"] != "scheduled" or p.get("rushed") or not p.get("src", "").startswith("fc-rv"): continue
            at = (first + datetime.timedelta(minutes=30 if p.get("kind") == "short" else 0)).isoformat(timespec="minutes")
            if at < p.get("publish_at", ""): log("review upload moved up", p["id"], p.get("kind"), p.get("publish_at"), "->", at); p["publish_at"] = at
            p["rushed"] = True; n += 1
        if n: pulse._save("posts.json", ps)


def review_retry():
    """a review or daily autopilot video whose render died (the VPS ran out of memory and ffmpeg was killed) is offered to GitHub's 16 GB runner,
    at most twice; if no runner comes within REMOTE_WAIT_MIN, this server renders it as before"""
    tries = STATE.setdefault("review_tries", {})
    for job in [j for j in STATE["errors"] if j.startswith("fc:auto") or (j.startswith("fc:rv") and not review_old(j[3:]))]:
        if tries.get(job, 0) >= 2 or job in STATE["queue"] or job in STATE.get("remote", {}): continue
        try: spec = resolve(job)
        except Exception as e: log("review retry", job, e); tries[job] = 2; continue
        tries[job] = tries.get(job, 0) + 1; STATE["errors"].pop(job, None)
        STATE.setdefault("remote", {})[job] = {"spec": spec, "status": "waiting", "t": time.time(), "tries": 0}
        save_state(STATE); log("render retry (GitHub first)", job, tries[job])


def right_slots(src):
    """channel(s) a finished video folder belongs to, from how it was made; None = made by hand or unknown, leave it alone"""
    name = src.split("/")[0]
    m = re.match(r"(?:show|bgm)-([a-z0-9]+)-\d{4}-\d\d-\d\d", name)
    if m: return [m.group(1)]
    if name.startswith("fc-rv") or name.startswith("toonfilm-"): return fc_slot("movie") or None
    if name.startswith("fc-auto"):
        t = next((t for t in fc_topics() if t["id"] == name[7:]), None)
        return fc_slot(t["ch"]) if t else None
    t = next((t for t in topics() if t["id"] == name), None)
    return [t.get("slot") or os.environ.get("TOPIC_SLOT", "gf")] if t else None


def roman_scripts():
    """30 Dec: some FunnCut scripts were Hindi in English letters, which the Hindi voice reads as nonsense. Runs once, before the
    first upload: such videos leave the plan, get a Devanagari script and are rendered again. Uploaded ones are only listed in the log."""
    if STATE.get("roman") == 1: return
    import funncut
    bad = {}
    for f in glob.glob(FC_DIR + "/*.json"):
        try:
            d = json.load(open(f, encoding="utf-8"))
            if funncut.is_roman(d["project"]): bad[os.path.basename(f)[:-5]] = d["project"].get("title", "")
        except Exception as e: log("roman check", f, e)
    top = lambda p: p.get("src", "").split("/")[0][3:] if p.get("src", "").startswith("fc-") else ""
    with pulse.LOCK:
        ps = pulse.posts(); wait = {top(p) for p in ps if p["status"] in ("scheduled", "due") and top(p) in bad}
        for p in ps:
            if p["status"] == "uploaded" and top(p) in bad: log("ROMAN uploaded", p["slot"], p.get("kind"), p.get("yt_id"), top(p), (p.get("uploaded_at") or "")[:16], p["title"][:50])
        pulse._save("posts.json", [p for p in ps if not (p["status"] in ("scheduled", "due") and top(p) in bad)])
    ok = sum(1 for _ in glob.glob(FC_DIR + "/*.json")) - len(bad)
    STATE["roman"] = 1; STATE["roman_todo"] = sorted(wait); save_state(STATE); log("ROMAN scripts:", len(bad), "fine:", ok, "- taken off the plan to render again:", len(wait))


ROMAN_UP = ["auto7c203e7e", "auto7b1f1675", "auto87943d4e", "autoa5cc40b0", "auto0f9040a3", "auto988458ff"]
ROMAN_JC = ["auto8f8e7ad0", "autoaf1d8f1b"]  # Sherkhan and Bholu: Julie Comedy gave the permission to hide the old ones on 31 Dec


def roman_uploaded():
    """the unreadable videos that were already on YouTube are made again; the old uploads are in series/hide_videos.txt.
    one pass for each list"""
    n = int(STATE.get("roman_up") or 0); todo = (ROMAN_UP if n < 1 else []) + (ROMAN_JC if n < 2 else [])
    if not todo: return
    with pulse.LOCK:
        ps = pulse.posts()
        for p in ps:
            if p["status"] == "uploaded" and any(p.get("src", "").startswith(f"fc-{f}/") for f in todo): p.update(status="replaced", src="old-" + p["src"])
        pulse._save("posts.json", ps)
    STATE["roman_todo"] = STATE.get("roman_todo", []) + [f for f in todo if os.path.exists(f"{FC_DIR}/{f}.json")]
    STATE["roman_up"] = 2; save_state(STATE); log("ROMAN uploaded videos to make again:", len(STATE["roman_todo"]))


def roman_redo():
    """one script at a time: rewrite, then render again; the uploads are planned again after the render"""
    while STATE.get("roman_todo"):
        fid = STATE["roman_todo"][0]
        try:
            if resolve("fc:" + fid):
                shutil.rmtree(f"{OUT}/fc-{fid}", ignore_errors=True)
                with LOCK:
                    if "fc:" + fid not in STATE["queue"]: STATE["queue"].append("fc:" + fid)
                    STATE["roman_todo"].remove(fid); save_state(STATE)
        except Exception as e:
            log("roman redo", fid, e); STATE["roman_todo"].append(STATE["roman_todo"].pop(0)); time.sleep(600)
        time.sleep(20)


LINEUP = "2026-12-29"  # change to run line_up() once more


def line_up():
    """owner 29 Dec: every planned video goes to its own channel. One pass over the plan: a video on the wrong channel moves;
    one with no channel (Ajab Duniya) leaves the plan, its file stays in the Videos tab. Later plans are made right at the source."""
    if STATE.get("lineup") == LINEUP: return
    with pulse.LOCK:
        keep = []
        for p in pulse.posts():
            if p["status"] in ("scheduled", "due") and p.get("src"):
                r = right_slots(p["src"])
                if r == []: log("line-up: taken off the plan (no channel for it)", p["slot"], p["title"][:60]); continue
                if r and p["slot"] not in r: log("line-up: moved", p["slot"], "->", r[0], p["title"][:60]); p["slot"] = r[0]
            keep.append(p)
        pulse._save("posts.json", keep)
    STATE["lineup"] = LINEUP; save_state(STATE); log("line-up done")


def first_videos_now():
    """a connected channel that has never had an upload does not wait for the evening: its first video and Short go up at once"""
    t = pulse.now()
    if not 8 <= t.hour < 23: return
    with pulse.LOCK:
        ps = pulse.posts(); n = 0
        for c in pulse.slots():
            mine = [p for p in ps if p["slot"] == c["slot"]]
            if not pulse.token(c["slot"]) or any(p["status"] in ("uploaded", "uploading") or p.get("first") for p in mine): continue
            for kind, wait in (("long", 0), ("short", 30)):
                p = min((p for p in mine if p["kind"] == kind and p["status"] == "scheduled"), key=lambda p: p["publish_at"], default=None)
                if not p: continue
                at = (t + datetime.timedelta(minutes=wait)).isoformat(timespec="minutes")
                if at < p["publish_at"]: log("first upload of", c["name"], p["publish_at"], "->", at); p["publish_at"] = at
                p["first"] = True; n += 1
        if n: pulse._save("posts.json", ps)


def drop_jb_raag():
    """owner 24 Dec night: Julie Bhakti Sagar gets no more raag music (BGM) videos/reels — scheduled ones are taken off too"""
    if str(pulse.settings().get("jb_raag") or "off").lower() in ("on", "1", "yes"): return
    jb = [c["slot"] for c in pulse.slots() if "julie" in (c.get("name", "") + " " + c.get("niche", "")).lower()]  # Bhakti + Comedy
    n = 0
    for p in pulse.posts():
        if p["slot"] in jb and p.get("kind") == "bgm" and p["status"] in ("scheduled", "due"): pulse.del_post(p["id"]); n += 1
    with LOCK:
        q = [j for j in STATE["queue"] if not (j.startswith("bgm:") and j.split(":")[1] in jb) or STATE.get("running") == j]
        n += len(STATE["queue"]) - len(q); STATE["queue"] = q; save_state(STATE)
    if n: log("julie channels: BGM music removed from the plan:", n)


def redo_loop():
    """old renders on the plan are made again with the clean sound and picture (redo.py)"""
    time.sleep(20)
    while True:
        try: import redo; redo.tick()
        except Exception: traceback.print_exc()
        try:
            if shutil.disk_usage(DATA).free < 6e9: disk_guard()  # videos now come from GitHub, so no local render looks after the space
        except Exception: traceback.print_exc()
        time.sleep(240)


def reviews_only_start():
    """owner 30 Dec: the movie channel becomes a review channel. Once: nothing else of it stays in the render queue, and the
    round that makes its cartoons private starts now instead of within the hour"""
    if not pulse.reviews_only(): return
    STATE["thumb_chk"] = 0  # after every restart: private round and channel look at once
    with pulse.LOCK:
        cs = pulse.slots()
        for c in cs:
            if c["slot"] in pulse.movie_slots() and c.get("niche") != "Hindi movie and web series reviews": c.update(name="Global Movie Studio", niche="Hindi movie and web series reviews", category="24"); pulse._save("channels.json", cs)
    if STATE.get("reviews_only") == 1: return
    mv = pulse.movie_slots(); ids = {t["id"] for t in topics() if t.get("cat") == "filmi"} | {"fc:auto" + t["id"] for t in fc_topics() if t["ch"] == "movie"}
    other = lambda j: j in ids or (j.split(":")[0] in ("show", "bgm") and j.split(":")[1] in mv)
    with LOCK:
        n = len(STATE["queue"]); STATE["queue"] = [j for j in STATE["queue"] if not other(j)]; n -= len(STATE["queue"])
        for j in [j for j, r in STATE.get("remote", {}).items() if other(j) and r.get("status") == "waiting"]: STATE["remote"].pop(j); n += 1
        STATE["reviews_only"] = 1; save_state(STATE)
    log("movie channel: reviews only; renders taken out:", n)


def worker():
    try: reviews_only_start()
    except Exception as e: log("reviews only", e)
    try: drop_jb_raag()
    except Exception as e: log("drop raag", e)
    if "fc_topics_done" not in STATE:  # first start with FunnCut autopilot: make today's two right away
        try:
            with LOCK: fc_autopilot(now().strftime("%Y-%m-%d"))
        except Exception as e: log("funncut autopilot", e)
    while True:
        try:
            stale = remote_take_stale()
            if stale and disk_guard():
                job, spec = stale
                with LOCK: STATE["running"] = job; STATE["running_spec"] = {"job": job, "spec": spec}; save_state(STATE)
                try: post_job(spec, render(spec))
                except Exception as e: log("ERROR", job, e); STATE["errors"][job] = str(e)[-400:]
                with LOCK: STATE["running"] = None; STATE.pop("running_spec", None); save_state(STATE)
                continue
            with LOCK:
                # daily auto topic
                today = now().strftime("%Y-%m-%d")
                if time.time() - STATE.get("held_chk", 0) > 300:
                    STATE["held_chk"] = time.time()
                    try: line_up(); first_videos_now(); release_held(); review_rush(); review_retry(); review_auto(); review_daily(today); review_daily(today, series=True)
                    except Exception as e: log("review", e)
                if time.time() - STATE.get("thumb_chk", 0) > 3600:
                    STATE["thumb_chk"] = time.time()
                    try: pulse.thumb_retry()
                    except Exception as e: log("thumb retry", e)
                    try: pulse.hide_copies()
                    except Exception as e: log("hide copies", e)
                    try:
                        import brand; brand.start()  # Global Movie Studio: banner, texts, playlists, thumbnails
                    except Exception as e: log("brand", e)
                    try:
                        import dress; dress.start()  # the other channels: banner, texts, playlists
                    except Exception as e: log("dress", e)
                try: more_for_new_channels(today); fill_new_channels(today)
                except Exception as e: log("second batch", e)
                if now().hour >= AUTO_HOUR and STATE.get("last_auto") != today:
                    sync_content()
                    per = max(int(os.environ.get("PER_DAY", "2")), 4)  # GLOBAL FUNN: several topics a day (advanced features on)
                    free = [t for t in topics() if not made(t["id"]) and t["id"] not in STATE["queue"] and t["id"] not in STATE["errors"] and t["id"] not in STATE.get("remote", {}) and t["id"] not in STATE.get("topic_film", {})]
                    gfree = [t for t in free if not t.get("slot")]
                    gad = [t for t in gfree if t.get("cat") == "gadget"]; rest = [t for t in gfree if t.get("cat") != "gadget"]
                    todo = [t["id"] for t in (gad[:1] + rest)[:per]]  # GLOBAL FUNN: one mobile/gadget video a day, then AI + online safety
                    threading.Thread(target=topic_films, args=(todo,), daemon=True).start(); todo = []
                    if not pulse.reviews_only(): todo += [t["id"] for t in free if t.get("slot") and t.get("cat") == "filmi"][:1]  # Global Movie: one filmi research video a day
                    for nxt in todo: STATE["queue"].append(nxt); log("AUTO queued", nxt)
                    try: fc_autopilot(today)  # FunnCut: AI-written documentaries/explainers, rendered on GitHub (VPS stays light)
                    except Exception as e: log("funncut autopilot", e)
                    cap = int(os.environ.get("BACKLOG", "9")); spd = int(os.environ.get("SHOW_PER_DAY", "1"))
                    for c in pulse.slots():
                        nm = (c.get("niche", "") + " " + c["name"]).lower()
                        if not pulse.token(c["slot"]): continue
                        pend = [p for p in pulse.posts() if p["slot"] == c["slot"] and p["status"] in ("scheduled", "due")]
                        show = ("katha" if ("julie" in nm and "bhakti" in nm)
                                else "bhakti" if "bhakti" in nm
                                else "" if ("julie" in nm and "comedy" in nm and os.environ.get("JULIE_LEGACY_TOON") != "1")
                                else "toon" if "comedy" in nm else "")
                        if pulse.reviews_only() and c["slot"] in pulse.movie_slots(): continue  # reviews only: no cartoon shows, no music
                        if show not in os.environ.get("SHOW_KINDS", "bhakti,toon,katha").split(",") + ["filmi"]: show = ""
                        if show and c["slot"] != os.environ.get("TOPIC_SLOT", "gf") and sum(p["kind"] == "long" for p in pend) < cap:
                            n_show = int(os.environ.get("KATHA_PER_DAY", "3")) if show == "katha" else 2 if show == "toon" else spd
                            for k in range(n_show): STATE["queue"].append(f"show:{c['slot']}:{today}:{k}:{show}")
                            if show == "bhakti":  # a bhakti story and a tirth research explainer, not only mantra + raag
                                for k in (5, 6): STATE["queue"].append(f"show:{c['slot']}:{today}:{k}:kahani")
                        if sum(p["kind"] == "bgm" for p in pend) >= cap: continue
                        pre = c.get("bgm") or BGM.get(c["slot"]) or ("bhakti" if "bhakti" in nm else "comedy" if "comedy" in nm else "focus" if ("tech" in nm or "ai" in nm.split()) else "")
                        # owner: less BGM — comedy channels get one BGM every 3rd day, bhakti one raag a day, Julie's bhakti one a day
                        n_bgm = 1  # owner: every channel one BGM a day (plus its Short), the rest are talk/story videos
                        if c["slot"] == os.environ.get("TOPIC_SLOT", "gf"): pre = ""  # owner 24 Dec: GLOBAL FUNN = tech videos/reels only (no BGM, no news)
                        if c["name"].strip().lower() in {v["name"] for v in NEW_KINDS.values()}: pre = new_channel_music(c["name"], today)  # newer channels: music only where NEW_MUSIC says so
                        if "julie" in nm and str(pulse.settings().get("jb_raag") or "off").lower() not in ("on", "1", "yes"):
                            pre = ""  # owner 24 Dec night: no BGM/raag music on Julie's channels — Bhakti and Comedy get real videos and reels only
                        if "movie" in nm: pre = ""  # owner 30 Dec: every channel only its own kind of video; study music does not belong on the film channel
                        if pre:
                            for k in range(n_bgm): STATE["queue"].append(f"bgm:{c['slot']}:{today}:{k}:{pre}")
                    try: cleanup()
                    except Exception as e: log("cleanup", e)
                    try:
                        import inspire; inspire.refresh(); log("inspiration channels refreshed")
                    except Exception as e: log("inspire", e)
                    STATE["last_auto"] = today; save_state(STATE)
                job = STATE["queue"][0] if STATE["queue"] else None
                if job: STATE["running"] = job
            if not job:
                time.sleep(30); continue
            if not disk_guard():
                with LOCK: STATE["running"] = None
                STATE["errors"]["disk"] = "VPS disk almost full - renders paused until space is free"
                time.sleep(600); continue
            STATE["errors"].pop("disk", None)
            try:
                spec = resolve(job)
                if spec and (remote_ready() or art_job(spec)):
                    with LOCK:
                        STATE.setdefault("remote", {})[job] = {"spec": spec, "status": "waiting", "t": time.time(), "tries": 0}; save_state(STATE)
                    log("REMOTE queued (GitHub)", job)
                elif spec:
                    post_job(spec, render(spec))
                STATE["errors"].pop(job, None)
            except Exception as e:
                log("ERROR", job, e); STATE["errors"][job] = str(e)[-400:]
            with LOCK:
                if STATE["queue"] and STATE["queue"][0] == job: STATE["queue"].pop(0)
                STATE["running"] = None; save_state(STATE)
        except Exception:
            traceback.print_exc(); time.sleep(60)


_DISK = {"t": 0, "v": None}


def disk():
    """free space on the data disk and what uses it (cached 10 min; du over /data is not free on 1 vCPU)"""
    if time.time() - _DISK["t"] < 600 and _DISK["v"]: return _DISK["v"]
    u = shutil.disk_usage(DATA); top = {}
    for d in glob.glob(DATA + "/*") + glob.glob(OUT + "/*") + glob.glob(WORK + "/*"):
        try:
            r = subprocess.run(["du", "-sm", d], capture_output=True, text=True, timeout=60)
            top[d] = int(r.stdout.split()[0])
        except Exception: pass
    for d in ("/tmp", "/root", "/var", "/usr", "/app", "/opt", "/home"):  # this container's own layer (outside /data)
        try:
            r = subprocess.run(["du", "-xsm", d], capture_output=True, text=True, timeout=120)
            top["container:" + d] = int(r.stdout.split()[0])
        except Exception: pass
    big = sorted(top.items(), key=lambda kv: -kv[1])[:14]
    _DISK.update(t=time.time(), v={"total_gb": round(u.total / 1e9, 1), "used_gb": round(u.used / 1e9, 1), "free_gb": round(u.free / 1e9, 1),
                                   "biggest_mb": [[k.replace(DATA, ""), v] for k, v in big]})
    return _DISK["v"]


def status():
    vids = []
    for f in sorted(glob.glob(OUT + "/*/meta.json"), key=os.path.getmtime, reverse=True):
        try: vids.append(json.load(open(f)))
        except Exception: pass
    ts = [{"id": t["id"], "topic": t.get("topic", t.get("title", "")), "made": made(t["id"]) or t["id"] in STATE.get("topic_film", {})} for t in topics()]
    return {"now": now().isoformat(timespec="minutes"), "auto_hour": AUTO_HOUR, "pin_required": bool(PIN),
            "queue": STATE["queue"], "running": STATE["running"], "errors": STATE["errors"], "disk": disk(),
            "remote": {"github_online": remote_ready(), "last_seen_min": round((time.time() - STATE.get("remote_seen", 0)) / 60) if STATE.get("remote_seen") else None,
                       "jobs": [{"job": j, "status": r["status"], "tries": r["tries"]} for j, r in STATE.get("remote", {}).items()]}, "topics": ts, "videos": vids, "movie": _movie_public(), "gms": _gms_public(), "dress": _dress_public(), "redo": _redo_public(), "inspire": _inspire_public(), "songs": _songs_public(), "keys": _keys_public(), "images": _images_public(), "channels": _channels_public(), "live_blocks": _live_blocks()}


def _live_blocks():
    try:
        import livebox; return livebox.public()
    except Exception as e: return {"error": str(e)[:200]}


def _live():
    try:
        import livetv; return livetv.public()
    except Exception as e: return {"error": str(e)[:200]}


def _social():
    try:
        import meta; return meta.summary()
    except Exception as e: return {"error": str(e)[:200]}


_NEWS = {"at": 0, "items": []}
def _brief():
    """morning brief: Hindi headlines (India + Jharkhand, Google News RSS, titles + links only) and what needs Nitesh"""
    if time.time() - _NEWS["at"] > 1800:
        _NEWS["at"] = time.time(); threading.Thread(target=_news_fetch, daemon=True).start()  # never slow the page
    return _brief_todo()


def _news_fetch():
    if True:
        import xml.etree.ElementTree as ET
        items = []
        for q, tag in (("", "भारत"), ("झारखंड OR धनबाद", "झारखंड")):
            u = "https://news.google.com/rss" + (f"/search?q={urllib.parse.quote(q)}&" if q else "?") + "hl=hi&gl=IN&ceid=IN:hi"
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as f: x = ET.fromstring(f.read())
                for it in x.iter("item"):
                    items.append({"tag": tag, "title": (it.findtext("title") or "")[:160], "link": it.findtext("link") or "", "src": (it.find("source").text if it.find("source") is not None else "")})
                    if sum(1 for i in items if i["tag"] == tag) >= 6: break
            except Exception as e: log("brief news", tag, e)
        _NEWS.update(at=time.time(), items=items)


def _brief_todo():
    todo = []
    s = pulse.settings()
    if STATE.get("errors"): todo.append(f"{len(STATE['errors'])} galti — Control Center mein ↻ retry dabao")
    if not (s.get("tg_token") and s.get("tg_chats")): todo.append("Telegram: @BotFather se bot banao, token + channel CreatorPulse Settings mein daalo")
    try:
        import meta
        if len(meta.accounts()) < 2: todo.append("Julie ji ka Facebook/Instagram jodna baaki (CreatorPulse → Meta → invite link)")
    except Exception: pass
    if not s.get("audited"): todo.append("YouTube API audit: tab tak long video ke FB link post ruke rahenge")
    return {"news": _NEWS["items"], "todo": todo}


_CF = {"at": 0, "res": None}
def _keys_public():
    """Only yes/no and a check result, never a key."""
    import urllib.request, json as _j, time as _t
    s = pulse.settings(); out = {k: bool((s.get(k) or "").strip()) for k in ("gemini_key", "groq_key", "openrouter_key", "cf_account", "cf_token", "kaggle_key", "pollinations_key", "pixabay_key", "yt_stream_key", "tg_token")}
    pk = (s.get("pixabay_key") or "").strip()
    if pk and (_t.time() - _CF.get("px_at", 0) > 600 or _CF.get("px_sig") != hash(pk)):
        try:
            d = _j.load(urllib.request.urlopen(urllib.request.Request("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": pk, "q": "india city", "per_page": 3}),
                                                                     headers={"User-Agent": "Mozilla/5.0 (GLOBAL FUNN newsroom)"}), timeout=15))
            _CF["px"] = {"ok": True, "videos_found": d.get("totalHits", 0)}
        except Exception as e:
            body = ""
            try: body = e.read().decode()[:120]
            except Exception: pass
            _CF["px"] = {"ok": False, "error": (str(e)[:60] + " " + body).replace(pk, "***"), "key_length": len(pk)}
        _CF["px_at"] = _t.time(); _CF["px_sig"] = hash(pk)
    if pk: out["pixabay_check"] = _CF.get("px")
    acc, tok = (s.get("cf_account") or "").strip(), (s.get("cf_token") or "").strip()
    if acc and tok and (_t.time() - _CF["at"] > 300 or _CF.get("sig") != hash(acc + tok)):
        res = {}
        for name, url in (("user_token", "https://api.cloudflare.com/client/v4/user/tokens/verify"), ("account_token", f"https://api.cloudflare.com/client/v4/accounts/{acc}/tokens/verify"),
                          ("account_ai", f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search?per_page=1")):
            try:
                d = _j.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + tok}), timeout=15))
                res[name] = {"ok": bool(d.get("success")), "status": (d.get("result") or {}).get("status") if isinstance(d.get("result"), dict) else None}
            except Exception as e:
                res[name] = {"ok": False, "error": str(e)[:120]}
        _CF.update(at=_t.time(), res=res, sig=hash(acc + tok))
    if _CF["res"]: out["cloudflare_check"] = _CF["res"]
    return out


def _images_public():
    try:
        import images; return images.public()
    except Exception as e: return {"error": str(e)[:200]}


def _channels_public():
    """upload health per channel (what YouTube shows anyway: no keys, no planned titles)"""
    try:
        ps = pulse.posts(); t = now(); days = [(t - datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(3)]; out = []
        for c in pulse.slots():
            tok = pulse.token(c["slot"]) or {}; mine = [p for p in ps if p["slot"] == c["slot"]]
            up = sorted((p for p in mine if p["status"] == "uploaded"), key=lambda p: p.get("uploaded_at") or p.get("publish_at", ""))
            sch = [p for p in mine if p["status"] == "scheduled"]; bad = [p for p in mine if p["status"] == "failed"]
            day = lambda p: (p.get("uploaded_at") or p.get("publish_at", ""))[:10]
            out.append({"slot": c["slot"], "name": c.get("name"), "connected": bool(tok.get("refresh_token")), "youtube": tok.get("title", ""), "youtube_id": tok.get("channel_id", ""),
                        "uploaded": len(up), "by_day": {d: sum(day(p) == d for p in up) for d in days}, "last": {"at": (up[-1].get("uploaded_at") if up else None), "yt_id": (up[-1].get("yt_id") if up else None)},
                        "scheduled": len(sch), "next": min((p["publish_at"] for p in sch), default=None), "due": sum(p["status"] == "due" for p in mine),
                        "no_thumb": sum(bool(p.get("thumb_note")) for p in up), "failed": len(bad), "last_error": str(bad[-1].get("error", ""))[:200] if bad else None})
        return out
    except Exception as e: return {"error": str(e)[:200]}


def _songs_public():
    try:
        import songs; return songs.public()
    except Exception as e: return {"error": str(e)[:200]}


def _inspire_public():
    try:
        import inspire; return inspire.public()
    except Exception as e: return {"error": str(e)[:200]}


def _gms_public():
    """Global Movie Studio's change to a review channel: what is done"""
    try:
        import brand; h = pulse._load("hidden_videos.json", {}).get("done", []); mv = pulse.movie_slots(); todo = [v for s, v in pulse.hide_list() if s in mv]
        return {"reviews_only": pulse.reviews_only(), "cartoons_private": [v for v in todo if v in h], "cartoons_left": [v for v in todo if v not in h], "brand": brand.info(),
                "planned": [p["title"][:80] for p in pulse.posts() if p["slot"] in mv and p["status"] == "scheduled"], "series_day": STATE.get("review_series_day"),
                "scripts": [{"id": k, "made": bool(v.get("made")), "auto_at": v.get("auto_at")} for k, v in list(STATE.get("reviews", {}).items())[-4:]]}
    except Exception as e: return {"error": str(e)[:200]}


def _dress_public():
    """banner, texts and playlists of the other channels; edit = the channel's permission allows changes"""
    try:
        import dress; h = pulse._load("hidden_videos.json", {}).get("done", []); left = {}
        for s, v in pulse.hide_list(): left[s] = left.get(s, 0) + (v not in h)
        return {"channels": dress.info(), "still_to_make_private": left}
    except Exception as e: return {"error": str(e)[:200]}


def _redo_public():
    """planned videos that are made again with clean sound and picture"""
    try: import redo; return redo.public()
    except Exception as e: return {"error": str(e)[:200]}


def _movie_public():
    try:
        import movie; return movie.public_info()
    except Exception as e: return {"error": str(e)[:200]}


PACK_LOCK, PACK_BUSY = threading.Lock(), set()

# ---- GitHub render offload -------------------------------------------------------------------------------
# Heavy renders run on GitHub Actions (public repo = free runners, 4 vCPU / 16 GB). The runner pulls a job from
# /api/remote/claim, renders it with this same code, and posts the finished folder back as a zip. It proves who it
# is with a GitHub OIDC token (no shared secret to leak). If no runner checks in, or a job stalls, this server
# renders it itself as before, so nothing is ever lost.
REMOTE_FRESH = int(os.environ.get("REMOTE_FRESH_MIN", "720")) * 60
GH_REPO = os.environ.get("GH_RENDER_REPO", "niteshkumar0326-web/global-funn-live-news")
GH_WORKFLOW = GH_REPO + "/.github/workflows/render.yml@refs/heads/"
OIDC_AUD = "gfstudio-render"
WAIT_MIN, CLAIM_MIN = int(os.environ.get("REMOTE_WAIT_MIN", "480")), int(os.environ.get("REMOTE_CLAIM_MIN", "150"))
try:
    import jwt
    _JWKS = jwt.PyJWKClient("https://token.actions.githubusercontent.com/.well-known/jwks", cache_keys=True, lifespan=3600)
except Exception:
    jwt = None


def gh_claims(tok):
    """verify a GitHub Actions OIDC token: signed by GitHub, for this repo's render workflow, for us"""
    if not jwt or not tok: return None
    try:
        key = _JWKS.get_signing_key_from_jwt(tok).key
        c = jwt.decode(tok, key, algorithms=["RS256"], audience=OIDC_AUD, issuer="https://token.actions.githubusercontent.com")
    except Exception as e:
        log("oidc reject", str(e)[:120]); return None
    if c.get("repository") != GH_REPO or not str(c.get("job_workflow_ref", "")).startswith(GH_WORKFLOW): return None
    if c.get("event_name") not in ("schedule", "workflow_dispatch"): return None
    return c


def remote_ready():
    return os.environ.get("OFFLOAD", "1") == "1" and jwt is not None and time.time() - STATE.get("remote_seen", 0) < REMOTE_FRESH  # GitHub starts the worker only every few hours


def pictures_ready(r):
    """a render waits for its own clear pictures (images.py)"""
    try: import images; return images.ready(r)
    except Exception as e: log("pictures", str(e)[:160]); return True


def in_turn(rows):
    """waiting renders in a fair order: first one video for every channel (the newer channels in front), then the second for each"""
    names = {c["slot"]: c.get("name", "").strip().lower() for c in pulse.slots()}; n = {}; out = []
    for r in sorted(rows, key=lambda r: r["t"]):
        sp = r["spec"]; s = sp.get("slot") or (sp.get("slots") or ["gf"])[0]; n[s] = n.get(s, 0) + 1
        out.append((n[s], not pulse.newer(s, names.get(s)), r["t"], len(out), r))
    return [x[-1] for x in sorted(out, key=lambda x: x[:4])]


def art_job(spec):
    """videos told with AI pictures: only the GitHub machine makes them. This small server has no film engine and does not find their
    pictures; on 31 Dec 2026 it uploaded nine videos with drawn trees and hills instead"""
    return spec.get("type") == "livepart" or spec.get("type") == "funncut" and not str(spec.get("id", "")).startswith("rv") or spec.get("type") == "show" and spec.get("kind") == "katha"


def remote_take_stale():
    """a job GitHub never picked up, stalled on, or reported as failed: hand it back to this server"""
    with LOCK:
        for job, r in list(STATE.get("remote", {}).items()):
            age = (time.time() - r["t"]) / 60
            if art_job(r["spec"]):
                if r["status"] == "local" or r["status"] == "claimed" and age > CLAIM_MIN:
                    r["fails"] = r.get("fails", 0) + 1; r.update(status="waiting", t=time.time())
                    if r["fails"] >= 5: STATE["remote"].pop(job); STATE["errors"][job] = "GitHub par 5 baar nahi bana"
                    save_state(STATE); log("REMOTE again on GitHub", job, r["fails"])
                continue
            if r["status"] == "claimed" and age > CLAIM_MIN and r["tries"] < 2:
                r.update(status="waiting", t=time.time()); save_state(STATE); continue
            if r["status"] == "waiting" and age > WAIT_MIN and not pictures_ready(r): continue
            if r["status"] == "local" or (r["status"] == "waiting" and age > WAIT_MIN) or (r["status"] == "claimed" and age > CLAIM_MIN):
                STATE["remote"].pop(job); save_state(STATE)
                log("REMOTE fallback -> local", job, r["status"])
                return job, r["spec"]
    return None


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=DATA, **k)
    def log_message(self, *a): pass
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Pin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
    def end_headers(self): self.cors(); super().end_headers()
    def j(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
    def do_OPTIONS(self): self.send_response(204); self.end_headers()
    def pin_ok(self, body=None):
        got = str(self.headers.get("X-Pin", "") or (body or {}).get("pin", "")).strip()
        return (not PIN) or hmac.compare_digest(got, PIN)
    def pulse(self, method, body=None):
        u = urllib.parse.urlparse(self.path); qs = urllib.parse.parse_qs(u.query)
        if not self.pin_ok(body): return self.j(403, {"error": "PIN galat hai"})
        try: code, obj = pulse.api(method, u.path, qs, body or {})
        except Exception as e: code, obj = 400, {"error": str(e)[:500]}
        return self.j(code, obj)
    def page(self, code, txt):
        b = txt.encode(); self.send_response(code); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
    def research(self, method):
        """PIN-protected reverse proxy to the self-hosted research app (niche-finder)."""
        p = self.path.split("?")[0]
        ck = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        got = ck["cp_pin"].value if "cp_pin" in ck else ""
        if PIN and not hmac.compare_digest(urllib.parse.unquote(got), PIN):
            return self.page(401, "<meta name=viewport content='width=device-width'><body style='font-family:sans-serif;background:#0b1020;color:#fff;padding:30px;text-align:center'>"
                             "<h2>🔒 Studio PIN</h2><input id=p type=password inputmode=numeric style='font-size:20px;padding:8px'> <button onclick=\"document.cookie='cp_pin='+encodeURIComponent(document.getElementById('p').value)+';path=/;max-age=31536000;samesite=lax';location.reload()\" style='font-size:20px'>Kholiye</button>")
        if p == "/research": 
            self.send_response(302); self.send_header("Location", "research/"); self.end_headers(); return
        sub = self.path[len("/research"):] or "/"
        n = int(self.headers.get("Content-Length", "0") or 0); body = self.rfile.read(n) if n else None
        hdr = {k: v for k, v in self.headers.items() if k.lower() in ("content-type", "x-nf-locale", "accept", "cookie", "range")}
        try:
            c = http.client.HTTPConnection(RESEARCH, timeout=120); c.request(method, sub, body, hdr); r = c.getresponse(); data = r.read()
        except Exception as e:
            return self.page(502, f"<body style='font-family:sans-serif'><h3>Research app abhi start ho raha hai ya API key ka intezaar hai (Settings).</h3><p>{html.escape(str(e))}</p>")
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() in ("content-type", "cache-control", "set-cookie", "location", "content-disposition"): self.send_header(k, v)
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def pack(self):
        """Filmora export pack for one finished video folder: starts a build, or reports its state / download link"""
        if not self.pin_ok(): return self.j(403, {"error": "PIN galat hai"})
        vid = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("id") or [""])[0]
        d = f"{OUT}/{vid}"
        if not re.fullmatch(r"[\w.-]{1,120}", vid) or vid.startswith(".") or not os.path.isdir(d):
            return self.j(404, {"error": "video nahi mila"})
        zp, sp = d + "/filmora_pack.zip", d + "/filmora_pack.json"
        st = {}
        try: st = json.load(open(sp))
        except Exception: pass
        src = [d + "/" + v for v in ("video.mp4", "short.mp4") if os.path.exists(d + "/" + v)]
        fresh = os.path.exists(zp) and all(os.path.getmtime(zp) >= os.path.getmtime(x) for x in src)
        if fresh and st.get("status") == "ready":
            return self.j(200, dict(st, url=f"/out/{vid}/filmora_pack.zip"))
        with PACK_LOCK:
            if vid in PACK_BUSY: return self.j(200, {"status": "building"})
            if st.get("status") == "error":  # report the failure once; the next press tries again
                try: os.remove(sp)
                except OSError: pass
                return self.j(200, st)
            PACK_BUSY.add(vid)
        def job():
            try: run([sys.executable, "filmora_pack.py", d], "filmora pack " + vid)
            except Exception as e: log("filmora pack", e)
            finally:
                with PACK_LOCK: PACK_BUSY.discard(vid)
        threading.Thread(target=job, daemon=True).start()
        return self.j(202, {"status": "building"})
    def do_PUT(self):
        if self.path.startswith("/research"): return self.research("PUT")
        self.j(404, {"error": "not found"})
    def do_DELETE(self):
        if self.path.startswith("/research"): return self.research("DELETE")
        self.j(404, {"error": "not found"})
    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/research"): return self.research("GET")
        if p in ("/funncut", "/funncut/"):
            return self.page(200, open(os.path.join(APP, "web", "funncut.html"), encoding="utf-8").read())
        if p == "/api/news/feed":
            import newsdesk; return self.j(200, newsdesk.public())
        if p == "/api/fc/list": return self.fc_list()
        if p in ("/review", "/review/"): return self.page(200, open(os.path.join(APP, "web", "review.html"), encoding="utf-8").read())
        if p == "/api/review/list": return self.review_list()
        if p == "/api/review/pic": return self.review_pic()
        if p in ("/control", "/control/"): return self.page(200, open(os.path.join(APP, "web", "control.html"), encoding="utf-8").read())
        if p == "/api/cc/overview": return self.cc_overview()
        if p == "/api/fc/art": return self.fc_art()
        if p in ("/ui", "/ui/", "/app"):
            return self.page(200, open(os.path.join(APP, "web", "pulse.html"), encoding="utf-8").read())
        if p == "/api/pulse/oauth/callback":
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try: msg, ok = "✅ " + html.escape(pulse.oauth_callback(qs)) + " connect ho gaya!", True
            except Exception as e: msg, ok = "❌ " + html.escape(str(e)[:300]), False
            return self.page(200, f"<meta name=viewport content='width=device-width'><body style='font-family:sans-serif;background:#0b1020;color:#fff;padding:30px;text-align:center'><h2>{msg}</h2><p><a style='color:#7dd3fc' href='../../../ui'>CreatorPulse par wapas jaiye</a></p>")
        if p == "/api/pulse/meta/start":  # invite link for another person's Facebook (no PIN; the invite key is the permission)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                import meta; url = meta.start_from_invite((qs.get("inv") or [""])[0])
                self.send_response(302); self.send_header("Location", url); self.send_header("Cache-Control", "no-store"); self.end_headers(); return
            except Exception as e:
                return self.page(400, f"<meta name=viewport content='width=device-width'><body style='font-family:sans-serif;background:#0b1020;color:#fff;padding:30px;text-align:center'><h2>❌ {html.escape(str(e)[:200])}</h2>")
        if p == "/api/pulse/meta/callback":
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                import meta; msg = "✅ " + html.escape(meta.callback(qs)) + " connect ho gaya!"
            except Exception as e: msg = "❌ " + html.escape(str(e)[:300])
            return self.page(200, f"<meta name=viewport content='width=device-width'><body style='font-family:sans-serif;background:#0b1020;color:#fff;padding:30px;text-align:center'><h2>{msg}</h2><p><a style='color:#7dd3fc' href='../../../ui'>CreatorPulse par wapas jaiye</a></p>")
        if p.startswith("/api/pulse/"): return self.pulse("GET")
        if p == "/api/pack": return self.pack()
        if p == "/api/remote/claim": return self.remote_claim()
        if p == "/api/remote/peek": return self.remote_peek()
        if p == "/api/remote/art": return self.remote_art()
        if p == "/api/pictures": return self.pictures()
        if p in ("/", "/api/status"): return self.j(200, status())
        if p == "/api/art_thumb": return self.art_thumb()
        if p == "/api/preview": return self.preview()
        if p.startswith("/out/") and ".." not in p: return super().do_GET()
        self.j(404, {"error": "not found"})
    def gh(self):
        a = self.headers.get("Authorization", "")
        return gh_claims(a[7:].strip() if a.lower().startswith("bearer ") else "")
    def remote_claim(self):
        c = self.gh()
        if not c: return self.j(403, {"error": "github token rejected"})
        with LOCK:
            STATE["remote_seen"] = time.time()
            q = {id(r): j for j, r in STATE.get("remote", {}).items() if r["status"] == "waiting"}
            wait = [(q[id(r)], r) for r in in_turn([r for r in STATE["remote"].values() if id(r) in q] if q else []) if pictures_ready(r)]
            if not wait: save_state(STATE); return self.j(200, {"spec": None, "later": len(q)})  # later = videos whose pictures are still being made
            job, r = wait[0]; r.update(status="claimed", t=time.time(), tries=r["tries"] + 1, run=c.get("run_id")); save_state(STATE)
        log("REMOTE claimed", job, "run", c.get("run_id"))
        return self.j(200, {"spec": r["spec"]})
    def preview(self):
        """let Nitesh watch/listen to a song video before it is planned: ?v=show-bhajan_01&f=short.mp4"""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        v, f = (q.get("v") or [""])[0], (q.get("f") or ["video.mp4"])[0]
        if not re.fullmatch(r"show-bhajan_\d+|fc-[a-z0-9]{1,16}", v) or f not in ("video.mp4", "short.mp4", "thumbnail.jpg"): return self.j(400, {"error": "bad"})
        path = os.path.join(OUT, v, f)
        if not os.path.exists(path): return self.j(404, {"error": "no file"})
        size = os.path.getsize(path); ctype = "image/jpeg" if f.endswith(".jpg") else "video/mp4"
        rng = self.headers.get("Range"); a, b = 0, size - 1
        m = re.match(r"bytes=(\d*)-(\d*)", rng or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1): a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else size - 1
            else: a = size - int(m.group(2))
            b = min(b, size - 1); self.send_response(206); self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        else: self.send_response(200)
        self.send_header("Content-Type", ctype); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(b - a + 1)); self.end_headers()
        with open(path, "rb") as fh:
            fh.seek(a); left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 16, left))
                if not chunk: break
                self.wfile.write(chunk); left -= len(chunk)
    # ---------- FunnCut 16 Ultra ----------
    def fc_post(self, body):
        if not self.pin_ok(body): return self.j(403, {"error": "PIN galat hai"})
        p = self.path.split("?")[0]
        import funncut
        try:
            if p == "/api/fc/plan":  # Gemini can take minutes; the web proxy waits 60 s at most, so this runs in the background
                if body.get("task"):
                    t = FC_TASKS.get(str(body["task"]))
                    return self.j(200, t or {"state": "error", "error": "task nahi mila"})
                tid = uuid_hex()[:10]; FC_TASKS[tid] = {"state": "running"}
                args = (str(body.get("topic", ""))[:300] or "GLOBAL FUNN AI", float(body.get("minutes") or 3), body.get("style") or "cinematic",
                        body.get("voice") or "female", str(body.get("channel") or "GLOBAL FUNN")[:60])
                def work():
                    try: FC_TASKS[tid] = {"state": "done", "project": funncut.plan(*args)}
                    except Exception as e: FC_TASKS[tid] = {"state": "error", "error": str(e)[:300]}
                threading.Thread(target=work, daemon=True).start()
                return self.j(200, {"task": tid})
            if p == "/api/fc/voice":
                import katha, io, soundfile as sf
                a = katha.tts(str(body.get("text", ""))[:300] or "नमस्ते", funncut.VOICES.get(body.get("voice"), "hf_alpha"), float(body.get("speed") or .97))
                b = io.BytesIO(); sf.write(b, a, katha.SR, format="WAV"); b = b.getvalue()
                self.send_response(200); self.send_header("Content-Type", "audio/wav"); self.send_header("Content-Length", str(len(b))); self.end_headers()
                self.wfile.write(b); return
            if p == "/api/fc/upload":  # own photo for a scene, in chunks (the web proxy takes ~4 MB per request)
                import base64, io
                mid = re.sub(r"[^0-9a-f]", "", str(body.get("mid", "")))[:12] or uuid_hex()[:12]
                idx, tot = int(body.get("idx", 0)), int(body.get("total", 1))
                if not (0 <= idx < tot <= 12): return self.j(400, {"error": "file bahut badi (max ~30 MB)"})
                tmp = f"{WORK}/up_{mid}.part"; os.makedirs(WORK, exist_ok=True)
                with open(tmp, "ab" if idx else "wb") as fh: fh.write(base64.b64decode(body.get("data", "")))
                if idx + 1 < tot: return self.j(200, {"mid": mid, "next": idx + 1})
                d = os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"); os.makedirs(d, exist_ok=True)
                head = open(tmp, "rb").read(16)
                if b"ftyp" in head or head[:4] in (b"\x1aE\xdf\xa3",) or str(body.get("name", "")).lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".3gp")):
                    # video clip: normalise to 1440x810 30 fps, max 60 s, no sound (the narration is the sound)
                    out = f"{d}/m_{mid}.mp4"
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-t", "60", "-an", "-vf",
                                    "scale=1440:810:force_original_aspect_ratio=increase,crop=1440:810,fps=30,format=yuv420p",
                                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", out], check=True, timeout=900)
                    os.remove(tmp)
                    return self.j(200, {"mid": mid, "media": f"video:m_{mid}"})
                from PIL import Image, ImageOps
                im = ImageOps.exif_transpose(Image.open(tmp)).convert("RGB"); im.thumbnail((2400, 2400))
                im.save(f"{d}/m_{mid}.jpg", quality=92); os.remove(tmp)
                return self.j(200, {"mid": mid, "media": f"media:m_{mid}", "w": im.width, "h": im.height})
            if p == "/api/fc/render":
                proj = funncut.clean_project(body.get("project") or {})
                known = {c["slot"] for c in pulse.slots()}
                sl = [s for s in (body.get("slots") or []) if s in known] or ["gf"]
                os.makedirs(FC_DIR, exist_ok=True)
                json.dump({"project": proj, "slots": sl, "t": time.time()}, open(f"{FC_DIR}/{proj['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)
                job = "fc:" + proj["id"]
                with LOCK:
                    shutil.rmtree(f"{OUT}/fc-{proj['id']}", ignore_errors=True)
                    if job not in STATE["queue"]: STATE["queue"].append(job)
                    STATE.setdefault("fc", {})[proj["id"]] = {"title": proj["title"], "slots": sl, "t": time.time(), "scenes": len(proj["scenes"])}
                    save_state(STATE)
                return self.j(200, {"ok": True, "id": proj["id"], "job": job, "queue_pos": STATE["queue"].index(job) + 1})
        except Exception as e:
            return self.j(400, {"error": str(e)[:300]})
        return self.j(404, {"error": "not found"})
    # ---------- Control Center (engine + pipelines + AI quota, one screen) ----------
    def cc_overview(self):
        if not self.pin_ok(): return self.j(403, {"error": "PIN galat hai"})
        st = status(); ps = pulse.posts(); today = now().strftime("%Y-%m-%d")
        names = {c["slot"]: c.get("name", c["slot"]) for c in pulse.slots()}
        ch = {}
        for p in ps:
            c = ch.setdefault(p["slot"], {"name": names.get(p["slot"], p["slot"]), "today": 0, "scheduled": 0, "failed": 0, "next": None})
            if p["status"] == "uploaded" and str(p.get("uploaded_at") or p.get("publish_at", ""))[:10] == today: c["today"] += 1
            if p["status"] in ("scheduled", "due"):
                c["scheduled"] += 1
                if not c["next"] or p.get("publish_at", "") < c["next"]: c["next"] = p.get("publish_at")
            if p["status"] == "failed": c["failed"] += 1
        mv = (st.get("movie") or {}).get("week") or {}
        kag = sum(float((d.get("progress") or {}).get("minutes") or 0) for d in mv.get("days", []))
        kag += float((st.get("images") or {}).get("week_min") or 0)
        quota_until = str(pulse.QUOTA.get("until")) if hasattr(pulse, "QUOTA") else None
        gem = None
        try:
            import movie; gem = movie.GOOD_MODEL[0] if movie.GOOD_MODEL else None
        except Exception: pass
        s = pulse.settings()
        return self.j(200, {
            "now": st["now"], "queue": st["queue"], "running": st["running"], "errors": st["errors"], "disk": st.get("disk"), "remote": st.get("remote"),
            "channels": ch, "movie": {"title": mv.get("title"), "days": [{k: d.get(k) for k in ("day", "date", "state")} | {"shots": (d.get("progress") or {}).get("made_today")} for d in mv.get("days", [])]},
            "songs": st.get("songs"), "images": st.get("images"), "keys": st.get("keys"), "youtube_quota_hold_until": quota_until,
            "ai": {"gemini_model_working": gem, "kaggle_gpu_min_week": round(kag), "kaggle_gpu_limit_min": 1800},
            "autopilots": {"topics_per_day": os.environ.get("PER_DAY", "2"), "fc_per_day": s.get("fc_per_day") or "2", "songs_autoplan": s.get("songs_autoplan") or "on",
                           "img_week_min": s.get("img_week_min") or "360", "auto_hour": AUTO_HOUR},
            "funncut": [{"id": k, **v} for k, v in sorted(STATE.get("fc", {}).items(), key=lambda x: -x[1]["t"])[:8]],
            "social": _social(), "brief": _brief(), "live": _live(), "log": list(LOGS)[-150:]})
    def cc_action(self, body):
        if not self.pin_ok(body): return self.j(403, {"error": "PIN galat hai"})
        a, job = str(body.get("a", "")), str(body.get("job", ""))[:120]
        with LOCK:
            if a == "retry":
                STATE["errors"].pop(job, None)
                if job and job not in STATE["queue"]: STATE["queue"].append(job)
            elif a == "clear_error": STATE["errors"].pop(job, None)
            elif a == "unqueue":
                if job in STATE["queue"] and STATE.get("running") != job: STATE["queue"].remove(job)
            elif a == "top":
                if job in STATE["queue"] and STATE.get("running") != job: STATE["queue"].remove(job); STATE["queue"].insert(1 if STATE.get("running") else 0, job)
            elif a == "local":  # a GitHub render that hangs: make it here
                r = STATE.get("remote", {}).get(job)
                if r: r["status"] = "local"
            elif a == "autopilot":
                threading.Thread(target=lambda: (LOCK.acquire(), fc_autopilot(now().strftime("%Y-%m-%d")), LOCK.release()), daemon=True).start()
            else: return self.j(400, {"error": "unknown action"})
            save_state(STATE)
        log("CONTROL", a, job)
        return self.j(200, {"ok": True, "queue": STATE["queue"]})
    # ---------- Movie reviews: trailer + cast photos added by the owner ----------
    def review_list(self):
        if not self.pin_ok(): return self.j(403, {"error": "PIN galat hai"})
        art = os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"); out = []; lib = {k.lower(): x for k, x in actor_photos().items()}
        for fid, v in sorted(STATE.get("reviews", {}).items(), key=lambda x: -x[1].get("t", 0))[:15]:
            try: pr = json.load(open(review_file(fid), encoding="utf-8"))["project"]
            except Exception: continue
            job = "fc:" + fid; name = "fc-" + fid; kit = pr.get("kit") or {}
            posts = [p for p in pulse.posts() if p.get("src", "").startswith(name + "/")]
            up = next((p for p in posts if p["kind"] == "long" and p.get("yt_id")), None)
            r = STATE.get("remote", {}).get(job)
            st = ("uploaded" if up else "planned" if posts else "error" if job in STATE["errors"] else "ready" if os.path.exists(f"{OUT}/{name}/meta.json")
                  else "rendering" if (r and r["status"] == "claimed") or STATE.get("running") == job else "queued" if r or job in STATE["queue"] else "waiting")
            out.append({"id": fid, "title": pr["film"]["title"], "state": st, "yt": up and up["yt_id"], "error": STATE["errors"].get(job, "")[-160:],
                        "poster": kit.get("poster") or "", "auto_at": v.get("auto_at"), "old": review_old(fid), "minutes": round((pr.get("words") or 0) / 138, 1),
                        "cast": [{"t": i["t"], "en": i["en"], "photo": (kit.get("photos") or {}).get(i["en"]) or lib.get(i["en"].lower(), "")} for s in pr["scenes"] if s["kind"] == "cast" for i in s["items"]]})
        return self.j(200, {"reviews": out})
    def review_pic(self):
        """small picture of one added photo or trailer face"""
        if not self.pin_ok(): return self.j(403, {"error": "PIN galat hai"})
        m = re.fullmatch(r"media:(m_[0-9a-f]{12})", (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("m") or [""])[0]); f = m and os.path.join(os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"), m.group(1) + ".jpg")
        if not f or not os.path.exists(f): return self.j(404, {"error": "photo nahi mili"})
        import io
        from PIL import Image
        im = Image.open(f).convert("RGB"); im.thumbnail((220, 220)); b = io.BytesIO(); im.save(b, "JPEG", quality=82); b = b.getvalue()
        self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def review_post(self, body):
        if not self.pin_ok(body): return self.j(403, {"error": "PIN galat hai"})
        import base64
        p = self.path.split("?")[0]; fid = str(body.get("id", ""))
        if not re.fullmatch(r"rv[0-9a-f]{8}b", fid) or not os.path.exists(review_file(fid)): return self.j(404, {"error": "review nahi mila"})
        try:
            if p == "/api/review/make":
                if review_old(fid): return self.j(400, {"error": "Is review ki lambi script ban rahi hai, 10-20 minute baad dabaiye"})
                if any(x.get("src", "").startswith(f"fc-{fid}/") for x in pulse.posts()): return self.j(400, {"error": "Ye review pehle hi upload mein lag chuka hai"})
                review_make(fid); return self.j(200, {"ok": True})
            if p != "/api/review/upload": return self.j(404, {"error": "not found"})
            mid = re.sub(r"[^0-9a-f]", "", str(body.get("mid", "")))[:12]; mid = mid if len(mid) == 12 else uuid_hex()[:12]
            idx, tot, who = int(body.get("idx", 0)), int(body.get("total", 1)), str(body.get("who", ""))[:50]
            if not (0 <= idx < tot <= 90): return self.j(400, {"error": "File bahut badi hai"})
            os.makedirs(WORK, exist_ok=True); tmp = f"{WORK}/rk_{mid}.part"
            with open(tmp, "ab" if idx else "wb") as fh: fh.write(base64.b64decode(body.get("data", "")))
            if idx + 1 < tot: return self.j(200, {"mid": mid})
            art = os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"); os.makedirs(art, exist_ok=True)
            if who:  # cast photo
                from PIL import Image, ImageOps
                im = ImageOps.exif_transpose(Image.open(tmp)).convert("RGB"); im.thumbnail((1200, 1200)); im.save(f"{art}/m_{mid}.jpg", quality=92); os.remove(tmp)
            else: os.remove(tmp); return self.j(400, {"error": "Sirf photo daaliye"})
            with LOCK:
                d = json.load(open(review_file(fid), encoding="utf-8")); kit = d["project"].setdefault("kit", {})
                if who == "poster": kit["poster"] = f"media:m_{mid}"
                else:
                    kit.setdefault("photos", {})[who] = f"media:m_{mid}"; a = actor_photos(); a[who] = f"media:m_{mid}"; t = DATA + "/pulse/actor_photos.json"
                    json.dump(a, open(t + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(t + ".tmp", t)
                review_save(fid, d)
            return self.j(200, {"mid": mid, "ok": True})
        except Exception as e: return self.j(400, {"error": str(e)[:300]})
    def fc_list(self):
        if not self.pin_ok(): return self.j(403, {"error": "PIN galat hai"})
        out = []
        for fid, v in sorted(STATE.get("fc", {}).items(), key=lambda x: -x[1]["t"])[:20]:
            job = "fc:" + fid; name = "fc-" + fid
            if os.path.exists(f"{OUT}/{name}/meta.json"): st = "ready"
            elif STATE.get("running") == job: st = "rendering (VPS)"
            elif job in STATE.get("remote", {}): st = "rendering (GitHub)"
            elif job in STATE["queue"]: st = f"queue #{STATE['queue'].index(job) + 1}"
            elif job in STATE["errors"]: st = "error: " + STATE["errors"][job][-160:]
            else: st = "done/cleaned"
            planned = [x["slot"] for x in pulse.posts() if x.get("src", "").startswith(name + "/")]
            out.append({**v, "id": fid, "state": st, "planned": sorted(set(planned)),
                        "preview": f"/pulse/api/preview?v={name}&f=video.mp4" if st == "ready" else None})
        return self.j(200, {"projects": out, "channels": [{"slot": c["slot"], "name": c.get("name", c["slot"])} for c in pulse.slots()]})
    def fc_art(self):
        """AI picture for one scene (own factory cache first, then Cloudflare/Gemini/Pollinations), small preview"""
        if not self.pin_ok(): return self.j(403, {"error": "PIN galat hai"})
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        import funncut, aiart
        prompt = (q.get("p") or [""])[0][:600]; style = funncut.STYLES.get((q.get("s") or ["cinematic"])[0], funncut.STYLES["cinematic"])
        if prompt.startswith("media:"): style = ""
        if prompt.startswith("video:m_"):
            vf = os.path.join(os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"), prompt[6:20] + ".mp4"); jf = vf[:-4] + "_p.jpg"
            if os.path.exists(vf) and not os.path.exists(jf): subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", vf, "-frames:v", "1", "-vf", "scale=640:-2", jf])
            if not os.path.exists(jf): return self.j(404, {"error": "video nahi mila"})
            b = open(jf, "rb").read(); self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if not prompt: return self.j(400, {"error": "prompt chahiye"})
        f = aiart.fetch(f"{prompt}, {style}" if style else prompt, 1344, 768)
        if not f: return self.j(503, {"error": "tasveer abhi nahi bani (AI limit) — render ke waqt fir koshish hogi"})
        from PIL import Image; import io
        im = Image.open(f); im.thumbnail((640, 640)); b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=84); b = b.getvalue()
        self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def art_thumb(self):
        """small preview of one of our own factory images (public art, no secrets): ?k=f_... or ?n=0 for the newest"""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query); d = os.environ.get("GF_AIART") or os.path.join(DATA, "aiart")
        k = (q.get("k") or [""])[0]
        if not re.fullmatch(r"f_[0-9a-f]{18}", k):
            fs = sorted(glob.glob(d + "/f_*.jpg"), key=os.path.getmtime, reverse=True)
            n = int((q.get("n") or ["0"])[0] or 0)
            if n >= len(fs): return self.j(404, {"error": "no image"})
            k = os.path.basename(fs[n])[:-4]
        f = os.path.join(d, k + ".jpg")
        if not os.path.exists(f): return self.j(404, {"error": "no image"})
        from PIL import Image; import io
        im = Image.open(f); im.thumbnail((640, 640)); b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=82); b = b.getvalue()
        self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def pictures(self):
        """the 6 newest pictures of our own factory on one sheet, to look at their quality; ?n=0..5 = one of them in full size"""
        import cv2, numpy as np
        fs = sorted(glob.glob((os.environ.get("GF_AIART") or os.path.join(DATA, "aiart")) + "/f_*.jpg"), key=os.path.getmtime)
        fs = [f for f in fs if not f.endswith(".x4.jpg")][-6:]
        who = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("d") or [""])[0]
        if who:  # ?d=Vishnu: the mantra pictures of one deity
            import show, aiart
            if who not in show.IDOL: return self.j(404, {"error": "no such deity"})
            fs = [f"{aiart.CACHE}/{aiart.pkey(aiart.clear(a.format(d=show.IDOL[who]) + show.JAAP_STYLE), 1344, 768)}.jpg" for a in show.JAAP_ART]; fs = [f for f in fs if os.path.exists(f)][:6]
        n = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("n") or [""])[0]
        if not fs: return self.j(404, {"error": "no pictures"})
        if n.isdigit() and int(n) < len(fs): b = open(fs[int(n)], "rb").read()
        else:
            t = [cv2.resize(cv2.imread(f), (784, 448), interpolation=cv2.INTER_AREA) for f in fs]; t += [np.zeros_like(t[0])] * (6 - len(t))
            b = cv2.imencode(".jpg", np.vstack([np.hstack(t[i:i + 2]) for i in (0, 2, 4)]), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()
        self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def remote_art(self):
        """our own factory image for a GitHub render (GitHub-signed token only)"""
        if not self.gh(): return self.j(403, {"error": "github token rejected"})
        k = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("k") or [""])[0]
        if not re.fullmatch(r"f_[0-9a-f]{18}|m_[0-9a-f]{12}", k): return self.j(400, {"error": "bad key"})
        ext = "mp4" if (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("ext") or [""])[0] == "mp4" and k.startswith("m_") else "jpg"
        f = os.path.join(os.environ.get("GF_AIART") or os.path.join(DATA, "aiart"), k + "." + ext)
        if not os.path.exists(f): return self.j(404, {"error": "no image"})
        b = open(f, "rb").read(); self.send_response(200); self.send_header("Content-Type", "video/mp4" if ext == "mp4" else "image/jpeg")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def remote_peek(self):
        if not self.gh(): return self.j(403, {"error": "github token rejected"})
        with LOCK:
            STATE["remote_seen"] = time.time(); save_state(STATE)
            w = [r for r in STATE.get("remote", {}).values() if r["status"] == "waiting"]
            n = len(w) if any(pictures_ready(r) for r in w) else 0  # one is ready: all workers come, and wait a while for the next pictures
        return self.j(200, {"waiting": n})
    def remote_result(self):
        c = self.gh()
        if not c: return self.j(403, {"error": "github token rejected"})
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        job, name = (qs.get("job") or [""])[0], (qs.get("name") or [""])[0]
        n = int(self.headers.get("Content-Length", "0") or 0)
        r = STATE.get("remote", {}).get(job)
        if not r or r["status"] != "claimed": return self.j(409, {"error": "job is not claimed"})
        if not re.fullmatch(r"[\w.-]{1,120}", name) or name.startswith("."): return self.j(400, {"error": "bad name"})
        if n <= 0 or n > 4e9 or shutil.disk_usage(DATA).free < n * 2.2 + 1e9: return self.j(507, {"error": "no space"})
        tmp = f"{WORK}/remote_{uuid_hex()}"; os.makedirs(tmp)
        try:
            with open(tmp + "/r.zip", "wb") as fh:
                left = n
                while left > 0:
                    b = self.rfile.read(min(1 << 20, left))
                    if not b: raise RuntimeError("upload cut short")
                    fh.write(b); left -= len(b)
            import zipfile
            with zipfile.ZipFile(tmp + "/r.zip") as z:
                for m in z.namelist():
                    if not m.startswith(name + "/") or ".." in m.split("/") or m.startswith("/"): raise RuntimeError("unsafe zip entry " + m[:80])
                z.extractall(tmp + "/x")
            dst = f"{OUT}/{name}"
            shutil.rmtree(dst, ignore_errors=True); shutil.move(f"{tmp}/x/{name}", dst)
        except Exception as e:
            shutil.rmtree(tmp, ignore_errors=True); log("REMOTE ingest fail", job, e)
            return self.j(400, {"error": str(e)[:200]})
        shutil.rmtree(tmp, ignore_errors=True)
        with LOCK: STATE["remote"].pop(job, None); STATE["errors"].pop(job, None); save_state(STATE)
        log("REMOTE done", job, "->", name)
        post_job(r["spec"], name)
        return self.j(200, {"ok": True})
    def remote_fail(self, body):
        c = self.gh()
        if not c: return self.j(403, {"error": "github token rejected"})
        job = str(body.get("job", ""))
        with LOCK:
            r = STATE.get("remote", {}).get(job)
            if r: r["status"] = "local"; save_state(STATE)
        log("REMOTE failed, will render here", job, str(body.get("error", ""))[:200])
        return self.j(200, {"ok": True})
    def do_POST(self):
        if self.path.startswith("/research"): return self.research("POST")
        if self.path.split("?")[0] == "/api/remote/result": return self.remote_result()
        try: body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0") or 0)) or b"{}")
        except Exception: body = {}
        if self.path.startswith("/api/pulse/"): return self.pulse("POST", body)
        if self.path.split("?")[0] == "/api/remote/fail": return self.remote_fail(body)
        if self.path.split("?")[0].startswith("/api/fc/"): return self.fc_post(body)
        if self.path.split("?")[0].startswith("/api/review/"): return self.review_post(body)
        if self.path.split("?")[0] == "/api/cc/action": return self.cc_action(body)
        if self.path.split("?")[0] != "/api/make": return self.j(404, {"error": "not found"})
        if not self.pin_ok(body): return self.j(403, {"error": "PIN galat hai"})
        tid = str(body.get("id", ""))
        job = str(body.get("job", ""))
        if re.fullmatch(r"(show|bgm):[A-Za-z0-9]+:\d{4}-\d\d-\d\d:\d:[a-z]+", job):  # manual extra show/BGM
            with LOCK:
                if job not in STATE["queue"]: STATE["queue"].append(job); save_state(STATE)
            return self.j(200, {"ok": True, "queue": STATE["queue"]})
        if not any(t["id"] == tid for t in topics()): return self.j(400, {"error": "topic nahi mila"})
        with LOCK:
            if tid not in STATE["queue"]:
                if made(tid): shutil.rmtree(f"{OUT}/{tid}", ignore_errors=True)
                STATE["queue"].append(tid); save_state(STATE)
        self.j(200, {"ok": True, "queue": STATE["queue"]})


if __name__ == "__main__":
    sys.stdout = _Tee(sys.stdout)
    try: roman_scripts(); roman_uploaded()
    except Exception as e: log("roman scripts", e)
    sys.modules["runner"] = sys.modules["__main__"]  # redo.py works with this very process, not with a second copy
    threading.Thread(target=roman_redo, daemon=True).start()
    threading.Thread(target=redo_loop, daemon=True).start()
    def _redress():
        time.sleep(90)
        try: redress_waiting()
        except Exception as e: log("redress", e)
    threading.Thread(target=_redress, daemon=True).start()
    threading.Thread(target=worker, daemon=True).start()
    pulse.start()
    log("studio up on", PORT, "topics", len(topics()))
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()

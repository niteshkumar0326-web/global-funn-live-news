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


def now(): return datetime.datetime.now(IST)
def log(*a): print(now().strftime("%d %b %H:%M:%S"), *a, flush=True)


def load_state():
    try: return json.load(open(STATE_F))
    except Exception: return {"queue": [], "running": None, "last_auto": "", "errors": {}}


def save_state(s):
    tmp = STATE_F + ".tmp"; json.dump(s, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, STATE_F)


STATE = load_state(); STATE["running"] = None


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
    return p.stdout


def cine(out):
    """cinematic finishing pass (camera moves, cut punches, film look, SFX) on a finished output folder"""
    if os.environ.get("CINE", "1") != "1": return
    try: run([sys.executable, "cine.py", out], "cine " + os.path.basename(out))
    except Exception as e: log("cine skipped", e)


def make(meta):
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
    try: pulse.on_video_made(tid, only=os.environ.get("TOPIC_SLOT", "gf"))
    except Exception as e: log("pulse autoplan", e)


def make_bgm(job):
    parts = job.split(":"); slot, day = parts[1], parts[2]; k = parts[3] if len(parts) > 3 else "0"
    pre = parts[4] if len(parts) > 4 else BGM.get(slot, "bhakti")
    out = f"{OUT}/bgm-{slot}-{day}-{k}"; seed = abs(hash((slot, day, k))) % (1 << 30)
    run([sys.executable, "bgm.py", pre, out, str(seed), BGM_MIN], "bgm " + slot)
    cine(out)
    try: pulse.autoplan(slot, os.path.basename(out))
    except Exception as e: log("bgm plan", e)


def sync_content():
    """pull new episode/series scripts written after deploy (content only; code needs a restart)"""
    try:
        subprocess.run(["git", "-C", "/tmp/repo", "pull", "-q", "--depth", "1"], timeout=120, check=True)
        for d in ("episodes", "series"):
            src = f"/tmp/repo/tools/gfstudio/{d}"
            if os.path.isdir(src): shutil.copytree(src, f"{APP}/{d}", dirs_exist_ok=True)
        log("content synced")
    except Exception as e: log("sync fail", e)


SERIES_ORDER = ["ramayan", "mandir", "gita"]


def next_series():
    used = set(STATE.setdefault("katha_used", {}).values())
    k = STATE.get("katha_turn", 0)
    for i in range(len(SERIES_ORDER)):
        name = SERIES_ORDER[(k + i) % len(SERIES_ORDER)]
        for f in sorted(glob.glob(f"{APP}/series/{name}_*.py")):
            if os.path.basename(f) not in used:
                STATE["katha_turn"] = (k + i + 1) % len(SERIES_ORDER); return f
    return None


def next_episode():
    used = set(STATE.setdefault("toon_used", {}).values())
    for f in sorted(glob.glob(APP + "/episodes/ep*.py")):
        if os.path.basename(f) not in used: return f
    return None


def make_show(job):
    _, slot, day, k, kind = job.split(":")
    c = next((x for x in pulse.slots() if x["slot"] == slot), None)
    if not c: raise RuntimeError("channel nahi mila " + slot)
    if kind == "katha":
        ep = next_series()
        if not ep: log("katha: koi naya episode nahi — mantra jaap banega"); kind = "bhakti"
        else:
            out = f"{OUT}/show-{slot}-{day}-{k}"
            run([sys.executable, "katha.py", ep, out, c["name"]], "katha " + slot)
            cine(out)
            STATE["katha_used"][os.path.basename(out)] = os.path.basename(ep); save_state(STATE)
            try: pulse.autoplan(slot, os.path.basename(out))
            except Exception as e: log("katha plan", e)
            return
    if kind == "toon":
        ep = next_episode()
        if not ep: log("toon: naya episode nahi bacha — episodes/ mein kahani jodiye"); return
        out = f"{OUT}/show-{slot}-{day}-{k}"
        run([sys.executable, "toon.py", ep, out, c["name"]], "toon " + slot)
        cine(out)
        STATE["toon_used"][os.path.basename(out)] = os.path.basename(ep); save_state(STATE)
        try: pulse.autoplan(slot, os.path.basename(out))
        except Exception as e: log("toon plan", e)
        return
    out = f"{OUT}/show-{slot}-{day}-{k}"; dn = (datetime.date.fromisoformat(day) - datetime.date(2026, 12, 1)).days * 2 + int(k)
    seed = zlib.crc32(f"{slot}{day}{k}".encode()) % (1 << 30)
    run([sys.executable, "show.py", kind, out, str(seed), str(dn), c["name"]], "show " + slot)
    cine(out)
    try: pulse.autoplan(slot, os.path.basename(out))
    except Exception as e: log("show plan", e)


def cleanup(days=None):
    cut = time.time() - (KEEP_DAYS if days is None else days) * 86400; keep = {p.get("src", "").split("/")[0] for p in pulse.posts() if p["status"] in ("scheduled", "due")}
    for d in glob.glob(OUT + "/bgm-*") + glob.glob(OUT + "/show-*"):
        if os.path.getmtime(d) < cut and os.path.basename(d) not in keep: shutil.rmtree(d, ignore_errors=True)


def disk_guard():
    """keep the VPS disk from filling up: below 4 GB free, delete uploaded music/show folders older than a day and old
    Filmora packs; below 1.5 GB, hold new renders (the queue waits) instead of failing them half-way"""
    free = shutil.disk_usage(DATA).free / 1e9
    if free < 4:
        log(f"disk low ({free:.1f} GB free): cleaning")
        try: cleanup(days=1)
        except Exception as e: log("cleanup", e)
        for z in glob.glob(OUT + "/*/filmora_pack.zip"):
            if os.path.getmtime(z) < time.time() - 86400: os.remove(z)
        _DISK["t"] = 0
        free = shutil.disk_usage(DATA).free / 1e9
    return free >= 1.5


def worker():
    while True:
        try:
            with LOCK:
                # daily auto topic
                today = now().strftime("%Y-%m-%d")
                if now().hour >= AUTO_HOUR and STATE.get("last_auto") != today:
                    sync_content()
                    per = int(os.environ.get("PER_DAY", "2"))
                    todo = [t["id"] for t in topics() if not made(t["id"]) and t["id"] not in STATE["queue"] and t["id"] not in STATE["errors"]][:per]
                    for nxt in todo: STATE["queue"].append(nxt); log("AUTO queued", nxt)
                    cap = int(os.environ.get("BACKLOG", "9")); spd = int(os.environ.get("SHOW_PER_DAY", "1"))
                    for c in pulse.slots():
                        nm = (c.get("niche", "") + " " + c["name"]).lower()
                        if not pulse.token(c["slot"]): continue
                        pend = [p for p in pulse.posts() if p["slot"] == c["slot"] and p["status"] in ("scheduled", "due")]
                        show = "katha" if ("julie" in nm and "bhakti" in nm) else "bhakti" if "bhakti" in nm else "toon" if "comedy" in nm else ""
                        if show not in os.environ.get("SHOW_KINDS", "bhakti,toon,katha").split(","): show = ""
                        if show and c["slot"] != os.environ.get("TOPIC_SLOT", "gf") and sum(p["kind"] == "long" for p in pend) < cap:
                            for k in range(int(os.environ.get("KATHA_PER_DAY", "3")) if show == "katha" else spd): STATE["queue"].append(f"show:{c['slot']}:{today}:{k}:{show}")
                        if sum(p["kind"] == "bgm" for p in pend) >= cap: continue
                        pre = c.get("bgm") or BGM.get(c["slot"]) or ("bhakti" if "bhakti" in nm else "comedy" if "comedy" in nm else "focus" if ("tech" in nm or "ai" in nm.split()) else "")
                        if pre:
                            for k in range(3 if show == "katha" else per): STATE["queue"].append(f"bgm:{c['slot']}:{today}:{k}:{pre}")
                    try: cleanup()
                    except Exception as e: log("cleanup", e)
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
            meta = None if job.startswith(("bgm:", "show:")) else next((t for t in topics() if t["id"] == job), None)
            try:
                if job.startswith("bgm:"): make_bgm(job)
                elif job.startswith("show:"): make_show(job)
                elif meta: make(meta)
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
    ts = [{"id": t["id"], "topic": t.get("topic", t.get("title", "")), "made": made(t["id"])} for t in topics()]
    return {"now": now().isoformat(timespec="minutes"), "auto_hour": AUTO_HOUR, "pin_required": bool(PIN),
            "queue": STATE["queue"], "running": STATE["running"], "errors": STATE["errors"], "disk": disk(), "topics": ts, "videos": vids}


PACK_LOCK, PACK_BUSY = threading.Lock(), set()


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
        if p in ("/ui", "/ui/", "/app"):
            return self.page(200, open(os.path.join(APP, "web", "pulse.html"), encoding="utf-8").read())
        if p == "/api/pulse/oauth/callback":
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try: msg, ok = "✅ " + html.escape(pulse.oauth_callback(qs)) + " connect ho gaya!", True
            except Exception as e: msg, ok = "❌ " + html.escape(str(e)[:300]), False
            return self.page(200, f"<meta name=viewport content='width=device-width'><body style='font-family:sans-serif;background:#0b1020;color:#fff;padding:30px;text-align:center'><h2>{msg}</h2><p><a style='color:#7dd3fc' href='../../../ui'>CreatorPulse par wapas jaiye</a></p>")
        if p.startswith("/api/pulse/"): return self.pulse("GET")
        if p == "/api/pack": return self.pack()
        if p in ("/", "/api/status"): return self.j(200, status())
        if p.startswith("/out/") and ".." not in p: return super().do_GET()
        self.j(404, {"error": "not found"})
    def do_POST(self):
        if self.path.startswith("/research"): return self.research("POST")
        try: body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0") or 0)) or b"{}")
        except Exception: body = {}
        if self.path.startswith("/api/pulse/"): return self.pulse("POST", body)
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
    threading.Thread(target=worker, daemon=True).start()
    pulse.start()
    log("studio up on", PORT, "topics", len(topics()))
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()

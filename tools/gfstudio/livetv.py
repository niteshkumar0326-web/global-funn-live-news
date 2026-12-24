"""GLOBAL FUNN Live News on the engine: runs the bulletin maker (tools/live_vps/maker_v3.py, 30-min rolling film-style
bulletin from the newsdesk) and the YouTube Live streamer as supervised child processes. The stream key is saved in
CreatorPulse Settings (yt_stream_key) and handed to the streamer only through its environment — never logged or shown."""
import os, sys, time, json, threading, subprocess
import pulse

LIVE = os.path.join(pulse.DATA, "live"); SRC = os.environ.get("LIVE_SRC", "/tmp/repo/tools/live_vps")
PROCS = {}


def log(*a): print("[livetv]", *a, flush=True)


def key(): return (pulse.settings().get("yt_stream_key") or "").strip()


def _spawn(name, script, extra):
    env = {**os.environ, "DATA_DIR": LIVE, "ENGINE_URL": "http://127.0.0.1:" + os.environ.get("PORT", "8090"), "EVERY_MIN": "30",
           "PYTHONPATH": SRC, **extra}
    return subprocess.Popen(["nice", "-n", "12", sys.executable, "-u", os.path.join(SRC, script)], cwd=SRC, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def _pump(name, p):
    for ln in p.stdout:
        ln = ln.rstrip()
        k = key()
        if k: ln = ln.replace(k, "***")
        if ln: print(f"[live {name}]", ln[:300], flush=True)


def worker():
    os.makedirs(LIVE, exist_ok=True)
    while True:
        try:
            live = str(pulse.settings().get("live_news") or "on").lower() not in ("0", "off", "no")
            for name, script in (("maker", "maker_v3.py"), ("streamer", "streamer.py")):
                on = live and (name == "maker" or bool(key()))  # the bulletin is made ahead, so it is ready the moment the key is saved
                p = PROCS.get(name)
                if on and (p is None or p.poll() is not None):
                    if p is not None: log(name, "exited", p.returncode, "- restarting")
                    extra = {"YT_STREAM_KEY": key()} if name == "streamer" else {}
                    PROCS[name] = q = _spawn(name, script, extra); threading.Thread(target=_pump, args=(name, q), daemon=True).start()
                    log(name, "started")
                elif not on and p is not None and p.poll() is None:
                    p.terminate(); log(name, "stopped (no stream key / live off)")
        except Exception as e: log("supervisor", e)
        time.sleep(30)


def start(): threading.Thread(target=worker, daemon=True).start()


def public():
    st = {}
    try: st = json.load(open(os.path.join(LIVE, "status.json"), encoding="utf-8"))
    except Exception: pass
    return {"key_saved": bool(key()), "maker": bool(PROCS.get("maker") and PROCS["maker"].poll() is None),
            "streamer": bool(PROCS.get("streamer") and PROCS["streamer"].poll() is None),
            "bulletin": {k: st.get(k) for k in ("updated", "minutes", "version")}, "stories": [s.get("head") for s in st.get("stories", [])][:20]}

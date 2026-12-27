# Global Movie Studio — daily Hindi cartoon movie, Kaggle CPU kernel (free, no GPU quota used).
# toonfilm_mgr.py pushes this file with CFG filled in (the day's screenplay). It fetches the engine code from GitHub,
# renders the ~1 hour film + Short + thumbnail with toonfilm.py, and leaves them in /kaggle/working for download.
CFG = {}  # <-- filled by movie.py

import os, sys, json, time, subprocess, shutil
T0 = time.time(); W = "/kaggle/working"; os.makedirs(W, exist_ok=True)
LOGF = open(f"{W}/run_log.txt", "a")
def log(*a):
    s = time.strftime("%H:%M:%S") + f" [{int(time.time() - T0)}s] " + " ".join(str(x) for x in a)
    print(s, flush=True); LOGF.write(s + "\n"); LOGF.flush()
def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(f"fail: {cmd}\n{r.stderr[-1500:]}")
    return r

try:
    log("cpus", os.cpu_count())
    if not shutil.which("ffmpeg"): sh("apt-get update -qq && apt-get install -y -qq ffmpeg", check=False)
    sh("ldconfig -p | grep -q libcairo.so.2 || (apt-get update -qq && apt-get install -y -qq libcairo2)", check=False)
    sh([sys.executable, "-m", "pip", "install", "-q", "-U", "cairocffi", "kokoro-onnx==0.6.1", "soundfile", "json-repair", "opencv-python-headless", "pillow"], check=False)
    from PIL import features; log("raqm", features.check("raqm"))
    br = CFG.get("branch", "live-news-v2")
    sh(f"rm -rf /tmp/repo && git clone -q --depth 1 --filter=blob:none --sparse -b {br} https://github.com/niteshkumar0326-web/global-funn-live-news /tmp/repo && cd /tmp/repo && git sparse-checkout set tools/gfstudio")
    app = "/tmp/repo/tools/gfstudio"; os.makedirs("/tmp/models", exist_ok=True)
    R = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
    sh(f"curl -sL -o /tmp/models/kokoro.onnx {R}/kokoro-v1.0.int8.onnx && curl -sL -o /tmp/models/voices.bin {R}/voices-v1.0.bin")
    json.dump(CFG["script"], open("/tmp/script.json", "w"), ensure_ascii=False)
    env = {**os.environ, "GF_APP": app, "GF_MODELS": "/tmp/models", "GF_DATA": "/tmp/gfdata", "OMP_NUM_THREADS": str(os.cpu_count() or 4),
           "TF_SCALE": str(CFG.get("scale", "1.5"))}
    log("render start")
    p = subprocess.Popen([sys.executable, "-u", "toonfilm.py", "/tmp/script.json", "/tmp/out"], cwd=app, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout: log(line.rstrip()[:300])
    p.wait()
    if p.returncode: raise RuntimeError(f"toonfilm exit {p.returncode}")
    for f in ("video.mp4", "short.mp4", "thumbnail.jpg", "meta.json", "progress.json"):
        if os.path.exists(f"/tmp/out/{f}"): shutil.move(f"/tmp/out/{f}", f"{W}/{f}")
    log("done", {f: round(os.path.getsize(f"{W}/{f}") / 1e6, 1) for f in os.listdir(W)})
except Exception as e:
    import traceback; log("ERROR", repr(e)[:500]); LOGF.write(traceback.format_exc()); LOGF.flush()
    json.dump({"error": repr(e)[:500]}, open(f"{W}/progress.json", "w"))
    raise

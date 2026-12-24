# GLOBAL FUNN AI — original devotional songs on Kaggle's free GPU with ACE-Step 1.5 (open source, MIT).
# CFG (filled by songs.py): {"songs": [{"id", "caption", "lyrics", "duration", "lang"}]}
CFG = {}  # <-- filled by songs.py
import os, sys, json, subprocess, time, glob, shutil
W = "/kaggle/working"; os.makedirs(f"{W}/songs", exist_ok=True)
LOG = open(f"{W}/run_log.txt", "a")
def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()
def sh(c, check=True):
    log("$", c[:160]); r = subprocess.run(c, shell=True, capture_output=True, text=True)
    if r.returncode and check: log(r.stdout[-1500:], r.stderr[-3000:]); raise RuntimeError("cmd fail: " + c[:80])
    return r
try:
    sh("curl -LsSf https://astral.sh/uv/install.sh | sh")
    os.environ["PATH"] = os.path.expanduser("~/.local/bin") + ":" + os.environ["PATH"]
    sh("git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git /tmp/ace")
    sh("cd /tmp/ace && uv sync -q")
    json.dump(CFG, open("/tmp/ace/cfg.json", "w"), ensure_ascii=False)
    open("/tmp/ace/gen_gf.py", "w").write(r'''
import json, os, sys, time, shutil
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
import types, torch
# T4 (pre-Ampere) gets float16 from ACE-Step and the music turns into NaN: make that choice float32 instead
import acestep.core.generation.handler.init_service_orchestrator as _orch
_t = types.ModuleType("torch_f32"); _t.__dict__.update(torch.__dict__); _t.float16 = torch.float32; _orch.torch = _t
cfg = json.load(open("/tmp/ace/cfg.json"))
dit = AceStepHandler(); dit.initialize_service(project_root="/tmp/ace", config_path="acestep-v15-turbo", device="cuda", offload_to_cpu=True)
print("ACE dtype:", dit.dtype, flush=True)
llm = LLMHandler()
try: llm.initialize(checkpoint_dir="/tmp/ace/checkpoints", lm_model_path="acestep-5Hz-lm-0.6B", backend="pt", device="cuda")
except Exception as e: print("LM init fail (continue without LM):", e, flush=True); llm = None
done = []
for s in cfg["songs"]:
    t0 = time.time()
    p = GenerationParams(caption=s["caption"], lyrics=s["lyrics"], duration=int(s.get("duration", 180)), vocal_language=s.get("lang", "hi"), seed=int(s.get("seed", -1)), inference_steps=8)
    r = generate_music(dit, llm, p, GenerationConfig(batch_size=int(s.get("takes", 2)), audio_format="flac"), save_dir=f"/tmp/ace/out/{s['id']}")
    if getattr(r, "error", None): print("FAIL", s["id"], r.error, r.status_message, flush=True); continue
    for k, a in enumerate(r.audios):
        shutil.copy(a["path"], f"/kaggle/working/songs/{s['id']}_take{k}.flac")
    done.append(s["id"]); print("song ok", s["id"], round(time.time() - t0), "s", flush=True)
json.dump(done, open("/kaggle/working/songs/done.json", "w"))
''')
    # T4 is pre-Ampere: float16 overflows to NaN in ACE-Step, so run in float32
    r = subprocess.run("cd /tmp/ace && ACESTEP_DTYPE=float32 .venv/bin/python gen_gf.py", shell=True, capture_output=True, text=True, env={**os.environ, "ACESTEP_DTYPE": "float32"})
    log(r.stdout[-4000:]); log(r.stderr[-4000:])
    for f in glob.glob(f"{W}/songs/*.flac"):  # small mp3s for the VPS
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f, "-b:a", "192k", f[:-5] + ".mp3"]); os.remove(f)
    log("songs:", sorted(os.path.basename(x) for x in glob.glob(f"{W}/songs/*")))
except Exception as e:
    import traceback; log("FATAL", traceback.format_exc())

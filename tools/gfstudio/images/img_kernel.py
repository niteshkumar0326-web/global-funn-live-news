# GLOBAL FUNN AI — own image factory on Kaggle's free T4 GPUs (no outside image service, no daily limit).
# Model 1: FLUX.2-klein-4B, model 2: Z-Image-Turbo (both Apache-2.0, open download, commercial use OK), one copy per GPU:
# text read first, then the picture model in bf16 (fp16 overflows) and the VAE in fp32 (a T4 has no bf16 convolutions).
# Model 3 (only if both fail): SDXL base + SDXL-Lightning 4-step (OpenRAIL++). FLUX.1-schnell went behind a login in 2026.
# CFG (filled by images.py): {"jobs": [{"id": "<key>", "prompt": "...", "w": 1568, "h": 896, "seed": 1}], "max_min": 150}
CFG = {}  # <-- filled by images.py
import os, sys, json, re, subprocess, time, glob, traceback
W = "/kaggle/working"; OUT = f"{W}/img"; os.makedirs(OUT, exist_ok=True)
LOG = open(f"{W}/run_log.txt", "a"); T0 = time.time()
def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()
def left_min(): return CFG.get("max_min", 150) - (time.time() - T0) / 60

subprocess.run("pip install -q -U diffusers transformers accelerate safetensors sentencepiece protobuf peft", shell=True)
import torch, numpy as np
from PIL import Image
jobs = [j for j in CFG.get("jobs", []) if not os.path.exists(f"{OUT}/{j['id']}.jpg")]
log("jobs", len(jobs), "gpus", torch.cuda.device_count())
done, engine = [], None


def good(img):
    a = np.asarray(img).astype(np.float32)
    return np.isfinite(a).all() and a.mean() > 8 and a.std() > 12


ABROAD = re.compile(r"\b(indian?|japan\w*|chin(?:a|ese)|korea\w*|americ\w*|usa|europ\w*|swed\w*|british|england|london|french|france|paris|german\w*|russia\w*|egypt\w*|africa\w*|arab\w*|greek|greece|roman|ital\w*|nepal\w*|tibet\w*)\b", re.I)
PEOPLE = re.compile(r"\b(people|person|crowd|wom[ae]n|m[ae]n|boys?|girls?|child(?:ren)?|family|mother|father|farmers?|students?|teachers?|priests?|kings?|queens?|sages?|saints?|devotees?|pilgrims?|friends?|worker\w*|tailor\w*|cook)\b", re.I)
def indian(p):
    """picture models drift to pagodas and East-Asian or western faces; anchor the look in India unless the scene is set elsewhere"""
    if ABROAD.search(p): return p
    add = []
    if re.search(r"\b(temple|shrine|sanctum|mandir)", p, re.I): add.append("Indian Hindu temple architecture, carved stone")
    if PEOPLE.search(p): add.append("Indian people with Indian faces")
    return p if not add else ", ".join(add) + ". " + p


def save(j, img):
    img.convert("RGB").save(f"{OUT}/{j['id']}.jpg", quality=93); done.append(j["id"])


WORKER = r"""
import sys, json, time, os, gc, torch, numpy as np
from PIL import Image
name, part, out, stop = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3], float(sys.argv[4])
from diffusers import Flux2KleinPipeline, ZImagePipeline
P, R, KW = {"flux2-klein": (Flux2KleinPipeline, "black-forest-labs/FLUX.2-klein-4B", dict(num_inference_steps=4, guidance_scale=1.0)),
            "z-image": (ZImagePipeline, "Tongyi-MAI/Z-Image-Turbo", dict(num_inference_steps=9, guidance_scale=0.0))}[name]
bf = torch.bfloat16; t = time.time()
te = P.from_pretrained(R, transformer=None, vae=None, torch_dtype=bf, low_cpu_mem_usage=True).to("cuda"); emb = []
with torch.no_grad():
    for j in part:
        e = te.encode_prompt(prompt=j["prompt"], device="cuda") if name == "flux2-klein" else te.encode_prompt(prompt=j["prompt"], device="cuda", do_classifier_free_guidance=False)
        e = e[0]; emb.append([x.cpu() for x in e] if isinstance(e, list) else e.cpu())
del te; gc.collect(); torch.cuda.empty_cache(); print(name, "text read", round(time.time() - t), "s", flush=True)
pipe = P.from_pretrained(R, text_encoder=None, tokenizer=None, torch_dtype=bf, low_cpu_mem_usage=True).to("cuda")
pipe.vae.to(torch.float32); dec = pipe.vae.decode; pipe.vae.decode = lambda z, *a, **k: dec(z.to(torch.float32), *a, **k); pipe.set_progress_bar_config(disable=True)
bad = n = 0; t1 = time.time()
for j, e in zip(part, emb):
    if time.time() > stop: print(name, "time up", flush=True); break
    e = [x.to("cuda") for x in e] if isinstance(e, list) else e.to("cuda")
    with torch.no_grad(): im = pipe(prompt=None, prompt_embeds=e, width=j["w"] // 32 * 32, height=j["h"] // 32 * 32, generator=torch.Generator("cpu").manual_seed(int(j.get("seed", 1))), **KW).images[0]
    a = np.asarray(im).astype(np.float32)
    if a.mean() > 8 and a.std() > 12:
        im.convert("RGB").save(out + "/tmp_" + j["id"] + ".jpg", quality=95, subsampling=0); os.replace(out + "/tmp_" + j["id"] + ".jpg", out + "/" + j["id"] + ".jpg"); n += 1
        if n in (1, 5, 20, 60): print(name, n, "pictures", round((time.time() - t1) / n, 1), "s each, memory", round(torch.cuda.max_memory_allocated() / 1e9, 1), "GB", flush=True)
    else:
        bad += 1; print(name, "blank picture", j["id"], flush=True)
        if bad >= 3 and not n: raise SystemExit("only blank pictures")
"""


def run_new(name):
    """one copy of the model on each GPU, the prompts shared between them"""
    global engine
    todo = [j for j in jobs if j["id"] not in done]; g = max(1, torch.cuda.device_count()); open(f"{W}/worker.py", "w").write(WORKER); ps = []
    if not todo: return
    from huggingface_hub import snapshot_download
    snapshot_download({"flux2-klein": "black-forest-labs/FLUX.2-klein-4B", "z-image": "Tongyi-MAI/Z-Image-Turbo"}[name], ignore_patterns=["flux-2-klein-4b.safetensors", "assets/*", "*.jpg"])
    log(name, "downloaded")
    for i in range(g):
        json.dump([dict(j, prompt=indian(j["prompt"])) for j in todo[i::g]], open(f"{W}/part{i}.json", "w"))
        ps.append(subprocess.Popen([sys.executable, f"{W}/worker.py", name, f"{W}/part{i}.json", OUT, str(T0 + (CFG.get("max_min", 150) - 4) * 60)], env={**os.environ, "CUDA_VISIBLE_DEVICES": str(i)}, stdout=open(f"{W}/w{i}.txt", "w"), stderr=subprocess.STDOUT))
        time.sleep(45)  # not both copies in the main memory at once
    for i, p in enumerate(ps):
        p.wait(); lines = [l for l in open(f"{W}/w{i}.txt", errors="replace").read().replace("\r", "\n").splitlines() if l.strip()]
        log(name, "gpu", i, "exit", p.returncode, "\n" + "\n".join(l[:300] for l in (lines if p.returncode == 0 else lines[-14:]) if name in l or p.returncode))
    new = [j["id"] for j in todo if os.path.exists(f"{OUT}/{j['id']}.jpg")]; done.extend(new)
    if new: engine = engine or name
    log(name, "made", len(new), "of", len(todo))


def run_sdxl():
    global engine
    from diffusers import StableDiffusionXLPipeline, UNet2DConditionModel, EulerDiscreteScheduler, AutoencoderKL
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    base = "stabilityai/stable-diffusion-xl-base-1.0"
    unet = UNet2DConditionModel.from_config(UNet2DConditionModel.load_config(base, subfolder="unet")).to("cuda:0", torch.float16)
    unet.load_state_dict(load_file(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_4step_unet.safetensors"), device="cuda:0"))
    vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
    pipe = StableDiffusionXLPipeline.from_pretrained(base, unet=unet, vae=vae, torch_dtype=torch.float16, variant="fp16").to("cuda:0")
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
    engine = engine or "sdxl-lightning"
    for n, j in enumerate(jobs):
        if j["id"] in done: continue
        if left_min() < 3: log("time up"); break
        t = time.time(); w, h = j.get("w", 1344) // 8 * 8, j.get("h", 768) // 8 * 8
        img = pipe(indian(j["prompt"])[:900], width=w, height=h, num_inference_steps=4, guidance_scale=0,
                   generator=torch.Generator("cuda:0").manual_seed(int(j.get("seed", 1)))).images[0]
        if good(img): save(j, img); log("sdxl ok", n, j["id"], round(time.time() - t, 1), "s")


try:
    for m in ("flux2-klein", "z-image"):
        if len(done) < len(jobs) and left_min() > 15:
            try: run_new(m)
            except Exception: log(m, "failed:", traceback.format_exc()[-1500:])
    if len(done) < len(jobs) * .5 and left_min() > 10:
        try: run_sdxl()
        except Exception: log("sdxl failed:", traceback.format_exc()[-1500:])
except Exception:
    log("FATAL", traceback.format_exc())
json.dump({"done": done, "engine": engine, "minutes": round((time.time() - T0) / 60, 1)}, open(f"{OUT}/done.json", "w"))
log("finished", len(done), "/", len(jobs), engine)

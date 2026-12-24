# GLOBAL FUNN AI — own image factory on Kaggle's free T4 GPUs (no outside image service, no daily limit).
# Model 1: FLUX.1-schnell (Apache-2.0, commercial use OK), transformer in 4-bit, text encoded in bf16 on CPU, VAE in fp32.
# Model 2 (fallback if FLUX fails or gives black images): SDXL base + SDXL-Lightning 4-step (OpenRAIL++), fp16-fix VAE.
# CFG (filled by images.py): {"jobs": [{"id": "<key>", "prompt": "...", "w": 1344, "h": 768, "seed": 1}], "max_min": 150}
CFG = {}  # <-- filled by images.py
import os, sys, json, subprocess, time, glob, traceback
W = "/kaggle/working"; OUT = f"{W}/img"; os.makedirs(OUT, exist_ok=True)
LOG = open(f"{W}/run_log.txt", "a"); T0 = time.time()
def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()
def left_min(): return CFG.get("max_min", 150) - (time.time() - T0) / 60

subprocess.run("pip install -q -U diffusers transformers accelerate bitsandbytes sentencepiece protobuf peft", shell=True)
import torch, numpy as np
from PIL import Image
jobs = [j for j in CFG.get("jobs", []) if not os.path.exists(f"{OUT}/{j['id']}.jpg")]
log("jobs", len(jobs), "gpus", torch.cuda.device_count())
done, engine = [], None


def good(img):
    a = np.asarray(img).astype(np.float32)
    return np.isfinite(a).all() and a.mean() > 8 and a.std() > 12


def indian(p):
    """SDXL drifts to East-Asian pagodas and western faces; anchor the look in India"""
    l = p.lower(); add = []
    if any(w in l for w in ("temple", "shrine", "sanctum", "mandir")): add.append("ancient Indian Hindu temple, North Indian nagara shikhara architecture, carved stone")
    if any(w in l for w in ("pilgrim", "devotee", "priest", "people", "crowd", "women", "man ", "king", "sage", "saint")): add.append("Indian people in traditional Indian clothing")
    if any(w in l for w in ("village", "town", "palace")): add.append("Uttarakhand, India")
    return p if not add else p + ", " + ", ".join(add)


def save(j, img):
    img.convert("RGB").save(f"{OUT}/{j['id']}.jpg", quality=93); done.append(j["id"])


def run_flux():
    global engine
    from diffusers import FluxPipeline, FluxTransformer2DModel, AutoencoderKL, BitsAndBytesConfig
    R = "black-forest-labs/FLUX.1-schnell"
    # 1) text embeddings on CPU in bf16 (fp16 T5 overflows)
    te = FluxPipeline.from_pretrained(R, transformer=None, vae=None, torch_dtype=torch.bfloat16)
    emb = {}
    for j in jobs:
        with torch.no_grad():
            pe, pp, _ = te.encode_prompt(prompt=j["prompt"], prompt_2=j["prompt"], device="cpu", max_sequence_length=256)
        emb[j["id"]] = (pe.to(torch.float16), pp.to(torch.float16))
    del te; log("flux: prompts encoded")
    # 2) transformer in 4-bit on GPU 0, VAE fp32 on the other GPU
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)
    tr = FluxTransformer2DModel.from_pretrained(R, subfolder="transformer", quantization_config=q, torch_dtype=torch.float16)
    pipe = FluxPipeline.from_pretrained(R, transformer=tr, text_encoder=None, text_encoder_2=None, tokenizer=None, tokenizer_2=None,
                                        vae=None, torch_dtype=torch.float16)
    vdev = "cuda:1" if torch.cuda.device_count() > 1 else "cuda:0"
    vae = AutoencoderKL.from_pretrained(R, subfolder="vae", torch_dtype=torch.float32).to(vdev)
    engine = "flux-schnell"; bad = 0
    for n, j in enumerate(jobs):
        if j["id"] in done: continue
        if left_min() < 4: log("time up"); break
        t = time.time(); pe, pp = emb[j["id"]]; w, h = j.get("w", 1344) // 16 * 16, j.get("h", 768) // 16 * 16
        with torch.no_grad():
            lat = pipe(prompt_embeds=pe.to("cuda:0"), pooled_prompt_embeds=pp.to("cuda:0"), width=w, height=h, num_inference_steps=4,
                       guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(int(j.get("seed", 1))), output_type="latent").images
            lat = pipe._unpack_latents(lat, h, w, pipe.vae_scale_factor).to(vdev, torch.float32)
            lat = lat / vae.config.scaling_factor + vae.config.shift_factor
            x = vae.decode(lat).sample[0].clamp(-1, 1)
        img = Image.fromarray(((x.permute(1, 2, 0).cpu().numpy() + 1) * 127.5).astype(np.uint8))
        if good(img): save(j, img); log("flux ok", n, j["id"], round(time.time() - t, 1), "s")
        else:
            bad += 1; log("flux bad image", j["id"])
            if bad >= 3 and len(done) == 0: raise RuntimeError("flux gives blank images on this GPU")
    del pipe, tr, vae; torch.cuda.empty_cache()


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
    if jobs:
        try: run_flux()
        except Exception: log("flux failed:", traceback.format_exc()[-1500:])
        if len(done) < len(jobs) and left_min() > 10:
            try: run_sdxl()
            except Exception: log("sdxl failed:", traceback.format_exc()[-1500:])
except Exception:
    log("FATAL", traceback.format_exc())
json.dump({"done": done, "engine": engine, "minutes": round((time.time() - T0) / 60, 1)}, open(f"{OUT}/done.json", "w"))
log("finished", len(done), "/", len(jobs), engine)

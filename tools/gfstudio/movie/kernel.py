# GLOBAL FUNN AI — weekly Hindi AI movie engine (runs as a Kaggle script kernel).
# CreatorPulse pushes this file with CFG filled in. Modes:
#   render   : (day 1 also writes the screenplay + music) renders shots on the GPU until the time budget,
#              then cuts a 9:16 teaser of what exists so far.
#   assemble : (Sunday, CPU) voices every line, joins all shots into the full 16:9 movie, thumbnail, metadata.
#   quick    : one short film from a ready shot list (cmdfilm.py): renders, voices, captions and joins it in one run.
#   bench    : renders 2 test shots and reports speed (first-time check).
CFG = {}  # <-- filled by movie.py

import os, sys, json, time, glob, re, random, subprocess, shutil, math, traceback
T0 = time.time()
W = "/kaggle/working"; OUTD = W
os.makedirs(W, exist_ok=True)
LOGF = open(f"{W}/run_log.txt", "a")
def log(*a):
    s = time.strftime("%H:%M:%S") + f" [{int(time.time()-T0)}s] " + " ".join(str(x) for x in a)
    print(s, flush=True); LOGF.write(s + "\n"); LOGF.flush()
def mins(): return (time.time() - T0) / 60
def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(f"cmd fail: {cmd if isinstance(cmd,str) else ' '.join(cmd)}\n{r.stderr[-1500:]}")
    return r
def pip(*p): sh([sys.executable, "-m", "pip", "install", "-q", "-U", *p], check=False)

MODE = CFG.get("mode", "bench"); BUDGET = float(CFG.get("budget_min", 240))
WIDTH, HEIGHT = [int(x) for x in CFG.get("res", "1216x704").split("x")]; FRAMES, FPS = 97, 24
REL_HI = CFG.get("release_hi", "रविवार"); REL_EN = CFG.get("release_en", "Sunday")
CHANNEL = "Global Movie Studio"
def YEAR(): return str(CFG.get("year") or time.strftime("%Y"))  # release year (a Sunday 3 Jan film is a 2027 film)
MOODS = ["tense", "calm", "sad", "happy", "action", "mystery", "romantic", "epic"]

# ---------------- inputs from earlier days ----------------
def find_inputs():
    plan, shots, music = None, {}, {}
    for f in glob.glob("/kaggle/input/**/movie.json", recursive=True): plan = f
    for f in glob.glob("/kaggle/input/**/shot_*.mp4", recursive=True):
        m = re.search(r"shot_(\d+)\.mp4$", f)
        if m and os.path.getsize(f) > 20000: shots[int(m.group(1))] = f
    for f in glob.glob("/kaggle/input/**/music/*.wav", recursive=True): music[os.path.basename(f)[:-4]] = f
    return plan, shots, music

# ---------------- screenplay (local LLM, free) ----------------
def jparse(txt):
    txt = re.sub(r"```(json)?", "", txt)
    a = min([i for i in (txt.find("{"), txt.find("[")) if i >= 0] or [0])
    b = max(txt.rfind("}"), txt.rfind("]"))
    s = txt[a:b + 1]
    s = re.sub(r",\s*([}\]])", r"\1", s)
    return json.loads(s)

class LLM:
    """Our own writer: an open model on Kaggle's free GPU (no paid service needed)."""
    def __init__(self):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        last = None
        for name in [CFG.get("llm", "Qwen/Qwen3-14B"), "Qwen/Qwen3-8B", "Qwen/Qwen2.5-7B-Instruct"]:
            try:
                self.tok = AutoTokenizer.from_pretrained(name)
                q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16, bnb_4bit_quant_type="nf4")
                self.m = AutoModelForCausalLM.from_pretrained(name, quantization_config=q, device_map="auto", dtype=torch.float16)
                self.name = name; log("LLM ready", name); return
            except Exception as e: last = e; log("LLM load fail", name, repr(e)[:300])
        raise RuntimeError(f"no LLM: {last}")
    def ask(self, sys_msg, user, max_new=3000, temp=0.85):
        import torch
        msgs = [{"role": "system", "content": sys_msg}, {"role": "user", "content": user}]
        kw = dict(add_generation_prompt=True, return_tensors="pt", return_dict=True)
        try: enc = self.tok.apply_chat_template(msgs, enable_thinking=False, **kw)
        except TypeError: enc = self.tok.apply_chat_template(msgs, **kw)
        enc = {k_: v.to(self.m.device) for k_, v in enc.items()}
        with torch.no_grad():
            out = self.m.generate(**enc, max_new_tokens=max_new, do_sample=True, temperature=temp, top_p=0.92, repetition_penalty=1.05)
        txt = self.tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)
        return re.sub(r"<think>.*?</think>", "", txt, flags=re.S)
    def ask_json(self, sys_msg, user, max_new=3000, tries=4):
        last = None
        for i in range(tries):
            try: return jparse(self.ask(sys_msg, user, max_new, temp=0.85 - 0.1 * i))
            except Exception as e: last = e; log("json retry", i, repr(e)[:300])
        raise RuntimeError(f"LLM JSON fail: {last!r}")

SYS = ("You are the head writer of GLOBAL FUNN AI Films, an Indian studio making ORIGINAL feature films in Hinglish (everyday Hindi mixed with natural English words, the way young urban India talks and modern Bollywood films speak). "
       "Write Hindi words in Devanagari and English words in Roman letters inside the same sentence, e.g. 'यह plan risky है, पर हमारे पास और कोई option नहीं।' "
       "Your films blend the emotion and family drama of Bollywood, the mass heroism, punch dialogues and big set pieces of South Indian cinema, "
       "and the tight plotting, twists and visual scale of Hollywood. Every film has a completely new story, new characters and a new world. "
       "Use the proven Indian blockbuster blueprint, written fresh every time: a hook in the first minutes, a mass hero introduction, a comedy track "
       "with a funny sidekick, a love track with a montage, family emotion (mother/father/sibling), a strong villain introduction, fights and chases, "
       "an interval bang twist, rising stakes, a huge climax fight and a satisfying emotional ending. Every film must contain action, comedy, romance, "
       "fights and emotion. Learn from what made Indian and Hollywood hits work (structure, twists, character arcs) but never copy, retell or reference "
       "any existing film, book, real person, brand, religion, caste, community or political party. Follow Indian censor (CBFC U/A, family) norms: "
       "no gore or blood close-ups, no sexual content, no smoking/alcohol/drug use on screen, no cruelty to animals, respectful portrayal of women, "
       "no hate or insults to any group, no weapons glorified as cool, violence stylised like a family masala film. Reply with JSON only.")

def trends():
    """What India is searching this week (Google Trends RSS) - loose theme inspiration only."""
    try:
        r = sh("curl -sL --max-time 20 'https://trends.google.com/trending/rss?geo=IN'", check=False).stdout
        t = re.findall(r"<title>([^<]{3,80})</title>", r)[1:16]
        return [x for x in t if not re.search(r"\d{2,}", x)][:12]
    except Exception: return []


HERO_TYPES = [
 "intense brooding angry-young-man vigilante who fights a corrupt system (classic 70s rebel image)",
 "charming romantic hero with open-arms swagger, witty one-liners and deep emotional scenes",
 "muscular good-hearted 'bhai' tough guy with simple values, shirt-off fights and comic timing",
 "rugged bearded mass hero with slow-motion walk entries, smoke, punch dialogues (South mass wave)",
 "suave stylish spy/agent in sleek suits with high-tech stunts and cool calm",
 "small-town everyman with sharp desi comedy, huge heart and unexpected courage",
 "dark obsessive anti-hero with violent rage, family wounds and a tender core",
 "disciplined fearless cop or soldier with iron will and patriotic fire"]
HEROINE_TYPES = [
 "fierce independent heroine who fights alongside the hero and has her own mission",
 "bubbly talkative small-town girl who creates comic chaos and steals scenes",
 "graceful classical dancer with quiet strength and a secret past",
 "sharp investigative journalist or cop who out-thinks everyone",
 "rebellious modern city girl with biker attitude and a sharp tongue",
 "emotional girl-next-door, pride of her family, with hidden courage"]
VILLAIN_TYPES = [
 "calm suave businessman villain who smiles softly while threatening",
 "loud theatrical don with an iconic catchphrase and a grand den (classic 80s villain image)",
 "cold psychopathic mastermind with chilling stillness and slow speech",
 "corrupt powerful politician-landlord who owns the whole town",
 "tech billionaire running a secret AI conspiracy",
 "best friend turned betrayer, charming outside and bitter inside",
 "huge intimidating brute enforcer who barely speaks"]

def cast_film(llm, head):
    """Casting room: 3 options per lead, critique, then one final original cast. Leads decide the whole film."""
    rnd = random.Random(str(CFG.get("week")) + str(CFG.get("style")))
    hint = {"hero": rnd.sample(HERO_TYPES, 3), "heroine": rnd.sample(HEROINE_TYPES, 3), "villain": rnd.sample(VILLAIN_TYPES, 3)}
    u1 = head + f"""
You are the casting director. The hero, heroine and villain decide if this film becomes a hit.
Screen-persona directions to explore (one option per direction): {json.dumps(hint)}
A lead's persona may FEEL close to the famous screen image of a big Bollywood or South star, but every character must be fully original:
invented name, invented face and look, never name, copy or describe any real actor, never a lookalike of a real person.
Return JSON: {{"hero": [3 options], "heroine": [3 options], "villain": [3 options]}}, each option
{{"name": "short Indian name", "age": 30, "persona_en": "screen persona in 1 line", "hook_hi": "why audience will love/fear them, 1 Hinglish line",
  "look_en": "specific face shape, skin tone, eyes, hair, facial hair, build, height, signature costume with colours, one accessory",
  "catchphrase_hi": "one mass Hinglish punch line", "signature_move_en": "one visual signature (walk, gesture, weapon, move)"}}"""
    opts = llm.ask_json(SYS, u1, max_new=5000)
    u2 = head + f"""
Casting options: {json.dumps(opts, ensure_ascii=False)}
Score every option 1-10 on: star power, freshness, hero-villain contrast, hero-heroine chemistry, fit with the style mix.
Pick the best hero, heroine and villain (you may improve them), then add 3 to 4 supporting characters
(a comedian sidekick, a parent or mentor, and others the story needs).
Return JSON: {{"why_hi": "2 Hinglish lines why this cast will be a hit",
 "characters": [{{"name": "", "name_hi": "same name in Devanagari", "gender": "male|female", "age": 30, "role": "hero|heroine|villain|comedian|friend|mother|father|mentor|other",
   "persona_en": "", "look_en": "very specific, same every time: face, skin tone, eyes, hair, facial hair, build, signature costume and colours, accessory",
   "voice_hi": "how they talk (tone, words they use)", "catchphrase_hi": "", "signature_move_en": "", "backstory_hi": "2 lines", "arc_hi": "how they change by the end"}}]}}"""
    cast = llm.ask_json(SYS, u2, max_new=5000)
    chars = [c for c in cast.get("characters", []) if isinstance(c, dict) and c.get("name")]
    for c in chars:
        c.setdefault("role", "other"); c.setdefault("gender", "male"); c.setdefault("look_en", "")
    roles = {c["role"] for c in chars}
    if not {"hero", "heroine", "villain"} <= roles: raise RuntimeError(f"cast missing leads: {roles}")
    log("cast:", ", ".join(f"{c['name']}({c['role']})" for c in chars))
    return chars, cast.get("why_hi", "")

def write_plan(llm, outline_only=False):
    target = int(CFG.get("target_min", 165)); n_sc = int(CFG.get("scenes", round(target * 0.85)))
    style = CFG.get("style", "South masala action with a Hollywood heist twist and Bollywood family emotion")
    seed_idea = CFG.get("seed", ""); tr = trends()
    head = f"""Create a brand-new original Hinglish feature film for an Indian audience, about {target} minutes long.
Style mix: {style}.
{('Starting spark: ' + seed_idea) if seed_idea else ''}
{('Topics India is talking about this week (loose theme inspiration only - never use real names, events or people): ' + '; '.join(tr)) if tr else ''}
{('Lessons from our script doctor (follow them): ' + CFG['doctor_notes']) if CFG.get('doctor_notes') else ''}"""
    if CFG.get("cast"):  # owner-approved cast from movie/seeds: skip the casting room
        cast = [dict(c) for c in CFG["cast"] if isinstance(c, dict) and c.get("name")]; why = CFG.get("cast_why_hi", "")
        for c in cast: c.setdefault("role", "other"); c.setdefault("gender", "male"); c.setdefault("look_en", "")
        log("cast (seed):", ", ".join(f"{c['name']}({c['role']})" for c in cast))
    else: cast, why = cast_film(llm, head)
    head += "\nFINAL CAST (use exactly these characters, their looks, voices and catchphrases): " + json.dumps(
        [{x: c.get(x) for x in ("name", "role", "persona_en", "voice_hi", "catchphrase_hi", "arc_hi")} for c in cast], ensure_ascii=False)
    n1 = min(20, max(10, n_sc // 3))  # small chunks: long JSON answers break more often
    user = head + f"""
Return JSON:
{{"title_hi": "film title in Hindi (Devanagari), 1-3 words, catchy", "title_en": "same title in English",
 "seo_title_en": "YouTube title under 70 characters with high-search words (e.g. New Hindi Action Movie, Full Movie, {YEAR()})",
 "tags": ["15 YouTube search tags, Hindi/English mix"], "hashtags": ["5 hashtags"],
 "tagline_hi": "one punchy Hinglish line", "logline_hi": "2 sentence story summary in Hinglish",
 "act_plan_hi": "3 lines: act 1, act 2 (with interval twist), act 3 climax",
 "scenes": [{{"loc_en": "specific location described in English", "time": "day|night|dusk|dawn|rain",
             "mood": "one of {MOODS}", "summary_hi": "what happens, 1-2 Hinglish sentences", "who": ["names"]}}]}}
Rules: use only the final cast. Give the hero a big mass entry, the heroine a memorable entry, and the villain a chilling introduction. Give ONLY the first {n1} scenes now (act 1, ending on a strong hook).
Locations must be visually varied (Indian cities, villages, forests, ports, palaces, labs, highways, markets)."""
    plan = llm.ask_json(SYS, user, max_new=8000)
    for k in ("title_hi", "title_en", "seo_title_en", "tags", "hashtags", "tagline_hi", "logline_hi", "act_plan_hi"):
        if CFG.get(k): plan[k] = CFG[k]  # an approved seed fixes title, SEO and story lines
    plan["characters"] = cast; plan["cast_why_hi"] = why
    while len(plan["scenes"]) < n_sc:
        have = len(plan["scenes"]); k = min(n1, n_sc - have)
        part = "act 2 with the interval twist in the middle of the whole film" if have < n_sc * 0.6 else "act 3 with the huge climax fight and emotional ending"
        u = head + f"""
Film: {plan['title_en']} - {plan.get('logline_hi','')}
Act plan: {plan.get('act_plan_hi','')}
Characters: {json.dumps([{x: c.get(x) for x in ('name','role')} for c in plan['characters']], ensure_ascii=False)}
Scenes so far (short): {' | '.join(s['summary_hi'][:70] for s in plan['scenes'][-12:])}
Write the next {k} scenes (scenes {have+1}-{have+k} of {n_sc}), covering {part}. Keep a mix of action, comedy, romance and emotion.
Return a JSON list of scenes with the same fields as before (loc_en, time, mood, summary_hi, who)."""
        more = llm.ask_json(SYS, u, max_new=5000)
        more = more.get("scenes", []) if isinstance(more, dict) else more
        more = [s for s in more if isinstance(s, dict) and s.get("summary_hi")]
        if not more: break
        plan["scenes"] += more[:k]
    plan["scenes"] = plan["scenes"][:n_sc]; plan["target_min"] = target
    plan["characters"] = [c for c in plan.get("characters", []) if isinstance(c, dict) and c.get("name")]
    for c in plan["characters"]: c.setdefault("role", "other"); c.setdefault("gender", "male"); c.setdefault("look_en", "")
    for sc in plan["scenes"]:
        sc.setdefault("loc_en", "an Indian city street"); sc.setdefault("time", "day"); sc.setdefault("summary_hi", "")
        if sc.get("mood") not in MOODS: sc["mood"] = "calm"
    plan["style"] = style; plan["week"] = CFG.get("week")
    if outline_only: return plan
    return finish_plan(llm, plan)


def finish_plan(llm, plan):
    """Shot breakdown for every scene (many small calls): our own AI on Kaggle can do this part for free."""
    chars = {c["name"]: c for c in plan["characters"]}
    for i, sc in enumerate(plan["scenes"]):
        if sc.get("shots"): continue
        u = f"""Film: {plan['title_en']} — {plan.get('logline_hi','')}
Characters: {json.dumps([{k: c[k] for k in ('name','role','gender')} for c in plan['characters']], ensure_ascii=False)}
Previous scene: {plan['scenes'][i-1]['summary_hi'] if i else 'none (this is the opening)'}
This scene #{i+1} of {len(plan['scenes'])}: {sc['summary_hi']} | location: {sc['loc_en']} | {sc['time']} | mood {sc['mood']}
Break this scene into 11 to 14 cinematic shots. Return JSON list:
[{{"cam_en": "English visual for a video model: camera move + framing + exact action, max 40 words, no dialogue text, nobody looking into camera while talking",
   "who": ["names visible"], "speaker": "character name or narrator", "line_hi": "the Hinglish dialogue spoken over this shot (Hindi in Devanagari + natural English words in Roman letters, max 18 words) or empty"}}]
Mix wide establishing shots, close-ups, slow-motion hero shots, drone shots and reaction shots. Dialogue must be punchy, natural Hinglish, with at least one memorable punch line in the scene (mass punch lines can be pure Hindi)."""
        try: shots = llm.ask_json(SYS, u, max_new=2600)
        except Exception as e:
            log("scene fail, simple shots", i, e)
            shots = [{"cam_en": f"slow cinematic dolly shot, {sc['loc_en']}", "who": sc.get("who", []), "speaker": "narrator", "line_hi": sc["summary_hi"]}]
        sc["shots"] = [s for s in shots if isinstance(s, dict) and s.get("cam_en")][:14]
        log(f"scene {i+1}/{len(plan['scenes'])}: {len(sc['shots'])} shots")
    k = 0
    for si, sc in enumerate(plan["scenes"]):
        for s in sc["shots"]:
            s["id"] = k; s["scene"] = si; k += 1
            looks = "; ".join(chars[n]["look_en"] for n in s.get("who", []) if n in chars)
            s["prompt"] = (f"{s['cam_en']}. {looks}. Setting: {sc['loc_en']}, {sc['time']}. Indian feature film, cinematic 35mm film still, "
                           f"anamorphic lens, dramatic {sc['mood']} lighting, rich colour grade, shallow depth of field, film grain, highly detailed").strip()
    plan["n_shots"] = k
    return plan

# ---------------- music (MusicGen small, free) ----------------
def make_music(dst, only=None):
    os.makedirs(dst, exist_ok=True)
    styles = {"tense": "dark tense orchestral thriller underscore, low strings, ticking percussion",
              "calm": "calm indian flute and soft strings, peaceful ambient film score",
              "sad": "sad emotional piano and sarangi, slow bollywood film score",
              "happy": "joyful upbeat indian folk percussion and strings, festive film score",
              "action": "epic high energy south indian mass action score, heavy drums, brass, chants",
              "mystery": "mysterious suspense score, pulsing synth, eerie strings",
              "romantic": "romantic bollywood strings and soft guitar, warm melodic film score",
              "epic": "epic cinematic trailer score, huge drums, choir, hollywood style"}
    if only: styles = {k: v for k, v in styles.items() if k == only} or styles
    try:
        import torch, scipy.io.wavfile as wf
        from transformers import AutoProcessor, MusicgenForConditionalGeneration
        proc = AutoProcessor.from_pretrained("facebook/musicgen-small")
        m = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small").to("cuda").half()
        for mood, desc in styles.items():
            x = proc(text=[desc], padding=True, return_tensors="pt").to("cuda")
            with torch.no_grad(): a = m.generate(**x, max_new_tokens=1500)  # ~30 s
            wf.write(f"{dst}/{mood}.wav", m.config.audio_encoder.sampling_rate, a[0, 0].float().cpu().numpy())
            log("music", mood)
        del m; torch.cuda.empty_cache()
    except Exception as e:
        log("musicgen fail, synth pads", e)
    for i, mood in enumerate(styles):  # fallback so every mood exists
        if not os.path.exists(f"{dst}/{mood}.wav"):
            f = 110 * (1.5 ** (i % 4))
            sh(f'ffmpeg -y -f lavfi -i "sine=f={f}:d=30" -f lavfi -i "sine=f={f*1.5}:d=30" -filter_complex "amix=2,volume=0.3,afade=t=in:d=3,afade=t=out:st=26:d=4" "{dst}/{mood}.wav"')

# ---------------- video model (LTX-Video 2B distilled) ----------------
CANDIDATES = [("ltxv-2b-0.9.8-distilled.safetensors", 8), ("ltxv-2b-0.9.6-distilled-04-25.safetensors", 8), (None, 30)]

def encode_prompts(prompts):
    import torch
    from transformers import T5EncoderModel, T5TokenizerFast
    tok = T5TokenizerFast.from_pretrained("Lightricks/LTX-Video", subfolder="tokenizer")
    te = T5EncoderModel.from_pretrained("Lightricks/LTX-Video", subfolder="text_encoder", torch_dtype=torch.float16).to("cuda:0")
    out = {}
    for k, p in prompts.items():
        t = tok(p, padding="max_length", max_length=128, truncation=True, return_tensors="pt")
        with torch.no_grad():
            e = te(t.input_ids.to("cuda:0"), attention_mask=t.attention_mask.to("cuda:0"))[0]
        if not torch.isfinite(e).all():
            te = te.float(); e = te(t.input_ids.to("cuda:0"), attention_mask=t.attention_mask.to("cuda:0"))[0]
        out[k] = (e.float().cpu(), t.attention_mask.cpu())
    del te; torch.cuda.empty_cache()
    return out

def load_pipe(dev, dtype_name):
    import torch
    from diffusers import LTXPipeline, LTXVideoTransformer3DModel, AutoencoderKLLTXVideo
    dt = torch.float16 if dtype_name == "fp16" else torch.float32
    last = None
    for fname, steps in CANDIDATES:
        try:
            if fname:
                url = f"https://huggingface.co/Lightricks/LTX-Video/blob/main/{fname}"
                tr = LTXVideoTransformer3DModel.from_single_file(url, torch_dtype=dt)
                vae = AutoencoderKLLTXVideo.from_single_file(url, torch_dtype=dt)
                pipe = LTXPipeline.from_pretrained("Lightricks/LTX-Video", transformer=tr, vae=vae, text_encoder=None, tokenizer=None, torch_dtype=dt)
            else:
                pipe = LTXPipeline.from_pretrained("Lightricks/LTX-Video", text_encoder=None, tokenizer=None, torch_dtype=dt)
            pipe.to(dev); pipe.vae.enable_tiling()
            return pipe, steps, fname or "ltx-video-0.9.1"
        except Exception as e:
            last = e; print(dev, "model load fail", fname, e, flush=True)
    raise RuntimeError(f"no LTX model loaded: {last}")

def gpu_worker(dev_i, jobs, emb_dir, outdir, deadline, dtype_name, q):
    import torch, numpy as np
    from diffusers.utils import export_to_video
    dev = f"cuda:{dev_i}"
    try:
        pipe, steps, mname = load_pipe(dev, dtype_name)
        cache = "off"
        if CFG.get("cache", True):
            try:
                from diffusers.hooks import apply_first_block_cache, FirstBlockCacheConfig
                apply_first_block_cache(pipe.transformer, FirstBlockCacheConfig(threshold=float(CFG.get("cache_th", 0.08)))); cache = "fbc"
            except Exception as ce: print(dev, "cache off:", ce, flush=True)
        q.put(("model", dev, mname, dtype_name + "+" + cache))
        for sid in jobs:
            if time.time() > deadline: break
            e, m = torch.load(f"{emb_dir}/{sid}.pt")
            t = time.time()
            kw = dict(prompt_embeds=e.to(dev, pipe.transformer.dtype), prompt_attention_mask=m.to(dev),
                      width=WIDTH, height=HEIGHT, num_frames=FRAMES, num_inference_steps=steps,
                      guidance_scale=1.0 if steps <= 8 else 3.0, generator=torch.Generator(dev).manual_seed(1000 + sid))
            if steps <= 8: kw.update(decode_timestep=0.05, decode_noise_scale=0.025)
            if steps > 8:
                ne, nm = torch.load(f"{emb_dir}/neg.pt"); kw.update(negative_prompt_embeds=ne.to(dev, pipe.transformer.dtype), negative_prompt_attention_mask=nm.to(dev))
            try: frames = pipe(**kw).frames[0]
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache(); kw.update(width=512, height=768) if HEIGHT > WIDTH else kw.update(width=768, height=512); q.put(("note", dev, "OOM -> smaller frame"))
                frames = pipe(**kw).frames[0]
            arr = np.asarray(frames[len(frames) // 2], dtype=np.float32)
            bad = (not np.isfinite(arr).all()) or arr.mean() < 2 or arr.std() < 1.5
            if bad: q.put(("bad", dev, sid)); break
            export_to_video(frames, f"{outdir}/shot_{sid:04d}.mp4", fps=FPS)
            q.put(("done", dev, sid, round(time.time() - t, 1)))
    except Exception as ex:
        q.put(("err", dev, f"{ex}\n{traceback.format_exc()[-1200:]}"))
    q.put(("exit", dev))

def render_shots(plan, already, deadline_min):
    import torch, torch.multiprocessing as mp
    # round-robin over scenes so every scene gets footage even if the week runs out of GPU time
    by_scene = {}
    for sc in plan["scenes"]:
        for s in sc["shots"]: by_scene.setdefault(s["scene"], []).append(s)
    order, depth = [], 0
    while True:
        layer = [v[depth] for v in by_scene.values() if len(v) > depth]
        if not layer: break
        order += layer; depth += 1
    todo = [s for s in order if s["id"] not in already]
    log(f"shots total {plan['n_shots']}, done earlier {len(already)}, todo {len(todo)}")
    if not todo: return []
    emb_dir = "/tmp/emb"; os.makedirs(emb_dir, exist_ok=True)
    take = todo[:int(CFG.get("max_shots_day", 900))]
    embs = encode_prompts({s["id"]: s["prompt"] for s in take} | {"neg": "worst quality, blurry, distorted face, deformed hands, jittery, watermark, text"})
    for k, v in embs.items(): torch.save(v, f"{emb_dir}/{k}.pt")
    shot_dir = f"{W}/shots"; os.makedirs(shot_dir, exist_ok=True)
    ngpu = max(1, torch.cuda.device_count())
    deadline = T0 + deadline_min * 60
    made, dtype_name = [], CFG.get("dtype", "fp16")
    ctx = mp.get_context("spawn")
    for attempt in range(2):
        ids = [s["id"] for s in take if s["id"] not in made]
        q = ctx.Queue(); procs = []
        for g in range(ngpu):
            p = ctx.Process(target=gpu_worker, args=(g, ids[g::ngpu], emb_dir, shot_dir, deadline, dtype_name, q)); p.start(); procs.append(p)
        alive, bad = ngpu, False
        while alive:
            msg = q.get()
            if msg[0] == "done": made.append(msg[2]); log("shot", msg[2], f"{msg[3]}s on", msg[1], f"(today {len(made)})")
            elif msg[0] == "model": log("model", msg[1], msg[2], msg[3]); PROGRESS["model"] = f"{msg[2]} {msg[3]}"
            elif msg[0] == "bad": bad = True; log("black/NaN frames on", msg[1], "shot", msg[2])
            elif msg[0] == "err": log("worker error", msg[1], msg[2])
            elif msg[0] == "note": log("note", msg[1], msg[2])
            elif msg[0] == "exit": alive -= 1
        for p in procs: p.join(timeout=30)
        if bad and dtype_name == "fp16": dtype_name = "fp32"; log("retrying in fp32"); continue
        break
    PROGRESS["dtype"] = dtype_name
    return made

PROGRESS = {}

# ---------------- Hinglish speech text (pronunciation fixes for the Kokoro Hindi voice) ----------------
# Why: Kokoro's Hindi path sends the whole line to espeak "hi". English words in Roman letters then come back wrapped in
# "(en)...(hi)" language markers that Kokoro SPEAKS as extra sounds, with British vowels; "।" is dropped (no pause);
# ड़/ढ़ come back as "r." (a full stop in the middle of बड़ा, लड़की, थोड़ा...), acronyms like ACP and long numbers are
# read as words. Here every line is cleaned, common Hinglish words get their Indian spelling, Devanagari runs are
# phonemized as Hindi and Roman runs as English with an Indian-accent phoneme map, then Kokoro gets the phonemes directly.
import unicodedata
LETTER_HI = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ए बी सी डी ई एफ़ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()))
WORD_CAPS = {"OK", "NO", "GO", "WOW", "STOP", "BOSS", "HELLO", "HI", "BYE", "YES", "SORRY", "NASA", "ISRO", "RAW", "AIIMS", "UNESCO", "WIFI", "LOL"}
ABBR = {"mr": "मिस्टर", "mrs": "मिसेज़", "ms": "मिस", "dr": "डॉक्टर", "prof": "प्रोफ़ेसर", "insp": "इंस्पेक्टर", "sr": "सीनियर", "jr": "जूनियर",
        "vs": "वर्सेज़", "etc": "वग़ैरह", "km": "किलोमीटर", "kg": "किलो", "rs": "रुपये", "hrs": "घंटे", "min": "मिनट"}
# common English words of Hinglish dialogue, spelt the way Indians say them (the Hindi voice then sounds natural)
HINGLISH = dict(x.split("=") for x in """ok=ओके okay=ओके sorry=सॉरी please=प्लीज़ thanks=थैंक्स thank=थैंक you=यू yes=यस no=नो hello=हेलो hi=हाय bye=बाय
boss=बॉस sir=सर madam=मैडम mam=मैम ma'am=मैम police=पुलिस inspector=इंस्पेक्टर officer=ऑफ़िसर commissioner=कमिश्नर doctor=डॉक्टर hospital=हॉस्पिटल
phone=फ़ोन mobile=मोबाइल call=कॉल message=मैसेज number=नंबर photo=फ़ोटो video=वीडियो camera=कैमरा laptop=लैपटॉप computer=कंप्यूटर
plan=प्लान planning=प्लानिंग mission=मिशन team=टीम deal=डील game=गेम chance=चांस risk=रिस्क risky=रिस्की option=ऑप्शन problem=प्रॉब्लम tension=टेंशन
time=टाइम minute=मिनट minutes=मिनट second=सेकंड seconds=सेकंड hour=घंटा hours=घंटे late=लेट sharp=शार्प
office=ऑफ़िस company=कंपनी business=बिज़नेस money=मनी cash=कैश bank=बैंक account=अकाउंट card=कार्ड job=जॉब
car=कार bike=बाइक truck=ट्रक bus=बस train=ट्रेन station=स्टेशन road=रोड highway=हाईवे airport=एयरपोर्ट flight=फ़्लाइट ticket=टिकट
hotel=होटल room=रूम door=डोर gate=गेट party=पार्टी shopping=शॉपिंग market=मार्केट school=स्कूल college=कॉलेज class=क्लास exam=एग्ज़ाम
love=लव friend=फ़्रेंड friends=फ़्रेंड्स best=बेस्ट bro=ब्रो dude=ड्यूड baby=बेबी darling=डार्लिंग sweetheart=स्वीटहार्ट family=फ़ैमिली
mom=मॉम dad=डैड mummy=मम्मी papa=पापा uncle=अंकल aunty=आंटी brother=ब्रदर sister=सिस्टर
good=गुड bad=बैड very=वेरी nice=नाइस cool=कूल super=सुपर perfect=परफ़ेक्ट great=ग्रेट awesome=ऑसम fantastic=फ़ैंटास्टिक smart=स्मार्ट
sure=श्योर confirm=कन्फ़र्म confirmed=कन्फ़र्म done=डन ready=रेडी start=स्टार्ट stop=स्टॉप wait=वेट go=गो come=कम run=रन fast=फ़ास्ट
just=जस्ट only=ओनली actually=एक्चुअली basically=बेसिकली seriously=सीरियसली really=रियली exactly=एग्ज़ैक्टली obviously=ऑब्वियसली
sorry=सॉरी excuse=एक्सक्यूज़ me=मी welcome=वेलकम congratulations=कॉन्ग्रैचुलेशन्स congrats=कॉन्ग्रैट्स happy=हैप्पी birthday=बर्थडे
emergency=इमरजेंसी danger=डेंजर dangerous=डेंजरस safe=सेफ़ security=सिक्योरिटी secret=सीक्रेट file=फ़ाइल files=फ़ाइलें proof=प्रूफ़ case=केस
gun=गन bomb=बम fight=फ़ाइट action=एक्शन hero=हीरो villain=विलेन style=स्टाइल attitude=ऐटिट्यूड power=पावर control=कंट्रोल system=सिस्टम
news=न्यूज़ report=रिपोर्ट media=मीडिया channel=चैनल live=लाइव social=सोशल online=ऑनलाइन internet=इंटरनेट app=ऐप data=डेटा code=कोड
lock=लॉक key=की password=पासवर्ड signal=सिग्नल location=लोकेशन address=एड्रेस target=टारगेट point=पॉइंट level=लेवल
idea=आइडिया mind=माइंड feeling=फ़ीलिंग moment=मोमेंट life=लाइफ़ dream=ड्रीम dreams=ड्रीम्स promise=प्रॉमिस trust=ट्रस्ट
sorry=सॉरी miss=मिस meeting=मीटिंग interview=इंटरव्यू project=प्रोजेक्ट report=रिपोर्ट boss=बॉस manager=मैनेजर manage=मैनेज situation=सिचुएशन
handle=हैंडल sense=सेंस single=सिंगल double=डबल simple=सिंपल full=फ़ुल half=हाफ़ big=बिग small=स्मॉल last=लास्ट first=फ़र्स्ट next=नेक्स्ट
side=साइड line=लाइन final=फ़ाइनल free=फ़्री public=पब्लिक private=प्राइवेट body=बॉडी guard=गार्ड bodyguard=बॉडीगार्ड driver=ड्राइवर
yaar=यार yar=यार bhai=भाई bhaiya=भैया arre=अरे arey=अरे accha=अच्छा achha=अच्छा acha=अच्छा haan=हाँ han=हाँ nahi=नहीं nahin=नहीं kya=क्या
hai=है hain=हैं ho=हो tu=तू tum=तुम main=मैं hum=हम aap=आप ji=जी chalo=चलो chal=चल bas=बस matlab=मतलब pagal=पागल dost=दोस्त
mumbai=मुंबई delhi=दिल्ली india=इंडिया indian=इंडियन goa=गोवा kolkata=कोलकाता chennai=चेन्नई bangalore=बैंगलोर hyderabad=हैदराबाद
beautiful=ब्यूटीफ़ुल otherwise=अदरवाइज़ over=ओवर king=किंग queen=क्वीन rule=रूल rules=रूल्स law=लॉ lawyer=लॉयर court=कोर्ट judge=जज jail=जेल
fair=फ़ेयर unfair=अनफ़ेयर wrong=रॉन्ग right=राइट correct=करेक्ट true=ट्रू fake=फ़ेक real=रियल original=ओरिजिनल duplicate=डुप्लीकेट
welcome=वेलकम cheers=चीयर्स sorry=सॉरी hey=हे listen=लिसन look=लुक see=सी watch=वॉच enjoy=एंजॉय relax=रिलैक्स chill=चिल
the=द and=एंड or=ऑर is=इज़ are=आर was=वॉज़ it=इट this=दिस that=दैट what=व्हाट why=व्हाई how=हाउ who=हू my=माय your=योर we=वी they=दे
not=नॉट all=ऑल of=ऑफ़ to=टू in=इन on=ऑन for=फ़ॉर with=विद at=ऐट from=फ़्रॉम be=बी can=कैन will=विल do=डू don't=डोंट can't=कांट
lucky=लकी luck=लक unlucky=अनलकी surprise=सरप्राइज़ gift=गिफ़्ट special=स्पेशल important=इंपॉर्टेंट urgent=अर्जेंट serious=सीरियस
mood=मूड enjoy=एंजॉय fun=फ़न joke=जोक comedy=कॉमेडी drama=ड्रामा scene=सीन film=फ़िल्म movie=मूवी picture=पिक्चर show=शो
sorry=सॉरी weapon=वेपन knife=नाइफ़ blast=ब्लास्ट attack=अटैक escape=एस्केप chase=चेज़ rescue=रेस्क्यू hostage=होस्टेज kidnap=किडनैप
gang=गैंग gangster=गैंगस्टर don=डॉन underworld=अंडरवर्ल्ड smuggling=स्मगलिंग drugs=ड्रग्स border=बॉर्डर army=आर्मी soldier=सोल्जर
minister=मिनिस्टर election=इलेक्शन vote=वोट government=गवर्नमेंट
coffee=कॉफ़ी tea=टी chai=चाय dinner=डिनर lunch=लंच breakfast=ब्रेकफ़ास्ट
current=करंट torch=टॉर्च drone=ड्रोन drones=ड्रोन्स grid=ग्रिड contract=कॉन्ट्रैक्ट engineer=इंजीनियर blackout=ब्लैकआउट battery=बैटरी
rehearsal=रिहर्सल deepfake=डीपफ़ेक jammer=जैमर breaker=ब्रेकर wire=वायर lineman=लाइनमैन sky=स्काई canvas=कैनवस tiffin=टिफ़िन namaste=नमस्ते
bail=बेल arrest=अरेस्ट warehouse=वेयरहाउस port=पोर्ट godown=गोदाम city=सिटी trial=ट्रायल sponsor=स्पॉन्सर committee=कमेटी jugaad=जुगाड़
eclipse=एक्लिप्स countdown=काउंटडाउन vault=वॉल्ट necklace=नेकलेस palace=पैलेस lab=लैब labs=लैब्स power=पावर bank=बैंक share=शेयर
mela=मेला ghar=घर amma=अम्मा papa=पापा beta=बेटा
""".split())
HINGLISH.update({"mr": "मिस्टर", "mrs": "मिसेज़", "dr": "डॉक्टर", "i": "आई"})
DEVA = re.compile(r"[\u0900-\u097F]")
# spelling signs of an Indian word in Roman letters (aa, ee, bh, dh, kh, gh, -garh, ...): read it the Indian way, not the English way
INDIC = re.compile(r"(aa|ee|ii|oo|uu|bh|dh|kh|gh|jh|chh|rh$|garh|pur$|bad$|nagar|deep|^[^aeiou]*[aeiou][^aeiou]+[aiu]$)")
LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z'’]*(?:[ \t\-]+[A-Za-z][A-Za-z'’]*)*")
EN_IPA = {"tʃ": "c", "dʒ": "ɟ", "ɾ": "ʈ", "ɚ": "əɾ", "ɝ": "əɾ", "ɜː": "əɾ", "ɜ": "əɾ", "ɹ": "ɾ", "oʊ": "oː", "əʊ": "oː", "eɪ": "eː",
          "æ": "ɛː", "ɑː": "aː", "ɑ": "aː", "ɒ": "ɔ", "ᵻ": "ɪ", "ɐ": "ə", "θ": "tʰ", "ð": "d", "w": "ʋ", "v": "ʋ", "ʔ": "", "t": "ʈ", "d": "ɖ",
          "ɫ": "l", "ᵊ": "ə", "ɬ": "l", "ʍ": "ʋ"}
_EN_RE = re.compile("|".join(sorted(map(re.escape, EN_IPA), key=len, reverse=True)))

def roman_hi(w):
    """Indian name / romanized Hindi word -> Devanagari (Arjun -> अर्जुन, Meera -> मीरा), for names written in Roman letters."""
    w = w.lower(); V = [("aa", "आ", "ा"), ("ee", "ई", "ी"), ("ii", "ई", "ी"), ("oo", "ऊ", "ू"), ("uu", "ऊ", "ू"), ("ai", "ऐ", "ै"), ("au", "औ", "ौ"),
                        ("a", "अ", ""), ("i", "इ", "ि"), ("u", "उ", "ु"), ("e", "ए", "े"), ("o", "ओ", "ो"), ("y", "", "")]
    C = [("ksh", "क्ष"), ("chh", "छ"), ("rh", "ढ़"), ("kh", "ख"), ("gh", "घ"), ("ch", "च"), ("jh", "झ"), ("th", "थ"), ("dh", "ध"), ("ph", "फ"), ("bh", "भ"), ("sh", "श"),
         ("k", "क"), ("g", "ग"), ("j", "ज"), ("t", "त"), ("d", "द"), ("n", "न"), ("p", "प"), ("b", "ब"), ("m", "म"), ("y", "य"), ("r", "र"), ("l", "ल"),
         ("v", "व"), ("w", "व"), ("s", "स"), ("h", "ह"), ("f", "फ़"), ("z", "ज़"), ("q", "क़"), ("x", "क्स"), ("c", "क")]
    out, i, prev_c = "", 0, False
    while i < len(w):
        for s, full, mat in V:
            if s == "y": continue
            if w.startswith(s, i):
                if s == "a" and i == len(w) - 1 and prev_c: mat = "ा"  # final -a of names is long: Meera, Priya, Sharma
                if s == "e" and i == len(w) - 1 and prev_c and len(w) > 3: mat = ""  # silent final -e: Rathore, Thakore
                if s == "u" and i == len(w) - 1 and prev_c: mat = "ू"  # Pappu, Raju
                out += mat if prev_c else full; i += len(s); prev_c = False; break
        else:
            for s, c in C:
                if w.startswith(s, i):
                    if prev_c: out += "्"
                    out += c; i += len(s); prev_c = True; break
            else: i += 1; prev_c = False
    return out

def speech_text(text, names=None):
    """Clean a dialogue line into the words to be spoken (Devanagari + leftover English words)."""
    t = unicodedata.normalize("NFC", str(text))
    t = re.sub(r"[।॥]+", ". ", t).replace("…", ", ").replace("—", ", ").replace("–", ", ")
    t = re.sub(r"[\"“”«»*_#~<>\[\]{}|/\\]", " ", t)
    t = re.sub(r"[^\u0900-\u097FA-Za-z0-9\s.,!?;:'’%₹&+\-]", " ", t)  # emoji and symbols out
    t = re.sub(r"(?<![A-Za-z])['’‘]|['’‘](?![A-Za-z])", " ", t)  # quote marks out, keep don't / ma'am
    t = re.sub(r"(?:₹|\brs\.?|\binr)\s*([\d,]+)", lambda m: m.group(1) + " रुपये", t, flags=re.I)
    t = re.sub(r"(\d)\s*%", r"\1 प्रतिशत", t).replace("&", " और ").replace("+", " प्लस ")
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b(\s*बजे)?", lambda m: f"{int(m.group(1))} बजकर {int(m.group(2))} मिनट" if int(m.group(2)) else f"{int(m.group(1))} बजे", t)
    t = re.sub(r"(\d),(?=\d)", r"\1", t)
    t = re.sub(r"\b(?:0\d{3,}|\d{7,})\b", lambda m: " ".join(m.group()), t)  # phone / code numbers: digit by digit (amounts stay numbers)
    t = re.sub(r"\b(\d+)\s*(am|a\.m\.)", r"सुबह \1 बजे", t, flags=re.I)
    t = re.sub(r"\b(\d+)\s*(pm|p\.m\.)", r"\1 बजे", t, flags=re.I)
    t = re.sub(r"\b([A-Za-z]{1,5})\.(?=\s|$)", lambda m: ABBR.get(m.group(1).lower(), m.group(0)), t)
    names = names or {}
    def word(m):
        w = m.group(); lw = w.lower().replace("’", "'")
        if lw in names: return names[lw]
        if lw.endswith("'s") and lw[:-2] in names: return names[lw[:-2]] + " का"
        if re.fullmatch(r"[A-Z]{2,6}", w) and w not in WORD_CAPS: return " ".join(LETTER_HI[c] for c in w)
        if lw in HINGLISH: return HINGLISH[lw]
        if INDIC.search(lw) and (w[0].isupper() or lw.endswith(("aa", "ji", "wala", "wali"))): return roman_hi(lw)  # Indian name / romanized Hindi
        return w
    t = re.sub(r"[A-Za-z][A-Za-z'’]*", word, t)
    return re.sub(r"\s+", " ", t).strip(" ,")

def _ph(text, lang):
    kokoro()  # sets the espeak-ng library paths the first time
    import phonemizer
    from kokoro_onnx.tokenizer import _espeak_lock
    with _espeak_lock:
        p = phonemizer.phonemize(text, lang, preserve_punctuation=True, with_stress=True, language_switch="remove-flags")
    return p

def speech_phonemes(text, names=None):
    """Hinglish line -> Kokoro phonemes: Hindi runs read as Hindi, English runs with Indian-English sounds."""
    t = speech_text(text, names); parts, last = [], 0
    for m in LATIN_RUN.finditer(t):
        if m.start() > last: parts.append(("hi", t[last:m.start()]))
        parts.append(("en", m.group())); last = m.end()
    if last < len(t): parts.append(("hi", t[last:]))
    out = []
    for lang, seg in parts:
        if not seg.strip(): continue
        if lang == "hi":
            p = _ph(seg, "hi")
            p = p.replace("r.h", "ɽʰ").replace("r.", "ɽ")  # espeak writes ड़/ढ़ as "r." -> real flap, no false full stop
        else:
            p = _EN_RE.sub(lambda m: EN_IPA[m.group()], _ph(seg.replace("’", "'"), "en-us"))
        out.append(p.strip())
    p = " ".join(x for x in out if x)
    p = re.sub(r"\s+([,.!?;:])", r"\1", p)
    return re.sub(r"\s+", " ", p).strip()

def name_map(plan):
    """Roman-letter character names -> Devanagari, so 'Arjun' is said अर्जुन and not the English way.
    plan["pron_hi"] (from the week's seed) and a character's name_hi win over the automatic spelling."""
    m = {}
    for c in plan.get("characters", []):
        parts = re.findall(r"[A-Za-z]+", str(c.get("name", ""))); hi = str(c.get("name_hi") or "").split()
        for j, part in enumerate(parts):
            if part.lower() in HINGLISH: continue
            m[part.lower()] = hi[j] if len(hi) == len(parts) and DEVA.search(hi[j]) else roman_hi(part)
    for k, v in (plan.get("pron_hi") or {}).items():
        ks, vs = str(k).lower().split(), str(v).split()
        if len(ks) == len(vs): m.update(zip(ks, vs))
        elif len(ks) == 1: m[ks[0]] = str(v)
    return m

def seed_pron(plan):
    """carry the seed's pronunciations (CFG pron_hi, cast name_hi) inside movie.json, so Sunday's assemble has them"""
    if CFG.get("pron_hi"): plan.setdefault("pron_hi", {}).update(CFG["pron_hi"])
    hi = {c.get("name"): c.get("name_hi") for c in CFG.get("cast") or [] if isinstance(c, dict) and c.get("name_hi")}
    for c in plan.get("characters", []):
        if not c.get("name_hi") and hi.get(c.get("name")): c["name_hi"] = hi[c["name"]]
    return plan

# ---------------- voice ----------------
VOICES = {"male": ["hi-IN-MadhurNeural"], "female": ["hi-IN-SwaraNeural"]}
PITCH = ["+0Hz", "-6Hz", "+6Hz", "-10Hz", "+10Hz"]
# each character its own Kokoro voice: the 2 Hindi voices per gender plus blends of them (no chipmunk pitch tricks needed)
KV = {"male": [("hm_omega", 1.0, None), ("hm_psi", 1.0, None), ("hm_omega", 0.5, "hm_psi"), ("hm_psi", 0.7, "hm_omega"), ("hm_omega", 0.7, "hm_psi")],
      "female": [("hf_alpha", 1.0, None), ("hf_beta", 1.0, None), ("hf_alpha", 0.5, "hf_beta"), ("hf_beta", 0.7, "hf_alpha"), ("hf_alpha", 0.7, "hf_beta")]}
ROLE = {"villain": ("-10Hz", "-8%"), "comedian": ("+6Hz", "+7%"), "mother": ("+0Hz", "-5%"), "father": ("-6Hz", "-6%"), "mentor": ("-6Hz", "-7%")}
NARRATOR = ("hm_omega", 0.55, "hm_psi")
NAMES = {}
_KOK = []
def kokoro():
    """Our own voice model (Kokoro, open source, runs on the Kaggle machine): no online service needed."""
    if _KOK: return _KOK[0]
    try:
        pip("kokoro-onnx==0.6.1", "soundfile"); from kokoro_onnx import Kokoro
        R = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"; os.makedirs("/tmp/kok", exist_ok=True)
        for f, u in (("k.onnx", "kokoro-v1.0.int8.onnx"), ("v.bin", "voices-v1.0.bin")):
            if not os.path.exists(f"/tmp/kok/{f}"): sh(["curl", "-sL", "-o", f"/tmp/kok/{f}", f"{R}/{u}"])
        _KOK.append(Kokoro("/tmp/kok/k.onnx", "/tmp/kok/v.bin")); log("kokoro voice ready")
    except Exception as e: log("kokoro unavailable, edge-tts fallback", repr(e)[:200]); _KOK.append(None)
    return _KOK[0]

def kstyle(k, kv):
    a, w, b = kv
    return k.get_voice_style(a) if not b else (w * k.get_voice_style(a) + (1 - w) * k.get_voice_style(b)).astype("float32")

def level(a, target_db=-20.0):
    """every line at the same speech loudness (RMS of the voiced part), so no character is too soft or too loud"""
    import numpy as np
    a = np.asarray(a, np.float32); act = np.abs(a) > 0.02
    if act.sum() < 200: return a
    rms = float(np.sqrt(np.mean(a[act] ** 2))) + 1e-9
    g = min(4.0, max(0.3, 10 ** (target_db / 20) / rms))
    return np.clip(a * g, -0.99, 0.99)

def tts(text, out, voice="hi-IN-MadhurNeural", pitch="+0Hz", rate="+0%", kv=None):
    k = kokoro()
    if k is not None and CFG.get("voice_engine", "kokoro") == "kokoro":
        try:
            import soundfile as sf
            hz = int(re.sub(r"[^0-9-]", "", pitch) or 0); fem = "Swara" in voice
            kv = kv or (KV["female"][0 if hz >= 0 else 1] if fem else KV["male"][0 if hz <= 0 else 1])
            sp = max(0.75, min(1.25, 1.0 + int(re.sub(r"[^0-9-]", "", rate) or 0) / 100.0)); st = kstyle(k, kv)
            try: a, sr = k.create(speech_phonemes(text, NAMES), voice=st, speed=sp, is_phonemes=True)  # Hinglish-aware pronunciation
            except Exception as e:
                log("hinglish phonemes fail, plain hi", repr(e)[:150]); a, sr = k.create(speech_text(text, NAMES), voice=st, speed=sp, lang="hi")
            wav = out + ".wav"; sf.write(wav, level(a), sr)
            f = 1 + max(-14, min(14, hz)) / 200.0  # small pitch change so several characters sharing a voice still sound different
            af = f"asetrate={sr}*{f:.3f},aresample={sr},atempo={1/f:.3f}" if abs(hz) >= 4 else "anull"
            # clear documentary voice: rumble cut, less mud, warmth + presence, soft de-ess, gentle compression, limiter
            af += (",highpass=f=75,equalizer=f=120:t=q:w=1.0:g=1.5,equalizer=f=280:t=q:w=1.1:g=-3,equalizer=f=3500:t=q:w=1.2:g=3.5,"
                   "deesser=i=0.35,acompressor=threshold=0.1:ratio=3:attack=8:release=120:makeup=1.6,alimiter=limit=0.93:level=false")
            r = sh(["ffmpeg", "-y", "-i", wav, "-af", af, "-ar", "24000", out], check=False)
            if r.returncode == 0 and os.path.getsize(out) > 800: return True
        except Exception as e: log("kokoro line fail, edge-tts", repr(e)[:150])
    try: text = speech_text(text, NAMES) or text
    except Exception: pass
    for i in range(4):
        r = sh([sys.executable, "-m", "edge_tts", "--voice", voice, f"--pitch={pitch}", f"--rate={rate}", "--text", text, "--write-media", out], check=False)
        if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 800: return True
        time.sleep(3 + 4 * i)
    return False
def dur(f):
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], check=False)
    try: return float(r.stdout.strip())
    except Exception: return 0.0
def voice_for(plan, speaker):
    """(edge voice, pitch, rate, kokoro voice) for a speaker: same character = same voice all film, villains slower and deeper."""
    chars = plan["characters"]; sp = str(speaker or "").strip().lower(); n = {"male": 0, "female": 0}; slot = {}
    for c in chars:
        g = "female" if str(c.get("gender", "")).lower().startswith("f") else "male"; slot[c["name"]] = (g, n[g]); n[g] += 1
    def same(c):
        nm = str(c["name"]).strip().lower(); hi = str(c.get("name_hi") or "").strip()
        return nm == sp or (hi and hi == str(speaker).strip()) or (sp and (sp.split()[0] == nm.split()[0] or nm in sp or sp in nm))
    for c in chars:
        if sp and sp != "narrator" and same(c):
            g, i = slot[c["name"]]; kv = KV[g][i % len(KV[g])]
            pitch, rate = ROLE.get(str(c.get("role", "")).lower(), (PITCH[(i // len(KV[g])) % len(PITCH)], "+0%"))
            return VOICES[g][0], pitch, rate, kv
    return "hi-IN-MadhurNeural", "-6Hz", "-7%", NARRATOR  # narrator

FONT = "/tmp/Mukta-ExtraBold.ttf"
def get_font():
    if not os.path.exists(FONT):
        for u in ("https://raw.githubusercontent.com/niteshkumar0326-web/global-funn-live-news/live-news-v2/tools/gfstudio/fonts/Mukta-ExtraBold.ttf",
                  "https://github.com/google/fonts/raw/main/ofl/mukta/Mukta-ExtraBold.ttf"):  # our own copy first
            sh(f"curl -sfL --max-time 60 -o {FONT} {u}", check=False)
            if os.path.exists(FONT) and os.path.getsize(FONT) > 10000: break
    return FONT if os.path.exists(FONT) and os.path.getsize(FONT) > 10000 else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def esc(t): return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")

def text_png(path, size, items, boxes=()):
    """Full-frame transparent PNG with shaped text (Pillow + raqm renders Hindi conjuncts correctly; ffmpeg drawtext does not)."""
    from PIL import Image, ImageDraw, ImageFont, features
    im = Image.new("RGBA", size, (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    for (y0, h, a) in boxes: dr.rectangle([0, y0 if y0 >= 0 else size[1] + y0, size[0], (y0 if y0 >= 0 else size[1] + y0) + h], fill=(0, 0, 0, a))
    eng = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
    for (txt, fs, color, y, stroke) in items:
        if not txt: continue
        f = ImageFont.truetype(get_font(), fs, layout_engine=eng)
        while dr.textlength(txt, font=f) > size[0] * 0.92 and fs > 20: fs -= 4; f = ImageFont.truetype(get_font(), fs, layout_engine=eng)
        w = dr.textlength(txt, font=f); yy = y if y >= 0 else size[1] + y
        dr.text(((size[0] - w) / 2, yy), txt, font=f, fill=color, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    im.save(path)
    return path

# ---------------- teaser (9:16, ~25 s) ----------------
def make_teaser(plan, shot_files, music, day):
    if len(shot_files) < 3: log("teaser skip: too few shots"); return
    rnd = random.Random(day * 7 + 3)
    # Bollywood-style campaign: each day's reel sells one thing, by days left to release
    left = int(CFG.get("days_left", 3))
    kind = "first_look" if left >= 6 else {5: "heroine", 4: "hero", 3: "villain", 2: "love_comedy", 1: "trailer"}.get(left, "trailer")
    roles = {c.get("role"): c for c in plan.get("characters", [])}
    shots = {s["id"]: s for sc in plan["scenes"] for s in sc["shots"]}
    n_sc = len(plan["scenes"]); safe = {i for i in shot_files if shots.get(i, {}).get("scene", 0) < n_sc * 0.8}  # never show the climax
    want = {"hero": ["hero"], "heroine": ["heroine"], "villain": ["villain"], "love_comedy": ["heroine", "comedian"], "first_look": ["hero", "heroine"], "trailer": ["hero", "villain", "heroine"]}[kind]
    names = {roles[r]["name"] for r in want if r in roles}
    pool = [i for i in safe if names & set(shots.get(i, {}).get("who", []))] or sorted(safe) or sorted(shot_files)
    moods = {i: plan["scenes"][shots[i]["scene"]].get("mood") for i in pool if i in shots}
    hook = [i for i in pool if moods.get(i) in ("action", "epic", "tense")]
    n_pick = 12 if kind == "trailer" else 9
    pick = sorted(rnd.sample(pool, min(n_pick, len(pool))))
    if hook:  # hook: the most dramatic shot first (first 3 seconds decide if people keep watching)
        h = rnd.choice(hook); pick = [h] + [x for x in pick if x != h]
    ids = pick
    font = get_font(); d = "/tmp/teaser"; os.makedirs(d, exist_ok=True); parts = []
    for n, sid in enumerate(pick):
        o = f"{d}/p{n}.mp4"
        sh(["ffmpeg", "-y", "-ss", "0.4", "-t", "2.6", "-i", shot_files[sid], "-vf",
            "crop=ih*9/16:ih,scale=1080:1920:flags=lanczos,eq=contrast=1.08:saturation=1.12,fps=30,format=yuv420p",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", o]); parts.append(o)
    open(f"{d}/l.txt", "w").write("".join(f"file '{p}'\n" for p in parts))
    sh(f"ffmpeg -y -f concat -safe 0 -i {d}/l.txt -c copy {d}/v.mp4")
    star = roles.get({"hero": "hero", "heroine": "heroine", "villain": "villain", "love_comedy": "heroine"}.get(kind, "hero"), {})
    line = {"first_look": plan.get("tagline_hi", ""), "hero": star.get("catchphrase_hi", ""), "heroine": star.get("catchphrase_hi", ""), "villain": star.get("catchphrase_hi", ""),
            "love_comedy": star.get("catchphrase_hi", "") or plan.get("tagline_hi", ""),
            "trailer": plan.get("logline_hi", "").split("।")[0] + f"। {plan['title_hi']} — कल शाम 6 बजे"}[kind] or plan.get("tagline_hi", "")
    label = {"first_look": "FIRST LOOK", "hero": f"MEET {star.get('name','').upper()}", "heroine": f"MEET {star.get('name','').upper()}", "villain": f"VILLAIN • {star.get('name','').upper()}",
             "love_comedy": "LOVE + COMEDY", "trailer": "OFFICIAL TRAILER"}[kind]
    count = "कल शाम 6 बजे" if left <= 1 else f"{left} दिन बाकी • इस {REL_HI} 6 PM"
    NAMES.update(name_map(plan))
    vo = f"{d}/vo.mp3"; have_vo = tts(line or plan["title_hi"], vo, "hi-IN-MadhurNeural", "-10Hz", "-8%")
    mus = music.get("epic") or music.get("action") or next(iter(music.values()), None)
    L = dur(f"{d}/v.mp4")
    ov = text_png(f"{d}/ov.png", (1080, 1920), [(plan["title_hi"], 96, (255, 255, 255, 255), 70, 4),
                                                  (label, 52, (255, 210, 63, 255), 190, 2), ((line or "")[:60], 44, (255, 255, 255, 255), -300, 3),
                                                  (f"{count}  •  {CHANNEL}", 46, (255, 210, 63, 255), -160, 2)],
                  boxes=[(0, 260, 140), (-380, 380, 150)])
    vf = None
    ins = ["-i", f"{d}/v.mp4", "-loop", "1", "-i", ov]; fc = [f"[0:v][1:v]overlay=0:0:shortest=1,fade=t=out:st={L-0.8:.2f}:d=0.8[vo]"]
    if mus: ins += ["-stream_loop", "-1", "-i", mus]
    if have_vo: ins += ["-i", vo]
    a = []
    if mus: fc.append(f"[2:a]volume=0.55,afade=t=out:st={L-1.5}:d=1.5[m]"); a.append("[m]")
    if have_vo:
        fc.append(f"[{3 if mus else 2}:a]adelay=900|900,volume=1.2,aresample=48000,asplit=2[v][vk]")
        if mus: fc[-2] = fc[-2].replace("[m]", "[m0]"); fc.append("[m0][vk]sidechaincompress=threshold=0.02:ratio=5:attack=25:release=400[m]")  # music dips under the voice
        else: fc[-1] = fc[-1].replace("[v][vk]", "[v]").replace(",asplit=2", "")
        a.append("[v]")
    if a: fc.append(f"{''.join(a)}amix=inputs={len(a)}:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    cmd = ["ffmpeg", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[vo]"] + (["-map", "[a]"] if a else [])
    cmd += ["-t", str(L), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest", f"{W}/teaser.mp4"]
    sh(cmd)
    json.dump({"title": f"{plan['title_hi']} | {plan['title_en']} — {label.title()} | {REL_EN} 6 PM Premiere 🎬", "kind": kind,
               "desc": f"{plan.get('tagline_hi','')}\n\n{plan.get('logline_hi','')}\n\nपूरी फ़िल्म इस {REL_HI} शाम 6 बजे सिर्फ़ {CHANNEL} पर।\n"
                       f"A GLOBAL FUNN AI original Hindi film (AI generated).\n#AIMovie #HindiMovie #GlobalMovieStudio #Shorts",
               "tags": list(dict.fromkeys([t for t in (plan.get("tags") or []) if isinstance(t, str)][:15] + ["AI movie", "Hindi movie", "movie teaser", CHANNEL, plan["title_en"], f"new hindi movie {YEAR()}"]))[:30]},
              open(f"{W}/teaser.json", "w"), ensure_ascii=False)
    log("teaser ready", L)

# ---------------- full movie (Sunday) ----------------
def assemble(plan, shot_files, music):
    font = get_font(); d = "/tmp/asm"; os.makedirs(d, exist_ok=True); NAMES.update(name_map(plan)); log("spoken names", NAMES)
    VF = "crop=iw:iw*9/16,scale=1920:1080:flags=lanczos,eq=contrast=1.05:saturation=1.08,fps=24,format=yuv420p"
    ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]
    segs, chapters, t_cursor, scene_len, jobs = [], [], 0.0, {}, []
    # title card
    tc = f"{d}/title.mp4"
    tp = text_png(f"{d}/title.png", (1920, 1080), [("GLOBAL FUNN AI Films", 54, (255, 210, 63, 255), 340, 0),
                                                   (plan["title_hi"], 150, (255, 255, 255, 255), 440, 0),
                                                   (plan.get("tagline_hi", ""), 48, (220, 220, 220, 255), 700, 0)])
    sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=1920x1080:d=7:r=24", "-loop", "1", "-i", tp, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-filter_complex", "[1:v]format=rgba,fade=t=in:st=0.3:d=1.5:alpha=1[t];[0:v][t]overlay=0:0:shortest=1,fade=t=out:st=6:d=1,format=yuv420p[v]",
        "-map", "[v]", "-map", "2:a", "-t", "7", *ENC, tc]); segs.append(tc); t_cursor += 7
    for sc in plan["scenes"]:
        have = [s for s in sc["shots"] if s["id"] in shot_files]
        if not have: continue
        if not chapters or sc["scene"] - chapters[-1][2] >= 6:
            chapters.append((t_cursor, sc["summary_hi"][:60], sc["scene"]))
        start = t_cursor
        for j, s in enumerate(sc["shots"]):
            src = shot_files.get(s["id"]) or shot_files[have[j % len(have)]["id"]]
            reuse = s["id"] not in shot_files
            line = (s.get("line_hi") or "").strip()
            a = f"{d}/a{s['id']}.mp3"; L = 0
            if line:
                v, p, r, kv = voice_for(plan, s.get("speaker", "narrator"))
                if tts(line, a, v, p, r, kv): L = dur(a)
            clip_d = FRAMES / FPS
            hero = bool(re.search(r"slow[- ]?mo|slow motion|drone|aerial|hero|establishing|epic|wide shot", s.get("cam_en", ""), re.I)) or s["id"] % 5 == 0
            want = 2.0 if hero else 1.0
            D = max(clip_d * want, L + 0.35); slow = min(2.2, max(want, D / clip_d))
            mi = (f"minterpolate=fps={int(round(FPS * slow))}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,setpts={slow:.3f}*PTS,fps={FPS},"
                  if slow > 1.15 else f"setpts={slow:.3f}*PTS,")
            vf = (mi + ("hflip,crop=iw*0.88:ih*0.88,scale=iw/0.88:ih/0.88," if reuse else "") +
                  f"tpad=stop_mode=clone:stop_duration={max(0, D - clip_d * slow) + 0.05:.2f},{VF}")
            o = f"{d}/s{s['id']:04d}.mp4"
            ins = ["-i", src] + (["-i", a] if L else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"])
            af = "adelay=150|150,apad" if L else "anull"  # lines are already levelled; the final master sets loudness
            jobs.append(["ffmpeg", "-y", *ins, "-vf", vf, "-af", af, "-map", "0:v", "-map", "1:a", "-t", f"{D:.2f}", *ENC, o])
            segs.append(o); t_cursor += D
        scene_len[sc["scene"]] = (start, t_cursor, sc["mood"])
        log(f"voiced scene {sc['scene']+1}, movie so far {t_cursor/60:.1f} min")
    # smooth slow motion uses one core per shot: running one shot per core keeps a 2h45 film inside Kaggle's 12-hour limit
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(2, os.cpu_count() or 2)) as ex:
        for n, _ in enumerate(ex.map(sh, jobs)):
            if n % 50 == 0: log(f"shots cut {n + 1}/{len(jobs)}")
    # credits
    cr = f"{d}/credits.mp4"
    names = "   •   ".join(f"{c['name']}" for c in plan["characters"])
    cp = text_png(f"{d}/credits.png", (1920, 1080), [(plan["title_hi"], 96, (255, 255, 255, 255), 310, 0), (names, 40, (204, 204, 204, 255), 510, 0),
                                                     ("A GLOBAL FUNN AI Original  •  AI generated film", 44, (255, 210, 63, 255), 630, 0),
                                                     ("Subscribe  •  नई फ़िल्म हर रविवार", 48, (255, 255, 255, 255), 750, 0)])
    sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=1920x1080:d=9:r=24", "-loop", "1", "-i", cp, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,fade=t=in:d=1,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-t", "9", *ENC, cr]); segs.append(cr); t_cursor += 9
    open(f"{d}/l.txt", "w").write("".join(f"file '{p}'\n" for p in segs))
    sh(f"ffmpeg -y -f concat -safe 0 -i {d}/l.txt -c copy {d}/body.mp4")
    # music bed: mood track per scene, looped, low under the dialogue
    mparts = [(0, 7, "epic")] + [v for _, v in sorted(scene_len.items())] + [(t_cursor - 9, t_cursor, "epic")]
    mfiles = []
    for n, (a0, a1, mood) in enumerate(mparts):
        src = music.get(mood) or music.get("calm") or next(iter(music.values()))
        ln = max(0.5, a1 - a0); o = f"{d}/m{n}.wav"
        sh(["ffmpeg", "-y", "-stream_loop", "-1", "-i", src, "-t", f"{ln:.2f}", "-af",
            f"afade=t=in:d=1.2,afade=t=out:st={max(0, ln-1.5):.2f}:d=1.5,aresample=48000", "-ac", "2", o]); mfiles.append(o)
    open(f"{d}/ml.txt", "w").write("".join(f"file '{p}'\n" for p in mfiles))
    sh(f"ffmpeg -y -f concat -safe 0 -i {d}/ml.txt -c copy {d}/music.wav")
    # dialogue on top: music ducks under every line (sidechain) and rises between lines, then a two-pass master to -14 LUFS (YouTube)
    mix = ("[0:a]aresample=48000,asplit=2[dl][dk];[1:a]aresample=48000,volume=0.32[m0];"
           "[m0][dk]sidechaincompress=threshold=0.015:ratio=6:attack=25:release=450:makeup=1[m];[dl][m]amix=inputs=2:normalize=0:duration=first")
    LN = "loudnorm=I=-14:TP=-1.5:LRA=11"
    fin = mix + f",{LN},aresample=48000[a]"
    try:
        r = sh(["ffmpeg", "-hide_banner", "-i", f"{d}/body.mp4", "-i", f"{d}/music.wav", "-filter_complex", mix + f",{LN}:print_format=json[a]",
                "-map", "[a]", "-f", "null", "-"])  # audio only: fast even for a 2-hour film
        mj = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
        fin = mix + (f",{LN}:measured_I={mj['input_i']}:measured_TP={mj['input_tp']}:measured_LRA={mj['input_lra']}:measured_thresh={mj['input_thresh']}"
                     f":offset={mj['target_offset']}:linear=true,aresample=48000[a]"); log("master loudness measured", mj.get("input_i"), "LUFS")
    except Exception as e: log("loudness measure fail, one-pass", repr(e)[:200])
    try:
        sh(["ffmpeg", "-y", "-i", f"{d}/body.mp4", "-i", f"{d}/music.wav", "-filter_complex", fin,
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{W}/movie.mp4"])
    except Exception as e:
        log("ducked mix fail, simple mix", repr(e)[:300])
        sh(["ffmpeg", "-y", "-i", f"{d}/body.mp4", "-i", f"{d}/music.wav", "-filter_complex",
            "[1:a]volume=0.22[m];[0:a]volume=1.4[v];[v][m]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95:level=false[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{W}/movie.mp4"])
    # thumbnail
    mid = list(shot_files.values())[len(shot_files) // 2]
    th = text_png(f"{d}/thumb.png", (1280, 720), [(plan["title_hi"], 110, (255, 255, 255, 255), 500, 6), ("FULL HINDI AI MOVIE", 44, (255, 210, 63, 255), 645, 2)],
                  boxes=[(-230, 230, 150)])
    sh(["ffmpeg", "-y", "-ss", "2", "-i", mid, "-i", th, "-frames:v", "1", "-filter_complex",
        "[0:v]crop=iw:iw*9/16,scale=1280:720:flags=lanczos,eq=contrast=1.15:saturation=1.25[b];[b][1:v]overlay=0:0",
        "-q:v", "2", f"{W}/thumbnail.jpg"])
    ch = "\n".join(f"{int(t//3600)}:{int(t%3600//60):02d}:{int(t%60):02d} {txt}" for t, txt, _ in chapters)
    seo = plan.get("seo_title_en") or f"New Hindi Action Movie {YEAR()}"
    tags = [t for t in (plan.get("tags") or []) if isinstance(t, str)][:20]
    hashtags = " ".join("#" + h.lstrip("#").replace(" ", "") for h in (plan.get("hashtags") or [])[:5] if isinstance(h, str))
    json.dump({"title": f"{plan['title_hi']} ({plan['title_en']}) | {seo}"[:100],
               "desc": f"{plan.get('tagline_hi','')}\n\n{plan.get('logline_hi','')}\n\n0:00:00 शुरुआत\n{ch}\n\n"
                       f"A GLOBAL FUNN AI original film. Story, visuals, voices and music are AI generated (original story, fictional characters).\n"
                       f"नई फ़िल्म हर रविवार शाम 6 बजे — Subscribe करें।\n{hashtags} #AIMovie #HindiMovie #FullMovie #GlobalMovieStudio",
               "tags": list(dict.fromkeys(tags + ["AI movie", "full hindi movie", f"hindi movie {YEAR()}", "new hindi movie", "action comedy movie", CHANNEL, plan["title_en"]]))[:30],
               "minutes": round(t_cursor / 60, 1)}, open(f"{W}/movie_meta.json", "w"), ensure_ascii=False)
    log("MOVIE READY", round(t_cursor / 60, 1), "min")

# ---------------- quick film (one topic -> one finished 1-3 min video) ----------------
def wrap(txt, n):
    rows = [""]
    for w in txt.split():
        if rows[-1] and len(rows[-1]) + len(w) + 1 > n: rows.append(w)
        else: rows[-1] = (rows[-1] + " " + w).strip()
    return rows

def quick_film(plan, shot_files, music):
    """Join the shots in order: each lasts as long as its narration, with captions, ducked music and a -14 LUFS master."""
    tall = CFG.get("aspect", "9:16") == "9:16"; vw, vh = (1080, 1920) if tall else (1920, 1080)
    d = "/tmp/quick"; os.makedirs(d, exist_ok=True)
    if get_font() != FONT: raise RuntimeError("Hindi font not downloaded")  # never publish captions as empty boxes
    shots = plan["scenes"][0]["shots"]; have = sorted(shot_files); clip_d = FRAMES / FPS; segs = []; total = 0.0
    if len(have) < max(3, len(shots) * 0.7): raise RuntimeError(f"only {len(have)}/{len(shots)} shots rendered")
    fem = plan.get("voice") == "female"
    edge, kv = ("hi-IN-SwaraNeural", KV["female"][0]) if fem else ("hi-IN-MadhurNeural", NARRATOR)
    fs, y = (62, 1330) if tall else (54, 860)
    for s in shots:
        src = shot_files.get(s["id"]) or shot_files[min(have, key=lambda i: abs(i - s["id"]))]
        a = f"{d}/a{s['id']}.mp3"
        if not tts(s["line_hi"], a, edge, "+0Hz", "-4%", kv): raise RuntimeError(f"no voice for shot {s['id']}")
        D = max(3.0, dur(a) + 0.45); slow = min(1.8, max(1.0, D / clip_d))
        cap = text_png(f"{d}/c{s['id']}.png", (vw, vh), [(r, fs, (255, 255, 255, 255), y + i * int(fs * 1.35), 5) for i, r in enumerate(wrap(s["line_hi"], 24 if tall else 48)[:4])])
        mi = f"minterpolate=fps={int(round(FPS * slow))}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1," if slow > 1.15 else ""
        o = f"{d}/s{s['id']:03d}.mp4"
        sh(["ffmpeg", "-y", "-i", src, "-loop", "1", "-i", cap, "-i", a, "-filter_complex",
            f"[0:v]{mi}setpts={slow:.3f}*PTS,fps={FPS},tpad=stop_mode=clone:stop_duration={max(0, D - clip_d * slow) + 0.1:.2f},"
            f"scale={vw}:{vh}:force_original_aspect_ratio=increase:flags=lanczos,crop={vw}:{vh},setsar=1,eq=contrast=1.05:saturation=1.08[b];"
            f"[b][1:v]overlay=0:0,format=yuv420p[v];[2:a]adelay=120|120,aresample=48000,apad[a]", "-map", "[v]", "-map", "[a]", "-t", f"{D:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", o])
        segs.append(o); total += D; log(f"joined shot {s['id'] + 1}/{len(shots)}")
    open(f"{d}/l.txt", "w").write("".join(f"file '{p}'\n" for p in segs))
    sh(f"ffmpeg -y -f concat -safe 0 -i {d}/l.txt -c copy {d}/body.mp4")
    total = dur(f"{d}/body.mp4"); mus = music.get(plan.get("mood")) or next(iter(music.values()))
    sh(["ffmpeg", "-y", "-i", f"{d}/body.mp4", "-stream_loop", "-1", "-i", mus, "-filter_complex",
        f"[0:a]asplit=2[v][k];[1:a]aresample=48000,volume=0.32,afade=t=in:d=1,afade=t=out:st={max(0, total - 2):.2f}:d=2[m0];"
        "[m0][k]sidechaincompress=threshold=0.015:ratio=6:attack=25:release=450[m];[v][m]amix=inputs=2:normalize=0:duration=first,"
        "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total:.2f}", "-movflags", "+faststart", f"{W}/video.mp4"])
    th = text_png(f"{d}/t.png", (vw, vh), [(plan.get("thumb") or plan["title"], 150, (255, 221, 64, 255), int(vh * 0.68), 9)])
    sh(["ffmpeg", "-y", "-ss", "1.5", "-i", shot_files[have[0]], "-i", th, "-frames:v", "1", "-filter_complex",
        f"[0:v]scale={vw}:{vh}:force_original_aspect_ratio=increase,crop={vw}:{vh}[b];[b][1:v]overlay=0:0", "-q:v", "3", f"{W}/thumbnail.jpg"])
    return round(total, 1)

# ---------------- main ----------------
def main():
    log("mode", MODE, "budget", BUDGET, "cfg", json.dumps({k: v for k, v in CFG.items() if k != "seed"}))
    pip("diffusers>=0.33", "transformers>=4.46", "accelerate", "sentencepiece", "edge-tts", "imageio-ffmpeg", "bitsandbytes")
    plan_f, shots, music = find_inputs()
    if MODE == "bench":
        plan = {"n_shots": 2, "scenes": [{"scene": 0, "shots": [
            {"id": 0, "scene": 0, "prompt": "Slow dolly shot of a young Indian hero in a black leather jacket walking through a rain-soaked Mumbai street at night, neon lights, cinematic 35mm film still, dramatic lighting, film grain"},
            {"id": 1, "scene": 0, "prompt": "Drone shot over a golden palace in Rajasthan at dawn, birds flying, epic cinematic lighting, Indian feature film, highly detailed"}]}]}
        made = render_shots(plan, set(), BUDGET - 3)
        json.dump({"made": made, **PROGRESS, "minutes": round(mins(), 1)}, open(f"{W}/progress.json", "w"))
        return
    if MODE == "quick":
        plan = CFG["plan"]
        made = render_shots(plan, set(), BUDGET - 15)
        files = {i: f"{W}/shots/shot_{i:04d}.mp4" for i in made}
        make_music(f"{W}/music", plan.get("mood")); music = {os.path.basename(f)[:-4]: f for f in glob.glob(f"{W}/music/*.wav")}
        secs = quick_film(plan, files, music)
        json.dump({"made": len(made), "n_shots": plan["n_shots"], "seconds": secs, **PROGRESS, "minutes": round(mins(), 1)}, open(f"{W}/progress.json", "w"))
        return
    if MODE == "render":
        if plan_f: plan = json.load(open(plan_f))
        elif CFG.get("plan"):
            plan = CFG["plan"]; log("screenplay from CreatorPulse (Gemini):", plan.get("title_en"))
            if not plan.get("n_shots"):  # Gemini wrote cast + scenes; our own AI breaks scenes into shots here
                llm = LLM(); plan = finish_plan(llm, plan)
                del llm; import gc, torch; gc.collect(); torch.cuda.empty_cache()
        else:
            llm = LLM(); plan = write_plan(llm)
            del llm; import gc, torch; gc.collect(); torch.cuda.empty_cache()
        seed_pron(plan); json.dump(plan, open(f"{W}/movie.json", "w"), ensure_ascii=False, indent=1)
        if not music:
            make_music(f"{W}/music"); music = {os.path.basename(f)[:-4]: f for f in glob.glob(f"{W}/music/*.wav")}
        else:
            os.makedirs(f"{W}/music", exist_ok=True)
            for k, f in music.items(): shutil.copy(f, f"{W}/music/{k}.wav")
        made = render_shots(plan, set(shots), BUDGET - 9)
        allshots = dict(shots); allshots.update({i: f"{W}/shots/shot_{i:04d}.mp4" for i in made})
        try: make_teaser(plan, allshots, music, int(CFG.get("day", 1)))
        except Exception as e: log("teaser fail", e)
        json.dump({"made_today": len(made), "total": len(allshots), "n_shots": plan["n_shots"], **PROGRESS,
                   "minutes": round(mins(), 1)}, open(f"{W}/progress.json", "w"))
        return
    if MODE == "assemble":
        if not plan_f: raise SystemExit("no movie.json from render days")
        plan = seed_pron(json.load(open(plan_f)))
        if not music: make_music(f"{W}/music"); music = {os.path.basename(f)[:-4]: f for f in glob.glob(f"{W}/music/*.wav")}
        assemble(plan, shots, music)
        json.dump({"total": len(shots), "n_shots": plan["n_shots"], "minutes": round(mins(), 1)}, open(f"{W}/progress.json", "w"))

if __name__ == "__main__":
    try: main()
    except Exception:
        log("FATAL", traceback.format_exc()); raise

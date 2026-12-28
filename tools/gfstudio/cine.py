"""GLOBAL FUNN cinematic finishing pass (works on any finished mp4, 16:9 or 9:16).

Adds, with ffmpeg only (fast enough for the 1-vCPU VPS):
  * moving camera: slow push-in + handheld drift, and a zoom "punch" + light flash on every scene cut
  * film look: teal/orange grade, contrast, vignette, moving film grain
  * sound design: whoosh on cuts, low impact on the opening hook, soft riser into the first cut,
    mixed under the original voice/music, then loudness-normalised for YouTube (-14 LUFS)

Profiles: "energetic" (tech, comedy, Shorts), "story" (katha / mandir), "calm" (mantra jaap, BGM music).
Usage: python3 cine.py <in.mp4> [out.mp4] [--profile energetic|story|calm]
Never fails a render: on any error the original file is kept.
"""
import os, sys, json, math, re, shutil, subprocess, tempfile
import numpy as np, soundfile as sf

SR = 48000
PROFILES = {
    #            drift px, push, punch, flash, whoosh, boom, riser, grain, sat
    # glitch = RGB-split on cuts, leak = light-leak sweep after cuts, bars = cinema letterbox (16:9 only)
    "energetic": dict(drift=10, push=0.025, punch=0.07, flash=0.10, whoosh=0.55, boom=0.6, riser=0.35, grain=5, sat=1.12, gap=1.6, tint=(2, -2), glitch=9, leak=0.5, bars=0),
    "story":     dict(drift=7, push=0.03, punch=0.035, flash=0.05, whoosh=0.30, boom=0.35, riser=0.2, grain=4, sat=1.08, gap=3.0, tint=(-2, 3), glitch=0, leak=0.45, bars=0.055),
    "calm":      dict(drift=5, push=0.025, punch=0.0, flash=0.0, whoosh=0.0, boom=0.0, riser=0.0, grain=3, sat=1.05, gap=99, tint=(-1, 2), glitch=0, leak=0.0, bars=0),
}


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def probe(path):
    p = sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", path])
    d = json.loads(p.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = any(s["codec_type"] == "audio" for s in d["streams"])
    n, dd = v["r_frame_rate"].split("/")
    return int(v["width"]), int(v["height"]), float(n) / float(dd or 1), float(d["format"]["duration"]), a


def cuts(path, dur, min_gap):
    """scene-change times: per-frame scene scores on a small copy, then local peaks well above the
    video's own motion level (flat paper/motion-graphics cuts score only ~0.1-0.2)"""
    p = sh(["ffmpeg", "-hide_banner", "-i", path, "-an", "-vf", "scale=256:-2,select='gte(scene,0)',metadata=print", "-f", "null", "-"])
    ts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", p.stderr)]
    sc = [float(x) for x in re.findall(r"scene_score=([0-9.]+)", p.stderr)]
    n = min(len(ts), len(sc))
    if not n: return []
    a = np.array(sc[:n]); thr = max(0.08, float(np.median(a) + 6 * (np.median(np.abs(a - np.median(a))) + 1e-4)))
    cand = sorted(((a[i], ts[i]) for i in range(n) if a[i] >= thr and 0.6 < ts[i] < dur - 0.5), reverse=True)
    out = []
    for _, t in cand:  # strongest first, keep min_gap apart
        if all(abs(t - o) >= min_gap for o in out): out.append(round(t, 3))
    return sorted(out)[:90]


# ---------------- sound design (synthesised, no copyright) ----------------
def _env(n, a, r):
    e = np.ones(n); a = max(1, int(a * n)); e[:a] = np.linspace(0, 1, a)
    e[a:] = np.exp(-np.linspace(0, r, n - a)); return e


def whoosh(d=0.55, seed=0):
    rng = np.random.default_rng(seed); n = int(SR * d)
    x = rng.standard_normal(n)
    # sweeping band: one-pole low-pass whose cutoff rises then falls
    cut = np.sin(np.linspace(0, math.pi, n)) * 0.35 + 0.03
    y = np.zeros(n); s = 0.0
    for i in range(n): s += cut[i] * (x[i] - s); y[i] = s
    y = y - np.convolve(y, np.ones(40) / 40, "same")  # drop rumble
    y *= np.sin(np.linspace(0, math.pi, n)) ** 1.5
    return y / (np.abs(y).max() + 1e-9)


def boom(d=1.2):
    n = int(SR * d); t = np.arange(n) / SR
    f = 70 * np.exp(-t * 3) + 38
    y = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    y[:300] += np.random.default_rng(1).standard_normal(300) * np.linspace(0.6, 0, 300)
    return y / np.abs(y).max()


def riser(d=1.6):
    n = int(SR * d); t = np.arange(n) / SR
    f = 180 + 900 * (t / d) ** 2
    y = np.sin(2 * math.pi * np.cumsum(f) / SR) * 0.5 + np.random.default_rng(2).standard_normal(n) * 0.25 * (t / d)
    y *= (t / d) ** 2
    return y / np.abs(y).max()


def sfx_track(dur, cut_t, P):
    n = int(SR * (dur + 1)); tr = np.zeros(n)
    def put(sig, at, g):
        i = int(at * SR)
        if 0 <= i < n: j = min(n, i + len(sig)); tr[i:j] += sig[: j - i] * g
    if P["boom"]: put(boom(), 0.05, P["boom"])
    if P["riser"] and cut_t and cut_t[0] > 1.8: put(riser(), cut_t[0] - 1.6, P["riser"])
    for k, c in enumerate(cut_t):
        if P["whoosh"]: w = whoosh(0.5 + 0.15 * (k % 3), seed=k); put(w, c - 0.28, P["whoosh"])
        if P["boom"] and k % 4 == 3: put(boom(0.8), c, P["boom"] * 0.6)
    return np.stack([tr, tr], 1).astype(np.float32) * 0.5


# ---------------- picture ----------------
def vfilter(W, H, cut_t, P, dynamic=True):
    punch = "+".join(f"{P['punch']}*max(0,1-(t-{c})/0.35)*gte(t,{c})" for c in cut_t) if P["punch"] and cut_t else "0"
    flash = "+".join(f"{P['flash']}*max(0,1-(t-{c})/0.10)*gte(t,{c})" for c in cut_t) if P["flash"] and cut_t else "0"
    z = f"(1+{P['push']}+0.008*sin(2*PI*t/11)+({punch}))"
    dx, dy = P["drift"], P["drift"] * 0.6
    if dynamic:
        cam = (f"scale=w='trunc(iw*{z}/2)*2':h='trunc(ih*{z}/2)*2':eval=frame:flags=bilinear,"
               f"crop={W}:{H}:x='(iw-{W})/2+{dx}*sin(t*0.61)+{dx*0.4}*sin(t*1.7)':y='(ih-{H})/2+{dy}*cos(t*0.47)'")
    else:  # older ffmpeg: fixed zoom with drift only
        zz = 1 + P["push"] + 0.012
        cam = (f"scale={int(W * zz) // 2 * 2}:{int(H * zz) // 2 * 2},"
               f"crop={W}:{H}:x='(iw-{W})/2+{dx}*sin(t*0.61)':y='(ih-{H})/2+{dy}*cos(t*0.47)'")
    # grade kept in YUV (RGB filters like colorbalance/lut3d cost 3-5x more CPU on the 1-vCPU VPS)
    du, dv = P["tint"]
    look = (f"eq=brightness='{flash}':contrast=1.07:saturation={P['sat']}:gamma=0.98:eval=frame,"
            f"lutyuv=u='clip(val+{du},16,240)':v='clip(val+{dv},16,240)',"
            f"vignette=angle=PI/4.6,noise=alls={P['grain']}:allf=t+u,format=yuv420p")
    fx = ""
    if P.get("glitch") and cut_t:
        g = "+".join(f"between(t,{c},{c + 0.12:.3f})" for c in cut_t)
        fx += f",rgbashift=rh={P['glitch']}:bh=-{P['glitch']}:gv=2:enable='{g}'"
    if P.get("bars") and W > H:
        b = int(H * P["bars"]) // 2 * 2
        fx += f",drawbox=x=0:y=0:w=iw:h={b}:color=black:t=fill,drawbox=x=0:y=ih-{b}:w=iw:h={b}:color=black:t=fill"
    return cam + "," + look + fx + ",format=yuv420p"  # rgbashift turns the picture into RGB: go back to 4:2:0, 4:4:4 is refused by Instagram


def leak_clip(path, W, H, secs=1.4, fps=24):
    """warm light-leak sweep (synthesised): a soft orange-pink glow drifting across the frame"""
    w, h = 320, max(2, int(320 * H / W) // 2 * 2)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                             "-vf", f"scale={W}:{H}:flags=bicubic,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", path],
                            stdin=subprocess.PIPE)
    n = int(secs * fps)
    for i in range(n):
        u = i / max(1, n - 1); cx = -0.2 * w + 1.4 * w * u; cy = h * (0.3 + 0.2 * math.sin(u * 3))
        d = ((xx - cx) / (0.55 * w)) ** 2 + ((yy - cy) / (0.7 * h)) ** 2
        a = np.exp(-d * 2.2) * math.sin(math.pi * u)
        img = np.stack([255 * a, 140 * a, 90 * a], -1).clip(0, 255).astype(np.uint8)
        proc.stdin.write(img.tobytes())
    proc.stdin.close(); proc.wait()
    return proc.returncode == 0


def finish(src, dst=None, profile="energetic"):
    P = PROFILES.get(profile, PROFILES["energetic"])
    dst = dst or src
    W, H, fps, dur, has_a = probe(src)
    cut_t = cuts(src, dur, P["gap"])
    tmp = tempfile.mkdtemp(prefix="cine_")
    try:
        sfxp = os.path.join(tmp, "sfx.wav"); sf.write(sfxp, sfx_track(dur, cut_t, P), SR)
        out = os.path.join(tmp, "out.mp4")
        if has_a:
            af = "[0:a]aresample=48000,volume=1.0[v];[1:a]volume=1.0[s];[v][s]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
        else:
            af = "[1:a]atrim=0:%.3f,loudnorm=I=-14:TP=-1.5:LRA=11[a]" % dur
        ok = False
        leaks = [c for k, c in enumerate(cut_t) if k % 3 == 1][:30] if P.get("leak") else []
        lk = os.path.join(tmp, "leak.mp4")
        if leaks and not leak_clip(lk, W, H): leaks = []
        for dyn in (True, False):
            vchain = f"[0:v]{vfilter(W, H, cut_t, P, dyn)}[vo]"
            ins = ["-i", src, "-i", sfxp]
            if leaks and dyn:
                ins += ["-stream_loop", "-1", "-i", lk]
                en = "+".join(f"between(t,{c},{c + 1.35:.3f})" for c in leaks)
                vchain = (f"[0:v]{vfilter(W, H, cut_t, P, dyn)}[v0];[2:v]setpts=PTS-STARTPTS[lk];"
                          f"[v0][lk]blend=c0_mode=screen:c0_opacity={P['leak']}:c1_mode=normal:c1_opacity={P['leak'] * 0.35:.2f}:"
                          f"c2_mode=normal:c2_opacity={P['leak'] * 0.35:.2f}:shortest=1:enable='{en}'[vo]")
            cmd = ["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex",
                   f"{vchain};{af}", "-map", "[vo]", "-map", "[a]",
                   "-c:v", "libx264", "-preset", os.environ.get("CINE_PRESET", "veryfast"), "-crf", os.environ.get("CINE_CRF", "23"),
                   "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out]  # loudnorm would leave 96 kHz
            p = sh(["nice", "-n", "10"] + cmd)
            if p.returncode == 0 and os.path.getsize(out) > 10000: ok = True; break
            print("cine: retry", (p.stderr or "")[-300:], flush=True)
        if not ok: print("cine: kept original", src, flush=True); return False
        shutil.move(out, dst)
        print(f"cine: {os.path.basename(src)} {profile} cuts={len(cut_t)} dur={dur:.0f}s", flush=True)
        return True
    except Exception as e:
        print("cine: error, kept original:", e, flush=True); return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def profile_for(meta, fname):
    kind, show = meta.get("kind", ""), meta.get("show", "")
    if kind == "bgm" or show == "bhakti": return "calm"
    if show == "katha": return "energetic" if fname.startswith("short") else "story"
    return "energetic"


def finish_dir(d, skip_long_bgm=True):
    """apply to every mp4 of one output folder (video.mp4 / short.mp4) using its meta.json"""
    try: meta = json.load(open(os.path.join(d, "meta.json")))
    except Exception: meta = {}
    for fn in ("video.mp4", "short.mp4"):
        f = os.path.join(d, fn)
        if not os.path.exists(f): continue
        if skip_long_bgm and meta.get("kind") == "bgm" and fn == "video.mp4": continue  # 30-min music video stays light
        if meta.get("cine") and fn in meta["cine"]: continue
        if finish(f, f, profile_for(meta, fn)):
            meta.setdefault("cine", []).append(fn)
    if meta: json.dump(meta, open(os.path.join(d, "meta.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    prof = sys.argv[sys.argv.index("--profile") + 1] if "--profile" in sys.argv else "energetic"
    if a and os.path.isdir(a[0]): finish_dir(a[0])
    elif a: finish(a[0], a[1] if len(a) > 1 and not a[1] in PROFILES else None, prof)
    else: print(__doc__)

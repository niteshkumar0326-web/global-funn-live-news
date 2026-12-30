"""Song video: original devotional song (audio from songs/song_kernel.py) + photoreal AI art with slow camera, crossfades,
title card and a lower-third. python songvid.py <bhajan.py> <song.mp3> <out_dir>
-> video.mp4, short.mp4, thumbnail.jpg, meta.json (picked up by CreatorPulse autoplan)."""
import hashlib
import os, sys, json, math, importlib, subprocess, datetime
import numpy as np, cv2
APP = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, APP)
FPS = 24


def dur(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def text_rgba(size, lines):
    from PIL import Image, ImageDraw, ImageFont, features
    im = Image.new("RGBA", size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    eng = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
    for txt, fs, col, y, box in lines:
        if not txt: continue
        f = ImageFont.truetype(f"{APP}/fonts/Mukta-ExtraBold.ttf", fs, layout_engine=eng)
        while d.textlength(txt, font=f) > size[0] * .9 and fs > 18: fs -= 3; f = ImageFont.truetype(f"{APP}/fonts/Mukta-ExtraBold.ttf", fs, layout_engine=eng)
        w = d.textlength(txt, font=f); yy = y if y >= 0 else size[1] + y
        if box: d.rounded_rectangle([(size[0] - w) / 2 - 24, yy - 8, (size[0] + w) / 2 + 24, yy + fs * 1.35], 18, fill=(0, 0, 0, 140))
        d.text(((size[0] - w) / 2, yy), txt, font=f, fill=col, stroke_width=3, stroke_fill=(0, 0, 0, 255))
    a = np.array(im); return a[..., :3][..., ::-1].astype(np.float32), a[..., 3:4].astype(np.float32) / 255


def load_art(ep, W, H):
    import aiart
    out = []
    for i, pr in enumerate(ep.ART):
        p = aiart.fetch(f"{pr}, {ep.ART_STYLE}", 1344, 768, seed=int(hashlib.md5(ep.ID.encode()).hexdigest()[:4], 16) + i)
        img = cv2.imread(p) if p else None
        if img is None:  # soft saffron gradient if no art
            g = np.linspace(0, 1, H)[:, None, None]; img = (np.array([20, 60, 120]) * (1 - g) + np.array([40, 140, 230]) * g).astype(np.uint8) * np.ones((1, W, 1), np.uint8)
        out.append(img)
    return out


def frame_of(img, W, H, u, k):
    """slow push-in / pan (Ken Burns), alternating direction per image"""
    h0, w0 = img.shape[:2]; s = max(W / w0, H / h0) * (1.06 + .08 * u)
    dx = (w0 * s - W) * (.5 + .35 * (u - .5) * (1 if k % 2 else -1)); dy = (h0 * s - H) * (.5 + .2 * (u - .5))
    M = np.float32([[s, 0, -dx], [0, s, -dy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


def lay(fr, rgb, al, a):
    """text over the picture, only where there is text"""
    if a <= .01: return
    ys, xs = np.where(al[::4, ::4, 0] > 0)
    if not len(ys): return
    y0, y1, x0, x1 = max(0, ys.min() * 4 - 4), ys.max() * 4 + 8, max(0, xs.min() * 4 - 4), xs.max() * 4 + 8; q = al[y0:y1, x0:x1] * min(1, a); r = fr[y0:y1, x0:x1]
    r[:] = (r * (1 - q) + rgb[y0:y1, x0:x1] * q).astype(np.uint8)


def render(ep, arts, audio, path, W, H, t0, t1, title_secs=7.0, up=None):
    L = t1 - t0; n = int(L * FPS); per = L / len(arts); xf = 1.2
    arts = [cv2.addWeighted(a, 1.35, cv2.GaussianBlur(a, (0, 0), 1.1), -.35, 0) for a in arts]  # crisp after the enlargement
    title = ep.TITLE.split("|")[0].strip(); big, mid, low = (.085, .045, .034) if W > H else (.05, .028, .022)
    t_rgb, t_a = text_rgba((W, H), [(title, int(H * big), (255, 255, 255, 255), int(H * .38), False), ("॥ " + ep.CHANNEL + " ॥", int(H * mid), (255, 210, 80, 255), int(H * .52), False)])
    l_rgb, l_a = text_rgba((W, H), [("॥ " + title + "  •  " + ep.CHANNEL, int(H * low), (255, 255, 255, 255), -int(H * .085), True)])
    vf = ["-vf", f"scale={up[0]}:{up[1]}:flags=lanczos"] if up and tuple(up) != (W, H) else []
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-ss", str(t0), "-t", str(L), "-i", audio, *vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "256k", "-af", f"afade=t=in:d=1,afade=t=out:st={max(0, L - 2.5):.2f}:d=2.5", "-shortest", "-movflags", "+faststart", path],
                         stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS; k = min(len(arts) - 1, int(t / per)); q = (t - k * per) / per
        fr = frame_of(arts[k], W, H, q, k)
        if k + 1 < len(arts) and t > (k + 1) * per - xf:  # crossfade into the next image
            a = (t - ((k + 1) * per - xf)) / xf; fr = cv2.addWeighted(fr, 1 - a, frame_of(arts[k + 1], W, H, 0, k + 1), a, 0)
        if t < title_secs: lay(fr, t_rgb, t_a, min(1, t / .8, (title_secs - t) / .8))
        elif t < L - 3: lay(fr, l_rgb, l_a, min(1, (t - title_secs) / 1.0))
        g = min(1, t / .8, (L - t) / 1.2)  # fade from/to black
        if g < 1: fr = cv2.convertScaleAbs(fr, alpha=max(0, g))
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    return p.returncode == 0


def main(ep_path, audio, out):
    sys.path.insert(0, os.path.dirname(os.path.abspath(ep_path)))
    ep = importlib.import_module(os.path.basename(ep_path)[:-3]); os.makedirs(out, exist_ok=True)
    D = dur(audio)
    arts = load_art(ep, 1280, 720)
    is_julie = "julie" in str(getattr(ep, "CHANNEL", "")).lower()
    up_long = (3840, 2160) if os.environ.get("SONG_4K", "1") != "0" else (1920, 1080)  # 4K UHD for the best YouTube bitrate; 1080p after a failed (out of memory) render
    loop_min = float(getattr(ep, "LOOP_MINUTES", 0) or 0)
    if loop_min > D / 60 + 1:
        # long dhun: the take repeats with 5 s crossfades (its silent intro and tail cut off) into one long track, and one
        # cycle of pictures (all images, ~45 s each) is rendered once and repeated under it, so 35 minutes renders in minutes
        body = f"{out}/body.wav"; a0, a1 = min(6.0, D * .05), max(D - 6.0, D * .9)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a0:.2f}", "-to", f"{a1:.2f}", "-i", audio, "-ar", "48000", "-ac", "2", body], check=True)
        n = int(loop_min * 60 // ((a1 - a0) - 5)) + 1
        ins, fc, last = [], "", "[0:a]"
        for i in range(n): ins += ["-i", body]
        for i in range(1, n):
            fc += f"{last}[{i}:a]acrossfade=d=5:c1=tri:c2=tri[x{i}];"; last = f"[x{i}]"
        long_a = f"{out}/long.m4a"; T = loop_min * 60
        subprocess.run(["ffmpeg", "-y", "-v", "error"] + ins + ["-filter_complex", fc + f"{last}afade=t=in:d=3,afade=t=out:st={T - 6:.1f}:d=6[a]",
                        "-map", "[a]", "-t", f"{T:.1f}", "-c:a", "aac", "-b:a", "256k", long_a], check=True)
        cyc = min(T, max(len(arts) * 45.0, 240.0))
        render(ep, arts, long_a, f"{out}/cycle.mp4", 1920, 1080, 0, cyc, up=up_long)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", f"{out}/cycle.mp4", "-i", long_a, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "copy", "-t", f"{T:.1f}", "-movflags", "+faststart", f"{out}/video.mp4"], check=True)
        for f in (body, f"{out}/cycle.mp4"): os.remove(f)
        audio, D = long_a, T
    else:
        render(ep, arts, audio, f"{out}/video.mp4", 1920, 1080, 0, D, up=up_long)
    s0 = min(max(0, D * .28), max(0, D - 55)); vert = [cv2.resize(a[:, max(0, (a.shape[1] - int(a.shape[0] * 9 / 16)) // 2):][:, :int(a.shape[0] * 9 / 16)], (1080, 1920), interpolation=cv2.INTER_CUBIC) for a in arts]
    render(ep, vert[:3] or vert, audio, f"{out}/short.mp4", 1080, 1920, s0, min(D, s0 + 52), title_secs=4.0, up=(1080, 1920))
    th = frame_of(arts[min(1, len(arts) - 1)], 1280, 720, .5, 0)
    thumb_done = False
    if is_julie:
        try:
            import julie_thumb
            julie_thumb.compose_julie_thumbnail(
                th,
                headline=getattr(ep, "THUMB_TEXT", ep.TITLE.split("|")[0].strip()),
                subtitle=getattr(ep, "THUMB_SUB", "4K भजन • @JulieBhakti"),
                channel_badge="@JulieBhakti  •  4K BHAJAN",
                out_path=f"{out}/thumbnail.jpg",
            )
            thumb_done = True
        except Exception as e:
            print("songvid julie_thumb fallback:", e)
    if not thumb_done:
        th_f = th.astype(np.float32)
        rgb, a = text_rgba((1280, 720), [(getattr(ep, "THUMB_TEXT", ep.TITLE.split("|")[0].strip()), 96, (255, 225, 90, 255), 470, False), (getattr(ep, "THUMB_SUB", "राम धुन • 35 मिनट" if getattr(ep, "LOOP_MINUTES", 0) else "नया भजन"), 48, (255, 255, 255, 255), 60, True)])
        cv2.imwrite(f"{out}/thumbnail.jpg", np.clip(th_f * (1 - a) + rgb * a, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 94])
    meta = {"id": os.path.basename(out.rstrip("/")), "kind": "show", "show": "bhajan", "episode": ep.ID, "title": ep.TITLE[:100], "desc": ep.DESC,
            "tags": ep.TAGS, "short_title": ep.SHORT_TITLE[:100], "short_desc": ep.DESC.split("\n")[0][:200] + "\n#Shorts #Bhajan", "short_tags": ep.TAGS,
            "files": {"video": "video.mp4", "short": "short.mp4", "thumb": "thumbnail.jpg"}, "ai": True, "clean": 1, "duration": round(D, 1),
            "note": "AI music + voice: YouTube par 'Altered or synthetic content' = Yes."}
    json.dump(meta, open(f"{out}/meta.json", "w"), ensure_ascii=False, indent=1)
    if os.path.exists(f"{out}/long.m4a"): os.remove(f"{out}/long.m4a")
    print("songvid done", out, round(D, 1), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])

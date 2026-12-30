"""GLOBAL FUNN finishing pass for a finished mp4.

Owner 30 Dec 2026: every video had a "sunshine" and a haze over it and a sound on each picture change. So this pass no longer
touches the picture (no zoom, flash, light leak, grain, vignette or second encode) and adds no sound. It only brings the loudness
to YouTube's -14 LUFS. The video stream is copied bit by bit, so it stays as sharp as it was rendered.
Usage: python3 cine.py <in.mp4 | folder>
Never fails a render: on any error the original file is kept.
"""
import os, sys, json, shutil, subprocess, tempfile


def finish(src, dst=None, profile=""):
    dst = dst or src; tmp = tempfile.mkdtemp(prefix="cine_"); out = os.path.join(tmp, "out.mp4")
    try:
        p = subprocess.run(["nice", "-n", "10", "ffmpeg", "-y", "-loglevel", "error", "-i", src, "-map", "0:v", "-map", "0:a", "-c:v", "copy",
                            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out], capture_output=True, text=True)
        if p.returncode or os.path.getsize(out) < 10000: print("cine: kept original", src, (p.stderr or "")[-200:], flush=True); return False
        shutil.move(out, dst); print("cine: loudness only", os.path.basename(src), flush=True); return True
    except Exception as e:
        print("cine: error, kept original:", e, flush=True); return False
    finally: shutil.rmtree(tmp, ignore_errors=True)


def finish_dir(d):
    """video.mp4 and short.mp4 of one output folder, once each"""
    try: meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    except Exception: meta = {}
    for fn in ("video.mp4", "short.mp4"):
        f = os.path.join(d, fn)
        if os.path.exists(f) and fn not in (meta.get("cine") or []) and finish(f): meta.setdefault("cine", []).append(fn)
    if meta: json.dump(meta, open(os.path.join(d, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if a: finish_dir(a[0]) if os.path.isdir(a[0]) else finish(a[0])
    else: print(__doc__)

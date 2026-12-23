"""Filmora export pack: turns one finished CreatorPulse video folder into a zip that drops straight into
Filmora (or any editor) on the PC.

  1_Final/      the finished video(s) as uploaded
  2_Clips/      each video cut into its scenes (scene_01.mp4 ...), so Filmora gets separate clips on the timeline
  3_Audio/      the full soundtrack of each video as WAV
  4_Thumbnail/  thumbnail.jpg
  metadata.txt  title, description, tags (long + short)
  script.txt    narration lines, when the topic script is known
  README_Filmora.txt  how to import

Usage: python3 filmora_pack.py <out-folder>     (writes <out-folder>/filmora_pack.zip)
Status is kept in <out-folder>/filmora_pack.json: {"status": "building"|"ready"|"error", ...}
"""
import os, sys, json, glob, shutil, subprocess, tempfile, zipfile, importlib, datetime

APP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP); sys.path.insert(0, os.environ.get("GF_TOPICS", os.path.join(APP, "topics")))
import cine  # scene-cut detection is shared with the cinematic pass

MAX_CLIP_SOURCE_MIN = 20  # 30-min music beds stay one file: splitting them helps nobody
README = """GLOBAL FUNN AI  ->  Filmora Pack
================================

Filmora mein kaise lagayein (Filmora 16, Windows/Mac):
1. Is zip ko PC par Extract karein (right click -> Extract All).
2. Filmora kholein -> New Project. Aspect ratio: Long video 16:9, Short 9:16.
3. File -> Import Media -> '2_Clips' wala folder chunein. Saare scene clips Media mein aa jayenge.
4. Clips ko order mein (scene_01, scene_02 ...) timeline par kheenchein.
   Har clip mein uski apni awaaz pehle se judi hai, isliye sync nahi bigadta.
5. Ab Filmora ke effects lagayein: Transitions (clips ke beech), Titles, Stickers, Filters/LUT, AI tools.
6. Poori final video chahiye to '1_Final' wali file seedha timeline par daalein.
   Sirf soundtrack: '3_Audio'. Thumbnail: '4_Thumbnail'.
7. Captions: Filmora -> Speech to Text (Auto Captions), ya 'script.txt' se text copy karein.
8. Export -> MP4. Title/description/tags 'metadata.txt' mein hain.

Note: AI voice hai, isliye YouTube upload par 'Altered or synthetic content' = Yes chunein.
"""


def sh(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def status(folder, **kw):
    kw["at"] = datetime.datetime.now().isoformat(timespec="seconds")
    with open(os.path.join(folder, "filmora_pack.json"), "w") as fh:
        json.dump(kw, fh)


def split_scenes(src, dest_dir, name):
    dur = cine.probe(src)[3]
    if dur > MAX_CLIP_SOURCE_MIN * 60:
        return 0
    cut_t = sorted(t for t in cine.cuts(src, dur, 1.2) if 0.5 < t < dur - 0.5)
    edges = [0.0] + cut_t + [dur]
    os.makedirs(dest_dir, exist_ok=True)
    n = 0
    for a, b in zip(edges, edges[1:]):
        if b - a < 0.3:
            continue
        n += 1
        sh(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", src, "-t", f"{b - a:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", os.path.join(dest_dir, f"{name}_scene_{n:02d}.mp4")])
    return n


def script_lines(meta):
    try:
        for f in glob.glob(os.path.join(APP, "topics", "t_*.py")) + glob.glob(os.path.join(APP, "topics", "r_*.py")):
            mod = os.path.basename(f)[:-3]
            if mod[2:] != meta.get("id"):
                continue
            m = importlib.import_module(mod)
            return [str(sc[0]) for sc in getattr(m, "S", []) if sc and str(sc[0]).strip()]
    except Exception:
        pass
    return []


def build(folder):
    folder = os.path.abspath(folder)
    meta = {}
    if os.path.exists(os.path.join(folder, "meta.json")):
        meta = json.load(open(os.path.join(folder, "meta.json"), encoding="utf-8"))
    vids = [v for v in ("video.mp4", "short.mp4") if os.path.exists(os.path.join(folder, v))]
    if not vids:
        raise RuntimeError("is folder mein koi video nahi")
    status(folder, status="building")
    tmp = tempfile.mkdtemp(prefix="pack_")
    try:
        root = os.path.join(tmp, "GLOBAL_FUNN_" + os.path.basename(folder))
        for sub in ("1_Final", "2_Clips", "3_Audio", "4_Thumbnail"):
            os.makedirs(os.path.join(root, sub))
        clips = {}
        for v in vids:
            name = "Long" if v == "video.mp4" else "Short"
            src = os.path.join(folder, v)
            shutil.copy(src, os.path.join(root, "1_Final", f"{name}.mp4"))
            clips[name] = split_scenes(src, os.path.join(root, "2_Clips", name), name)
            sh(["nice", "-n", "15", "ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "2", "-ar", "48000",
                os.path.join(root, "3_Audio", f"{name}_audio.wav")])
        for t in ("thumbnail.jpg", "thumb.jpg"):
            if os.path.exists(os.path.join(folder, t)):
                shutil.copy(os.path.join(folder, t), os.path.join(root, "4_Thumbnail", "thumbnail.jpg"))
                break
        md = []
        for k, label in (("title", "TITLE"), ("desc", "DESCRIPTION"), ("tags", "TAGS"),
                         ("short_title", "SHORT TITLE"), ("short_desc", "SHORT DESCRIPTION"), ("short_tags", "SHORT TAGS")):
            val = meta.get(k)
            if val:
                md.append(f"{label}:\n{', '.join(val) if isinstance(val, list) else val}\n")
        open(os.path.join(root, "metadata.txt"), "w", encoding="utf-8").write("\n".join(md) or "(metadata nahi mila)\n")
        lines = script_lines(meta)
        if lines:
            open(os.path.join(root, "script.txt"), "w", encoding="utf-8").write("\n\n".join(lines) + "\n")
        open(os.path.join(root, "README_Filmora.txt"), "w", encoding="utf-8").write(README)
        part = os.path.join(folder, "filmora_pack.zip.part")
        with zipfile.ZipFile(part, "w", zipfile.ZIP_STORED, allowZip64=True) as z:  # mp4/wav barely compress
            for dp, _, fns in os.walk(root):
                for fn in sorted(fns):
                    p = os.path.join(dp, fn)
                    z.write(p, os.path.relpath(p, tmp))
        os.replace(part, os.path.join(folder, "filmora_pack.zip"))
        size = os.path.getsize(os.path.join(folder, "filmora_pack.zip"))
        status(folder, status="ready", size_mb=round(size / 1048576, 1), clips=clips)
        return os.path.join(folder, "filmora_pack.zip")
    except Exception as e:
        status(folder, status="error", error=str(e)[:300])
        raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    print(build(sys.argv[1]))

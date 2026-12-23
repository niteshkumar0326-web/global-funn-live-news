import os, sys, importlib, soundfile as sf
sys.path.insert(0, os.environ.get("GF_APP", "/app")); sys.path.insert(0, os.environ.get("GF_TOPICS", "/app/topics"))
from kokoro_onnx import Kokoro
m = importlib.import_module(sys.argv[1])
if not getattr(m, "WORK", None): m.WORK = os.path.join(os.environ.get("GF_WORK", "/data/work"), m.OUTNAME)
os.makedirs(m.WORK, exist_ok=True)
MD = os.environ.get("GF_MODELS", "/data/models")
k = Kokoro(MD + "/kokoro.onnx", MD + "/voices.bin")
for i, sc in enumerate(m.S):
    p = f"{m.WORK}/v{i:02d}.wav"
    if os.path.exists(p): continue
    a, sr = k.create(sc[0], voice=m.VOICE, speed=m.SPEED, lang="hi")
    import voicefx; a = voicefx.clean(a, sr)  # clear narration
    sf.write(p, a, sr); print("tts", i, round(len(a) / sr, 1), flush=True)

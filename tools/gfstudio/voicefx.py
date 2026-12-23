"""Clear narration for every video (documentary-style voice chain, research-based):
high-pass rumble, cut mud ~280 Hz, add warmth ~120 Hz and presence ~3.5 kHz, tame "s" sounds, gentle compression
so every word is heard evenly, then a peak limiter. Music beds are mixed 18-24 dB under the voice (see mix_bed)."""
import subprocess
import numpy as np

CHAIN = ("highpass=f=75,equalizer=f=120:t=q:w=1.0:g=1.5,equalizer=f=280:t=q:w=1.1:g=-3,equalizer=f=3500:t=q:w=1.2:g=3.5,"
         "deesser=i=0.35,acompressor=threshold=0.1:ratio=3:attack=8:release=120:makeup=1.6,alimiter=limit=0.93:level=false")


def clean(a, sr):
    """numpy mono float32 -> processed numpy (same length); returns the input unchanged if ffmpeg fails"""
    a = np.asarray(a, np.float32)
    if a.size < sr // 10: return a
    for chain in (CHAIN, CHAIN.replace("deesser=i=0.35,", "")):
        p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", chain,
                            "-f", "f32le", "-ar", str(sr), "-ac", "1", "-"], input=a.tobytes(), capture_output=True)
        if p.returncode == 0 and len(p.stdout) >= 4:
            b = np.frombuffer(p.stdout, np.float32)
            return np.pad(b, (0, max(0, len(a) - len(b))))[:len(a)].copy()
    return a


def mix_bed(voice, bed, sr, under_db=20.0, gap_db=12.0):
    """music bed level set from the voice's own loudness: ~under_db below the voice while someone speaks,
    gap_db below between lines (smooth ducking), so narration always stays clear"""
    v = np.asarray(voice, np.float32); b = np.asarray(bed, np.float32)[:len(v)]
    b = np.pad(b, (0, len(v) - len(b)))
    rms = lambda x: float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    act = np.abs(v) > 0.02
    vr = rms(v[act]) if act.any() else rms(v); br = rms(b)
    win = max(1, sr // 4); env = np.convolve(act.astype(np.float32), np.ones(win) / win, "same")
    db = -under_db * env - gap_db * (1 - env)
    return b * (vr / br) * (10 ** (db / 20))

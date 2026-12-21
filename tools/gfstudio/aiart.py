"""Nano Banana bridge for the video engines: AI scene art (free) with cache, pacing and placeholder guard.
Order: Cloudflare Workers AI (settings cf_account+cf_token, commercial-OK) -> Gemini (GEMINI_API_KEY, if the account has image quota) -> Pollinations with free key (settings 'pollinations_key'
or POLLINATIONS_KEY) -> anonymous Pollinations (slow: ~1 image / 45 s). Rejects the 'free limit reached' card."""
import os, json, time, hashlib, urllib.request, urllib.parse, base64
import numpy as np, cv2

CACHE = os.environ.get("GF_AIART", "/data/aiart"); os.makedirs(CACHE, exist_ok=True)
_last = [0.0]


def _set(name, env=""):
    k = os.environ.get(env, "") if env else ""
    if not k:
        try: k = json.load(open("/data/pulse/settings.json")).get(name, "")
        except Exception: pass
    return str(k).strip()


def _key(): return _set("pollinations_key", "POLLINATIONS_KEY")


def _crop(img, w, h):
    """center-crop any image to the w:h aspect, then resize"""
    H, W = img.shape[:2]; r = w / h
    if W / H > r: nw = int(H * r); img = img[:, (W - nw) // 2:(W - nw) // 2 + nw]
    else: nh = int(W / r); img = img[(H - nh) // 2:(H - nh) // 2 + nh]
    return cv2.resize(img, (w, h), interpolation=cv2.INTER_LANCZOS4)


def _cloudflare(prompt, seed):
    """Cloudflare Workers AI flux-1-schnell (free daily neurons, no card). settings: cf_account + cf_token"""
    acc, tok = _set("cf_account", "CF_ACCOUNT"), _set("cf_token", "CF_TOKEN")
    if not (acc and tok): return None
    body = json.dumps({"prompt": prompt[:2000], "steps": 6, "seed": seed}).encode()
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                                 data=body, headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: j = json.load(r)
        img = (j.get("result") or {}).get("image")
        return base64.b64decode(img) if img else None
    except Exception: return None


def _ok(img):
    """reject blank/limit-reached cards: those have a flat light band over the lower third"""
    if img is None or img.shape[0] < 200: return False
    low = img[int(img.shape[0] * .62):]
    if low.mean() > 225 and low.std() < 28: return False
    return img.std() > 18


def _get(url, headers=None, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "GlobalFunnStudio/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()


def _gemini(prompt):
    key = _set("gemini_key", "GEMINI_API_KEY")
    if not key: return None
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}}).encode()
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image:generateContent?key={key}",
                                 data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: j = json.load(r)
        for p in j["candidates"][0]["content"]["parts"]:
            if p.get("inlineData", {}).get("data"): return base64.b64decode(p["inlineData"]["data"])
    except Exception: return None


def fetch(prompt, w=1280, h=720, seed=1, retries=3):
    """returns path of a cached JPEG, or None (caller falls back to drawn sets)"""
    hid = hashlib.sha1(f"{prompt}|{w}x{h}|{seed}".encode()).hexdigest()[:16]; path = f"{CACHE}/{hid}.jpg"
    if os.path.exists(path): return path
    q = urllib.parse.quote(prompt[:900]); key = _key()
    for a in range(retries):
        data = _cloudflare(prompt, seed + a)
        if data is None and a == 0: data = _gemini(prompt + f". Aspect ratio {w}:{h}.")
        if data is None:
            gap = 6 if key else 46
            wait = _last[0] + gap - time.time()
            if wait > 0: time.sleep(wait)
            _last[0] = time.time()
            try:
                if key:
                    data = _get(f"https://gen.pollinations.ai/image/{q}?width={w}&height={h}&seed={seed + a}&model=flux&nologo=true",
                                {"Authorization": f"Bearer {key}"})
                else:
                    data = _get(f"https://image.pollinations.ai/prompt/{q}?width={w}&height={h}&seed={seed + a}&model=flux&nologo=true")
            except Exception:
                data = None
        if data:
            img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if _ok(img):
                img = _crop(img, w, h) if img.shape[:2] != (h, w) else img
                cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, 92]); return path
        time.sleep(5)
    return None

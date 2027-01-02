"""Real pictures for GLOBAL FUNN's gadget, AI and safety videos (owner, 2 Jan 2027: "har video ek dusre se alag; jis product ki baat ho rahi
hai usi ki photo"). Causes found that day: one GitHub template showed the same ten drawn pictures in every phone, tablet and laptop video, and
FunnCut let the picture AI invent faces where the narration spoke about a phone.

dress(project, topic) gives every scene its picture:
  * the sentence names a product -> a photo of exactly that model, from its maker's own page or from Wikimedia Commons (credited)
  * it speaks about a thing (charger, earbuds, SIM card) -> a free-licensed photo whose own title names that thing, never used in another video
  * neither found -> an AI picture of the thing alone, never of a stranger's face
A video about products is refused (Missing) when a product has no real photo: no look-alikes, ever."""
import os, re, json, html, time, hashlib, urllib.request, urllib.parse, urllib.error
import numpy as np, cv2
import aiart, pulse

UA = "GLOBAL-FUNN-research/1.0 (https://ai.globalfunn.in)"; W, H = 1344, 768
USED = f"{pulse.DATA}/pulse/photos_used.json"
OFFICIAL = ("nothing.tech", "po.co", "poco.in", "poco.net", "mi.com", "samsung.com", "oppo.com", "vivo.com", "realme.com", "oneplus.com", "oneplus.in", "motorola.com", "motorola.in", "iqoo.com", "apple.com",
            "store.google", "google.com", "lenovo.com", "hp.com", "dell.com", "asus.com", "acer.com", "msi.com", "honor.com", "honor.in", "infinixmobility.com", "tecno-mobile.com", "tecno-mobile.in", "itel-india.com", "itel-life.com",
            "lavamobiles.com", "hmd.com", "nokia.com", "sony.com", "sony.co.in", "jbl.com", "boat-lifestyle.com", "gonoise.com", "xiaomi.com", "redmi.com", "microsoft.com", "ai-plus.com", "ai.plus")
GENERIC = {"phone", "mobile", "smartphone", "tablet", "laptop", "the", "and", "india", "new", "edition"}


class Missing(Exception): pass
class Later(Exception): pass  # the sites were slow or busy, which says nothing about the product: tried again


def log(*a): print("[photos]", *a, flush=True)
def _get(u, n=12_000_000, timeout=30, ua=None):
    with urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(u, safe="%/:=&?~#+!$,;'@()*[]"), headers={"User-Agent": ua or UA, "Accept-Language": "en-IN,en"}), timeout=timeout) as r: return r.read(n)
LAST = {}; SLOW = []; SPECS = {}


def fetch(u):
    """a picture from a photo site, without hurrying it: a second between two, and one patient retry when it says 'too many'"""
    host = urllib.parse.urlparse(u).hostname or ""
    for i in (0, 1):
        time.sleep(max(0, LAST.get(host, 0) + 1.2 - time.time())); LAST[host] = time.time()
        try: return _get(u)
        except urllib.error.HTTPError as e:
            if e.code != 429 or i: raise RuntimeError(f"{host} {e.code}") from e
            ra = e.headers.get("Retry-After", "") if e.headers else ""; time.sleep(min(60, int(ra) if ra.isdigit() else 20))
def words(name): return [w for w in re.findall(r"[a-z]*\d+[a-z+]*|[a-z]+\+?", name.lower()) if w != "5g"]
def squash(t): return re.sub(r"[^a-z0-9+]", "", urllib.parse.unquote(t).lower().replace("plus", "+"))


def names(name, text):
    """does this text speak of exactly this model? 'Galaxy M17' must not match 'Galaxy M17 Pro' pages by number alone, nor 'M170'"""
    t = " " + re.sub(r"[^a-z0-9+]+", " ", urllib.parse.unquote(text).lower()) + " "; need = [w for w in words(name) if w not in GENERIC]
    if not need: return False
    joined = t.replace(" ", "")
    for w in need:
        if re.search(rf" {re.escape(w)} ", t): continue
        if any(c.isdigit() for c in w) and re.search(rf"(?<![0-9]){re.escape(w)}(?![0-9a-z+])", joined + " "): continue
        if not any(c.isdigit() for c in w) and w in joined: continue
        return False
    for v in ("pro", "ultra", "max", "lite", "neo", "power", "mini", "fe"):  # another version of the model is another product
        if v not in need and re.search(rf"{re.escape(need[-1])}\s*{v}\b", t): return False
    return True


def official(url):
    h = (urllib.parse.urlparse(url).hostname or "").lower(); return any(h == d or h.endswith("." + d) for d in OFFICIAL)


BAD = re.compile(r"logo|icon|sprite|badge|banner-?text|award|avatar|flag|payment|qr|placeholder|favicon|\.svg|\.gif|energy|label", re.I)


def page_pictures(url, name):
    """picture addresses on a maker's page that belong to this model"""
    h = _get(url, 4_000_000, timeout=30, ua="Mozilla/5.0 (compatible; GLOBAL-FUNN-research/1.0; +https://ai.globalfunn.in)").decode("utf-8", "ignore")
    far = []; title = html.unescape((re.search(r"<title[^>]*>(.*?)</title>", h, re.S) or [0, ""])[1]); about = names(name, title) or names(name, url); out = []
    metas = re.findall(r"<meta[^>]+(?:og:image|twitter:image)[^>]*>", h, re.I)
    if about:
        for m in metas:
            c = re.search(r'content=["\']([^"\']+)', m)
            if c: out.append(c[1])
    for tag in re.findall(r"<(?:img|source)\b[^>]+>", h, re.I)[:400]:
        alt = html.unescape((re.search(r'alt=["\']([^"\']*)', tag) or [0, ""])[1])
        for u in re.findall(r'(?:src|data-src|srcset|data-srcset|data-original)=["\']([^"\']+)', tag):
            u = u.split(",")[-1].strip().split(" ")[0] if " " in u else u
            if names(name, u.split('?')[0].rsplit('/', 1)[-1]) or (names(name, alt) and len(alt) < 90): out.append(u)  # the file's own name; a product page also holds slogans and mood pictures
            elif names(name, u) or names(name, alt): far.append(u)  # only the folder names it: taken when the picture looks like a device
    return [(urllib.parse.urljoin(url, html.unescape(u)), u in out) for u in dict.fromkeys(out + far) if not u.startswith("data:") and not BAD.search(u.split("?")[0].rsplit("/", 1)[-1])]


def picture(data, least=560):
    """bytes -> BGR on a plain ground, or None for small, empty or strip-shaped pictures"""
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or im.ndim < 3 or max(im.shape[:2]) < least or min(im.shape[:2]) < 300 or not .38 < im.shape[1] / im.shape[0] < 2.8: return None
    if im.shape[2] == 4:
        a = im[..., 3:].astype(np.float32) / 255
        if a.mean() < .06: return None
        im = (im[..., :3] * a + 246 * (1 - a)).astype(np.uint8)
    im = im[..., :3]; return None if im.std() < 12 else im


def device_like(im):
    """one solid, detailed object on a plain ground: a product shot, not a slogan, an empty frame or a mood picture"""
    s_ = cv2.resize(im, (200, int(200 * im.shape[0] / im.shape[1]))); rim = np.concatenate([s_[0], s_[-1], s_[:, 0], s_[:, -1]]).astype(np.float32); base = np.median(rim, 0)
    if np.abs(rim - base).mean() > 12: return False
    fg = (np.abs(s_.astype(np.float32) - base).max(2) > 18).astype(np.uint8); fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); n, _, st, _ = cv2.connectedComponentsWithStats(fg)
    if n < 2: return False
    big = st[1:, cv2.CC_STAT_AREA].max(); k = 1 + int(st[1:, cv2.CC_STAT_AREA].argmax()); solid = big / max(1, st[k, cv2.CC_STAT_WIDTH] * st[k, cv2.CC_STAT_HEIGHT])
    x, y, w, h = st[k, :4]; H_, W_ = fg.shape
    if (x <= 1) + (y <= 1) + (x + w >= W_ - 1) + (y + h >= H_ - 1) >= 2: return False  # an ornament in a corner
    return .05 < big / fg.size < .85 and big > .6 * fg.sum() and solid > .45 and s_[fg > 0].std() > 24


def plain_rim(im):
    rim = np.concatenate([im[:4].reshape(-1, 3), im[-4:].reshape(-1, 3), im[:, :4].reshape(-1, 3), im[:, -4:].reshape(-1, 3)]).astype(np.float32); return np.abs(rim - np.median(rim, 0)).mean() < 9


def trim(im):
    """the empty ground around a product goes, so the product is large on the screen"""
    if not plain_rim(im): return im
    d = (np.abs(im.astype(np.int16) - np.median(np.concatenate([im[0], im[-1]]), 0)).max(2) > 14); ys, xs = np.where(d.any(1))[0], np.where(d.any(0))[0]
    if len(ys) < 50 or len(xs) < 50: return im
    m = int(.05 * max(len(ys), len(xs))) + 4; return im[max(0, ys[0] - m):ys[-1] + m, max(0, xs[0] - m):xs[-1] + m]


def sharp(im):
    """not a blurred macro: enough of the picture holds fine detail (owner 30 Dec: crystal clear pictures only)"""
    g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (640, int(640 * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA); e = np.abs(cv2.Laplacian(g, cv2.CV_32F)); h, w = e.shape
    cells = [e[y:y + h // 6, x:x + w // 6].mean() for y in range(0, h - h // 6 + 1, h // 6) for x in range(0, w - w // 6 + 1, w // 6)]; return float(np.sort(cells)[-12:].mean()) > 6


def finger(im):
    g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (9, 8), interpolation=cv2.INTER_AREA).astype(int); return (g[:, 1:] > g[:, :-1]).flatten()


def commons(query, ok, n=3, least=900):
    """[(picture, credit, address)] from Wikimedia Commons with a free licence; ok(title) decides whether it is the right thing"""
    out = []; api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=40&prop=imageinfo&iiprop=url|size|mime|extmetadata&iiurlwidth=1920&gsrsearch="
                     + urllib.parse.quote(query + " filetype:bitmap"))
    for wait in (0, 6, 20, 45):  # Commons answers quick questions with an error and no pages
        time.sleep(wait or 1.2)
        try: d = json.loads(_get(api))
        except Exception as e: d = {"error": str(e)[:60]}
        if "error" not in d: break
    if "error" in d: log("commons", query, str(d["error"])[:80]); SLOW.append("commons")
    pages = sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    strip = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", x or ""))).strip()
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata") or {}; lic = strip((md.get("LicenseShortName") or {}).get("value"))
        if ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < least or not ii.get("thumburl") or not ok(p.get("title", "")) or not re.search(r"(?i)^cc|public domain|^pd", lic): continue
        out.append((ii["thumburl"], f"{strip((md.get('Artist') or {}).get('value'))[:40] or 'Wikimedia Commons'}, {lic}, Wikimedia Commons"))
        if len(out) >= n: break
    return out


def stills(thing, ok, n=12):
    """free photos of an everyday thing: Pixabay (its tags must name the thing) when the key is saved, then Wikimedia Commons"""
    out = []; key = (pulse.settings().get("pixabay_key") or "").strip()
    if key:
        try:
            d = json.loads(_get("https://pixabay.com/api/?" + urllib.parse.urlencode({"key": key, "q": thing[:90], "image_type": "photo", "orientation": "horizontal", "min_width": 1200, "per_page": 60, "safesearch": "true"})))
            out = [(h["largeImageURL"], f"{h.get('user', '')[:30]}, Pixabay") for h in d.get("hits") or [] if ok(h.get("tags", "")) and not re.search(r"woman|man|girl|boy|people|person|model|portrait", h.get("tags", ""))][:n]
        except Exception as e: log("pixabay", str(e)[:60])
    if len(out) < n or key:  # a few from the second source too, in case the first refuses its pictures
        try: out += commons(thing, ok, max(4, n - len(out)))
        except Exception as e: log("commons", str(e)[:60])
    return out


def seen_by_ai(name, ims):
    """second look by Gemini (when its key works): numbers of the pictures that really show this device. None = nobody could look"""
    key = (pulse.settings().get("gemini_key") or "").strip()
    if not key or not ims: return None
    import base64
    sheet = np.vstack([np.hstack([cv2.copyMakeBorder(cv2.resize(canvas(im, 0), (448, 256)), 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=(0, 0, 255)) for im in (ims[i:i + 2] + [np.full((300, 500, 3), 128, np.uint8)])[:2]]) for i in range(0, len(ims), 2)])
    body = {"contents": [{"parts": [{"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(cv2.imencode(".jpg", sheet)[1].tobytes()).decode()}},
            {"text": f"{len(ims)} pictures in reading order, two per row, numbered from 1, from the maker's page of the {name}. Which ones clearly show the device itself (whole or a recognisable part)? Not slogans, graphics, mood pictures or other devices. JSON: {{\"ok\": [1, 2]}}"}]}], "generationConfig": {"responseMimeType": "application/json"}}
    for m in ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-flash-latest"):
        try:
            r = pulse.req(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}", "POST", body, timeout=60)
            return [int(x) - 1 for x in json.loads(r["candidates"][0]["content"]["parts"][0]["text"])["ok"] if 1 <= int(x) <= len(ims)]
        except Exception as e: log("second look", m, type(e).__name__)
    return None


def product_photos(name, n=5):
    """pictures of the model, checked: clear product shots first, then a second look where possible"""
    got = gather(name, n + 3); best = [x for x in got if device_like(x[0])]; rest = [x for x in got if not device_like(x[0])]
    dark = lambda im: np.median(np.concatenate([im[0], im[-1]])) < 40; light = [x for x in best if not dark(x[0])]; best = light if len(light) >= 2 else light + [x for x in best if dark(x[0])]  # black ones are mostly launch teasers
    got = best if len(best) >= (2 if len(light) >= 2 else 3) else (best + [x for x in rest if not plain_rim(x[0])]) or rest
    ok = seen_by_ai(name, [im for im, _ in got])
    return ([got[i] for i in ok] if ok is not None else got)[:n]


def gather(name, n):
    """[(picture, credit)] of exactly this model: the maker's pages first, then Commons"""
    import funncut
    got, marks = [], []
    def take(u, credit, sure=True):
        try: im = picture(fetch(u))
        except Exception: return
        if im is None or not (sure or device_like(im)): return
        t = trim(im).astype(np.int16)
        if (np.abs(t - np.median(t.reshape(-1, 3), 0)).max(2) < 8).mean() > .86: return  # nearly empty: an ornament of the page
        f = finger(im)
        if any((f != g).sum() < 7 for g in marks): return  # the same picture in another size
        marks.append(f); got.append((im, credit))
    pages = []
    try:
        rows = json.loads(funncut._mcp("https://search.parallel.ai/mcp", "web_search", {"objective": f"The manufacturer's own official product page (and press page) for the {name}, with product photos", "search_queries": [f"{name} official site", f"{name} India official product page", f"{name} design images official"]})).get("results") or []
        pages = [str(r.get("url") or "") for r in rows]
    except Exception as e: log("search", str(e)[:100])
    try: pages += re.findall(r"^URL: (\S+)", funncut._mcp("https://mcp.exa.ai/mcp", "web_search_exa", {"query": f"{name} official product page", "numResults": 8}), re.M)
    except Exception as e: log("search 2", str(e)[:100])
    for u in [u for u in dict.fromkeys(pages) if official(u)][:6]:
        try: pics = page_pictures(u, name)
        except Exception as e:
            log("page", u[:80], str(e)[:60])
            if "timed out" in str(e): SLOW.append(u)
            continue
        host = urllib.parse.urlparse(u).hostname.removeprefix("www.")
        for p, sure in pics[:24]:
            take(p, host, sure)
            if len(got) >= n: return got
    try:
        for u, c in commons(name, lambda t: names(name, t), 4):
            take(u, c)
            if len(got) >= n: break
    except Exception as e: log("commons", str(e)[:80])
    return got


def parts(im):
    """one photo, several looks: the whole product, its upper and lower half and its most detailed corner (the camera, the ports), as far as the photo is large enough"""
    t = trim(im); h, w = t.shape[:2]; out = [(im, False, 0)]
    if h >= 500: out += [(im, True, 1), (im, True, 0)]
    ch, cw = int(h * .46), int(min(w, h * .46 * 1.5))
    if ch >= 320 and cw >= 320:
        e = np.abs(cv2.Laplacian(cv2.GaussianBlur(cv2.cvtColor(t, cv2.COLOR_BGR2GRAY), (0, 0), 2), cv2.CV_32F)); s = cv2.integral(e); ys = range(0, h - ch + 1, max(1, ch // 8)); xs = range(0, w - cw + 1, max(1, cw // 8))
        y, x = max(((y, x) for y in ys for x in xs), key=lambda p: s[p[0] + ch, p[1] + cw] - s[p[0], p[1] + cw] - s[p[0] + ch, p[1]] + s[p[0], p[1]])
        k = max(W / cw, H / ch); r = cv2.resize(t[y:y + ch, x:x + cw], (int(cw * k + .5), int(ch * k + .5)), interpolation=cv2.INTER_LANCZOS4); a, b = (r.shape[0] - H) // 2, (r.shape[1] - W) // 2; out.append((r[a:a + H, b:b + W], None, 0))
    return out


def canvas(im, seed, close=False):
    """the whole product, large, on a clean ground of its own colour (a second view goes closer); real photos fill the picture"""
    im = trim(im)
    h, w = im.shape[:2]; rim = np.concatenate([im[:4].reshape(-1, 3), im[-4:].reshape(-1, 3), im[:, :4].reshape(-1, 3), im[:, -4:].reshape(-1, 3)]); base = np.median(rim, 0); plain = np.abs(rim - base).mean() < 9
    if close:  # upper or lower part of the product
        ch = int(h * .62); y = 0 if seed % 2 else h - ch; cw = min(w, int(ch * W / H)); x = (w - cw) // 2; im = im[y:y + ch, x:x + cw]; h, w = im.shape[:2]
    if not plain and w / h > 1.2:
        k = max(W / w, H / h); r = cv2.resize(im, (int(w * k + .5), int(h * k + .5)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4); y, x = (r.shape[0] - H) // 2, (r.shape[1] - W) // 2; return r[y:y + H, x:x + W]
    k = min(W * (.84 if close else .74) / w, H * (.9 if close else .74) / h); nw, nh = int(w * k), int(h * k); r = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)
    gx, gy = np.meshgrid(np.linspace(-1, 1, W, dtype=np.float32), np.linspace(-1, 1, H, dtype=np.float32)); g = np.clip(gx ** 2 * .5 + gy ** 2 * .5, 0, 1)[..., None]
    col = base.astype(np.float32) if plain else np.array([(70, 52, 30), (40, 30, 60), (60, 60, 24), (34, 44, 66)][seed % 4], np.float32)
    out = np.clip(col * (1 if plain else 1 - .16 * g) * np.ones((H, W, 1), np.float32), 0, 255).astype(np.uint8); y, x = (H - nh) // 2, (W - nw) // 2
    if plain:  # soft edge, so the photo's ground melts into ours
        a = np.zeros((nh, nw), np.float32); e = max(3, int(min(nh, nw) * .03)); a[e:-e, e:-e] = 1; a = cv2.GaussianBlur(a, (0, 0), e * .5)[..., None]
        out[y:y + nh, x:x + nw] = (r * a + out[y:y + nh, x:x + nw] * (1 - a)).astype(np.uint8)
    else: out[y:y + nh, x:x + nw] = r
    return out


def keep(im):
    """picture -> 'media:m_<id>' in the art cache (GitHub renders fetch it from there)"""
    ok, b = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95]); k = "m_" + hashlib.md5(b.tobytes()).hexdigest()[:12]
    open(f"{aiart.CACHE}/{k}.jpg", "wb").write(b.tobytes()); return "media:" + k


def used():
    try: return {k: t for k, t in json.load(open(USED)).items() if time.time() - t < 90 * 86400}
    except Exception: return {}


def subjects(proj, topic):
    """what each scene shows: (list of products, {scene number: product number or -1, thing})"""
    import llm
    sc = [(i, s) for i, s in enumerate(proj["scenes"])]
    ask = lambda prefer: llm.ask_json("You choose what is SEEN while each line of a Hindi tech video is spoken. Return ONLY JSON.",
                     f"Topic: {topic}\nVideo title: {proj['title']}\nLines:\n" + "\n".join(f"{i}: {(s.get('say') or s.get('title') or '')[:260]}" for i, s in sc) +
                     "\n\nproducts: the exact model names (maker + model in English, e.g. 'POCO M8x 5G') that the video is about; [] when it is a general guide or a safety or AI topic. Never a guess, never a brand alone.\n"
                     "scenes: for EVERY line: i, p = index in products of the model this line speaks about (-1 when none; a line that goes on about the last named model keeps it), "
                     "thing = the one real object the line is about, 1-3 plain English words that a photo's title would contain ('USB-C charger', 'SIM card', 'wireless earbuds', 'laptop keyboard'); concrete things only, no people, no ideas; "
                     "spec = the one detail of this line worth reading on the screen (battery, camera, display, price, charging), 2-4 words copied exactly as they stand in the line, numbers included; '' when the line has none.\n"
                     'JSON: {"products": ["..."], "scenes": [{"i": 0, "p": -1, "thing": "...", "spec": ""}]}', max_new=6000, prefer=prefer)
    named = versus(f"{proj['title']} | {topic}"); best = ([], {}); err = None
    for prefer in (["gemini", "groq", "openrouter"], ["groq", "openrouter", "gemini"], ["openrouter", "groq", "gemini"]):  # the free models answer in different shapes; ask the next one until every line is placed
        try: pr, m = read_answer(ask(prefer), len(proj["scenes"]))
        except Exception as e: err = e; continue
        if len(m) > len(best[1]) or (pr and not best[0]): best = (pr, m)
        if len(m) >= .7 * len(proj["scenes"]) and len(pr) >= len(named): return pr, m
        log("answer incomplete:", len(pr), "products,", len(m), "of", len(proj["scenes"]), "lines")
    if not best[1]: raise err or RuntimeError("no answer about the pictures")  # nobody answered: tried again later, not the topic's fault
    if named and not best[0]: raise RuntimeError("models of the title not placed on the lines")
    return best


def versus(title):
    """['Samsung Galaxy M17 5G', 'OPPO K14x 5G'] from 'Samsung Galaxy M17 5G vs OPPO K14x 5G | ...'"""
    for part in re.split(r"\s[|—:]\s|\|", title):
        x = [re.sub(r"[^\w+() .-]", "", y).strip() for y in re.split(r"\s+vs\.?\s+", part, flags=re.I)]
        if len(x) >= 2 and all(re.search(r"[A-Za-z]", y) and re.search(r"\d", y) and len(y.split()) <= 6 for y in x): return x[:4]
    return []


def read_answer(d, n):
    """the model's answer in whatever shape -> (products, {line: (product, thing)})"""
    if isinstance(d, list): d = {"products": next((x["products"] for x in d if isinstance(x, dict) and x.get("products")), []), "scenes": next((x["scenes"] for x in d if isinstance(x, dict) and x.get("scenes")), d)}
    raw = [(x.get("name") or x.get("model") or x.get("product") or "") if isinstance(x, dict) else x for x in d.get("products") or []]; sc = d.get("scenes") or d.get("lines") or []
    if isinstance(sc, dict): sc = [dict(v, i=k) if isinstance(v, dict) else {"i": k, "thing": v} for k, v in sc.items()]
    clean = [re.sub(r"\s+", " ", str(x)).strip()[:60] for x in raw]; good = [i for i, x in enumerate(clean) if any(c.isdigit() for c in x) or len(x.split()) >= 2][:6]; m = {}
    for x in sc:
        try: i = int(x.get("i", x.get("index")))
        except (TypeError, ValueError, AttributeError): continue
        p = x.get("p", x.get("product", -1))
        try: p = int(p)
        except (TypeError, ValueError): p = clean.index(str(p).strip()) if str(p).strip() in clean else -1
        if 0 <= i < n: SPECS[i] = str(x.get("spec") or ""); m[i] = (good.index(p) if p in good else -1, re.sub(r"[^A-Za-z0-9 -]", "", str(x.get("thing") or "")).strip()[:40])
    return [clean[i] for i in good], m


CLAIM = re.compile(r"unbox\w*|अन-?बॉक्स\w*|hands[- ]?on|हैंड्स[- ]?ऑन|हमने (?:खुद |ख़ुद )?(?:टेस्ट|इस्तेमाल|यूज़|यूज)|hum(?:ne|ने) (?:khud )?(?:test|use|istemal)", re.I)


def false_claim(proj):
    """words that say we opened, held or tested a product we never had ('' when none; 'हमने टेस्ट नहीं किया' is honest)"""
    t = " । ".join([proj.get("title", ""), proj.get("short_title", ""), proj.get("thumb_text", ""), proj.get("desc", ""), *proj.get("tags", []), *(f"{s.get('title', '')} {s.get('say', '')} {' '.join(s.get('items') or [])}" for s in proj["scenes"])])
    return next((m[0] for m in CLAIM.finditer(t) if not re.search(r"नहीं|नही|न ही|nahi|\bnot\b|बिना", t[max(0, m.start() - 15):m.end() + 25], re.I)), "")


def spec_of(text, say):
    """a detail for the screen only when every word of it is spoken in this very line: nothing is added"""
    digits = str.maketrans("०१२३४५६७८९", "0123456789"); flat = lambda t: re.sub(r"[,.।!?'\"]", "", str(t).translate(digits)).lower(); t = re.sub(r"\s+", " ", str(text or "")).strip(" .,।")
    have = set(flat(say).split()); return t if 3 < len(t) <= 32 and len(t.split()) <= 5 and all(w in have for w in flat(t).split()) else ""


def about_products(topic, title): return bool(re.search(r"\bvs\b|\bbest\b.*\b(phones?|laptops?|tablets?|earbuds|watch)|\b(launch|review|specs)\b", f"{topic} {title}", re.I))


THING = "only this object, close view on a clean desk, no logos, no text"


def dress(proj, topic, find=None, still=None):
    """puts a picture that belongs to it on every scene of the project (see top). Raises Missing when a product has no real photo"""
    find = find or product_photos; still = still or stills; SPECS.clear(); pr, m = subjects(proj, topic); specs = dict(SPECS); seen = used(); credits, shots = [], {}
    if not pr and about_products(topic, proj["title"]): raise Missing("the script names no exact model")
    for k, name in enumerate(pr):
        SLOW.clear(); ph = find(name); log(name, len(ph), "real photos")
        if not ph: raise (Later if SLOW else Missing)(f"no real photo of {name}")
        if len(ph) < 4: looks = [parts(im) for im, _ in ph]; views = [l[j] for j in range(4) for l in looks if j < len(l)]; shots[k] = [keep(im if c is None else canvas(im, s_, c)) for im, c, s_ in views]
        else: views = [(im, False) for im, _ in ph] + [(im, True) for im, _ in ph]; shots[k] = [keep(canvas(im, j + k, c)) for j, (im, c) in enumerate(views)]
        credits += [f"{name}: {c}" for c in dict.fromkeys(c for _, c in ph)]
    turn = {k: 0 for k in shots}; refused = {}; things = {}  # a site that said no twice is left alone for this video
    last = -1; n_real = 0
    shown = set()
    for i, s in enumerate(proj["scenes"]):
        sp = spec_of(specs.get(i), s.get("say") or ""); s["spec"] = "" if sp in shown or s["kind"] != "scene" else sp; shown.add(sp)
        p, thing = m.get(i, (-1, "")); general = p < 0
        if p < 0 and pr and (not thing or s["kind"] != "scene"): p = last if last >= 0 else i % len(pr)  # title, card, closing line: still the video's own products
        few = p >= 0 and len(shots[p]) < 6 and turn[p] % 3 == 2 and thing and not re.search(r"phone|laptop|tablet|device", thing, re.I)  # few photos of the model: every third line shows the thing it speaks about (charger, SIM card)
        if p >= 0 and not few: s["art"] = shots[p][turn[p] % len(shots[p])]; turn[p] += 1; last = p; n_real += 1; continue
        if not thing: thing = "smartphone" if not pr else pr[0]
        if re.search(r"\bqr\b", thing, re.I): thing = "payment stand on a shop counter"  # never show a stranger's working QR code
        if thing not in things:
            things[thing] = []
            need = [w for w in re.findall(r"[a-z0-9]+", thing.lower()) if len(w) > 1]
            hit = lambda t, need=need: all(re.search(rf"(?<![a-z]){re.escape(w.rstrip('s') if len(w) > 4 else w)}", t.lower()) for w in need)
            try:
                for u, c in still(thing, hit, 12):
                    host = urllib.parse.urlparse(u).hostname
                    if u.split('?')[0] in seen or refused.get(host, 0) >= 2: continue
                    try: im = picture(fetch(u))
                    except Exception as e: refused[host] = refused.get(host, 0) + 1; log("photo", thing, str(e)[:80]); continue  # the next photo, not the next thing
                    if im is None or not sharp(im): continue
                    things[thing].append(keep(canvas(im, i))); seen[u.split('?')[0]] = time.time(); credits.append(c)
                    if len(things[thing]) >= 3: break
            except Exception as e: log("thing", thing, str(e)[:80])
        if things[thing]: s["art"] = things[thing].pop(0); n_real += 1; turn[p] = turn.get(p, 0) + 1
        elif p >= 0: s["art"] = shots[p][turn[p] % len(shots[p])]; turn[p] += 1; n_real += 1
        elif s["kind"] == "scene" or not s.get("art"): s["art"] = f"{thing}, {['seen from above', 'seen from the side', 'seen from the front', 'three-quarter view'][i % 4]}, {THING}"
    proj["style"] = "object"; proj["views"] = 2; proj["look"] = int(hashlib.md5(topic.encode()).hexdigest()[:4], 16) % 6
    os.makedirs(os.path.dirname(USED), exist_ok=True); json.dump(seen, open(USED, "w"))
    if credits: proj["desc"] = proj["desc"][:3600] + "\n\nफ़ोटो: " + "; ".join(dict.fromkeys(credits))[:800]
    log("dressed", proj["title"][:50], "|", len(pr), "products,", n_real, "of", len(proj["scenes"]), "scenes with real photos"); return proj

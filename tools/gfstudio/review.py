"""Global Movie — full Hindi movie / web-series reviews (Bollywood, South, Hollywood, OTT).
Research first: Google News review headlines (many outlets, Hindi + English) + the film's Wikipedia page.
The script uses ONLY those facts: spoiler-free story setup, positives, negatives, performances, music/technical,
critics vs audience (with attribution), box office only as reported, our own verdict and rating.
Drawn by review_ui.py: clear voice only, on-screen points about the film. Trailer cuts and cast photos appear only when Nitesh
adds them on the Review page."""
import os, re, json, zlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET

UA = {"User-Agent": "Mozilla/5.0 (GLOBAL-FUNN-research)"}
FEEDS = [("Bollywood new movie review", "bollywood"), ("Hindi film review box office", "bollywood"),
         ("Telugu Tamil movie review", "south"), ("Malayalam Kannada movie review", "south"),
         ("Hollywood movie review India release", "hollywood"), ("web series review Netflix Prime Video JioHotstar", "ott")]


def _rss(q, days=7, lang="en"):
    hl = "hl=hi&gl=IN&ceid=IN:hi" if lang == "hi" else "hl=en-IN&gl=IN&ceid=IN:en"
    u = "https://news.google.com/rss/search?q=" + urllib.parse.quote(f"{q} when:{days}d") + "&" + hl
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25) as r: x = ET.fromstring(r.read())
    out = []
    for it in x.iter("item"):
        t = (it.findtext("title") or "").strip(); src = (it.findtext("source") or "").strip()
        if src and t.endswith(" - " + src): t = t[: -len(src) - 3]
        out.append({"t": t, "src": src, "date": (it.findtext("pubDate") or "")[:16]})
    return out


def wiki_film(title, hint=""):
    """the film's English Wikipedia article (plot, cast, reception, box office), if it has one"""
    q = urllib.parse.quote(f"{title} {hint} 2026 film")
    d = json.load(urllib.request.urlopen(urllib.request.Request(
        f"https://en.wikipedia.org/w/api.php?action=query&list=search&srlimit=3&format=json&srsearch={q}", headers=UA), timeout=25))
    for h in (d.get("query") or {}).get("search", []):
        name = h["title"]; words = [w for w in re.findall(r"\w+", title.lower()) if len(w) > 2]
        if words and all(w in name.lower() for w in words[:2]) and re.search(r"film|series|movie", name + h.get("snippet", ""), re.I):
            import funncut
            return name, funncut.wiki_facts(name, limit=9000)
    return "", ""


def research(title, hint=""):
    """facts for one title: review headlines with their outlet + date, and the Wikipedia text"""
    heads, seen = [], set()
    h2 = f" {hint}" if hint else ""  # lead actor / studio, so a short title like "King" finds the film, not King Charles
    for q, lang in ((f'"{title}"{h2} movie review', "en"), (f'"{title}"{h2} box office', "en"), (f'"{title}"{h2} रिव्यू', "hi"), (f'"{title}"{h2} audience reaction', "en"),
                    (f'"{title}"{h2} performances music action', "en"), (f'"{title}"{h2} plot story cast', "en"), (f'"{title}"{h2} फिल्म कहानी कलाकार', "hi")):
        try:
            for h in _rss(q, 21, lang):
                k = h["t"].lower()[:70]
                if k in seen or title.split(":")[0].lower()[:12] not in k: continue
                if hint and len(title) < 8 and not re.search(r"review|box office|film|movie|रिव्यू|फिल्म|collection|" + re.escape(hint.split()[0].lower()), k): continue
                seen.add(k); heads.append(h)
        except Exception: pass
    wname, wtxt = "", ""
    try: wname, wtxt = wiki_film(title, hint)
    except Exception: pass
    facts = "REVIEW AND NEWS HEADLINES (outlet, date):\n" + "\n".join(f"- {h['t']} ({h['src']}, {h['date']})" for h in heads[:80])
    if wtxt: facts += f"\n\nWIKIPEDIA ARTICLE '{wname}':\n{wtxt}"
    return {"title": title, "heads": len(heads), "wiki": wname, "facts": facts}


def candidates():
    """new titles people are searching for right now, from this week's review headlines"""
    import llm
    heads = []
    for q, kind in FEEDS:
        try: heads += [f"[{kind}] {h['t']}" for h in _rss(q, 7)[:25]]
        except Exception: pass
    if not heads: return []
    d = llm.ask_json("You pick movies for a Hindi movie-review YouTube channel. Return ONLY JSON.",
                     "From these headlines, list the distinct NEW films or web series (released in the last 2 weeks) that have "
                     "reviews out, most talked-about first. Mix Bollywood, South, Hollywood and OTT.\n" + "\n".join(heads[:150]) +
                     '\nJSON: {"titles": [{"title": "exact title", "kind": "bollywood|south|hollywood|ott", "hint": "lead actor or studio"}]}', max_new=1500)
    return [t for t in (d.get("titles") if isinstance(d, dict) else d) or [] if t.get("title")]


KINDS = ("hook", "info", "cast", "story", "pros", "cons", "acting", "tech", "critics", "boxoffice", "verdict")


def roundup(title, year=None):
    """critics' ratings in one place (Sacnilk 'review of reviews'), when the page exists"""
    import datetime
    y = year or datetime.date.today().year; t = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_")
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://www.sacnilk.com/reviews/{t}_{y}_Review-of-Reviews", headers=UA), timeout=25) as r: h = r.read().decode("utf-8", "ignore")
        h = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", h); return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))[:6000]
    except Exception: return ""


def _nums(t):
    t = str(t).translate(str.maketrans("०१२३४५६७८९", "0123456789")); return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t)]


def check(d, facts, need=("hook", "pros", "cons", "verdict")):
    """keep only what the research supports: cast names, critics' ratings and money figures must be in the facts"""
    low = facts.lower(); have = set(_nums(facts)); out = []; s_ = lambda x, n: re.sub(r"\s+", " ", str(x or "")).strip()[:n]
    for s in d.get("scenes") or []:
        k = s.get("kind"); say = s_(s.get("say"), 700)
        if k not in KINDS or not say or any(o["kind"] == k for o in out): continue
        raw = s.get("items") or s.get("points") or []; raw = [{"t": i} if isinstance(i, str) else i for i in (raw if isinstance(raw, list) else [])]
        raw = [dict(i, t=i.get("t") or i.get("text") or i.get("title") or i.get("name")) for i in raw if isinstance(i, dict)]
        if k in ("pros", "cons") and not raw:  # narration without on-screen points: its own sentences are the points
            raw = [{"t": " ".join(x.split()[:7])} for x in re.split(r"[।?!]", say) if len(x.split()) >= 3][:4]
        its = [{"t": s_(i.get("t"), 60), "s": s_(i.get("s"), 80), "en": s_(i.get("en"), 50), "n": i.get("n"), "say": s_(i.get("say"), 500)} for i in raw if i.get("t")][:6]
        if k == "cast": its = [i for i in its if i["en"] and i["en"].lower() in low]
        if k == "critics":
            ok = []
            for i in its:
                try: n = float(i["n"])
                except (TypeError, ValueError): continue
                p = [m.start() for m in re.finditer(re.escape(i["t"].lower()), low)]
                if 0 < n <= 5 and any(n in _nums(facts[max(0, a - 60):a + 160]) for a in p): ok.append(dict(i, n=n))
            if len(ok) != len(its) and not all(i["say"] for i in its): continue  # the narration would name a rating we cannot show a source for
            its = ok
        if k == "acting":
            for i in its:
                if i["en"].lower() not in low: i["en"] = ""
        if k == "boxoffice" and (not its or any(n not in have for i in its for n in _nums(i["t"]))): continue
        if k not in ("hook",) and not its: continue
        o = {"kind": k, "title": s_(s.get("title"), 60), "say": say, "items": its}
        if s.get("short"): o["short"] = s_(s["short"], 260)
        if k == "verdict":
            try: o["rating"] = max(1., min(5., round(float(s.get("rating")) * 2) / 2))
            except (TypeError, ValueError): continue
        out.append(o)
    out.sort(key=lambda o: KINDS.index(o["kind"])); have_k = {o["kind"] for o in out}
    miss = set(need) - have_k
    if miss: raise RuntimeError("review script incomplete: " + ", ".join(sorted(miss)))
    return out


PARTS = (("hook, info, cast, story, pros, cons", ("hook", "pros", "cons")), ("acting, tech, critics, boxoffice, verdict", ("verdict",)))


def words(scenes): return sum(len(x["say"].split()) + sum(len(i.get("say", "").split()) for i in x["items"]) for x in scenes)


def plan(title, kind="bollywood", channel="Global Movie", minutes=8, hint=""):
    """research -> full structured review (review_ui.py draws it). Raises if there is too little to review honestly.
    Written in two halves, so a 7-8 minute script does not get cut off, and every on-screen point has its own narration."""
    import llm
    r = research(title, hint); rr = roundup(title)
    if r["heads"] < 6 and not r["wiki"] and not rr: raise RuntimeError(f"too little research for {title}: {r['heads']} headlines, no Wikipedia page")
    facts = r["facts"] + (f"\n\nCRITICS ROUND-UP (Sacnilk):\n{rr}" if rr else "")
    sys_msg = ("You write for a Hindi movie-review YouTube channel. Voice: an honest friend who knows cinema, simple spoken Hindi in Devanagari with everyday English "
               "words in Hindi script. You use ONLY the given facts: never invent a name, number, rating, quote or plot detail. Return ONLY JSON.")
    rules = (
        "Each scene = {kind, title, say, items}. say = a short opening of the section, 15-30 words. Each item = one point shown on screen: t (max 5 words), s (max 8 words), "
        "and its own say, 30-45 words: make the point, give the reason or example from the facts, and what it means for someone deciding on a ticket. "
        "The voice reads say, then every item's say in order, so it must flow as one talk and never repeat a point.\n"
        "- Short sentences, spoken Hindi. Numbers as Hindi words in say. No greeting, no filler like 'आगे बढ़ते हैं'.\n"
        "- We have not watched the film ourselves: never say 'मैंने देखी'; say 'क्रिटिक्स के मुताबिक' or 'दर्शकों का कहना है', and 'हमारी राय में' for our verdict.\n"
        "- NO SPOILERS: only the setup, never the twist, the climax or a death.\n"
        "- title: 2-4 word Hindi heading. Fewer items are better than an invented one; leave out a kind that the facts do not support.\n"
        "- hook: say 35-45 words with a question that makes one stay, no items. info: release, director, language, budget or records, 3-4 items. story: 3-4 items. pros: 4-5 items. cons: 3-5 items.\n"
        "- cast: up to 6 items; t = name in Hindi, en = the name exactly as spelled in the facts, s = character name or role (empty when not in the facts), say 15-28 words about that actor in this film.\n"
        "- acting: 3-5 items, one actor each, with en as in cast. tech: music, action, VFX, camera, editing, 3-4 items.\n"
        "- critics: t = outlet exactly as in the facts, n = its rating out of 5, say 12-25 words; only outlets with a rating in the facts; up to 5.\n"
        "- boxoffice: t = figure like '₹49.25 करोड़', s = what it is and the source.\n"
        "- verdict: rating (our own, 1-5 in halves, in line with the critics overall), items exactly two: {t:'किसे देखनी चाहिए',s:..,say:..},{t:'कौन छोड़ सकता है',s:..,say:..}; the last say ends by asking for the viewer's own rating in the comments.\n"
        "- hook, pros, cons, verdict also need short: the same point in 15-22 words, for the YouTube Short.\n")
    shape = '"scenes": [{"kind": "", "title": "", "say": "", "short": "", "rating": 0, "items": [{"t": "", "s": "", "en": "", "n": 0, "say": ""}]}]}'
    head = ('"film": {"title": "name in Latin letters", "director": "Hindi", "release": "24 दिसंबर 2026"}, "title": "<Film> Movie Review in Hindi | <3-4 word verdict> | Honest Review", '
            '"short_title": "... #Shorts", "thumb_text": "2-4 Hindi words", "desc": "2-3 Hindi sentences + 5 hashtags", "tags": ["12 search tags"], ')
    scenes, d0 = [], {}
    for pn, (kinds, need) in enumerate(PARTS):
        base = (f"Film: {title} ({kind}{', ' + hint if hint else ''}). FACTS:\n{facts[:24000]}\n\nWe make a {minutes}-minute review in two halves. Write half {pn + 1} of 2 with these kinds, each at most once, in this order: {kinds}.\n{rules}"
                + ("ALREADY SAID in half 1 (do not repeat, stay consistent):\n" + "\n".join("- " + x["say"][:160] + " / " + "; ".join(i["t"] for i in x["items"]) for x in scenes) + "\n" if scenes else "")
                + "JSON: {" + (head if pn == 0 else "") + shape)
        err, best = "", None; goal = minutes * 60 * 2.3 * (.55 if pn == 0 else .45) * .72
        for a in range(3):  # an incomplete or thin half is asked for again, saying what was missing; the fullest valid one is kept
            try:
                d = llm.ask_json(sys_msg, base + (f"\n\nYour last answer was rejected: {err}. Return ALL scenes of this half again." if err else ""),
                                 max_new=8000, prefer=["gemini", "groq", "openrouter"] if a < 2 else ["groq", "openrouter", "gemini"])
                sc = check(d if isinstance(d, dict) else {}, facts, need)
            except RuntimeError as e: err = str(e)[:200]; continue
            if best is None or words(sc) > words(best[0]): best = (sc, d)
            if words(sc) >= goal: break
            err = f"too short, only {words(sc)} words where about {int(goal * 1.3)} are needed; write a fuller say for every item from the facts"
        if best is None: raise RuntimeError(err or "no script")
        scenes += [x for x in best[0] if x["kind"] not in {y["kind"] for y in scenes}]
        if pn == 0: d0 = best[1]
    d = d0; fm = d.get("film") if isinstance(d.get("film"), dict) else {}; c = lambda x, n: re.sub(r"\s+", " ", str(x or "")).strip()[:n]
    return {"id": "rv" + zlib.crc32(title.lower().encode()).to_bytes(4, "big").hex() + "b", "rev": 3, "review_of": title, "style": "review", "channel": channel, "voice": "male", "speed": 1.0, "kit": {},
            "film": {"title": c(fm.get("title") or title, 40), "director": c(fm.get("director"), 50), "release": c(fm.get("release"), 30)}, "scenes": sorted(scenes, key=lambda o: KINDS.index(o["kind"])), "words": words(scenes),
            "title": c(d.get("title") or f"{title} Movie Review in Hindi | Honest Review", 95), "short_title": c(d.get("short_title") or f"{title} देखें या छोड़ें? #Shorts", 95), "thumb_text": c(d.get("thumb_text"), 30),
            "tags": [c(t, 40) for t in d.get("tags") or []][:15],
            "desc": c(d.get("desc"), 1500) + "\n\nयह रिव्यू कई रिपोर्ट्स और क्रिटिक्स के रिव्यू की रिसर्च और हमारी अपनी राय पर आधारित है। आवाज़ AI की मदद से बनी है। ट्रेलर के छोटे हिस्से सिर्फ समीक्षा के लिए दिखाए गए हैं, सभी अधिकार उनके मालिकों के हैं।"}


def faces(video, out_dir, limit=24):
    """clear close-up faces in the trailer the owner added -> square pictures he can tap and name on the Review page.
    Only finds that there is a face; who it is, he says himself."""
    import os, cv2, uuid
    cd = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cascades"); det, eye = (cv2.CascadeClassifier(f"{cd}/haarcascade_{n}.xml") for n in ("frontalface_alt2", "eye"))
    cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 30; step = max(1, round(fps / 2)); found, i = [], 0
    while cap.grab():
        if i % step == 0:
            ok, fr = cap.retrieve()
            if not ok: break
            g = cv2.equalizeHist(cv2.cvtColor(cv2.resize(fr, (640, 360)), cv2.COLOR_BGR2GRAY)); fs = det.detectMultiScale(g, 1.1, 4, minSize=(58, 58))
            if len(fs):
                k = fr.shape[1] / 640; f = max(fs, key=lambda x: x[2] * x[3]); x, y, w, h = [float(v) * k for v in f[:4]]
                if h > fr.shape[0] * .16:
                    r = max(w, h) * .95; cx, cy = x + w / 2, y + h * .52; a, b = int(max(0, cx - r)), int(min(fr.shape[1], cx + r)); c, e = int(max(0, cy - r)), int(min(fr.shape[0], cy + r)); im = fr[c:e, a:b]
                    sh = cv2.Laplacian(cv2.cvtColor(cv2.resize(im, (200, 200)), cv2.COLOR_BGR2GRAY), cv2.CV_64F).var(); sure = len(eye.detectMultiScale(g[int(f[1]):int(f[1] + f[3] * .6), int(f[0]):int(f[0] + f[2])], 1.08, 3)) > 0
                    found.append((i / fps, float(sh) * (1 if sure else .15), im.copy()))  # visible eyes first; uncertain ones only fill the end
        i += 1
    cap.release(); found.sort(key=lambda x: -x[1]); keep = []
    for t, q, im in found:  # sharpest first, one per moment
        if all(abs(t - k[0]) > 1.6 for k in keep): keep.append((t, q, im))
        if len(keep) >= limit: break
    out = []
    for t, q, im in sorted(keep, key=lambda x: x[0]):
        mid = uuid.uuid4().hex[:12]; cv2.imwrite(f"{out_dir}/m_{mid}.jpg", cv2.resize(im, (720, int(720 * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_CUBIC), [cv2.IMWRITE_JPEG_QUALITY, 92]); out.append(f"media:m_{mid}")
    return out

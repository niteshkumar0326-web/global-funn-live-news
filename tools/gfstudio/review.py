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
    for q, lang in ((f'"{title}"{h2} movie review', "en"), (f'"{title}"{h2} box office', "en"), (f'"{title}"{h2} रिव्यू', "hi"), (f'"{title}"{h2} audience reaction', "en")):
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
    facts = "REVIEW AND NEWS HEADLINES (outlet, date):\n" + "\n".join(f"- {h['t']} ({h['src']}, {h['date']})" for h in heads[:45])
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


def check(d, facts):
    """keep only what the research supports: cast names, critics' ratings and money figures must be in the facts"""
    low = facts.lower(); have = set(_nums(facts)); out = []; s_ = lambda x, n: re.sub(r"\s+", " ", str(x or "")).strip()[:n]
    for s in d.get("scenes") or []:
        k = s.get("kind"); say = s_(s.get("say"), 700)
        if k not in KINDS or not say or any(o["kind"] == k for o in out): continue
        raw = s.get("items") or s.get("points") or []; raw = [{"t": i} if isinstance(i, str) else i for i in (raw if isinstance(raw, list) else [])]
        raw = [dict(i, t=i.get("t") or i.get("text") or i.get("title") or i.get("name")) for i in raw if isinstance(i, dict)]
        if k in ("pros", "cons") and not raw:  # narration without on-screen points: its own sentences are the points
            raw = [{"t": " ".join(x.split()[:7])} for x in re.split(r"[।?!]", say) if len(x.split()) >= 3][:4]
        its = [{"t": s_(i.get("t"), 60), "s": s_(i.get("s"), 80), "en": s_(i.get("en"), 50), "n": i.get("n")} for i in raw if i.get("t")][:6]
        if k == "cast": its = [i for i in its if i["en"] and i["en"].lower() in low]
        if k == "critics":
            ok = []
            for i in its:
                try: n = float(i["n"])
                except (TypeError, ValueError): continue
                p = [m.start() for m in re.finditer(re.escape(i["t"].lower()), low)]
                if 0 < n <= 5 and any(n in _nums(facts[max(0, a - 60):a + 160]) for a in p): ok.append(dict(i, n=n))
            if len(ok) != len(its): continue  # the narration would name a rating we cannot show a source for
            its = ok
        if k == "boxoffice" and (not its or any(n not in have for i in its for n in _nums(i["t"]))): continue
        if k not in ("hook",) and not its: continue
        o = {"kind": k, "title": s_(s.get("title"), 60), "say": say, "items": its}
        if s.get("short"): o["short"] = s_(s["short"], 260)
        if k == "verdict":
            try: o["rating"] = max(1., min(5., round(float(s.get("rating")) * 2) / 2))
            except (TypeError, ValueError): continue
        out.append(o)
    out.sort(key=lambda o: KINDS.index(o["kind"])); have_k = {o["kind"] for o in out}
    miss = {"hook", "pros", "cons", "verdict"} - have_k
    if miss: raise RuntimeError("review script incomplete: " + ", ".join(sorted(miss)))
    return out


def plan(title, kind="bollywood", channel="Global Movie", minutes=5, hint=""):
    """research -> structured review (review_ui.py draws it). Raises if there is too little to review honestly."""
    import llm
    r = research(title, hint); rr = roundup(title)
    if r["heads"] < 6 and not r["wiki"] and not rr: raise RuntimeError(f"too little research for {title}: {r['heads']} headlines, no Wikipedia page")
    facts = r["facts"] + (f"\n\nCRITICS ROUND-UP (Sacnilk):\n{rr}" if rr else "")
    sys_msg, user = (
        "You write for a Hindi movie-review YouTube channel. Voice: an honest friend who knows cinema, simple spoken Hindi in Devanagari with everyday English "
        "words in Hindi script. You use ONLY the given facts: never invent a name, number, rating, quote or plot detail. Return ONLY JSON.",
        f"Film: {title} ({kind}{', ' + hint if hint else ''}). FACTS:\n{facts[:22000]}\n\nWrite a {minutes}-minute review as scenes, each kind at most once, in this order: "
        "hook, info, cast, story, pros, cons, acting, tech, critics, boxoffice, verdict. Leave a kind out when the facts do not support it "
        "(hook, pros, cons, verdict are always needed).\n"
        "- say: what the reviewer speaks. hook 30-40 words, others 55-90 words. Short sentences. Write numbers as Hindi words. Start straight with the film, no greeting. "
        "We have not watched the film ourselves: never say 'मैंने देखी'; say 'क्रिटिक्स के मुताबिक' or 'दर्शकों का कहना है', and 'हमारी राय में' for our verdict.\n"
        "- NO SPOILERS: only the setup, never the twist, the climax or a death.\n"
        "- title: 2-4 word Hindi heading. items: what appears on screen while it is spoken, same order as the narration; t max 5 words, s max 8 words.\n"
        "- cast items: t = name in Hindi, en = the name exactly as spelled in the facts, s = character name (empty when not in the facts); at most 6.\n"
        "- critics items: t = outlet exactly as in the facts, n = its rating out of 5; only outlets with a rating in the facts; at most 5.\n"
        "- boxoffice items: t = figure like '₹49.25 करोड़', s = what it is and the source.\n"
        "- verdict: rating (our own, 1-5 in halves, in line with the critics overall), items exactly two: {t:'किसे देखनी चाहिए',s:..},{t:'कौन छोड़ सकता है',s:..}.\n"
        "- hook, pros, cons, verdict also need short: the same point in 15-22 words, for the YouTube Short.\n"
        'JSON: {"film": {"title": "name in Latin letters", "director": "Hindi", "release": "24 दिसंबर 2026"}, "title": "<Film> Movie Review in Hindi | <3-4 word verdict> | Honest Review", '
        '"short_title": "... #Shorts", "thumb_text": "2-4 Hindi words", "desc": "2-3 Hindi sentences + 5 hashtags", "tags": ["12 search tags"], '
        '"scenes": [{"kind": "", "title": "", "say": "", "short": "", "rating": 0, "items": [{"t": "", "s": "", "en": "", "n": 0}]}]}',
        )
    err = ""
    for a in range(3):  # an incomplete script is asked for again, naming what was missing
        d = llm.ask_json(sys_msg, user + (f"\n\nYour last answer was rejected: {err}. Return ALL scenes again; pros, cons and verdict each need say and 2-4 items." if err else ""),
                         max_new=8000, prefer=["gemini", "groq", "openrouter"] if a < 2 else ["groq", "openrouter", "gemini"])
        try: sc = check(d if isinstance(d, dict) else {}, facts); break
        except RuntimeError as e:
            err = str(e)
            if a == 2: raise
    fm = d.get("film") or {}; c = lambda x, n: re.sub(r"\s+", " ", str(x or "")).strip()[:n]
    return {"id": "rv" + zlib.crc32(title.lower().encode()).to_bytes(4, "big").hex() + "b", "rev": 2, "review_of": title, "style": "review", "channel": channel, "voice": "male", "speed": 1.0, "kit": {},
            "film": {"title": c(fm.get("title") or title, 40), "director": c(fm.get("director"), 50), "release": c(fm.get("release"), 30)}, "scenes": sc,
            "title": c(d.get("title") or f"{title} Movie Review in Hindi | Honest Review", 95), "short_title": c(d.get("short_title") or f"{title} देखें या छोड़ें? #Shorts", 95), "thumb_text": c(d.get("thumb_text"), 30),
            "tags": [c(t, 40) for t in d.get("tags") or []][:15],
            "desc": c(d.get("desc"), 1500) + "\n\nयह रिव्यू कई रिपोर्ट्स और क्रिटिक्स के रिव्यू की रिसर्च और हमारी अपनी राय पर आधारित है। आवाज़ AI की मदद से बनी है।"}

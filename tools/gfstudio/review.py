"""Global Movie — full Hindi movie / web-series reviews (Bollywood, South, Hollywood, OTT).
Research first: Google News review headlines (many outlets, Hindi + English) + the film's Wikipedia page.
The script uses ONLY those facts: spoiler-free story setup, positives, negatives, performances, music/technical,
critics vs audience (with attribution), box office only as reported, our own verdict and rating.
Pictures are ORIGINAL AI art (mood, genre, cinema) — never posters, stills, trailers or a real actor's face.
Renders as a FunnCut project (same pipeline as the documentaries)."""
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


ART = ("original cinematic concept art, moody film-noir lighting, rich colour grade, ultra detailed, no real people's faces, "
       "no celebrity likeness, no movie poster, no logos, no text, no watermark")


def plan(title, kind="bollywood", channel="Global Movie", minutes=8, hint=""):
    """research -> full review timeline (FunnCut project). Raises if there is too little to review honestly."""
    import funncut
    r = research(title, hint)
    if r["heads"] < 6 and not r["wiki"]: raise RuntimeError(f"too little research for {title}: {r['heads']} headlines, no Wikipedia page")
    topic = (f"{title} — पूरा रिव्यू (Hindi): कहानी, अच्छी बातें, कमियां, एक्टिंग, म्यूज़िक, क्रिटिक्स बनाम दर्शक, बॉक्स ऑफिस और फाइनल वर्डिक्ट. "
             f"Type: {kind}.")
    facts = r["facts"] + (
        "\n\nREVIEW RULES: 1) NO SPOILERS: only the setup of the story, never the twist or ending. 2) Sections in this order, each "
        "opened with a 'title' scene: पहली झलक (hook + release date, language, cast, director, runtime only if in the facts) → कहानी "
        "(setup only) → अच्छी बातें (positives, a 'card' with 3-4 points) → कमियां (negatives, a 'card' with 3-4 points) → एक्टिंग → "
        "म्यूज़िक और टेक्निकल (music, VFX, action, camera, editing) → क्रिटिक्स बनाम दर्शक (what critics said vs what audiences said, "
        "naming the outlet: 'India Today के मुताबिक...') → बॉक्स ऑफिस (only figures in the headlines, as 'शुरुआती रिपोर्ट्स के मुताबिक', "
        "else skip this section) → फाइनल वर्डिक्ट (a 'card' with our rating out of 5, who should watch, who can skip). "
        "3) Be balanced and honest: both sides every time, our own opinion said as 'हमारी राय में'. 4) Never invent a number, quote, "
        "rating or name not in the facts. 5) Art prompts: symbolic mood scenes of the genre (city at night, desert battlefield, "
        "family dinner table, cinema hall, film reel, popcorn, silhouettes from behind) — never a real actor, a poster or a logo. "
        "6) Title format: '<Title> Review in Hindi | <3-4 word verdict> | Honest Review' and thumb_text like 'देखें या नहीं?'.")
    p = funncut.plan(topic, minutes, "review", "male", channel, facts=facts)
    if p.get("note"): raise RuntimeError(p["note"])
    for s in p.get("scenes", []):
        if s.get("art"): s["art"] = re.sub(r"\b(poster|logo|face of \w+ \w+)\b", "", s["art"], flags=re.I)
    p["review_of"] = title; p["id"] = "rv" + zlib.crc32(title.lower().encode()).to_bytes(4, "big").hex()
    p["desc"] = (p.get("desc") or "") + ("\n\nयह रिव्यू कई रिपोर्ट्स और क्रिटिक्स रिव्यू की रिसर्च और हमारी अपनी राय पर आधारित है। "
                                         "वीडियो की तस्वीरें AI से बनी ओरिजिनल आर्ट हैं, फिल्म का कोई सीन या पोस्टर नहीं।")
    return p

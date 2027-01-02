"""GLOBAL FUNN Live News — newsroom desk (runs in the engine, which has the Gemini key).
Every 30 minutes it reads fresh Hindi headlines from several Google News feeds (India, Jharkhand, business, sports,
tech, world), picks the stories it has not covered yet, and has Gemini write a short researched report for each one
(160-220 words of spoken Hindi) using ONLY the headline and the related headlines/snippets from other outlets —
no invented numbers, quotes or claims, every report names its sources. The live-stream maker (tools/live_vps/maker_v3.py,
gfnews container) pulls the current rundown from GET /api/news/feed and renders a ~30 minute rolling bulletin.
"""
import os, json, time, threading, re, html, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET, datetime
import pulse
F = f"{pulse.DATA}/pulse/newsdesk.json"; LOCK = threading.Lock()
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
def _q(q): return "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:1d") + "&hl=hi&gl=IN&ceid=IN:hi"
FEEDS = [("देश", "https://news.google.com/rss?hl=hi&gl=IN&ceid=IN:hi"),
         ("धनबाद", _q("धनबाद")),  # our home ground has its own bulletin part (owner 2 Jan 2027: never mixed with other news)
         ("धनबाद", _q("झरिया OR सिंदरी OR निरसा OR कतरास OR बाघमारा OR बीसीसीएल")),
         ("झारखंड", _q("झारखंड OR रांची OR जमशेदपुर")),
         ("कारोबार", _q("शेयर बाजार OR कारोबार OR अर्थव्यवस्था")),
         ("खेल", _q("क्रिकेट OR खेल")),
         ("टेक", _q("स्मार्टफोन OR टेक्नोलॉजी OR AI")),
         ("दुनिया", _q("अंतरराष्ट्रीय OR दुनिया"))]
PER_CAT = {"देश": 8, "धनबाद": 7, "झारखंड": 6, "कारोबार": 6, "खेल": 6, "टेक": 6, "दुनिया": 6}
DHANBAD = re.compile("धनबाद|झरिया|सिंदरी|सिन्दरी|निरसा|कतरास|बाघमारा|बीसीसीएल|बलियापुर|तोपचांची|गोविंदपुर|चिरकुंडा|भूली|पुटकी|आईआईटी.?आईएसएम|BCCL")
JHARKHAND = re.compile("झारखंड|रांची|जमशेदपुर|बोकारो|हजारीबाग|गिरिडीह|देवघर|दुमका|पलामू|कोडरमा|रामगढ़|चाईबासा|गुमला|लातेहार|गोड्डा|साहिबगंज|पाकुड़|जामताड़ा|खूंटी|सरायकेला|घाटशिला")
DIRECT = [("देश", "https://feeds.bbci.co.uk/hindi/india/rss.xml", "BBC Hindi"), ("दुनिया", "https://feeds.bbci.co.uk/hindi/international/rss.xml", "BBC Hindi"),
          ("देश", "https://www.amarujala.com/rss/india-news.xml", "Amar Ujala"), ("झारखंड", "https://www.amarujala.com/rss/jharkhand.xml", "Amar Ujala"),
          ("खेल", "https://www.amarujala.com/rss/sports.xml", "Amar Ujala"), ("कारोबार", "https://www.amarujala.com/rss/business.xml", "Amar Ujala"),
          ("टेक", "https://www.amarujala.com/rss/technology.xml", "Amar Ujala"), ("देश", "https://feeds.feedburner.com/ndtvkhabar-latest", "NDTV India")]  # used when Google News refuses or a part has too little
KEEP_UPLOAD = 48  # upload bulletins: enough unused stories of every subject for one-subject bulletins
KEEP = 27  # stories in the rolling ~30 minute rundown (~140 words each ≈ 1 min of speech)


def log(*a): print("[newsdesk]", *a, flush=True)
def st():
    try: return json.load(open(F, encoding="utf-8"))
    except Exception: return {"stories": [], "updated": None}
def save(s): json.dump(s, open(F, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def items_of(raw):
    """(title, source, description, date, link) of every item. Google's India feed often holds a byte that is not allowed in XML; one such
    byte used to throw the whole national feed away (seen all day on 2 Jan 2027), so broken XML is read item by item"""
    t = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else raw
    t = re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", t)
    try:
        return [tuple((it.findtext(k) or "") for k in ("title", "source", "description", "pubDate", "link")) for it in ET.fromstring(t).iter("item")]
    except ET.ParseError:
        out = []
        for blk in re.findall(r"<item\b[^>]*>(.*?)</item>", t, re.S):
            g = lambda k: re.sub(r"^<!\[CDATA\[|\]\]>$", "", (re.search(rf"<{k}\b[^>]*>(.*?)</{k}>", blk, re.S) or [0, ""])[1].strip())
            out.append(tuple(html.unescape(g(k)) for k in ("title", "source", "description", "pubDate", "link")))
        return out


def rss(url, n, source=""):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}); out = []
    for title, src, desc, pub, link in items_of(urllib.request.urlopen(req, timeout=25).read()):
        t = html.unescape(title).strip(); src = src.strip() or source
        if " - " in t and not source: t, s2 = t.rsplit(" - ", 1); src = src or s2
        t = re.sub(r"\s+", " ", t).strip()
        desc = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(desc)))
        rel = [x.strip() for x in re.split(r"\s{2,}", desc) if 15 < len(x.strip()) < 400 and x.strip() != t][:4]  # related headlines (other outlets)
        if not re.search("[\u0900-\u097F]", t) or not 15 <= len(t) <= 160 or old(pub): continue
        out.append({"head": t, "src": src or "Google News", "related": rel, "pub": pub, "link": link.strip()})
        if len(out) >= n: break
    return out


def old(pub, hours=30):
    try:
        import email.utils
        return time.time() - email.utils.parsedate_to_datetime(pub).timestamp() > hours * 3600
    except Exception: return False


def same_event(a, b):
    """two outlets, one event: most of the longer words are the same"""
    w = lambda t: {x for x in re.findall(r"[\u0900-\u097F\w]+", t) if len(x) > 3}
    x, y = w(a), w(b); return bool(x and y) and len(x & y) >= max(3, .6 * min(len(x), len(y)))


def place_cat(cat, text):
    """Dhanbad news belongs to the Dhanbad part and Jharkhand news to Jharkhand, whatever feed brought them"""
    if DHANBAD.search(text): return "धनबाद"
    if JHARKHAND.search(text): return "झारखंड"
    return "झारखंड" if cat == "धनबाद" else cat


def balanced(pool, have, n):
    """the next n stories to write: always from the subject with the fewest stories ready, so no subject starves another"""
    cnt = {c: 0 for c in PER_CAT}; out = []; pool = list(pool)
    for x in have: cnt[x["cat"]] = cnt.get(x["cat"], 0) + 1
    while pool and len(out) < n:
        c = min({x["cat"] for x in pool}, key=lambda c: (cnt.get(c, 0) / PER_CAT.get(c, 3), list(PER_CAT).index(c) if c in PER_CAT else 9))
        x = next(x for x in pool if x["cat"] == c); pool.remove(x); out.append(x); cnt[c] = cnt.get(c, 0) + 1
    return out


def sid(head): return hashlib.md5(re.sub(r"\W", "", head)[:60].encode()).hexdigest()[:10]


def write_reports(items):
    import llm
    lst = "\n".join(f"[{i}] ({it['cat']}) {it['head']} — {it['src']}" + (("\n    related: " + " | ".join(it["related"])) if it["related"] else "") for i, it in enumerate(items))
    d = llm.ask_json(
        "You are the senior editor of a Hindi TV news channel. Write neutral, factual reports. HARD RULES: use ONLY facts stated in the "
        "given headline and its related headlines; never add numbers, names, quotes, causes or outcomes that are not given; attribute "
        "with 'रिपोर्ट के मुताबिक' / 'खबरों के अनुसार'; no opinion, no speculation; for crime/accidents no graphic detail; for politics "
        "report only what is stated, both sides if given. IMPORTANT: the 'related' lines can be about OTHER events — use a related line only "
        "if it is clearly about the very same event; never mix two different events in one report. Return ONLY JSON.",
        f"Stories:\n{lst}\n\nFor each story write: kicker (1-2 word Hindi label, max 12 letters, like 'बड़ी खबर', 'मौसम', 'कारोबार'), head (clean Hindi headline <80 chars), "
        "body (55-85 words spoken Hindi for a TV anchor; the first sentence is the news itself, then the details that are IN the given headlines; no filler, no greeting, "
        "stop when the facts end; the last sentence names the source), yt (the news as one complete, clear Hindi phrase for a video title, 30-52 characters, place or subject first, never cut off, nothing that is not in the headline), "
        "points (2-3 facts from the headlines for the screen, each at most 7 Hindi words), cat (exactly one of देश, धनबाद, झारखंड, कारोबार, खेल, टेक, दुनिया: what the story is really about), "
        "score (1-5: how many ordinary viewers in India or Dhanbad would want to know this), place (the town, building or thing of the story in English for a "
        "photo search, e.g. 'Dhanbad railway station'; never a person's name), tag ('achhi' if it is genuinely good/positive news, 'kaam' if it is practical "
        "news people can use — prices, schemes, exams, jobs, weather, trains, rules — else ''), shots (3 English stock-video search phrases of 1-3 words, each naming a thing that is really IN this story, e.g. 'cricket bat', 'passenger train', 'coal mine', always the real place or machine and not a small thing of the same name: an ash pipe burst at a power station is 'power plant', never 'pipe'; a car on fire is 'car fire', never 'fire'; "
        "no mood pictures, never a person's name, never logos). "
        'JSON: {"r": [{"i": 0, "kicker": "...", "head": "...", "body": "...", "yt": "...", "points": ["..."], "cat": "...", "score": 3, "place": "...", "tag": "", "shots": ["...", "...", "..."]}]}', max_new=7000)
    return {int(x["i"]): x for x in (d.get("r") if isinstance(d, dict) else d) or [] if str(x.get("i", "")).isdigit() and x.get("body")}




WEAK = {"india", "indian", "people", "street", "view", "with", "from", "city", "close", "aerial", "crowd", "news", "building", "road", "night", "outdoor", "background"}


# things at home that stock sites offer for 'pipe', 'fire' or 'water': shown with a news story they mislead (2 Jan 2027: a bathroom drain under a burst ash pipe)
HOUSE = ("bathroom", "shower", "sink", "drain", "faucet", "bathtub", "toilet", "campfire", "bonfire", "fireplace", "candle", "barbecue", "toy", "cartoon", "animation", "kitchen", "aquarium")


ABROAD = ("korea", "seoul", "japan", "tokyo", "china", "chinese", "hong kong", "thailand", "bangkok", "vietnam", "new york", "london", "europe", "germany", "berlin", "russia", "moscow", "ukraine", "turkey", "usa", "america")  # another country's street is no picture of a story from India


def fits(query, text):
    """does this picture or clip really show what was searched? Its own title or tags must name the thing, not only 'india' or 'people'"""
    w = [x for x in re.findall(r"[a-z]+", query.lower()) if len(x) > 2]; strong = [x for x in w if x not in WEAK]; t = text.lower()
    hit = lambda x: re.search(r"\b" + re.escape(x[:-1] if x.endswith("s") and len(x) > 4 else x), t)
    if any(re.search(r"\b" + h, t) and h not in query.lower() for h in HOUSE + ABROAD): return False
    return bool(strong) and all(hit(x) for x in strong[:2])


def clips(queries, n=2, used=None):
    """free stock video clips (Pixabay, free for commercial use) that show the story's own things; a clip is never used for two stories"""
    key = (pulse.settings().get("pixabay_key") or "").strip(); out = []; used = used if used is not None else []
    if not key: return out
    for q in queries:
        try:
            d = pulse.req("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": key, "q": q[:90], "per_page": 20, "safesearch": "true"}),
                          headers={"User-Agent": "Mozilla/5.0 (GLOBAL FUNN newsroom)"}, timeout=20)
            for h in d.get("hits") or []:
                v = h.get("videos", {}); u = (v.get("medium") or v.get("small") or {}).get("url")
                if not u or h.get("id") in used or not fits(q, h.get("tags", "")) or not 3 <= h.get("duration", 0) <= 60: continue
                out.append(u); used.append(h["id"]); break  # one clip per thing
        except Exception as e: log("pixabay", str(e)[:80])
        if len(out) >= n: break
    return out[:n]


def write_vishesh(it):
    """'Vishesh' explainer for the biggest new story: what happened, the background, why it matters, what is next —
    only facts from its headlines plus plain, undisputed general context (what an institution is, how a process works)"""
    import llm
    d = llm.ask_json(
        "You are the explainer editor of a Hindi TV news channel. Explain one news story for ordinary viewers. HARD RULES: the facts of the "
        "event come ONLY from the given headline and related lines (same event only); you may add plain, undisputed general context (what an "
        "institution or law is, how a process works) but never new numbers, names, quotes, causes or predictions; attribute event facts "
        "('रिपोर्ट के मुताबिक'); neutral, no opinion. Return ONLY JSON.",
        f"Story: {it['head']} — {it['src']}\nrelated: {' | '.join(it.get('related') or [])}\n\n"
        "Write 4 parts of spoken Hindi (each 90-130 words): 'क्या हुआ', 'पूरा मामला समझिए', 'आप पर क्या असर', 'आगे क्या'. "
        "If a part cannot be written from the facts, keep it short and say what is not known yet. Also 6 English stock-video search phrases "
        "(places, objects, actions; no person names). "
        'JSON: {"title": "short Hindi explainer title <60 chars", "parts": [{"h": "...", "t": "..."}], "shots": ["..."]}', max_new=3000)
    parts = [{"h": str(p.get("h", ""))[:30], "t": str(p.get("t", ""))[:1400]} for p in (d.get("parts") or []) if p.get("t")][:4]
    if len(parts) < 3: return None
    return {"title": str(d.get("title") or it["head"])[:80], "parts": parts,
            "shots": [re.sub(r"[^A-Za-z ]", "", str(x))[:60] for x in (d.get("shots") or [])][:6]}


def uploaded():
    try: return set(json.load(open(f"{pulse.DATA}/live/uploaded_ids.json")))
    except Exception: return set()


def collect(have):
    """fresh headlines of every subject, each event once"""
    pool, refused = [], False; known = [x["head"] for x in have.values()][-200:]
    def add(cat, rows):
        for it in rows:
            i = sid(it["head"])
            if i in have or any(f["id"] == i or same_event(f["head"], it["head"]) for f in pool) or any(same_event(k, it["head"]) for k in known): continue
            pool.append({**it, "id": i, "cat": place_cat(cat, it["head"] + " " + " ".join(it["related"][:1]))})
    for cat, url in FEEDS:
        if refused: break
        try: add(cat, rss(url, 14))
        except Exception as e:
            log("feed", cat, str(e)[:120]); refused = "429" in str(e)  # every further question only makes the pause longer
        time.sleep(6)  # gentle on Google News (it answers 429 to quick bursts)
    cnt = lambda c: sum(1 for f in pool if f["cat"] == c)
    for cat, url, src in DIRECT:
        if cnt(cat) >= 3: continue
        try: add(cat, rss(url, 10, src))
        except Exception as e: log("feed", src, cat, str(e)[:80])
    return pool


def cycle():
    import livetv
    s = st(); have = {x["id"]: x for x in s["stories"] + s.get("archive", [])}; stream = bool(livetv.key()); gone = set() if stream else uploaded()
    clips_used = s.get("clips_used", [])[-600:]
    ready = [x for x in have.values() if x["id"] not in gone and x["at"] >= (datetime.datetime.now(IST) - datetime.timedelta(hours=12)).isoformat(timespec="minutes")]
    fresh = balanced(collect(have), ready, 8)  # at most 8 new reports per half hour (the 1 vCPU renders them in time)
    if fresh:
        try: rep = write_reports(fresh)
        except Exception as e: log("reports", e); rep = {}
        now = datetime.datetime.now(IST).isoformat(timespec="minutes")
        for k, it in enumerate(fresh):
            r = rep.get(k)
            if not r: continue
            shots = [re.sub(r"[^A-Za-z ]", "", str(x))[:60] for x in (r.get("shots") or [])][:3]; c = str(r.get("cat") or "").strip()
            head = str(r.get("head") or it["head"])[:110]; yt = re.sub(r"\s+", " ", str(r.get("yt") or "")).strip(" |।.")
            try: score = min(5, max(1, int(float(r.get("score") or 3))))
            except (TypeError, ValueError): score = 3
            have[it["id"]] = {"id": it["id"], "cat": place_cat(c if c in PER_CAT else it["cat"], it["head"]), "kicker": str(r.get("kicker", it["cat"]))[:16], "head": head,
                              "body": str(r["body"])[:1400], "yt": yt if 12 <= len(yt) <= 70 else "", "points": [str(x).strip()[:60] for x in (r.get("points") or []) if str(x).strip()][:3], "score": score,
                              "place": re.sub(r"[^A-Za-z ]", "", str(r.get("place", "")))[:40], "src": it["src"], "link": it.get("link", ""), "shots": shots,
                              "clips": clips(shots, n=2, used=clips_used), "tag": str(r.get("tag") or "") if str(r.get("tag") or "") in ("achhi", "kaam") else "",
                              "related_src": [], "at": now}
    # one 'Vishesh' explainer per cycle, for the most wanted new national / Dhanbad / Jharkhand story
    lead = max((have[f["id"]] for f in fresh if f["id"] in have and have[f["id"]]["cat"] in ("देश", "धनबाद", "झारखंड") and "vishesh" not in have[f["id"]]), key=lambda x: x.get("score", 3), default=None)
    if lead:
        try:
            src = next(f for f in fresh if f["id"] == lead["id"]); v = write_vishesh(src)
            if v:
                v["clips"] = clips(v["shots"][:5], n=4, used=clips_used); lead["vishesh"] = v; log("vishesh:", v["title"])
        except Exception as e: log("vishesh", e)
    # rolling rundown: newest first, a full shelf of every subject; what an upload already carried makes room
    allst = sorted(have.values(), key=lambda x: x["at"], reverse=True); keep = KEEP if stream else KEEP_UPLOAD
    pick, per = [], {}
    for x in allst:
        if x["id"] in gone or per.get(x["cat"], 0) >= PER_CAT.get(x["cat"], 2) + 1: continue
        pick.append(x); per[x["cat"]] = per.get(x["cat"], 0) + 1
        if len(pick) >= keep: break
    for x in allst:  # then fill up with the next newest stories (up to 6 hours old)
        if len(pick) >= keep: break
        if x not in pick and x["id"] not in gone and x["at"] >= (datetime.datetime.now(IST) - datetime.timedelta(hours=6)).isoformat(timespec="minutes"): pick.append(x)
    have = {x["id"]: x for x in allst[:300]}  # remember what was covered, so it is not written twice
    s = {"stories": pick, "archive": [x for x in have.values() if x not in pick], "clips_used": clips_used, "updated": datetime.datetime.now(IST).isoformat(timespec="minutes")}
    save(s); log("rundown", len(pick), "stories,", len(fresh), "new,", per)


def worker():
    time.sleep(60)
    while True:
        t = time.time()
        try:
            with LOCK: cycle()
        except Exception as e: log("cycle", e)
        import livetv
        every = 1800 if livetv.key() or livetv.news_slot() else 6 * 3600  # no news channel or live key yet: do not spend the AI quota on reports nobody sees
        time.sleep(max(60, every - (time.time() - t)))


def start():
    if str(pulse.settings().get("newsdesk") or "on").lower() not in ("0", "off", "no"): threading.Thread(target=worker, daemon=True).start()


def public():
    s = st(); return {"stories": s.get("stories", []), "updated": s.get("updated")}

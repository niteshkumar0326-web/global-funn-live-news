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
         ("झारखंड", _q("झारखंड OR धनबाद OR रांची")),
         ("कारोबार", _q("शेयर बाजार OR कारोबार OR अर्थव्यवस्था")),
         ("खेल", _q("क्रिकेट OR खेल")),
         ("टेक", _q("स्मार्टफोन OR टेक्नोलॉजी OR AI")),
         ("दुनिया", _q("अंतरराष्ट्रीय OR दुनिया"))]
PER_CAT = {"देश": 8, "झारखंड": 4, "कारोबार": 3, "खेल": 3, "टेक": 3, "दुनिया": 4}
KEEP = 27  # stories in the rolling ~30 minute rundown (~140 words each ≈ 1 min of speech)


def log(*a): print("[newsdesk]", *a, flush=True)
def st():
    try: return json.load(open(F, encoding="utf-8"))
    except Exception: return {"stories": [], "updated": None}
def save(s): json.dump(s, open(F, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def rss(url, n):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=25).read()); out = []
    for it in root.iter("item"):
        t = html.unescape(it.findtext("title") or "").strip(); src = (it.findtext("source") or "").strip()
        if " - " in t: t, s2 = t.rsplit(" - ", 1); src = src or s2
        t = re.sub(r"\s+", " ", t).strip()
        desc = html.unescape(re.sub(r"<[^>]+>", " ", it.findtext("description") or ""))
        rel = [x.strip() for x in re.split(r"\s{2,}", desc) if 15 < len(x.strip()) < 200 and x.strip() != t][:4]  # related headlines (other outlets)
        if not re.search("[\u0900-\u097F]", t) or not 15 <= len(t) <= 160: continue
        out.append({"head": t, "src": src or "Google News", "related": rel, "pub": it.findtext("pubDate") or ""})
        if len(out) >= n: break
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
        "body (160-220 words spoken Hindi for a TV anchor: what happened, background that is IN the given headlines, what the related outlets add; simple, clear, attributed, ends with the source names), place (one English word for a "
        "photo search: city/topic, never a person's name), shots (3 short English stock-video search phrases that SHOW the story like a film: "
        "places, objects, actions, weather, crowds from far — never a person's name, never logos). "
        'JSON: {"r": [{"i": 0, "kicker": "...", "head": "...", "body": "...", "place": "...", "shots": ["...", "...", "..."]}]}', max_new=7000)
    return {int(x["i"]): x for x in (d.get("r") if isinstance(d, dict) else d) or [] if str(x.get("i", "")).isdigit() and x.get("body")}


CATQ = {"देश": ["india city traffic", "india crowd", "indian train", "new delhi"], "झारखंड": ["india village", "coal mine", "india rural road", "ranchi"],
        "कारोबार": ["stock market", "money rupee", "business office", "factory"], "खेल": ["cricket", "football match", "stadium", "athlete running"],
        "टेक": ["smartphone", "technology data", "computer code", "artificial intelligence"], "दुनिया": ["world map", "airport", "city skyline", "ship port"]}


def clips(queries, n=4):
    """free stock video clips (Pixabay, free for commercial use) for a story, if a Pixabay key is saved"""
    key = (pulse.settings().get("pixabay_key") or "").strip(); out = []
    if not key: return out
    for q in queries:
        try:
            d = pulse.req("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": key, "q": q[:90], "per_page": 5, "safesearch": "true"}),
                          headers={"User-Agent": "Mozilla/5.0 (GLOBAL FUNN newsroom)"}, timeout=20)
            for h in (d.get("hits") or [])[:2]:
                v = h.get("videos", {}); u = (v.get("small") or v.get("medium") or {}).get("url")
                if u and u not in out and 3 <= h.get("duration", 0) <= 60: out.append(u)
        except Exception as e: log("pixabay", str(e)[:80])
        if len(out) >= n: break
    return out[:n]


def cycle():
    s = st(); have = {x["id"]: x for x in s["stories"] + s.get("archive", [])}; fresh = []
    for cat, url in FEEDS:
        try:
            for it in rss(url, PER_CAT[cat] + 4):
                i = sid(it["head"])
                if i in have or any(f["id"] == i for f in fresh): continue
                fresh.append({**it, "id": i, "cat": cat})
                if sum(1 for f in fresh if f["cat"] == cat) >= PER_CAT[cat]: break
        except Exception as e: log("feed", cat, e)
        time.sleep(4)  # gentle on Google News (it answers 429 to quick bursts)
    fresh = fresh[:8]  # at most 8 new reports per half hour (the 1 vCPU renders them in time)
    if fresh:
        try: rep = write_reports(fresh)
        except Exception as e: log("reports", e); rep = {}
        now = datetime.datetime.now(IST).isoformat(timespec="minutes")
        for k, it in enumerate(fresh):
            r = rep.get(k)
            if not r: continue
            have[it["id"]] = {"id": it["id"], "cat": it["cat"], "kicker": str(r.get("kicker", it["cat"]))[:16], "head": str(r.get("head") or it["head"])[:110],
                              "body": str(r["body"])[:2400], "place": re.sub(r"[^A-Za-z ]", "", str(r.get("place", "")))[:40], "src": it["src"],
                              "shots": [re.sub(r"[^A-Za-z ]", "", str(x))[:60] for x in (r.get("shots") or [])][:3],
                              "clips": clips([re.sub(r"[^A-Za-z ]", "", str(x))[:60] for x in (r.get("shots") or [])][:3] + CATQ.get(it["cat"], [])[:2], n=3),
                              "related_src": [], "at": now}
    # rolling rundown: newest first, keep a mix of categories
    allst = sorted(have.values(), key=lambda x: x["at"], reverse=True)
    pick, per = [], {}
    for x in allst:  # first pass: a mix of categories
        if per.get(x["cat"], 0) >= PER_CAT.get(x["cat"], 2) + 1: continue
        pick.append(x); per[x["cat"]] = per.get(x["cat"], 0) + 1
        if len(pick) >= KEEP: break
    for x in allst:  # then fill the ~30 minutes with the next newest stories (stories stay up to 6 hours)
        if len(pick) >= KEEP: break
        if x not in pick and x["at"] >= (datetime.datetime.now(IST) - datetime.timedelta(hours=6)).isoformat(timespec="minutes"): pick.append(x)
    have = {x["id"]: x for x in allst[:120]}  # remember what was covered, so it is not written twice
    s = {"stories": pick, "archive": [x for x in have.values() if x not in pick], "updated": datetime.datetime.now(IST).isoformat(timespec="minutes")}
    save(s); log("rundown", len(pick), "stories,", len(fresh), "new")


def worker():
    time.sleep(60)
    while True:
        t = time.time()
        try:
            with LOCK: cycle()
        except Exception as e: log("cycle", e)
        time.sleep(max(60, 1800 - (time.time() - t)))


def start():
    if str(pulse.settings().get("newsdesk") or "on").lower() not in ("0", "off", "no"): threading.Thread(target=worker, daemon=True).start()


def public():
    s = st(); return {"stories": s.get("stories", []), "updated": s.get("updated")}

"""Inspiration channels the owner follows (topics only — our scripts, images, voice and music are always our own).
Once a day the engine reads each channel's public video list (titles, length, views) and keeps it in
/data/pulse/inspire.json; the public status shows it, and the daily writer turns new topics into our own episodes."""
import os, re, json, time, urllib.request

DATA = os.environ.get("GF_DATA", "/data"); F = f"{DATA}/pulse/inspire.json"
CHANNELS = {"UCyVYa8485Ox6kPFPu8jZolw": {"name": "Ravi worldtube", "for": ["jb", "cf2b45e"], "style": "long photoreal itihas/rahasya documentary"},
            "@ShreeDhunBhakti": {"name": "Shree Dhun Bhakti", "for": ["jb"], "style": "long naam dhun / mantra chanting (30-60 min) for focus and peace"}}


def cid_of(c):
    """a channel given by @handle: its UC id from the channel page (for the RSS feed)"""
    if not c.startswith("@"): return c
    m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', _get(f"https://www.youtube.com/{c}"))
    return m.group(1) if m else c


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "hi-IN,hi;q=0.9,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=40) as r: return r.read().decode("utf-8", "ignore")


def _walk(o, out):
    if isinstance(o, dict):
        vr = o.get("videoRenderer")
        if isinstance(vr, dict) and vr.get("videoId"):
            t = "".join(x.get("text", "") for x in vr.get("title", {}).get("runs", []))
            out.append({"id": vr["videoId"], "title": t, "views": (vr.get("viewCountText") or {}).get("simpleText", ""),
                        "length": (vr.get("lengthText") or {}).get("simpleText", "")})
        lv = o.get("lockupViewModel")
        if isinstance(lv, dict) and lv.get("contentId"):
            md = (lv.get("metadata") or {}).get("lockupMetadataViewModel") or {}
            t = (md.get("title") or {}).get("content", "")
            parts = json.dumps(md.get("metadata", {}), ensure_ascii=False)
            v = re.search(r'"content": "([^"]*(?:views|व्यूज़|K|M)[^"]*)"', parts)
            out.append({"id": lv["contentId"], "title": t, "views": v.group(1) if v else ""})
        for v in o.values(): _walk(v, out)
    elif isinstance(o, list):
        for v in o: _walk(v, out)


def rss(cid):
    """YouTube's public RSS feed: the 15 latest uploads (always available, no scraping)"""
    import xml.etree.ElementTree as ET
    x = ET.fromstring(_get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
    out = []
    for e in x.findall("a:entry", ns):
        st = e.find("m:group/m:community/m:statistics", ns)
        out.append({"id": e.findtext("yt:videoId", "", ns), "title": e.findtext("a:title", "", ns), "views": st.get("views") if st is not None else "",
                    "published": e.findtext("a:published", "", ns)})
    return out


def videos(cid):
    cid = cid_of(cid)
    try:
        r = rss(cid)
        if r: return r
    except Exception: pass
    html = _get((f"https://www.youtube.com/channel/{cid}/videos" if cid.startswith("UC") else f"https://www.youtube.com/{cid}/videos"))
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S)
    out = []
    if m:
        try: _walk(json.loads(m.group(1)), out)
        except Exception: pass
    seen, res = set(), []
    for v in out:
        if v["title"] and v["id"] not in seen: seen.add(v["id"]); res.append(v)
    return res


def load():
    try: return json.load(open(F))
    except Exception: return {}


def refresh(force=False):
    s = load()
    if not force and time.time() - s.get("at", 0) < 20 * 3600: return s
    for cid, c in CHANNELS.items():
        try:
            vs = videos(cid); old = {v["id"] for v in s.get(cid, {}).get("videos", [])}
            s[cid] = {**c, "videos": vs[:60], "new": [v for v in vs if old and v["id"] not in old][:10] or s.get(cid, {}).get("new", [])}
        except Exception as e: s.setdefault(cid, dict(c))["error"] = str(e)[:200]
    s["at"] = time.time()
    os.makedirs(os.path.dirname(F), exist_ok=True); json.dump(s, open(F, "w"), ensure_ascii=False, indent=1)
    try: ideas(s)
    except Exception as e: print("[inspire] ideas", e, flush=True)
    return s


def ideas(s):
    """turn the followed channel's NEW topics into our own original FunnCut documentary ideas (topic inspiration only:
    our script, pictures, voice and music are always our own) -> FunnCut topic list (bhakti, ~12 min)"""
    import llm
    done = set(s.get("_ideas_from", []))
    titles = [v["title"] for c in s.values() if isinstance(c, dict) for v in (c.get("videos") or [])[:15] if v.get("id") and v["id"] not in done]
    if not titles: return
    d = llm.ask_json("You plan ORIGINAL Hindi YouTube documentaries. Never copy titles; take only the subject (place, deity, tirth, legend) "
                     "and make a fresh angle. Return ONLY JSON.",
                     "A channel we follow made videos on these subjects:\n- " + "\n- ".join(titles[:15]) +
                     '\nGive up to 6 original documentary topics in Hinglish (Roman Hindi) for our bhakti channel, each a curiosity-driven title. '
                     'JSON: {"topics": ["..."]}', max_new=1200)
    tops = [str(t).replace("|", "-").strip()[:140] for t in (d.get("topics") if isinstance(d, dict) else d) or [] if str(t).strip()]
    with open(f"{DATA}/pulse/funncut_topics_extra.md", "a", encoding="utf-8") as fh:
        for t in tops: fh.write(f"bhakti | 12 | bhakti | {t}\n")
    s["_ideas_from"] = list(done | {v["id"] for c in s.values() if isinstance(c, dict) for v in (c.get("videos") or [])})[-300:]
    json.dump(s, open(F, "w"), ensure_ascii=False, indent=1)
    print("[inspire] new FunnCut topics from followed channels:", len(tops), flush=True)


def public():
    s = load()
    return {cid: {k: v.get(k) for k in ("name", "for", "style", "new", "error")} | {"latest": [x["title"] for x in v.get("videos", [])[:12]]}
            for cid, v in s.items() if isinstance(v, dict) and not cid.startswith("_")}

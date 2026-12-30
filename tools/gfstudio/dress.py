"""CreatorPulse: dresses the owner's other channels (30 Dec 2026): banner, description, search keywords, playlists by topic.
The YouTube channel id must match before anything is changed; name, country and other settings go back as they were. Each step is
done once and remembered, so what the owner changes later stays. Global Movie Studio has its own module (brand.py).
Profile picture and channel name cannot be set through YouTube's API."""
import re, threading
import pulse, brand

STATE_F = "dress.json"; ART = brand.ART; ITEMS_DAY = 20; BUSY = threading.Lock()  # a playlist entry costs 50 of the 10,000 daily units
AI = "\n\nवीडियो रिसर्च और AI की मदद से बनते हैं (आवाज़ और चित्र AI के हैं)।"
CH = {
 "cf2b45e": {"id": "UCq6cxdPVyFe5b1B7FuZ3B0g", "ban": "bhakti", "desc": """GLOBAL FUNN Bhakti: भक्ति, कथा और सनातन संस्कृति, आसान हिंदी में।

🪔 मंत्र जाप: 108 बार मंत्र, शांत बांसुरी के साथ
📖 भक्ति की कहानियाँ: हनुमान जी, ध्रुव, प्रह्लाद और कई कथाएँ
🛕 तीर्थ विकास: काशी, उज्जैन, सोमनाथ में क्या बदला
🔱 इतिहास और रहस्य: कुंभ, राम सेतु और प्राचीन मंदिर

रोज़ नए वीडियो और Shorts। चैनल को Subscribe करें।""" + AI,
   "kw": ["bhakti", "mantra jaap 108 times", "bhakti kahani hindi", "mandir ka itihas", "tirth yatra", "sanatan dharma", "hanuman ji ki katha", "shiv mantra", "मंत्र जाप", "भक्ति कथा", "GLOBAL FUNN Bhakti"],
   "lists": [("मंत्र जाप 108 बार | Mantra Jaap", r"108|54 times|मंत्र|mantra"), ("तीर्थ विकास | काशी, उज्जैन, सोमनाथ", r"तीर्थ विका"), ("भक्ति की कहानियाँ | Bhakti Kahani", r"भक्ति की क"), ("इतिहास और रहस्य | Mandir Itihas", r"इतिहास|रहस्य|itihas|myster|rahasya")]},
 "jb": {"id": "UC_em2o55-udMnxEheF_Fdzw", "lists": [("नए भजन 2026 | Julie Bhakti Sagar", r"भजन|bhajan"), ("श्रीमद्भगवद्गीता | हर अध्याय की सीख", r"गीता अध्याय"), ("रामायण | आओ समझें जूली के साथ", r"रामायण अध्याय"), ("आओ मंदिर घूमें | कैसे जाएँ, कहाँ रुकें", r"आओ मंदिर|कैसे जाएँ"), ("मंत्र जाप और ध्यान संगीत", r"मंत्र जाप|ध्यान संगीत|राम धुन")]},
 "jc": {"id": "UC2B_OD86f7X1nQhA-62-fpg", "ban": "comedy", "desc": """Julie Comedy: देसी कार्टून कॉमेडी, पूरे परिवार के लिए।

😂 गोलू टिंकू की धमाल
💑 पप्पू पिंकी: पति-पत्नी की नोक-झोंक
🎬 मम्मी, मौसी, चाचा और मोहल्ले के मज़ेदार किस्से
⚡ रोज़ नए Shorts

सारे किरदार और कहानियाँ हमारी अपनी हैं। हँसी पसंद आए तो Subscribe करें।""" + AI,
   "kw": ["hindi cartoon comedy", "desi comedy", "golu tinku", "pati patni comedy", "funny cartoon hindi", "comedy shorts", "family comedy", "कॉमेडी", "कार्टून कॉमेडी", "Julie Comedy"]},
 "gn": {"id": "UCmcZKg3Ab7N2yGsshxrqtgQ", "ban": "news", "desc": """GLOBAL FUNN Live News: ख़बर हर पल, नज़र ग्लोबल।

🔴 आज की बड़ी ख़बरें विस्तार से
⚡ Superfast News: कम समय में ज़्यादा ख़बरें
🔟 Top 10 News
📋 आपके काम की ख़बरें: योजना, नौकरी, दाम, मौसम
📍 झारखंड, धनबाद, रांची और बोकारो की ख़बरें

हर ख़बर का स्रोत स्क्रीन पर लिखा होता है। कुछ दृश्य प्रतीकात्मक होते हैं और आवाज़ AI की है। कोई ग़लती दिखे तो कमेंट में बताइए, हम सुधार करेंगे।""",
   "kw": ["hindi news", "aaj ki taaza khabar", "jharkhand news", "dhanbad news", "ranchi news", "bokaro news", "top 10 news", "superfast news", "आज की बड़ी खबरें", "झारखंड समाचार", "GLOBAL FUNN Live News"]},
 "c5da7df": {"id": "UCG7IacGtmQYz2vtq89wVt4A", "ban": "techai", "desc": """GLOBAL FUNN Tech AI: AI, रोबोट और भविष्य की टेक्नोलॉजी, आसान हिंदी में।

🤖 AI कैसे सोचता और सीखता है
🦾 रोबोट और मशीनें कैसे काम करती हैं
🚀 आने वाली टेक्नोलॉजी हमारी ज़िंदगी कैसे बदलेगी

हर बात रोज़ के भारतीय उदाहरणों से समझाई जाती है, बिना मुश्किल शब्दों के। मोबाइल रिव्यू और ऑनलाइन सुरक्षा के लिए हमारा चैनल GLOBAL FUNN देखें।""" + AI,
   "kw": ["AI in hindi", "artificial intelligence hindi", "AI kya hai", "robot kaise kaam karta hai", "future technology hindi", "machine learning hindi", "tech explained hindi", "एआई क्या है", "GLOBAL FUNN Tech AI"]},
 "ced98b5": {"id": "UCBZ-uePEwHsPzH2sMtm14gw", "ban": "gaming", "desc": """Global Gaming: मशहूर वीडियो गेम्स की अनसुनी कहानियाँ, हिंदी में।

🎮 Minecraft, Free Fire, GTA, PUBG/BGMI कैसे बने
🏆 गेमिंग के रिकॉर्ड और esports की कहानियाँ
🕹️ पुराने क्लासिक गेम्स का इतिहास
💡 गेम डिज़ाइन के राज़

यहाँ कहानियाँ हैं, गेमप्ले नहीं। हम hacks, free diamonds या पैसे वाले गेम का प्रचार नहीं करते।""" + AI,
   "kw": ["gaming hindi", "game history hindi", "free fire story", "minecraft story hindi", "gta history hindi", "bgmi", "esports india", "gaming facts hindi", "गेम की कहानी", "Global Gaming"]},
 "cfe6714": {"id": "UCQPDgl5vItu_1rXMntIiUlw", "ban": "kitchen", "desc": """Julie Kitchen: घर का स्वाद, आसान शाकाहारी रेसिपी।

🍛 दाल, सब्ज़ी, रोटी और ढाबा स्टाइल रेसिपी
📝 4 लोगों के लिए सही नाप, आँच और समय
⚠️ आम गलतियाँ और उन्हें ठीक करने का तरीका
⚡ किचन टिप्स वाले Shorts

रोज़ नई रेसिपी के लिए Subscribe करें।""" + AI,
   "kw": ["recipe in hindi", "veg recipe", "dal tadka recipe", "roti kaise banaye", "dhaba style recipe", "indian recipes", "kitchen tips hindi", "easy recipe", "रेसिपी", "Julie Kitchen"]},
 "c6db5a4": {"id": "UCSWFBg1OrhYVsvrYLcgZABQ", "ban": "health", "desc": """Julie Health: सेहत की आसान आदतें, हर दिन।

😴 अच्छी नींद
🚶 रोज़ की सैर और स्ट्रेचिंग
💧 पानी, फाइबर और मोटा अनाज
🧼 साफ़-सफ़ाई
🧘 तनाव कम करने की आदतें

ये वीडियो सामान्य जानकारी के लिए हैं, डॉक्टर की सलाह का विकल्प नहीं। कोई बीमारी, दवा या गर्भावस्था हो तो पहले डॉक्टर से पूछें।""" + AI,
   "kw": ["healthy habits hindi", "health tips hindi", "sleep tips hindi", "walking benefits hindi", "daily routine healthy", "stretching at home", "millets hindi", "अच्छी आदतें", "Julie Health"]},
 "c4c99a2": {"id": "UCJKVPOb8CaZnFmE7skX0vSA", "ban": "lifestyle", "desc": """Julie Lifestyle: सजा हुआ घर, आसान ज़िंदगी।

🏠 कम बजट में घर की सजावट
👗 अलमारी और साड़ी स्टाइलिंग के आइडिया
🧺 घर को व्यवस्थित रखने के तरीके
⏰ सुबह की दिनचर्या और समय बचाने वाले टिप्स

भारतीय घरों के लिए आसान और सस्ते आइडिया, हर दिन।""" + AI,
   "kw": ["home decor ideas hindi", "budget home decor", "almari organize kaise kare", "wardrobe organization", "saree styling", "morning routine hindi", "home organization india", "घर की सजावट", "Julie Lifestyle"]},
 "cc2bbfc": {"id": "UCkAnoTh5peNwcQu12YB8zBg", "ban": "travel", "desc": """Julie Travel: भारत घूमें, नई जगहें जानें।

🗺️ क्या देखें और कब जाएँ
🏰 जगह का इतिहास और संस्कृति
💎 कम जानी-पहचानी जगहें
💰 बजट यात्रा के आइडिया

ये ट्रैवल गाइड हैं, व्लॉग नहीं। समय और दाम बदलते रहते हैं, जाने से पहले ज़रूर जाँच लें।""" + AI,
   "kw": ["travel guide hindi", "india travel", "ghumne ki jagah", "hampi tour guide", "budget trip india", "hidden places india", "best time to visit", "भारत भ्रमण", "Julie Travel"]},
}


def st(): return pulse._load(STATE_F, {})
def info(): return {k: {"done": v.get("done", []), "listed": len(v.get("in", [])), "edit": can_edit(k), "note": v.get("note", "")} for k, v in ((k, st().get(k, {})) for k in CH)}
def can_edit(slot):
    s = (pulse.token(slot) or {}).get("scope")
    return None if s is None else "force-ssl" in s or "auth/youtube " in s + " "


def look(tok, ch, c):
    url = brand.send(brand.UP + "channelBanners/insert?uploadType=media", tok, open(f"{ART}/ban_{c['ban']}.jpg", "rb").read(), "image/jpeg")["url"]
    b = {k: v for k, v in ((ch.get("brandingSettings") or {}).get("channel") or {}).items() if k in ("title", "unsubscribedTrailer", "trackingAnalyticsAccountId", "country", "defaultLanguage")}
    b.update(description=c["desc"], keywords=brand.quoted(c["kw"])); b.setdefault("country", "IN")
    brand.call("channels?part=brandingSettings", tok, "PUT", {"id": ch["id"], "brandingSettings": {"channel": b, "image": {"bannerExternalUrl": url}}})


def fill(slot, tok, c, s, left):
    """uploaded long videos go into the first playlist whose words fit; a list starts with two videos"""
    hidden = {v for x, v in pulse.hide_list() if x == slot}; seen = set(s.setdefault("in", [])); put = 0
    vids = [p for p in pulse.posts() if p["slot"] == slot and p["status"] == "uploaded" and p.get("yt_id") and p.get("kind") not in ("short", "bgm_short") and p.get("privacy", "public") == "public" and p["yt_id"] not in hidden]
    groups = {}
    for p in vids:
        t = next((t for t, rx in c["lists"] if re.search(rx, p["title"], re.I)), None)
        if t: groups.setdefault(t, []).append(p["yt_id"])
    ls = s.setdefault("lists", {})
    for t, _ in c["lists"]:
        g = groups.get(t, [])
        if t not in ls:
            if len(g) < 2 or put >= left: continue
            ls[t] = brand.call("playlists?part=snippet,status", tok, "POST", {"snippet": {"title": t, "defaultLanguage": "hi"}, "status": {"privacyStatus": "public"}})["id"]; put += 1; save(slot, s)
        for v in g:
            if v in seen or put >= left: continue
            try: brand.call("playlistItems?part=snippet", tok, "POST", {"snippet": {"playlistId": ls[t], "resourceId": {"kind": "youtube#video", "videoId": v}}})
            except Exception as e:
                if "videoNotFound" not in str(e) and "404" not in str(e): raise
            s["in"].append(v); seen.add(v); put += 1; save(slot, s)
    return put


def save(slot, s): a = st(); a[slot] = s; pulse._save(STATE_F, a)


def tick(only=None):
    if not BUSY.acquire(blocking=False): return
    try:
        day = pulse.quota_reset().strftime("%Y-%m-%d"); a = st()
        if a.get("day") != day: a.update(day=day, items=0); pulse._save(STATE_F, a)
        for slot, c in CH.items():
            t = pulse.token(slot) or {}; s = st().get(slot, {})
            if (only and slot != only) or not t.get("refresh_token"): continue
            if t.get("channel_id") != c["id"]: s["note"] = "another YouTube channel is connected here, nothing changed"; save(slot, s); continue
            if s.get("wait") == t.get("connected_at", "-"): continue  # upload permission only: waits until the channel is connected again
            try:
                tok = pulse.access(slot)
                if c.get("ban") and "look" not in s.get("done", []) and s.get("tries", 0) < 6:
                    ch = (brand.call("channels?part=snippet,brandingSettings&mine=true", tok).get("items") or [{}])[0]
                    if ch.get("id") != c["id"]: raise RuntimeError("wrong channel answered")
                    s["tries"] = s.get("tries", 0) + 1; look(tok, ch, c); s.setdefault("done", []).append("look"); s.pop("note", None); save(slot, s); pulse.log("[dress] done", slot)
                if c.get("lists"):
                    n = st().get("items", 0); n += fill(slot, tok, c, s, ITEMS_DAY - n); a = st(); a["items"] = n; pulse._save(STATE_F, a)
                s.pop("note", None); s.pop("wait", None); save(slot, s)
            except Exception as e:
                m = " ".join(str(e).split())[:250]; s["note"] = m; low = m.lower(); pulse.log("[dress] later", slot, m)
                if "insufficient" in low: s["wait"] = t.get("connected_at", "-"); s["tries"] = 0
                save(slot, s)
                if "quota" in low: return
    finally: BUSY.release()


def start(only=None): threading.Thread(target=tick, args=(only,), daemon=True).start()

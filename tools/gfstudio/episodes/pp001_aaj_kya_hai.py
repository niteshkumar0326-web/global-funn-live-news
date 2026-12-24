SEED = 101; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
SERIES = "पप्पू पिंकी की नोक-झोंक"
TITLE = "पिंकी का सवाल: आज कौन सा दिन है? 😱😂 पप्पू की हालत ख़राब! | पप्पू पिंकी की नोक-झोंक | Episode 1"
DESC = "पिंकी ने बस इतना पूछा, 'आज कौन सा दिन है, याद है ना?' और पप्पू की घबराहट शुरू! सालगिरह? जन्मदिन? पप्पू गिफ़्ट की भाग-दौड़ में लग गया... पर असली जवाब ने सबको चौंका दिया, और दिन बन गया सबसे प्यारा।\nसाफ़-सुथरी पारिवारिक कॉमेडी।"
THUMB = {"text": "आज कौन सा दिन है?", "sub": "पप्पू फँस गया!", "cast": [("pappu", 320, "shock", {"hold": "phone", "arms": (12, 140)}), ("pinki", 960, "happy", {"arms": (40, 140)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=Hm, cam=(640, 370, 1.15), cast={"pinki": (460, 610, 1, .95), "pappu": (820, 610, -1, 1.0)}, beats=[
   dict(who="pinki", say="सुनिए जी, आज कौन सा दिन है, याद है ना? भूलना मत!", pose={"pinki": {"expr": "happy", "arms": (40, 140)}, "pappu": {"expr": "neutral"}}, sfx=[("ding", 0)]),
   dict(dur=1.4, shake=.7, fx=[("burst", 820, 170, "क्या?!")], pose={"pappu": {"expr": "shock", "fx": ["sweat"]}}, zoom=(820, 300, 1.6), sfx=[("sting", 0), ("thud", .1)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={}, beats=[dict(title="पप्पू पिंकी की नोक-झोंक", sub="एपिसोड 1: आज कौन सा दिन है?", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 380, 1.15), cast={"pappu": (640, 610, 1, 1.0)}, beats=[
   dict(who="pappu", say="आज... कौन सा दिन? सालगिरह तो अगले महीने है... या इसी महीने? पिंकी का जन्मदिन? नहीं, वो तो दिवाली के बाद था... हे भगवान!", pose={"pappu": {"expr": "worry", "arms": (40, 150), "fx": ["sweat"]}}, zoom=(640, 300, 1.4), sfx=[("slide", 0)]),
   dict(who="pappu", say="पूछूँगा, तो डाँट पड़ेगी। चुपचाप, गिफ़्ट ले आता हूँ। एक गिफ़्ट से, सब ठीक हो जाता है!", pose={"pappu": {"expr": "happy", "hold": "phone", "arms": (12, 140), "fx": ["bulb"]}}, sfx=[("ding", .4)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"pappu": (420, 610, 1, 1.0), "chacha": (860, 610, -1, 1.0)}, beats=[
   dict(who="chacha", say="अरे पप्पू! लड्डू, किताब, छाता... इतना सामान? किसकी शादी है भाई?", pose={"chacha": {"expr": "shock"}, "pappu": {"expr": "worry", "hold": "laddoo", "arms": (12, 140)}}, sfx=[("boing", .3)]),
   dict(who="pappu", say="चाचा, पिंकी ने पूछा, आज कौन सा दिन है। मुझे याद नहीं! तो मैंने, हर दिन का गिफ़्ट ले लिया। जो भी दिन निकले, गिफ़्ट तैयार!", pose={"pappu": {"expr": "laugh", "hold": "book", "arms": (12, 140)}}),
   dict(who="chacha", say="वाह! ये है, असली जुगाड़! पर भाई, सीधे पूछ क्यों नहीं लेते?", pose={"chacha": {"expr": "laugh", "fx": ["bulb"]}})]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"saasu": (380, 610, 1, .95), "pappu": (640, 610, -1, 1.0), "pinki": (900, 610, -1, .95)}, beats=[
   dict(who="pappu", say="पिंकी! ये लो, तुम्हारे लिए। हैप्पी... हैप्पी... जो भी आज है!", pose={"pappu": {"expr": "happy", "hold": "laddoo", "arms": (12, 140), "fx": ["sparkle"]}, "pinki": {"expr": "shock"}}, sfx=[("pop", .2)]),
   dict(who="pinki", say="गिफ़्ट? मैंने तो याद दिलाया था, कि आज बिजली का बिल भरने की, आख़िरी तारीख़ है!", pose={"pinki": {"expr": "laugh", "arms": (40, 140)}, "pappu": {"expr": "shock", "fx": ["sweat"]}}, zoom=(640, 300, 1.6), shake=.8, fx=[("burst", 640, 170, "बिल?!")], sfx=[("sting", 0), ("badum", 3.5)]),
   dict(who="pappu", say="बिल? उफ़! अभी फ़ोन से भरता हूँ। पर ये गिफ़्ट का क्या करूँ? आगे देखिए, इन गिफ़्ट्स का क्या हुआ!", pose={"pappu": {"expr": "worry", "hold": "phone", "arms": (12, 140)}}, sfx=[("whoosh", 3.0)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"saasu": (380, 610, 1, .95), "pappu": (640, 610, -1, 1.0), "pinki": (900, 610, -1, .95)}, beats=[
   dict(who="saasu", say="बेटा, बिल तो भर दिया। पर तुम दोनों, एक बात भूल गए। आज, मेरा जन्मदिन है!", pose={"saasu": {"expr": "happy", "arms": (12, 120)}, "pinki": {"expr": "shock"}, "pappu": {"expr": "shock"}}, zoom=(380, 300, 1.6), shake=.6, fx=[("burst", 380, 170, "जन्मदिन!")], sfx=[("sting", 0), ("thud", .1)]),
   dict(who="pinki", say="हे भगवान, माँजी! मैं बिल के चक्कर में, आपका जन्मदिन ही भूल गई! माफ़ कर दीजिए।", pose={"pinki": {"expr": "sad", "arms": (40, 150)}}),
   dict(who="pappu", say="पर मैं, कुछ नहीं भूला! सासू माँ, ये रहे आपके लड्डू, पढ़ने के लिए भजनों की किताब, और धूप के लिए, नया छाता! हैप्पी बर्थडे!", pose={"pappu": {"expr": "laugh", "hold": "umbrella", "arms": (12, 150), "fx": ["sparkle"]}, "saasu": {"expr": "laugh"}}, sfx=[("pop", .3), ("ding", 4.0)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"pinki": (420, 610, 1, .95), "saasu": (640, 610, 1, .95), "pappu": (880, 610, -1, 1.0)}, beats=[
   dict(who="saasu", say="वाह दामाद जी! भूलने से भी, इतने अच्छे गिफ़्ट आते हैं, तो रोज़ भूला करो!", pose={"saasu": {"expr": "laugh", "hold": "laddoo", "arms": (12, 120)}, "pappu": {"expr": "laugh"}, "pinki": {"expr": "laugh"}}, sfx=[("badum", .4)]),
   dict(who="pinki", say="सच कहूँ, आज आप जीत गए। पर अगली बार, कोई बात याद न हो, तो सीधे पूछ लेना। मैं डाँटूँगी नहीं, वादा!", pose={"pinki": {"expr": "happy", "arms": (40, 140)}, "pappu": {"expr": "happy"}}),
   dict(who="pappu", say="और तुम भी, बिल वाली बात, पहेली बनाकर मत पूछना! चलो, अब सब मिलकर, माँजी का केक काटते हैं!", pose={"pappu": {"expr": "laugh", "fx": ["sparkle"]}, "pinki": {"expr": "laugh"}, "saasu": {"expr": "laugh"}}, fx=[("confetti", 0, 0)], sfx=[("pop", .3)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={"pappu": (520, 610, 1, 1.0), "pinki": (780, 610, -1, .95)}, beats=[
   dict(who="pinki", say="दोस्तो, घर में बात सीधे और प्यार से कहो, पहेली मत बनाओ! आपके घर में, किसने कौन सा दिन भूला था? कमेंट में बताओ!", pose={"pinki": {"expr": "laugh", "arms": (40, 140)}, "pappu": {"expr": "happy"}}, zoom=(640, 330, 1.3)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: पप्पू की रसोई में एंट्री!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

SEED = 102; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
SERIES = "पप्पू पिंकी की नोक-झोंक"
TITLE = "पप्पू की रसोई में एंट्री! 🍳😂 पराठा बना भारत का नक्शा | पप्पू पिंकी की नोक-झोंक | Episode 2"
DESC = "पिंकी को ज़ुकाम हुआ, तो पप्पू ने ऐलान कर दिया, 'आज खाना मैं बनाऊँगा!' फ़ोन पर रेसिपी वीडियो, आटे से भरा चेहरा, और पराठा बना भारत का नक्शा! पर जिस वीडियो से पप्पू सीख रहा था, उसके पीछे का राज़ खुला, तो पप्पू भी हैरान रह गया।\nसाफ़-सुथरी पारिवारिक कॉमेडी।"
THUMB = {"text": "पराठा या नक्शा?", "sub": "पप्पू की रसोई", "cast": [("pappu", 320, "shock", {"hold": "belan", "arms": (12, 150)}), ("pinki", 960, "laugh", {"hold": "phone", "arms": (12, 140)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=Hm, cam=(640, 370, 1.15), cast={"pappu": (640, 610, 1, 1.0)}, beats=[
   dict(who="pappu", say="आज इस घर का खाना, मैं बनाऊँगा! पप्पू शेफ़ की, रसोई में, ग्रैंड एंट्री!", shake=.6, fx=[("burst", 640, 170, "शेफ़ पप्पू!")], pose={"pappu": {"expr": "happy", "hold": "belan", "arms": (12, 165), "fx": ["sparkle"]}}, zoom=(640, 300, 1.5), sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={}, beats=[dict(title="पप्पू पिंकी की नोक-झोंक", sub="एपिसोड 2: पप्पू की रसोई में एंट्री", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"pinki": (420, 610, 1, .95), "pappu": (700, 610, -1, 1.0), "saasu": (960, 610, -1, .95)}, beats=[
   dict(who="pinki", say="आक्छी! मुझे बस, थोड़ा ज़ुकाम है। मैं बना लूँगी।", pose={"pinki": {"expr": "sad", "arms": (12, 110)}, "pappu": {"expr": "neutral"}}),
   dict(who="pappu", say="बिल्कुल नहीं! तुम आराम करो। रोज़ तुम बनाती हो, आज मेरी बारी। और आलू के पराठे बनाना, कौन सा मुश्किल है!", pose={"pappu": {"expr": "happy", "arms": (40, 150), "fx": ["bulb"]}}, sfx=[("ding", .3)]),
   dict(who="saasu", say="बेटा, पराठे? तुमने तो, कभी चाय भी नहीं बनाई! भगवान, रसोई की रक्षा करना!", pose={"saasu": {"expr": "worry", "arms": (40, 140)}, "pappu": {"expr": "laugh"}}, zoom=(960, 300, 1.5), sfx=[("badum", 3.0)])]),
 dict(set=Hm, cam=(640, 380, 1.15), cast={"pappu": (640, 610, 1, 1.0)}, beats=[
   dict(who="pappu", say="फ़ोन पर, ये रेसिपी वाला चैनल, बढ़िया है। दीदी कह रही हैं, आटा नरम गूँथो, और आलू में, थोड़ा प्यार मिलाओ। प्यार? कितने ग्राम?", pose={"pappu": {"expr": "worry", "hold": "phone", "arms": (12, 140)}}, sfx=[("slide", 0)]),
   dict(dur=1.4, shake=.8, fx=[("burst", 640, 170, "धप्प!"), ("dust", 640, 600)], pose={"pappu": {"expr": "shock", "hold": "belan", "arms": (12, 120), "fx": ["sweat", "smoke"]}}, zoom=(640, 300, 1.6), sfx=[("thud", 0), ("boing", .3)]),
   dict(who="pappu", say="उफ़! सारा आटा, मेरे ऊपर! और ये पराठा, गोल क्यों नहीं बन रहा?", pose={"pappu": {"expr": "sad", "hold": "belan", "arms": (12, 150), "fx": ["sweat"]}})]),
 dict(set=V, cam=(640, 370, 1.1), cast={"chacha": (420, 610, 1, 1.0), "pappu": (820, 610, -1, 1.0)}, beats=[
   dict(who="chacha", say="पप्पू! तुम्हारे घर से, धुआँ? सब ठीक है ना? और ये, तुम्हारे बाल सफ़ेद कैसे हो गए?", pose={"chacha": {"expr": "shock", "arms": (40, 150)}, "pappu": {"expr": "worry", "fx": ["steam"]}}, sfx=[("boing", .3)]),
   dict(who="pappu", say="चाचा, बाल नहीं, आटा है! और धुआँ, बस, पहला पराठा थोड़ा, ज़्यादा सिक गया। आगे देखिए, आख़िरी पराठा, कैसा बना!", pose={"pappu": {"expr": "laugh", "hold": "belan", "arms": (12, 140)}}, sfx=[("whoosh", 4.0)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"saasu": (360, 610, 1, .95), "pappu": (640, 610, -1, 1.0), "pinki": (920, 610, -1, .95)}, beats=[
   dict(who="pappu", say="पेश है, शेफ़ पप्पू का, ख़ास आलू पराठा!", pose={"pappu": {"expr": "happy", "hold": "samosa_plate", "arms": (12, 120), "fx": ["steam"]}}, sfx=[("pop", .2)]),
   dict(who="saasu", say="अरे वाह! ये पराठा है, या भारत का नक्शा? ऊपर कश्मीर, नीचे कन्याकुमारी!", pose={"saasu": {"expr": "laugh", "arms": (40, 130)}, "pappu": {"expr": "shock"}}, zoom=(360, 300, 1.6), shake=.6, fx=[("burst", 360, 170, "नक्शा!")], sfx=[("sting", 0), ("badum", 3.5)]),
   dict(who="pinki", say="पर स्वाद, बहुत अच्छा है! सच में! आपने, आलू में, सही से मसाला डाला। ये, किसकी रेसिपी देखी?", pose={"pinki": {"expr": "happy", "arms": (40, 140)}, "pappu": {"expr": "happy"}})]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"pinki": (420, 610, 1, .95), "pappu": (680, 610, -1, 1.0), "saasu": (940, 610, -1, .95)}, beats=[
   dict(who="pappu", say="ये देखो, पिंकी की रसोई चैनल। दीदी, बहुत प्यार से सिखाती हैं, बस चेहरा नहीं दिखातीं।", pose={"pappu": {"expr": "happy", "hold": "phone", "arms": (12, 140)}}),
   dict(who="pinki", say="क्योंकि वो दीदी, मैं ही हूँ! ये मेरा चैनल है। मैं, दोपहर में, वीडियो बनाती हूँ!", pose={"pinki": {"expr": "laugh", "arms": (40, 150), "fx": ["sparkle"]}, "pappu": {"expr": "shock", "fx": ["sweat"]}}, zoom=(420, 300, 1.6), shake=.8, fx=[("burst", 420, 170, "राज़ खुला!")], sfx=[("thud", .1), ("sting", .2)]),
   dict(who="pappu", say="तुम? मेरी पिंकी, यूट्यूब वाली दीदी? मुझे तुम पर, बहुत गर्व है! पर बताया क्यों नहीं?", pose={"pappu": {"expr": "happy", "arms": (40, 150)}, "pinki": {"expr": "happy"}}),
   dict(who="pinki", say="डर था, आप हँसोगे। पर आज, आपने, मेरे लिए खाना बनाया। तो अब, कोई राज़ नहीं।", pose={"pinki": {"expr": "happy", "arms": (12, 120)}}),
   dict(who="saasu", say="तो तय रहा! अगला वीडियो, दोनों मिलकर बनाओगे। नाम रखो, पराठा और नक्शा!", pose={"saasu": {"expr": "laugh", "fx": ["sparkle"]}, "pappu": {"expr": "laugh"}, "pinki": {"expr": "laugh"}}, fx=[("confetti", 0, 0)], sfx=[("pop", .3), ("badum", 3.0)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={"pappu": (520, 610, 1, 1.0), "pinki": (780, 610, -1, .95)}, beats=[
   dict(who="pappu", say="दोस्तो, घर का काम, मिलकर करो, और एक-दूसरे के हुनर की, क़द्र करो! आपके घर में, सबसे अच्छा खाना, कौन बनाता है? कमेंट में बताओ!", pose={"pappu": {"expr": "laugh", "arms": (40, 140)}, "pinki": {"expr": "happy"}}, zoom=(640, 330, 1.3)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: पिंकी की ड्राइविंग क्लास!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

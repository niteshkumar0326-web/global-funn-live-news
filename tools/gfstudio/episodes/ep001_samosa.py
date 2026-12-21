"""Golu-Tinku episode 1: समोसा चोर कौन? (original story)"""
SEED = 1; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"
TITLE = "समोसा चोर कौन? 😂 गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 1"
SHORT = (0, 55)
DESC = "कमला मौसी ने मेहमानों के लिए बारह समोसे बनाए, पर गिनती में निकले ग्यारह! क्या टिंकू का चटनी वाला आइडिया समोसा चोर पकड़ पाएगा? देखिए गोलू टिंकू की धमाल।"
THUMB = {"text": "समोसा चोर कौन?", "sub": "गोलू पकड़ा गया!", "cast": [("golu", 300, "shock", {"chutney": True}), ("mausi", 980, "angry", {"hold": "belan", "arms": (12, 120)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[
   dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 1: समोसा चोर कौन?", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(500, 340, 1.15), cam2=(760, 360, 1.0), cast={"golu": (420, 610, 1, .9), "tinku": (640, 610, -1, .9)}, beats=[
   dict(who="narr", say="हँसीपुर गाँव की एक सुहानी सुबह। और आज कमला मौसी ने बनाए हैं, गरमा-गरम समोसे!", sfx=[("ding", .2)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={"mausi": (640, 610, 1, .95)}, pose={"mausi": {"hold": "samosa_plate", "arms": (12, 100)}}, beats=[
   dict(who="mausi", say="पूरे बारह समोसे बनाए हैं। शाम को मेहमान आ रहे हैं। ख़बरदार, जो किसी ने हाथ लगाया!", pose={"mausi": {"expr": "angry", "hold": "samosa_plate", "arms": (12, 100)}}),
   dict(dur=.8, zoom=(640, 300, 1.6), pose={"mausi": {"expr": "angry", "hold": "samosa_plate", "arms": (12, 100), "fx": ["anger"]}}, sfx=[("thud", 0)])]),
 dict(set=V, cam=(560, 380, 1.25), cast={"golu": (470, 610, 1, .95), "tinku": (700, 610, -1, .95)}, beats=[
   dict(dur=1.4, zoom=(470, 300, 2.0), pose={"golu": {"expr": "happy", "fx": ["sparkle"], "lean": 1}}, sfx=[("ding", 0)]),
   dict(who="golu", say="वाह! ये ख़ुशबू... समोसे! मेरी नाक कभी झूठ नहीं बोलती!", pose={"golu": {"expr": "happy", "fx": ["sparkle"]}}),
   dict(who="tinku", say="गोलू, बिल्कुल नहीं! मौसी का बेलन याद है ना? पिछली बार क्या हुआ था?", pose={"tinku": {"expr": "worry"}, "golu": {"expr": "worry", "fx": ["sweat"]}}),
   dict(who="golu", say="अरे टिंकू, मैं बस एक... सिर्फ़ ख़ुशबू लूँगा। ख़ुशबू लेने में क्या चोरी?", pose={"golu": {"expr": "happy"}}),
   dict(dur=1.1, move={"golu": (470, 1500, 1.0)}, fx=[("speed", 640, 380), ("smoke", 470, 560)], pose={"tinku": {"expr": "shock"}}, sfx=[("whoosh", 0), ("boing", .2)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={"mausi": (420, 610, 1, .95)}, pose={"mausi": {"hold": "samosa_plate", "arms": (12, 100)}}, beats=[
   dict(who="mausi", say="चलो, एक बार गिन लूँ। एक, दो, तीन, चार... ग्यारह!"),
   dict(dur=1.3, zoom=(420, 300, 2.1), shake=1.0, pose={"mausi": {"expr": "shock", "hold": "samosa_plate", "arms": (12, 100)}}, fx=[("burst", 820, 200, "ग्यारह?!")], sfx=[("sting", 0), ("thud", .05)]),
   dict(who="mausi", say="एक समोसा कहाँ गया? गो... लू!!", shake=.6, pose={"mausi": {"expr": "angry", "hold": "samosa_plate", "arms": (12, 100), "fx": ["steam", "anger"]}})]),
 dict(set=Hm, cam=(640, 380, 1.1), cast={"golu": (820, 610, -1, .95), "mausi": (380, 610, 1, .95), "tinku": (1050, 610, -1, .9)},
      pose={"golu": {"chutney": True}}, beats=[
   dict(dur=.9, move={"golu": (1400, 820, .6)}, pose={"golu": {"chutney": True, "expr": "happy"}}, sfx=[("slide", 0)]),
   dict(who="golu", say="मैं? मौसी, मैं तो... आपके समोसों की ख़ुशबू ले रहा था!", pose={"golu": {"chutney": True, "expr": "happy", "fx": ["sweat"]}, "mausi": {"expr": "angry"}}),
   dict(who="tinku", say="मौसी, मेरे पास एक आइडिया है! चोर को पकड़ने का!", pose={"tinku": {"expr": "happy", "fx": ["bulb"], "arms": (12, 150)}, "golu": {"chutney": True, "expr": "worry"}}, sfx=[("ding", 0)]),
   dict(who="tinku", say="जिसने समोसा खाया है, उसके मुँह पर... हरी चटनी लगी होगी!", zoom=(950, 300, 1.5), pose={"tinku": {"expr": "happy", "arms": (12, 150)}}),
   dict(dur=1.6, zoom=(820, 290, 2.3), pose={"golu": {"chutney": True, "expr": "shock", "arms": (12, 160), "fx": ["sweat"]}}, sfx=[("boing", 0)]),
   dict(dur=1.6, zoom=(640, 360, 1.05), shake=1, fx=[("burst", 640, 170, "पकड़ा गया!")], pose={"golu": {"chutney": True, "expr": "shock"}, "mausi": {"expr": "angry", "fx": ["steam"]}, "tinku": {"expr": "laugh"}}, sfx=[("badum", 0)])]),
 dict(set=V, cam=(640, 380, 1.0), cast={"golu": (300, 610, 1, .9), "mausi": (-200, 610, 1, .95)}, pose={"mausi": {"hold": "belan", "arms": (12, 120), "expr": "angry"}, "golu": {"chutney": True, "expr": "shock"}}, beats=[
   dict(who="mausi", say="रुक जा गोलू! आज तेरी ख़ैर नहीं!", move={"golu": (300, 900), "mausi": (-200, 450)}, fx=[("dust", 700, 620)], sfx=[("whoosh", 0), ("slide", .4)]),
   dict(who="golu", say="मौसी, ग़लती हो गई! अगली बार बारह की जगह तेरह बनाना, एक मेरा!", move={"golu": (900, 1500), "mausi": (450, 1050)}, fx=[("speed", 640, 380)], sfx=[("boing", .5)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, चोरी छोटी हो या बड़ी, पकड़ी ज़रूर जाती है! और हाँ, गोलू की चटनी वाली बात, किसी को मत बताना!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

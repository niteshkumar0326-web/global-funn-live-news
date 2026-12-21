SEED = 4; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "गोलू ने कॉपी किया होमवर्क 😂 नाम भी कॉपी! | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 4"
DESC = "गोलू ने टिंकू का होमवर्क कॉपी किया, पर जल्दबाज़ी में एक बड़ी गड़बड़ कर दी! देखिए मज़ेदार कहानी।"
THUMB = {"text": "होमवर्क कॉपी!", "sub": "नाम भी कॉपी कर दिया!", "cast": [("golu", 300, "laugh", {"hold": "book", "arms": (12, 110)}), ("tinku", 980, "shock", {})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 4: होमवर्क की कॉपी", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(600, 370, 1.1), cast={"golu": (450, 610, 1, .95), "tinku": (720, 610, -1, .95)}, beats=[
   dict(who="narr", say="सुबह के आठ बजे। स्कूल नौ बजे। और गोलू का होमवर्क... शून्य!", sfx=[("ding", .2)], pose={"golu": {"expr": "worry", "fx": ["sweat"]}}),
   dict(who="golu", say="टिंकू, मेरे सबसे प्यारे, सबसे होशियार दोस्त! अपना होमवर्क दिखा ना।", pose={"golu": {"expr": "happy", "arms": (40, 40)}}),
   dict(who="tinku", say="बिल्कुल नहीं! ख़ुद करो। वरना कुछ नहीं सीखोगे।", pose={"tinku": {"expr": "angry", "hold": "book", "arms": (12, 100)}}),
   dict(who="golu", say="बदले में तुझे दो समोसे खिलाऊँगा!", pose={"golu": {"expr": "happy", "fx": ["sparkle"]}}),
   dict(who="tinku", say="दो समोसे? हम्म... ठीक है, पर सिर्फ़ देखना, समझ के लिखना!", pose={"tinku": {"expr": "happy"}}, sfx=[("ding", 0)])]),
 dict(set=Hm, cam=(640, 380, 1.2), cast={"golu": (640, 610, 1, .95)}, beats=[
   dict(dur=2.0, fx=[("speed", 640, 380)], shake=.5, pose={"golu": {"expr": "angry", "hold": "book", "arms": (60, 100), "bob": 1}}, sfx=[("whoosh", 0), ("whoosh", .8)]),
   dict(who="golu", say="हो गया! दस मिनट में पूरा होमवर्क! मैं तो जीनियस हूँ!", pose={"golu": {"expr": "laugh", "hold": "book", "arms": (30, 140), "fx": ["sparkle"]}}, zoom=(640, 300, 1.6))]),
 dict(set=V, cam=(640, 380, 1.05), cast={"golu": (400, 610, 1, .95), "chacha": (880, 610, -1, .95)}, beats=[
   dict(who="chacha", say="आज टीचर जी बीमार हैं, तो मैं कॉपियाँ जाँचूँगा! गोलू, ला अपनी कॉपी।", pose={"chacha": {"expr": "happy", "arms": (12, 100)}}),
   dict(who="chacha", say="वाह! एकदम सही जवाब! और नाम लिखा है... टिंकू?", zoom=(880, 300, 1.8), pose={"chacha": {"expr": "shock", "hold": "book", "arms": (12, 100)}}, sfx=[("sting", .8)]),
   dict(dur=1.4, zoom=(400, 300, 2.1), shake=1, pose={"golu": {"expr": "shock", "fx": ["sweat"]}}, fx=[("burst", 850, 170, "नाम भी कॉपी!")], sfx=[("boing", 0), ("thud", .3)]),
   dict(who="golu", say="चाचा... वो... टिंकू मेरा बहुत अच्छा दोस्त है, इसलिए उसका नाम भी याद से लिख दिया!", pose={"golu": {"expr": "worry", "fx": ["sweat"]}}),
   dict(who="chacha", say="तो अब सज़ा भी याद से मिलेगी! सौ बार लिखो, मैं कॉपी नहीं करूँगा!", pose={"chacha": {"expr": "angry", "arms": (12, 140), "fx": ["anger"]}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, नकल से नंबर नहीं, मुसीबत मिलती है! ख़ुद पढ़ो, आगे बढ़ो! वीडियो पसंद आया तो लाइक करो!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

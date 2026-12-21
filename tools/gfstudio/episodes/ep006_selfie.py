SEED = 6; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "मौसी की पहली सेल्फ़ी 😂 गोलू ने बिगाड़ी फ़ोटो! | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 6"
DESC = "कमला मौसी को सेल्फ़ी का शौक़ चढ़ा! पर हर फ़ोटो में पीछे से गोलू का चेहरा। आख़िर में क्या हुआ?"
THUMB = {"text": "मौसी की सेल्फ़ी!", "sub": "पीछे कौन है?", "cast": [("mausi", 300, "happy", {"hold": "phone", "arms": (12, 130)}), ("golu", 980, "laugh", {})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 6: मौसी की सेल्फ़ी", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(560, 360, 1.2), cast={"mausi": (560, 610, 1, .95)}, beats=[
   dict(who="mausi", say="आज मैं भी सेल्फ़ी लूँगी, और फ़ैमिली ग्रुप में डालूँगी! सब जल जाएँगे!", pose={"mausi": {"expr": "happy", "hold": "phone", "arms": (12, 130), "fx": ["sparkle"]}}),
   dict(who="mausi", say="मुस्कुराओ, कमला! एक, दो, तीन... क्लिक!", pose={"mausi": {"expr": "laugh", "hold": "phone", "arms": (12, 130)}}, sfx=[("pop", .9)])]),
 dict(set=V, cam=(640, 360, 1.15), cast={"mausi": (560, 610, 1, .95), "golu": (780, 610, -1, .9)}, beats=[
   dict(dur=.9, move={"golu": (1400, 780, .5)}, pose={"golu": {"expr": "laugh"}}, sfx=[("whoosh", 0)]),
   dict(who="golu", say="मौसी, मैं भी! मैं भी!", pose={"golu": {"expr": "laugh", "arms": (40, 150)}, "mausi": {"hold": "phone", "arms": (12, 130)}}),
   dict(who="mausi", say="ये क्या? हर फ़ोटो में तेरा बड़ा सा चेहरा! मेरा तो सिर्फ़ कान दिख रहा है!", zoom=(560, 300, 1.9), shake=.6, pose={"mausi": {"expr": "angry", "hold": "phone", "arms": (12, 130), "fx": ["anger"]}}, sfx=[("thud", 0)]),
   dict(who="golu", say="मौसी, कैमरा भी जानता है, असली हीरो कौन है!", pose={"golu": {"expr": "laugh", "fx": ["sparkle"]}}, sfx=[("ding", 0)])]),
 dict(set=V, cam=(640, 380, 1.05), cast={"mausi": (420, 610, 1, .95), "golu": (640, 610, -1, .9), "tinku": (880, 610, -1, .9)}, beats=[
   dict(who="tinku", say="मौसी, मेरे पास आइडिया है! फ़ोन को ऊपर रखिए, और गोलू को नीचे बैठाइए।", pose={"tinku": {"expr": "happy", "fx": ["bulb"], "arms": (12, 150)}}, sfx=[("ding", 0)]),
   dict(who="mausi", say="अरे वाह! अब तीनों की फ़ोटो आएगी! बोलो... पनीर!", pose={"mausi": {"expr": "laugh", "hold": "phone", "arms": (12, 160)}, "golu": {"expr": "laugh"}, "tinku": {"expr": "laugh"}}),
   dict(dur=1.4, zoom=(640, 300, 1.6), fx=[("burst", 640, 170, "क्लिक!")], pose={"mausi": {"expr": "laugh"}, "golu": {"expr": "laugh"}, "tinku": {"expr": "laugh"}}, sfx=[("pop", 0), ("sting", .1)]),
   dict(who="narr", say="और उस दिन, फ़ैमिली ग्रुप में एक सौ आठ लाइक आए!", pose={"mausi": {"expr": "happy", "fx": ["sparkle"]}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, अकेले की सेल्फ़ी से अच्छी, सबके साथ वाली फ़ोटो! आप भी कमेंट में बताओ, आपकी फ़ेवरेट फ़ोटो किसके साथ है?", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

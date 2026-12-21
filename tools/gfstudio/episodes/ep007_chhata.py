SEED = 7; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "चाचा का छेद वाला छाता 😂 AC वाला जुगाड़! | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 7"
DESC = "जुगाड़ू चाचा ने छाते में छेद करके बना दिया ‘AC वाला छाता’! फिर बारिश आ गई... देखिए क्या हुआ।"
THUMB = {"text": "छेद वाला छाता!", "sub": "चाचा भीग गए!", "cast": [("chacha", 300, "laugh", {"hold": "umbrella", "arms": (12, 150)}), ("tinku", 980, "shock", {})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 7: चाचा का छाता", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"chacha": (640, 610, 1, .95), "golu": (380, 610, 1, .9), "tinku": (900, 610, -1, .9)}, beats=[
   dict(who="chacha", say="देखो बच्चो, मेरा नया जुगाड़! ए.सी. वाला छाता! इसमें छेद हैं, ताकि ठंडी हवा आए!", pose={"chacha": {"expr": "laugh", "hold": "umbrella", "arms": (12, 150), "fx": ["sparkle"]}}, sfx=[("ding", 0)]),
   dict(who="golu", say="वाह चाचा! धूप भी नहीं, गर्मी भी नहीं! मुझे भी चाहिए!", pose={"golu": {"expr": "happy"}}),
   dict(who="tinku", say="पर चाचा, अगर बारिश आ गई, तो?", pose={"tinku": {"expr": "worry"}}),
   dict(who="chacha", say="अरे बारिश? आज आसमान बिल्कुल साफ़ है। चाचा का जुगाड़ कभी फ़ेल नहीं होता!", pose={"chacha": {"expr": "happy", "hold": "umbrella", "arms": (12, 150)}})]),
 dict(set=V, cam=(640, 340, 1.0), cast={"chacha": (640, 610, 1, .95)}, beats=[
   dict(who="narr", say="और ठीक उसी समय... धड़ाम! ज़ोरदार बारिश!", shake=1.2, fx=[("burst", 640, 170, "धड़ाम!")], pose={"chacha": {"expr": "shock", "hold": "umbrella", "arms": (12, 150), "fx": ["sweat"]}}, sfx=[("thud", 0), ("sting", .1)]),
   dict(who="chacha", say="अरे! पानी छेदों से सीधा मेरे सिर पर! ये ए.सी. वाला नहीं, फ़व्वारे वाला छाता बन गया!", zoom=(640, 290, 1.9), pose={"chacha": {"expr": "shock", "hold": "umbrella", "arms": (12, 150), "fx": ["sweat", "steam"]}}, sfx=[("boing", .5)])]),
 dict(set=V, cam=(640, 380, 1.05), cast={"golu": (380, 610, 1, .9), "chacha": (640, 610, -1, .95), "tinku": (900, 610, -1, .9)}, beats=[
   dict(who="golu", say="चाचा, आप तो नहाकर आ गए! मुफ़्त का शावर!", pose={"golu": {"expr": "laugh"}, "chacha": {"expr": "sad", "hold": "umbrella", "arms": (12, 150)}}),
   dict(who="tinku", say="चाचा, अगला जुगाड़ मेरे साथ बनाना। पहले सोचेंगे, फिर छेद करेंगे!", pose={"tinku": {"expr": "laugh", "fx": ["bulb"]}}, sfx=[("ding", 0)]),
   dict(who="chacha", say="ठीक है, ठीक है! पर पहले कोई मुझे तौलिया दो!", pose={"chacha": {"expr": "laugh"}, "golu": {"expr": "laugh"}, "tinku": {"expr": "laugh"}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, जुगाड़ से पहले मौसम ज़रूर देख लो! वीडियो अच्छा लगा तो लाइक, शेयर और सब्सक्राइब करो!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

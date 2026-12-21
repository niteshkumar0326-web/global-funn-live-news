SEED = 2; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "जुगाड़ू चाचा का साइकिल पंखा 😂 गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 2"
DESC = "भयंकर गर्मी में जुगाड़ू चाचा ने बनाया साइकिल से चलने वाला पंखा! गोलू ने पैडल मारे, और फिर जो हुआ... मौसी के पापड़ उड़ गए!"
THUMB = {"text": "साइकिल वाला पंखा!", "sub": "मौसी के पापड़ उड़ गए!", "cast": [("chacha", 300, "laugh", {"arms": (20, 140)}), ("mausi", 980, "shock", {})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 2: चाचा का साइकिल पंखा", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 360, 1.15), cam2=(640, 360, 1.0), cast={"golu": (380, 610, 1, .9), "tinku": (620, 610, -1, .9)}, beats=[
   dict(who="narr", say="हँसीपुर में ऐसी गर्मी पड़ी, कि सूरज भी पसीना पोंछ रहा था!", sfx=[("ding", .2)], pose={"golu": {"expr": "sad", "fx": ["sweat"]}, "tinku": {"expr": "worry", "fx": ["sweat"]}}),
   dict(who="golu", say="टिंकू, मैं पिघल रहा हूँ! अगर मैं आइसक्रीम बन गया, तो मुझे खा मत लेना!", pose={"golu": {"expr": "sad", "fx": ["sweat"]}}),
   dict(who="tinku", say="बिजली भी तीन दिन से गायब है। अब तो कोई जुगाड़ ही बचाएगा।", pose={"tinku": {"expr": "worry"}})]),
 dict(set=V, cam=(700, 370, 1.1), cast={"chacha": (980, 610, -1, .95), "golu": (380, 610, 1, .9), "tinku": (600, 610, 1, .9)}, beats=[
   dict(dur=1.0, move={"chacha": (1500, 980, .8)}, sfx=[("slide", 0)]),
   dict(who="chacha", say="किसने कहा जुगाड़? जुगाड़ू चाचा हाज़िर है! मैंने बनाया है, साइकिल से चलने वाला पंखा!", pose={"chacha": {"expr": "laugh", "arms": (30, 150), "fx": ["sparkle"]}}, zoom=(980, 300, 1.6), sfx=[("ding", 0)]),
   dict(who="golu", say="वाह चाचा! तो चलाएगा कौन?", pose={"golu": {"expr": "happy"}}),
   dict(who="chacha", say="तू! जितनी ज़ोर से पैडल, उतनी ठंडी हवा!", pose={"chacha": {"expr": "happy", "arms": (12, 120)}, "golu": {"expr": "shock"}}, sfx=[("boing", .3)])]),
 dict(set=V, cam=(640, 380, 1.2), cast={"golu": (520, 610, 1, .95), "chacha": (820, 610, -1, .95)}, beats=[
   dict(who="golu", say="ठीक है! एक, दो, तीन... पूरी ताक़त!", pose={"golu": {"expr": "angry", "arms": (60, 60)}}),
   dict(dur=1.4, shake=1.2, fx=[("speed", 640, 380), ("smoke", 520, 560)], pose={"golu": {"expr": "angry", "walk": 1, "arms": (70, 70), "bob": 1}, "chacha": {"expr": "shock"}}, sfx=[("whoosh", 0), ("whoosh", .5)]),
   dict(who="chacha", say="धीरे गोलू, धीरे! इतनी हवा तो आँधी में भी नहीं आती!", pose={"chacha": {"expr": "shock", "fx": ["sweat"]}}, shake=.8, fx=[("dust", 900, 600)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={"mausi": (640, 610, 1, .95)}, beats=[
   dict(who="mausi", say="अरे! मेरे धूप में सूखते पापड़... सब उड़ गए! पूरा गाँव पापड़ों से भर गया!", shake=1, zoom=(640, 300, 1.8), pose={"mausi": {"expr": "shock"}}, fx=[("burst", 950, 180, "पापड़ गायब!")], sfx=[("sting", 0)]),
   dict(who="mausi", say="ये किसका जुगाड़ है? चाचा... गोलू...!", pose={"mausi": {"expr": "angry", "hold": "belan", "arms": (12, 120), "fx": ["steam", "anger"]}}, sfx=[("thud", .2)])]),
 dict(set=V, cam=(640, 380, 1.0), cast={"golu": (420, 610, 1, .9), "chacha": (640, 610, 1, .95), "tinku": (900, 610, -1, .9)}, beats=[
   dict(who="tinku", say="चाचा, पंखे ने गर्मी तो भगा दी, पर अब मौसी गर्म हैं!", pose={"tinku": {"expr": "laugh"}}),
   dict(who="chacha", say="कोई बात नहीं! मेरे पास नया जुगाड़ है, भागने वाली साइकिल!", pose={"chacha": {"expr": "laugh", "arms": (20, 150)}}),
   dict(dur=1.2, move={"golu": (420, 1500), "chacha": (640, 1600)}, fx=[("speed", 640, 380), ("dust", 500, 600)], pose={"tinku": {"expr": "laugh"}}, sfx=[("whoosh", 0), ("badum", .5)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, जुगाड़ अच्छा है, पर पहले सोचो, फिर चलाओ! वीडियो पसंद आया तो लाइक करो!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

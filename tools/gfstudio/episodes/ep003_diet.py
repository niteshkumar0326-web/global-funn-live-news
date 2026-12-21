SEED = 3; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "गोलू की डाइट 😂 लड्डू चोरी पकड़ी गई | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 3"
DESC = "मौसी ने गोलू को डाइट पर बिठा दिया! पर गोलू के पास है लड्डू छुपाने का ख़ुफ़िया प्लान। क्या टिंकू उसे बचा पाएगा?"
THUMB = {"text": "गोलू की डाइट!", "sub": "लड्डू कहाँ छुपाए?", "cast": [("golu", 300, "shock", {"hold": "laddoo", "arms": (12, 110)}), ("mausi", 980, "angry", {"arms": (12, 120)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 3: गोलू की डाइट", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"mausi": (420, 610, 1, .95), "golu": (820, 610, -1, .95)}, beats=[
   dict(who="mausi", say="गोलू! आज से तेरी डाइट शुरू। सुबह लौकी, दोपहर लौकी, रात को... लौकी का जूस!", pose={"mausi": {"expr": "angry", "arms": (12, 110)}}),
   dict(dur=1.2, zoom=(820, 300, 2.0), shake=.8, pose={"golu": {"expr": "shock", "fx": ["sweat"]}}, fx=[("burst", 400, 170, "लौकी?!")], sfx=[("sting", 0)]),
   dict(who="golu", say="मौसी, लौकी तो मुझे देखकर ही डर जाती है!", pose={"golu": {"expr": "sad"}})]),
 dict(set=V, cam=(600, 380, 1.15), cast={"golu": (470, 610, 1, .95), "tinku": (740, 610, -1, .95)}, beats=[
   dict(who="golu", say="टिंकू, मेरा ख़ुफ़िया प्लान सुन। मैंने लड्डू, किताब के अंदर छुपा दिए हैं!", pose={"golu": {"expr": "happy", "hold": "book", "arms": (12, 100), "fx": ["sparkle"]}}),
   dict(who="tinku", say="किताब में लड्डू? गोलू, किताब में ज्ञान होता है, घी नहीं!", pose={"tinku": {"expr": "laugh"}}),
   dict(who="golu", say="मौसी समझेंगी मैं पढ़ाई कर रहा हूँ। दोहरा फ़ायदा!", pose={"golu": {"expr": "laugh", "hold": "book", "arms": (12, 100)}}, sfx=[("ding", .3)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"golu": (720, 610, -1, .95), "mausi": (380, 610, 1, .95)}, beats=[
   dict(who="mausi", say="वाह! मेरा गोलू पढ़ रहा है? ज़रा मैं भी देखूँ, कौन सा चैप्टर है?", pose={"mausi": {"expr": "happy"}, "golu": {"hold": "book", "arms": (12, 100), "fx": ["sweat"], "expr": "worry"}}),
   dict(who="golu", say="जी... चैप्टर तीन... गोल-गोल चीज़ें!", pose={"golu": {"expr": "worry", "hold": "book", "arms": (12, 100), "fx": ["sweat"]}}),
   dict(dur=1.4, zoom=(720, 320, 1.9), shake=1, pose={"golu": {"expr": "shock", "hold": "laddoo", "arms": (12, 120)}, "mausi": {"expr": "shock"}}, fx=[("burst", 400, 170, "लड्डू!")], sfx=[("boing", 0), ("thud", .3)]),
   dict(who="mausi", say="ये गोल-गोल चीज़ें तो मेरे बेसन के लड्डू हैं! गोलू...!", pose={"mausi": {"expr": "angry", "hold": "belan", "arms": (12, 120), "fx": ["steam"]}})]),
 dict(set=V, cam=(640, 380, 1.0), cast={"golu": (300, 610, 1, .9), "mausi": (-200, 610, 1, .95), "tinku": (1000, 610, -1, .9)}, pose={"mausi": {"hold": "belan", "arms": (12, 120), "expr": "angry"}, "golu": {"expr": "shock"}}, beats=[
   dict(who="golu", say="मौसी, ये भी तो डाइट है! भागने वाली डाइट!", move={"golu": (300, 1500), "mausi": (-200, 1200)}, fx=[("speed", 640, 380), ("dust", 600, 600)], sfx=[("whoosh", 0), ("slide", .4)]),
   dict(who="tinku", say="हा हा! आज गोलू का वज़न ज़रूर कम होगा, भाग-भाग के!", pose={"tinku": {"expr": "laugh"}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, सेहत के लिए खेलो-कूदो, और लड्डू छुपाओ मत, बाँट के खाओ! लाइक और सब्सक्राइब करना मत भूलना!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

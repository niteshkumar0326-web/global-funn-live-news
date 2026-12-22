SEED = 8; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "गोलू का लड्डू बैंक 😂 ब्याज कौन खा गया? | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 8"
DESC = "गोलू ने खोला ‘लड्डू बैंक’! आज एक लड्डू जमा करो, कल ब्याज के साथ दो पाओ। पर अगले दिन किताब खोली तो लड्डू ग़ायब! आख़िर ब्याज खाया किसने?"
THUMB = {"text": "लड्डू बैंक!", "sub": "ब्याज कौन खा गया?", "cast": [("golu", 300, "shock", {"hold": "book", "arms": (12, 120)}), ("chacha", 980, "laugh", {"hold": "laddoo", "arms": (12, 140)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=Hm, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 8: गोलू का लड्डू बैंक", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"mausi": (420, 610, 1, .95), "golu": (700, 610, -1, .9), "tinku": (940, 610, -1, .9)}, beats=[
   dict(who="mausi", say="टिंकू के अच्छे नंबर आए हैं! सबको एक-एक लड्डू। और ख़बरदार, किसी ने दूसरा माँगा!", pose={"mausi": {"expr": "happy", "hold": "laddoo", "arms": (12, 110), "fx": ["sparkle"]}}, sfx=[("ding", 0)]),
   dict(who="golu", say="मौसी, मैं अपना लड्डू अभी नहीं खाऊँगा। मैं इसे बैंक में जमा करूँगा!", pose={"golu": {"expr": "happy", "hold": "laddoo", "arms": (12, 140), "fx": ["bulb"]}}),
   dict(who="tinku", say="बैंक? लड्डू का भी कोई बैंक होता है, गोलू?", pose={"tinku": {"expr": "shock"}})]),
 dict(set=Hm, cam=(560, 360, 1.25), cast={"golu": (560, 610, 1, .95)}, beats=[
   dict(who="golu", say="गोलू का लड्डू बैंक! आज एक लड्डू इस मोटी किताब में जमा, कल ब्याज के साथ, दो लड्डू! पैसा नहीं, मिठास बढ़ेगी!", pose={"golu": {"expr": "laugh", "hold": "book", "arms": (12, 120), "fx": ["sparkle"]}}, zoom=(560, 300, 1.6), sfx=[("pop", .3)]),
   dict(who="narr", say="और गोलू ने लड्डू को, अलमारी की सबसे मोटी किताब में, छिपा दिया।", pose={"golu": {"expr": "happy", "hold": "book", "arms": (12, 120)}}, sfx=[("slide", .4)])]),
 dict(set=Hm, cam=(640, 380, 1.15), cast={"chacha": (640, 610, 1, .95)}, beats=[
   dict(who="narr", say="उसी रात... जुगाड़ू चाचा को लगी भूख!", pose={"chacha": {"expr": "worry"}}, sfx=[("whoosh", 0)]),
   dict(who="chacha", say="अरे, ये किताब इतनी भारी क्यों है? और इसमें से लड्डू की ख़ुशबू? किताबें तो ज्ञान देती हैं, ये तो लड्डू दे रही है!", pose={"chacha": {"expr": "happy", "hold": "book", "arms": (12, 120), "fx": ["sparkle"]}}, zoom=(640, 300, 1.7)),
   dict(dur=1.2, shake=.5, fx=[("burst", 640, 180, "गप!")], pose={"chacha": {"expr": "laugh", "hold": "laddoo", "arms": (12, 140)}}, sfx=[("pop", 0), ("boing", .3)])]),
 dict(set=Hm, cam=(640, 380, 1.05), cast={"golu": (420, 610, 1, .95), "tinku": (680, 610, -1, .9), "chacha": (930, 610, -1, .95)}, beats=[
   dict(who="golu", say="चलो, अब ब्याज गिनते हैं! एक, दो... अरे! किताब तो ख़ाली है! मेरा मूल भी गया, और ब्याज भी!", shake=1.0, pose={"golu": {"expr": "shock", "hold": "book", "arms": (12, 120), "fx": ["sweat"]}}, fx=[("burst", 420, 170, "ख़ाली?!")], sfx=[("sting", 0), ("thud", .1)]),
   dict(who="tinku", say="और किताब पर, ये बूँदी के दाने किसके कुर्ते से गिर रहे हैं?", pose={"tinku": {"expr": "happy", "fx": ["bulb"], "arms": (12, 150)}, "chacha": {"expr": "worry", "fx": ["sweat"]}}, sfx=[("ding", 0)]),
   dict(who="chacha", say="अरे गोलू, बैंक में ब्याज तो बैंक मैनेजर ही लेता है! मैं ही तो मैनेजर था!", pose={"chacha": {"expr": "laugh"}, "golu": {"expr": "angry", "fx": ["anger"]}}, sfx=[("badum", .4)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"mausi": (380, 610, 1, .95), "golu": (640, 610, -1, .9), "chacha": (900, 610, -1, .95)}, beats=[
   dict(who="mausi", say="बस करो दोनों! लड्डू छिपाने से नहीं, बाँटने से बढ़ते हैं। ये लो, पूरी थाली, सब मिलकर खाओ!", pose={"mausi": {"expr": "laugh", "hold": "laddoo", "arms": (12, 110), "fx": ["sparkle"]}}, sfx=[("ding", 0)]),
   dict(who="golu", say="वाह मौसी! ये हुआ असली ब्याज! एक छिपाया, तो एक गया। सबके साथ खाया, तो थाली मिली!", pose={"golu": {"expr": "laugh"}, "chacha": {"expr": "laugh"}, "mausi": {"expr": "happy"}}, sfx=[("pop", .3)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, मीठी चीज़ बाँटने से, मिठास दोगुनी होती है! आपका फ़ेवरेट लड्डू कौन सा है? कमेंट में बताओ!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

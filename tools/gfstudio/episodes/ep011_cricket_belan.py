SEED = 11; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "गोलू का पहला क्रिकेट मैच! 🏏😂 बैट की जगह बेलन? | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 11"
DESC = "गाँव के मैच में गोलू को पहली बार खेलने का मौका मिला, पर बैट ही नहीं! जुगाड़ू चाचा ने थमा दिया 'जादुई बल्ला' — मौसी का बेलन! पहली गेंद पर गोलू आउट... पर फिर हुआ ऐसा कमाल कि पूरा गाँव बोला, बेलन वाली स्पिन! और उधर मौसी ढूँढ रही थीं, अपना बेलन।"
THUMB = {"text": "बैट नहीं, बेलन!", "sub": "गोलू का पहला मैच", "cast": [("golu", 320, "laugh", {"hold": "belan", "arms": (12, 160)}), ("mausi", 960, "angry", {"arms": (40, 150)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 370, 1.15), cast={"golu": (640, 610, 1, 1.0)}, beats=[
   dict(who="golu", say="आज मेरा पहला मैच है! पहली गेंद, और सीधा, छक्का! पूरा गाँव देखेगा!", shake=.6, fx=[("burst", 640, 170, "छक्का!")], pose={"golu": {"expr": "happy", "hold": "belan", "arms": (12, 165), "fx": ["sparkle"]}}, zoom=(640, 300, 1.5), sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 11: गोलू का पहला क्रिकेट मैच", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"tinku": (400, 610, 1, .9), "golu": (650, 610, 1, .95), "chacha": (920, 610, -1, 1.0)}, beats=[
   dict(who="tinku", say="गोलू, हमारी टीम में, एक खिलाड़ी कम है। आज, तू खेलेगा!", pose={"tinku": {"expr": "happy", "arms": (40, 140)}, "golu": {"expr": "shock"}}, sfx=[("ding", .2)]),
   dict(who="golu", say="मैं? सच में? पर मेरे पास तो, बैट ही नहीं है!", pose={"golu": {"expr": "worry", "arms": (40, 150), "fx": ["sweat"]}}),
   dict(who="chacha", say="चिंता मत कर! ये ले, मेरा जुगाड़, जादुई बल्ला! इसने चालीस साल, गोल-गोल रोटियाँ बेली हैं। इसमें, घुमाने की, ग़ज़ब ताक़त है!", pose={"chacha": {"expr": "laugh", "hold": "belan", "arms": (12, 150), "fx": ["bulb"]}}, zoom=(920, 300, 1.5), sfx=[("pop", .3), ("boing", 5.0)]),
   dict(who="tinku", say="चाचा, ये तो, मौसी का बेलन है!", pose={"tinku": {"expr": "shock", "arms": (40, 140)}, "chacha": {"expr": "happy"}}, sfx=[("badum", 1.5)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"mausi": (640, 610, 1, .95)}, beats=[
   dict(who="mausi", say="अरे! मेरा बेलन कहाँ गया? मेहमान आने वाले हैं, रोटियाँ कैसे बेलूँगी? कोई ले गया क्या?", pose={"mausi": {"expr": "angry", "arms": (40, 150), "fx": ["anger"]}}, zoom=(640, 300, 1.4), shake=.5, sfx=[("thud", 0)]),
   dict(who="mausi", say="ज़रूर, ये गोलू और चाचा की शरारत है! अभी मैदान चलती हूँ! आगे देखिए, मैदान में क्या हुआ!", pose={"mausi": {"expr": "angry", "arms": (12, 140)}}, sfx=[("whoosh", 2.6)])]),
 dict(set=V, cam=(640, 380, 1.15), cast={"golu": (520, 610, 1, .95), "chacha": (850, 610, -1, 1.0)}, beats=[
   dict(who="chacha", say="मैं हूँ, दूसरी टीम का गेंदबाज़! तैयार हो जा, गोलू! ये आई, तेज़ गेंद!", pose={"chacha": {"expr": "laugh", "arms": (12, 170)}, "golu": {"expr": "worry", "hold": "belan", "arms": (12, 160)}}, sfx=[("whoosh", 2.5)]),
   dict(dur=1.4, shake=.8, fx=[("burst", 520, 170, "आउट!"), ("dust", 520, 600)], pose={"golu": {"expr": "shock", "hold": "belan", "arms": (12, 120), "fx": ["sweat"]}, "chacha": {"expr": "laugh"}}, zoom=(520, 300, 1.6), sfx=[("thud", 0), ("boing", .3)]),
   dict(who="golu", say="पहली गेंद... और मैं आउट? बेलन घूमा, पर गेंद, कहाँ गई, पता ही नहीं चला!", pose={"golu": {"expr": "sad", "hold": "belan", "arms": (12, 110)}}),
   dict(who="chacha", say="हा हा! जादुई बल्ला, शायद, रोटी के लिए ही जादुई है!", pose={"chacha": {"expr": "laugh"}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 370, 1.05), cast={"tinku": (360, 610, 1, .9), "golu": (600, 610, 1, .95), "chacha": (900, 610, -1, 1.0)}, beats=[
   dict(who="tinku", say="उदास मत हो, गोलू! अब, तू गेंद डाल। और बल्लेबाज़ी, चाचा कर रहे हैं!", pose={"tinku": {"expr": "happy", "arms": (40, 140)}, "golu": {"expr": "worry"}}),
   dict(who="golu", say="ठीक है। मौसी की तरह, गोल-गोल घुमाकर, रोटी बेलने जैसी, धीमी गेंद! ले लो चाचा!", pose={"golu": {"expr": "happy", "arms": (12, 170), "fx": ["speed"]}}, sfx=[("whoosh", 3.0)]),
   dict(dur=1.4, shake=1.0, fx=[("burst", 900, 170, "बोल्ड!"), ("confetti", 0, 0)], pose={"chacha": {"expr": "shock", "fx": ["sweat"]}, "golu": {"expr": "laugh"}, "tinku": {"expr": "laugh"}}, zoom=(900, 300, 1.6), sfx=[("thud", 0), ("sting", .2)]),
   dict(who="chacha", say="ये क्या था? गेंद घूमी, मुड़ी, और सीधा विकेट! गोलू, तू तो, स्पिनर निकला!", pose={"chacha": {"expr": "shock", "arms": (40, 150)}, "golu": {"expr": "laugh", "fx": ["sparkle"]}}),
   dict(who="tinku", say="ये है, बेलन वाली स्पिन! गोलू, तू जीत गया!", pose={"tinku": {"expr": "laugh", "arms": (40, 160)}}, sfx=[("pop", .3)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"mausi": (330, 610, 1, .95), "golu": (580, 610, -1, .95), "chacha": (830, 610, -1, 1.0), "tinku": (1050, 610, -1, .9)}, beats=[
   dict(who="mausi", say="गोलू! मेरा बेलन, यहाँ? मेहमान, भूखे बैठे हैं!", pose={"mausi": {"expr": "angry", "arms": (40, 150), "fx": ["anger"]}, "golu": {"expr": "shock", "hold": "belan", "arms": (12, 140)}}, zoom=(330, 300, 1.5), shake=.6, sfx=[("sting", 0)]),
   dict(who="golu", say="सॉरी मौसी! बिना पूछे, आपकी चीज़ लेना, ग़लत था। ये लीजिए। पर आपके बेलन ने, आज मुझे, स्पिनर बना दिया!", pose={"golu": {"expr": "sad", "hold": "belan", "arms": (12, 120)}, "mausi": {"expr": "neutral"}}),
   dict(who="mausi", say="अच्छा? तो चलो, पहले रोटियाँ बेलने में मदद करो। फिर, मैं ख़ुद, तुम्हारे लिए, असली बैट और गेंद लाऊँगी!", pose={"mausi": {"expr": "laugh", "hold": "belan", "arms": (12, 120), "fx": ["sparkle"]}, "golu": {"expr": "laugh"}, "chacha": {"expr": "laugh"}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"golu": (640, 610, 1, 1.0)}, beats=[
   dict(who="golu", say="दोस्तो, एक बार आउट होने से, खेल ख़त्म नहीं होता! और किसी की चीज़, पूछकर ही लेना। आपका पसंदीदा खेल कौन सा है? कमेंट में बताओ!", pose={"golu": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: टिंकू का साइंस प्रोजेक्ट!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

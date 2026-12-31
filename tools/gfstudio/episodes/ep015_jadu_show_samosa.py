SEED = 15; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "गोलू का जादू शो और ग़ायब हुआ समोसा! 🎩😂 'गिली गिली छू' के बाद सच में ग़ायब, फिर खुला राज़ | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 15"
DESC = "गाँव में गोलू का पहला जादू शो! छाते के नीचे समोसा रखा, बोला 'गिली गिली छू' — और समोसा सच में ग़ायब! गोलू ख़ुद हैरान, चाचा बोले, गोलू ने ही खाया है। फिर टिंकू बना जासूस, किताब से सुराग़ ढूँढे, और खुला समोसे का असली राज़ — एक मज़ेदार ट्विस्ट के साथ। सीख: बिना सबूत किसी पर इल्ज़ाम मत लगाओ, और सच मान लेना सबसे बड़ा जादू है।\nसाफ़-सुथरी पारिवारिक कॉमेडी।"
THUMB = {"text": "समोसा ग़ायब!", "sub": "गोलू का जादू शो", "cast": [("golu", 320, "shock", {"hold": "umbrella", "arms": (40, 170), "fx": ["sparkle"]}), ("chacha", 960, "laugh", {"arms": (12, 150), "fx": ["sweat"]})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 370, 1.15), cast={"golu": (640, 610, 1, 1.0)}, beats=[
   dict(who="golu", say="देवियो और सज्जनो! गिली गिली छू! और, समोसा, ग़ायब! अरे, ये तो, सच में, ग़ायब हो गया! मैंने तो, अभी, कुछ किया ही नहीं!", shake=.6, fx=[("burst", 640, 170, "ग़ायब!")], pose={"golu": {"expr": "shock", "hold": "umbrella", "arms": (40, 170), "fx": ["sparkle"]}}, zoom=(640, 300, 1.5), sfx=[("sting", 0), ("boing", 5.5)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 15: गोलू का जादू शो, और ग़ायब हुआ समोसा", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"golu": (420, 610, 1, 1.0), "tinku": (700, 610, -1, 1.0), "mausi": (960, 610, -1, .95)}, beats=[
   dict(who="golu", say="आज, गाँव में, पहली बार, महान जादूगर, गोलू का, जादू शो! आज, मैं, एक समोसे को, छाते के नीचे, ग़ायब करूँगा!", pose={"golu": {"expr": "laugh", "hold": "umbrella", "arms": (40, 165), "fx": ["sparkle"]}}, sfx=[("pop", .3)]),
   dict(who="tinku", say="मुझे पता है, तुम, समोसा, चुपके से, जेब में डालोगे। मैंने, किताब में, पढ़ा है, जादू, ध्यान भटकाने का, खेल है!", pose={"tinku": {"expr": "happy", "hold": "book", "arms": (12, 140), "fx": ["bulb"]}, "golu": {"expr": "worry"}}),
   dict(who="mausi", say="ये लो, गरम-गरम समोसा। पर, गोलू, ये, आख़िरी समोसा है, शाम को, मेहमान आने वाले हैं। ग़ायब करना, खाना नहीं!", pose={"mausi": {"expr": "happy", "hold": "samosa_plate", "arms": (12, 150)}, "golu": {"expr": "happy"}}, zoom=(960, 300, 1.5))]),
 dict(set=V, cam=(640, 380, 1.1), cast={"golu": (380, 610, 1, 1.0), "chacha": (640, 610, -1, 1.0), "tinku": (900, 610, -1, 1.0)}, beats=[
   dict(who="chacha", say="मैं बनूँगा, जादूगर का, असिस्टेंट! लाओ, छाता, मैं पकड़ता हूँ। तुम, मंतर पढ़ो, गोलू!", pose={"chacha": {"expr": "laugh", "hold": "umbrella", "arms": (40, 160)}, "golu": {"expr": "happy"}}, sfx=[("ding", .3)]),
   dict(who="golu", say="तो, छाते के नीचे, रखा, समोसा। अब, एक, दो, तीन, गिली गिली छू!", pose={"golu": {"expr": "laugh", "arms": (40, 170), "fx": ["sparkle"]}}, shake=.5, sfx=[("whoosh", 3.0)]),
   dict(dur=1.4, shake=.8, fx=[("burst", 640, 170, "ग़ायब!"), ("confetti", 0, 0)], pose={"golu": {"expr": "shock", "arms": (40, 170)}, "tinku": {"expr": "shock"}, "chacha": {"expr": "happy"}}, zoom=(640, 300, 1.6), sfx=[("thud", 0), ("pop", .3)]),
   dict(who="chacha", say="वाह! वाह! क्या जादू है! पर, गोलू, सच बताओ, तुमने ही, खा लिया ना? मुँह, चल रहा है तुम्हारा!", pose={"chacha": {"expr": "laugh", "arms": (40, 150)}, "golu": {"expr": "sad", "fx": ["sweat"]}}),
   dict(who="golu", say="क़सम से, चाचा जी, मैंने नहीं खाया! मेरा जादू, इतना असली, कैसे हो गया? आगे देखिए, समोसा, गया कहाँ!", pose={"golu": {"expr": "worry", "arms": (12, 140), "fx": ["sweat"]}, "chacha": {"expr": "laugh"}}, zoom=(380, 300, 1.5), sfx=[("whoosh", 4.0)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"tinku": (400, 610, 1, 1.0), "golu": (660, 610, -1, 1.0), "chacha": (920, 610, -1, 1.0)}, beats=[
   dict(who="tinku", say="रुको! जासूस टिंकू, जाँच करेगा। सुराग़ नंबर एक, गोलू की जेब, ख़ाली है। सुराग़ नंबर दो, छाता, किसने पकड़ा था?", pose={"tinku": {"expr": "happy", "hold": "book", "arms": (40, 150), "fx": ["bulb"]}, "chacha": {"expr": "worry"}}, sfx=[("ding", .2)]),
   dict(who="tinku", say="और सुराग़ नंबर तीन! चाचा जी की, मूँछों पर, ये, सुनहरे, कुरकुरे, टुकड़े, क्या हैं?", pose={"tinku": {"expr": "laugh", "arms": (40, 165)}, "chacha": {"expr": "shock", "fx": ["sweat"]}, "golu": {"expr": "shock"}}, zoom=(920, 300, 1.6), shake=.5, sfx=[("boing", 3.5)]),
   dict(who="chacha", say="वो, वो तो, हवा में, उड़कर आ गए होंगे! अच्छा, ठीक है, मान गया। छाते के पीछे, ख़ुशबू आई, तो, मुझसे, रहा नहीं गया। असली जादूगर, मैं निकला!", pose={"chacha": {"expr": "laugh", "arms": (12, 150), "fx": ["sweat"]}, "golu": {"expr": "angry", "fx": ["steam"]}}, sfx=[("badum", 6.0)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"chacha": (360, 610, 1, 1.0), "mausi": (640, 610, -1, .95), "golu": (920, 610, -1, 1.0)}, beats=[
   dict(who="mausi", say="देखा, चाचा जी? आपने, बिना सबूत, गोलू पर, इल्ज़ाम लगा दिया। और ख़ुद ही, समोसा, खा गए!", pose={"mausi": {"expr": "angry", "arms": (40, 150)}, "chacha": {"expr": "sad"}}),
   dict(who="chacha", say="सॉरी, गोलू। सच, मान लेना ही, सबसे बड़ा जादू है। अब, सज़ा में, मेहमानों के लिए, समोसे, मैं, अपने पैसों से, लाऊँगा!", pose={"chacha": {"expr": "happy", "arms": (40, 140)}, "golu": {"expr": "happy"}}),
   dict(who="golu", say="और, अब, मेरा, असली जादू! किताब खोली, और, निकला, लड्डू! ये, मैंने, सुबह से, छुपाकर रखा था!", pose={"golu": {"expr": "laugh", "hold": "laddoo", "arms": (12, 160), "fx": ["sparkle"]}, "mausi": {"expr": "laugh"}, "chacha": {"expr": "shock"}}, fx=[("confetti", 0, 0)], sfx=[("pop", .3), ("badum", 4.5)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"golu": (520, 610, 1, 1.0), "tinku": (780, 610, -1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, जादू, सिर्फ़, हाथ की सफ़ाई, और, ध्यान भटकाने का, मज़ेदार खेल है, कोई, असली शक्ति नहीं। और किसी पर भी, बिना सबूत, इल्ज़ाम मत लगाओ। आपको, कौन-सा जादू आता है? कमेंट में बताओ!", pose={"tinku": {"expr": "happy", "arms": (40, 140)}, "golu": {"expr": "laugh"}}, zoom=(640, 330, 1.3)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: मौसी की साइकिल, और गोलू की पहली सवारी!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

SEED = 10; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "चाचा का मौसम-छाता! ☔😂 धूप में बारिश की भविष्यवाणी | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 10"
DESC = "जुगाड़ू चाचा ने बनाया 'मौसम-छाता' — फ़ोन बताएगा कब बारिश होगी! साफ़ आसमान, कड़ी धूप, फिर भी ठीक 4 बजे चाचा पर पानी गिरा। गोलू हार गया शर्त... पर टिंकू के हाथ लगा चाचा का फ़ोन, और खुल गया जुगाड़ का असली राज़!"
THUMB = {"text": "धूप में बारिश?!", "sub": "चाचा का मौसम-छाता", "cast": [("chacha", 320, "laugh", {"hold": "umbrella", "arms": (12, 150)}), ("golu", 960, "shock", {"arms": (40, 150)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 370, 1.15), cast={"chacha": (640, 610, 1, 1.0)}, beats=[
   dict(who="chacha", say="सुनो सुनो गाँव वालो! आज ठीक चार बजे, बारिश होगी! मेरा नया जुगाड़, कभी ग़लत नहीं होता!", shake=.6, fx=[("burst", 640, 170, "4 बजे!")], pose={"chacha": {"expr": "happy", "hold": "umbrella", "arms": (12, 150), "fx": ["sparkle"]}}, zoom=(640, 300, 1.5), sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 10: चाचा का मौसम-छाता", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=V, cam=(640, 370, 1.1), cast={"golu": (400, 610, 1, .95), "tinku": (660, 610, 1, .9), "chacha": (920, 610, -1, 1.0)}, beats=[
   dict(who="golu", say="चाचा, आसमान में एक भी बादल नहीं, और इतनी धूप! बारिश? हा हा हा!", pose={"golu": {"expr": "laugh", "arms": (40, 140)}, "chacha": {"expr": "angry"}}, sfx=[("boing", .3)]),
   dict(who="chacha", say="हँसो मत! ये है, मौसम-छाता। छाते में फ़ोन लगा है। जैसे ही बारिश आने वाली होगी, फ़ोन बजेगा, टिंग टिंग!", pose={"chacha": {"expr": "happy", "hold": "umbrella", "arms": (12, 150), "fx": ["bulb"]}}, sfx=[("ding", 3.0)]),
   dict(who="tinku", say="चाचा, मौसम तो मौसम विभाग बताता है। आपका छाता, कैसे बताएगा?", pose={"tinku": {"expr": "worry", "hold": "phone", "arms": (12, 140)}}),
   dict(who="chacha", say="तो लगाओ शर्त! बारिश नहीं हुई, तो मैं सबको समोसे खिलाऊँगा। और हुई, तो गोलू, पूरा आँगन झाड़ेगा!", pose={"chacha": {"expr": "laugh"}, "golu": {"expr": "happy"}}, zoom=(920, 300, 1.5), sfx=[("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"golu": (420, 610, 1, .95), "tinku": (680, 610, -1, .9), "mausi": (930, 610, -1, .95)}, beats=[
   dict(who="golu", say="मौसी, आज तो मुफ़्त के समोसे पक्के! चाचा का छाता, फ़ेल होने वाला है!", pose={"golu": {"expr": "laugh", "fx": ["sparkle"]}}),
   dict(who="mausi", say="अच्छा? मैं तो चार बजे, छत पर, तुलसी को पानी देने जाती हूँ। तुम लोग शर्त लगाओ, मुझे काम है।", pose={"mausi": {"expr": "neutral", "arms": (12, 110)}}),
   dict(who="tinku", say="तीन बजकर उनसठ मिनट! आसमान अब भी साफ़। आगे देखिए, चार बजे क्या हुआ!", pose={"tinku": {"expr": "shock", "hold": "phone", "arms": (12, 140)}}, sfx=[("slide", 0), ("whoosh", 2.4)])]),
 dict(set=V, cam=(640, 380, 1.15), cast={"chacha": (520, 610, 1, 1.0), "golu": (820, 610, -1, .95)}, beats=[
   dict(dur=1.0, pose={"chacha": {"expr": "neutral", "hold": "phone", "arms": (12, 140)}}, sfx=[("ding", 0), ("ding", .4)]),
   dict(who="chacha", say="टिंग टिंग! फ़ोन बजा! खोलो छाता!", pose={"chacha": {"expr": "happy", "hold": "umbrella", "arms": (12, 160)}}, sfx=[("pop", .4)]),
   dict(dur=1.4, shake=.8, fx=[("burst", 820, 170, "छपाक!"), ("dust", 820, 600)], pose={"golu": {"expr": "shock", "fx": ["sweat"]}, "chacha": {"expr": "laugh"}}, zoom=(820, 300, 1.6), sfx=[("thud", 0), ("boing", .3)]),
   dict(who="golu", say="अरे! मैं भीग गया! सच में बारिश? धूप में? चाचा... आप जीत गए?!", pose={"golu": {"expr": "sad", "fx": ["sweat"]}}),
   dict(who="chacha", say="देखा! चाचा का जुगाड़, कभी फ़ेल नहीं होता! चलो गोलू, झाड़ू उठाओ!", pose={"chacha": {"expr": "laugh", "hold": "umbrella", "arms": (12, 160), "fx": ["sparkle"]}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 370, 1.05), cast={"mausi": (330, 610, 1, .95), "tinku": (580, 610, 1, .9), "golu": (800, 610, -1, .95), "chacha": (1020, 610, -1, 1.0)}, beats=[
   dict(who="mausi", say="कौन सी बारिश? मैं तो छत से, तुलसी को पानी दे रही थी। गोलू, तू नीचे खड़ा था क्या?", pose={"mausi": {"expr": "shock", "arms": (40, 120)}, "golu": {"expr": "shock"}}, sfx=[("sting", 0)]),
   dict(who="tinku", say="और ये देखो, चाचा के फ़ोन में, मौसम का ऐप नहीं, अलार्म लगा है! लिखा है, चार बजे, मौसी पानी डालेंगी, छाता खोलो!", pose={"tinku": {"expr": "laugh", "hold": "phone", "arms": (12, 140)}, "chacha": {"expr": "shock", "fx": ["sweat"]}}, zoom=(1020, 300, 1.6), shake=1.0, fx=[("burst", 1020, 170, "पकड़े गए!")], sfx=[("thud", .1), ("badum", 6.0)]),
   dict(who="chacha", say="हे हे... वो... जुगाड़ तो, दिमाग़ का था ना! ठीक है, ठीक है, मैं हारा।", pose={"chacha": {"expr": "worry", "fx": ["sweat"]}, "golu": {"expr": "laugh"}})]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"chacha": (380, 610, 1, 1.0), "golu": (640, 610, -1, .95), "mausi": (900, 610, -1, .95)}, beats=[
   dict(who="chacha", say="सॉरी गोलू। चालाकी से जीती शर्त, असली जीत नहीं होती। ये लो, सबके लिए गरम-गरम समोसे, मेरी तरफ़ से!", pose={"chacha": {"expr": "happy", "hold": "samosa_plate", "arms": (12, 110), "fx": ["steam"]}, "golu": {"expr": "laugh"}}, sfx=[("pop", .3)]),
   dict(who="mausi", say="और अगली बार, शर्त लगाने से पहले, गोलू, छत की तरफ़ भी देख लेना!", pose={"mausi": {"expr": "laugh", "fx": ["sparkle"]}, "golu": {"expr": "laugh", "hold": "samosa", "arms": (12, 140)}, "chacha": {"expr": "laugh"}}, sfx=[("badum", .4)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, सच्चाई से हारना, चालाकी से जीतने से अच्छा है! आपने कभी, कोई मज़ेदार शर्त लगाई है? कमेंट में बताओ!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: गोलू का पहला क्रिकेट मैच!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

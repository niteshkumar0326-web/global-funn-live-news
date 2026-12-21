SEED = 5; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "चाचा के फ़ोन में भूत! 😂 गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 5"
DESC = "जुगाड़ू चाचा का नया स्मार्टफ़ोन अपने आप बोलने लगा! चाचा को लगा फ़ोन में भूत है। टिंकू ने खोला राज़।"
THUMB = {"text": "फ़ोन में भूत!", "sub": "चाचा डर गए!", "cast": [("chacha", 300, "shock", {"hold": "phone", "arms": (12, 110)}), ("golu", 980, "shock", {})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 5: फ़ोन में भूत", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"chacha": (640, 610, 1, .95)}, beats=[
   dict(who="narr", say="जुगाड़ू चाचा ने ज़िंदगी में पहली बार, नया स्मार्टफ़ोन ख़रीदा।", pose={"chacha": {"expr": "happy", "hold": "phone", "arms": (12, 110), "fx": ["sparkle"]}}, sfx=[("ding", .2)]),
   dict(who="chacha", say="वाह! कितना चमकदार है। अब इसमें बटन कहाँ है?", pose={"chacha": {"expr": "happy", "hold": "phone", "arms": (12, 110)}}),
   dict(who="narr", say="नमस्ते! मैं आपकी कैसे मदद कर सकती हूँ?", pose={"chacha": {"expr": "shock", "hold": "phone", "arms": (12, 110)}}, zoom=(640, 300, 2.0), shake=1, sfx=[("sting", 0)]),
   dict(dur=1.0, fx=[("burst", 950, 170, "भूत!")], shake=1.2, pose={"chacha": {"expr": "shock", "hold": "phone", "arms": (60, 150), "fx": ["sweat"]}}, sfx=[("boing", 0)])]),
 dict(set=V, cam=(640, 380, 1.05), cast={"golu": (380, 610, 1, .9), "tinku": (580, 610, 1, .9), "chacha": (1400, 610, -1, .95)}, beats=[
   dict(who="chacha", say="बचाओ! बचाओ! मेरे फ़ोन में भूतनी घुस गई है!", move={"chacha": (1400, 860, .9)}, pose={"chacha": {"expr": "shock", "hold": "phone", "arms": (60, 150)}}, fx=[("dust", 1000, 600)], sfx=[("whoosh", 0)]),
   dict(who="golu", say="भूत? मैं... मैं तो बिल्कुल नहीं डरता। टिंकू, तू आगे चल!", pose={"golu": {"expr": "shock", "fx": ["sweat"]}}),
   dict(who="tinku", say="चाचा, ज़रा फ़ोन दिखाइए। हम्म... ये भूत नहीं, वॉइस असिस्टेंट है!", pose={"tinku": {"expr": "happy", "fx": ["bulb"]}}, sfx=[("ding", 0)]),
   dict(who="chacha", say="वॉइस... क्या? ये कौन सी चुड़ैल है?", pose={"chacha": {"expr": "worry"}})]),
 dict(set=V, cam=(700, 360, 1.2), cast={"tinku": (560, 610, 1, .95), "chacha": (840, 610, -1, .95)}, beats=[
   dict(who="tinku", say="ये फ़ोन की मददगार है। इससे कुछ भी पूछो। बोलिए, आज मौसम कैसा है?", pose={"tinku": {"expr": "happy", "arms": (12, 120)}}),
   dict(who="narr", say="आज हँसीपुर में धूप है। और आपके पीछे कमला मौसी खड़ी हैं।", pose={"chacha": {"expr": "shock", "hold": "phone", "arms": (12, 110)}}, zoom=(840, 300, 1.8)),
   dict(dur=1.6, shake=1, fx=[("burst", 640, 170, "मौसी!")], pose={"chacha": {"expr": "shock", "fx": ["sweat"]}, "tinku": {"expr": "laugh"}}, sfx=[("sting", 0), ("badum", .6)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, नई चीज़ से डरो मत, सीखो! और भूत-वूत कुछ नहीं होता! लाइक और सब्सक्राइब करो!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगला एपिसोड जल्द ही", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

SEED = 9; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
TITLE = "समोसा चोर कौन? 😂 जासूस गोलू का केस! | गोलू टिंकू की धमाल | Hindi Cartoon Comedy | Episode 9"
DESC = "रोज़ रात मौसी के समोसे ग़ायब! जासूस गोलू ने केस हाथ में लिया और शक गया जुगाड़ू चाचा पर। पर टिंकू के फ़ोन के वीडियो ने खोला ऐसा राज़, कि सबकी हँसी छूट गई!"
THUMB = {"text": "समोसा चोर कौन?", "sub": "जासूस गोलू फँस गया!", "cast": [("golu", 300, "shock", {"hold": "samosa", "arms": (12, 140)}), ("tinku", 980, "laugh", {"hold": "phone", "arms": (12, 140)})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=Hm, cam=(640, 370, 1.15), cast={"mausi": (640, 610, 1, 1.0)}, beats=[
   dict(who="mausi", say="तीसरी रात! फिर से समोसे ग़ायब! आज चोर पकड़ा नहीं गया, तो बेलन बोलेगा!", shake=.8, fx=[("burst", 640, 170, "ग़ायब!")], pose={"mausi": {"expr": "angry", "hold": "belan", "arms": (12, 150), "fx": ["anger"]}}, zoom=(640, 300, 1.5), sfx=[("thud", 0), ("sting", .1)])]),
 dict(set=Hm, cam=(640, 360, 1.0), cast={}, beats=[dict(title="गोलू टिंकू की धमाल", sub="एपिसोड 9: समोसा चोर कौन?", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"golu": (420, 610, 1, .95), "tinku": (680, 610, -1, .9), "mausi": (930, 610, -1, .95)}, beats=[
   dict(who="golu", say="घबराओ मत मौसी! जासूस गोलू हाज़िर है। ये केस मैं, एक रात में सुलझा दूँगा!", pose={"golu": {"expr": "happy", "hold": "book", "arms": (12, 120), "fx": ["sparkle"]}}, sfx=[("ding", 0)]),
   dict(who="tinku", say="और मैं, अपने फ़ोन से, रात भर का वीडियो रिकॉर्ड करूँगा। सबूत पक्का!", pose={"tinku": {"expr": "happy", "hold": "phone", "arms": (12, 140), "fx": ["bulb"]}}),
   dict(who="mausi", say="ठीक है जासूस जी। ये लो, ताज़े समोसों की प्लेट। चोर को इसी से पकड़ना!", pose={"mausi": {"expr": "happy", "hold": "samosa_plate", "arms": (12, 110)}})]),
 dict(set=Hm, cam=(560, 360, 1.2), cast={"golu": (420, 610, 1, .95), "chacha": (800, 610, -1, .95)}, beats=[
   dict(who="golu", say="चाचा! आपकी मूँछों पर, ये चटनी किसकी लगी है? सच-सच बताइए!", pose={"golu": {"expr": "angry", "arms": (40, 150)}, "chacha": {"expr": "shock", "fx": ["sweat"]}}, zoom=(800, 300, 1.6), sfx=[("whoosh", 0)]),
   dict(who="chacha", say="अरे जासूस जी, ये तो पकौड़ी की चटनी है! मैं तो रात को, नौ बजे ही सो जाता हूँ!", pose={"chacha": {"expr": "worry", "fx": ["sweat"]}}),
   dict(who="golu", say="हम्म... शक की सुई, चाचा पर टिकी है! आज रात, सब साफ़ हो जाएगा।", pose={"golu": {"expr": "happy", "fx": ["bulb"]}}, sfx=[("ding", .3)])]),
 dict(set=Hm, cam=(640, 380, 1.15), cast={"golu": (640, 610, 1, .95)}, beats=[
   dict(who="narr", say="आधी रात... सब सो रहे थे। तभी, किसी के क़दमों की आहट हुई। आगे देखिए, असली चोर कौन निकला!", pose={"golu": {"expr": "neutral"}}, sfx=[("slide", 0), ("whoosh", 2.0)]),
   dict(dur=1.3, shake=.5, fx=[("burst", 640, 180, "गप!")], pose={"golu": {"expr": "happy", "hold": "samosa", "arms": (12, 140)}}, sfx=[("pop", 0), ("boing", .3)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"golu": (380, 610, 1, .9), "tinku": (640, 610, -1, .9), "chacha": (900, 610, -1, .95)}, beats=[
   dict(who="golu", say="सुबह हो गई! टिंकू, वीडियो चलाओ। अब चाचा पकड़े जाएँगे!", pose={"golu": {"expr": "laugh"}, "chacha": {"expr": "worry"}}, sfx=[("ding", 0)]),
   dict(who="tinku", say="ये देखो... आधी रात को, आँखें बंद, नींद में चलते हुए, समोसा खाने वाला... अरे! ये तो जासूस गोलू ख़ुद है!", pose={"tinku": {"expr": "shock", "hold": "phone", "arms": (12, 140)}, "golu": {"expr": "shock", "fx": ["sweat"]}}, zoom=(380, 300, 1.6), shake=1.0, fx=[("burst", 380, 170, "मैं?!")], sfx=[("sting", 0), ("thud", .1)]),
   dict(who="chacha", say="देखा! चटनी मेरी मूँछों पर थी, पर समोसे, जासूस जी के पेट में!", pose={"chacha": {"expr": "laugh"}, "golu": {"expr": "sad"}}, sfx=[("badum", .4)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"mausi": (380, 610, 1, .95), "golu": (640, 610, -1, .9), "chacha": (900, 610, -1, .95)}, beats=[
   dict(who="golu", say="सॉरी चाचा! मैंने बिना सबूत के, आप पर शक किया। और सॉरी मौसी, नींद वाले गोलू की तरफ़ से भी!", pose={"golu": {"expr": "sad", "arms": (40, 150)}, "chacha": {"expr": "happy"}}),
   dict(who="mausi", say="चलो, सज़ा ये है, कि आज समोसे, गोलू सबको परोसेगा। और रात को, अलमारी पर ताला!", pose={"mausi": {"expr": "laugh", "hold": "samosa_plate", "arms": (12, 110), "fx": ["sparkle"]}, "golu": {"expr": "laugh"}, "chacha": {"expr": "laugh"}}, sfx=[("pop", .3)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"tinku": (640, 610, 1, 1.0)}, beats=[
   dict(who="tinku", say="दोस्तो, किसी पर उँगली उठाने से पहले, सबूत देखो, और ख़ुद को भी देखो! आपने कभी नींद में कुछ अजीब किया है? कमेंट में बताओ!", pose={"tinku": {"expr": "laugh", "arms": (40, 140)}}, zoom=(640, 330, 1.4)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: चाचा का नया जुगाड़!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

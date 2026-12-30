SEED = 105; CHANNEL = "Global Comedy"; NARRATOR = "hf_alpha"; SHORT = (0, 55)
SERIES = "पप्पू पिंकी की नोक-झोंक"
TITLE = "रिमोट किसका? 📺😂 पप्पू का मैच vs पिंकी का सीरियल, और ग़ायब रिमोट का राज़! | पप्पू पिंकी की नोक-झोंक | Episode 5"
DESC = "रात आठ बजे, एक टीवी, दो प्रोग्राम! पप्पू को देखना है आख़िरी ओवर, पिंकी को अपने सीरियल का आख़िरी एपिसोड। रिमोट के लिए हुई मीठी नोक-झोंक, चाचा आए 'जज' बनकर, और फिर अचानक रिमोट ही ग़ायब! आख़िर किसके पास था रिमोट? एक प्यारा ट्विस्ट और 'रिमोट टाइम-टेबल' वाला हल!\nसाफ़-सुथरी पारिवारिक कॉमेडी।"
THUMB = {"text": "रिमोट मेरा है!", "sub": "मैच vs सीरियल", "cast": [("pappu", 320, "angry", {"hold": "phone", "arms": (12, 160)}), ("pinki", 960, "laugh", {"arms": (40, 160), "fx": ["sparkle"]})]}
V = "village"; Hm = "home"
SHOTS = [
 dict(set=Hm, cam=(640, 370, 1.15), cast={"pappu": (420, 610, 1, 1.0), "pinki": (860, 610, -1, .95)}, beats=[
   dict(who="pappu", say="आख़िरी ओवर, छह गेंद, बारह रन! पिंकी, रिमोट दो, बस, पाँच मिनट!", shake=.6, fx=[("burst", 640, 170, "रिमोट दो!")], pose={"pappu": {"expr": "shock", "arms": (40, 170), "fx": ["sweat"]}, "pinki": {"expr": "angry"}}, zoom=(640, 300, 1.4), sfx=[("sting", 0)]),
   dict(who="pinki", say="पाँच मिनट? मेरे सीरियल में, आज, पता चलेगा, कि, असली बहू कौन है! रिमोट, बिल्कुल नहीं!", pose={"pinki": {"expr": "angry", "arms": (40, 160), "fx": ["anger"]}}, sfx=[("badum", 5.0)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={}, beats=[dict(title="पप्पू पिंकी की नोक-झोंक", sub="एपिसोड 5: रिमोट किसका?", dur=3.2, sfx=[("sting", 0), ("pop", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"pappu": (420, 610, 1, 1.0), "pinki": (700, 610, -1, .95), "saasu": (960, 610, -1, .95)}, beats=[
   dict(who="pappu", say="माँ, आप ही बताइए! क्रिकेट, देश का खेल है। सीरियल तो, कल, दोबारा भी आएगा!", pose={"pappu": {"expr": "happy", "arms": (40, 160)}, "pinki": {"expr": "angry"}}),
   dict(who="pinki", say="और मैच की, झलकियाँ, आप, फ़ोन पर, सौ बार, देखते हो! माँ जी, आप, मेरी तरफ़ हैं ना?", pose={"pinki": {"expr": "laugh", "arms": (40, 150)}, "pappu": {"expr": "worry"}}),
   dict(who="saasu", say="मैं, किसी की तरफ़ नहीं। मुझे तो, आठ बजे, अपना, भजन वाला प्रोग्राम, देखना है!", pose={"saasu": {"expr": "laugh", "arms": (40, 140)}, "pappu": {"expr": "shock"}, "pinki": {"expr": "shock"}}, zoom=(960, 300, 1.5), sfx=[("boing", 3.5)])]),
 dict(set=Hm, cam=(640, 380, 1.1), cast={"chacha": (380, 610, 1, 1.0), "pappu": (640, 610, -1, 1.0), "pinki": (900, 610, -1, .95)}, beats=[
   dict(who="chacha", say="क्या शोर है, भाई? पूरे मोहल्ले को, सुनाई दे रहा है! चलो, मैं, जज बनता हूँ। फ़ैसला, सिक्का उछालकर!", pose={"chacha": {"expr": "happy", "arms": (40, 165), "fx": ["bulb"]}}, sfx=[("ding", .3)]),
   dict(who="pappu", say="हेड आया तो, मैच! टेल आया तो, फिर से, उछालेंगे!", pose={"pappu": {"expr": "laugh", "arms": (40, 160)}, "pinki": {"expr": "angry", "fx": ["steam"]}}, sfx=[("badum", 3.0)]),
   dict(who="pinki", say="वाह जी! ये तो, बेईमानी है! चलो, रिमोट, मेज़ पर रखो, फिर उछालो सिक्का।", pose={"pinki": {"expr": "laugh", "arms": (40, 150)}}),
   dict(dur=1.4, shake=.8, fx=[("burst", 640, 170, "रिमोट ग़ायब!")], pose={"pappu": {"expr": "shock", "arms": (40, 170)}, "pinki": {"expr": "shock"}, "chacha": {"expr": "shock"}}, zoom=(640, 300, 1.6), sfx=[("thud", 0), ("sting", .3)]),
   dict(who="chacha", say="अरे! रिमोट, गया कहाँ? आगे देखिए, रिमोट का, असली चोर, कौन निकला!", pose={"chacha": {"expr": "worry", "arms": (40, 150), "fx": ["sweat"]}}, sfx=[("whoosh", 2.5)])]),
 dict(set=Hm, cam=(640, 370, 1.05), cast={"pappu": (360, 610, 1, 1.0), "saasu": (640, 610, -1, .95), "pinki": (920, 610, -1, .95)}, beats=[
   dict(who="pinki", say="सोफ़े के नीचे नहीं, तकिये के पीछे नहीं, फ़्रिज में भी नहीं! पिछली बार, आप, फ़्रिज में, रख आए थे!", pose={"pinki": {"expr": "worry", "arms": (40, 150)}, "pappu": {"expr": "worry", "fx": ["sweat"]}}),
   dict(who="saasu", say="बच्चो, ज़रा, पप्पू की, पीछे वाली जेब, देखो। जिस पर, वो, आधे घंटे से, बैठा है!", pose={"saasu": {"expr": "laugh", "arms": (12, 140)}, "pappu": {"expr": "shock"}}, zoom=(360, 300, 1.5), sfx=[("boing", 4.0)]),
   dict(who="pappu", say="अरे! रिमोट, मेरी ही जेब में! मैं, ख़ुद से ही, लड़ रहा था!", pose={"pappu": {"expr": "laugh", "hold": "phone", "arms": (12, 160), "fx": ["sweat"]}, "pinki": {"expr": "laugh"}}, shake=.5, sfx=[("badum", 3.0)]),
   dict(who="saasu", say="और इतनी देर में, तुम दोनों, लड़ते रहे, और, मैच भी ख़त्म, सीरियल भी! मैंने तो, अपना भजन, फ़ोन पर, सुन लिया!", pose={"saasu": {"expr": "laugh", "hold": "phone", "arms": (12, 150), "fx": ["sparkle"]}, "pappu": {"expr": "shock"}, "pinki": {"expr": "shock"}}, sfx=[("ding", .2)])]),
 dict(set=Hm, cam=(640, 370, 1.1), cast={"pinki": (440, 610, 1, .95), "pappu": (780, 610, -1, 1.0)}, beats=[
   dict(who="pappu", say="सॉरी, पिंकी। मैच तो, हर हफ़्ते आता है, पर, तुम्हारा, ये आख़िरी एपिसोड था। कल, दोबारा, आएगा, तो, सबसे पहले, तुम्हारा सीरियल।", pose={"pappu": {"expr": "sad", "arms": (12, 120)}, "pinki": {"expr": "happy"}}),
   dict(who="pinki", say="और मैं भी, सॉरी। अगले मैच में, मैं, आपके साथ बैठकर, चौके पर, ताली बजाऊँगी। पर, एक शर्त, आज से, रिमोट का, टाइम-टेबल बनेगा!", pose={"pinki": {"expr": "laugh", "arms": (40, 150), "fx": ["bulb"]}, "pappu": {"expr": "laugh"}}),
   dict(who="pappu", say="मंज़ूर! सोमवार, तुम्हारा। मंगलवार, मेरा। और बुधवार, माँ का भजन, और सबके लिए, गरम समोसे!", pose={"pappu": {"expr": "happy", "hold": "samosa_plate", "arms": (12, 150)}, "pinki": {"expr": "laugh"}}, fx=[("confetti", 0, 0)], sfx=[("pop", .3)])]),
 dict(set=V, cam=(640, 360, 1.0), cast={"pappu": (520, 610, 1, 1.0), "pinki": (780, 610, -1, .95)}, beats=[
   dict(who="pinki", say="दोस्तो, छोटी बातों पर, लड़ने से, अच्छा है, बारी-बारी, सबकी पसंद का, ध्यान रखो। और हाँ, रिमोट ढूँढने से पहले, अपनी जेब देख लेना! आपके घर में, रिमोट, किसके पास रहता है? कमेंट में बताओ!", pose={"pinki": {"expr": "laugh", "arms": (40, 140)}, "pappu": {"expr": "happy"}}, zoom=(640, 330, 1.3)),
   dict(dur=3.0, title="लाइक करो, सब्सक्राइब करो!", sub="अगले एपिसोड में: पप्पू पिंकी की पहली रसोई प्रतियोगिता!", fx=[("confetti", 0, 0)], sfx=[("sting", 0), ("pop", .3)])]),
]

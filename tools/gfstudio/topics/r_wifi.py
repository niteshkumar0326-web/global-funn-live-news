OUTNAME = "gf_reel_wifi"; VOICE = "hf_alpha"; SPEED = 1.12; VERT = True
S = [
 ('फ़्री Wi-Fi पर बैंक ऐप खोला? रुको!', 'hook', {'kicker': 'Free Wi-Fi', 'head': 'बैंकिंग मत करो', 'stamp': 'STOP'}),
 ('पैसे और पासवर्ड वाला काम, सिर्फ़ मोबाइल डेटा या घर के Wi-Fi पर।', 'notes', {'head': 'नियम', 'items': ['बैंकिंग: मोबाइल डेटा', 'Auto-connect बंद']}),
 ('पूरे पाँच नियम चैनल पर। ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'पूरे 5 नियम चैनल पर!'}),
]

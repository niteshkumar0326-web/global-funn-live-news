OUTNAME = "gf_reel_findmydevice"; VOICE = "hm_omega"; SPEED = 1.12; VERT = True
S = [
 ('फ़ोन खो गया? Google Find My Device से ढूँढो।', 'hook', {'kicker': 'टिप', 'head': 'खोया फ़ोन ढूँढो', 'stamp': 'TIP'}),
 ('मैप पर लोकेशन, रिंग, लॉक, और डेटा मिटाना।', 'facts', {'head': 'क्या कर सकते हैं', 'items': ['लोकेशन', 'रिंग', 'लॉक']}),
 ('आज ही सेटिंग चालू करो।', 'notes', {'head': 'अभी करो', 'items': ['Settings > Google', 'Find My Device: ON']}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'घर वालों का फ़ोन भी जाँचो!'}),
]

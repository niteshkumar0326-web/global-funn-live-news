OUTNAME = "gf_reel_lockscreen"; VOICE = "hm_psi"; SPEED = 1.12; VERT = True
S = [
 ('लॉक फ़ोन पर भी OTP दिख रहा है? ये बदलो!', 'hook', {'kicker': 'ध्यान दें', 'head': 'OTP छुपाओ', 'stamp': 'TIP'}),
 ('सेटिंग्स, नोटिफ़िकेशन, लॉक स्क्रीन, संवेदनशील कंटेंट छुपाओ।', 'steps', {'head': 'ऐसे करो', 'start': 1, 'items': ['Notifications', 'Lock screen', 'Hide content']}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'अभी बदलो!'}),
]

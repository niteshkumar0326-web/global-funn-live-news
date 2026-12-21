OUTNAME = "gf_reel_aadhaarlock"; VOICE = "hm_psi"; SPEED = 1.12; VERT = True
S = [
 ('अंगूठे से पैसे निकलने वाली ठगी? आधार बायोमेट्रिक लॉक करो।', 'hook', {'kicker': 'Aadhaar', 'head': 'Biometric Lock करो', 'stamp': 'LOCK'}),
 ('myAadhaar या mAadhaar ऐप में, आधार नंबर और OTP से लॉगिन, फिर लॉक बायोमेट्रिक्स।', 'steps', {'head': 'ऐसे', 'start': 1, 'items': ['myAadhaar / mAadhaar', 'OTP से लॉगिन', 'Lock Biometrics']}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'आज ही लॉक करो!'}),
]

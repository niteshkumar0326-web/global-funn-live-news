OUTNAME = "gf_reel_apkfile"; VOICE = "hf_alpha"; SPEED = 1.12; VERT = True
S = [
 ('शादी का कार्ड, पर फ़ाइल के आगे dot apk? मत खोलो!', 'hook', {'kicker': 'रुको!', 'head': '.apk = खतरा', 'stamp': 'STOP'}),
 ('APK एक ऐप है, ये आपके OTP पढ़ सकता है।', 'notes', {'head': 'नियम', 'items': ['APK इंस्टॉल नहीं', 'ऐप सिर्फ़ Play Store से']}),
 ('फ़ैमिली ग्रुप में भेजो।', 'outro', {'q': 'सबको बताओ!'}),
]

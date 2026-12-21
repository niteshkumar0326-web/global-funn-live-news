OUTNAME = "gf_reel_customercare"; VOICE = "hm_omega"; SPEED = 1.12; VERT = True
S = [
 ('कस्टमर केयर नंबर इंटरनेट से ढूँढा? रुको!', 'hook', {'kicker': 'रुको!', 'head': 'नंबर नकली हो सकता है', 'stamp': 'FAKE'}),
 ('नंबर सिर्फ़ ऑफ़िशियल ऐप या वेबसाइट से लो।', 'notes', {'head': 'नियम', 'items': ['ऐप में Help/Support', 'PIN, OTP कभी नहीं']}),
 ('रिफ़ंड में PIN नहीं लगता।', 'stat', {'big': 'No PIN', 'head': 'रिफ़ंड के लिए', 'sub': 'PIN कभी नहीं'}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'सबको बताओ!'}),
]

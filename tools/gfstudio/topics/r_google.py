OUTNAME = "gf_reel_google"; VOICE = "hm_psi"; SPEED = 1.12; VERT = True; THEME = "dark"; ACC = (66, 133, 244); NRULES = 3
S = [
 ("Google अकाउंट हैक हुआ, तो सब गया। ये तीन चीज़ें अभी कीजिए।", "hook", {"kick": "सावधान!", "head": "Google अकाउंट\nबचाओ!", "screen": "code", "app": "Google"}),
 ("पहला, 2-Step Verification ऑन।", "tip", {"n": 1, "head": "2-Step ON", "sub": "Google Account > Security", "screen": "twostep", "verdict": "safe"}),
 ("दूसरा, अनजान डिवाइस से साइन आउट।", "tip", {"n": 2, "head": "अनजान डिवाइस हटाएं", "sub": "Your devices", "screen": "linked", "verdict": "safe"}),
 ("तीसरा, कोड किसी को नहीं।", "tip", {"n": 3, "head": "कोड किसी को नहीं", "sub": "फ़ोन पर माँगे = धोखा", "screen": "code", "app": "Google", "verdict": "scam"}),
 ("ग्लोबल फ़न को सब्सक्राइब कीजिए।", "outro", {"q": "आज ही करें!"}),
]

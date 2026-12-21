OUTNAME = "gf_reel_wastorage"; VOICE = "hm_psi"; SPEED = 1.12; VERT = True
S = [
 ('फ़ोन की मेमोरी फ़ुल? WhatsApp साफ़ करो।', 'hook', {'kicker': 'टिप', 'head': 'WhatsApp स्टोरेज', 'stamp': 'CLEAN'}),
 ('सेटिंग्स, स्टोरेज एंड डेटा, मैनेज स्टोरेज।', 'steps', {'head': 'रास्ता', 'start': 1, 'items': ['Settings', 'Storage and data', 'Manage storage']}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'अभी साफ़ करो!'}),
]

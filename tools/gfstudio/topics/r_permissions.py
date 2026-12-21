OUTNAME = "gf_reel_permissions"; VOICE = "hm_omega"; SPEED = 1.12; VERT = True
S = [
 ('कौन सा ऐप आपकी लोकेशन और SMS देख रहा है? अभी चेक करो।', 'hook', {'kicker': 'Privacy', 'head': 'ऐप परमिशन चेक करो', 'stamp': 'CHECK'}),
 ('सेटिंग्स, प्राइवेसी, परमिशन मैनेजर। बेकार परमिशन पर डोंट अलाउ।', 'steps', {'head': 'ऐसे', 'start': 1, 'items': ['Settings > Privacy', 'Permission manager', "Don't allow"]}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'आज ही चेक करो!'}),
]

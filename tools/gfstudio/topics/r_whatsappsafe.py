OUTNAME = "gf_reel_whatsappsafe"; VOICE = "hf_alpha"; SPEED = 1.12; VERT = True
S = [
 ('WhatsApp पर कोड माँगा? मत भेजो, अकाउंट चला जाएगा!', 'hook', {'kicker': 'रुको!', 'head': 'कोड मत भेजो', 'stamp': 'STOP'}),
 ('सेटिंग्स, अकाउंट, टू-स्टेप वेरिफ़िकेशन, ऑन करो।', 'notes', {'head': 'आज ही करो', 'items': ['Two-step: ON', 'Linked devices जाँचो']}),
 ('पूरी 5 सेटिंग्स चैनल पर।', 'outro', {'q': 'अभी ऑन करो!'}),
]

OUTNAME = "gf_reel_backup"; VOICE = "hm_omega"; SPEED = 1.12; VERT = True
S = [
 ('फ़ोन खराब हुआ तो फ़ोटो भी जाएँगी? बैकअप ऑन करो!', 'hook', {'kicker': 'ज़रूरी', 'head': 'बैकअप ON करो', 'stamp': 'BACKUP'}),
 ('फ़ोटो, कॉन्टैक्ट, और WhatsApp चैट, तीनों का बैकअप।', 'steps', {'head': '3 बैकअप', 'start': 1, 'items': ['Google Photos', 'Contacts', 'WhatsApp chat']}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'अभी चालू करो!'}),
]

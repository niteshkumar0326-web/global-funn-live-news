OUTNAME = "gf_reel_lostphone"; VOICE = "hf_beta"; SPEED = 1.12; VERT = True
S = [
 ('फ़ोन चोरी हो गया? ये तीन काम तुरंत।', 'hook', {'kicker': 'फ़ोन चोरी?', 'head': '3 काम तुरंत', 'stamp': 'FAST'}),
 ('SIM बंद, पुलिस शिकायत, और Sanchar Saathi पर फ़ोन ब्लॉक।', 'steps', {'head': 'तुरंत करो', 'start': 1, 'items': ['SIM बंद', 'पुलिस शिकायत', 'Sanchar Saathi ब्लॉक']}),
 ('वीडियो सेव करो, ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'सेव कर लो!'}),
]

OUTNAME = "gf_reel_aiprivacy"; VOICE = "hm_omega"; SPEED = 1.12; VERT = True
S = [
 ('AI को आधार और बैंक नंबर बताया? रुको!', 'hook', {'kicker': 'रुको!', 'head': 'AI को ये मत बताओ', 'stamp': 'STOP'}),
 ('आधार, बैंक, पासवर्ड, OTP, कभी नहीं।', 'facts', {'head': 'कभी नहीं', 'items': ['आधार / PAN', 'बैंक डिटेल', 'पासवर्ड / OTP']}),
 ('नंबर की जगह XXXX लिखकर पूछो।', 'outro', {'q': 'दोस्तों को बताओ!'}),
]

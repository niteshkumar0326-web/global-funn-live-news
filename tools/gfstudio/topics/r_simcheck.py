OUTNAME = "gf_reel_simcheck"; VOICE = "hf_beta"; SPEED = 1.12; VERT = True
S = [
 ('आपके नाम पर कितने SIM चल रहे हैं? अभी चेक करो।', 'hook', {'kicker': 'SIM Check', 'head': 'आपके नाम पर कितने?', 'stamp': 'CHECK'}),
 ('sancharsaathi.gov.in पर, नो मोबाइल कनेक्शन्स, नंबर और OTP डालो। अनजान नंबर की रिपोर्ट करो।', 'steps', {'head': 'ऐसे', 'start': 1, 'items': ['Sanchar Saathi', 'नंबर + OTP', 'अनजान नंबर: रिपोर्ट']}),
 ('ग्लोबल फ़न को सब्सक्राइब करो।', 'outro', {'q': 'आज ही चेक करो!'}),
]

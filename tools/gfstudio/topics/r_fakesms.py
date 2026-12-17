OUTNAME = "gf_reel_fakesms"; VOICE = "hf_alpha"; SPEED = 1.12; VERT = True; ACC = (234, 88, 12); NRULES = 3
BILL = {"from": "VM-EBILL", "msg": "आज रात 9 बजे बिजली कट जाएगी। तुरंत कॉल/क्लिक करें", "link": "bit.ly/ebill-upd8"}
S = [
 ("आज रात बिजली कट जाएगी, ये SMS आया? रुकिए।", "hook", dict(BILL, kick="सावधान!", head="फ़र्ज़ी SMS!", screen="sms")),
 ("ऐसे लिंक पर न क्लिक कीजिए, न उस नंबर पर कॉल।", "tip", dict(BILL, n=1, head="लिंक / कॉल नहीं", sub="बिल सिर्फ़ असली ऐप पर देखें", screen="sms", verdict="scam")),
 ("संचार साथी पर चक्षु में रिपोर्ट कीजिए।", "tip", {"n": 2, "head": "Chakshu पर रिपोर्ट", "sub": "sancharsaathi.gov.in", "screen": "report", "verdict": "safe"}),
 ("पैसा कटे तो, तुरंत एक नौ तीन शून्य।", "sos", {"n": 3, "lab": "धोखा हो गया?", "head": "पैसा कटा? 1930", "sub": "cybercrime.gov.in"}),
 ("परिवार को भेजिए, और ग्लोबल फ़न को सब्सक्राइब कीजिए।", "outro", {"q": "परिवार को भेजें!"}),
]

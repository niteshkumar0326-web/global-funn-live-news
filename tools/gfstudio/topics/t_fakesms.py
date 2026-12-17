OUTNAME = "gf_fake_sms_scam"; VOICE = "hf_alpha"; SPEED = 1.05; ACC = (234, 88, 12); NRULES = 5; TITLE_N = 5
META = {"id": "fakesms", "topic": "Fake SMS scam: bijli bill, KYC, parcel",
 "title": "बिजली कट, KYC अपडेट, पार्सल रुका? ऐसे फ़र्ज़ी SMS से कैसे बचें | Fake SMS Scam Hindi",
 "desc": "\"आज रात बिजली कट जाएगी\", \"KYC अपडेट करें\", \"आपका पार्सल रुका है\" — ऐसे SMS में लिंक भेजकर ठगी होती है। इस वीडियो में 5 नियम हैं, और धोखा होने पर क्या करें (1930, cybercrime.gov.in, Sanchar Saathi Chakshu)।\nयह वीडियो AI आवाज़ से बनाया गया है।\n#FakeSMS #CyberSafety #OnlineSuraksha #GlobalFunn",
 "tags": "fake sms scam, bijli bill sms fraud, kyc update sms fraud, parcel scam sms, sms link fraud, chakshu report, cyber fraud 1930, online suraksha, GLOBAL FUNN",
 "short_title": "\"आज रात बिजली कट जाएगी\" SMS आया? ❌ #Shorts",
 "short_desc": "ऐसे SMS के लिंक पर क्लिक न करें, कॉल न करें। रिपोर्ट करें: Sanchar Saathi पर Chakshu। धोखा हो तो 1930।\nयह वीडियो AI आवाज़ से बनाया गया है।\n#FakeSMS #Shorts",
 "engine": "phone_ui", "reel": "r_fakesms", "reel_engine": "phone_ui",
 "thumb": {"l1": "फ़र्ज़ी SMS", "l2": "बिजली, KYC, पार्सल", "box": "लिंक मत खोलो", "screen": "sms", "stamp": "धोखा!", "theme": "light", "col": [234, 88, 12]}}
BILL = {"from": "VM-EBILL", "msg": "प्रिय ग्राहक, आपका बिजली बिल अपडेट नहीं है। आज रात 9 बजे बिजली कट जाएगी। तुरंत कॉल/क्लिक करें", "link": "bit.ly/ebill-upd8"}
S = [
 ("आज रात नौ बजे आपकी बिजली कट जाएगी, तुरंत इस लिंक पर क्लिक कीजिए। ऐसा SMS आया है? रुकिए। ये ठगी का सबसे आम तरीका है। आज पाँच नियम, जो आपका पैसा बचाएंगे।",
  "hook", dict(BILL, kick="सावधान!", head="फ़र्ज़ी SMS से\nकैसे बचें?", screen="sms")),
 ("फ़र्ज़ी SMS, पाँच नियम।", "title", {"t1": "FAKE SMS", "t2": "5 नियम, पैसा बचाएं"}),
 ("नियम एक। बिजली कटने की धमकी वाला SMS, किसी निजी मोबाइल नंबर या अनजान लिंक के साथ आए, तो उस पर न क्लिक कीजिए, न कॉल। बिल की जानकारी सिर्फ़ अपनी बिजली कंपनी के असली ऐप या वेबसाइट पर देखिए।",
  "tip", dict(BILL, n=1, head="बिजली कट वाला SMS", sub="लिंक / नंबर पर क्लिक नहीं", screen="sms", verdict="scam")),
 ("नियम दो। KYC अपडेट वाला लिंक। बैंक SMS के लिंक से आपकी KYC अपडेट नहीं करवाता। KYC के लिए बैंक की ब्रांच, या बैंक का असली ऐप ही इस्तेमाल कीजिए।",
  "tip", {"n": 2, "head": "KYC अपडेट वाला लिंक", "sub": "बैंक SMS लिंक से KYC नहीं करवाता", "screen": "sms", "verdict": "scam", "from": "AD-BANKKYC", "msg": "आपका बैंक खाता आज बंद हो जाएगा। KYC अपडेट करें", "link": "kyc-update-now.in"}),
 ("नियम तीन। आपका पार्सल रुका है, पता अपडेट कीजिए, छोटी सी फ़ीस दीजिए। ऐसे लिंक पर कार्ड या UPI डिटेल डालते ही पैसा जा सकता है।",
  "tip", {"n": 3, "head": "पार्सल रुका है?", "sub": "छोटी फ़ीस वाला लिंक = धोखा", "screen": "sms", "verdict": "scam", "from": "JX-PARCEL", "msg": "आपका पार्सल पता गलत होने से रुका है। ₹25 देकर पता अपडेट करें", "link": "parcel-redeliver.co"}),
 ("नियम चार। SMS के बाद कोई कॉल करके OTP या स्क्रीन शेयर ऐप डाउनलोड करने को कहे, तो तुरंत फ़ोन काट दीजिए।",
  "tip", {"n": 4, "head": "फिर कॉल आए तो?", "sub": "OTP या स्क्रीन शेयर = फ़ोन काटें", "screen": "otp", "verdict": "scam"}),
 ("नियम पाँच। ऐसे SMS और कॉल की रिपोर्ट कीजिए। संचार साथी पोर्टल पर, चक्षु में शिकायत कर सकते हैं।",
  "tip", {"n": 5, "head": "रिपोर्ट करें", "sub": "sancharsaathi.gov.in पर Chakshu", "path": "Sanchar Saathi > Chakshu", "screen": "report", "verdict": "safe"}),
 ("और अगर पैसा कट गया, तो तुरंत एक नौ तीन शून्य पर कॉल कीजिए, या साइबर क्राइम डॉट गॉव डॉट इन पर शिकायत कीजिए, और अपने बैंक को भी बताइए।",
  "sos", {"n": 5, "lab": "धोखा हो गया?", "head": "पैसा कटा? तुरंत 1930", "sub": "cybercrime.gov.in • बैंक को भी बताएं"}),
 ("ये वीडियो अपने परिवार के व्हाट्सऐप ग्रुप में ज़रूर भेजिए। और ग्लोबल फ़न को सब्सक्राइब कीजिए।", "outro", {"q": "फ़ैमिली ग्रुप में ज़रूर भेजें!"}),
]

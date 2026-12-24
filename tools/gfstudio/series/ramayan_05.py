SERIES = "रामायण • आओ समझें जूली के साथ"; CHANNEL = "Julie Bhakti Sagar"; SEED = 15
TITLE = "रामायण अध्याय 5: गंगा पार, चित्रकूट, राजा दशरथ का स्वर्गवास और भरत का दुख | आओ समझें जूली के साथ"
DESC = ("रामायण के पाँचवें अध्याय में: निषादराज गुह की सेवा, सुमंत्र की विदा, गंगा पार, प्रयाग में भरद्वाज मुनि का आश्रम, यमुना पार कर चित्रकूट, "
        "लक्ष्मण की बनाई पर्णकुटी, राजा दशरथ को पुराने शाप की याद, उनका स्वर्गवास, और ननिहाल से लौटे भरत का अपार दुख।\n"
        "वाल्मीकि रामायण के अयोध्याकाण्ड पर आधारित सरल कथा।\nचित्र AI से बनाए गए हैं।\n#Ramayan #RamKatha #JaiShriRam #Chitrakoot")
TAGS = ["ramayan", "ramayan adhyay 5", "ram katha", "chitrakoot", "bharadwaj ashram", "dasharath maran", "bharat ka dukh", "ayodhya kand", "nishadraj guh", "jai shri ram", "hindi katha"]
SHORT_HEAD = "रामायण अध्याय 5"; SHORT_TITLE = "राजा दशरथ को कौन सा शाप याद आया? 🙏 रामायण अध्याय 5 #Shorts"
THUMB = {"text": "भरत लौटे, पर अयोध्या सूनी!", "sub": "रामायण अध्याय 5", "set": "palace_night", "symbol": "diya",
         "art": "a young prince kneeling in grief before an empty golden throne in a dim palace hall, single lamp, rose petals on the floor"}
ART_STYLE = 'photorealistic cinematic film still, epic wide composition, volumetric god rays, rich warm colour grade, ultra detailed, 35mm, no text, no watermark'
SCENES = [
 dict(art='An old king lying on a royal bed at night, eyes full of tears, remembering a distant forest pond, a single oil lamp, deep shadows', set="palace_night", symbol="diya", zoom=(1.2, 1.45),
      say="अयोध्या के महल में, आधी रात को, राजा दशरथ को, बरसों पुराना एक शाप याद आया। और उसी रात, सब बदल गया।", sfx=[("thud", 0), ("whoosh", .4)]),
 dict(kind="title", set="river", title="रामायण अध्याय 5", sub="गंगा पार • चित्रकूट • भरत का दुख", dur=4.2, sfx=[("sting", 0)]),
 dict(art='Evening by the river Ganga under a giant tree, a tribal king of boatmen offering fruits on leaf plates to three exiles in bark-cloth, fire glow', set="river_dusk",
      say="जय श्री राम! पिछले अध्याय में, राम, सीता और लक्ष्मण, गंगा किनारे शृंगवेरपुर पहुँचे थे। निषादराज गुह ने, फल-फूल लेकर, प्रेम से सेवा की। राम ने, गुह को गले लगाया। एक राजकुमार, और वन के राजा की, ये दोस्ती, रामायण की सबसे सुंदर दोस्तियों में से एक है।", figures=[("prince", 520, 640, 1.1, 1), ("king", 880, 640, .95, -1)]),
 dict(art='Night by the river, Lakshmana standing guard with a bow beside a sleeping couple on a grass bed, the boatman king sitting with him, moonlight', set="night", zoom=(1.0, 1.25),
      say="रात को राम और सीता, घास के बिछौने पर सोए। लक्ष्मण जागकर पहरा देते रहे। गुह ने कहा, आप सो जाइए। लक्ष्मण बोले, जब भैया ज़मीन पर सोए हों, मुझे नींद कैसे आए?"),
 dict(art='Dawn by the river, an old charioteer minister with folded hands and tears, prince Rama gently placing a hand on his shoulder, empty chariot behind', set="dawn",
      say="सुबह राम ने, मंत्री सुमंत्र को, अयोध्या लौटने को कहा। बोले, पिताजी को धीरज बँधाइए, और माँ कैकेयी से, कोई कटु बात न कहिए। सुमंत्र रोते हुए, ख़ाली रथ लेकर लौटे।", symbol="chariot"),
 dict(art='Aerial view of a wooden boat crossing the wide misty river Ganga at sunrise, three figures and a boatman, golden light on water', set="river", zoom=(1.0, 1.3),
      say="फिर नाव में बैठकर, तीनों ने गंगा पार की। बीच धारा में, सीता जी ने, माँ गंगा से प्रार्थना की, कि हम चौदह वर्ष बाद, सकुशल लौटें। गुह, दूर तक, किनारे पर खड़े, उन्हें देखते रहे।", sfx=[("whoosh", .3)]),
 dict(art='Confluence of two rivers of different colours meeting at Prayag, an ancient forest ashram with smoke from a sacred fire on the bank, aerial wide shot', set="ashram",
      say="चलते-चलते, वे पहुँचे प्रयाग, जहाँ गंगा और यमुना मिलती हैं। वहाँ था, महर्षि भरद्वाज का आश्रम।", zoom=(1.0, 1.25)),
 dict(art='An old white-bearded sage welcoming Rama, Sita and Lakshmana at his hermitage with water and fruits, disciples around, warm afternoon light', set="ashram",
      say="ऋषि ने आदर से स्वागत किया, और सलाह दी, यहाँ से कुछ दूर, चित्रकूट पर्वत है। वहाँ फल, फूल और झरने हैं। वहीं रहना, तुम्हारे लिए अच्छा होगा।", figures=[("rishi", 460, 640, 1.1, 1), ("prince", 860, 640, 1.05, -1)]),
 dict(art='Lakshmana and Rama tying logs together with vines to make a raft on the river Yamuna, Sita sitting on it, forest on the far bank, morning mist', set="river",
      say="यमुना पार करने के लिए, दोनों भाइयों ने, लकड़ियाँ बाँधकर, एक बेड़ा बनाया। सीता जी ने, यमुना के बीच, एक बड़े बरगद को प्रणाम किया।"),
 dict(art='Green Chitrakoot hills with waterfalls, peacocks and a river, a small leaf hut being built by a young prince, golden evening', set="forest", zoom=(1.1, 1.35),
      say="आख़िर वे पहुँचे चित्रकूट। मंदाकिनी नदी, हरे पहाड़, मोर और हिरन। लक्ष्मण ने, लकड़ी और पत्तों से, एक सुंदर पर्णकुटी बनाई। वन का, पहला घर। राम ने, सीता जी को, पर्वत की सुंदरता दिखाई, और कहा, यहाँ रहकर, मुझे, अयोध्या की कमी, नहीं खलेगी।", symbol="lotus"),
 dict(art='Empty royal chariot entering the silent gates of Ayodhya at dusk, citizens turning away in grief, the old minister with bowed head', set="town",
      say="उधर अयोध्या में, जब सुमंत्र ख़ाली रथ लेकर लौटे, तो पूरा नगर रो पड़ा। राजा दशरथ ने पूछा, मेरा राम, कुछ कहकर गया? और फिर, वो दुख में डूब गए।", symbol="chariot"),
 dict(art='Flashback: a young prince archer aiming a bow at a dark forest pond at night, hearing a sound in the water, moonlight, tense', set="night", zoom=(1.0, 1.3),
      say="उस रात, उन्होंने रानी कौशल्या को, जवानी की एक भूल बताई। शिकार के समय, आवाज़ सुनकर तीर चलाया, जो पानी भरते, एक मुनि-कुमार को लगा। लोककथाओं में इन्हें, श्रवण कुमार कहा जाता है।", sfx=[("whoosh", 4.0)]),
 dict(art='An elderly blind sage couple sitting under a tree in the forest at night, waiting for their son, their faces full of sorrow, soft lamp light', set="night",
      say="उस बालक के माता-पिता, बूढ़े और अंधे थे। बेटे को खोकर, उन्होंने शाप दिया, तुम भी एक दिन, पुत्र के वियोग में प्राण त्यागोगे। आगे देखिए, ननिहाल में भरत को, कैसा सपना आया। राजा दशरथ बोले, कौशल्या, आज मुझे, वो शाप, सच होता दिख रहा है।", sfx=[("sting", 9.5)]),
 dict(art='A silent palace bedroom at dawn, queens weeping beside the bed of a departed old king covered with white cloth and flowers, lamps', set="palace_night",
      say="वही शाप, आज सच हुआ। राम-राम कहते-कहते, राजा दशरथ ने, प्राण त्याग दिए। सुबह, महल में, रोने की आवाज़ें गूँज उठीं।", symbol="diya"),
 dict(art='A young prince waking from a disturbing dream in a distant kingdom palace, messengers on horses arriving at the gate, early morning', set="palace",
      say="भरत, उस समय, अपने ननिहाल, केकय देश में थे। उन्हें बुरे सपने आ रहे थे। तभी, अयोध्या से दूत आए, और बोले, तुरंत चलिए।", figures=[("prince", 640, 640, 1.2, 1)]),
 dict(art='A young prince kneeling in grief before an empty golden throne in a dim palace hall, a stern queen standing behind, rose petals on the floor', set="palace_night", zoom=(1.15, 1.4),
      say="अयोध्या पहुँचकर, भरत को, पिता के स्वर्गवास, और राम के वनवास की बात पता चली। माँ कैकेयी ने कहा, अब राज्य तुम्हारा है। भरत बोले, ऐसा राज्य, मुझे नहीं चाहिए! भरत ने कहा, माँ, आपने ये क्या किया? राम मेरे पिता समान हैं। मैं उन्हें, वापस लाकर ही रहूँगा।", sfx=[("thud", 5.5)]),
 dict(art='Prince Bharata touching the feet of queen Kaushalya, both crying, soft lamp light, emotional reunion', set="palace",
      say="भरत, माता कौशल्या के पास गए, और बोले, माँ, मुझे इस बात का, ज़रा भी पता नहीं था। कौशल्या जी ने, उन्हें गले लगा लिया।", figures=[("prince", 640, 640, 1.15, 1)]),
 dict(art="a solemn royal funeral procession at dawn by the river Sarayu, a young prince in white performing the last rites with folded hands, priests and citizens, smoke rising gently, respectful", set="river", zoom=(1.0, 1.25), say="फिर, गुरु वशिष्ठ के कहने पर, भरत ने, सरयू नदी के किनारे, पिता का अंतिम संस्कार किया। पूरी अयोध्या, शोक में डूबी थी। संस्कार के बाद, भरत ने, सभा में कहा, राज्य राम का है, मैं वन जाकर, उन्हें वापस लाऊँगा।"),
 dict(kind="card", title="आज की सीख", items=[("star", "सेवा में ऊँच-नीच नहीं होती, गुह की तरह प्रेम से निभाओ"), ("star", "जल्दबाज़ी में किया काम, बरसों बाद भी दुख देता है"), ("star", "सच्चा भाई, सिंहासन नहीं, भाई का प्रेम चुनता है"), ("star", "दुख में भी, किसी को कटु वचन मत कहो")],
      say="आज की सीख: सेवा में ऊँच-नीच नहीं होती। जल्दबाज़ी का काम, बरसों बाद भी दुख देता है। और सच्चा भाई, सिंहासन नहीं, प्रेम चुनता है।"),
 dict(kind="outro", set="forest", symbol="ram", say="अगले अध्याय में देखेंगे, भरत की चित्रकूट यात्रा, भरत मिलाप, और राम की चरण पादुका। तब तक बोलिए, जय श्री राम! चैनल को सब्सक्राइब करना न भूलें।", sfx=[("ding", 0)]),
]

"""Run by hand on a test branch: do the real sources answer, and do they give the right product? (needs the open internet)"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.makedirs("/tmp/out", exist_ok=True)
import cv2, numpy as np, products as P, newsdesk as N
def main():
    rows = []
    for n in ["Nothing Phone 4c", "Samsung Galaxy M17 5G", "OPPO K14x 5G", "Redmi Pad 2 Pro", "OnePlus Pad Lite", "Moto Pad 60 Neo"]:
        t = time.time(); ph = P.product_photos(n); print(n, len(ph), [c for _, c in ph], f"{time.time() - t:.0f}s", flush=True)
        strip = np.full((230, 1700, 3), 30, np.uint8); cv2.putText(strip, f"{n}: {ph[0][1][:60] if ph else 'NONE'}", (8, 20), 0, .6, (255, 255, 255), 1)
        for j, (im, c) in enumerate(ph[:5]): strip[28:220, j * 340:j * 340 + 336] = cv2.resize(P.canvas(im, j), (336, 192))
        rows.append(strip)
    cv2.imwrite("/tmp/out/photos.jpg", np.vstack(rows))

    import funncut, film
    L = [("title", "", "Galaxy M17 या OPPO K14x?"), (0, "सैमसंग गैलेक्सी एम सत्रह फाइव जी। ये इसकी असली तस्वीर है, कंपनी की वेबसाइट से।", ""), (0, "सैमसंग के फ़ोन के पीछे तीन कैमरे दिखते हैं।", ""), (1, "अब ओप्पो के चौदह एक्स फाइव जी। इसकी भी असली तस्वीर सामने है।", ""), (1, "ओप्पो के पीछे दो कैमरे दिखते हैं।", ""), (-1, "दोनों में सिम कार्ड लगाने से पहले, नेटवर्क ज़रूर जाँच लें।", "")]
    p = funncut.clean_project({"id": "check1", "title": "Galaxy M17 vs OPPO K14x | नमूना", "thumb_text": "कौन सा लें?", "channel": "GLOBAL FUNN", "voice": "male", "style": "tech", "scenes": [{"kind": "title", "title": t, "dur": 2} if k == "title" else {"kind": "scene", "say": say, "art": "x"} for k, say, t in L]})
    P.subjects = lambda *a: (["Samsung Galaxy M17 5G", "OPPO K14x 5G"], {i: (k if k != "title" else -1, "SIM card") for i, (k, _, _) in enumerate(L)})
    p = funncut.clean_project(P.dress(p, "Galaxy M17 vs OPPO K14x")); print([s["art"][:30] for s in p["scenes"]], "look", p["look"]); print(p["desc"])
    film.build(p, "/tmp/film", longres=(1280, 720), shortres=(720, 1280))
    import shutil
    for f in ("video.mp4", "short.mp4", "thumbnail.jpg"): shutil.copy("/tmp/film/" + f, "/tmp/out/" + f)


if __name__ == "__main__": main()

"""Run by hand on a test branch: do the real sources answer, and do they give the right product? (needs the open internet)"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.makedirs("/tmp/out", exist_ok=True)
import cv2, numpy as np, products as P, newsdesk as N
rows = []
for n in ["Nothing Phone 4c", "POCO M8x 5G", "Samsung Galaxy M17 5G", "OPPO K14x 5G", "Redmi Pad 2 Pro", "OnePlus Pad Lite", "Moto Pad 60 Neo", "ASUS Vivobook 15"]:
    t = time.time(); ph = P.product_photos(n); print(n, len(ph), [c for _, c in ph], f"{time.time() - t:.0f}s", flush=True)
    strip = np.full((230, 1700, 3), 30, np.uint8); cv2.putText(strip, f"{n}: {ph[0][1][:60] if ph else 'NONE'}", (8, 20), 0, .6, (255, 255, 255), 1)
    for j, (im, c) in enumerate(ph[:5]): strip[28:220, j * 340:j * 340 + 336] = cv2.resize(P.canvas(im, j), (336, 192))
    rows.append(strip)
for q in ["SIM card", "wireless earbuds", "USB-C charger", "smartwatch", "laptop keyboard", "QR code", "power bank"]:
    need = q.lower().replace("-", " ").split(); hit = lambda t: all(w.rstrip("s") in t.lower().replace("-", " ") for w in need); strip = np.full((230, 1700, 3), 60, np.uint8)
    try: got = P.commons(q, hit, 5)
    except Exception as e: got = []; print(q, e)
    import json as J, urllib.parse as U
    pg = (J.loads(P._get("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=40&prop=imageinfo&iiprop=size|mime|extmetadata&gsrsearch=" + U.quote(q + " filetype:bitmap"))).get("query") or {}).get("pages", {}).values()
    print(q, len(got), [(p["title"][5:40], p["imageinfo"][0]["width"], (p["imageinfo"][0].get("extmetadata") or {}).get("LicenseShortName", {}).get("value")) for p in list(pg)[:6]], flush=True); cv2.putText(strip, q, (8, 20), 0, .6, (255, 255, 255), 1); k = 0
    for u, c in got:
        try: im = P.picture(P._get(u))
        except Exception as e: print(str(e)[:60]); continue
        if im is not None: strip[28:220, k * 340:k * 340 + 336] = cv2.resize(P.canvas(im, k), (336, 192)); k += 1
    rows.append(strip)
cv2.imwrite("/tmp/out/photos.jpg", np.vstack(rows))

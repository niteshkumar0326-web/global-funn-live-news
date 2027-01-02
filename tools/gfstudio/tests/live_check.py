"""Run by hand on a test branch: do the real sources answer, and do they give the right product? (needs the open internet)"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.makedirs("/tmp/out", exist_ok=True)
import cv2, numpy as np, products as P, newsdesk as N
rows = []
for n in ["Nothing Phone 4c", "POCO M8x 5G", "Samsung Galaxy M17 5G", "OPPO K14x 5G", "Motorola Moto G77 Power", "Redmi Pad 2 Pro", "OnePlus Pad Lite", "Moto Pad 60 Neo", "Acer Aspire Lite", "ASUS Vivobook 15"]:
    t = time.time(); ph = P.product_photos(n); print(n, len(ph), [c for _, c in ph], f"{time.time() - t:.0f}s", flush=True)
    strip = np.full((230, 1700, 3), 30, np.uint8); cv2.putText(strip, f"{n}: {ph[0][1][:60] if ph else 'NONE'}", (8, 20), 0, .6, (255, 255, 255), 1)
    for j, (im, c) in enumerate(ph[:5]): strip[28:220, j * 340:j * 340 + 336] = cv2.resize(P.canvas(im, j), (336, 192))
    rows.append(strip)
for q in ["SIM card", "wireless earbuds", "USB-C charger", "smartwatch", "laptop keyboard", "QR code", "power bank"]:
    need = q.lower().replace("-", " ").split(); hit = lambda t: all(w.rstrip("s") in t.lower().replace("-", " ") for w in need); strip = np.full((230, 1700, 3), 60, np.uint8)
    try: got = P.commons(q, hit, 5)
    except Exception as e: got = []; print(q, e)
    print(q, len(got), flush=True); cv2.putText(strip, q, (8, 20), 0, .6, (255, 255, 255), 1); k = 0
    for u, c in got:
        try: im = P.picture(P._get(u))
        except Exception as e: print(str(e)[:60]); continue
        if im is not None: strip[28:220, k * 340:k * 340 + 336] = cv2.resize(P.canvas(im, k), (336, 192)); k += 1
    rows.append(strip)
cv2.imwrite("/tmp/out/photos.jpg", np.vstack(rows))
for c, u in N.FEEDS:
    try: r = N.rss(u, 14); print("feed", c, len(r), [x["head"][:40] for x in r[:2]], flush=True)
    except Exception as e: print("feed", c, "FAIL", str(e)[:100])
    time.sleep(3)
for c, u, s in N.DIRECT:
    try: r = N.rss(u, 10, s); print("direct", c, s, len(r), [x["head"][:40] for x in r[:2]], flush=True)
    except Exception as e: print("direct", c, s, "FAIL", str(e)[:100])

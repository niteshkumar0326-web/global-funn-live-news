"""Generic GLOBAL FUNN thumbnail from a topic module's META['thumb'].
thumb = {"l1": big line, "l2": second line, "box": text in colour box, "screen": phone screen kind
         (pin, qr, name, otp, share, search, report, code, twostep, passkey, linked, calls, apk, dial, alert),
         "stamp": optional stamp text, "theme": "light" | "dark" | "paper", "col": [r,g,b] accent}
Usage: python3 thumb.py <topic_module> <out.jpg>"""
import os, sys, importlib
mod, out = sys.argv[1], sys.argv[2]
sys.argv = ["thumb", mod]
sys.path.insert(0, os.environ.get("GF_APP", "/app")); sys.path.insert(0, os.environ.get("GF_TOPICS", "/app/topics"))
import numpy as np, cv2
import phone_ui as P

m = importlib.import_module(mod)
th = m.META.get("thumb", {})
W, H = 1280, 720
theme = th.get("theme", "light")
acc = tuple(th.get("col", (226, 48, 62)))
if theme == "dark":
    x = np.linspace(0, 1, W)[None, :, None]
    img = np.broadcast_to((np.array((12, 16, 26)) * (1 - x) + np.array((10, 40, 36)) * x).astype(np.uint8), (H, W, 3)).copy()
    c1, c2 = (255, 255, 255), acc
elif theme == "paper":
    img = np.full((H, W, 3), (244, 238, 226), np.uint8)
    for y in range(0, H, 36):
        cv2.line(img, (0, y), (W, y), (232, 225, 210), 1)
    c1, c2 = acc, P.INK
else:
    img = cv2.resize(P.BG, (W, H)).copy()
    c1, c2 = acc, P.INK
cv2.rectangle(img, (0, 0), (W, 16), acc, -1)
ph, tg = P.phone(th.get("screen", "alert"), {})
if th.get("big"):
    bg_ = P.T(th["big"], 150, acc, "interb", maxw=P.SW - 40); P.blit(ph, bg_, P.PW / 2, P.PH * .42)
    if th.get("sub"): P.blit(ph, P.T(th["sub"], 56, P.INK, "muktab", maxw=P.SW - 40), P.PW / 2, P.PH * .62)
P.blit(img, ph, 1010, 400, 1, .8)
if th.get("stamp"):
    t = P.T(th["stamp"], 74, P.RED, "muktab"); w, h = t.shape[1] + 70, t.shape[0] + 40
    st = np.zeros((h + 120, w + 120, 4), np.uint8)
    P.rrect(st, 60, 60, 60 + w, 60 + h, 18, (255, 255, 255, 240)); P.rrect(st, 60, 60, 60 + w, 60 + h, 18, P.RED + (255,), 8)
    P.blit(st, t, st.shape[1] / 2, st.shape[0] / 2)
    R = cv2.getRotationMatrix2D((st.shape[1] / 2, st.shape[0] / 2), 12, 1.0)
    P.blit(img, cv2.warpAffine(st, R, (st.shape[1], st.shape[0])), 1010, 625, 1, .72)
P.blit(img, P.T(th.get("l1", ""), 140, c1, "muktab", maxw=780), 410, 170)
P.blit(img, P.T(th.get("l2", ""), 92, c2, "muktab", maxw=780), 410, 325)
if th.get("box"):
    bt = P.T(th["box"], 100, (255, 255, 255), "muktab", maxw=600)
    bw = max(420, bt.shape[1] + 80)
    b = np.zeros((180, bw, 4), np.uint8); P.rrect(b, 0, 0, bw, 180, 40, acc + (255,)); P.blit(img, b, 410, 505)
    P.blit(img, bt, 410, 510)
P.blit(img, P.T("GLOBAL FUNN", 40, acc if theme != "light" else P.IND, "rozha"), 410, 660)
cv2.imwrite(out, cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
print("THUMB", out)

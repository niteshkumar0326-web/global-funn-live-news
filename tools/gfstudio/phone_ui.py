"""GLOBAL FUNN engine v9 - 'Phone Screen': light paper theme, a phone mockup showing generic app screens
(no real brand chrome), finger taps with ripples, highlight boxes, a rubber 'stamp' verdict (scam / safe),
rule-progress dots, a dialer that types 1930. 16:9 and 9:16 (content.VERT).
Usage: python3 phone_ui.py <content> [--stills]"""
import sys, math, importlib, subprocess
import numpy as np, cv2, soundfile as sf
import os; sys.path.insert(0, os.environ.get("GF_APP", "/app")); sys.path.insert(0, os.environ.get("GF_TOPICS", "/app/topics"))
import motion3d as M
from motion3d import ease, SR

m = importlib.import_module(sys.argv[1])
if not getattr(m, "WORK", None): m.WORK = os.path.join(os.environ.get("GF_WORK", "/data/work"), m.OUTNAME)
VERT = getattr(m, "VERT", False)
FPS = 30
W, H = (1080, 1920) if VERT else (1920, 1080)
INK, SOFT, IND, RED, GRN, AMB, WHITE = (22, 28, 52), (92, 100, 128), (79, 70, 229), (226, 48, 62), (22, 163, 90), (245, 158, 11), (255, 255, 255)
ACC = getattr(m, "ACC", (14, 165, 233))
DARK = getattr(m, "THEME", "light") == "dark"
TXT, TXT2 = ((238, 242, 248), (160, 172, 196)) if DARK else (INK, SOFT)
BRAND = ACC if DARK else IND
rng = np.random.default_rng(11)


def blit(dst, src, cx, cy, a=1.0, scale=1.0):
    if a <= 0.01 or src is None:
        return
    a = min(1.0, a)
    if abs(scale - 1) > 0.01:
        src = cv2.resize(src, (max(1, int(src.shape[1] * scale)), max(1, int(src.shape[0] * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = src.shape[:2]; HH, WW = dst.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2); x1, y1 = max(0, x0), max(0, y0); x2, y2 = min(WW, x0 + w), min(HH, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return
    s = src[y1 - y0:y2 - y0, x1 - x0:x2 - x0]; roi = dst[y1:y2, x1:x2, :3]
    if s.shape[2] == 3:
        cv2.addWeighted(s, a, roi, 1 - a, 0, roi); return
    al = (s[:, :, 3:4].astype(np.uint16) * int(a * 255)) // 255
    roi[:] = ((s[:, :, :3].astype(np.uint16) * al + roi.astype(np.uint16) * (255 - al)) // 255).astype(np.uint8)
    if dst.shape[2] == 4:
        dst[y1:y2, x1:x2, 3] = np.maximum(dst[y1:y2, x1:x2, 3], al[..., 0].astype(np.uint8))


def T(s, size, col=INK, font="muktab", maxw=None):
    return M.ctext(s, int(size), col, font, glow=False, stroke=0, maxw=maxw or (W - 200))


def rrect(img, x0, y0, x1, y1, r, col, th=-1):
    x0, y0, x1, y1, r = int(x0), int(y0), int(x1), int(y1), int(max(1, r))
    if th < 0:
        cv2.rectangle(img, (x0 + r, y0), (x1 - r, y1), col, -1); cv2.rectangle(img, (x0, y0 + r), (x1, y1 - r), col, -1)
        for c in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
            cv2.circle(img, c, r, col, -1, cv2.LINE_AA)
    else:
        for a0, c in ((180, (x0 + r, y0 + r)), (270, (x1 - r, y0 + r)), (90, (x0 + r, y1 - r)), (0, (x1 - r, y1 - r))):
            cv2.ellipse(img, c, (r, r), a0, 0, 90, col, th, cv2.LINE_AA)
        cv2.line(img, (x0 + r, y0), (x1 - r, y0), col, th, cv2.LINE_AA); cv2.line(img, (x0 + r, y1), (x1 - r, y1), col, th, cv2.LINE_AA)
        cv2.line(img, (x0, y0 + r), (x0, y1 - r), col, th, cv2.LINE_AA); cv2.line(img, (x1, y0 + r), (x1, y1 - r), col, th, cv2.LINE_AA)


def shadow_card(w, h, r=36, col=WHITE, sh=28):
    """RGBA card with soft drop shadow"""
    p = sh * 2; im = np.zeros((h + 2 * p, w + 2 * p, 4), np.uint8)
    a = np.zeros(im.shape[:2], np.uint8); rrect(a, p + 6, p + 18, p + w + 6, p + h + 18, r, 255)
    a = cv2.GaussianBlur(a, (0, 0), sh * .6); im[..., :3] = (30, 30, 60); im[..., 3] = (a.astype(np.uint16) * 70 // 255).astype(np.uint8)
    rrect(im, p, p, p + w, p + h, r, col + (255,))
    return im


def make_bg():
    if DARK:
        y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(0, 1, W)[None, :, None]
        c0, c1 = np.array((10, 16, 26), np.float32), np.array((6, 38, 34), np.float32)
        bg = np.broadcast_to((c0 * (1 - (x * .5 + y * .5)) + c1 * (x * .5 + y * .5)).astype(np.uint8), (H, W, 3)).copy()
        r = np.random.default_rng(4)
        for _ in range(int(W * H / 26000)):  # faint chat-doodle pattern
            cx, cy, sz = int(r.uniform(0, W)), int(r.uniform(0, H)), int(r.uniform(14, 30)); kind = r.integers(0, 4); c = (28, 48, 52)
            if kind == 0: rrect(bg, cx, cy, cx + sz * 2, cy + sz, sz // 3, c, 2)
            elif kind == 1: cv2.circle(bg, (cx, cy), sz // 2, c, 2, cv2.LINE_AA)
            elif kind == 2: cv2.rectangle(bg, (cx, cy), (cx + sz, cy + int(sz * 1.4)), c, 2)
            else: cv2.line(bg, (cx, cy), (cx + sz, cy + sz), c, 2, cv2.LINE_AA)
        blob = np.zeros((H // 4, W // 4, 3), np.uint8); cv2.circle(blob, (int(W * .2), int(H * .1)), int(W * .06), ACC, -1)
        return cv2.addWeighted(bg, 1, cv2.resize(cv2.GaussianBlur(blob, (0, 0), 40), (W, H)), .22, 0)
    y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(0, 1, W)[None, :, None]
    c0, c1 = np.array((252, 249, 242), np.float32), np.array((232, 244, 250), np.float32)
    bg = (c0 * (1 - (x * .6 + y * .4)) + c1 * (x * .6 + y * .4)).astype(np.uint8)
    bg = np.broadcast_to(bg, (H, W, 3)).copy()
    for yy in range(30, H, 44):
        for xx in range(30, W, 44):
            cv2.circle(bg, (xx, yy), 2, (215, 220, 232), -1, cv2.LINE_AA)
    blob = np.zeros((H // 4, W // 4, 3), np.uint8)
    cv2.circle(blob, (int(W * .05), int(H * .03)), int(W * .02), ACC, -1); cv2.circle(blob, (int(W * .055), int(H * .055)), int(W * .013), (250, 190, 210), -1)
    blob = cv2.resize(cv2.GaussianBlur(blob, (0, 0), 50), (W, H)); bg = cv2.addWeighted(bg, 1, blob, .18, 0)
    return bg


BG = make_bg()
PW, PH = 430, 880  # phone size before scale
SX0, SY0, SW, SH = 20, 20, PW - 40, PH - 40


def status(im, dark=False):
    c = WHITE if dark else INK
    t = T("9:41", 22, c, "interb"); blit(im, t, SX0 + 50, SY0 + 26)
    rrect(im, SX0 + SW - 70, SY0 + 18, SX0 + SW - 30, SY0 + 34, 5, c + (255,), 2); cv2.rectangle(im, (SX0 + SW - 66, SY0 + 22), (SX0 + SW - 42, SY0 + 30), c + (255,), -1)
    rrect(im, PW / 2 - 60, SY0 + 10, PW / 2 + 60, SY0 + 40, 15, (12, 12, 16, 255))


def header(im, title, col=IND):
    rrect(im, SX0, SY0, SX0 + SW, SY0 + 150, 44, col + (255,)); cv2.rectangle(im, (SX0, SY0 + 100), (SX0 + SW, SY0 + 150), col + (255,), -1)
    status(im, True); blit(im, T(title, 34, WHITE, "muktab"), PW / 2, SY0 + 100)


def keypad(im, y0, digits="123456789*0#", r=40, gap=110, dy=96):
    for j, dg in enumerate(digits):
        cx, cy = PW / 2 + (j % 3 - 1) * gap, y0 + (j // 3) * dy
        cv2.circle(im, (int(cx), int(cy)), r, (238, 240, 246, 255), -1, cv2.LINE_AA); blit(im, T(dg, 34, INK, "interb"), cx, cy)


def qr(im, cx, cy, s):
    n = 25; c = s / n; g = np.random.default_rng(3).random((n, n)) > .55
    cv2.rectangle(im, (int(cx - s / 2 - 14), int(cy - s / 2 - 14)), (int(cx + s / 2 + 14), int(cy + s / 2 + 14)), (255, 255, 255, 255), -1)
    for i in range(n):
        for j in range(n):
            fp = any(i in rng_ and j in rng2 for rng_, rng2 in ((range(0, 7), range(0, 7)), (range(0, 7), range(n - 7, n)), (range(n - 7, n), range(0, 7))))
            if fp:
                continue
            if g[i, j]:
                x, y = cx - s / 2 + j * c, cy - s / 2 + i * c; cv2.rectangle(im, (int(x), int(y)), (int(x + c), int(y + c)), (20, 20, 30, 255), -1)
    for i0, j0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        x, y = cx - s / 2 + j0 * c, cy - s / 2 + i0 * c
        cv2.rectangle(im, (int(x), int(y)), (int(x + 7 * c), int(y + 7 * c)), (20, 20, 30, 255), -1)
        cv2.rectangle(im, (int(x + c), int(y + c)), (int(x + 6 * c), int(y + 6 * c)), (255, 255, 255, 255), -1)
        cv2.rectangle(im, (int(x + 2 * c), int(y + 2 * c)), (int(x + 5 * c), int(y + 5 * c)), (20, 20, 30, 255), -1)


def phone(kind, d):
    """returns RGBA phone image plus dict of tap/highlight targets (phone coords)"""
    im = np.zeros((PH, PW, 4), np.uint8)
    rrect(im, 0, 0, PW, PH, 64, (24, 26, 34, 255)); rrect(im, 6, 6, PW - 6, PH - 6, 60, ((120, 130, 150) if DARK else (60, 64, 78)) + (255,), 2)
    rrect(im, SX0, SY0, SX0 + SW, SY0 + SH, 46, (247, 248, 252, 255)); tg = {}
    if kind == "pin":
        header(im, "Collect Request")
        card = shadow_card(SW - 60, 200, 24); blit(im, card, PW / 2, SY0 + 290)
        blit(im, T("\u20b95,000 पाने के लिए", 40, INK), PW / 2, SY0 + 255); blit(im, T("UPI PIN डालें", 30, RED), PW / 2, SY0 + 310)
        for j in range(6):
            cv2.circle(im, (int(PW / 2 + (j - 2.5) * 44), SY0 + 450), 12, (180, 186, 205, 255), 2, cv2.LINE_AA)
        keypad(im, SY0 + 520, "123456789 0\u2713", r=34, dy=82); tg["tap"] = (PW / 2, SY0 + 520 + 82); tg["box"] = (SX0 + 40, SY0 + 220, SX0 + SW - 40, SY0 + 340)
    elif kind == "qr":
        header(im, "Scan & Pay", (16, 140, 120))
        qr(im, PW / 2, SY0 + 390, 260)
        blit(im, T("स्कैन करो,", 38, INK), PW / 2, SY0 + 600); blit(im, T("\u20b92,000 पाओ!", 46, RED), PW / 2, SY0 + 660)
        rrect(im, SX0 + 50, SY0 + 730, SX0 + SW - 50, SY0 + 810, 40, (16, 140, 120, 255)); blit(im, T("Scan करें", 34, WHITE), PW / 2, SY0 + 770)
        tg["tap"] = (PW / 2, SY0 + 770); tg["box"] = (SX0 + 30, SY0 + 560, SX0 + SW - 30, SY0 + 700)
    elif kind == "name":
        header(im, "Pay")
        cv2.circle(im, (PW // 2, SY0 + 250), 56, (224, 231, 255, 255), -1, cv2.LINE_AA); blit(im, T("R", 56, IND, "interb"), PW / 2, SY0 + 250)
        blit(im, T("Paying to", 26, SOFT, "interb"), PW / 2, SY0 + 340); blit(im, T("Ramesh K. Traders", 36, INK, "interb"), PW / 2, SY0 + 390)
        blit(im, T("rk.traders@bank", 24, SOFT, "interb"), PW / 2, SY0 + 432)
        blit(im, T("\u20b91,200", 76, INK, "muktab"), PW / 2, SY0 + 540)
        rrect(im, SX0 + 50, SY0 + 730, SX0 + SW - 50, SY0 + 810, 40, (IND) + (255,)); blit(im, T("PAY", 34, WHITE, "interb"), PW / 2, SY0 + 770)
        tg["tap"] = (PW / 2, SY0 + 770); tg["box"] = (SX0 + 30, SY0 + 318, SX0 + SW - 30, SY0 + 452)
    elif kind == "otp":
        rrect(im, SX0, SY0, SX0 + SW, SY0 + SH, 46, (30, 34, 52, 255)); status(im, True)
        blit(im, T("Incoming call", 26, (170, 176, 200), "interb"), PW / 2, SY0 + 130)
        blit(im, T("\"Bank Officer\"", 40, WHITE, "interb"), PW / 2, SY0 + 185); blit(im, T("Unknown number", 24, (170, 176, 200), "interb"), PW / 2, SY0 + 228)
        bub = np.zeros((150, SW - 50, 4), np.uint8); rrect(bub, 0, 0, SW - 50, 150, 30, (255, 255, 255, 255))
        blit(bub, T("सर, आपका अकाउंट बंद होगा।", 28, INK, maxw=SW - 90), (SW - 50) / 2, 50); blit(bub, T("OTP बता दीजिए", 34, RED), (SW - 50) / 2, 108)
        blit(im, bub, PW / 2, SY0 + 420)
        for x, c in ((PW / 2 - 100, (230, 50, 60)), (PW / 2 + 100, (30, 190, 100))):
            cv2.circle(im, (int(x), SY0 + 720), 48, c + (255,), -1, cv2.LINE_AA)
        tg["tap"] = (PW / 2 - 100, SY0 + 720); tg["box"] = (SX0 + 25, SY0 + 345, SX0 + SW - 25, SY0 + 495)
    elif kind == "share":
        header(im, "Install App", (100, 116, 139))
        rrect(im, PW / 2 - 70, SY0 + 200, PW / 2 + 70, SY0 + 340, 34, (255, 120, 60, 255))
        cv2.ellipse(im, (PW // 2, SY0 + 270), (48, 28), 0, 0, 360, WHITE + (255,), 6, cv2.LINE_AA); cv2.circle(im, (PW // 2, SY0 + 270), 14, WHITE + (255,), -1, cv2.LINE_AA)
        blit(im, T("ScreenView Help", 36, INK, "interb"), PW / 2, SY0 + 390)
        blit(im, T("आपकी पूरी स्क्रीन", 30, RED), PW / 2, SY0 + 470); blit(im, T("दूसरे को दिखेगी", 30, RED), PW / 2, SY0 + 512)
        rrect(im, SX0 + 50, SY0 + 730, SX0 + SW - 50, SY0 + 810, 40, (22, 163, 90, 255)); blit(im, T("Install", 34, WHITE, "interb"), PW / 2, SY0 + 770)
        tg["tap"] = (PW / 2, SY0 + 770); tg["box"] = (SX0 + 30, SY0 + 440, SX0 + SW - 30, SY0 + 545)
    elif kind == "search":
        status(im); rrect(im, SX0 + 20, SY0 + 80, SX0 + SW - 20, SY0 + 150, 35, (234, 236, 244, 255))
        blit(im, T("bank customer care no.", 26, SOFT, "interb"), PW / 2 + 10, SY0 + 115)
        for j, (a, b, bad) in enumerate((("Customer Care 24x7", "Call now - instant help", True), ("Official Help Centre", "bank website", False), ("Helpline Number list", "blog", False))):
            y = SY0 + 200 + j * 170; rrect(im, SX0 + 20, y, SX0 + SW - 20, y + 140, 22, ((255, 236, 238) if bad else (255, 255, 255)) + (255,))
            blit(im, T(a, 28, (200, 30, 45) if bad else INK, "interb"), PW / 2, y + 48); blit(im, T(b, 22, SOFT, "interb"), PW / 2, y + 92)
        tg["tap"] = (PW / 2, SY0 + 270); tg["box"] = (SX0 + 12, SY0 + 192, SX0 + SW - 12, SY0 + 348)
    elif kind == "report":
        header(im, "Report Fraud", (22, 163, 90))
        for j, lab in enumerate(("Call / SMS / WhatsApp", "नंबर", "क्या हुआ?")):
            y = SY0 + 210 + j * 130; blit(im, T(lab, 24, SOFT), SX0 + 40 + T(lab, 24).shape[1] / 2, y)
            rrect(im, SX0 + 30, y + 24, SX0 + SW - 30, y + 90, 16, (255, 255, 255, 255)); rrect(im, SX0 + 30, y + 24, SX0 + SW - 30, y + 90, 16, (210, 214, 226, 255), 2)
        rrect(im, SX0 + 50, SY0 + 730, SX0 + SW - 50, SY0 + 810, 40, (22, 163, 90, 255)); blit(im, T("Submit", 34, WHITE, "interb"), PW / 2, SY0 + 770)
        tg["tap"] = (PW / 2, SY0 + 770); tg["box"] = (SX0 + 40, SY0 + 725, SX0 + SW - 40, SY0 + 815)
    elif kind == "sms":
        header(im, "Messages", (71, 85, 105))
        blit(im, T(d.get("from", "VM-ALERTS"), 26, SOFT, "interb"), PW / 2, SY0 + 190)
        words = d.get("msg", "").split(); lines_, cur = [], ""
        for w_ in words:
            if len(cur) + len(w_) + 1 > 19 and cur: lines_.append(cur); cur = w_
            else: cur = (cur + " " + w_).strip()
        if cur: lines_.append(cur)
        msg = T("\n".join(lines_), 28, INK, "muktab", maxw=SW - 100)
        bh = msg.shape[0] + 130; b = np.zeros((bh, SW - 50, 4), np.uint8); rrect(b, 0, 0, SW - 50, bh, 26, (232, 236, 244, 255))
        blit(b, msg, (SW - 50) / 2, 30 + msg.shape[0] / 2)
        blit(b, T(d.get("link", "bit.ly/upd8-now"), 28, (37, 99, 235), "interb"), (SW - 50) / 2, msg.shape[0] + 75)
        blit(im, b, PW / 2, SY0 + 240 + bh / 2)
        tg["box"] = (SX0 + 20, SY0 + 235, SX0 + SW - 20, SY0 + 245 + bh); tg["tap"] = (PW / 2, SY0 + 240 + msg.shape[0] + 75)
    elif kind == "code":
        header(im, "Messages", (71, 85, 105))
        b1 = np.zeros((150, SW - 60, 4), np.uint8); rrect(b1, 0, 0, SW - 60, 150, 26, (232, 236, 244, 255))
        blit(b1, T("Your %s code:" % d.get("app", "WhatsApp"), 24, INK, "interb"), (SW - 60) / 2, 34); blit(b1, T("482-913", 52, INK, "interb"), (SW - 60) / 2, 84)
        blit(b1, T("Don't share this code", 20, RED, "interb"), (SW - 60) / 2, 128); blit(im, b1, PW / 2, SY0 + 260)
        b2 = np.zeros((170, SW - 60, 4), np.uint8); rrect(b2, 0, 0, SW - 60, 170, 26, (255, 236, 238, 255))
        blit(b2, T("Unknown: गलती से कोड", 26, INK, maxw=SW - 100), (SW - 60) / 2, 45); blit(b2, T("आपके नंबर पर गया,", 26, INK, maxw=SW - 100), (SW - 60) / 2, 88)
        blit(b2, T("प्लीज़ भेज दो", 32, RED), (SW - 60) / 2, 134); blit(im, b2, PW / 2, SY0 + 470)
        tg["box"] = (SX0 + 20, SY0 + 175, SX0 + SW - 20, SY0 + 345); tg["tap"] = (PW / 2, SY0 + 470)
    elif kind in ("twostep", "passkey", "linked", "calls", "groups"):
        G = (18, 140, 126)
        cfg = {"twostep": ("Account", [("Security notifications", "", 0), ("Passkeys", "", 0), ("Two-step verification", "Password + email", 2), ("Email address", "", 0)], 2),
               "passkey": ("Account", [("Passkeys", "Create passkey", 0), ("Two-step verification", "On", 0), ("Change number", "", 0)], 0),
               "linked": ("Linked devices", [("Chrome • Windows", "Active now - ये मेरा नहीं!", 3), ("Log out", "", 4)], 0),
               "calls": ("Privacy > Calls", [("Silence unknown callers", "अनजान कॉल की घंटी बंद", 2)], 0),
               "groups": ("Privacy > Groups", [("Everyone", "", 5), ("My contacts", "", 6), ("My contacts except...", "", 5)], 1)}[kind]
        header(im, cfg[0], G)
        for j, (a, b, typ) in enumerate(cfg[1]):
            y = SY0 + 185 + j * 118; bad = typ == 3
            rrect(im, SX0 + 18, y, SX0 + SW - 18, y + 100, 20, ((255, 236, 238) if bad else (255, 255, 255)) + (255,))
            if typ == 4:
                blit(im, T(a, 30, RED, "interb"), PW / 2, y + 50); continue
            if typ in (5, 6):
                cv2.circle(im, (SX0 + 56, y + 50), 14, (G if typ == 6 else (170, 176, 196)) + (255,), 3, cv2.LINE_AA)
                if typ == 6: cv2.circle(im, (SX0 + 56, y + 50), 7, G + (255,), -1, cv2.LINE_AA)
            else:
                cv2.circle(im, (SX0 + 56, y + 50), 22, ((255, 220, 224) if bad else (220, 244, 238)) + (255,), -1, cv2.LINE_AA)
            ta = T(a, 22 if typ == 2 else 24, (200, 30, 45) if bad else INK, "interb", maxw=SW - (200 if typ == 2 else 170)); blit(im, ta, SX0 + 92 + ta.shape[1] / 2, y + (36 if b else 50))
            if b:
                tb = T(b, 20, (200, 30, 45) if bad else SOFT, "muktab" if any(ord(c) > 2304 for c in b) else "interb", maxw=SW - 170); blit(im, tb, SX0 + 92 + tb.shape[1] / 2, y + 72)
            if typ == 2:
                rrect(im, SX0 + SW - 92, y + 36, SX0 + SW - 36, y + 66, 15, G + (255,)); cv2.circle(im, (SX0 + SW - 52, y + 51), 12, (255, 255, 255, 255), -1, cv2.LINE_AA)
        hi = cfg[2]; y = SY0 + 185 + hi * 118
        if kind == "passkey":
            cv2.circle(im, (PW // 2, SY0 + 610), 70, (220, 244, 238, 255), -1, cv2.LINE_AA)
            cv2.circle(im, (PW // 2 - 18, SY0 + 600), 22, G + (255,), 8, cv2.LINE_AA); cv2.line(im, (PW // 2 + 2, SY0 + 610), (PW // 2 + 45, SY0 + 640), G + (255,), 9, cv2.LINE_AA)
            for dx in (28, 40): cv2.line(im, (PW // 2 + dx, SY0 + 628 + (dx - 28) // 2), (PW // 2 + dx + 10, SY0 + 614 + (dx - 28) // 2), G + (255,), 7, cv2.LINE_AA)
            rrect(im, SX0 + 50, SY0 + 730, SX0 + SW - 50, SY0 + 810, 40, G + (255,)); blit(im, T("Create passkey", 30, WHITE, "interb"), PW / 2, SY0 + 770)
            tg["tap"] = (PW / 2, SY0 + 770)
        else:
            tg["tap"] = (SX0 + SW - 64, y + 51) if kind in ("twostep", "calls") else (PW / 2, SY0 + 185 + (1 if kind == "linked" else hi) * 118 + 50)
        tg["box"] = (SX0 + 10, y - 8, SX0 + SW - 10, y + 108)
    elif kind == "apk":
        header(im, "Unknown number", (71, 85, 105))
        b = np.zeros((230, SW - 60, 4), np.uint8); rrect(b, 0, 0, SW - 60, 230, 26, (255, 255, 255, 255))
        blit(b, T("शादी का कार्ड देखिए", 30, INK), (SW - 60) / 2, 40)
        rrect(b, 24, 74, SW - 84, 170, 18, (255, 236, 238, 255)); blit(b, T("Wedding_Card.apk", 28, (200, 30, 45), "interb"), (SW - 60) / 2, 110)
        blit(b, T("APK • 4.2 MB", 20, SOFT, "interb"), (SW - 60) / 2, 145); blit(b, T("Download", 26, (18, 140, 126), "interb"), (SW - 60) / 2, 202)
        blit(im, b, PW / 2, SY0 + 330)
        tg["box"] = (SX0 + 40, SY0 + 280, SX0 + SW - 40, SY0 + 380); tg["tap"] = (PW / 2, SY0 + 417)
    elif kind in ("alert", "dial"):
        status(im)
        if kind == "dial":
            keypad(im, SY0 + 340, "123456789*0#"); cv2.circle(im, (PW // 2, SY0 + 760), 50, (30, 190, 100, 255), -1, cv2.LINE_AA)
            cv2.ellipse(im, (PW // 2, SY0 + 760), (22, 22), 45, 0, 180, WHITE + (255,), 9, cv2.LINE_AA)
            tg["tap"] = (PW / 2, SY0 + 760)
    return im, tg


def stamp(txt, col):
    t = T(txt, 74, col, "muktab"); w, h = t.shape[1] + 70, t.shape[0] + 40
    im = np.zeros((h + 80, w + 80, 4), np.uint8); rrect(im, 40, 40, 40 + w, 40 + h, 18, (255, 255, 255, 235)); rrect(im, 40, 40, 40 + w, 40 + h, 18, col + (255,), 8)
    blit(im, t, im.shape[1] / 2, im.shape[0] / 2)
    M_ = cv2.getRotationMatrix2D((im.shape[1] / 2, im.shape[0] / 2), 12, 1.0)
    return cv2.warpAffine(im, M_, (im.shape[1], im.shape[0]), flags=cv2.INTER_LINEAR)


def badge(n, col):
    s = 150; im = np.zeros((s, s, 4), np.uint8); cv2.circle(im, (s // 2, s // 2), s // 2 - 4, col + (255,), -1, cv2.LINE_AA)
    blit(im, T(str(n), 86, WHITE, "interb"), s / 2, s / 2 + 2); return im


class Scene:
    def __init__(self, i, voice, k, d, dur):
        self.i, self.k, self.d, self.dur = i, k, d, dur; A = self.A = {}
        tw = 760 if not VERT else W - 140
        if k in ("tip", "hook", "sos"):
            scr = d.get("screen", "dial" if k == "sos" else "alert"); A["ph"], A["tg"] = phone(scr, d)
        if k == "tip":
            bad = d["verdict"] == "scam"; col = RED if bad else GRN
            A["badge"] = badge(d["n"], col) if d["n"] else badge("!", AMB)
            A["lab"] = T("नियम %d" % d["n"] if d["n"] else "बोनस टिप", 40, col, "muktab")
            A["head"] = T(d["head"], 84, TXT, "muktab", maxw=tw); A["sub"] = T(d["sub"], 48, TXT2, "muktab", maxw=tw)
            A["path"] = T(d["path"], 36, ACC, "interb", maxw=tw) if d.get("path") else None
            A["stamp"] = stamp("धोखा!" if bad else "सही तरीका", RED if bad else GRN)
        elif k == "hook":
            A["kick"] = T(d["kick"], 52, WHITE, "muktab"); A["head"] = T(d["head"], 104, TXT, "muktab", maxw=tw)
            A["note"] = [T(s, 30, INK, "interb") for s in ("\u20b949,999 debited", "\u20b925,000 debited")]
        elif k == "title":
            A["t1"] = T(d["t1"], 190 if not VERT else 150, TXT, "interb", maxw=W - 160); A["t2"] = T(d["t2"], 72, ACC if DARK else IND, "muktab")
        elif k == "news":
            A["big"] = T(d["big"], 96, INK, "muktab"); A["head"] = T(d["head"], 80, TXT, "muktab", maxw=tw); A["sub"] = T(d["sub"], 50, TXT2, "muktab", maxw=tw)
            A["cal"] = shadow_card(620, 300, 30)
            A["ph"], A["tg"] = phone(d.get("screen", "pin"), d)
        elif k == "sos":
            A["badge"] = badge(d["n"], GRN); A["lab"] = T(d.get("lab") or "नियम %d" % d["n"], 40, GRN)
            A["head"] = T(d["head"], 84, TXT, "muktab", maxw=tw); A["sub"] = T(d["sub"], 46, TXT2, "muktab", maxw=tw)
            A["digits"] = [T(s, 92, INK, "interb") for s in ("1", "19", "193", "1930")]
        elif k == "outro":
            A["q"] = T(d["q"], 92, TXT, "muktab", maxw=W - 240); A["gf"] = T("GLOBAL FUNN", 150 if not VERT else 120, BRAND, "rozha", maxw=W - 160)
            A["subt"] = T("SUBSCRIBE", 50, WHITE, "interb"); A["share"] = T("SHARE", 50, WHITE, "interb")
        parts = [p.strip() for p in voice.replace("।", "।|").replace(",", ",|").replace("?", "?|").split("|") if p.strip()]
        tot = sum(len(p) for p in parts); acc = 0; self.subs = []
        speech = dur - (1.4 if k in ("title", "hook") else .8)
        for p in parts:
            st = .4 + acc / tot * speech; acc += len(p); en = .4 + acc / tot * speech
            self.subs.append((st, en, T(p.rstrip(",").strip(), 42, WHITE, maxw=W - 260)))

    # ---- layout helpers
    def phone_at(self):
        return ((W * .72, H * .47, .98) if not VERT else (W / 2, H * .565, 1.0))

    def text_x(self, w):
        return (130 + w / 2) if not VERT else W / 2

    def draw(self, f, gt, ctx):
        t = f / FPS; k, d, A = self.k, self.d, self.A; dur = self.dur
        img = BG.copy(); e = ease(min(1, t / .5)); out = ease(max(0, (t - dur + .3) / .3))
        # rule progress dots
        if ctx["rule"] is not None and k in ("tip", "sos", "news"):
            NR = getattr(m, 'NRULES', 7)
            for j in range(NR):
                x = (W - NR * 46) / 2 + j * 46 + 23 if VERT else 130 + j * 46; y = 70
                on = j + 1 <= ctx["rule"]; cv2.circle(img, (int(x), y), 15 if j + 1 == ctx["rule"] else 11, ((ACC if DARK else IND) if on else ((50, 62, 78) if DARK else (205, 210, 225))), -1, cv2.LINE_AA)
        if "ph" in A:
            px, py, s = self.phone_at(); sl = (1 - e) * (500 if not VERT else 700)
            bob = math.sin(gt * 1.6) * 6
            pyy = py + (sl if VERT else 0) + bob + out * 40; pxx = px + (0 if VERT else sl)
            blit(img, A["ph"], pxx, pyy, 1 - out, s * (.92 + .08 * e))
            P = lambda x, y: (pxx + (x - PW / 2) * s, pyy + (y - PH / 2) * s)
            tg = A["tg"]
            if k == "hook" and d.get("screen", "alert") == "alert":  # balance draining notifications
                bal = int(74999 * max(0, 1 - ease(max(0, (t - .8) / 2.2))))
                c = shadow_card(int(SW * s) - 40, 150, 26); blit(img, c, *P(PW / 2, SY0 + 260), a=e)
                blit(img, T("Bank balance", 28, SOFT, "interb"), *P(PW / 2, SY0 + 220), a=e)
                blit(img, T("\u20b9%s" % f"{bal:,}", 72, RED if bal < 30000 else INK, "muktab"), *P(PW / 2, SY0 + 285), a=e)
                for j, nt in enumerate(A["note"]):
                    ap = ease((t - 1.0 - j * .9) / .35)
                    if ap > 0:
                        c = shadow_card(int(SW * s) - 60, 90, 22, (255, 240, 241)); cx_, cy_ = P(PW / 2, SY0 + 430 + j * 130)
                        blit(img, c, cx_, cy_ - (1 - ap) * 40, ap); blit(img, nt, cx_, cy_ - (1 - ap) * 40, ap)
            if "box" in tg and t > dur * .35:
                x0, y0 = P(tg["box"][0], tg["box"][1]); x1, y1 = P(tg["box"][2], tg["box"][3])
                pp = ease((t - dur * .35) / .4); col = RED if d.get("verdict") == "scam" or (k == "news" and d.get("cross", True)) else GRN
                rrect(img, x0 - 6, y0 - 6, x0 + (x1 - x0 + 12) * pp - 6, y1 + 6, 20, col, 5)
            if "tap" in tg and (k != "hook" or d.get("screen") != "alert"):
                tc = (dur * .22) % 2.2 if k != "sos" else 0
                for j in range(3 if k != "sos" else 0):
                    tt = t - (dur * .2 + j * 2.4)
                    if 0 < tt < 1.2:
                        x, y = P(*tg["tap"]); r = 20 + tt * 70
                        cv2.circle(img, (int(x), int(y)), int(r), ACC, 4, cv2.LINE_AA); cv2.circle(img, (int(x), int(y)), 18, ACC, -1, cv2.LINE_AA)
        if k == "tip":
            bx = 130 + 75 if not VERT else W / 2; by = 230 if not VERT else 210
            blit(img, A["badge"], bx - (1 - e) * 200, by, e, .7 + .3 * e)
            lx = (bx + 100 + A["lab"].shape[1] / 2) if not VERT else W / 2; blit(img, A["lab"], lx, by if not VERT else by + 110, e)
            hy = 470 if not VERT else 420; e2 = ease((t - .25) / .5)
            blit(img, A["head"], self.text_x(A["head"].shape[1]), hy + (1 - e2) * 40, e2 * (1 - out))
            e3 = ease((t - .5) / .5); blit(img, A["sub"], self.text_x(A["sub"].shape[1]), hy + A["head"].shape[0] / 2 + 70 + (1 - e3) * 30, e3 * (1 - out))
            if A["path"] is not None:
                e4 = ease((t - .9) / .5); pw_ = A["path"].shape[1] + 50; ph_ = A["path"].shape[0] + 24
                px_ = self.text_x(pw_); py_ = hy + A["head"].shape[0] / 2 + 70 + A["sub"].shape[0] / 2 + 70
                if e4 > 0:
                    rrect(img, px_ - pw_ / 2, py_ - ph_ / 2, px_ - pw_ / 2 + pw_ * e4, py_ + ph_ / 2, ph_ / 2, (20, 52, 50) if DARK else (225, 240, 250))
                    blit(img, A["path"], px_, py_, e4)
            st = dur * .55
            if t > st:
                pp = min(1, (t - st) / .22); sc = 1.6 - .6 * ease(pp)
                sx, sy = ((770, 250) if A['path'] is not None else (self.text_x(560), 860)) if not VERT else (W / 2 + 150, H * .73)
                blit(img, A["stamp"], sx, sy, pp * (1 - out), sc)
        elif k == "hook":
            pill_w = A["kick"].shape[1] + 70; kx = 130 + pill_w / 2 if not VERT else W / 2; ky = 260 if not VERT else 230
            sh = int(8 * math.sin(t * 40) * max(0, 1 - t / .6))
            rrect(img, kx - pill_w / 2 + sh, ky - 45, kx + pill_w / 2 + sh, ky + 45, 45, RED); blit(img, A["kick"], kx + sh, ky, e)
            e2 = ease((t - .3) / .6); blit(img, A["head"], self.text_x(A["head"].shape[1]), (560 if not VERT else 470) + (1 - e2) * 50, e2 * (1 - out))
        elif k == "title":
            e2 = ease((t - .2) / .5); cy = H / 2 - 60
            blit(img, A["t1"], W / 2, cy - (1 - e) * 60, e, .9 + .1 * e)
            bw = A["t1"].shape[1] * e2; cv2.rectangle(img, (int(W / 2 - A["t1"].shape[1] / 2), int(cy + 110)), (int(W / 2 - A["t1"].shape[1] / 2 + bw), int(cy + 124)), ACC, -1)
            blit(img, A["t2"], W / 2, cy + 210 + (1 - e2) * 30, e2)
            TN = getattr(m, 'TITLE_N', 7)
            for j in range(TN):
                a_ = ease((t - .4 - j * .08) / .3); x = W / 2 + (j - (TN - 1) / 2) * 120
                cv2.circle(img, (int(x), int(cy + 340)), int(36 * a_), (IND if j % 2 == 0 else ACC), -1, cv2.LINE_AA)
                if a_ > .5:
                    blit(img, T(str(j + 1), 40, WHITE, "interb"), x, cy + 340, a_)
        elif k == "news":
            cx, cy = (130 + 310, 330) if not VERT else (W / 2, 380)
            blit(img, A["cal"], cx, cy - (1 - e) * 60, e)
            cv2.rectangle(img, (int(cx - 310), int(cy - 150 - (1 - e) * 60)), (int(cx + 310), int(cy - 60 - (1 - e) * 60)), d.get("calcol", RED), -1)
            blit(img, T(d.get("cal", "NPCI नियम"), 40, WHITE, "muktab"), cx, cy - 105 - (1 - e) * 60, e)
            blit(img, A["big"], cx, cy + 40 - (1 - e) * 60, e)
            e2 = ease((t - .4) / .5); hy = 640 if not VERT else 680
            blit(img, A["head"], self.text_x(A["head"].shape[1]), hy + (1 - e2) * 40, e2 * (1 - out))
            blit(img, A["sub"], self.text_x(A["sub"].shape[1]), hy + 110 + (1 - e2) * 40, e2 * (1 - out))
            if t > dur * .4 and d.get("cross", True):  # big cross on collect request
                px, py, s = self.phone_at(); pp = ease((t - dur * .4) / .4); L = 170 * s
                for a0, b0 in (((-1, -1), (1, 1)), ((1, -1), (-1, 1))):
                    p0 = (int(px + a0[0] * L), int(py - 120 + a0[1] * L)); p1 = (int(px + a0[0] * L + (b0[0] - a0[0]) * L * pp), int(py - 120 + a0[1] * L + (b0[1] - a0[1]) * L * pp))
                    cv2.line(img, p0, p1, RED, 22, cv2.LINE_AA)
                blit(img, stamp("बंद", RED), px, py + 120, pp)
        elif k == "sos":
            bx = 205 if not VERT else W / 2; by = 230 if not VERT else 200
            blit(img, A["badge"], bx, by, e, .7 + .3 * e); blit(img, A["lab"], (bx + 100 + A["lab"].shape[1] / 2) if not VERT else W / 2, by if not VERT else by + 110, e)
            e2 = ease((t - .25) / .5); hy = 470 if not VERT else 420
            blit(img, A["head"], self.text_x(A["head"].shape[1]), hy + (1 - e2) * 40, e2 * (1 - out))
            blit(img, A["sub"], self.text_x(A["sub"].shape[1]), hy + A["head"].shape[0] / 2 + 70, e2 * (1 - out))
            px, py, s = self.phone_at(); n_ = min(4, max(0, int((t - .8) / .45) + 1)) if t > .8 else 0
            if n_:
                blit(img, A["digits"][n_ - 1], px, py - PH * s / 2 + 200 * s)
            if t > 3:
                pr = (t * 1.5) % 1; x, y = px, py - PH * s / 2 + 760 * s
                cv2.circle(img, (int(x), int(y)), int(50 * s + pr * 60), GRN, 4, cv2.LINE_AA)
        elif k == "outro":
            e2 = ease((t - .3) / .5); cy = H * .3 if not VERT else H * .3
            blit(img, A["q"], W / 2, cy - (1 - e) * 50, e)
            blit(img, A["gf"], W / 2, cy + 230, e2, .85 + .15 * e2)
            for j, (lab, col) in enumerate(((A["share"], GRN), (A["subt"], RED))):
                a_ = ease((t - .8 - j * .3) / .4); x = W / 2 + (j - .5) * (440 if not VERT else 460); y = cy + 450
                pul = 1 + .04 * math.sin(t * 5) if t > 2 else 1
                rrect(img, x - 200 * pul, y - 55 * pul, x + 200 * pul, y + 55 * pul, 55, col); blit(img, lab, x, y, a_)
        # subtitles
        for st, en, s_ in self.subs:
            if st <= t < en:
                a_ = min(1, (t - st) / .12, (en - t) / .12); y = H - (80 if not VERT else 300)
                w_, h_ = s_.shape[1] + 50, s_.shape[0] + 26
                ov = img[int(y - h_ / 2):int(y + h_ / 2), int(W / 2 - w_ / 2):int(W / 2 + w_ / 2)]
                if ov.size:
                    ov[:] = (ov.astype(np.uint16) * 60 // 255 + np.array(INK, np.uint16) * 195 // 255).astype(np.uint8)
                blit(img, s_, W / 2, y, a_)
        # tiny brand bug
        blit(img, ctx["bug"], W - 150, 60 if not VERT else 90, .85)
        if t < .12 and self.i > 0:  # white flash cut
            img = cv2.addWeighted(img, t / .12, np.full_like(img, 255), 1 - t / .12, 0)
        return img


def main(stills=False):
    voices, durs = [], []
    for i in range(len(m.S)):
        a, sr = sf.read(f"{m.WORK}/v{i:02d}.wav"); voices.append(a.astype(np.float32))
        durs.append(len(a) / SR + (1.4 if m.S[i][1] in ("title", "hook") else .8))
    durs[-1] += 2.0
    scenes = [Scene(i, v, k, d, du) for i, ((v, k, d), du) in enumerate(zip(m.S, durs))]
    total = sum(durs)
    n = int((total + 1) * SR); mix = M.music(total + 1)[:n] * .30; t0 = 0.0
    for i, (a, du) in enumerate(zip(voices, durs)):
        s0 = int((t0 + .4) * SR); mix[s0:s0 + len(a)] += a[:max(0, n - s0)] * 1.25
        w = M.whoosh(); ws = max(0, int((t0 - .3) * SR)); mix[ws:ws + len(w)] += w[:max(0, n - ws)] * .25
        if m.S[i][1] == "tip":  # stamp thud
            ln = int(.25 * SR); tt = np.arange(ln) / SR
            hit = (np.sin(2 * np.pi * 85 * tt) * np.exp(-tt * 22) * .5 + rng.normal(0, 1, ln) * np.exp(-tt * 60) * .15).astype(np.float32)
            s1 = int((t0 + du * .55) * SR); mix[s1:s1 + ln] += hit[:max(0, n - s1)]
        t0 += du
    mix /= np.abs(mix).max() / .9
    wav = f"{m.WORK}/mix.wav"; sf.write(wav, mix, SR)
    out = os.environ.get("GF_OUT", "/data/out") + f"/{m.OUTNAME}.mp4"
    if not stills:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    bug = T("GLOBAL FUNN", 34, BRAND, "rozha"); gt0 = 0.0; ctx = {"total": total, "bug": bug, "rule": None}
    for si, sc in enumerate(scenes):
        nf = int(sc.dur * FPS); ctx["rule"] = sc.d.get("n") or ctx["rule"] or (6 if sc.k == "news" else None)
        if sc.k == "news":
            ctx["rule"] = sc.d.get("rule_at", 6)
        for f in (range(nf) if not stills else [int(nf * .8)]):
            img = sc.draw(f, gt0 + f / FPS, ctx)
            if stills:
                cv2.imwrite(f"{m.WORK}/S_{si:02d}.jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])
            else:
                ff.stdin.write(img.tobytes())
        gt0 += sc.dur
    if not stills:
        ff.stdin.close(); ff.wait(); print("DONE", out, round(total, 1))


if __name__ == "__main__":
    main("--stills" in sys.argv)

import os, sys, tempfile
os.environ.setdefault("GF_DATA", tempfile.mkdtemp()); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pytest


@pytest.fixture
def P(monkeypatch, tmp_path):
    import aiart, products
    monkeypatch.setattr(aiart, "CACHE", str(tmp_path)); monkeypatch.setattr(products, "USED", str(tmp_path / "u/used.json")); return products


def proj(n=6, t="A vs B"): return {"title": t, "desc": "d", "style": "tech", "scenes": [{"kind": "scene", "say": f"s{i}", "art": "a smiling woman in a market"} for i in range(n)]}
def im(v): a = np.full((900, 900, 3), 250, np.uint8); a[100:800, 300:600] = (v, 40, 200 - v); return a


def test_each_line_shows_the_product_it_speaks_of(P, monkeypatch):
    monkeypatch.setattr(P, "subjects", lambda p, t: (["Maker A1", "Maker B2"], {i: (i // 3, "") for i in range(6)}))
    d = P.dress(proj(), "A vs B", find=lambda n: [(im(20 if "A1" in n else 180), "maker.com")]); arts = [s["art"] for s in d["scenes"]]
    assert all(a.startswith("media:m_") for a in arts) and not set(arts[:3]) & set(arts[3:]) and "maker.com" in d["desc"] and d["style"] == "object"


def test_no_real_photo_no_video(P, monkeypatch):
    monkeypatch.setattr(P, "subjects", lambda p, t: (["Maker A1"], {}))
    with pytest.raises(P.Missing): P.dress(proj(), "Maker A1 review", find=lambda n: [])
    monkeypatch.setattr(P, "subjects", lambda p, t: ([], {}))
    with pytest.raises(P.Missing): P.dress(proj(), "Best phones under 15000", find=lambda n: [])


def test_a_photo_is_never_used_in_two_videos(P, monkeypatch):
    import cv2
    monkeypatch.setattr(P, "sharp", lambda im: True)
    monkeypatch.setattr(P, "subjects", lambda p, t: ([], {i: (-1, "SIM card") for i in range(6)})); monkeypatch.setattr(P, "_get", lambda u, *a, **k: cv2.imencode(".png", im(int(u[-2:]) * 9))[1].tobytes())
    pool = [(f"http://x/{i:02d}", "c") for i in range(6)]; a = P.dress(proj(3, "SIM card"), "SIM safety", still=lambda q, ok, n: pool); b = P.dress(proj(3, "SIM card"), "SIM swap", still=lambda q, ok, n: pool)
    real = lambda p: {s["art"] for s in p["scenes"] if s["art"].startswith("media:")}
    assert real(a) and real(b) and not real(a) & real(b)
    c = P.dress(proj(3, "SIM card"), "SIM again", still=lambda q, ok, n: pool); assert not real(c) and all("woman" not in s["art"] for s in c["scenes"])


@pytest.mark.parametrize("name,text,ok", [("Nothing Phone 4c", "https://in.nothing.tech/products/phone-4c", True), ("Nothing Phone 4c", "Nothing Phone (4a) Pro", False), ("Samsung Galaxy M17 5G", "galaxy-m17 pro", False),
                                          ("POCO M8x 5G", "POCO M8 5G", False), ("Redmi Pad 2 Pro", "Redmi Pad 2", False), ("Redmi Pad 2", "Redmi Pad 2 Pro", False)])
def test_another_version_is_another_product(P, name, text, ok): assert P.names(name, text) is ok


def test_every_written_topic_becomes_a_film():
    import glob, importlib, funncut
    d = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/topics"; sys.path.insert(0, d)
    for f in glob.glob(d + "/t_*.py"): p = funncut.topic_project(importlib.import_module(os.path.basename(f)[:-3])); assert len(p["scenes"]) >= 4 and p["style"] == "object"


def test_one_bad_byte_does_not_lose_the_national_feed():
    import newsdesk
    bad = "<rss><channel><item><title>\u0926\u0947\u0936 \u0915\u0940 \u0916\u092c\u0930 - X</title><link>l</link></item><item><title>A & B \x01</title></item></channel></rss>".encode() + b"\xff"
    assert len(newsdesk.items_of(bad)) == 2


def test_dhanbad_is_its_own_part_and_no_subject_starves():
    import newsdesk as n
    assert n.place_cat("देश", "झरिया में आग") == "धनबाद" and n.place_cat("देश", "रांची में बैठक") == "झारखंड" and n.place_cat("खेल", "भारत जीता") == "खेल"
    pool = [{"cat": "देश", "i": i} for i in range(20)] + [{"cat": c, "i": 0} for c in ("धनबाद", "खेल", "टेक")]; out = n.balanced(pool, [], 8)
    assert {"धनबाद", "खेल", "टेक"} <= {x["cat"] for x in out} and len(out) == 8


def test_blurred_pictures_are_left_out(P):
    import cv2
    a = np.random.default_rng(1).integers(0, 255, (700, 1200, 3), np.uint8); assert P.sharp(a) and not P.sharp(cv2.GaussianBlur(a, (0, 0), 14))


@pytest.mark.parametrize("d", [{"products": ["A One 1", "B Two 2"], "scenes": [{"i": 0, "p": 0, "thing": "phone"}, {"i": 1, "p": 1}]}, [{"products": ["A One 1", "B Two 2"]}, {"scenes": [{"i": "0", "p": "0", "thing": "phone"}, {"i": 1, "p": "B Two 2"}]}],
                              {"products": [{"name": "A One 1"}, {"name": "B Two 2"}], "scenes": {"0": {"p": 0, "thing": "phone"}, "1": {"p": 1}}}])
def test_every_shape_of_answer_is_understood(P, d): assert P.read_answer(d, 2) == (["A One 1", "B Two 2"], {0: (0, "phone"), 1: (1, "")})


def test_an_empty_answer_asks_again_and_never_drops_the_topic(P, monkeypatch):
    import llm
    t = "Samsung Galaxy M17 5G vs OPPO K14x 5G | ₹20,000 ke andar"; assert P.versus(t) == ["Samsung Galaxy M17 5G", "OPPO K14x 5G"] and P.versus("Best phones vs price") == []
    good = {"products": P.versus(t), "scenes": [{"i": i, "p": i // 3} for i in range(6)]}; a = iter([{}, good]); monkeypatch.setattr(llm, "ask_json", lambda *x, **k: next(a))
    pr, m = P.subjects(proj(6, t), t); assert pr == P.versus(t) and m[5][0] == 1
    monkeypatch.setattr(llm, "ask_json", lambda *x, **k: {})
    with pytest.raises(RuntimeError) as e: P.subjects(proj(6, t), t)
    assert not isinstance(e.value, P.Missing)


def test_a_busy_photo_site_is_asked_again_and_one_bad_photo_does_not_stop_the_rest(P, monkeypatch):
    import urllib.error, llm
    naps = []; monkeypatch.setattr(P.time, "sleep", naps.append); a = iter([urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "7"}, None), b"ok"])
    def g(u):
        x = next(a)
        if isinstance(x, Exception): raise x
        return x
    monkeypatch.setattr(P, "_get", g); assert P.fetch("https://a.org/x.jpg") == b"ok" and 7 in naps
    assert "iiurlwidth=1920" in open(P.__file__, encoding="utf-8").read()


def test_only_gadget_topics_get_their_photos_again(P):
    import inspect, runner
    s = inspect.getsource(runner.redress_waiting); assert 'kind.get(i, "gf") != "gf"' in s


def test_one_photo_gives_several_different_looks_and_a_slow_site_drops_nothing(P, monkeypatch):
    im = np.full((1400, 1000, 3), 245, np.uint8); rng = np.random.default_rng(1); im[200:1200, 300:700] = (60, 40, 30); im[260:420, 340:500] = rng.integers(0, 255, (160, 160, 3))
    v = P.parts(im); pics = [x if c is None else P.canvas(x, s, c) for x, c, s in v]; assert len(v) == 4 and all(p.shape == (P.H, P.W, 3) for p in pics)
    assert all(np.abs(a.astype(int) - b).mean() > 4 for i, a in enumerate(pics) for b in pics[i + 1:])
    import llm
    t = "Samsung Galaxy M17 5G vs OPPO K14x 5G"; monkeypatch.setattr(llm, "ask_json", lambda *a, **k: {"products": P.versus(t), "scenes": [{"i": i, "p": 0} for i in range(4)]})
    def find(name): P.SLOW.append("samsung.com"); return []
    with pytest.raises(P.Later): P.dress(proj(4, t), t, find=find, still=lambda *a: [])
    with pytest.raises(P.Missing): P.dress(proj(4, t), t, find=lambda n: [], still=lambda *a: [])


def test_the_screen_shows_only_details_spoken_in_the_line(P, monkeypatch):
    say = "इसमें 5000mAh की बैटरी है, और साथ में पचास मेगापिक्सल का कैमरा मिलता है।"
    assert P.spec_of("5000mAh की बैटरी", say) and P.spec_of("पचास मेगापिक्सल का कैमरा", say) and not P.spec_of("6000mAh की बैटरी", say) and not P.spec_of("108MP कैमरा", say)


def test_a_real_product_is_never_bent(monkeypatch):
    import film
    d = np.zeros((270, 480), np.float32); d[:, 200:] = 1; monkeypatch.setattr(film, "depth_of", lambda im: d)
    im = np.zeros((768, 1344, 3), np.uint8); im[:, ::16] = 255; mv = ("t", 1.05, 1.05, -.8, .8, .9, -.7, .9, 0, 0)
    edge = lambda pl: np.ptp([int(np.argmax(r > 128)) for r in film.camera(pl, mv, 0.0, 1.0)[::30, 300:, 1]])
    mood = "tech0"; assert film.Plate(im, 640, 360, mood, im, rigid=True).flat and not film.Plate(im, 640, 360, mood, im).flat and edge(film.Plate(im, 640, 360, mood, im, rigid=True)) <= 1


def test_a_script_that_claims_an_unboxing_is_refused(P):
    p = proj(2, "Nothing Phone 4c Review"); p["desc"] = ""; p["scenes"][0]["say"] = "आज हम करेंगे इसकी अनबॉक्सिंग"; assert P.false_claim(p)
    p["scenes"][0]["say"] = "हमने टेस्ट नहीं किया, यह छपी जानकारी की तुलना है"; assert not P.false_claim(p)

"""film engine: scenes on time, words cut readably, right mood, safe fallback rules"""
import os, sys, types
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import film


def proj(n=12, **k):
    return dict(title="t", channel=k.pop("channel", "GLOBAL FUNN"), style=k.pop("style", "tech"), voice="female", speed=1, thumb_text="t",
                scenes=[dict(kind="scene", say="एक दो तीन।", art=f"a{i}", dur=4) for i in range(n)])


def test_timeline_is_continuous_and_voice_fits():
    tl, total = film.timeline(proj(), lambda t, v: np.zeros(film.SR * 5, np.float32)); t = 0
    for e in tl:
        assert abs(e["t0"] - t) < 1e-6 and e["dur"] >= 5 and e["n"] == round(e["dur"] * film.FPS); t += e["dur"]
        assert e["shots"][0][0] == 0 and abs(e["shots"][-1][1] - e["dur"]) < 1e-6
    assert abs(total - t) < 1e-6 and tl[-1]["last"]


def test_long_lines_become_several_shots():
    s = film.shots_of(21, 4); assert len(s) == 5 and len({x[2][0] for x in s}) >= 3 and all(b - a > 2 for a, b, _ in s)


def test_phrases_cover_all_words_in_time():
    say = "यह पहला वाक्य है। " * 12; p = film.phrases(say, 30); assert " ".join(x for _, _, x in p).split() == say.split() and abs(p[-1][1] - 30) < 1e-6 and all(len(x) <= 45 for _, _, x in p)


def test_moods():
    m = lambda c, s="cinematic": film.mood_of(dict(channel=c, style=s))
    assert m("Global Gaming") == "gaming" and m("Julie Kitchen") == "warm" and m("Julie Travel") == "travel" and m("GLOBAL FUNN", "tech") == "tech" and m("x", "bhakti") == "bhakti" and m("x", "stickman") == "comedy"


def test_wanted(monkeypatch):
    monkeypatch.delenv("FILM", raising=False); monkeypatch.setattr(os, "cpu_count", lambda: 4); assert film.wanted(proj())
    monkeypatch.setattr(os, "cpu_count", lambda: 1); assert not film.wanted(proj())
    monkeypatch.setenv("FILM", "1"); assert film.wanted(proj())
    p = proj(); p["scenes"][0]["art"] = "video:x"; assert not film.wanted(p)
    p = proj()
    for s in p["scenes"][:8]: s["art"] = ""
    assert not film.wanted(p)


def test_series_episode():
    ep = types.SimpleNamespace(TITLE="T", CHANNEL="Julie Bhakti Sagar", SCENES=[dict(kind="route", title="r", items=[("bus", "बस")], say="s"), dict(say="a", art="b"), dict(kind="outro", say="c")])
    p = film.from_episode(ep); assert [s["kind"] for s in p["scenes"]] == ["card", "scene", "scene"] and p["scenes"][0]["items"] == ["बस"] and film.mood_of(p) == "bhakti"


def test_score_and_places():
    x = film.score("tech", 20, 3); assert len(x) == 20 * film.SR and np.isfinite(x).all() and np.abs(x).max() > .05
    for k, _ in film.PLACES: assert np.isfinite(film.ambience(k, film.SR * 3, 1)).all()


def test_styles_keep_people_dressed_and_faces_visible():
    import funncut
    for k in ("cinematic", "tech", "bhakti"): assert "clothe" in funncut.STYLES[k] and "skin" not in funncut.STYLES[k]
    dark = np.full((108, 192, 3), 40, np.uint8); assert film.grade(dark, "tech").mean() > 60

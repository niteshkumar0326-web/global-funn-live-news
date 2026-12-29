from test_line_up import env  # noqa: F401


def test_refused_thumbnail_is_tried_again(env, monkeypatch):
    r, P = env; import os
    os.makedirs(f"{P.OUT}/a", exist_ok=True); open(f"{P.OUT}/a/t.jpg", "w").write("x")
    at = P.now().isoformat(timespec="minutes")
    for slot in ("tv", "tv", "gf"): P.add_post({"slot": slot, "src": "a/video.mp4", "title": slot, "publish_at": at})
    ps = P.posts()
    for i, p in enumerate(ps): p.update(status="uploaded", yt_id=f"v{i}", thumb="a/t.jpg", thumb_note="403", uploaded_at=at)
    P._save("posts.json", ps); calls = []
    monkeypatch.setattr(P, "set_thumb", lambda s, v, t: calls.append(v) or ("no" if s == "tv" else ""))
    assert P.thumb_retry() == 1 and calls == ["v0", "v2"]
    assert [p.get("thumb_note") for p in P.posts()] == ["no", "403", None]
    monkeypatch.setattr(P, "set_thumb", lambda s, v, t: ""); assert P.thumb_retry() == 2 and P.thumb_retry() == 0


def test_temples_only_in_devotional_videos():
    import funncut
    f = lambda ch, t: funncut.devotional({"channel": ch, "title": t, "tags": []})
    assert not f("Global Gaming", "Minecraft Ki Kahani") and not f("julie kitchen", "Dal Tadka Recipe")
    assert not f("GLOBAL FUNN Tech AI", "Digital arrest scam")
    assert f("GLOBAL FUNN Bhakti", "x") and f("julie travel", "Kedarnath Mandir")


def test_no_temple_drawn_when_switched_off(monkeypatch):
    import pytest; pytest.importorskip("cairocffi"); import katha; cairo = katha.cairo
    def px(on):
        monkeypatch.setattr(katha, "TEMPLES", on); sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, 720)
        katha.set_draw(cairo.Context(sf), "night", 0, 0); return bytes(sf.get_data())
    assert px(True) != px(False)

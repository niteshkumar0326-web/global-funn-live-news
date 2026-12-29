import os, sys, datetime, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k, v in (("GF_DATA", str(tmp_path)), ("GF_APP", HERE), ("GF_TOPICS", HERE + "/topics"), ("STUDIO_PIN", "")): monkeypatch.setenv(k, v)
    for m in ("pulse", "runner"): monkeypatch.delitem(sys.modules, m, raising=False)
    import runner
    P = runner.pulse
    P._save("channels.json", [{"slot": "gf", "name": "GLOBAL FUNN"}, {"slot": "mv", "name": "Global Movie"}, {"slot": "tv", "name": "julie travel"}, {"slot": "jc", "name": "Julie Comedy"}])
    for s in ("gf", "mv", "tv", "jc"): P._save(f"tokens/{s}.json", {"refresh_token": "x", "channel_id": s, "title": s})
    yield runner, P
    for m in ("pulse", "runner"): sys.modules.pop(m, None)


def tid(runner, kind): return next(t["id"] for t in runner.fc_topics() if t["ch"] == kind)


def test_each_video_lands_on_its_own_channel(env):
    r, P = env; far = "2099-01-01T10:00+05:30"
    ajab, travel = "fc-auto" + tid(r, "ajab"), "fc-auto" + tid(r, "travel")
    for src, slot in ((ajab, "gf"), (travel, "gf"), ("fc-rv1", "gf"), ("battery", "jc"), ("show-jc-2026-12-28-0", "gf"), ("handmade", "gf")):
        P.add_post({"slot": slot, "src": src + "/video.mp4", "title": src, "publish_at": far})
    r.line_up()
    assert {p["title"]: p["slot"] for p in P.posts()} == {travel: "tv", "fc-rv1": "mv", "battery": "gf", "show-jc-2026-12-28-0": "jc", "handmade": "gf"}
    P.add_post({"slot": "jc", "src": "battery/short.mp4", "title": "own choice", "publish_at": far}); r.line_up()
    assert P.posts()[-1]["slot"] == "jc"  # runs once: a later choice by the owner stays


def test_only_a_new_channels_first_videos_are_moved_up(env, monkeypatch):
    r, P = env; monkeypatch.setattr(P, "now", lambda: datetime.datetime(2026, 12, 29, 12, 0, tzinfo=P.IST))
    late = "2026-12-29T19:00+05:30"
    P.add_post({"slot": "gf", "src": "a/video.mp4", "title": "old", "status": "uploaded", "publish_at": late})
    for slot in ("gf", "tv"):
        for kind in ("long", "short"): P.add_post({"slot": slot, "kind": kind, "src": "b/x.mp4", "title": slot + kind, "publish_at": late})
    r.first_videos_now(); at = {p["title"]: p["publish_at"][11:16] for p in P.posts()}
    assert at["tvlong"] == "12:00" and at["tvshort"] == "12:30" and at["gflong"] == at["gfshort"] == "19:00"


def test_public_channel_overview(env):
    r, P = env; P.add_post({"slot": "tv", "src": "a/v.mp4", "title": "secret plan", "publish_at": "2099-01-01T10:00+05:30"})
    c = r._channels_public(); assert c[2]["connected"] and c[2]["scheduled"] == 1 and c[2]["uploaded"] == 0 and "secret" not in str(c) and "refresh" not in str(c)

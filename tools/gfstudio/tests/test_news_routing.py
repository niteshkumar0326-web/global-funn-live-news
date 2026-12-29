import json, os, sys, types, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("GF_DATA", str(tmp_path))
    for m in ("pulse", "livetv"): monkeypatch.delitem(sys.modules, m, raising=False)
    import pulse, livetv
    os.makedirs(livetv.LIVE, exist_ok=True)
    monkeypatch.setattr(livetv.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0))
    pulse._save("channels.json", [{"slot": "gf", "name": "GLOBAL FUNN", "autoplan": True}])
    pulse._save("tokens/gf.json", {"refresh_token": "x", "channel_id": "UCLXPISTr2HJnusqycn4Wyog"})
    open(livetv.LIVE + "/fresh.mp4", "w").write("v"); open(livetv.LIVE + "/uploaded_ids.json", "w").write("[]")
    json.dump({"fresh": {"t": __import__("time").time(), "minutes": 9, "count": 9, "made": "a", "heads": ["h"], "title": "t"}}, open(livetv.LIVE + "/status.json", "w"))
    yield pulse, livetv
    for m in ("pulse", "livetv"): sys.modules.pop(m, None)


def connect(pulse, cid): pulse._save("tokens/gn.json", {"refresh_token": "x", "channel_id": cid})


def test_no_news_anywhere_until_the_news_channel_is_connected(env):
    pulse, tv = env
    tv.ensure_news_channel(); assert [c["slot"] for c in pulse.slots()] == ["gf", "gn"]
    tv.upload_bulletin(); assert pulse.posts() == [] and not tv._uploads_on()
    connect(pulse, "UCLXPISTr2HJnusqycn4Wyog"); assert tv.news_slot() is None  # wrong account picked while connecting


def test_bulletin_goes_to_the_news_channel_once_connected(env):
    pulse, tv = env
    tv.ensure_news_channel(); connect(pulse, tv.NEWS_CHANNEL_ID); assert tv._uploads_on()
    tv.upload_bulletin(); assert [p["slot"] for p in pulse.posts()] == ["gn"]


def test_planned_news_leaves_global_funn_and_tech_posts_stay(env):
    pulse, tv = env
    for src in ("news-1/video.mp4", "battery/video.mp4"): pulse.add_post({"slot": "gf", "src": src, "title": "t", "publish_at": "2099-01-01T00:00+05:30"})
    tv.divert_news(); assert [p["src"] for p in pulse.posts()] == ["battery/video.mp4"]
    pulse.add_post({"slot": "gf", "src": "news-2/video.mp4", "title": "t", "publish_at": "2099-01-01T00:00+05:30"})
    tv.ensure_news_channel(); connect(pulse, tv.NEWS_CHANNEL_ID); tv.divert_news()
    assert {p["src"]: p["slot"] for p in pulse.posts()} == {"battery/video.mp4": "gf", "news-2/video.mp4": "gn"}


def test_uploader_refuses_news_on_global_funn(env):
    pulse, tv = env
    os.makedirs(pulse.OUT + "/news-1"); open(pulse.OUT + "/news-1/video.mp4", "w").write("v")
    with pytest.raises(RuntimeError, match="Live News"): pulse.upload({"slot": "gf", "src": "news-1/video.mp4", "title": "t", "kind": "long"})


def test_one_bulletin_per_upload_until_the_stream_runs(monkeypatch):
    import livetv
    cfg = {}; monkeypatch.setattr(livetv.pulse, "settings", lambda: cfg)
    assert livetv._every_min() == 120
    cfg["news_upload_hours"] = "4"; assert livetv._every_min() == 240
    cfg["yt_stream_key"] = "k"; assert livetv._every_min() == 30


def test_old_or_already_uploaded_bulletin_stays_home(tmp_path, monkeypatch):
    import json, time, livetv
    monkeypatch.setattr(livetv.pulse, "settings", lambda: {})
    f = tmp_path / "u.json"; f.write_text(json.dumps(["a", "b"])); now = time.time()
    assert livetv._old_news({"ids": ["a", "b"], "t": now}, str(f))
    assert livetv._old_news({"ids": ["c"], "t": now - 9 * 3600}, str(f))
    assert not livetv._old_news({"ids": ["b", "c"], "t": now}, str(f))

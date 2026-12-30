from test_line_up import env  # noqa: F401
from test_limits import run_publisher, add


def test_movie_channel_uploads_reviews_only(env, monkeypatch):
    r, P = env; monkeypatch.setattr(P, "reviews_only", lambda: True)
    for slot, src in (("mv", "toonfilm-2026-12-30"), ("mv", "fc-rv1b"), ("mv", "fc-auto1"), ("mv", "f001_cbfc"), ("mv", "movie_1"), ("mv", "byhand"), ("gf", "fc-auto2"), ("jc", "show-jc-1")): add(P, slot, src)
    assert run_publisher(P, monkeypatch, {}) == [("mv", "fc-rv1b"), ("mv", "byhand"), ("gf", "fc-auto2"), ("jc", "show-jc-1")]


def test_cartoons_go_private_even_when_the_days_share_is_used(env, monkeypatch):
    r, P = env; puts = []
    P.add_post({"slot": "mv", "src": "toonfilm-1/short.mp4", "title": "x", "status": "uploaded", "yt_id": "toonshort01"})
    P._save("hidden_videos.json", {"day": P.quota_reset().strftime("%Y-%m-%d"), "n": 60, "done": []})
    monkeypatch.setattr(P, "access", lambda s: s)
    def req(url, method="GET", data=None, headers=None, **k):
        if method == "PUT": puts.append(data["id"]); return {}
        return {"items": [{"snippet": {"channelId": headers["Authorization"][7:]}, "status": {"privacyStatus": "public"}}]}
    monkeypatch.setattr(P, "req", req); P.hide_copies(); assert puts == ["toonshort01"]


def test_nothing_but_reviews_is_made(env):
    import toonfilm_mgr
    r, P = env; tid = next(t["id"] for t in r.fc_topics() if t["ch"] == "movie"); r.STATE["queue"] = ["fc:auto" + tid, "bgm:mv:2026-12-30:0:focus", "bgm:gf:2026-12-30:0:focus", "fc:rv1b"]
    r.reviews_only_start(); assert r.STATE["queue"] == ["bgm:gf:2026-12-30:0:focus", "fc:rv1b"] and not toonfilm_mgr.enabled({"enabled": True})

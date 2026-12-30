import datetime, os, time, pytest
from test_line_up import env  # noqa: F401


class Stop(BaseException): pass


def run_publisher(P, monkeypatch, fail):
    """one pass over everything due; fail = {slot: error text}"""
    sent = []; P._save("settings.json", {"mode": "api"})
    def upload(p):
        if p["slot"] in fail: raise RuntimeError(fail[p["slot"]])
        sent.append((p["slot"], p["title"])); return "yt" + p["id"]
    monkeypatch.setattr(P, "upload", upload); monkeypatch.setattr(P, "settings", lambda: {"mode": "api"})
    monkeypatch.setattr(P.time, "sleep", lambda s: (_ for _ in ()).throw(Stop()))
    with pytest.raises(Stop): P.publisher()
    return sent


def add(P, slot, title, **k): return P.add_post({"slot": slot, "src": title + "/video.mp4", "title": title, "publish_at": "2026-01-01T10:00+05:30", **k})


def test_one_channels_limit_does_not_stop_the_others(env, monkeypatch):
    r, P = env
    for s in ("tv", "gf", "mv"): add(P, s, "a" + s)
    assert run_publisher(P, monkeypatch, {"tv": "upload fail 400: uploadLimitExceeded"}) == [("gf", "agf"), ("mv", "amv")]
    assert [p["status"] for p in P.posts()] == ["scheduled", "uploaded", "uploaded"]


def test_daily_app_limit_stops_all_channels(env, monkeypatch):
    r, P = env
    for s in ("tv", "gf"): add(P, s, "b" + s)
    assert run_publisher(P, monkeypatch, {"tv": "quotaExceeded", "gf": "quotaExceeded"}) == [] and P.QUOTA["until"] > P.now()
    assert all(p["status"] == "scheduled" for p in P.posts())


def test_same_video_is_not_uploaded_twice(env, monkeypatch):
    r, P = env; fresh = P.now().isoformat(timespec="minutes")
    add(P, "jc", "chhata", status="uploaded", yt_id="old", uploaded_at=fresh); add(P, "jc", "chhata"); add(P, "gf", "chhata"); add(P, "jc", "lofi", kind="bgm", status="uploaded", uploaded_at=fresh); add(P, "jc", "lofi", kind="bgm")
    assert run_publisher(P, monkeypatch, {}) == [("gf", "chhata"), ("jc", "lofi")]
    st = [(p["slot"], p["title"], p["status"]) for p in P.posts()]
    assert st[1] == ("jc", "chhata", "failed") and "old" in P.posts()[1]["error"]


def test_refused_thumbnails_wait(env):
    r, P = env
    P.thumb_hold("tv", P.now() + datetime.timedelta(hours=6)); assert P.thumb_hold("tv") and not P.thumb_hold("gf")
    assert "baad mein" in P.set_thumb("tv", "x", "none.jpg")
    P.thumb_hold("*", P.now() + datetime.timedelta(hours=1)); assert P.thumb_hold("gf")


def test_reel_waiting_for_facebook_keeps_its_file(env):
    r, P = env; now = P.now().isoformat(timespec="minutes")
    for n, wait in (("fc-w", True), ("fc-d", False)):
        os.makedirs(f"{r.OUT}/{n}"); open(f"{r.OUT}/{n}/short.mp4", "w").write("x"); os.utime(f"{r.OUT}/{n}", (time.time() - 3 * 86400,) * 2)
        P.add_post({"slot": "gf", "kind": "short", "src": n + "/short.mp4", "title": n, "status": "uploaded", "uploaded_at": now, "fb_wait": wait})
    r.cleanup(days=1, uploaded_only=True)
    assert os.path.exists(f"{r.OUT}/fc-w/short.mp4") and not os.path.exists(f"{r.OUT}/fc-d")


def test_listed_videos_become_private_a_few_at_a_time(env, monkeypatch):
    r, P = env; puts = []; ok = {"on": False}; [P._save(f"tokens/{c}.json", {"refresh_token": "x", "channel_id": c}) for c in ("gf", "c0cba58", "c6db5a4", "cc2bbfc", "c5da7df", "cf2b45e")]
    lst = P.hide_list(); assert len(lst) == len(set(lst)) == 186 and lst[0][0] == "c0cba58" and all(len(v) == 11 for _, v in lst)
    own = {v: s for s, v in lst}; own[lst[1][1]] = "someone else"
    def req(url, method="GET", data=None, headers=None, **k):
        if not ok["on"]: raise RuntimeError("quotaExceeded")
        if method == "PUT": puts.append(data); return {}
        return {"items": [{"snippet": {"channelId": own[url[-11:]]}, "status": {"privacyStatus": "public", "license": "youtube", "uploadStatus": "processed"}}]}
    monkeypatch.setattr(P, "req", req); monkeypatch.setattr(P, "access", lambda s: "t")
    P.hide_copies(); assert not puts
    ok["on"] = True; P.hide_copies(); assert len(puts) == 20
    for _ in range(5): P.hide_copies()
    assert len(puts) == 60 and lst[1][1] not in {p["id"] for p in puts} and len({p["id"] for p in puts}) == 60
    assert puts[0] == {"id": lst[0][1], "status": {"license": "youtube", "privacyStatus": "private"}}


def test_channel_without_permission_does_not_block_the_rest(env, monkeypatch):
    r, P = env; puts = []; P._save("tokens/gf.json", {"refresh_token": "x", "channel_id": "gf"})
    def req(url, method="GET", data=None, headers=None, **k):
        if headers["Authorization"] == "Bearer jc": raise RuntimeError("HTTP 403: Request had insufficient authentication scopes.")
        if method == "PUT": puts.append(data["id"]); return {}
        return {"items": [{"snippet": {"channelId": "gf"}, "status": {"privacyStatus": "public"}}]}
    monkeypatch.setattr(P, "req", req); monkeypatch.setattr(P, "access", lambda s: s)
    P.hide_copies(); assert len(puts) == 20

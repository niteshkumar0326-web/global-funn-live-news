"""old renders on the plan are held, made again and then planned again"""
import json, os, sys, pytest
from test_line_up import env  # noqa: F401


@pytest.fixture
def rd(env, monkeypatch):
    r, P = env; monkeypatch.delitem(sys.modules, "redo", raising=False); monkeypatch.setitem(sys.modules, "runner", r)
    import redo
    monkeypatch.setattr(r, "resolve", lambda j: {"type": "funncut", "job": j}); monkeypatch.setattr(r, "topics", lambda: [{"id": "otp"}])
    def folder(d, **m): os.makedirs(f"{P.OUT}/{d}", exist_ok=True); json.dump(m, open(f"{P.OUT}/{d}/meta.json", "w"))
    yield redo, r, P, folder
    sys.modules.pop("redo", None)


def test_what_waits(rd):
    redo, r, P, folder = rd; folder("fc-a1", show="funncut"); folder("fc-b2", clean=2); folder("fc-c3", clean=1); folder("show-bhajan_01", clean=1, show="songvid"); folder("fc-rv1"); folder("otp"); folder("news-1")
    w = lambda d: redo.waits({"src": d + "/video.mp4"})
    assert w("fc-a1") and w("fc-c3") and not w("show-bhajan_01") and w("otp") and not w("fc-b2") and not w("fc-rv1") and not w("news-1") and not w("fc-gone")


def test_made_again_then_new_time(rd):
    redo, r, P, folder = rd; slot = P.slots()[0]["slot"]; folder("fc-a1", show="funncut"); folder(f"show-{slot}-2026-12-29-0", show="bhakti")
    for k, s in (("long", "fc-a1/video.mp4"), ("short", "fc-a1/short.mp4"), ("long", f"show-{slot}-2026-12-29-0/video.mp4")): P.add_post({"slot": slot, "src": s, "title": s, "kind": k, "publish_at": "2020-01-01T10:00"})
    redo.tick(); q = r.STATE["remote"]; assert set(q) == {"fc:a1", f"show:{slot}:2026-12-29:0:bhakti"} and q[f"show:{slot}:2026-12-29:0:bhakti"]["spec"]["kind"] == "bhakti"
    redo.tick(); assert len(q) == 2 and r.STATE["redo_tries"]["fc-a1"] == 1
    q.clear(); redo.stamp("fc-a1"); redo.tick()
    ps = {p["src"]: p for p in P.posts()}; now = P.now().isoformat(timespec="minutes")
    assert ps["fc-a1/video.mp4"]["publish_at"] > now and ps["fc-a1/short.mp4"]["publish_at"] > now and not ps["fc-a1/video.mp4"].get("redo") and ps[f"show-{slot}-2026-12-29-0/video.mp4"]["redo"]
    for _ in range(5): q.clear(); redo.tick()
    assert r.STATE["redo_tries"][f"show-{slot}-2026-12-29-0"] == redo.TRIES


def test_later_uploads_keep_their_time(rd):
    redo, r, P, folder = rd; folder("fc-a1"); P.add_post({"slot": P.slots()[0]["slot"], "src": "fc-a1/video.mp4", "title": "t", "publish_at": "2099-01-01T10:00"})
    redo.tick(); redo.stamp("fc-a1"); redo.tick(); assert P.posts()[0]["publish_at"] == "2099-01-01T10:00"


def test_held_videos_do_not_empty_the_day(rd):
    """31 Dec 2026: Julie Bhakti had no upload for a day; held videos kept today's hours and the finished one went to 2 January"""
    import datetime
    redo, r, P, folder = rd; slot = P.slots()[0]["slot"]; today = P.now(); day = lambda n, h: (today + datetime.timedelta(days=n)).replace(hour=h, minute=0).isoformat(timespec="minutes")
    for i in range(12): folder(f"fc-old{i}"); P.add_post({"slot": slot, "src": f"fc-old{i}/video.mp4", "title": f"o{i}", "kind": "long", "publish_at": day(i // 4, (9, 12, 18, 20)[i % 4])})
    folder("fc-new", clean=redo.CLEAN)
    for k, s in (("long", "video"), ("short", "short")): P.add_post({"slot": slot, "src": f"fc-new/{s}.mp4", "title": k, "kind": k, "publish_at": day(5, 18)})
    redo.tick(); ps = {p["title"]: p for p in P.posts()}
    assert ps["long"]["publish_at"][:10] <= day(1, 9)[:10] and ps["long"]["publish_at"] > P.now().isoformat()[:16] and ps["short"]["publish_at"] > ps["long"]["publish_at"] and ps["o0"]["redo"]
    was = ps["long"]["publish_at"]; redo.tick(); assert {p["title"]: p for p in P.posts()}["long"]["publish_at"] == was


def test_videos_without_pictures_never_go_up(rd):
    """31 Dec 2026: the small server made videos with drawn trees instead of their pictures and they were uploaded"""
    redo, r, P, folder = rd; slot = P.slots()[0]["slot"]; os.makedirs(r.FC_DIR, exist_ok=True); os.makedirs(P.OUT + "/../pulse", exist_ok=True)
    for i, art in (("b1", "a kitchen"), ("v1", "video:cat"), ("g1", "a kitchen")): json.dump({"project": {"scenes": [{"art": art}]}}, open(f"{r.FC_DIR}/{i}.json", "w"))
    folder("fc-b1", show="funncut", clean=3, film=False); folder("fc-v1", show="funncut", clean=3, film=False); folder("fc-g1", show="funncut", clean=3, film=True)
    w = lambda d: redo.waits({"src": d + "/video.mp4"}); assert w("fc-b1") and not w("fc-v1") and not w("fc-g1")
    for d in ("fc-b1", "fc-v1", "fc-g1"): P.add_post({"slot": slot, "src": d + "/video.mp4", "title": d, "kind": "long", "publish_at": "2026-12-31T07:00"})
    ps = P.posts()
    for p in ps: p.update(status="uploaded", yt_id="Y" + p["title"], uploaded_at="2026-12-31T07:01")
    P._save("posts.json", ps); assert redo.bare_uploads() == 1 and redo.bare_uploads() == 0
    s = {p["title"]: p for p in P.posts()}; assert s["fc-b1"]["status"] == "scheduled" and s["fc-b1"]["redo"] and "yt_id" not in s["fc-b1"] and s["fc-v1"]["status"] == s["fc-g1"]["status"] == "uploaded"
    assert (slot, "Yfc-b1") in P.hide_list()


def test_picture_videos_stay_on_github(rd):
    redo, r, P, folder = rd; q = r.STATE["remote"] = {"fc:a": {"spec": {"type": "funncut", "id": "a"}, "status": "waiting", "t": 0, "tries": 0}, "fc:b": {"spec": {"type": "funncut", "id": "b"}, "status": "local", "t": 0, "tries": 1}}
    assert r.remote_take_stale() is None and q["fc:a"]["status"] == q["fc:b"]["status"] == "waiting" and q["fc:b"]["fails"] == 1

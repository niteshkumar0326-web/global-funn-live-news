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

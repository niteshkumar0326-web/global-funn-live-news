"""owner 31 Dec 2026: the six newer channels get strictly 3 long videos and 3 Shorts a day, as soon as they are finished"""
import datetime, time
from test_line_up import env  # noqa: F401
from test_images import im, spec  # noqa: F401


def test_up_at_once_three_a_day_then_tomorrow(env, monkeypatch):
    r, P = env; monkeypatch.setattr(P, "now", lambda: datetime.datetime(2026, 12, 31, 14, 0, tzinfo=P.IST)); got = []
    for i in range(4):
        t = P.next_slot_time("tv", "long"); got.append(t); P.add_post({"slot": "tv", "src": f"v{i}/video.mp4", "title": str(i), "kind": "long", "publish_at": t.isoformat(timespec="minutes")})
    assert [t.strftime("%d %H:%M") for t in got[:3]] == ["31 14:04", "31 15:04", "31 16:04"] and got[3].day == 1
    assert P.next_slot_time("jc", "long").hour >= 18  # older channels keep their best hours


def test_waiting_videos_move_up(env, monkeypatch):
    r, P = env; monkeypatch.setattr(P, "now", lambda: datetime.datetime(2026, 12, 31, 14, 0, tzinfo=P.IST)); import sys; monkeypatch.delitem(sys.modules, "redo", raising=False); import redo
    for i, (s, at) in enumerate((("tv", "2026-12-31T20:00+05:30"), ("tv", "2027-01-02T19:00+05:30"), ("jc", "2027-01-02T19:00+05:30"))):
        P.add_post({"slot": s, "src": f"v{i}/video.mp4", "title": str(i), "kind": "long", "publish_at": at})
    redo.pull_up(); a = {p["title"]: p["publish_at"][:16] for p in P.posts()}
    assert a == {"0": "2026-12-31T14:04", "1": "2026-12-31T15:04", "2": "2027-01-02T19:00"}
    assert redo.pull_up() == 0; sys.modules.pop("redo", None)


def test_every_channel_first_one_video(env):
    r, P = env; row = lambda s, t: {"spec": {"type": "funncut", "slots": [s]}, "t": t, "status": "waiting"}
    rows = [row("jc", 1), row("jc", 2), row("tv", 3), row("tv", 4), row("mv", 5)]
    assert [(x["spec"]["slots"][0], x["t"]) for x in r.in_turn(rows)] == [("tv", 3), ("jc", 1), ("mv", 5), ("tv", 4), ("jc", 2)]


def test_short_channel_gets_one_more(env, monkeypatch):
    r, P = env; got = []; monkeypatch.setattr(r, "fc_autopilot", lambda d, only_new=False: got.append(only_new)); t = datetime.datetime(2026, 12, 31, 12, 0, tzinfo=P.IST)
    r.STATE["fc"] = {str(i): {"slots": ["tv"], "t": t.timestamp() - 3600} for i in range(2)}; assert r.fill_new_channels("d", t) == ["travel"] == got[0]
    assert r.fill_new_channels("d", t) == []; r.STATE["fc_fill"] = 0; r.STATE["fc"]["9"] = {"slots": ["tv"], "t": t.timestamp()}
    assert r.fill_new_channels("d", t) == []


def test_two_picture_jobs_without_doubles(im, monkeypatch):
    images, aiart, r, tmp = im; sent = []; monkeypatch.setattr(images.movie, "push", lambda s, c, **k: sent.append([x["id"] for x in c["jobs"]])); monkeypatch.setattr(images.movie, "status", lambda s: "running")
    s = images.st(); s["jobs"]["old"] = {"state": "done", "engine": "flux2-klein"}; images.save(s)
    r.STATE["remote"] = {"fc:x1": {"spec": spec(150), "status": "waiting", "t": 1, "tries": 0}}
    for _ in range(4): images.tick()
    assert len(sent) == 2 and len(sent[0]) == 100 and not set(sent[0]) & set(sent[1])

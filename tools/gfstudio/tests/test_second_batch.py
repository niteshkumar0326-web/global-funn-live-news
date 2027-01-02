import datetime, time
from test_line_up import env, tid  # noqa: F401


def test_two_extra_batches_a_day_for_new_channels(env, monkeypatch):
    r, P = env; made = []
    monkeypatch.setattr(r.time, "sleep", lambda s: None)
    monkeypatch.setattr(r.threading, "Thread", lambda target=None, args=(), daemon=None: type("T", (), {"start": lambda self: target(*args)})())
    monkeypatch.setattr(r, "fc_refill", lambda k: None)
    import funncut
    monkeypatch.setattr(funncut, "wiki_facts", lambda w: "x" * 900)
    monkeypatch.setattr(funncut, "plan", lambda topic, *a, **k: made.append(topic) or {"title": topic, "desc": "", "scenes": [{}]})
    at = lambda h, d=30: datetime.datetime(2026, 12, d, h, 5)
    go = lambda h, d=30: r.more_for_new_channels(f"2026-12-{d}", at(h, d))
    r.MORE_HOURS[:] = [9, 14]
    go(7); assert not made              # too early
    turn = r.STATE.get("fc_turn", 0)
    go(9); assert len(made) == 1        # only "julie travel" of the newer channels is connected here
    go(12); assert len(made) == 1
    go(14); go(15); go(21); assert len(made) == 2 and r.STATE.get("fc_turn", 0) == turn
    go(15, 31); go(16, 31); assert len(made) == 3  # engine was off in the morning: batches keep 3 hours between them
    go(18, 31); assert len(set(made)) == 4
    assert all(r.STATE["fc"][j[3:]]["slots"] == ["tv"] for j in r.STATE["queue"])


def test_extra_batches_run_at_night(env, monkeypatch):
    r, _ = env; ran = []
    monkeypatch.setattr(r, "fc_autopilot", lambda day, only_new=False: ran.append(hour))
    for hour in range(24): r.more_for_new_channels("2026-12-30", datetime.datetime(2026, 12, 30, hour, 5))
    assert ran == [0, 4]


def test_topic_list_is_clean(env):
    r, _ = env; ts = r.fc_topics(); ids = [t["id"] for t in ts]
    assert len(ids) == len(set(ids))
    for t in ts:
        if t["ch"] in r.NEW_KINDS: assert bool(t["wiki"]) == r.NEW_KINDS[t["ch"]]["wiki"], t["topic"]


def test_low_disk_removes_only_uploaded_videos_and_keeps_refused_thumbnails(env, monkeypatch):
    import collections, os
    r, P = env
    for n in ("fc-up", "fc-plan", "fc-held", "fc-nothumb", "fc-fresh"):
        os.makedirs(f"{r.OUT}/{n}"); [open(f"{r.OUT}/{n}/{f}", "w").write("x") for f in ("video.mp4", "thumbnail.jpg")]
        if n != "fc-fresh": os.utime(f"{r.OUT}/{n}", (time.time() - 3 * 86400,) * 2)
    for n, st in (("fc-up", "uploaded"), ("fc-plan", "scheduled"), ("fc-nothumb", "uploaded"), ("fc-fresh", "uploaded")):
        P.add_post({"slot": "tv", "src": n + "/video.mp4", "title": n, "status": st, "publish_at": "2099-01-01T10:00+05:30", **({"thumb_note": "403"} if n == "fc-nothumb" else {})})
    monkeypatch.setattr(r.shutil, "disk_usage", lambda p: collections.namedtuple("U", "total used free")(50e9, 43e9, 7e9))
    assert r.disk_guard()
    left = {n: sorted(os.listdir(f"{r.OUT}/{n}")) for n in os.listdir(r.OUT) if n.startswith("fc-")}
    both = ["thumbnail.jpg", "video.mp4"]
    assert left == {"fc-plan": both, "fc-held": both, "fc-fresh": both, "fc-nothumb": ["thumbnail.jpg"]}


def test_music_only_on_two_new_channels_and_after_the_strike(env):
    import bgm
    r, P = env; m = lambda n, d="2027-01-05": r.new_channel_music(n, d)
    assert not m("GLOBAL FUNN Tech AI") and not m("Global Gaming")  # owner 30 Dec: off unless switched on
    P._save("settings.json", {**P._load("settings.json", {}), "new_music": "on"})
    assert m("GLOBAL FUNN Tech AI") == "focus" and m("Global Gaming") == "gaming"
    assert not m("GLOBAL FUNN Tech AI", "2027-01-04")
    assert not any(m(n) for n in ("julie travel", "julie kitchen", "julie health", "julie lifestyle", "GLOBAL FUNN"))
    for p in r.NEW_MUSIC.values():
        assert p in bgm.PALETTES and len({t[0] for t in bgm.THEMES[p]}) >= 7 and all(len(t[0]) < 95 and "#Shorts" in t[4] for t in bgm.THEMES[p])


def test_phone_videos_need_web_sources(env, monkeypatch):
    import products; monkeypatch.setattr(products, "dress", lambda p, t, **k: p)  # the photos have their own tests
    import funncut, json as J
    r, P = env; got = {}
    monkeypatch.setattr(r.threading, "Thread", lambda target=None, args=(), daemon=None: type("T", (), {"start": lambda self: target(*args) if args else None})())
    monkeypatch.setattr(funncut, "plan", lambda topic, *a, **k: got.update(k, topic=topic) or {"title": "t", "desc": "d", "scenes": [{}]})
    monkeypatch.setattr(P, "settings", lambda: {"fc_per_day": "1"})
    rows = {"results": [{"title": "Spec page", "url": f"https://x{i}.in/a", "excerpts": ["5000 mAh " * 200]} for i in range(3)]}
    monkeypatch.setattr(funncut, "_mcp", lambda *a: (_ for _ in ()).throw(RuntimeError("429")))
    r.fc_autopilot("2026-12-30"); first = [t for t in r.fc_topics() if t["ch"] == "gf"][0]
    assert not got and first["id"] not in r.STATE["fc_topics_done"]  # no source, no video; the topic stays for another day
    monkeypatch.setattr(funncut, "_mcp", lambda *a: J.dumps(rows)); r.fc_autopilot("2026-12-31")
    assert got["topic"] == first["topic"] and "5000 mAh" in got["facts"] and "NOT bought" in got["rules"]
    d = J.load(open(f"{r.FC_DIR}/auto{first['id']}.json"))["project"]["desc"]; assert "https://x0.in/a" in d and "इस्तेमाल नहीं किया" in d


def test_new_phone_topics_do_not_claim_unboxing(env):
    r, _ = env; gf = [t["topic"].lower() for t in r.fc_topics() if t["ch"] == "gf"][2:]
    assert len(gf) >= 12 and not any(w in t for t in gf for w in ("unboxing", "hands-on", "test", "review"))

import datetime, time
from test_line_up import env, tid  # noqa: F401


def test_second_batch_makes_one_more_video_per_new_channel_once_a_day(env, monkeypatch):
    r, P = env; made = []
    monkeypatch.setattr(r.time, "sleep", lambda s: None)
    monkeypatch.setattr(r.threading, "Thread", lambda target=None, args=(), daemon=None: type("T", (), {"start": lambda self: target(*args)})())
    monkeypatch.setattr(r, "fc_refill", lambda k: None)
    import funncut
    monkeypatch.setattr(funncut, "wiki_facts", lambda w: "x" * 900)
    monkeypatch.setattr(funncut, "plan", lambda topic, *a, **k: made.append(topic) or {"title": topic, "desc": "", "scenes": [{}]})
    at = lambda h: datetime.datetime(2026, 12, 30, h, 5)
    r.more_for_new_channels("2026-12-30", at(7)); assert not made      # too early
    turn = r.STATE.get("fc_turn", 0)
    r.more_for_new_channels("2026-12-30", at(9)); assert len(made) == 1  # only "julie travel" of the newer channels is connected here
    r.more_for_new_channels("2026-12-30", at(12)); assert len(made) == 1 and r.STATE.get("fc_turn", 0) == turn
    r.more_for_new_channels("2026-12-31", at(9)); assert len(set(made)) == 2  # next day, another topic
    assert all(r.STATE["fc"][j[3:]]["slots"] == ["tv"] for j in r.STATE["queue"])


def test_topic_list_is_clean(env):
    r, _ = env; ts = r.fc_topics(); ids = [t["id"] for t in ts]
    assert len(ids) == len(set(ids))
    for t in ts:
        if t["ch"] in r.NEW_KINDS: assert bool(t["wiki"]) == r.NEW_KINDS[t["ch"]]["wiki"], t["topic"]

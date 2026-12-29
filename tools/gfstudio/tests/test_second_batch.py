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
    go(7); assert not made              # too early
    turn = r.STATE.get("fc_turn", 0)
    go(9); assert len(made) == 1        # only "julie travel" of the newer channels is connected here
    go(12); assert len(made) == 1
    go(14); go(15); go(21); assert len(made) == 2 and r.STATE.get("fc_turn", 0) == turn
    go(15, 31); go(16, 31); assert len(made) == 3  # engine was off in the morning: batches keep 3 hours between them
    go(18, 31); assert len(set(made)) == 4
    assert all(r.STATE["fc"][j[3:]]["slots"] == ["tv"] for j in r.STATE["queue"])


def test_topic_list_is_clean(env):
    r, _ = env; ts = r.fc_topics(); ids = [t["id"] for t in ts]
    assert len(ids) == len(set(ids))
    for t in ts:
        if t["ch"] in r.NEW_KINDS: assert bool(t["wiki"]) == r.NEW_KINDS[t["ch"]]["wiki"], t["topic"]

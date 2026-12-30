import json, os, sys, types, datetime, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def mv(tmp_path, monkeypatch):
    store = {"movie_state.json": {"enabled": True, "week": {"id": "w53", "sunday": "2027-01-03", "days": []}, "history": [
        {"id": "w52", "title": None, "coverage": None, "done": True, "days": []},
        {"id": "w52b", "title": "डिजिटल चक्रव्यूह", "coverage": 1.0, "done": True, "sunday": "2026-12-27", "assemble": {"state": "error", "tries": 2},
         "days": [{"day": 1, "slug": "d1", "state": "complete"}, {"day": 2, "slug": "d2", "state": "error"}]}]}}
    P = types.SimpleNamespace(reviews_only=lambda: False, PD=str(tmp_path), OUT=str(tmp_path), DATA=str(tmp_path), IST=datetime.timezone.utc,
        now=lambda: datetime.datetime(2026, 12, 28, 22, tzinfo=datetime.timezone.utc), settings=lambda: {"kaggle_key": "k"},
        _load=lambda n, d: json.loads(json.dumps(store.get(n, d))), _save=lambda n, o: store.__setitem__(n, json.loads(json.dumps(o))))
    monkeypatch.setitem(sys.modules, "pulse", P); monkeypatch.delitem(sys.modules, "movie", raising=False)
    import movie
    pushed = []; monkeypatch.setattr(movie, "push", lambda slug, cfg, src=(), gpu=True, **k: pushed.append((slug, cfg, src, gpu)))
    monkeypatch.setattr(movie, "ensure_cli", lambda: None); monkeypatch.setattr(movie.threading, "Thread", lambda **k: types.SimpleNamespace(start=lambda: None))
    movie.pushed = pushed; yield movie; sys.modules.pop("movie", None)


def test_hold_is_applied_once_and_stops_new_renders(mv):
    mv.start(); assert mv.info()["enabled"] is False; mv.tick(); assert mv.pushed == []
    mv.set_enabled(True); mv.start(); assert mv.info()["enabled"] is True


def test_rescue_joins_on_cpu_from_finished_days_while_on_hold(mv, monkeypatch):
    mv.start(); assert mv.info()["unfinished"]["title"] == "डिजिटल चक्रव्यूह"
    mv.rescue(); slug, cfg, src, gpu = mv.pushed[0]
    assert cfg["mode"] == "assemble" and src == ["d1"] and gpu is False and mv.info()["unfinished"]["joining"]
    with pytest.raises(RuntimeError): mv.rescue()
    monkeypatch.setattr(mv, "status", lambda s: "complete"); monkeypatch.setattr(mv, "on_assemble_done", lambda w: w["assemble"].update(post="p"))
    mv.tick(); assert mv.info()["unfinished"] is None


def test_failed_join_keeps_the_reason_and_can_be_tried_again(mv, monkeypatch):
    mv.start(); mv.rescue(); monkeypatch.setattr(mv, "status", lambda s: "error")
    def fetch(slug, d, p): os.makedirs(d, exist_ok=True); open(d + "/run_log.txt", "w").write("disk full")
    monkeypatch.setattr(mv, "fetch", fetch); mv.tick()
    assert mv.info()["unfinished"] == {"title": "डिजिटल चक्रव्यूह", "joining": False, "note": "disk full"}

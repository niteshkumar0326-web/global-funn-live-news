import json, os, sys, types, pytest
LV = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "live_vps")


@pytest.mark.parametrize("only,live", [("1", False), ("", True)])
def test_without_a_stream_only_the_upload_bulletin_is_built(tmp_path, monkeypatch, only, live):
    monkeypatch.setenv("DATA_DIR", str(tmp_path)); monkeypatch.setenv("UPLOAD_ONLY", only); monkeypatch.syspath_prepend(LV)
    for m in ("maker_v2", "maker_v3"): monkeypatch.delitem(sys.modules, m, raising=False)
    m = pytest.importorskip("maker_v3"); os.makedirs(tmp_path / "seg", exist_ok=True); os.makedirs(tmp_path / "work", exist_ok=True)
    st = [{"id": f"{i:08x}", "head": f"h{i}", "body": "b।", "kicker": "k", "cat": "देश" if i < 5 else "धनबाद", "src": "x", "score": 3} for i in range(9)]; keys = []
    monkeypatch.setattr(m, "feed", lambda: st); monkeypatch.setattr(m, "visuals", lambda *a, **k: []); monkeypatch.setattr(m, "_bgfile", lambda i: "x")
    monkeypatch.setattr(m, "logo_card", lambda key, *a, **k: str(tmp_path / f"seg/{key}.mp4")); monkeypatch.setattr(m, "choose", lambda new, hour: ("main", [("a", new[:5]), ("b", new[5:])]))
    for f in ("headline_overlay", "story_overlay", "badge"): monkeypatch.setattr(m, f, lambda *a, **k: None)
    monkeypatch.setattr(m, "segment", lambda key, *a, **k: keys.append(key) or str(tmp_path / f"seg/{key}.mp4"))
    def run(cmd, **k):
        if cmd[0] == "ffmpeg": open(cmd[-1], "w").write("v")
        return types.SimpleNamespace(returncode=0, stdout="60")
    monkeypatch.setattr(m.subprocess, "run", run)
    monkeypatch.setattr(m, "_dur", lambda p: 20.0); monkeypatch.setattr(m, "thumb", lambda *a: None); monkeypatch.setattr(m, "make_short", lambda *a: {})
    m.once(); fr = json.load(open(tmp_path / "status.json"))["fresh"]
    assert fr["count"] >= 8 and os.path.exists(tmp_path / "fresh.mp4")
    assert any(k.startswith("s2_") for k in keys) == live and os.path.exists(tmp_path / "current.mp4") == live
    for x in ("maker_v2", "maker_v3"): sys.modules.pop(x, None)


def _m(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path)); monkeypatch.setenv("UPLOAD_ONLY", "1"); monkeypatch.syspath_prepend(LV)
    for x in ("maker_v2", "maker_v3"): monkeypatch.delitem(sys.modules, x, raising=False)
    return pytest.importorskip("maker_v3")


def test_every_bulletin_keeps_to_its_subject(tmp_path, monkeypatch):
    m = _m(monkeypatch, tmp_path); cats = list(m.CATC); st = [{"id": f"{i:08x}", "cat": cats[i % len(cats)], "head": "h", "score": 1 + i % 5} for i in range(len(cats) * 6)]
    for h, want in m.PLAN.items():
        fmt, parts = m.choose(st, h)
        for _, items in parts: assert len({s["cat"] for s in items}) == 1
        if want not in ("kaam", "vishesh"): assert fmt == want
        if fmt == "main": assert [p[1][0]["cat"] for p in parts] == ["देश", "धनबाद"]
    assert m.choose([], 12) == (None, [])
    few = [s for s in st if s["cat"] == "खेल"]; assert m.choose(few, 12)[0] == "sports"  # no Dhanbad news yet: another subject, never a mix


def test_titles_are_never_cut_in_the_middle(tmp_path, monkeypatch):
    m = _m(monkeypatch, tmp_path); import datetime as dt
    long = "2028 ओलंपिक की पुरुष क्रिकेट स्पर्धा में भारत को सीधा प्रवेश मिलने की उम्मीद, आईसीसी ने बताया पूरा नियम"
    assert m.phrase({"head": long, "yt": "2028 ओलंपिक क्रिकेट में भारत को सीधा प्रवेश"}) == "2028 ओलंपिक क्रिकेट में भारत को सीधा प्रवेश"
    assert m.phrase({"head": long}).endswith(("उम्मीद", "…")) and len(m.title_of("sports", [("", [{"head": long}])], dt.datetime(2027, 1, 2, 10))) <= 98


def test_pictures_must_name_the_thing(tmp_path, monkeypatch):
    m = _m(monkeypatch, tmp_path)
    assert m.fits("cricket bat", "File:Cricket bat and ball.jpg") and not m.fits("cricket bat", "File:Car steering wheel.jpg") and not m.fits("india city street", "File:India city street.jpg") and not m.fits("water pipe", "water, pipe, drain, bathroom") and m.fits("water pipe", "water pipe, industry")
    for x in ("maker_v2", "maker_v3"): sys.modules.pop(x, None)

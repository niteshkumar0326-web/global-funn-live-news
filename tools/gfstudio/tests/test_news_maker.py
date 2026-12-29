import json, os, sys, types, pytest
LV = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "live_vps")


@pytest.mark.parametrize("only,live", [("1", False), ("", True)])
def test_without_a_stream_only_the_upload_bulletin_is_built(tmp_path, monkeypatch, only, live):
    monkeypatch.setenv("DATA_DIR", str(tmp_path)); monkeypatch.setenv("UPLOAD_ONLY", only); monkeypatch.syspath_prepend(LV)
    for m in ("maker_v2", "maker_v3"): monkeypatch.delitem(sys.modules, m, raising=False)
    m = pytest.importorskip("maker_v3"); os.makedirs(tmp_path / "seg", exist_ok=True); os.makedirs(tmp_path / "work", exist_ok=True)
    st = [{"id": f"{i:08x}", "head": f"h{i}", "body": "b।", "kicker": "k", "cat": "देश", "src": "x"} for i in range(9)]; keys = []
    monkeypatch.setattr(m, "feed", lambda: st); monkeypatch.setattr(m, "visuals", lambda *a, **k: []); monkeypatch.setattr(m, "_bgfile", lambda i: "x")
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

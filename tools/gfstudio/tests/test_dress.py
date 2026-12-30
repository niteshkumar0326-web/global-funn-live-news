import json, sys, pytest
from test_line_up import env  # noqa: F401


@pytest.fixture
def dr(env, monkeypatch):
    r, P = env
    for m in ("brand", "dress"): monkeypatch.delitem(sys.modules, m, raising=False)
    import brand, dress
    calls = []; tk = {}
    monkeypatch.setattr(P, "access", lambda s: s); monkeypatch.setattr(P, "token", lambda s: tk.get(s))
    monkeypatch.setattr(brand, "send", lambda url, tok, body, ct: calls.append(("send", tok)) or {"url": "u"})
    def call(path, tok, method="GET", data=None):
        if method == "GET": return {"items": [{"id": dress.CH[tok]["id"], "brandingSettings": {"channel": {"title": "T", "country": "IN"}}}]}
        calls.append((method, path.split("?")[0], tok, data)); return {"id": "PL"}
    monkeypatch.setattr(brand, "call", call)
    yield dress, brand, P, calls, tk
    for m in ("brand", "dress"): sys.modules.pop(m, None)


def test_texts_and_art_fit():
    import os, brand, dress
    from PIL import Image
    for k, c in dress.CH.items():
        if not c.get("ban"): continue
        f = f"{dress.ART}/ban_{c['ban']}.jpg"
        assert len(c["desc"]) <= 1000 and len(brand.quoted(c["kw"])) <= 500 and "<" not in c["desc"] and os.path.getsize(f) < 6e6 and Image.open(f).size == (2560, 1440), k


def test_done_once_and_name_kept(dr):
    d, b, P, calls, tk = dr; tk["cfe6714"] = {"refresh_token": "r", "channel_id": d.CH["cfe6714"]["id"], "connected_at": "1"}
    d.tick(); d.tick(); puts = [c for c in calls if c[0] == "PUT"]
    assert len(puts) == 1 and puts[0][3]["brandingSettings"]["channel"]["title"] == "T"


def test_wrong_channel_untouched(dr):
    d, b, P, calls, tk = dr; tk["cfe6714"] = {"refresh_token": "r", "channel_id": "UCother"}; d.tick(); assert calls == [] and "another" in d.info()["cfe6714"]["note"]


def test_waits_for_permission(dr, monkeypatch):
    d, b, P, calls, tk = dr; tk["cfe6714"] = {"refresh_token": "r", "channel_id": d.CH["cfe6714"]["id"], "connected_at": "1"}; n = []; ok = b.send
    monkeypatch.setattr(b, "send", lambda *a: n.append(1) or (_ for _ in ()).throw(RuntimeError("HTTP 403: insufficient authentication scopes")))
    for _ in range(9): d.tick()
    assert len(n) == 1; monkeypatch.setattr(b, "send", ok); tk["cfe6714"]["connected_at"] = "2"; d.tick(); assert "look" in d.info()["cfe6714"]["done"]


def test_playlists(dr, monkeypatch):
    d, b, P, calls, tk = dr; tk["jb"] = {"refresh_token": "r", "channel_id": d.CH["jb"]["id"]}
    for i, t in enumerate(("राम भजन", "शिव भजन", "गीता अध्याय 2", "राम भजन #Shorts")): P.add_post({"slot": "jb", "src": f"x{i}/v.mp4", "title": t, "status": "uploaded", "yt_id": f"v{i}", "kind": "short" if i == 3 else "long"})
    d.tick(); d.tick()
    assert [c[1] for c in calls] == ["playlists", "playlistItems", "playlistItems"] and d.info()["jb"]["listed"] == 2

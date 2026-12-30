import json, os, sys, pytest
from test_line_up import env  # noqa: F401


@pytest.fixture
def br(env, monkeypatch):
    r, P = env; monkeypatch.delitem(sys.modules, "brand", raising=False)
    import brand
    calls = []; monkeypatch.setattr(P, "access", lambda s: "t"); monkeypatch.setattr(P, "set_thumb", lambda s, v, f: calls.append(("thumb", v)))
    monkeypatch.setattr(brand, "send", lambda url, tok, body, ct: calls.append(("send", url.split("/v3/")[1].split("?")[0])) or {"url": "u"}); monkeypatch.setattr(brand.subprocess, "run", lambda *a, **k: None)
    ch = {"id": "UC1", "snippet": {"customUrl": "@GlobalFunnMovies"}, "brandingSettings": {"channel": {"title": "Global Movie Studio", "country": "IN"}}}
    def call(path, tok, method="GET", data=None):
        if method == "GET": return {"items": [ch]}
        calls.append((method, path.split("?")[0], data)); return {"id": "PL" + str(len(calls))}
    monkeypatch.setattr(brand, "call", call); os.makedirs(P.PD + "/funncut", exist_ok=True)
    for i, (t, extra) in enumerate((("King", {}), ("Panchayat", {"series": True, "kind": "series"}))):
        fid = f"rv0000000{i}b"; json.dump({"project": {"review_of": t, "rev": 3, "scenes": [1], **extra}}, open(f"{P.PD}/funncut/{fid}.json", "w"))
        P.add_post({"slot": "mv", "src": f"fc-{fid}/video.mp4", "title": t, "status": "uploaded", "yt_id": "vid" + str(i)})
    yield brand, P, calls, ch
    sys.modules.pop("brand", None)


def test_channel_is_dressed_once(br):
    brand, P, calls, ch = br; brand.tick(); n = len(calls)
    put = next(c for c in calls if c[0] == "PUT"); assert put[2]["brandingSettings"]["channel"]["title"] == "Global Movie Studio" and len(brand.DESC) <= 1000 and len(brand.quoted(brand.KEYWORDS)) <= 500
    assert [c[2]["snippet"]["title"][:9] for c in calls if c[1] == "playlists"] == [brand.LISTS["bollywood"][0][:9], brand.LISTS["series"][0][:9]]
    assert sum(c[1] == "playlistItems" for c in calls) == 2 and [c for c in calls if c[0] == "thumb"] == [("thumb", "vid0"), ("thumb", "vid1")]
    brand.tick(); assert len(calls) == n and not P._load(brand.STATE_F, {}).get("note")


def test_other_channel_is_left_alone(br):
    brand, P, calls, ch = br; ch["snippet"]["customUrl"] = "@someoneelse"; brand.tick(); assert calls == []


def test_chapters():
    import review_ui
    d = review_ui.with_chapters("intro\n#a\n\nrest", [(0, {"title": "A"}), (4, {"title": "B"}), (12, {"title": "C"}), (70, {"title": "D"})])
    assert d == "intro\n#a\n\n0:00 A\n0:12 C\n1:10 D\n\nrest"


def test_missing_permission_does_not_stop_the_thumbnails(br, monkeypatch):
    brand, P, calls, ch = br; old = brand.call
    monkeypatch.setattr(brand, "call", lambda path, tok, method="GET", data=None: old(path, tok) if method == "GET" else (_ for _ in ()).throw(RuntimeError("HTTP 403: insufficient authentication scopes")))
    for _ in range(8): brand.tick()
    assert [c for c in calls if c[0] == "thumb"] == [("thumb", "vid0"), ("thumb", "vid1")] and "insufficient" in brand.info()["note"]
    monkeypatch.setattr(brand, "call", old); brand.tick(); assert "look" in brand.info()["done"] and brand.info()["listed"] == 2 and not brand.info()["note"]

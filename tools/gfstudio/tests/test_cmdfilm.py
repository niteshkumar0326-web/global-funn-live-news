"""python -m pytest tools/gfstudio/tests/test_cmdfilm.py  (no network, no Kaggle)"""
import json, os, sys, types, datetime, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def cf(tmp_path, monkeypatch):
    store = {}; posts = []
    P = types.SimpleNamespace(PD=str(tmp_path / "pd"), OUT=str(tmp_path / "out"), IST=datetime.timezone.utc, posts=posts,
        now=lambda: datetime.datetime(2026, 12, 28, 12), slots=lambda: [{"slot": "gf"}],
        _load=lambda n, d: json.loads(json.dumps(store.get(n, d))), _save=lambda n, o: store.__setitem__(n, json.loads(json.dumps(o))))
    P.add_post = lambda p: posts.append(p) or {"id": "p1", "publish_at": "2026-12-28T19:00", **p}
    M = types.SimpleNamespace(creds=lambda: ("u", {}), ensure_cli=lambda: None, pushed=[], st="running")
    M.push = lambda slug, cfg, gpu=True: M.pushed.append((slug, cfg)); M.status = lambda s: M.st
    def fetch(slug, dst, pat):
        os.makedirs(dst, exist_ok=True); open(f"{dst}/video.mp4", "w").write("x"); json.dump({"seconds": 61, "minutes": 20}, open(f"{dst}/progress.json", "w"))
    M.fetch = fetch
    T = types.SimpleNamespace(_ask=lambda *a: {"title": "केदारनाथ", "mood": "epic", "tags": ["a"], "desc": "d",
        "shots": [{"cam_en": f"shot {i}", "line_hi": "पहाड़ों में सुबह"} for i in range(12)]})
    for n, m in (("pulse", P), ("movie", M), ("toonfilm_mgr", T)): monkeypatch.setitem(sys.modules, n, m)
    monkeypatch.delitem(sys.modules, "cmdfilm", raising=False)
    import cmdfilm
    monkeypatch.setattr(cmdfilm.threading, "Thread", lambda target, args=(), daemon=None: types.SimpleNamespace(start=lambda: target(*args)))
    cmdfilm.P, cmdfilm.M, cmdfilm.T = P, M, T
    return cmdfilm


def film(cf): return cf.info()["films"][0]


def run(cf, n=4):
    for _ in range(n): cf.tick()


def test_only_make_never_plans_an_upload(cf):
    cf.make("Kedarnath ki kahani"); cf.tick(); assert film(cf)["state"] == "written"
    cf.tick(); assert film(cf)["state"] == "pushed" and cf.M.pushed[0][1]["mode"] == "quick"
    cf.M.st = "complete"; cf.tick()
    assert film(cf)["state"] == "ready" and film(cf)["video"].endswith("video.mp4") and cf.P.posts == []


def test_channel_choice_plans_one_ai_marked_post(cf):
    cf.make("Kedarnath ki kahani", slot="gf"); cf.M.st = "complete"; run(cf, 5)
    assert film(cf)["state"] == "planned" and len(cf.P.posts) == 1 and cf.P.posts[0]["ai"] is True and cf.P.posts[0]["kind"] == "short"


def test_busy_gpu_waits_and_keeps_the_film(cf):
    ok = cf.M.push
    def busy(*a, **k): raise RuntimeError("Maximum batch GPU session count of 2 reached")
    cf.M.push = busy; cf.make("Kedarnath ki kahani"); run(cf)
    assert film(cf)["state"] == "written" and "intezaar" in film(cf)["error"]
    cf.M.push = ok; cf.tick(); assert film(cf)["state"] == "pushed" and film(cf)["error"] == ""


def test_render_error_retries_once_then_fails(cf):
    cf.make("Kedarnath ki kahani"); cf.M.st = "error"; run(cf, 8)
    assert film(cf)["state"] == "failed" and len(cf.M.pushed) == 2


def test_short_script_is_rejected(cf):
    cf.T._ask = lambda *a: {"shots": [{"cam_en": "x", "line_hi": "y"}]}
    cf.make("Kedarnath ki kahani"); run(cf, 5); assert film(cf)["state"] == "failed" and "adhoori" in film(cf)["error"]


@pytest.mark.parametrize("a", [("x",), ("theek topic", 1, "4:3"), ("theek topic", 1, "9:16", "nope")])
def test_bad_requests(cf, a):
    with pytest.raises(RuntimeError): cf.make(*a)

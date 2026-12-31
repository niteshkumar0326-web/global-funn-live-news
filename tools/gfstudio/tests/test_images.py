"""a video is rendered only after its own sharp pictures are there"""
import sys, time, pytest
from test_line_up import env  # noqa: F401


@pytest.fixture
def im(env, monkeypatch, tmp_path):
    r, P = env; monkeypatch.setitem(sys.modules, "runner", r); monkeypatch.delitem(sys.modules, "images", raising=False)
    import images, aiart
    monkeypatch.setattr(aiart, "CACHE", str(tmp_path)); monkeypatch.setattr(images.movie, "creds", lambda: ("u", {})); monkeypatch.setattr(images, "F", str(tmp_path / "images.json"))
    yield images, aiart, r, tmp_path
    sys.modules.pop("images", None)


def spec(n=3): return {"type": "funncut", "job": "fc:x1", "id": "x1", "project": {"title": "t", "style": "tech", "scenes": [{"kind": "scene", "say": "नमस्ते", "art": f"robot number {i}"} for i in range(n)]}}


def test_waits_for_pictures_and_then_goes(im):
    images, aiart, r, tmp = im; job = {"spec": spec(), "status": "waiting", "t": time.time(), "tries": 0}; r.STATE["remote"] = {"fc:x1": job}
    assert not images.ready(job); w = images.wanted(); assert len(w) >= 3 and "robot number 0" in w[0]["prompt"] and images._PEND["urgent"] == 3
    for x in w[:3]: (tmp / f"{x['id']}.jpg").write_bytes(b"x")
    assert images.ready(job) and not job["spec"].get("soft")


def test_render_asks_for_the_same_pictures(im, monkeypatch):
    images, aiart, r, tmp = im; import film, funncut; got = []
    monkeypatch.setattr(aiart, "fetch", lambda p, w, h, seed=1: got.append(aiart.pkey(aiart.clear(p), w, h)))
    with pytest.raises(RuntimeError): film.build(funncut.clean_project(spec()["project"]), str(tmp / "o"), speak=lambda t, v: None)
    assert got == [aiart.pkey(aiart.clear(p), 1344, 768) for p in images.job_prompts(spec())]


def test_last_way_out_and_drawn_videos(im):
    images, aiart, r, tmp = im; old = {"spec": spec(), "since": time.time() - 49 * 3600, "t": 0}
    assert images.ready(old) and old["spec"]["soft"]
    assert images.ready({"spec": {"type": "topic", "job": "otp"}}) and images.ready({"spec": dict(spec(), id="rv12", job="fc:rv12")})


def test_first_run_is_short_and_failures_stop(im, monkeypatch):
    images, aiart, r, tmp = im; sent = []; monkeypatch.setattr(images.movie, "push", lambda s, c, **k: sent.append(c)); monkeypatch.setattr(images.movie, "status", lambda s: "error")
    r.STATE["remote"] = {"fc:x1": {"spec": spec(60), "status": "waiting", "t": 1, "tries": 0}}
    for _ in range(20): images.tick()
    assert len(sent[0]["jobs"]) == 40 and len(sent) == 8


def test_no_soft_picture_when_sharp_is_asked(im, monkeypatch):
    images, aiart, r, tmp = im; monkeypatch.setenv("GF_SHARP", "1"); monkeypatch.setattr(aiart, "_cloudflare", lambda *a: None); monkeypatch.setattr(aiart, "_gemini", lambda *a: None); monkeypatch.setattr(aiart, "_key", lambda: "")
    monkeypatch.setattr(aiart, "_get", lambda *a, **k: pytest.fail("asked the soft service")); assert aiart.fetch("a hill") is None


def test_mantra_pictures_change(im):
    import show
    a, b = (show.jaap_prompts("Shiva", s) for s in (1, 2)); assert len(set(a)) == 4 and a != b and show.jaap_prompts("Shiva", 1) == a


def test_deities_and_no_negations(im):
    import show, re, ast
    assert {m[1] for m in show.BB.MANTRAS} <= set(show.IDOL)
    s = open(im[0].HERE + "/images/img_kernel.py").read(); ns = {"re": re}
    exec(s[s.index("def positive(p)"):s.index("def save(j, img)")], ns)
    p = ns["indian"]("stone idol of Shiva, no people, no text"); assert "people" not in p and "faces" not in p and "text" not in p
    assert "ubscribe" not in ns["indian"]("smiling host next to a subscribe button, home") and "Indian faces" in ns["indian"]("a woman sewing") and not any(" no " in x or "people" in x for x in show.jaap_prompts("Hanuman", 3))


def test_week_and_spare_time(im, monkeypatch):
    import datetime as D; images, aiart, r, tmp = im
    assert images.week_id(D.date(2027, 1, 1)) != images.week_id(D.date(2027, 1, 2)) == images.week_id(D.date(2027, 1, 8))
    sent = []; monkeypatch.setattr(images.movie, "push", lambda s, c, **k: sent.append(s)); r.STATE["remote"] = {}
    s = images.st(); s["week"][images.week_id()] = 1400; images.save(s); images.tick(); assert not sent
    r.STATE["remote"] = {"fc:x1": {"spec": spec(3), "status": "waiting", "t": 1, "tries": 0}}; images.tick(); assert len(sent) == 1

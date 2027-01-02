import os, sys, subprocess, datetime, pytest
from test_line_up import env  # noqa: F401


@pytest.fixture
def box(env, monkeypatch):
    sys.modules.pop("livebox", None); import livebox as L
    r, P = env; P._save("tokens/jb.json", {"refresh_token": "x", "channel_id": "jb"}); monkeypatch.setattr(L, "seconds", lambda f: 1200.0); L.BUSY.clear(); L.ACCESS.clear()
    yield L, r, P
    sys.modules.pop("livebox", None)


def video(L, P, v, slot="gf", part=True, **kw):
    os.makedirs(f"{P.OUT}/{v}", exist_ok=True); open(f"{P.OUT}/{v}/video.mp4", "w").close()
    if part: os.makedirs(f"{L.LIB}/{slot}", exist_ok=True); open(f"{L.LIB}/{slot}/{v}.ts", "w").close()
    return P.add_post({"slot": slot, "src": v + "/video.mp4", "title": f"वीडियो {v} | चैनल", "status": "uploaded", "yt_id": "y" + v, "uploaded_at": "2027-01-0" + v[-1], "publish_at": "2027-01-01T10:00+05:30", **kw})


def test_no_live_without_enough_rested_videos(box):
    L, r, P = box
    for v in ("a1", "a2"): video(L, P, v)
    assert L.pick("gf", "2027-01-05") == []
    video(L, P, "a3"); assert [i["vid"] for i in L.pick("gf", "2027-01-05")] == ["a3", "a2", "a1"]
    P._save("live_blocks.json", {"aired": {"a1": "2027-01-04"}}); assert L.pick("gf", "2027-01-05") == []
    assert len(L.pick("gf", "2027-01-07")) == 3


def test_news_planned_and_other_channels_stay_out(box):
    L, r, P = box
    for v in ("a1", "a2", "a3"): video(L, P, v)
    video(L, P, "news-4"); video(L, P, "a5", status="scheduled"); video(L, P, "a6", slot="jb")
    assert {i["vid"] for i in L.pick("gf", "2027-01-05")} == {"a1", "a2", "a3"}


def test_parts_are_ordered_once_and_only_for_existing_files(box, monkeypatch):
    L, r, P = box; monkeypatch.setattr(L, "FREE_GB", 0); video(L, P, "a1", part=False); video(L, P, "a2"); video(L, P, "a3", part=False); os.remove(f"{P.OUT}/a3/video.mp4")
    L.order_parts(); L.order_parts(); assert list(r.STATE["remote"]) == ["live:a1"]
    assert r.art_job(r.STATE["remote"]["live:a1"]["spec"]) and r.pictures_ready(r.STATE["remote"]["live:a1"])
    os.remove(f"{P.OUT}/a1/video.mp4"); L.order_parts(); assert not r.STATE["remote"]


def test_a_part_is_never_planned_as_an_upload(box):
    L, r, P = box; n = len(P.posts()); os.makedirs(P.OUT + "/live-a1"); open(P.OUT + "/live-a1/part.ts", "w").close()
    r.post_job({"type": "livepart", "ch": "jb", "vid": "a1"}, "live-a1")
    assert os.path.exists(L.LIB + "/jb/a1.ts") and len(P.posts()) == n and not os.path.exists(P.OUT + "/live-a1")


def test_start_time_off_switch_and_once_a_day(box):
    L, r, P = box; t = lambda d, h, m: datetime.datetime(2027, 1, d, h, m, tzinfo=P.IST)
    assert L.due("gf", t(4, 20, 15)) is None and L.due("gf", t(5, 20, 0)) is None
    assert L.due("gf", t(5, 20, 15)) == t(5, 20, 30) and L.due("gf", t(5, 21, 40)) is None
    L.put("gf", day="2027-01-05"); assert L.due("gf", t(5, 20, 15)) is None and L.due("gf", t(6, 20, 15))
    P.save_settings({"live_blocks": "off"}); assert L.due("gf", t(6, 20, 15)) is None


def test_texts_fit_youtube(box):
    L, r, P = box; items = [{"title": "बहुत लंबा शीर्षक " * 9 + "| x", "s": 400.0}] * 60
    for s in L.CONF:
        t, d = L.texts(s, "2027-01-05", items, 30); assert len(t) <= 100 and t.endswith("05-01-2027") and len(d.encode()) <= 4900 and "0:00 " in d and "0:30 " in d and "AI" in d and "<" not in d


def test_block_makes_label_and_never_shows_the_key(box, monkeypatch, capsys):
    L, r, P = box; calls = []
    for v in ("a1", "a2", "a3"): video(L, P, v)
    def call(slot, path, q, method="POST", data=None):
        calls.append((path, method, data))
        return {"id": "S", "cdn": {"ingestionInfo": {"ingestionAddress": "rtmp://x", "streamName": "SECRETKEY"}}} if path == "liveStreams" else {"id": "B"}
    monkeypatch.setattr(L, "call", call); monkeypatch.setattr(L, "encode", lambda *a, **k: None); monkeypatch.setattr(L, "set_cover", lambda *a: None); sent = []
    monkeypatch.setattr(L, "push", lambda files, d, st: sent.append((files, st["key"])) or True)
    L.block("gf", "2027-01-05", P.now() - datetime.timedelta(minutes=1)); s = L.public()["channels"]["gf"]
    assert s["state"] == "done" and s["yt_id"] == "B" and len(sent[0][0]) == 4 and sent[0][1] == "SECRETKEY"
    v = next(d for p, m, d in calls if p == "videos"); assert v["status"]["containsSyntheticMedia"] and v["status"]["privacyStatus"] == "public"
    assert "SECRETKEY" not in str(r.status()) + capsys.readouterr().out and L.pick("gf", "2027-01-06") == []


def test_failed_start_leaves_no_empty_live(box, monkeypatch):
    L, r, P = box; calls = []
    for v in ("a1", "a2", "a3"): video(L, P, v)
    def call(slot, path, q, method="POST", data=None):
        calls.append((path, method))
        if path.endswith("bind"): raise RuntimeError("HTTP 403: The user is not enabled for live streaming.")
        return {"id": "S", "cdn": {"ingestionInfo": {"ingestionAddress": "rtmp://x", "streamName": "K"}}} if path == "liveStreams" else {"id": "B"}
    monkeypatch.setattr(L, "call", call); monkeypatch.setattr(L, "encode", lambda *a, **k: None)
    L.block("gf", "2027-01-05", P.now()); s = L.public()["channels"]["gf"]
    assert s["state"] == "failed" and "24 ghante" in s["note"] and ("liveBroadcasts", "DELETE") in calls and s["yt_id"] is None


def test_answers_from_youtube(box):
    L, *_ = box; assert L.why("HTTP 403: Request had insufficient authentication scopes.")[0] == "reconnect"
    assert L.why("HTTP 403: The user is not enabled for live streaming.")[0] == "enable"


def test_real_parts_join_and_reach_an_rtmp_style_output(tmp_path, env):
    sys.modules.pop("livebox", None); import livebox as L; d = str(tmp_path)
    for n, (size, fps, rate) in enumerate((("3840x2160", 24, 48000), ("1280x720", 30, 24000))):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r={fps}:d=5", "-f", "lavfi", "-i", f"sine=440:r={rate}:d=5", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", f"{d}/s{n}.mp4"], check=True)
        L.encode(f"{d}/s{n}.mp4", f"{d}/p{n}.ts")
    from PIL import Image; Image.new("RGB", (1280, 720), "navy").save(d + "/c.jpg"); L.encode(d + "/c.jpg", d + "/i.ts", inp=("-loop", "1", "-framerate", "30"), seconds=4)
    os.makedirs(d + "/rtmp"); assert L.push([d + "/i.ts", d + "/p0.ts", d + "/p1.ts"], d, {"url": d + "/rtmp", "key": "x.flv"})
    e = subprocess.run(["ffmpeg", "-v", "error", "-i", d + "/rtmp/x.flv", "-f", "null", "-"], capture_output=True, text=True); assert e.returncode == 0 and e.stderr == ""
    n = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=width,height,nb_read_frames", "-of", "csv=p=0", d + "/rtmp/x.flv"], text=True)
    w, h, f = n.strip().strip(",").split(","); assert (w, h) == ("1920", "1080") and 415 <= int(f) <= 425
    sys.modules.pop("livebox", None)


def test_old_live_parts_make_room_but_new_ones_stay(box, monkeypatch):
    L, r, P = box
    for v in ("a1", "a2", "a3"): video(L, P, v)
    P._save("live_blocks.json", {"aired": {"a1": "2027-01-05", "a2": "2027-01-06"}}); monkeypatch.setattr(L, "used", lambda s: len(os.listdir(f"{L.LIB}/{s}")) if s == "gf" else 0); monkeypatch.setattr(L, "SLOT_GB", 3.5)
    L.tidy(); assert sorted(os.listdir(L.LIB + "/gf")) == ["a2.ts", "a3.ts"]


def test_a_live_that_ran_is_never_deleted(box, monkeypatch):
    L, r, P = box; calls = []
    for v in ("a1", "a2", "a3"): video(L, P, v)
    monkeypatch.setattr(L, "call", lambda slot, path, q, method="POST", data=None: calls.append(method) or {"id": "B", "cdn": {"ingestionInfo": {"ingestionAddress": "rtmp://x", "streamName": "K"}}})
    monkeypatch.setattr(L, "encode", lambda *a, **k: None); monkeypatch.setattr(L, "set_cover", lambda *a: None)
    def boom(*a): raise OSError("x")
    monkeypatch.setattr(L, "push", boom); L.block("gf", "2027-01-05", P.now()); assert "DELETE" not in calls and L.public()["channels"]["gf"]["yt_id"] == "B"

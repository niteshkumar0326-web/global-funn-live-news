from test_line_up import env  # noqa: F401
LIMIT = 'Meta 400: {"error":{"message":"We limit how often you can post, comment or do other things"}}'


def test_facebook_limit_pauses_the_page_and_the_post_goes_later(env, monkeypatch):
    r, P = env; import importlib, meta; importlib.reload(meta)
    P._save("channels.json", [{"slot": "tv", "name": "t", "meta_on": True, "fb_page": "pg"}])
    monkeypatch.setattr(meta, "acct", lambda: {"pages": [{"id": "pg", "name": "x"}]}); monkeypatch.setattr(meta, "telegram", lambda p: {})
    monkeypatch.setattr(meta, "meta_file", lambda s: s); calls = []
    def reel(*a): calls.append(1); raise RuntimeError(LIMIT)
    monkeypatch.setattr(meta, "fb_reel", reel); post = {"id": "1", "slot": "tv", "kind": "short", "src": "a/s.mp4", "title": "t"}
    assert meta.share(post)["fb_wait"] and meta.share(post)["fb_wait"] and len(calls) == 1  # the second never reaches Facebook
    at = P.now().isoformat(timespec="minutes")
    P._save("posts.json", [{**post, "id": str(i), "status": "uploaded", "uploaded_at": at, "fb_wait": True} for i in range(3)])
    assert not meta.fb_retry_next() and meta.JOBS.empty()
    P._save("fb_hold.json", {}); assert not meta.fb_retry_next()  # the reel file is gone: nothing to send
    __import__("os").makedirs(P.OUT + "/a", exist_ok=True); open(P.OUT + "/a/s.mp4", "w").write("x")
    assert meta.fb_retry_next() and meta.JOBS.qsize() == 1
    monkeypatch.setattr(meta, "fb_reel", lambda *a: "ok"); assert meta.share(meta.JOBS.get()) == {"fb_id": "ok", "fb_wait": False}

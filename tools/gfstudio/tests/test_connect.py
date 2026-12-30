import pytest, time
from test_line_up import env  # noqa: F401


def go(P, monkeypatch, got):
    def req(url, *a, **k):
        if "token" in url: return {"refresh_token": "new", "access_token": "a", "scope": "youtube.force-ssl"}
        return {"items": [{"id": got, "snippet": {"title": got}}]}
    monkeypatch.setattr(P, "req", req); P._save("settings.json", {"client_id": "x", "client_secret": "y"}); P.NONCES["n"] = ("gf", time.time())
    return P.oauth_callback({"state": ["n"], "code": ["c"]})


def test_connecting_again_keeps_the_old_link_when_another_channel_is_picked(env, monkeypatch):
    r, P = env
    with pytest.raises(RuntimeError): go(P, monkeypatch, "other")
    assert P.token("gf")["refresh_token"] == "x"
    go(P, monkeypatch, "gf"); assert P.token("gf")["refresh_token"] == "new"

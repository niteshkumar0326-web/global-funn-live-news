import json, os
from test_line_up import env, tid  # noqa: F401

HI = "क्या आपको भी रात को देर तक नींद नहीं आती? आज जानिए AI से।"
RO = "kya aapko bhi raat ko bistar par letne ke baad der tak neend nahi aati?"


def test_roman_scripts_are_rewritten_before_upload(env, monkeypatch):
    import funncut, llm
    r, P = env; os.makedirs(r.FC_DIR, exist_ok=True); r.STATE.pop("roman", None)
    for n, say in (("autobad", RO), ("autogood", HI), ("autoold", RO)):
        json.dump({"project": {"title": n, "scenes": [{"say": say}, {"kind": "title", "say": ""}]}, "slots": ["tv"]}, open(f"{r.FC_DIR}/{n}.json", "w"))
        P.add_post({"slot": "tv", "src": f"fc-{n}/video.mp4", "title": n, "status": "uploaded" if n == "autoold" else "scheduled", "publish_at": "2099-01-01T10:00+05:30"})
    r.roman_scripts(); assert [p["title"] for p in P.posts()] == ["autogood", "autoold"] and r.STATE["roman_todo"] == ["autobad"]
    ans = {"lines": [RO]}; monkeypatch.setattr(llm, "ask_json", lambda *a, **k: ans); monkeypatch.setattr(r.time, "sleep", lambda s: None)
    import pytest
    with pytest.raises(RuntimeError): r.resolve("fc:autobad")  # never rendered while the script is unreadable
    ans["lines"] = [HI]; r.roman_redo()
    assert "fc:autobad" in r.STATE["queue"] and not r.STATE["roman_todo"]
    assert json.load(open(f"{r.FC_DIR}/autobad.json"))["project"]["scenes"][0]["say"] == HI


def test_hindi_with_a_few_english_words_is_fine():
    import funncut
    assert not funncut.is_roman({"scenes": [{"say": "यह फ़ोन 5G है और इसमें AMOLED स्क्रीन के साथ बड़ी बैटरी मिलती है"}]}) and funncut.is_roman({"scenes": [{"say": RO}]})

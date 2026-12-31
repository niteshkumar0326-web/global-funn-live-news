"""Owner 30 Dec 2026: no plucked/bell-like music, silent picture changes, crystal clear pictures.
Every render made since then carries "clean" in its meta.json (runner.render). A planned video without it is not uploaded:
it stays on the plan, is rendered again (GitHub first, earliest upload first) and then gets a new upload time.
Movie reviews (voice only), news and files put in by hand are left alone."""
import os, re, json, time, datetime
import pulse

CLEAN = 3; TRIES = 3  # 1 = clean sound, no haze; 2 = also its own sharp pictures (images.py); 3 = mantra pictures without strangers, with the right deity


def folder(p): return (p.get("src") or "").split("/")[0]


def meta(d):
    try: return json.load(open(f"{pulse.OUT}/{d}/meta.json", encoding="utf-8"))
    except (OSError, ValueError): return None


def topic_ids():
    import runner
    if time.time() - _T["t"] > 600: _T.update(t=time.time(), v={t["id"]: t for t in runner.topics()})
    return _T["v"]


_T = {"t": 0, "v": {}}


def ours(d): return bool(re.match(r"(show|bgm|fc)-", d)) and not d.startswith("fc-rv") or d in topic_ids()


def waits(p):
    """is this planned upload an old render that has to be made again first?"""
    d = folder(p)
    if not d or not ours(d): return False
    m = meta(d); return m is not None and (int(m.get("clean") or 0) < level(d, m) or bare(d, m))


_B = {}
def bare(d, m=None):
    """made on the small server without its pictures (drawn trees and hills): since the film engine every picture video has "film": true.
    Comedies with real clips are made by the old renderer on purpose"""
    m = m or meta(d) or {}
    if m.get("film") is not False or not int(m.get("clean") or 0): return False
    if d.startswith("fc-") and not d.startswith("fc-rv"):
        if d not in _B:
            import runner
            try: _B[d] = not any(str(s.get("art") or "").startswith(("video:", "media:")) for s in json.load(open(f"{runner.FC_DIR}/{d[3:]}.json", encoding="utf-8"))["project"]["scenes"])
            except Exception: _B[d] = True
        return _B[d]
    return m.get("show") == "katha"


def bare_uploads():
    """uploads made without pictures: the old video goes private (pulse.hide_list), the post waits for the new render and goes up again"""
    f = pulse.OUT + "/../pulse/bare_uploads.json"
    try: h = json.load(open(f))
    except (OSError, ValueError): h = []
    n = 0
    with pulse.LOCK:
        ps = pulse.posts()
        for p in ps:
            if p["status"] == "uploaded" and p.get("yt_id") and (p.get("uploaded_at") or "") > "2026-12-30T18" and ours(folder(p)) and bare(folder(p)):
                h.append([p["slot"], p["yt_id"]]); pulse.log("no pictures, made again:", p["slot"], p["kind"], p["yt_id"], p["title"][:50]); n += 1
                for k in ("yt_id", "uploaded_at", "thumb_note"): p.pop(k, None)
                p.update(status="scheduled", publish_at=pulse.now().isoformat(timespec="minutes"), redo=True)
        if n: json.dump(h, open(f, "w")); pulse._save("posts.json", ps)
    return n


def level(d, m):
    """AI-picture videos need the sharp pictures too; drawn ones (loops, cards, cartoons) and bhajans (own pictures already) only the clean sound"""
    if m.get("show") == "bhakti": return 3
    return 2 if d.startswith("fc-") or m.get("show") == "katha" and re.fullmatch(r"show-[a-z0-9]+-\d{4}-\d\d-\d\d-\d+", d) else 1


def stamp(d):
    m = meta(d)
    if m is not None:
        m["clean"] = CLEAN; json.dump(m, open(f"{pulse.OUT}/{d}/meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def spec_of(d, m, st):
    """the render job that makes this folder again, with the same script or episode: (job, spec) or None"""
    import runner
    if d.startswith("fc-"): return "fc:" + d[3:], runner.resolve("fc:" + d[3:])
    x = re.fullmatch(r"(show|bgm)-([a-z0-9]+)-(\d{4}-\d\d-\d\d)-(\d+)", d)
    if x and x[1] == "bgm":
        j = f"bgm:{x[2]}:{x[3]}:{x[4]}:{m.get('preset') or 'bhakti'}"; return j, {"type": "bgm", "job": j, "slot": x[2]}
    if x:
        c = next((c for c in pulse.slots() if c["slot"] == x[2]), None)
        if not c: return None
        ep = (st.get("katha_used") or {}).get(d) or (st.get("toon_used") or {}).get(d) or m.get("episode"); kind = m.get("show")
        if kind in ("katha", "toon") and not ep: return None
        j = f"show:{x[2]}:{x[3]}:{x[4]}:{kind}"
        return j, {"type": "show", "job": j, "slot": x[2], "day": x[3], "k": x[4], "kind": kind, "name": c["name"], "ep": ep if kind in ("katha", "toon") else None}
    if d in topic_ids(): return d, runner.resolve(d)
    return None


def songs_again(ids):
    """bhajans: same song, new picture; the song worker renders what is not in "made" """
    import songs
    s = songs.st(); n = 0
    for i in ids:
        if i in s.get("made", []): s["made"].remove(i); n += 1
    if n: songs.save(s); pulse.log("bhajan pictures to make again:", n)


def tick():
    """every few minutes: ask for missing renders, give finished ones a new upload time"""
    import runner
    st = runner.STATE
    if st.get("redo_level") != f"{CLEAN}b": st["redo_level"] = f"{CLEAN}b"; st["redo_tries"] = {}
    bare_uploads()
    tries = st.setdefault("redo_tries", {}); todo = {}
    with pulse.LOCK:
        ps = pulse.posts(); late = pulse.now().isoformat(timespec="minutes"); changed = False
        for p in sorted(ps, key=lambda p: (p.get("publish_at") or "", p.get("kind") != "long")):
            if p["status"] != "scheduled": continue
            if waits(p): todo.setdefault(folder(p), p.get("publish_at") or ""); p["redo"] = True; changed = True
            elif p.pop("redo", None):
                changed = True
                if (p.get("publish_at") or "") < late:  # its time passed while it was made again
                    p["publish_at"] = "2000-01-01T00:00"; pulse._save("posts.json", ps); p["publish_at"] = pulse.next_slot_time(p["slot"], p["kind"]).isoformat(timespec="minutes")
                    pulse.log("clean version ready, new time", p["publish_at"], p["title"][:50])
        if changed: pulse._save("posts.json", ps)
    pull_up()
    song = [d[5:] for d in todo if re.match(r"show-", d) and not re.fullmatch(r"show-[a-z0-9]+-\d{4}-\d\d-\d\d-\d+", d)]
    if song: songs_again(song)
    with runner.LOCK: busy = set(st.get("queue", [])) | set(st.get("remote", {})) | {st.get("running")}
    n = 0
    for i, d in enumerate(sorted(todo, key=todo.get)):  # i * 15 min: earliest upload first, and this small server takes over late ones one by one
        if d[5:] in song or tries.get(d, 0) >= TRIES: continue
        try: r = spec_of(d, meta(d) or {}, st)
        except Exception as e: tries[d] = tries.get(d, 0) + 1; pulse.log("redo", d, str(e)[:160]); continue
        if not r or not r[1] or r[0] in busy: continue
        with runner.LOCK:
            st.setdefault("remote", {})[r[0]] = {"spec": r[1], "status": "waiting", "t": time.time() + i * 900, "tries": 0}; tries[d] = tries.get(d, 0) + 1; n += 1
    if n:
        with runner.LOCK: runner.save_state(st)
        pulse.log("made again with clean sound and picture:", n, "of", len(todo))


def pull_up(days=14):
    """a channel whose next uploads are held does not stay empty: its finished videos move into the free hours of today and the next days"""
    n = 0
    with pulse.LOCK:
        ps = pulse.posts(); t = pulse.now(); far = (t + datetime.timedelta(days=days)).isoformat(); held = {p["slot"] for p in ps if p["status"] == "scheduled" and (p.get("redo") or pulse.newer(p["slot"]))}
        free = [p for p in ps if p["slot"] in held and p["status"] == "scheduled" and p.get("kind") in ("long", "short") and not p.get("redo") and t.isoformat() < (p.get("publish_at") or "") < far]
        for p in sorted(free, key=lambda p: (p["kind"] != "long", p["publish_at"])):
            old = p["publish_at"]; big = next((q["publish_at"] for q in ps if p["kind"] == "short" and q.get("kind") == "long" and folder(q) == folder(p) and q["slot"] == p["slot"] and q["status"] == "scheduled" and not q.get("redo")), None)
            p["publish_at"] = "2000-01-01T00:00"; pulse._save("posts.json", ps)
            new = pulse.next_slot_time(p["slot"], p["kind"], datetime.datetime.fromisoformat(big).replace(tzinfo=t.tzinfo) if big else None).isoformat(timespec="minutes")
            p["publish_at"] = new if new[:10] < old[:10] or pulse.newer(p["slot"]) and new[:13] < old[:13] else old; n += p["publish_at"] != old
            if p["publish_at"] != old: pulse.log("moved up", p["slot"], p["kind"], old[:16], "->", new[:16], p["title"][:50])
        pulse._save("posts.json", ps)
    return n


def public():
    import runner
    ps = [p for p in pulse.posts() if p["status"] == "scheduled"]; w = {folder(p) for p in ps if waits(p)}
    return {"clean": CLEAN, "videos_waiting": len(w), "posts_waiting": sum(waits(p) for p in ps), "posts_ready": sum(not waits(p) for p in ps),
            "gave_up": [d for d in w if runner.STATE.get("redo_tries", {}).get(d, 0) >= TRIES and not any(d.split("-", 1)[-1] in j for j in runner.STATE.get("remote", {}))][:20]}

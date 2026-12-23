"""GitHub Actions render worker for the CreatorPulse engine.

Runs on a free GitHub runner (4 vCPU / 16 GB): asks the VPS for queued render jobs, renders each with the very same
engine code, and sends the finished folder back as a zip. Proves who it is with a GitHub OIDC token, so no secret is
stored anywhere. Stops when the queue is empty or the time budget is used.

Env: STUDIO_URL (default http://201.18.192.185:8090), BUDGET_MIN (default 300), GF_DATA (work dir).
"""
import os, sys, json, time, zipfile, shutil, urllib.request, urllib.error, urllib.parse, traceback

STUDIO = os.environ.get("STUDIO_URL", "http://201.18.192.185:8090").rstrip("/")
BUDGET = time.time() + int(os.environ.get("BUDGET_MIN", "300")) * 60
AUD = "gfstudio-render"


def oidc():
    u, t = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"], os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]
    req = urllib.request.Request(u + "&audience=" + AUD, headers={"Authorization": "Bearer " + t})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())["value"]


def call(path, data=None, headers=None, timeout=60):
    h = {"Authorization": "Bearer " + oidc(), **(headers or {})}
    req = urllib.request.Request(STUDIO + path, data=data, headers=h, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def claim():
    for i in range(3):
        try: return call("/api/remote/claim").get("spec")
        except Exception as e:
            print("claim failed:", e, flush=True); time.sleep(10 * (i + 1))
    return None


def send(job, name, out_dir):
    zp = f"/tmp/{name}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        for dp, _, fns in os.walk(os.path.join(out_dir, name)):
            for fn in fns:
                p = os.path.join(dp, fn)
                z.write(p, os.path.relpath(p, out_dir))
    size = os.path.getsize(zp)
    q = urllib.parse.urlencode({"job": job, "name": name})
    for i in range(4):
        try:
            with open(zp, "rb") as fh:
                r = call(f"/api/remote/result?{q}", data=fh, headers={"Content-Type": "application/zip", "Content-Length": str(size)}, timeout=1800)
            print(f"sent {name} ({size / 1e6:.0f} MB):", r, flush=True)
            os.remove(zp); return True
        except urllib.error.HTTPError as e:
            print("send rejected:", e.code, e.read()[:300], flush=True)
            if e.code in (400, 409): break
        except Exception as e:
            print("send failed:", e, flush=True)
        time.sleep(20 * (i + 1))
    return False


def selftest():
    """render one topic video (voice + engine + cinematic pass) and one short music bed here, send nothing"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import runner
    runner.BGM_MIN = "1"
    for spec in ({"type": "topic", "job": "t", "meta": next(t for t in runner.topics() if t["id"] == os.environ.get("SELFTEST_TOPIC", "otp"))},
                 {"type": "bgm", "job": "bgm:gf:2026-12-23:9:focus", "slot": "gf"}):
        t0 = time.time(); name = runner.render(spec)
        files = {f: round(os.path.getsize(os.path.join(runner.OUT, name, f)) / 1e6, 1) for f in os.listdir(os.path.join(runner.OUT, name))}
        print(f"SELFTEST {spec['type']} -> {name} in {time.time() - t0:.0f}s {files}", flush=True)


def main():
    if os.environ.get("SELFTEST") == "1":
        return selftest()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import runner  # same engine code as the VPS; GF_DATA points at this runner's scratch space
    done = 0
    while time.time() < BUDGET:
        spec = claim()
        if not spec:
            break
        job = spec.get("job") or spec.get("meta", {}).get("id")
        print("=== job", job, flush=True)
        try:
            name = runner.render(spec)
            if not name or not os.path.isdir(os.path.join(runner.OUT, name)):
                raise RuntimeError("render made nothing")
            if not send(job, name, runner.OUT):
                raise RuntimeError("could not deliver the result")
            shutil.rmtree(os.path.join(runner.OUT, name), ignore_errors=True)
            done += 1
        except Exception as e:
            traceback.print_exc()
            try: call("/api/remote/fail", data=json.dumps({"job": job, "error": str(e)[:300]}).encode(), headers={"Content-Type": "application/json"})
            except Exception as e2: print("fail report failed:", e2)
    print(f"finished: {done} job(s)", flush=True)


if __name__ == "__main__":
    main()

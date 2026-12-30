"""Offline smoke test for the packaged Windows workbench. Never use an existing workspace."""
import argparse
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time

APP = Path(__file__).resolve().parents[1] / "HarmoFlow.pyz"
HOST = "127.0.0.1"


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def call(port, path, body=None, session=None):
    conn = http.client.HTTPConnection(HOST, port, timeout=4)
    try:
        headers = {}
        if session:
            headers.update({"Cookie": session[0], "X-CSRF": session[1], "X-HarmoFlow": "studio",
                            "Origin": f"http://{HOST}:{port}", "Content-Type": "application/json"})
        conn.request("GET" if body is None else "POST", path,
                     body=None if body is None else json.dumps(body), headers=headers)
        res = conn.getresponse()
        raw = res.read()
        if path == "/":
            require(res.status == 200 and b"HarmoFlow" in raw, "not a HarmoFlow page")
            token = re.search(rb'name="csrf" content="([0-9a-f]{64})"', raw)
            require(token, "no session")
            return res.getheader("Set-Cookie").split(";", 1)[0], token[1].decode()
        return res.status, json.loads(raw)
    finally:
        conn.close()


@contextmanager
def workspace(app, profile, env):
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        port = probe.getsockname()[1]
    cmd = [sys.executable, "-I", "-B", "-X", "utf8", str(app)]
    opts = ["--profile", profile, "--port", str(port)]
    cfg = dict(cwd=app.parent, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    expected = json.loads(subprocess.check_output(cmd + ["start", "--dry-run"] + opts, **cfg))
    require(expected["build"] == digest(app), "unexpected executable")
    proc = subprocess.Popen(cmd + ["serve"] + opts, **cfg, stdin=subprocess.DEVNULL)
    owned = False
    try:
        for _ in range(80):
            require(proc.poll() is None, "workspace failed to start")
            try:
                code, health = call(port, "/health")
            except OSError:
                time.sleep(0.1)
                continue
            require(code == 200 and health.get("name") == "HarmoFlow Studio"
                    and all(health.get(k) == expected[k] for k in ("workspace", "build")),
                    "unexpected listener")
            owned = True
            break
        require(owned, "workspace timeout")
        yield port, call(port, "/")
    finally:
        try:
            if owned and proc.poll() is None:
                stopped = subprocess.check_output(cmd + ["stop"] + opts, timeout=15, **cfg)
                require(json.loads(stopped).get("stopped") is True, "shutdown was not confirmed")
                require(proc.wait(timeout=5) == 0, "abnormal shutdown")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)


def run(dry):
    require(os.name == "nt" and APP.is_file(), "Run build.py first on Windows 11")
    result = dict(dry_run=dry, artifact=APP.name, sha256=digest(APP),
                  profiles=["demo", "local"], host=HOST)
    if dry:
        return result
    with tempfile.TemporaryDirectory(prefix="harmoflow-check-") as name:
        root = Path(name)
        app = Path(shutil.copyfile(APP, root / APP.name))
        env = {k: v for k, v in os.environ.items()
               if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "SYSTEMDRIVE", "PATH", "USERPROFILE"}}
        env["LOCALAPPDATA"] = str(root / "state")
        with workspace(app, "demo", env) as (port, session):
            code, index = call(port, "/api/projects", session=session)
            require(code == 200 and index["offlineReview"] and len(index["projects"]) == 1, "demo missing")
            versions = index["projects"][0]["revisions"]
            require(len(versions) == 2 and all(v["state"] == "EXAMPLE" and not v["bound"] for v in versions),
                    "unexpected bound version")
            code, page = call(port, "/api/projects/" + versions[0]["id"], session=session)
            require(code == 200 and page["correction"]["origin"] == "SIMULATED" and not page["jobs"]
                    and page["remote"] is None and page["info"] is None and not page["correction"]["canSubmit"],
                    "demo must have no official record")
            editor = "/api/materials/contacts"
            scope = dict(id=page["id"], serial=page["materials"]["serial"],
                         buffer=page["materials"]["buffer"]["serial"])
            code, contact = call(port, editor, scope, session)
            require(code == 200 and contact["id"] == page["id"] and
                    contact["values"] == {"reviewerPhone": "", "reviewerEmail": "", "reviewerName": ""},
                    "unexpected contact scope")
            require(call(port, editor, scope)[0] == 403, "editor requires a local session")
            for key in ("serial", "buffer"):
                stale = {**scope, key: scope[key] + 1}
                require(call(port, editor, stale, session)[0] == 409, "stale editor accepted")
            result["editor_scope"] = "current version and draft only"
            for action in ("design", "submit"):
                body = dict(id=page["id"], expectedVersion=page["version"], requestKey=secrets.token_hex(16))
                code, response = call(port, "/api/actions/" + action, body, session)
                require(code == 403 and "离线" in response["error"]["message"], "demo must refuse " + action)
            require(not call(port, "/api/projects", session=session)[1]["active"], "unexpected job")
            result["demo_versions"] = [v["code"] for v in versions]
            result["blocked_in_demo"] = ["design", "submit"]
        with workspace(app, "local", env) as (port, session):
            code, index = call(port, "/api/projects", session=session)
            require(code == 200 and not index["offlineReview"] and not index["projects"]
                    and not index["codexEnabled"] and not index["active"], "unisolated workspace")
            code, response = call(port, "/api/actions/submit", {}, session)
            require(code == 403 and "未开放" in response["error"]["message"], "unexpected submission path")
            result["local_projects"] = len(index["projects"])
            result["blocked_in_local"] = ["submit"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(run(parser.parse_args().dry_run)))

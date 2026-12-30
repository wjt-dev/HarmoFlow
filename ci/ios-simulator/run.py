"""A simulator-only job. No developer account, code distribution, or store commands."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import time
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE = ROOT / "ios-evidence"
WORKFLOW = ".github/workflows/harmoflow-ios-simulator.yml"
PIN = {"runner": "macos-26-intel", "arch": "x86_64", "xcode": "26.3", "build": "17C529",
       "sdk": "26.2", "runtime": "com.apple.CoreSimulator.SimRuntime.iOS-26-2",
       "device": "com.apple.CoreSimulator.SimDeviceType.iPhone-17"}
GENERATOR = "https://github.com/yonaskolb/XcodeGen/releases/download/2.44.1/xcodegen.zip"
ARCHIVE = "a2e905fb68446e9bb4008cdfe2e13e3f176d0cbcca828b71770f8e53fca91b73"
BINARY = "a450f63bdd650c280cfce0fef6c94dbb19c5bf8dc32811361fd5d2e912718503"
PROJECT = {"project.json", "Sources/NativeApplication.swift", "UITests/AcceptanceTests.swift"}
CASES = {"testFrozenRequirements": "steps", "testIndependentPath": "holdout"}


def require(condition, error):
    if not condition:
        raise ValueError(error)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashed(obj):
    return sha(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def save(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, ensure_ascii=False)


def inputs():
    doc = json.loads((HERE/"manifest.json").read_bytes())
    require(doc["kind"] == "SYNTHETIC_SIMULATOR_ONLY" and doc["toolchain"] == PIN, "wrong target")
    files = {name: sha((HERE/name).read_bytes()) for name in sorted(PROJECT)}
    require(files == doc["files"] and hashed(files) == doc["sourceSha256"], "changed sources")
    require(sha((ROOT/WORKFLOW).read_bytes()) == doc["workflowSha256"]
            and sha((HERE/"run.py").read_bytes()) == doc["runnerSha256"], "changed CI files")
    require(hashed(doc["spec"]) == doc["specHash"] and hashed(doc["checks"]) == doc["checksSha256"],
            "unexpected specification or checks")
    for group in CASES.values():
        steps = doc["checks"][group]
        require(any(s.get("relaunch") is True and i > 0 and s["see"] == steps[i-1]["see"]
                    and s["see"] != steps[0]["see"] for i, s in enumerate(steps)), "missing restart check")
        require(steps[0]["see"] == steps[-1]["see"] and steps[-1].get("tap"), "missing reset")
    return doc


def check_tests(summary, tests, udid):
    require(summary.get("result") == "Passed" and summary.get("totalTestCount") == len(CASES)
            and summary.get("passedTests") == len(CASES) and summary.get("failedTests") == 0
            and summary.get("skippedTests") == 0 and not summary.get("expectedFailures"), "suite incomplete")
    devices = tests["devices"]
    require(len(devices) == 1 and devices[0]["deviceId"].lower() == udid.lower()
            and devices[0]["osVersion"] in (PIN["sdk"], PIN["sdk"]+".0"), "different simulator")
    def leaves(nodes):
        for n in nodes:
            if n["nodeType"] == "Test Case":
                yield n
            yield from leaves(n.get("children", []))
    rows = list(leaves(tests["testNodes"]))
    names = [row["name"].split("/")[-1].removesuffix("()") for row in rows]
    require(len(rows) == len(CASES) and set(names) == set(CASES)
            and all(row["result"] == "Passed" for row in rows), "missing or failed test")
    return names


def snapshots(folder, checks, udid):
    observed, pixels = {}, {}
    records = json.loads((folder/"manifest.json").read_bytes())
    require(isinstance(records, list), "unknown attachment format")
    by_file = {}
    for group in records:
        owner = group.get("testIdentifier", "")
        cases = [c for c in CASES if re.search(r"(?:^|[./ ])" + c + r"(?:\(\))?$", owner)]
        if len(cases) != 1 or "AcceptanceTests" not in owner:
            continue
        for item in group["attachments"]:
            key = item["exportedFileName"]
            require(Path(key).name == key and key not in by_file, "invalid attachment filename")
            if item.get("isAssociatedWithFailure") is True:
                continue
            if item.get("deviceId"):
                require(item["deviceId"].lower() == udid.lower(), "attachment from other device")
            by_file[key] = cases[0]
    for key, owner in by_file.items():
        obj = folder/key
        require(obj.is_file() and not obj.is_symlink(), "attachment missing")
        data = obj.read_bytes()
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            pixels[owner, sha(data)] = obj
        elif data.lstrip().startswith(b"{") and len(data) < 40000:
            packet = json.loads(data)
            if not {"path", "step", "values", "pngSha256"} <= packet.keys():
                continue
            pair = (packet["path"], packet["step"])
            require(pair[0] == owner and pair not in observed, "misattributed or duplicate readback")
            observed[pair] = packet
    want = {(case, s["id"]): s["see"] for case, key in CASES.items() for s in checks[key]}
    require(want.keys() == observed.keys(), "missing XCTest attachments")
    rows = []
    for key, expected in want.items():
        row = observed[key]
        require(row["values"] == expected and (key[0], row["pngSha256"]) in pixels, "UI readback or screenshot mismatch")
        require(re.fullmatch("[a-zA-Z0-9_]+", key[1]), "unexpected step")
        name = f"{key[0]}-{key[1]}.png"
        shutil.copyfile(pixels[key[0], row["pngSha256"]], EVIDENCE/name)
        rows.append(dict(row, screenshot=name))
    return rows


def execute(doc, record):
    work = Path(os.environ["RUNNER_TEMP"]) / "hf-ios-build"
    work.mkdir()
    commit = os.environ["GITHUB_SHA"]
    record.update(commit=commit, runId=os.environ["GITHUB_RUN_ID"], attempt=os.environ["GITHUB_RUN_ATTEMPT"],
                  imageVersion=os.environ.get("ImageVersion"), manifestSha256=sha((HERE/"manifest.json").read_bytes()),
                  sourceSha256=doc["sourceSha256"], files=doc["files"], commands=[])
    shutil.copyfile(HERE/"manifest.json", EVIDENCE/"manifest.json")

    def cmd(key, *argv, timeout=90):
        args = list(map(str, argv))
        print("+", key, *args, flush=True)
        start = time.monotonic()
        try:
            result = subprocess.run(args, cwd=work, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            (EVIDENCE/(key+".out")).write_bytes(e.stdout or b"")
            (EVIDENCE/(key+".err")).write_bytes(e.stderr or b"")
            record["commands"].append(dict(key=key, argv=args, exit=None, timedOut=True,
                                           seconds=round(time.monotonic()-start, 2)))
            print((e.stdout or b"").decode(errors="replace")[-1400:])
            raise
        (EVIDENCE/(key+".out")).write_bytes(result.stdout)
        (EVIDENCE/(key+".err")).write_bytes(result.stderr)
        record["commands"].append(dict(key=key, argv=args, exit=result.returncode,
                                       seconds=round(time.monotonic()-start, 2)))
        if result.returncode:
            print(result.stdout.decode(errors="replace")[-4000:], result.stderr.decode(errors="replace")[-2200:])
            raise RuntimeError(key + " failed")
        return result.stdout.decode().strip()

    def sim(key, *args, **kw):
        return cmd(key, "xcrun", "simctl", *args, **kw)

    require(cmd("source", "git", "-C", ROOT, "rev-parse", "HEAD") == commit, "wrong source")
    require(platform.machine() == PIN["arch"] and cmd("macos", "sw_vers", "-productVersion").startswith("26."),
            "wrong macOS image")
    xcode = cmd("xcode", "xcodebuild", "-version")
    sdk = cmd("sdk", "xcrun", "--sdk", "iphonesimulator", "--show-sdk-version")
    require(xcode.splitlines() == ["Xcode "+PIN["xcode"], "Build version "+PIN["build"]]
            and sdk == PIN["sdk"], "unexpected Xcode or SDK")
    record.update(xcode=xcode, sdk=sdk)
    runtimes = json.loads(sim("runtimes", "list", "runtimes", "-j"))["runtimes"]
    runtime = [r for r in runtimes if r["identifier"] == PIN["runtime"] and r["isAvailable"]]
    require(len(runtime) == 1 and runtime[0]["version"] == PIN["sdk"], "runtime unavailable")
    inventory = json.loads(sim("devices", "list", "devices", "available", "-j"))["devices"][PIN["runtime"]]
    phones = [d for d in inventory if d["isAvailable"] and d.get("deviceTypeIdentifier") == PIN["device"]]
    if not phones:
        types = json.loads(sim("types", "list", "devicetypes", "-j"))["devicetypes"]
        require(any(d["identifier"] == PIN["device"] for d in types), "device type unavailable")
        new = sim("create", "create", "HarmoFlow-Simulator", PIN["device"], PIN["runtime"])
        updated = json.loads(sim("updated", "list", "devices", "available", "-j"))["devices"][PIN["runtime"]]
        phones = [d for d in updated if d["udid"] == new and d["isAvailable"] and d["deviceTypeIdentifier"] == PIN["device"]]
    require(len(phones) == 1, "ambiguous simulator")
    udid = str(uuid.UUID(phones[0]["udid"])).upper()
    record.update(udid=udid, runtime=runtime[0]["identifier"], runtimeBuild=runtime[0]["buildversion"],
                  device=phones[0]["name"])
    print("Simulator:", xcode, sdk, record["runtime"], udid)
    # A clean hosted Mac can spend several minutes migrating the simulator data.
    # Start this before compiling and still require an explicit, successful bootstatus.
    if phones[0]["state"] == "Shutdown":
        sim("boot-start", "boot", udid, timeout=120)
        record["startedByJob"] = True
    archive = work/"generator.zip"
    cmd("download", "curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", "120",
        GENERATOR, "-o", archive, timeout=140)
    require(sha(archive.read_bytes()) == ARCHIVE, "unexpected XcodeGen release")
    cmd("unpack", "ditto", "-x", "-k", archive, work)
    gen = work/"xcodegen/bin/xcodegen"
    require(sha(gen.read_bytes()) == BINARY, "unexpected XcodeGen executable")
    require(re.search(r"\b2\.44\.1\b", cmd("generator", gen, "version")), "generator version")
    for name in PROJECT:
        (work/name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE/name, work/name)
        require(sha((work/name).read_bytes()) == doc["files"][name], "manifest mismatch")
    cmd("generate", gen, "generate", "--spec", "project.json")
    dest = "platform=iOS Simulator,id=" + udid
    derived = work/"derived"
    products = derived/"Build/Products"
    cmd("build", "xcodebuild", "-project", "NativeApp.xcodeproj", "-scheme", "NativeApp",
        "-configuration", "Debug", "-sdk", "iphonesimulator", "-destination", dest,
        "-derivedDataPath", derived, "-jobs", "2", "-disableAutomaticPackageResolution", "-parallel-testing-enabled", "NO",
        "DEVELOPMENT_TEAM=", "CODE_SIGN_IDENTITY=-", "ENABLE_DEBUG_DYLIB=NO",
        "build-for-testing", timeout=840)
    bundle = products/"Debug-iphonesimulator/NativeApp.app"
    info = plistlib.loads((bundle/"Info.plist").read_bytes())
    for key, field in (("CFBundleIdentifier", "bundleId"), ("CFBundleShortVersionString", "versionName"),
                       ("CFBundleVersion", "buildNumber")):
        require(info[key] == doc[field], "mismatched " + key)
        record[field] = info[key]
    require(info["CFBundleSupportedPlatforms"] == ["iPhoneSimulator"] and not (bundle/"embedded.mobileprovision").exists(),
            "not a simulator product")
    exe = info["CFBundleExecutable"]
    require(exe == "NativeApp", "unexpected executable")
    file_map = {p.relative_to(bundle).as_posix(): sha(p.read_bytes()) for p in bundle.rglob("*") if p.is_file()}
    save(EVIDENCE/"app-files.json", file_map)
    record.update(appTreeSha256=hashed(file_map), executableSha256=file_map[exe], platform="iPhoneSimulator")
    cmd("product", "ditto", "-c", "-k", "--keepParent", bundle, EVIDENCE/"simulator-app.zip")
    record["appArchiveSha256"] = sha((EVIDENCE/"simulator-app.zip").read_bytes())
    sim("boot", "bootstatus", udid, "-b", timeout=720)
    plans = list(products.glob("*.xctestrun"))
    require(len(plans) == 1, "ambiguous XCUITest plan")
    result = work/"UI.xcresult"
    documents = {}
    export = EVIDENCE/"attachments"
    try:
        cmd("test", "xcodebuild", "test-without-building", "-xctestrun", plans[0], "-destination", dest,
            "-parallel-testing-enabled", "NO", "-resultBundlePath", result, timeout=900)
    finally:
        if result.is_dir():
            cmd("result", "ditto", "-c", "-k", "--keepParent", result, EVIDENCE/"UI.xcresult.zip")
            record["xcresultSha256"] = sha((EVIDENCE/"UI.xcresult.zip").read_bytes())
            for kind in ("summary", "tests"):
                documents[kind] = json.loads(cmd(kind, "xcrun", "xcresulttool", "get", "test-results",
                                                 kind, "--path", result))
            cmd("attachments", "xcrun", "xcresulttool", "export", "attachments",
                "--path", result, "--output-path", export)
    record["tests"] = check_tests(documents["summary"], documents["tests"], udid)
    record["observations"] = snapshots(export, doc["checks"], udid)
    installed = Path(sim("installed", "get_app_container", udid, doc["bundleId"], "app"))
    record["installedSha256"] = sha((installed/exe).read_bytes())
    require(record["installedSha256"] == file_map[exe], "incorrect installed application")
    require(plistlib.loads((installed/"Info.plist").read_bytes()) == info, "installed plist changed")
    started = sim("launch", "launch", "--terminate-running-process", udid, doc["bundleId"])
    pid = started.rsplit(": ", 1)[-1]
    require(pid.isdigit() and started.startswith(doc["bundleId"] + ":"), "invalid launch receipt")
    running = cmd("process", "ps", "-ww", "-p", pid, "-o", "comm=")
    require(Path(running).resolve() == (installed/exe).resolve(), "wrong running binary")
    record.update(pid=int(pid), runningPath=running, stage="SIMULATOR_TESTED")


def main():
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = p.parse_args()
    doc = inputs()
    if args.dry_run:
        print(json.dumps(dict(stage="INPUTS_CHECKED", simulator="NOT_RUN", sourceSha256=doc["sourceSha256"])))
        return
    require(platform.system() == "Darwin" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REF") == "refs/heads/ci/ios-simulator"
            and os.environ.get("GITHUB_REPOSITORY") == "wjt-dev/HarmoFlow", "not the authorized runner")
    EVIDENCE.mkdir()
    record = {"stage": "BLOCKED", "product": "synthetic", "storeSubmission": False}
    try:
        execute(doc, record)
    except Exception as error:
        record.update(errorType=type(error).__name__, reason=str(error)[:350])
        raise
    finally:
        save(EVIDENCE/"run.json", record)
        print("HF_SIMULATOR_RECEIPT " + json.dumps({k:v for k,v in record.items() if k != "commands"},
                                                  separators=(",", ":")), flush=True)
        if record.get("startedByJob"):
            try:
                clean = subprocess.run(["xcrun", "simctl", "shutdown", record["udid"]], timeout=45, capture_output=True)
                save(EVIDENCE/"shutdown.json", {"udid":record["udid"], "exit":clean.returncode})
            except (OSError, subprocess.TimeoutExpired):
                save(EVIDENCE/"shutdown.json", {"udid":record["udid"], "exit":None})


if __name__ == "__main__":
    main()

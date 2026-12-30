"""Build the Windows workbench from the listed source files, without network access."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
ENGINE = "agent device flow native phone quality release_guard review verify_ui".split()
WORKBENCH = (
    "__init__ core corrections incoming materials planner processes protection providers "
    "recovery server store vault verify_import worker"
).split()
STATIC = "index.html licenses.txt studio.css studio.js symbol.svg".split()
FILES = [name + ".py" for name in ENGINE] + ["workbench/" + name + ".py" for name in WORKBENCH]
FILES += ["workbench/choices.json", "workbench/example.json"]
FILES += ["workbench/ui/dist/" + name for name in STATIC]


def read(name):
    path = ROOT / name
    if path.resolve() != path or not path.is_file():
        raise ValueError("Not a local regular file: " + name)
    data = path.read_bytes()
    if not data:
        raise ValueError("Empty file: " + name)
    if name.endswith(".py"):
        compile(data, name, "exec")
    if name.endswith(".json"):
        json.loads(data)
    return data


def package(dry):
    entries = {key: read(key) for key in FILES}
    entries["__main__.py"] = read("run_studio.py")
    for name in ("index.html", "symbol.svg"):
        if entries["workbench/ui/dist/" + name] != read("workbench/ui/" + name):
            raise ValueError("Rebuild the frontend before packaging")
    licenses = entries["workbench/ui/dist/licenses.txt"]
    for token in (b"Appkin", b"HMHarness", b"react-dom", b"scheduler", b"lucide-react", b"element-plus 2.14.10", b"@vue/runtime-dom 3.5.48", b"MIT License"):
        if token not in licenses:
            raise ValueError("Incomplete third-party notices")
    example = json.loads(entries["workbench/example.json"])
    if example.get("origin") != "SIMULATED" or not example["bundle"].startswith("org.example."):
        raise ValueError("Only a synthetic example belongs in this archive")
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, content in sorted(entries.items()):
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 0
            archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(data) as archive:
        if archive.testzip() or {name: archive.read(name) for name in archive.namelist()} != entries:
            raise ValueError("Archive read-back mismatch")
    payload = data.getvalue()
    target = ROOT / "HarmoFlow.pyz"
    if not dry and (not target.exists() or target.read_bytes() != payload):
        if target.is_symlink():
            raise ValueError("Refusing to replace a link")
        with tempfile.NamedTemporaryFile(dir=ROOT, delete=False, suffix=".partial") as stream:
            stream.write(payload)
            temporary = Path(stream.name)
        try:
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        if target.read_bytes() != payload:
            raise ValueError("Written file differs")
    return dict(dry_run=dry, artifact=target.name, members=len(entries), sha256=hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args()
    if sys.version_info < (3, 11) or os.name != "nt":
        parser.error("Windows 11 and Python 3.11+ required")
    print(json.dumps(package(options.dry_run)))

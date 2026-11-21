"""Audit local sources; optionally download missing files, preserving originals."""
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PAGES = {
    "functions": "https://docs.python.org/3/tutorial/controlflow.html",
    "data_structures": "https://docs.python.org/3/tutorial/datastructures.html",
    "modules": "https://docs.python.org/3/tutorial/modules.html",
    "exceptions": "https://docs.python.org/3/tutorial/errors.html",
    "classes": "https://docs.python.org/3/tutorial/classes.html",
}


def audit_sources():
    result = {}
    for source, pattern in (("fastapi", "*.md"), ("python", "*.html"), ("docs_src", "*.py")):
        folder = RAW / source
        files = sorted(folder.rglob(pattern))
        path = folder / "sources.json"
        manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        recorded = {entry["file"] for entry in manifest}
        actual = {p.relative_to(folder).as_posix() for p in files}
        hashes = {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in files}
        if len(recorded) != len(manifest):
            raise ValueError(f"Duplicate source manifest entries: {source}")
        for entry in manifest:
            if entry.get("sha256") and entry["file"] in hashes and entry["sha256"] != hashes[entry["file"]]:
                raise ValueError(f"Source checksum differs from its manifest: {source}/{entry['file']}")
        result[source] = {"files": len(files), "manifest_entries": len(manifest),
                          "unrecorded": sorted(actual - recorded), "missing": sorted(recorded - actual),
                          "sha256": hashes,
                          "provenance": manifest,
                          "revision_note": "Historical upstream commit is unknown; hashes identify this local snapshot. Recorded timestamps are not independent proof of acquisition."}
        if not files or recorded - actual:
            raise ValueError(f"Missing local sources: {source}")
    return result


def save_missing(destination, content, url, manifests, source):
    if destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    manifests[source].append({"file": destination.relative_to(RAW / source).as_posix(),
                              "source_url": url,
                              "downloaded_at": datetime.now(timezone.utc).isoformat(),
                              "sha256": hashlib.sha256(content).hexdigest()})


def download_missing(ref):
    if not ref or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-/" for c in ref):
        raise ValueError("Invalid FastAPI ref")
    manifests = {}
    for source in ("fastapi", "python", "docs_src"):
        path = RAW / source / "sources.json"
        manifests[source] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    for name, url in PAGES.items():
        destination = RAW / "python" / (name + ".html")
        if not destination.exists():
            with urllib.request.urlopen(url, timeout=30) as response:
                save_missing(destination, response.read(), url, manifests, "python")
    with tempfile.TemporaryDirectory() as temporary:
        archive_path = Path(temporary) / "fastapi.zip"
        urllib.request.urlretrieve(f"https://github.com/fastapi/fastapi/archive/{ref}.zip", archive_path)
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                parts = PurePosixPath(member.filename).parts
                if member.is_dir() or ".." in parts:
                    continue
                if len(parts) > 4 and parts[1:4] == ("docs", "en", "docs") and parts[-1].endswith(".md"):
                    source, relative = "fastapi", PurePosixPath(*parts[4:])
                elif len(parts) > 2 and parts[1] == "docs_src" and parts[-1].endswith(".py"):
                    source, relative = "docs_src", PurePosixPath(*parts[2:])
                else:
                    continue
                destination = RAW / source / Path(relative)
                if not destination.resolve().is_relative_to((RAW / source).resolve()):
                    raise ValueError("Unsafe archive path")
                if not destination.exists():
                    url = f"https://github.com/fastapi/fastapi/blob/{ref}/" + "/".join(parts[1:])
                    save_missing(destination, archive.read(member), url, manifests, source)
    from quality import write_json
    for source, entries in manifests.items():
        write_json(RAW / source / "sources.json", sorted(entries, key=lambda e: e["file"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-missing", action="store_true")
    parser.add_argument("--fastapi-ref", help="Prefer an immutable commit SHA; required for downloads")
    args = parser.parse_args()
    if args.download_missing:
        if not args.fastapi_ref:
            parser.error("--fastapi-ref is required with --download-missing")
        download_missing(args.fastapi_ref)
    report = audit_sources()
    print(json.dumps({name: {k: v for k, v in value.items() if k not in {"sha256", "unrecorded", "provenance"}}
                      for name, value in report.items()}, indent=2))


if __name__ == "__main__":
    main()

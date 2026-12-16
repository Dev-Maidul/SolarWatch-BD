"""Acquire and verify the immutable V1 source archive."""
import argparse
import hashlib
import http.client
import json
import os
import shutil
import stat
import tempfile
import time
import tomllib
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

MAX_BYTES = 750 * 1024**2


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def members(archive):
    """Validate all member metadata before opening any payload."""
    entries = archive.infolist()
    if len(entries) > 5000 or sum(x.file_size for x in entries) > MAX_BYTES:
        raise ValueError("Archive exceeds expansion limits")
    seen = set()
    for entry in entries:
        name = PurePosixPath(entry.filename)
        kind = stat.S_IFMT(entry.external_attr >> 16)
        if (
            name.is_absolute() or ".." in name.parts or ":" in entry.filename
            or chr(92) in entry.filename or not name.parts or name in seen
            or kind not in {0, stat.S_IFDIR, stat.S_IFREG}
            or entry.flag_bits & 1
            or entry.file_size > 500 * max(entry.compress_size, 1)
        ):
            raise ValueError(f"Unsafe ZIP member: {entry.filename!r}")
        seen.add(name)
    return [x for x in entries if not x.is_dir()]


def verify(path, source):
    if path.stat().st_size != source["bytes"] or sha256(path) != source["sha256"]:
        raise ValueError("V1 archive size or SHA-256 mismatch")
    with zipfile.ZipFile(path) as archive:
        files = members(archive)
        if not any(x.filename.lower().endswith(".csv") for x in files):
            raise ValueError("V1 archive contains no CSV files")
    return files


def download(endpoint, destination):
    for attempt in range(3):
        try:
            request = urllib.request.Request(endpoint, headers={"User-Agent": "SolarWatch-BD/0.1"})
            with urllib.request.urlopen(request, timeout=40) as response, destination.open("wb") as out:
                if response.headers.get_content_type() == "text/html":
                    raise ValueError("Download returned HTML")
                remaining = MAX_BYTES
                while block := response.read(1024**2):
                    remaining -= len(block)
                    if remaining < 0:
                        raise ValueError("Download exceeds size limit")
                    out.write(block)
            return
        except (OSError, http.client.IncompleteRead):
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def acquire(config, raw, local=None):
    source = config["source"]
    raw.mkdir(parents=True, exist_ok=True)
    destination = raw / source["filename"]
    manifest = raw / "manifest.json"
    with tempfile.TemporaryDirectory(prefix=".acquire-", dir=raw) as scratch:
        temporary = Path(scratch)
        partial = temporary / "archive.part"
        if destination.exists():
            files = verify(destination, source)
        else:
            if local is None:
                local = temporary / "download.part"
                download(source["url"], local)
            if local.stat().st_size == source["bytes"] and sha256(local) == source["sha256"]:
                shutil.copyfile(local, partial)
            else:
                with zipfile.ZipFile(local) as outer:
                    entries = [x for x in members(outer) if PurePosixPath(x.filename).name == destination.name]
                    if len(entries) != 1 or entries[0].file_size != source["bytes"]:
                        raise ValueError("Expected the original V1 ZIP inside Download All")
                    with outer.open(entries[0]) as stream, partial.open("wb") as out:
                        shutil.copyfileobj(stream, out)
            files = verify(partial, source)
            try:
                os.link(partial, destination)
            except FileExistsError:
                files = verify(destination, source)
        if not manifest.exists():
            details = {
                "version": config["dataset_version"],
                "archive": destination.name,
                "landing": source["landing"],
                "url": source["url"],
                "sha256": source["sha256"],
                "bytes": source["bytes"],
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "members": [{"name": x.filename, "bytes": x.file_size} for x in files],
            }
            pending = temporary / "manifest.json"
            pending.write_text(json.dumps(details, indent=2) + "\n")
            try:
                os.link(pending, manifest)
            except FileExistsError:
                pass
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Publisher ZIP or Download All wrapper")
    parser.add_argument("--raw", type=Path, default=Path("data/raw/primary"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    local = args.archive
    candidates = sorted(args.raw.glob("*.zip"))
    if local is None and len(candidates) == 1:
        local = candidates[0]
    try:
        print(acquire(config, args.raw, local))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Dataset acquisition failed: {error}\n")


if __name__ == "__main__":
    main()

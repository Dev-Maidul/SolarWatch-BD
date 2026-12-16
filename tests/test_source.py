import zipfile

import pytest

from solarwatch.source import acquire, members, sha256


def test_local_cache_and_corrupt_input(tmp_path):
    source = tmp_path / "original.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("one.csv", "time,current\n12:00,1\n")
    raw = tmp_path / "raw"
    config = {"dataset_version": "DEMO", "source": {
        "filename": "cached.zip", "sha256": sha256(source), "bytes": source.stat().st_size,
        "url": "", "landing": "",
    }}
    cached = acquire(config, raw, source)
    manifest = (raw / "manifest.json").read_bytes()
    assert acquire(config, raw) == cached
    assert (raw / "manifest.json").read_bytes() == manifest
    cached.write_bytes(b"<html>corrupt")
    with pytest.raises(ValueError, match="SHA-256"):
        acquire(config, raw)
    assert cached.read_bytes() == b"<html>corrupt"
    with pytest.raises(zipfile.BadZipFile):
        acquire(config, tmp_path / "other", cached)
    assert not list((tmp_path / "other").glob("*.part"))


@pytest.mark.parametrize("name", ["../bad.csv", "/bad.csv", "C:/bad.csv"])
def test_unsafe_members(tmp_path, name):
    archive_path = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(name, "x")
    with zipfile.ZipFile(archive_path) as archive, pytest.raises(ValueError, match="Unsafe"):
        members(archive)

import hashlib
from zipfile import ZipFile

import pytest

from solarwatch.external import acquire, checked_bytes


def test_verified_external_archive_and_cache(tmp_path):
    payload = b"header\nvalue\n"
    config = {
        "filename": "example.csv", "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload),
    }
    source = tmp_path / "release.zip"
    with ZipFile(source, "w") as archive:
        archive.writestr("example/example.csv", payload)
    cached = acquire(tmp_path / "cache", config, source)
    assert cached.read_bytes() == payload
    assert acquire(cached.parent, config) == cached
    cached.write_bytes(b"x" * len(payload))
    with pytest.raises(ValueError, match="SHA-256"):
        checked_bytes(cached, config)

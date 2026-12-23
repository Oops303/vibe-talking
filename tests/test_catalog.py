import hashlib
import threading

import pytest

pytest.importorskip("requests")
from vibe_talking import catalog


def test_resume_and_verify(tmp_path, monkeypatch):
    revision = "a" * 40
    files = {"model.bin": b"weights", "config.json": b"{}",
             "vocabulary.txt": b"abc", "tokenizer.json": b"{}"}
    metadata = []
    for name, data in files.items():
        item = {"rfilename": name, "size": len(data)}
        if name == "model.bin":
            item["lfs"] = {"sha256": hashlib.sha256(data).hexdigest()}
        else:
            item["blobId"] = hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
        metadata.append(item)

    class Response:
        def __init__(self, url, headers=None, **kwargs):
            self.name = url.split("/")[-1]
            self.status_code = 206 if headers else 200
            if self.name == "model.bin":
                assert headers == {"Range": "bytes=3-"}

        def raise_for_status(self):
            pass

        def json(self):
            return {"sha": revision, "siblings": metadata}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def iter_content(self, size):
            yield files[self.name][3 if self.status_code == 206 else 0:]

    monkeypatch.setattr(catalog.requests, "get", Response)
    stage = tmp_path / (".tiny-" + revision)
    stage.mkdir()
    (stage / "model.bin").write_bytes(b"wei")
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(InterruptedError):
        catalog.download(tmp_path, "tiny", cancel, print)
    assert catalog.local(tmp_path, "tiny") is None
    cancel.clear()
    folder = catalog.download(tmp_path, "tiny", cancel, print)
    assert catalog.local(tmp_path, "tiny") == folder
    assert (folder / "model.bin").read_bytes() == b"weights"

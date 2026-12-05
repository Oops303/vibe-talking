from pathlib import Path

from vibe_talking import model_cache


def write_model(directory):
    for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.json"):
        (directory / name).write_bytes(b"model file")


def test_cached_model_never_calls_the_network(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    write_model(snapshot)
    monkeypatch.setattr(model_cache, "cache_directory", lambda: tmp_path)

    def find_model(name, *, cache_dir, local_files_only):
        assert name == "large-v3-turbo"
        assert local_files_only
        assert Path(cache_dir) == tmp_path
        return str(snapshot)

    monkeypatch.setattr(model_cache, "download_model", find_model)
    assert model_cache.resolve_model("large-v3-turbo") == snapshot


def test_missing_files_are_downloaded_to_the_same_cache(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    (snapshot / "model.bin.incomplete").write_bytes(b"partial")
    monkeypatch.setattr(model_cache, "cache_directory", lambda: tmp_path)
    requests = []

    def find_model(name, *, cache_dir, local_files_only=False):
        requests.append((Path(cache_dir), local_files_only))
        if not local_files_only:
            write_model(snapshot)
        return str(snapshot)

    monkeypatch.setattr(model_cache, "download_model", find_model)
    assert model_cache.resolve_model("small") == snapshot
    assert requests == [(tmp_path, True), (tmp_path, False)]


def test_dist_executable_shares_checkout_cache(monkeypatch, tmp_path):
    (tmp_path / "pyproject.toml").touch()
    (tmp_path / "vibe_talking").mkdir()
    (tmp_path / "vibe_talking" / "model_cache.py").touch()
    monkeypatch.setattr(model_cache.sys, "frozen", True, raising=False)
    monkeypatch.setattr(model_cache.sys, "executable", str(tmp_path / "dist" / "vibe-talking" / "vibe-talking.exe"))

    assert model_cache.cache_directory() == tmp_path / ".cache" / "trial-verification" / "hub"


def test_standalone_executable_keeps_cache_beside_it(monkeypatch, tmp_path):
    monkeypatch.setattr(model_cache.sys, "frozen", True, raising=False)
    monkeypatch.setattr(model_cache.sys, "executable", str(tmp_path / "vibe-talking.exe"))

    assert model_cache.cache_directory() == tmp_path / ".cache" / "trial-verification" / "hub"

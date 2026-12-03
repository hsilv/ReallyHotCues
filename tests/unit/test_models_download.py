"""Download lifecycle (research S2, data-model.md "Model download"): the active model changes
only after a verified download (FR-003, SC-006)."""

import threading

import pytest

from reallyhotcues import models_download as md
from reallyhotcues.analysis.sections import SECTION_MODELS
from reallyhotcues.model import SectionModel
from reallyhotcues.store import Store

SF = SectionModel.SONGFORMER


class FakeProcess:
    """Stands in for the child process; the test decides when and how it ends."""

    def __init__(self, exitcode=0):
        self.exitcode = exitcode
        self.started = threading.Event()
        self.finish = threading.Event()

    def start(self):
        self.started.set()

    def join(self):
        self.finish.wait(5)

    def terminate(self):
        self.exitcode = -15
        self.finish.set()


@pytest.fixture
def env(monkeypatch, tmp_path):
    weights = tmp_path / "model.safetensors"
    weights.write_bytes(b"weights")
    monkeypatch.setattr(md, "songformer_folder", lambda: tmp_path)
    monkeypatch.setattr(md, "_blob_bytes", lambda: 0)
    monkeypatch.setattr(md, "_free_bytes", lambda: 10**12)
    monkeypatch.setattr(md, "_sha256", lambda path: SECTION_MODELS[SF].sha256)
    process = FakeProcess()
    monkeypatch.setattr(md, "_fetch_process", lambda revision: process)
    store = Store(tmp_path / "s.sqlite3")
    return store, md.Downloads(store), process, weights


def finish(downloads):
    for _ in range(500):
        state = downloads.state()
        if state and state.state == "idle":
            return state
        threading.Event().wait(0.01)
    raise AssertionError("download never finished")


def test_success_activates_the_model(env):
    store, downloads, process, _ = env
    downloads.start(SF)
    process.finish.set()
    state = finish(downloads)
    assert state.outcome is None and state.error is None
    assert store.section_model() is SF


def test_not_enough_space_fails_with_needed_bytes(env, monkeypatch):
    store, downloads, _, _ = env
    monkeypatch.setattr(md, "_free_bytes", lambda: 10**9)
    downloads.start(SF)
    state = finish(downloads)
    assert state.outcome == "failed" and "3.0 GB needed" in state.error
    assert store.section_model() is SectionModel.ALL_IN_ONE


def test_cancel_mid_download(env):
    store, downloads, process, _ = env
    downloads.start(SF)
    assert process.started.wait(5)
    downloads.cancel()
    state = finish(downloads)
    assert state.outcome == "cancelled"
    assert store.section_model() is SectionModel.ALL_IN_ONE


def test_failed_transfer_keeps_the_previous_model(env):
    store, downloads, process, _ = env
    process.exitcode = 1
    downloads.start(SF)
    process.finish.set()
    state = finish(downloads)
    assert state.outcome == "failed" and "internet" in state.error
    assert store.section_model() is SectionModel.ALL_IN_ONE


def test_bad_hash_discards_the_file(env, monkeypatch):
    store, downloads, process, weights = env
    monkeypatch.setattr(md, "_sha256", lambda path: "0" * 64)
    downloads.start(SF)
    process.finish.set()
    state = finish(downloads)
    assert state.outcome == "failed" and not weights.exists()
    assert store.section_model() is SectionModel.ALL_IN_ONE


def test_only_one_download_at_a_time(env):
    _, downloads, process, _ = env
    downloads.start(SF)
    with pytest.raises(RuntimeError):
        downloads.start(SF)
    process.finish.set()
    finish(downloads)
